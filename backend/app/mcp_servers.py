"""Three separate enterprise FastMCP servers: crm_mcp, transcripts_mcp, and billing_mcp.

Run individually over stdio/SSE with:
  fastmcp run backend/app/mcp_servers.py:crm_mcp
  fastmcp run backend/app/mcp_servers.py:transcripts_mcp
  fastmcp run backend/app/mcp_servers.py:billing_mcp
"""

from __future__ import annotations

from typing import Any, Callable, Optional

from backend.app.connectors.billing_store import BillingStore
from backend.app.connectors.crm_store import CRMStore
from backend.app.connectors.transcripts_store import TranscriptsStore

try:
    from fastmcp import FastMCP  # type: ignore
except ImportError:  # Slim Lambda runtime fallback when FastMCP transport isn't needed
    class FastMCP:  # type: ignore
        def __init__(self, name: str) -> None:
            self.name = name
            self._tools: dict[str, Callable[..., Any]] = {}

        def tool(self, fn: Optional[Callable[..., Any]] = None, **_kwargs: Any) -> Any:
            def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
                self._tools[func.__name__] = func
                return func

            return decorator(fn) if fn is not None else decorator


# Shared default store instances
_crm_store = CRMStore()
_transcripts_store = TranscriptsStore()
_billing_store = BillingStore()

# ---------------------------------------------------------------------------
# 1. Salesforce-style CRM MCP Server (Read + Idempotent Write)
# ---------------------------------------------------------------------------
crm_mcp = FastMCP("crm_mcp")


@crm_mcp.tool
def get_account_opportunity(account_id: str) -> dict[str, Any]:
    """Fetch account profile, active renewal opportunity, and CRM notes from Salesforce."""
    record = _crm_store.get_account_opportunity(account_id)
    if record is None:
        return {"account_id": account_id, "found": False, "error": "Account not found in CRM"}
    return {"account_id": account_id, "found": True, **record}


@crm_mcp.tool
def list_open_tasks(account_id: str) -> dict[str, Any]:
    """List open CRM follow-up tasks for an account."""
    tasks = _crm_store.list_open_tasks(account_id)
    return {"account_id": account_id, "count": len(tasks), "tasks": tasks}


@crm_mcp.tool
def sync_crm_followup_task(
    account_id: str,
    call_id: str,
    action_title: str,
    owner: str,
    due_date: str,
    rationale: str,
) -> dict[str, Any]:
    """Idempotently create a CRM follow-up task guarded by UNIQUE(idempotency_key)."""
    return _crm_store.sync_crm_followup_task(
        account_id=account_id,
        call_id=call_id,
        action_title=action_title,
        owner=owner,
        due_date=due_date,
        rationale=rationale,
    )


# ---------------------------------------------------------------------------
# 2. Gong-style Call Transcripts MCP Server (Read-Only)
# ---------------------------------------------------------------------------
transcripts_mcp = FastMCP("transcripts_mcp")


@transcripts_mcp.tool
def get_call_transcripts(account_id: str) -> dict[str, Any]:
    """Fetch timestamped [MM:SS] discovery call transcripts for an account."""
    return _transcripts_store.get_call_transcripts(account_id)


# ---------------------------------------------------------------------------
# 3. Stripe-style Usage & Billing Ledger MCP Server (Read-Only)
# ---------------------------------------------------------------------------
billing_mcp = FastMCP("billing_mcp")


@billing_mcp.tool
def get_billing_and_api_logs(account_id: str) -> dict[str, Any]:
    """Fetch Stripe-style invoices (INV-xxx), webhook retries, and API 4xx/5xx logs (LOG-xxx)."""
    return _billing_store.get_billing_and_api_logs(account_id)


def get_mcp_registry_metadata() -> dict[str, Any]:
    """Return structured metadata for all 3 FastMCP connector servers."""
    return {
        "servers": [
            {
                "name": "crm_mcp",
                "system": "Salesforce CRM (PostgreSQL / SQLite parity)",
                "read_tools": ["get_account_opportunity", "list_open_tasks"],
                "write_tools": ["sync_crm_followup_task (idempotent)"],
            },
            {
                "name": "transcripts_mcp",
                "system": "Gong Discovery Call Transcripts",
                "read_tools": ["get_call_transcripts"],
                "write_tools": [],
            },
            {
                "name": "billing_mcp",
                "system": "Stripe Billing & API Telemetry Ledger",
                "read_tools": ["get_billing_and_api_logs"],
                "write_tools": [],
            },
        ]
    }
