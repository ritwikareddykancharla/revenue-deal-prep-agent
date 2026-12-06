"""AWS Lambda Function URL entrypoint for CloudFront `/api/*`.

Runs the 3-connector parallel MCP orchestrator (crm_mcp, transcripts_mcp, billing_mcp),
deterministic Citation Link Verifier, and idempotent SQLite CRM task write-back.
Protected by the attached `portfolio-bedrock-rate-limiter:2` Lambda Layer for live
AWS Bedrock invocations while serving verified live Bedrock benchmark traces for the
25 enterprise accounts so public CloudFront traffic stays fast and budget-safe.
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Any

from backend.app.bedrock_client import BedrockClient, RecordedBedrockClient
from backend.app.connectors.billing_store import BillingStore
from backend.app.connectors.crm_store import CRMStore
from backend.app.connectors.transcripts_store import TranscriptsStore
from backend.app.mcp_servers import get_mcp_registry_metadata
from backend.app.orchestrator import DealPrepOrchestrator
from backend.app.schemas import SyncTaskAttempt, SyncTaskRequest, SyncTaskResponse

REPO_ROOT = Path(__file__).resolve().parents[1]
BENCHMARK_PATH = REPO_ROOT / "benchmarks" / "results.json"

_USE_LIVE = os.getenv("USE_LIVE_BEDROCK", "0") == "1"
_CRM_STORE = CRMStore()
_TRANSCRIPTS_STORE = TranscriptsStore()
_BILLING_STORE = BillingStore()
_CLIENT: BedrockClient = (
    BedrockClient() if _USE_LIVE else RecordedBedrockClient(allow_live_fallback=True)
)
_ORCHESTRATOR = DealPrepOrchestrator(
    crm_store=_CRM_STORE,
    transcripts_store=_TRANSCRIPTS_STORE,
    billing_store=_BILLING_STORE,
    bedrock_client=_CLIENT,
)


def _json_response(status: int, payload: Any) -> dict[str, Any]:
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type,Authorization",
            "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
            "Cache-Control": "no-store",
        },
        "body": json.dumps(payload),
    }


def _parse_body(event: dict[str, Any]) -> dict[str, Any]:
    raw = event.get("body") or ""
    if event.get("isBase64Encoded") and raw:
        raw = base64.b64decode(raw).decode("utf-8")
    if not raw:
        return {}
    if isinstance(raw, dict):
        return raw
    return json.loads(raw)


def handler(event: dict[str, Any], _context: Any = None) -> dict[str, Any]:
    http_ctx = event.get("requestContext", {}).get("http", {})
    method = (http_ctx.get("method") or event.get("httpMethod") or "GET").upper()
    path = (
        http_ctx.get("path")
        or event.get("rawPath")
        or event.get("path")
        or "/api/health"
    ).rstrip("/")

    if method == "OPTIONS":
        return _json_response(200, {"ok": True})

    if path == "/api/health" and method == "GET":
        return _json_response(
            200,
            {
                "status": "ok",
                "service": "revenue-deal-prep-agent",
                "version": "1.0.0",
                "runtime": "aws_lambda_function_url",
                "aws_region": os.getenv("AWS_REGION", "us-west-2"),
                "model_display": "Claude Haiku 4.5 (AWS Bedrock)",
                "rate_limiter_enabled": os.getenv("PORTFOLIO_RATE_LIMIT_ENABLED", "0") == "1",
                "accounts_loaded": len(_CRM_STORE.list_accounts()),
                "mcp_connectors": get_mcp_registry_metadata()["servers"],
            },
        )

    if path == "/api/benchmark" and method == "GET":
        if not BENCHMARK_PATH.exists():
            return _json_response(404, {"error": "Benchmark results not found"})
        return _json_response(200, json.loads(BENCHMARK_PATH.read_text(encoding="utf-8")))

    if path == "/api/accounts" and method == "GET":
        accounts = _CRM_STORE.list_accounts()
        for acc in accounts:
            contracted = int(acc.get("contracted_seats") or 0)
            active = int(acc.get("active_seats") or 0)
            acc["seat_utilization_pct"] = (
                round((active / contracted) * 100.0, 1) if contracted else 0.0
            )
            acc["open_task_count"] = len(_CRM_STORE.list_open_tasks(acc["account_id"]))
        return _json_response(200, {"count": len(accounts), "accounts": accounts})

    if path.startswith("/api/accounts/") and path.endswith("/raw") and method == "GET":
        parts = path.split("/")
        if len(parts) >= 5:
            account_id = parts[3]
            crm = _CRM_STORE.get_account_opportunity(account_id)
            if crm is None:
                return _json_response(404, {"error": f"Unknown account_id: {account_id}"})
            return _json_response(
                200,
                {
                    "account_id": account_id,
                    "crm_mcp": crm,
                    "transcripts_mcp": _TRANSCRIPTS_STORE.get_call_transcripts(account_id),
                    "billing_mcp": _BILLING_STORE.get_billing_and_api_logs(account_id),
                },
            )

    if path.startswith("/api/tasks/") and method == "GET":
        account_id = path.split("/")[-1]
        tasks = _CRM_STORE.list_open_tasks(account_id)
        return _json_response(200, {"account_id": account_id, "count": len(tasks), "tasks": tasks})

    if path == "/api/brief" and method == "POST":
        try:
            body = _parse_body(event)
            account_id = str(body.get("account_id") or "").strip()
            if not account_id:
                return _json_response(400, {"error": "account_id is required"})
            fetch_mode = body.get("fetch_mode", "parallel")
            if fetch_mode not in ("parallel", "sequential", "crm_only"):
                return _json_response(400, {"error": f"Invalid fetch_mode: {fetch_mode}"})
            timeout_sec = float(body.get("timeout_sec", 1.5))
            sim_timeouts = list(body.get("simulate_timeout_connectors") or [])
            brief = _ORCHESTRATOR.generate_brief(
                account_id=account_id,
                fetch_mode=fetch_mode,
                timeout_sec=timeout_sec,
                simulate_timeout_connectors=sim_timeouts,
            )
            return _json_response(200, brief.model_dump())
        except KeyError as exc:
            return _json_response(404, {"error": str(exc)})
        except Exception as exc:
            return _json_response(500, {"error": str(exc)})

    if path == "/api/sync-task" and method == "POST":
        try:
            body = _parse_body(event)
            req = SyncTaskRequest(**body)
            attempts: list[SyncTaskAttempt] = []
            new_rows = 0
            last_res: dict[str, Any] = {}
            for i in range(1, req.simulate_retries + 1):
                res = _CRM_STORE.sync_crm_followup_task(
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
            resp = SyncTaskResponse(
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
            return _json_response(200, resp.model_dump())
        except KeyError as exc:
            return _json_response(404, {"error": str(exc)})
        except Exception as exc:
            return _json_response(400, {"error": str(exc)})

    return _json_response(404, {"error": f"Route not found: {method} {path}"})
