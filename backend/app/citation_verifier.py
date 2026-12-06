"""Deterministic Citation Link Verifier for DealBrief synthesis.

Verifies every evidence_ref ([MM:SS], INV-xxxx, LOG-xxxx, OPP-xxxx) against the
exact records fetched from crm_mcp, transcripts_mcp, and billing_mcp before
rendering to the UI or syncing follow-up actions to CRM.
"""

from __future__ import annotations

import re
from typing import Any

from backend.app.schemas import (
    BillingAnomaly,
    CitationVerificationReport,
    CommercialRisk,
    TechnicalBlocker,
)

TIMESTAMP_RE = re.compile(r"\[?\b(\d{1,2}:\d{2})\b\]?")
ID_RE = re.compile(r"\b((?:INV|LOG|OPP|CALL|TSK)-[A-Z0-9-]+)\b", re.IGNORECASE)


def build_evidence_index(
    crm_data: dict[str, Any] | None,
    transcripts_data: dict[str, Any] | None,
    billing_data: dict[str, Any] | None,
) -> dict[str, dict[str, str]]:
    """Build exact canonical lookup map from evidence_ref -> {source, excerpt}."""
    index: dict[str, dict[str, str]] = {}

    if crm_data and crm_data.get("found"):
        opp = crm_data.get("opportunity") or {}
        if opp.get("opportunity_id"):
            oid = opp["opportunity_id"].upper()
            index[oid] = {
                "source": "crm_mcp",
                "excerpt": f"{opp.get('opportunity_name', '')} ({opp.get('stage', '')}, ${opp.get('amount_usd', 0):,}): {opp.get('crm_notes', '')}",
            }
        for task in crm_data.get("open_tasks", []):
            tid = str(task.get("task_id", "")).upper()
            if tid:
                index[tid] = {
                    "source": "crm_mcp",
                    "excerpt": f"Open CRM task ({task.get('owner', '')}, due {task.get('due_date', '')}): {task.get('action_title', '')}",
                }

    if transcripts_data and transcripts_data.get("found"):
        for call in transcripts_data.get("calls", []):
            call_id = call.get("call_id", "")
            call_title = call.get("title", "")
            if call_id:
                index[call_id.upper()] = {
                    "source": "transcripts_mcp",
                    "excerpt": f"{call_title} ({call.get('date', '')})",
                }
            for turn in call.get("turns", []):
                ts = str(turn.get("ts", "")).strip()
                if not ts:
                    continue
                norm_ts = ts if ts.startswith("[") else f"[{ts}]"
                index[norm_ts] = {
                    "source": "transcripts_mcp",
                    "excerpt": f"{call_id} {norm_ts} {turn.get('speaker', '')}: \"{turn.get('text', '')}\"",
                }

    if billing_data and billing_data.get("found"):
        for inv in billing_data.get("invoices", []):
            iid = str(inv.get("invoice_id", "")).upper()
            if iid:
                index[iid] = {
                    "source": "billing_mcp",
                    "excerpt": f"{iid} (${inv.get('amount_usd', 0):,}, {inv.get('status', '')}, due {inv.get('due_date', '')}): {inv.get('notes', '')}",
                }
        for lg in billing_data.get("api_logs", []):
            lid = str(lg.get("log_id", "")).upper()
            if lid:
                index[lid] = {
                    "source": "billing_mcp",
                    "excerpt": f"{lid} ({lg.get('endpoint', '')}, HTTP {lg.get('status_code', '')}, {lg.get('error_count_24h', 0)} errors/24h): {lg.get('message', '')}",
                }

    return index


def resolve_evidence_ref(
    raw_ref: str, evidence_index: dict[str, dict[str, str]]
) -> tuple[bool, str, str]:
    """Check if raw_ref matches any fetched evidence ID or [MM:SS] timestamp."""
    if not raw_ref:
        return False, "", ""

    cleaned = raw_ref.strip()
    upper = cleaned.upper()
    if cleaned in evidence_index:
        return True, cleaned, evidence_index[cleaned]["excerpt"]
    if upper in evidence_index:
        return True, upper, evidence_index[upper]["excerpt"]

    # Check extracted [MM:SS] timestamps (normalize 4:08 -> [04:08])
    for match in TIMESTAMP_RE.finditer(cleaned):
        mm_ss = match.group(1)
        parts = mm_ss.split(":")
        padded = f"[{int(parts[0]):02d}:{parts[1]}]"
        unpadded = f"[{mm_ss}]"
        for cand in (padded, unpadded):
            if cand in evidence_index:
                return True, cand, evidence_index[cand]["excerpt"]

    # Check extracted INV-xxx / LOG-xxx / OPP-xxx / CALL-xxx IDs
    for match in ID_RE.finditer(cleaned):
        token = match.group(1).upper()
        if token in evidence_index:
            return True, token, evidence_index[token]["excerpt"]

    return False, cleaned, ""


def verify_citations(
    technical_blockers: list[TechnicalBlocker],
    billing_anomalies: list[BillingAnomaly],
    commercial_risks: list[CommercialRisk],
    evidence_index: dict[str, dict[str, str]],
) -> CitationVerificationReport:
    """Verify every evidence_ref in place and return strict verification stats."""
    total = 0
    verified = 0
    unverified_refs: list[str] = []

    for item in technical_blockers:
        total += 1
        ok, canonical_ref, excerpt = resolve_evidence_ref(item.evidence_ref, evidence_index)
        item.verified = ok
        if ok:
            item.evidence_ref = canonical_ref
            item.evidence_excerpt = excerpt
            verified += 1
        else:
            unverified_refs.append(item.evidence_ref)

    for item in billing_anomalies:
        total += 1
        ok, canonical_ref, excerpt = resolve_evidence_ref(item.evidence_ref, evidence_index)
        item.verified = ok
        if ok:
            item.evidence_ref = canonical_ref
            item.evidence_excerpt = excerpt
            verified += 1
        else:
            unverified_refs.append(item.evidence_ref)

    for item in commercial_risks:
        total += 1
        ok, canonical_ref, excerpt = resolve_evidence_ref(item.evidence_ref, evidence_index)
        item.verified = ok
        if ok:
            item.evidence_ref = canonical_ref
            item.evidence_excerpt = excerpt
            verified += 1
        else:
            unverified_refs.append(item.evidence_ref)

    unverified = total - verified
    rate = round((verified / total) * 100.0, 1) if total > 0 else 100.0
    return CitationVerificationReport(
        total_citations=total,
        verified_citations=verified,
        unverified_citations=unverified,
        verification_rate_pct=rate,
        unverified_refs=unverified_refs,
    )
