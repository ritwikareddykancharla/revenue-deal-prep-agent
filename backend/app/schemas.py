"""Strict Pydantic v2 schemas for Revenue & Deal-Prep Agent."""

from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


class TechnicalBlocker(BaseModel):
    title: str = Field(..., description="Concise engineering or product blocker title")
    detail: str = Field(..., description="Specific technical impact on customer rollout or renewal")
    severity: Literal["high", "medium", "low"] = "high"
    source_connector: Literal["transcripts_mcp", "billing_mcp", "crm_mcp"] = "transcripts_mcp"
    evidence_ref: str = Field(
        ...,
        description="Exact citation ID from fetched context: [MM:SS], INV-xxxx, LOG-xxxx, or OPP-xxxx",
    )
    verified: bool = Field(default=False, description="Populated by deterministic CitationVerifier")
    evidence_excerpt: str = Field(default="", description="Resolved quote or log snippet for UI card")


class BillingAnomaly(BaseModel):
    evidence_ref: str = Field(..., description="Exact INV-xxxx or LOG-xxxx identifier")
    category: Literal["past_due_invoice", "disputed_charge", "api_error_spike", "webhook_retry_storm", "usage_gap"]
    summary: str = Field(..., description="Measured billing or API anomaly summary")
    verified: bool = Field(default=False)
    evidence_excerpt: str = Field(default="")


class CommercialRisk(BaseModel):
    summary: str = Field(..., description="Concrete renewal, pricing, competitor, or legal risk")
    evidence_ref: str = Field(..., description="Exact [MM:SS], INV-xxxx, or OPP-xxxx citation")
    verified: bool = Field(default=False)
    evidence_excerpt: str = Field(default="")


class RecommendedAction(BaseModel):
    action_title: str = Field(..., description="Specific follow-up task title suitable for CRM sync")
    owner: str = Field(..., description="Named AE, SE, or Finance owner")
    due_date: str = Field(..., description="ISO date YYYY-MM-DD")
    call_id: str = Field(..., description="Originating discovery call ID for deterministic idempotency")
    rationale: str = Field(..., description="Why this action unblocks the renewal")
    evidence_ref: str = Field(default="", description="Supporting [MM:SS], INV-xxxx, or LOG-xxxx ref")


class ConnectorTiming(BaseModel):
    connector: Literal["crm_mcp", "transcripts_mcp", "billing_mcp"]
    status: Literal["ok", "timeout", "error", "not_found"]
    latency_ms: float
    records_fetched: int = 0
    error: Optional[str] = None


class CitationVerificationReport(BaseModel):
    total_citations: int
    verified_citations: int
    unverified_citations: int
    verification_rate_pct: float
    unverified_refs: list[str] = Field(default_factory=list)


class DealBrief(BaseModel):
    account_id: str
    account_name: str
    renewal_date: str = ""
    annual_recurring_usd: int = 0
    stage: str = ""
    renewal_risk_level: Literal["high", "medium", "low"]
    executive_summary: str
    technical_blockers: list[TechnicalBlocker] = Field(default_factory=list)
    billing_anomalies: list[BillingAnomaly] = Field(default_factory=list)
    commercial_risks: list[CommercialRisk] = Field(default_factory=list)
    recommended_actions: list[RecommendedAction] = Field(default_factory=list)
    slack_markdown: str = ""
    slack_block_kit: dict[str, Any] = Field(default_factory=dict)
    connector_timings: list[ConnectorTiming] = Field(default_factory=list)
    degraded_connectors: list[str] = Field(default_factory=list)
    fetch_mode: Literal["parallel", "sequential", "crm_only"] = "parallel"
    fetch_latency_ms: float = 0.0
    llm_latency_ms: float = 0.0
    total_latency_ms: float = 0.0
    citation_verification: CitationVerificationReport = Field(
        default_factory=lambda: CitationVerificationReport(
            total_citations=0,
            verified_citations=0,
            unverified_citations=0,
            verification_rate_pct=100.0,
        )
    )
    model_used: str = "Claude Haiku 4.5 (AWS Bedrock)"
    execution_mode: str = "live_aws_bedrock"
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


class SyncTaskRequest(BaseModel):
    account_id: str
    call_id: str
    action_title: str
    owner: str
    due_date: str
    rationale: str
    evidence_refs: list[str] = Field(default_factory=list)
    simulate_retries: int = Field(default=1, ge=1, le=5)


class SyncTaskAttempt(BaseModel):
    attempt: int
    status: Literal["created", "already_synced"]
    task_id: str
    idempotency_key: str


class SyncTaskResponse(BaseModel):
    account_id: str
    call_id: str
    action_title: str
    idempotency_key: str
    final_status: Literal["created", "already_synced"]
    task_id: str
    attempts_executed: int
    new_rows_inserted: int
    duplicate_rows_created: int
    total_open_tasks_for_account: int
    attempts: list[SyncTaskAttempt]
