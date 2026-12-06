"""Stripe-style usage, invoice, and API/webhook error ledger store."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATA_PATH = REPO_ROOT / "data" / "accounts_25.json"


class BillingStore:
    """Read-only Stripe-style billing invoices & API error log connector store."""

    def __init__(self, data_path: Optional[Path] = None) -> None:
        self.data_path = data_path or DEFAULT_DATA_PATH
        self._by_account: dict[str, dict[str, Any]] = {}
        self._load()

    def _load(self) -> None:
        if not self.data_path.exists():
            return
        payload = json.loads(self.data_path.read_text(encoding="utf-8"))
        for acc in payload.get("accounts", []):
            billing = dict(acc.get("billing", {}))
            billing["contracted_seats"] = acc.get("contracted_seats", 0)
            billing["active_seats"] = acc.get("active_seats", 0)
            self._by_account[acc["account_id"]] = billing

    def get_billing_and_api_logs(self, account_id: str) -> dict[str, Any]:
        billing = self._by_account.get(account_id)
        if billing is None:
            return {
                "account_id": account_id,
                "found": False,
                "invoices": [],
                "api_logs": [],
                "valid_ids": [],
            }
        invoices = billing.get("invoices", [])
        api_logs = billing.get("api_logs", [])
        valid_ids = [inv["invoice_id"] for inv in invoices if "invoice_id" in inv] + [
            lg["log_id"] for lg in api_logs if "log_id" in lg
        ]
        contracted = int(billing.get("contracted_seats", 0))
        active = int(billing.get("active_seats", 0))
        utilization_pct = round((active / contracted) * 100.0, 1) if contracted else 0.0
        return {
            "account_id": account_id,
            "found": True,
            "invoices": invoices,
            "api_logs": api_logs,
            "usage_summary": {
                "contracted_seats": contracted,
                "active_seats": active,
                "seat_utilization_pct": utilization_pct,
                "api_error_rate_pct": billing.get("api_error_rate_pct", 0.0),
                "webhook_retry_rate_pct": billing.get("webhook_retry_rate_pct", 0.0),
            },
            "valid_ids": valid_ids,
        }
