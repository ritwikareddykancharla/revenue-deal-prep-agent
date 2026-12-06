"""FastAPI ASGI server for Revenue & Deal-Prep Agent."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Literal, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from backend.app.bedrock_client import BedrockClient, RecordedBedrockClient
from backend.app.connectors.billing_store import BillingStore
from backend.app.connectors.crm_store import CRMStore
from backend.app.connectors.transcripts_store import TranscriptsStore
from backend.app.mcp_servers import get_mcp_registry_metadata
from backend.app.orchestrator import DealPrepOrchestrator
from backend.app.schemas import (
    DealBrief,
    SyncTaskAttempt,
    SyncTaskRequest,
    SyncTaskResponse,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
WEB_DIR = REPO_ROOT / "web"
BENCHMARK_PATH = REPO_ROOT / "benchmarks" / "results.json"

app = FastAPI(
    title="Revenue & Deal-Prep Agent",
    version="1.0.0",
    description="Multi-system revenue and deal-prep agent over parallel FastMCP connectors.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_use_live = os.getenv("USE_LIVE_BEDROCK", "0") == "1"
_crm_store = CRMStore()
_transcripts_store = TranscriptsStore()
_billing_store = BillingStore()
_bedrock_client: BedrockClient = (
    BedrockClient() if _use_live else RecordedBedrockClient(allow_live_fallback=True)
)
_orchestrator = DealPrepOrchestrator(
    crm_store=_crm_store,
    transcripts_store=_transcripts_store,
    billing_store=_billing_store,
    bedrock_client=_bedrock_client,
)


class BriefRequest(BaseModel):
    account_id: str = Field(..., examples=["ACC-1001"])
    fetch_mode: Literal["parallel", "sequential", "crm_only"] = "parallel"
    timeout_sec: float = Field(default=1.5, ge=0.05, le=10.0)
    simulate_timeout_connectors: list[Literal["crm_mcp", "transcripts_mcp", "billing_mcp"]] = (
        Field(default_factory=list)
    )


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@app.get("/{asset_name}", include_in_schema=False)
def serve_static_asset(asset_name: str) -> FileResponse:
    allowed = {
        "architecture.svg": "image/svg+xml",
        "sequence_diagram.svg": "image/svg+xml",
        "architecture.excalidraw": "application/json",
        "sequence_diagram.excalidraw": "application/json",
    }
    if asset_name not in allowed:
        raise HTTPException(status_code=404, detail="Asset not found")
    path = WEB_DIR / asset_name
    if not path.exists():
        raise HTTPException(status_code=404, detail="Asset not generated yet")
    return FileResponse(path, media_type=allowed[asset_name])


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "revenue-deal-prep-agent",
        "version": "1.0.0",
        "runtime": "fastapi_uvicorn",
        "aws_region": os.getenv("AWS_REGION", "us-west-2"),
        "model_display": "Claude Haiku 4.5 (AWS Bedrock)",
        "rate_limiter_enabled": os.getenv("PORTFOLIO_RATE_LIMIT_ENABLED", "0") == "1",
        "accounts_loaded": len(_crm_store.list_accounts()),
        "mcp_connectors": get_mcp_registry_metadata()["servers"],
    }


@app.get("/api/accounts")
def list_accounts() -> dict[str, Any]:
    accounts = _crm_store.list_accounts()
    for acc in accounts:
        contracted = int(acc.get("contracted_seats") or 0)
        active = int(acc.get("active_seats") or 0)
        acc["seat_utilization_pct"] = round((active / contracted) * 100.0, 1) if contracted else 0.0
        acc["open_task_count"] = len(_crm_store.list_open_tasks(acc["account_id"]))
    return {"count": len(accounts), "accounts": accounts}


@app.get("/api/accounts/{account_id}/raw")
def get_account_raw(account_id: str) -> dict[str, Any]:
    crm = _crm_store.get_account_opportunity(account_id)
    if crm is None:
        raise HTTPException(status_code=404, detail=f"Unknown account_id: {account_id}")
    return {
        "account_id": account_id,
        "crm_mcp": crm,
        "transcripts_mcp": _transcripts_store.get_call_transcripts(account_id),
        "billing_mcp": _billing_store.get_billing_and_api_logs(account_id),
    }


@app.get("/api/tasks/{account_id}")
def list_tasks(account_id: str) -> dict[str, Any]:
    tasks = _crm_store.list_open_tasks(account_id)
    return {"account_id": account_id, "count": len(tasks), "tasks": tasks}


@app.get("/api/benchmark")
def get_benchmark() -> dict[str, Any]:
    if not BENCHMARK_PATH.exists():
        raise HTTPException(status_code=404, detail="Benchmark results not available")
    return json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))


@app.post("/api/brief", response_model=DealBrief)
async def generate_brief(req: BriefRequest) -> DealBrief:
    try:
        return await _orchestrator.generate_brief_async(
            account_id=req.account_id,
            fetch_mode=req.fetch_mode,
            timeout_sec=req.timeout_sec,
            simulate_timeout_connectors=req.simulate_timeout_connectors,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/sync-task", response_model=SyncTaskResponse)
def sync_task(req: SyncTaskRequest) -> SyncTaskResponse:
    attempts: list[SyncTaskAttempt] = []
    new_rows = 0
    last_res: Optional[dict[str, Any]] = None
    try:
        for i in range(1, req.simulate_retries + 1):
            res = _crm_store.sync_crm_followup_task(
                account_id=req.account_id,
                call_id=req.call_id,
                action_title=req.action_title,
                owner=req.owner,
                due_date=req.due_date,
                rationale=req.rationale,
                evidence_refs=req.evidence_refs,
            )
            last_res = res
            if res["status"] == "created":
                new_rows += 1
            attempts.append(
                SyncTaskAttempt(
                    attempt=i,
                    status=res["status"],
                    task_id=res["task_id"],
                    idempotency_key=res["idempotency_key"],
                )
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    assert last_res is not None
    return SyncTaskResponse(
        account_id=req.account_id,
        call_id=req.call_id,
        action_title=req.action_title.strip(),
        idempotency_key=last_res["idempotency_key"],
        final_status=last_res["status"],
        task_id=last_res["task_id"],
        attempts_executed=req.simulate_retries,
        new_rows_inserted=new_rows,
        duplicate_rows_created=max(0, new_rows - 1),
        total_open_tasks_for_account=last_res["total_open_tasks_for_account"],
        attempts=attempts,
    )
