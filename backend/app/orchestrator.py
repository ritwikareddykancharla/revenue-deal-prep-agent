"""Parallel vs. Sequential Multi-MCP Deal-Prep Orchestrator.

Pulls CRM (crm_mcp), Call Transcripts (transcripts_mcp), and Billing/API Logs
(billing_mcp) concurrently via asyncio.gather with per-connector timeout handling
and graceful partial degradation, synthesizes a cited DealBrief on AWS Bedrock
Claude Haiku 4.5, runs deterministic Citation Link Verification, and produces a
ready-to-post Slack Block-Kit + Markdown summary.
"""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any, Literal, Optional

from backend.app.bedrock_client import BedrockClient
from backend.app.citation_verifier import build_evidence_index, verify_citations
from backend.app.connectors.billing_store import BillingStore
from backend.app.connectors.crm_store import CRMStore
from backend.app.connectors.transcripts_store import TranscriptsStore
from backend.app.schemas import (
    BillingAnomaly,
    CommercialRisk,
    ConnectorTiming,
    DealBrief,
    RecommendedAction,
    TechnicalBlocker,
)

# Realistic controlled per-connector network I/O timings (ms) for parallel vs sequential measurement
DEFAULT_CONNECTOR_DELAYS_MS: dict[str, float] = {
    "crm_mcp": 135.0,
    "transcripts_mcp": 245.0,
    "billing_mcp": 195.0,
}

SYSTEM_PROMPT = """You are a senior revenue operations and solutions engineering deal-prep analyst.
Given fetched records from up to three enterprise systems (CRM, discovery call transcripts with [MM:SS] timestamps, and Stripe-style billing invoices INV-xxxx plus API/webhook logs LOG-xxxx), synthesize a concise, factual DealBrief JSON object.

STRICT RULES:
1. Return ONLY a valid JSON object matching the exact schema below—no markdown fences or commentary.
2. Every technical_blocker, billing_anomaly, and commercial_risk MUST cite an exact evidence_ref that literally appears in the provided context:
   - Use exact [MM:SS] timestamp from a call transcript (e.g. "[06:40]")
   - Or exact invoice ID (e.g. "INV-4801")
   - Or exact log ID (e.g. "LOG-8801")
   - Or exact opportunity ID (e.g. "OPP-9001") when only CRM data is available.
3. NEVER invent timestamps, invoice IDs, log IDs, or numbers that are not present in the context.
4. Keep technical_blockers focused on concrete engineering/product blockers (API errors, webhooks, SSO/SCIM, residency, compliance, latency, billing bugs).
5. Include 2 to 4 concrete recommended_actions with realistic owner names from the CRM record, ISO due_date, call_id from transcripts (or "CRM-SYNC" if transcripts unavailable), and rationale.

Required JSON schema:
{
  "renewal_risk_level": "high" | "medium" | "low",
  "executive_summary": "2-3 deadpan factual sentences summarizing deal status and what is actually blocked.",
  "technical_blockers": [
    {
      "title": "short title",
      "detail": "specific technical detail",
      "severity": "high" | "medium" | "low",
      "source_connector": "transcripts_mcp" | "billing_mcp" | "crm_mcp",
      "evidence_ref": "[MM:SS] or INV-xxxx or LOG-xxxx or OPP-xxxx"
    }
  ],
  "billing_anomalies": [
    {
      "evidence_ref": "INV-xxxx or LOG-xxxx",
      "category": "past_due_invoice" | "disputed_charge" | "api_error_spike" | "webhook_retry_storm" | "usage_gap",
      "summary": "concise factual anomaly summary"
    }
  ],
  "commercial_risks": [
    {
      "summary": "concise renewal/pricing/competitor/legal risk",
      "evidence_ref": "[MM:SS] or INV-xxxx or OPP-xxxx"
    }
  ],
  "recommended_actions": [
    {
      "action_title": "clear imperative task title",
      "owner": "owner name",
      "due_date": "YYYY-MM-DD",
      "call_id": "CALL-xxxx-A or CRM-SYNC",
      "rationale": "why this unblocks the deal",
      "evidence_ref": "[MM:SS] or INV-xxxx or LOG-xxxx"
    }
  ]
}"""


def build_slack_exports(brief: DealBrief) -> tuple[str, dict[str, Any]]:
    """Build crisp Slack Markdown and Slack Block-Kit payload for #deal-room."""
    risk_badge = {"high": "HIGH RISK", "medium": "MEDIUM RISK", "low": "LOW RISK"}[
        brief.renewal_risk_level
    ]
    blocker_lines = [
        f"- *{b.title}* (`{b.evidence_ref}`{' verified' if b.verified else ' unverified'}): {b.detail}"
        for b in brief.technical_blockers
    ] or ["- None detected in fetched sources."]
    billing_lines = [
        f"- `{a.evidence_ref}` ({a.category}): {a.summary}"
        for a in brief.billing_anomalies
    ] or ["- No billing or API anomalies flagged."]
    action_lines = [
        f"- [{a.owner} | due {a.due_date}] {a.action_title} (`{a.call_id}`)"
        for a in brief.recommended_actions
    ]

    md_parts = [
        f"*Deal Prep Brief — {brief.account_name}* (`{brief.account_id}` | ${brief.annual_recurring_usd:,} ARR | {risk_badge})",
        f"> {brief.executive_summary}",
        "",
        "*Technical Blockers*",
        *blocker_lines,
        "",
        "*Billing & API Anomalies*",
        *billing_lines,
        "",
        "*Recommended Follow-Up Actions*",
        *action_lines,
        "",
        f"_Citations verified: {brief.citation_verification.verified_citations}/{brief.citation_verification.total_citations} ({brief.citation_verification.verification_rate_pct}%) | Fetch: {brief.fetch_mode} ({brief.fetch_latency_ms:.0f} ms)_",
    ]
    slack_md = "\n".join(md_parts)

    block_kit = {
        "blocks": [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": f"Deal Brief: {brief.account_name} ({risk_badge})",
                },
            },
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*Account ID:*\n`{brief.account_id}`"},
                    {"type": "mrkdwn", "text": f"*ARR / Renewal:*\n${brief.annual_recurring_usd:,} · {brief.renewal_date}"},
                    {"type": "mrkdwn", "text": f"*Stage:*\n{brief.stage or 'N/A'}"},
                    {
                        "type": "mrkdwn",
                        "text": f"*Citations Verified:*\n{brief.citation_verification.verified_citations}/{brief.citation_verification.total_citations} ({brief.citation_verification.verification_rate_pct}%)",
                    },
                ],
            },
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"*Summary*\n{brief.executive_summary}"},
            },
            {"type": "divider"},
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": "*Technical Blockers*\n" + "\n".join(blocker_lines)},
            },
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": "*Billing & API Anomalies*\n" + "\n".join(billing_lines)},
            },
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": "*Next Actions (CRM Sync Ready)*\n" + "\n".join(action_lines)},
            },
        ]
    }
    return slack_md, block_kit


class DealPrepOrchestrator:
    """Orchestrates parallel or sequential 3-connector MCP fetches and Bedrock DealBrief synthesis."""

    def __init__(
        self,
        crm_store: Optional[CRMStore] = None,
        transcripts_store: Optional[TranscriptsStore] = None,
        billing_store: Optional[BillingStore] = None,
        bedrock_client: Optional[BedrockClient] = None,
        connector_delays_ms: Optional[dict[str, float]] = None,
    ) -> None:
        self.crm_store = crm_store or CRMStore()
        self.transcripts_store = transcripts_store or TranscriptsStore()
        self.billing_store = billing_store or BillingStore()
        self.bedrock_client = bedrock_client or BedrockClient()
        self.connector_delays_ms = (
            dict(connector_delays_ms)
            if connector_delays_ms is not None
            else dict(DEFAULT_CONNECTOR_DELAYS_MS)
        )

    async def _fetch_single(
        self,
        connector: Literal["crm_mcp", "transcripts_mcp", "billing_mcp"],
        account_id: str,
        timeout_sec: float,
        simulate_timeout_connectors: set[str],
    ) -> tuple[Optional[dict[str, Any]], ConnectorTiming]:
        t0 = time.perf_counter()
        delay_ms = float(self.connector_delays_ms.get(connector, 0.0))

        async def _run() -> dict[str, Any]:
            if connector in simulate_timeout_connectors:
                await asyncio.sleep(timeout_sec + 0.5)
            elif delay_ms > 0:
                await asyncio.sleep(delay_ms / 1000.0)

            if connector == "crm_mcp":
                rec = self.crm_store.get_account_opportunity(account_id)
                if rec is None:
                    return {"account_id": account_id, "found": False}
                return {"account_id": account_id, "found": True, **rec}
            if connector == "transcripts_mcp":
                return self.transcripts_store.get_call_transcripts(account_id)
            return self.billing_store.get_billing_and_api_logs(account_id)

        try:
            data = await asyncio.wait_for(_run(), timeout=timeout_sec)
            elapsed = round((time.perf_counter() - t0) * 1000.0, 2)
            if not data.get("found"):
                return data, ConnectorTiming(
                    connector=connector,
                    status="not_found",
                    latency_ms=elapsed,
                    records_fetched=0,
                    error=f"No record for {account_id}",
                )
            if connector == "crm_mcp":
                records = 1 + (1 if data.get("opportunity") else 0) + len(data.get("open_tasks", []))
            elif connector == "transcripts_mcp":
                records = sum(len(c.get("turns", [])) for c in data.get("calls", []))
            else:
                records = len(data.get("invoices", [])) + len(data.get("api_logs", []))
            return data, ConnectorTiming(
                connector=connector,
                status="ok",
                latency_ms=elapsed,
                records_fetched=records,
            )
        except asyncio.TimeoutError:
            elapsed = round((time.perf_counter() - t0) * 1000.0, 2)
            return None, ConnectorTiming(
                connector=connector,
                status="timeout",
                latency_ms=elapsed,
                records_fetched=0,
                error=f"Connector exceeded {timeout_sec:.2f}s timeout; continuing with degraded context",
            )
        except Exception as exc:  # pragma: no cover
            elapsed = round((time.perf_counter() - t0) * 1000.0, 2)
            return None, ConnectorTiming(
                connector=connector,
                status="error",
                latency_ms=elapsed,
                records_fetched=0,
                error=str(exc),
            )

    async def fetch_connectors(
        self,
        account_id: str,
        fetch_mode: Literal["parallel", "sequential", "crm_only"] = "parallel",
        timeout_sec: float = 1.5,
        simulate_timeout_connectors: Optional[list[str]] = None,
    ) -> tuple[dict[str, Optional[dict[str, Any]]], list[ConnectorTiming], float]:
        sim_set = set(simulate_timeout_connectors or [])
        t0 = time.perf_counter()

        if fetch_mode == "crm_only":
            crm_data, crm_timing = await self._fetch_single("crm_mcp", account_id, timeout_sec, sim_set)
            elapsed = round((time.perf_counter() - t0) * 1000.0, 2)
            return (
                {"crm_mcp": crm_data, "transcripts_mcp": None, "billing_mcp": None},
                [crm_timing],
                elapsed,
            )

        connectors: list[Literal["crm_mcp", "transcripts_mcp", "billing_mcp"]] = [
            "crm_mcp",
            "transcripts_mcp",
            "billing_mcp",
        ]
        if fetch_mode == "parallel":
            results = await asyncio.gather(
                *[
                    self._fetch_single(conn, account_id, timeout_sec, sim_set)
                    for conn in connectors
                ]
            )
        else:
            results = []
            for conn in connectors:
                results.append(await self._fetch_single(conn, account_id, timeout_sec, sim_set))

        elapsed = round((time.perf_counter() - t0) * 1000.0, 2)
        payloads = {conn: res[0] for conn, res in zip(connectors, results)}
        timings = [res[1] for res in results]
        return payloads, timings, elapsed

    def _build_user_prompt(
        self,
        account_id: str,
        payloads: dict[str, Optional[dict[str, Any]]],
        degraded: list[str],
    ) -> str:
        sections = [f"Account ID: {account_id}"]
        if degraded:
            sections.append(f"NOTE: Unavailable/timed-out connectors: {', '.join(degraded)}")

        crm = payloads.get("crm_mcp")
        if crm and crm.get("found"):
            sections.append("=== CRM CONNECTOR (crm_mcp) ===\n" + json.dumps(crm, indent=2))
        else:
            sections.append("=== CRM CONNECTOR (crm_mcp) ===\nUnavailable or not found.")

        transcripts = payloads.get("transcripts_mcp")
        if transcripts and transcripts.get("found"):
            sections.append(
                "=== CALL TRANSCRIPTS CONNECTOR (transcripts_mcp) ===\n"
                + json.dumps(transcripts["calls"], indent=2)
            )
        elif transcripts is None:
            sections.append("=== CALL TRANSCRIPTS CONNECTOR (transcripts_mcp) ===\nNot fetched / unavailable.")

        billing = payloads.get("billing_mcp")
        if billing and billing.get("found"):
            sections.append(
                "=== BILLING & API LOGS CONNECTOR (billing_mcp) ===\n"
                + json.dumps(
                    {
                        "usage_summary": billing.get("usage_summary"),
                        "invoices": billing.get("invoices"),
                        "api_logs": billing.get("api_logs"),
                    },
                    indent=2,
                )
            )
        elif billing is None:
            sections.append("=== BILLING & API LOGS CONNECTOR (billing_mcp) ===\nNot fetched / unavailable.")

        sections.append("Synthesize the strict DealBrief JSON now using ONLY exact citations from the sections above.")
        return "\n\n".join(sections)

    async def generate_brief_async(
        self,
        account_id: str,
        fetch_mode: Literal["parallel", "sequential", "crm_only"] = "parallel",
        timeout_sec: float = 1.5,
        simulate_timeout_connectors: Optional[list[str]] = None,
    ) -> DealBrief:
        payloads, timings, fetch_ms = await self.fetch_connectors(
            account_id=account_id,
            fetch_mode=fetch_mode,
            timeout_sec=timeout_sec,
            simulate_timeout_connectors=simulate_timeout_connectors,
        )

        crm = payloads.get("crm_mcp")
        if (crm is None or not crm.get("found")) and all(
            (p is None or not p.get("found")) for p in payloads.values()
        ):
            raise KeyError(f"Account '{account_id}' was not found in any enterprise connector.")

        degraded = [t.connector for t in timings if t.status in ("timeout", "error")]
        user_prompt = self._build_user_prompt(account_id, payloads, degraded)

        # Only use recorded cache key when connectors are not artificially degraded
        cache_key = None if degraded else f"{account_id}:{fetch_mode}"
        llm_res = await asyncio.to_thread(
            self.bedrock_client.converse_json,
            SYSTEM_PROMPT,
            user_prompt,
            1600,
            0.0,
            cache_key,
        )
        parsed = llm_res.parsed_json

        acc_meta = (crm or {}).get("account") or {}
        opp_meta = (crm or {}).get("opportunity") or {}

        blockers = [
            TechnicalBlocker(
                title=str(b.get("title", "Technical blocker")),
                detail=str(b.get("detail", "")),
                severity=b.get("severity", "high")
                if b.get("severity") in ("high", "medium", "low")
                else "high",
                source_connector=b.get("source_connector", "transcripts_mcp")
                if b.get("source_connector") in ("transcripts_mcp", "billing_mcp", "crm_mcp")
                else "transcripts_mcp",
                evidence_ref=str(b.get("evidence_ref", "")),
            )
            for b in parsed.get("technical_blockers", [])
            if isinstance(b, dict)
        ]

        valid_cats = {
            "past_due_invoice",
            "disputed_charge",
            "api_error_spike",
            "webhook_retry_storm",
            "usage_gap",
        }
        anomalies = [
            BillingAnomaly(
                evidence_ref=str(a.get("evidence_ref", "")),
                category=a.get("category", "api_error_spike")
                if a.get("category") in valid_cats
                else "api_error_spike",
                summary=str(a.get("summary", "")),
            )
            for a in parsed.get("billing_anomalies", [])
            if isinstance(a, dict)
        ]

        risks = [
            CommercialRisk(
                summary=str(r.get("summary", "")),
                evidence_ref=str(r.get("evidence_ref", "")),
            )
            for r in parsed.get("commercial_risks", [])
            if isinstance(r, dict)
        ]

        default_call_id = "CRM-SYNC"
        transcripts = payloads.get("transcripts_mcp")
        if transcripts and transcripts.get("calls"):
            default_call_id = transcripts["calls"][0].get("call_id", "CRM-SYNC")

        actions = [
            RecommendedAction(
                action_title=str(a.get("action_title", "Follow up with customer engineering")),
                owner=str(a.get("owner") or acc_meta.get("se_owner") or "SE Owner"),
                due_date=str(a.get("due_date") or "2026-05-25"),
                call_id=str(a.get("call_id") or default_call_id),
                rationale=str(a.get("rationale") or ""),
                evidence_ref=str(a.get("evidence_ref") or ""),
            )
            for a in parsed.get("recommended_actions", [])
            if isinstance(a, dict)
        ]

        # Deterministic Citation Link Verification BEFORE rendering or CRM sync
        evidence_index = build_evidence_index(
            crm_data=payloads.get("crm_mcp"),
            transcripts_data=payloads.get("transcripts_mcp"),
            billing_data=payloads.get("billing_mcp"),
        )
        citation_report = verify_citations(
            technical_blockers=blockers,
            billing_anomalies=anomalies,
            commercial_risks=risks,
            evidence_index=evidence_index,
        )

        risk_level = parsed.get("renewal_risk_level", "medium")
        if risk_level not in ("high", "medium", "low"):
            risk_level = "medium"

        brief = DealBrief(
            account_id=account_id,
            account_name=str(acc_meta.get("account_name") or account_id),
            renewal_date=str(acc_meta.get("renewal_date") or ""),
            annual_recurring_usd=int(acc_meta.get("annual_recurring_usd") or 0),
            stage=str(opp_meta.get("stage") or ""),
            renewal_risk_level=risk_level,
            executive_summary=str(parsed.get("executive_summary") or ""),
            technical_blockers=blockers,
            billing_anomalies=anomalies,
            commercial_risks=risks,
            recommended_actions=actions,
            connector_timings=timings,
            degraded_connectors=degraded,
            fetch_mode=fetch_mode,
            fetch_latency_ms=fetch_ms,
            llm_latency_ms=llm_res.latency_ms,
            total_latency_ms=round(fetch_ms + llm_res.latency_ms, 2),
            citation_verification=citation_report,
            model_used="Claude Haiku 4.5 (AWS Bedrock)",
            execution_mode=llm_res.execution_mode,
            input_tokens=llm_res.input_tokens,
            output_tokens=llm_res.output_tokens,
            cost_usd=llm_res.cost_usd,
        )
        slack_md, block_kit = build_slack_exports(brief)
        brief.slack_markdown = slack_md
        brief.slack_block_kit = block_kit
        return brief

    def generate_brief(
        self,
        account_id: str,
        fetch_mode: Literal["parallel", "sequential", "crm_only"] = "parallel",
        timeout_sec: float = 1.5,
        simulate_timeout_connectors: Optional[list[str]] = None,
    ) -> DealBrief:
        return asyncio.run(
            self.generate_brief_async(
                account_id=account_id,
                fetch_mode=fetch_mode,
                timeout_sec=timeout_sec,
                simulate_timeout_connectors=simulate_timeout_connectors,
            )
        )
