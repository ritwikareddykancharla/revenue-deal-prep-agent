"""Offline pytest contract suite for revenue-deal-prep-agent.

Covers:
- 25-account enterprise dataset integrity
- 3 separate FastMCP servers (crm_mcp, transcripts_mcp, billing_mcp)
- Missing records handling
- Parallel vs sequential connector fetch latency
- Partial connector timeout graceful degradation
- Deterministic Citation Link Verifier (valid + hallucinated refs)
- Idempotent CRM task write-back under retries (0 duplicates)
- Slack Block-Kit + Markdown export
- FastAPI & AWS Lambda handler HTTP contracts
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, Optional

import pytest
from fastapi.testclient import TestClient

from backend.app.bedrock_client import BedrockClient, LLMCallResult
from backend.app.citation_verifier import build_evidence_index, verify_citations
from backend.app.connectors.billing_store import BillingStore
from backend.app.connectors.crm_store import CRMStore, compute_idempotency_key
from backend.app.connectors.transcripts_store import TranscriptsStore
from backend.app.mcp_servers import (
    billing_mcp,
    crm_mcp,
    get_mcp_registry_metadata,
    transcripts_mcp,
)
from backend.app.orchestrator import DealPrepOrchestrator
from backend.app.schemas import BillingAnomaly, CommercialRisk, TechnicalBlocker

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = REPO_ROOT / "data" / "accounts_25.json"


class StubBedrockClient(BedrockClient):
    """Deterministic offline stub returning valid DealBrief JSON for contract tests."""

    def __init__(self, payload: Optional[dict[str, Any]] = None) -> None:
        super().__init__(region="us-west-2")
        self._payload = payload or {
            "renewal_risk_level": "high",
            "executive_summary": "Northstar Freight Systems is blocked on webhook HMAC failures and a disputed overage invoice.",
            "technical_blockers": [
                {
                    "title": "Webhook HMAC signature verification failing",
                    "detail": "Ingress proxy rewrites JSON body before HMAC-SHA256 verification.",
                    "severity": "high",
                    "source_connector": "transcripts_mcp",
                    "evidence_ref": "[06:40]",
                },
                {
                    "title": "Okta SAML group-to-role mapping drops dispatch_admin",
                    "detail": "150 warehouse dispatchers blocked from onboarding.",
                    "severity": "high",
                    "source_connector": "billing_mcp",
                    "evidence_ref": "LOG-8802",
                },
            ],
            "billing_anomalies": [
                {
                    "evidence_ref": "INV-4801",
                    "category": "disputed_charge",
                    "summary": "Past-due $38,400 invoice with $9,200 disputed retry overage.",
                }
            ],
            "commercial_risks": [
                {
                    "summary": "CFO holding renewal signature; evaluating Adyen bridge.",
                    "evidence_ref": "[14:52]",
                }
            ],
            "recommended_actions": [
                {
                    "action_title": "Ship raw-body HMAC proxy bypass guide to Rajiv Patel",
                    "owner": "Devon Brooks",
                    "due_date": "2026-05-19",
                    "call_id": "CALL-1001-A",
                    "rationale": "Unblocks webhook settlement retries and 150 dispatch seats.",
                    "evidence_ref": "[06:40]",
                }
            ],
        }

    def converse_json(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 1600,
        temperature: float = 0.0,
        cache_key: Optional[str] = None,
    ) -> LLMCallResult:
        del system_prompt, user_prompt, max_tokens, temperature, cache_key
        return LLMCallResult(
            text=json.dumps(self._payload),
            parsed_json=self._payload,
            model_id="stub-claude-haiku-4-5",
            input_tokens=620,
            output_tokens=290,
            latency_ms=12.5,
            cost_usd=0.00207,
            execution_mode="offline_stub",
        )


def test_dataset_has_25_complete_multi_source_accounts() -> None:
    payload = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    accounts = payload["accounts"]
    assert len(accounts) == 25
    for acc in accounts:
        assert acc["account_id"].startswith("ACC-")
        assert acc["opportunity"]["opportunity_id"].startswith("OPP-")
        assert len(acc["transcripts"]) == 2
        assert all(turn["ts"].startswith("[") for c in acc["transcripts"] for turn in c["turns"])
        assert len(acc["billing"]["invoices"]) >= 1
        assert len(acc["billing"]["api_logs"]) >= 1
        assert acc["ground_truth"]["renewal_risk_level"] in ("high", "medium", "low")


def test_idempotency_key_is_deterministic_and_normalized() -> None:
    k1 = compute_idempotency_key("ACC-1001", "CALL-1001-A", "Fix Webhook HMAC Verification")
    k2 = compute_idempotency_key(" ACC-1001 ", "CALL-1001-A", "  fix webhook hmac verification  ")
    k3 = compute_idempotency_key("ACC-1001", "CALL-1001-B", "Fix Webhook HMAC Verification")
    assert k1 == k2
    assert len(k1) == 24
    assert k1 != k3


def test_crm_sync_task_idempotent_under_3x_retries(tmp_path: Path) -> None:
    store = CRMStore(db_path=tmp_path / "crm.db", data_path=DATA_PATH)
    before = len(store.list_open_tasks("ACC-1001"))

    r1 = store.sync_crm_followup_task(
        account_id="ACC-1001",
        call_id="CALL-1001-A",
        action_title="Resolve HMAC webhook proxy issue",
        owner="Devon Brooks",
        due_date="2026-05-20",
        rationale="Stops 502 retry storm.",
    )
    r2 = store.sync_crm_followup_task(
        account_id="ACC-1001",
        call_id="CALL-1001-A",
        action_title="  resolve hmac webhook proxy issue ",
        owner="Devon Brooks",
        due_date="2026-05-20",
        rationale="Duplicate retry payload.",
    )
    r3 = store.sync_crm_followup_task(
        account_id="ACC-1001",
        call_id="CALL-1001-A",
        action_title="Resolve HMAC webhook proxy issue",
        owner="Devon Brooks",
        due_date="2026-05-20",
        rationale="Third webhook retry.",
    )

    assert r1["status"] == "created"
    assert r2["status"] == "already_synced"
    assert r3["status"] == "already_synced"
    assert r1["task_id"] == r2["task_id"] == r3["task_id"]
    assert r1["idempotency_key"] == r2["idempotency_key"]
    assert len(store.list_open_tasks("ACC-1001")) == before + 1


def test_crm_sync_distinct_tasks_create_distinct_rows(tmp_path: Path) -> None:
    store = CRMStore(db_path=tmp_path / "crm.db", data_path=DATA_PATH)
    r1 = store.sync_crm_followup_task(
        account_id="ACC-1002",
        call_id="CALL-1002-A",
        action_title="Pin payout shard to eu-central-1",
        owner="Priya Nair",
        due_date="2026-05-22",
        rationale="DPO residency blocker.",
    )
    r2 = store.sync_crm_followup_task(
        account_id="ACC-1002",
        call_id="CALL-1002-A",
        action_title="Raise /v1/payouts/reconcile burst limit",
        owner="Priya Nair",
        due_date="2026-05-22",
        rationale="Fixes 02:00 UTC HTTP 429 errors.",
    )
    assert r1["status"] == "created"
    assert r2["status"] == "created"
    assert r1["task_id"] != r2["task_id"]


def test_crm_sync_unknown_account_raises_key_error(tmp_path: Path) -> None:
    store = CRMStore(db_path=tmp_path / "crm.db", data_path=DATA_PATH)
    with pytest.raises(KeyError):
        store.sync_crm_followup_task(
            account_id="ACC-DOES-NOT-EXIST",
            call_id="CALL-X",
            action_title="Follow up",
            owner="Maya Chen",
            due_date="2026-05-25",
            rationale="Test missing account.",
        )


def test_three_separate_fastmcp_servers_registered() -> None:
    assert crm_mcp.name == "crm_mcp"
    assert transcripts_mcp.name == "transcripts_mcp"
    assert billing_mcp.name == "billing_mcp"
    meta = get_mcp_registry_metadata()
    names = [s["name"] for s in meta["servers"]]
    assert names == ["crm_mcp", "transcripts_mcp", "billing_mcp"]


def test_missing_account_across_all_connectors_raises_key_error(tmp_path: Path) -> None:
    orch = DealPrepOrchestrator(
        crm_store=CRMStore(db_path=tmp_path / "crm.db", data_path=DATA_PATH),
        transcripts_store=TranscriptsStore(data_path=DATA_PATH),
        billing_store=BillingStore(data_path=DATA_PATH),
        bedrock_client=StubBedrockClient(),
        connector_delays_ms={"crm_mcp": 0, "transcripts_mcp": 0, "billing_mcp": 0},
    )
    with pytest.raises(KeyError):
        orch.generate_brief("ACC-9999")


def test_parallel_fetch_is_faster_than_sequential_fetch(tmp_path: Path) -> None:
    orch = DealPrepOrchestrator(
        crm_store=CRMStore(db_path=tmp_path / "crm.db", data_path=DATA_PATH),
        transcripts_store=TranscriptsStore(data_path=DATA_PATH),
        billing_store=BillingStore(data_path=DATA_PATH),
        bedrock_client=StubBedrockClient(),
        connector_delays_ms={"crm_mcp": 60.0, "transcripts_mcp": 90.0, "billing_mcp": 70.0},
    )
    _, par_timings, par_ms = asyncio.run(orch.fetch_connectors("ACC-1001", fetch_mode="parallel"))
    _, seq_timings, seq_ms = asyncio.run(orch.fetch_connectors("ACC-1001", fetch_mode="sequential"))

    assert len(par_timings) == 3 and all(t.status == "ok" for t in par_timings)
    assert len(seq_timings) == 3 and all(t.status == "ok" for t in seq_timings)
    assert par_ms < seq_ms * 0.70


def test_partial_connector_timeout_transcripts_degrades_gracefully(tmp_path: Path) -> None:
    orch = DealPrepOrchestrator(
        crm_store=CRMStore(db_path=tmp_path / "crm.db", data_path=DATA_PATH),
        transcripts_store=TranscriptsStore(data_path=DATA_PATH),
        billing_store=BillingStore(data_path=DATA_PATH),
        bedrock_client=StubBedrockClient(),
        connector_delays_ms={"crm_mcp": 5.0, "transcripts_mcp": 5.0, "billing_mcp": 5.0},
    )
    brief = orch.generate_brief(
        "ACC-1001",
        fetch_mode="parallel",
        timeout_sec=0.06,
        simulate_timeout_connectors=["transcripts_mcp"],
    )
    assert brief.account_id == "ACC-1001"
    assert brief.degraded_connectors == ["transcripts_mcp"]
    # Billing citations still verify even though transcripts timed out
    by_ref = {b.evidence_ref: b.verified for b in brief.technical_blockers}
    assert by_ref["LOG-8802"] is True
    assert by_ref["[06:40]"] is False


def test_partial_connector_timeout_billing_degrades_gracefully(tmp_path: Path) -> None:
    orch = DealPrepOrchestrator(
        crm_store=CRMStore(db_path=tmp_path / "crm.db", data_path=DATA_PATH),
        transcripts_store=TranscriptsStore(data_path=DATA_PATH),
        billing_store=BillingStore(data_path=DATA_PATH),
        bedrock_client=StubBedrockClient(),
        connector_delays_ms={"crm_mcp": 5.0, "transcripts_mcp": 5.0, "billing_mcp": 5.0},
    )
    brief = orch.generate_brief(
        "ACC-1001",
        fetch_mode="parallel",
        timeout_sec=0.06,
        simulate_timeout_connectors=["billing_mcp"],
    )
    assert brief.degraded_connectors == ["billing_mcp"]
    by_ref = {b.evidence_ref: b.verified for b in brief.technical_blockers}
    assert by_ref["[06:40]"] is True
    assert by_ref["LOG-8802"] is False


def test_citation_verifier_confirms_valid_refs_and_attaches_excerpts(tmp_path: Path) -> None:
    crm = CRMStore(db_path=tmp_path / "crm.db", data_path=DATA_PATH).get_account_opportunity("ACC-1001")
    crm_wrapped = {"found": True, **crm} if crm else {"found": False}
    tr = TranscriptsStore(data_path=DATA_PATH).get_call_transcripts("ACC-1001")
    bill = BillingStore(data_path=DATA_PATH).get_billing_and_api_logs("ACC-1001")
    index = build_evidence_index(crm_wrapped, tr, bill)

    blockers = [
        TechnicalBlocker(
            title="HMAC failure", detail="Proxy rewrites body", evidence_ref="06:40"
        ),
        TechnicalBlocker(
            title="SCIM failure", detail="Group role rejected", evidence_ref="log-8802"
        ),
    ]
    anomalies = [
        BillingAnomaly(
            evidence_ref="INV-4801", category="disputed_charge", summary="Disputed overage"
        )
    ]
    risks = [CommercialRisk(summary="Bridge downgrade", evidence_ref="[14:52]")]

    report = verify_citations(blockers, anomalies, risks, index)
    assert report.total_citations == 4
    assert report.verified_citations == 4
    assert report.verification_rate_pct == 100.0
    assert blockers[0].evidence_ref == "[06:40]"
    assert "HMAC-SHA256" in blockers[0].evidence_excerpt
    assert blockers[1].evidence_ref == "LOG-8802"
    assert "dispatch_admin" in blockers[1].evidence_excerpt


def test_citation_verifier_flags_hallucinated_refs(tmp_path: Path) -> None:
    crm = CRMStore(db_path=tmp_path / "crm.db", data_path=DATA_PATH).get_account_opportunity("ACC-1001")
    crm_wrapped = {"found": True, **crm} if crm else {"found": False}
    tr = TranscriptsStore(data_path=DATA_PATH).get_call_transcripts("ACC-1001")
    bill = BillingStore(data_path=DATA_PATH).get_billing_and_api_logs("ACC-1001")
    index = build_evidence_index(crm_wrapped, tr, bill)

    blockers = [
        TechnicalBlocker(title="Real", detail="Valid ref", evidence_ref="[06:40]"),
        TechnicalBlocker(title="Hallucinated", detail="Fake ts", evidence_ref="[99:99]"),
    ]
    anomalies = [
        BillingAnomaly(evidence_ref="INV-9999", category="past_due_invoice", summary="Fake inv")
    ]
    report = verify_citations(blockers, anomalies, [], index)
    assert report.total_citations == 3
    assert report.verified_citations == 1
    assert report.unverified_citations == 2
    assert "[99:99]" in report.unverified_refs
    assert "INV-9999" in report.unverified_refs


def test_slack_block_kit_and_markdown_export_generated(tmp_path: Path) -> None:
    orch = DealPrepOrchestrator(
        crm_store=CRMStore(db_path=tmp_path / "crm.db", data_path=DATA_PATH),
        transcripts_store=TranscriptsStore(data_path=DATA_PATH),
        billing_store=BillingStore(data_path=DATA_PATH),
        bedrock_client=StubBedrockClient(),
        connector_delays_ms={"crm_mcp": 0, "transcripts_mcp": 0, "billing_mcp": 0},
    )
    brief = orch.generate_brief("ACC-1001", fetch_mode="parallel")
    assert "Northstar Freight Systems" in brief.slack_markdown
    assert "[06:40]" in brief.slack_markdown
    assert "blocks" in brief.slack_block_kit
    assert brief.slack_block_kit["blocks"][0]["type"] == "header"
    assert brief.citation_verification.verification_rate_pct == 100.0


def test_fastapi_health_and_accounts_endpoints() -> None:
    from backend.app.main import app

    client = TestClient(app)
    h = client.get("/api/health")
    assert h.status_code == 200
    body = h.json()
    assert body["status"] == "ok"
    assert body["accounts_loaded"] == 25
    assert len(body["mcp_connectors"]) == 3

    a = client.get("/api/accounts")
    assert a.status_code == 200
    assert a.json()["count"] == 25


def test_fastapi_sync_task_3x_retry_zero_duplicates(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import backend.app.main as main_mod

    isolated_store = CRMStore(db_path=tmp_path / "fastapi_crm.db", data_path=DATA_PATH)
    monkeypatch.setattr(main_mod, "_crm_store", isolated_store)

    client = TestClient(main_mod.app)
    resp = client.post(
        "/api/sync-task",
        json={
            "account_id": "ACC-1001",
            "call_id": "CALL-1001-A",
            "action_title": "Verify raw JSON proxy bypass for HMAC webhooks",
            "owner": "Devon Brooks",
            "due_date": "2026-05-20",
            "rationale": "Unblocks settlement webhooks.",
            "evidence_refs": ["[06:40]", "LOG-8801"],
            "simulate_retries": 3,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["attempts_executed"] == 3
    assert data["new_rows_inserted"] == 1
    assert data["duplicate_rows_created"] == 0
    assert [a["status"] for a in data["attempts"]] == ["created", "already_synced", "already_synced"]


def test_lambda_handler_routes_and_idempotent_sync(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import backend.lambda_handler as lh

    isolated_store = CRMStore(db_path=tmp_path / "lambda_crm.db", data_path=DATA_PATH)
    monkeypatch.setattr(lh, "_CRM_STORE", isolated_store)

    health = lh.handler({"requestContext": {"http": {"method": "GET", "path": "/api/health"}}})
    assert health["statusCode"] == 200
    assert json.loads(health["body"])["accounts_loaded"] == 25

    sync = lh.handler(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/sync-task"}},
            "body": json.dumps(
                {
                    "account_id": "ACC-1002",
                    "call_id": "CALL-1002-A",
                    "action_title": "Confirm Frankfurt shard PII pinning",
                    "owner": "Priya Nair",
                    "due_date": "2026-05-21",
                    "rationale": "Unblocks German hotel partner cutover.",
                    "simulate_retries": 3,
                }
            ),
        }
    )
    assert sync["statusCode"] == 200
    sync_body = json.loads(sync["body"])
    assert sync_body["new_rows_inserted"] == 1
    assert sync_body["duplicate_rows_created"] == 0

    missing = lh.handler({"requestContext": {"http": {"method": "GET", "path": "/api/nope"}}})
    assert missing["statusCode"] == 404
