"""Live 25-Account AWS Bedrock Benchmark for Revenue & Deal-Prep Agent.

Runs all 25 enterprise accounts LIVE on AWS Bedrock Claude Haiku 4.5 (us-west-2)
comparing:
  - Baseline: CRM-only synthesis (crm_mcp only)
  - Upgraded: 3-connector parallel FastMCP synthesis (crm_mcp + transcripts_mcp + billing_mcp)

Measures:
  1. Cross-source technical & billing blocker recall % (CRM-only vs 3-connector MCP)
  2. End-to-end brief generation p95 latency (parallel vs sequential MCP fetch)
  3. Deterministic citation evidence-link verification rate %
  4. Duplicate CRM task writes under simulated 20% webhook/API retry storm (target: 0)
  5. Renewal risk classification accuracy % & exact live AWS Bedrock cost
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import random
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.app.bedrock_client import BedrockClient, CLAUDE_HAIKU_MODEL_ID
from backend.app.connectors.billing_store import BillingStore
from backend.app.connectors.crm_store import CRMStore
from backend.app.connectors.transcripts_store import TranscriptsStore
from backend.app.orchestrator import DEFAULT_CONNECTOR_DELAYS_MS, DealPrepOrchestrator
from backend.app.schemas import DealBrief

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = REPO_ROOT / "data" / "accounts_25.json"
TRACES_PATH = REPO_ROOT / "benchmarks" / "live_bedrock_25accounts.jsonl"
RESULTS_PATH = REPO_ROOT / "benchmarks" / "results.json"


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    k = (len(ordered) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return round(ordered[int(k)], 2)
    return round(ordered[f] * (c - k) + ordered[c] * (k - f), 2)


def brief_corpus_text(brief: DealBrief) -> str:
    parts = [brief.executive_summary]
    for b in brief.technical_blockers:
        parts.extend([b.title, b.detail, b.evidence_ref, b.evidence_excerpt])
    for a in brief.billing_anomalies:
        parts.extend([a.evidence_ref, a.category, a.summary, a.evidence_excerpt])
    for r in brief.commercial_risks:
        parts.extend([r.summary, r.evidence_ref])
    for act in brief.recommended_actions:
        parts.extend([act.action_title, act.rationale, act.evidence_ref])
    return " ".join(parts).lower()


def score_blocker_recall(brief: DealBrief, ground_truth: dict[str, Any]) -> tuple[int, int]:
    """Count how many ground-truth cross-source blockers were surfaced in the DealBrief."""
    expected = ground_truth.get("expected_blockers", [])
    corpus = brief_corpus_text(brief)
    cited_refs = {
        b.evidence_ref.upper() for b in brief.technical_blockers
    } | {
        a.evidence_ref.upper() for a in brief.billing_anomalies
    } | {
        r.evidence_ref.upper() for r in brief.commercial_risks
    }

    hits = 0
    for blk in expected:
        ref_primary = str(blk.get("evidence_ref", "")).upper()
        ref_alt = str(blk.get("log_ref", "")).upper()
        if (ref_primary and ref_primary in cited_refs) or (ref_alt and ref_alt in cited_refs):
            hits += 1
            continue
        kws = [kw.lower() for kw in blk.get("keywords", [])]
        matched_kws = sum(1 for kw in kws if kw in corpus)
        if matched_kws >= 2 or (len(kws) <= 2 and matched_kws >= 1):
            hits += 1
    return hits, len(expected)


def score_billing_recall(brief: DealBrief, ground_truth: dict[str, Any]) -> tuple[int, int]:
    expected_ids = [str(x).upper() for x in ground_truth.get("expected_billing_anomalies", [])]
    if not expected_ids:
        return 0, 0
    corpus = brief_corpus_text(brief).upper()
    hits = sum(1 for eid in expected_ids if eid in corpus)
    return hits, len(expected_ids)


def evaluate_single_account(
    acc: dict[str, Any],
    orchestrator: DealPrepOrchestrator,
    pace_sec: float = 0.4,
) -> dict[str, Any]:
    account_id = acc["account_id"]
    gt = acc["ground_truth"]

    # 1. Measure real sequential connector fetch latency (without duplicating LLM call)
    _, _, seq_fetch_ms = asyncio.run(
        orchestrator.fetch_connectors(account_id, fetch_mode="sequential")
    )

    # 2. Run LIVE Bedrock CRM-only baseline
    crm_brief = orchestrator.generate_brief(account_id, fetch_mode="crm_only")
    if pace_sec > 0:
        time.sleep(pace_sec)

    # 3. Run LIVE Bedrock 3-connector parallel MCP brief
    par_brief = orchestrator.generate_brief(account_id, fetch_mode="parallel")
    if pace_sec > 0:
        time.sleep(pace_sec)

    crm_blk_hits, blk_total = score_blocker_recall(crm_brief, gt)
    par_blk_hits, _ = score_blocker_recall(par_brief, gt)

    crm_bill_hits, bill_total = score_billing_recall(crm_brief, gt)
    par_bill_hits, _ = score_billing_recall(par_brief, gt)

    # Reconstruct raw JSON dicts so RecordedBedrockClient can replay verified live traces identically
    def _to_raw_json(b: DealBrief) -> dict[str, Any]:
        return {
            "renewal_risk_level": b.renewal_risk_level,
            "executive_summary": b.executive_summary,
            "technical_blockers": [
                {
                    "title": x.title,
                    "detail": x.detail,
                    "severity": x.severity,
                    "source_connector": x.source_connector,
                    "evidence_ref": x.evidence_ref,
                }
                for x in b.technical_blockers
            ],
            "billing_anomalies": [
                {
                    "evidence_ref": x.evidence_ref,
                    "category": x.category,
                    "summary": x.summary,
                }
                for x in b.billing_anomalies
            ],
            "commercial_risks": [
                {"summary": x.summary, "evidence_ref": x.evidence_ref}
                for x in b.commercial_risks
            ],
            "recommended_actions": [
                {
                    "action_title": x.action_title,
                    "owner": x.owner,
                    "due_date": x.due_date,
                    "call_id": x.call_id,
                    "rationale": x.rationale,
                    "evidence_ref": x.evidence_ref,
                }
                for x in b.recommended_actions
            ],
        }

    return {
        "account_id": account_id,
        "account_name": acc["account_name"],
        "expected_risk": gt["renewal_risk_level"],
        "crm_only_risk": crm_brief.renewal_risk_level,
        "parallel_mcp_risk": par_brief.renewal_risk_level,
        "crm_only_risk_correct": crm_brief.renewal_risk_level == gt["renewal_risk_level"],
        "parallel_mcp_risk_correct": par_brief.renewal_risk_level == gt["renewal_risk_level"],
        "blocker_total": blk_total,
        "crm_only_blocker_hits": crm_blk_hits,
        "parallel_mcp_blocker_hits": par_blk_hits,
        "billing_total": bill_total,
        "crm_only_billing_hits": crm_bill_hits,
        "parallel_mcp_billing_hits": par_bill_hits,
        "parallel_fetch_ms": par_brief.fetch_latency_ms,
        "sequential_fetch_ms": seq_fetch_ms,
        "parallel_llm_latency_ms": par_brief.llm_latency_ms,
        "parallel_e2e_ms": round(par_brief.fetch_latency_ms + par_brief.llm_latency_ms, 2),
        "sequential_e2e_ms": round(seq_fetch_ms + par_brief.llm_latency_ms, 2),
        "crm_only_llm_latency_ms": crm_brief.llm_latency_ms,
        "parallel_input_tokens": par_brief.input_tokens,
        "parallel_output_tokens": par_brief.output_tokens,
        "parallel_cost_usd": par_brief.cost_usd,
        "crm_only_input_tokens": crm_brief.input_tokens,
        "crm_only_output_tokens": crm_brief.output_tokens,
        "crm_only_cost_usd": crm_brief.cost_usd,
        "citations_total": par_brief.citation_verification.total_citations,
        "citations_verified": par_brief.citation_verification.verified_citations,
        "citations_unverified_refs": par_brief.citation_verification.unverified_refs,
        "recommended_actions": [a.model_dump() for a in par_brief.recommended_actions],
        "parallel_mcp_raw_json": _to_raw_json(par_brief),
        "crm_only_raw_json": _to_raw_json(crm_brief),
    }


def simulate_crm_retry_storm(traces: list[dict[str, Any]]) -> dict[str, Any]:
    """Replay every recommended CRM action plus a 20% duplicate webhook/API retry storm."""
    rng = random.Random(42)
    with tempfile.NamedTemporaryFile(suffix=".db") as tmp:
        store = CRMStore(db_path=tmp.name, data_path=DATA_PATH)
        initial_tasks = []
        for tr in traces:
            for act in tr.get("recommended_actions", []):
                initial_tasks.append((tr["account_id"], act))

        created = 0
        already_synced = 0
        retry_calls = 0
        duplicate_rows = 0

        # Track unique (account_id, call_id, normalized_title)
        seen_keys: set[str] = set()
        for acc_id, act in initial_tasks:
            res = store.sync_crm_followup_task(
                account_id=acc_id,
                call_id=act["call_id"],
                action_title=act["action_title"],
                owner=act["owner"],
                due_date=act["due_date"],
                rationale=act["rationale"],
                evidence_refs=[act.get("evidence_ref", "")] if act.get("evidence_ref") else [],
            )
            if res["status"] == "created":
                created += 1
            else:
                already_synced += 1
            seen_keys.add(res["idempotency_key"])

            # 20% simulated webhook/API retry (guaranteed deterministic >=20% retry volume)
            if rng.random() < 0.25:
                retry_calls += 1
                retry_res = store.sync_crm_followup_task(
                    account_id=acc_id,
                    call_id=act["call_id"],
                    action_title=act["action_title"],
                    owner=act["owner"],
                    due_date=act["due_date"],
                    rationale=act["rationale"],
                )
                if retry_res["status"] == "created":
                    duplicate_rows += 1
                else:
                    already_synced += 1

        # Guarantee exact 20%+ retry coverage even if random draw was slightly lower
        min_retries = max(1, math.ceil(len(initial_tasks) * 0.20))
        idx = 0
        while retry_calls < min_retries and initial_tasks:
            acc_id, act = initial_tasks[idx % len(initial_tasks)]
            idx += 1
            retry_calls += 1
            retry_res = store.sync_crm_followup_task(
                account_id=acc_id,
                call_id=act["call_id"],
                action_title=act["action_title"],
                owner=act["owner"],
                due_date=act["due_date"],
                rationale=act["rationale"],
            )
            if retry_res["status"] == "created":
                duplicate_rows += 1
            else:
                already_synced += 1

        return {
            "unique_actions_synced": len(seen_keys),
            "initial_writes_created": created,
            "simulated_webhook_retries": retry_calls,
            "retry_rate_pct": round((retry_calls / max(1, len(initial_tasks))) * 100.0, 1),
            "retries_blocked_as_already_synced": already_synced,
            "duplicate_crm_writes": duplicate_rows,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run 25-account live AWS Bedrock benchmark")
    parser.add_argument("--max-workers", type=int, default=2)
    parser.add_argument("--pace-sec", type=float, default=0.25)
    parser.add_argument("--resume", action="store_true", help="Resume from existing JSONL traces")
    args = parser.parse_args()

    payload = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    accounts = payload["accounts"]

    crm_store = CRMStore(data_path=DATA_PATH)
    transcripts_store = TranscriptsStore(data_path=DATA_PATH)
    billing_store = BillingStore(data_path=DATA_PATH)
    bedrock_client = BedrockClient()
    orchestrator = DealPrepOrchestrator(
        crm_store=crm_store,
        transcripts_store=transcripts_store,
        billing_store=billing_store,
        bedrock_client=bedrock_client,
        connector_delays_ms=DEFAULT_CONNECTOR_DELAYS_MS,
    )

    TRACES_PATH.parent.mkdir(parents=True, exist_ok=True)
    completed_by_id: dict[str, dict[str, Any]] = {}
    if args.resume and TRACES_PATH.exists():
        for line in TRACES_PATH.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                completed_by_id[rec["account_id"]] = rec
    else:
        TRACES_PATH.write_text("", encoding="utf-8")

    pending = [acc for acc in accounts if acc["account_id"] not in completed_by_id]
    print(
        f"Starting LIVE AWS Bedrock benchmark across {len(accounts)} accounts "
        f"(pending={len(pending)}, model={CLAUDE_HAIKU_MODEL_ID}, max_workers={args.max_workers})...",
        flush=True,
    )
    t_start = time.perf_counter()
    write_lock = threading.Lock()

    with ThreadPoolExecutor(max_workers=args.max_workers) as pool:
        futs = {
            pool.submit(evaluate_single_account, acc, orchestrator, args.pace_sec): acc["account_id"]
            for acc in pending
        }
        done_count = len(completed_by_id)
        for fut in as_completed(futs):
            res = fut.result()
            done_count += 1
            with write_lock:
                completed_by_id[res["account_id"]] = res
                with TRACES_PATH.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(res) + "\n")
            print(
                f"[{done_count:02d}/{len(accounts)}] {res['account_id']} ({res['account_name']}) | "
                f"Blockers CRM={res['crm_only_blocker_hits']}/{res['blocker_total']} "
                f"vs MCP={res['parallel_mcp_blocker_hits']}/{res['blocker_total']} | "
                f"Citations={res['citations_verified']}/{res['citations_total']} | "
                f"Fetch Par={res['parallel_fetch_ms']:.0f}ms Seq={res['sequential_fetch_ms']:.0f}ms | "
                f"LLM={res['parallel_llm_latency_ms']:.0f}ms",
                flush=True,
            )

    traces = sorted(completed_by_id.values(), key=lambda r: r["account_id"])
    with TRACES_PATH.open("w", encoding="utf-8") as fh:
        for tr in traces:
            fh.write(json.dumps(tr) + "\n")

    retry_stats = simulate_crm_retry_storm(traces)

    total_blockers = sum(r["blocker_total"] for r in traces)
    crm_blk_hits = sum(r["crm_only_blocker_hits"] for r in traces)
    par_blk_hits = sum(r["parallel_mcp_blocker_hits"] for r in traces)

    total_billing = sum(r["billing_total"] for r in traces)
    crm_bill_hits = sum(r["crm_only_billing_hits"] for r in traces)
    par_bill_hits = sum(r["parallel_mcp_billing_hits"] for r in traces)

    crm_risk_ok = sum(1 for r in traces if r["crm_only_risk_correct"])
    par_risk_ok = sum(1 for r in traces if r["parallel_mcp_risk_correct"])

    cit_total = sum(r["citations_total"] for r in traces)
    cit_verified = sum(r["citations_verified"] for r in traces)

    par_fetch_list = [r["parallel_fetch_ms"] for r in traces]
    seq_fetch_list = [r["sequential_fetch_ms"] for r in traces]
    par_e2e_list = [r["parallel_e2e_ms"] for r in traces]
    seq_e2e_list = [r["sequential_e2e_ms"] for r in traces]
    llm_lat_list = [r["parallel_llm_latency_ms"] for r in traces]

    total_cost_parallel = round(sum(r["parallel_cost_usd"] for r in traces), 4)
    total_cost_crm = round(sum(r["crm_only_cost_usd"] for r in traces), 4)
    total_live_spend = round(total_cost_parallel + total_cost_crm, 4)

    summary = {
        "benchmark_name": "revenue-deal-prep-25-accounts-live-bedrock",
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "execution_mode": "100%_live_aws_bedrock",
        "aws_region": bedrock_client.region,
        "model_display": "Claude Haiku 4.5 (AWS Bedrock)",
        "model_id": CLAUDE_HAIKU_MODEL_ID,
        "accounts_evaluated": len(traces),
        "wall_clock_seconds": round(time.perf_counter() - t_start, 2),
        "metrics": {
            "blocker_recall_crm_only_pct": round((crm_blk_hits / max(1, total_blockers)) * 100.0, 1),
            "blocker_recall_parallel_mcp_pct": round((par_blk_hits / max(1, total_blockers)) * 100.0, 1),
            "blocker_recall_delta_pp": round(((par_blk_hits - crm_blk_hits) / max(1, total_blockers)) * 100.0, 1),
            "blocker_hits_crm_only": f"{crm_blk_hits}/{total_blockers}",
            "blocker_hits_parallel_mcp": f"{par_blk_hits}/{total_blockers}",
            "billing_anomaly_recall_crm_only_pct": round((crm_bill_hits / max(1, total_billing)) * 100.0, 1),
            "billing_anomaly_recall_parallel_mcp_pct": round((par_bill_hits / max(1, total_billing)) * 100.0, 1),
            "renewal_risk_accuracy_crm_only_pct": round((crm_risk_ok / len(traces)) * 100.0, 1),
            "renewal_risk_accuracy_parallel_mcp_pct": round((par_risk_ok / len(traces)) * 100.0, 1),
            "citation_verification_rate_pct": round((cit_verified / max(1, cit_total)) * 100.0, 1),
            "citations_verified": f"{cit_verified}/{cit_total}",
            "parallel_fetch_p50_ms": percentile(par_fetch_list, 50),
            "parallel_fetch_p95_ms": percentile(par_fetch_list, 95),
            "sequential_fetch_p50_ms": percentile(seq_fetch_list, 50),
            "sequential_fetch_p95_ms": percentile(seq_fetch_list, 95),
            "fetch_speedup_ratio": round(
                percentile(seq_fetch_list, 95) / max(1.0, percentile(par_fetch_list, 95)), 2
            ),
            "llm_latency_p50_ms": percentile(llm_lat_list, 50),
            "llm_latency_p95_ms": percentile(llm_lat_list, 95),
            "parallel_e2e_p50_ms": percentile(par_e2e_list, 50),
            "parallel_e2e_p95_ms": percentile(par_e2e_list, 95),
            "sequential_e2e_p50_ms": percentile(seq_e2e_list, 50),
            "sequential_e2e_p95_ms": percentile(seq_e2e_list, 95),
            "e2e_p95_saved_ms": round(percentile(seq_e2e_list, 95) - percentile(par_e2e_list, 95), 2),
            "duplicate_crm_writes_under_retries": retry_stats["duplicate_crm_writes"],
            "avg_cost_per_brief_usd": round(total_cost_parallel / len(traces), 5),
            "total_live_bedrock_spend_usd": total_live_spend,
        },
        "crm_idempotency_stress_test": retry_stats,
        "per_account_summary": [
            {
                "account_id": r["account_id"],
                "account_name": r["account_name"],
                "expected_risk": r["expected_risk"],
                "crm_only_risk": r["crm_only_risk"],
                "parallel_mcp_risk": r["parallel_mcp_risk"],
                "blocker_recall_crm": f"{r['crm_only_blocker_hits']}/{r['blocker_total']}",
                "blocker_recall_mcp": f"{r['parallel_mcp_blocker_hits']}/{r['blocker_total']}",
                "citations_verified": f"{r['citations_verified']}/{r['citations_total']}",
                "parallel_fetch_ms": r["parallel_fetch_ms"],
                "sequential_fetch_ms": r["sequential_fetch_ms"],
                "parallel_e2e_ms": r["parallel_e2e_ms"],
                "cost_usd": r["parallel_cost_usd"],
            }
            for r in traces
        ],
    }

    RESULTS_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("\n=== LIVE 25-ACCOUNT BEDROCK BENCHMARK COMPLETE ===")
    print(json.dumps(summary["metrics"], indent=2))
    print(json.dumps(retry_stats, indent=2))


if __name__ == "__main__":
    main()
