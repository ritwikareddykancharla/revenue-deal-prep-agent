"""Salesforce-style CRM store with PostgreSQL DDL parity in SQLite.

Enforces UNIQUE(crm_tasks.idempotency_key) via INSERT ... ON CONFLICT(idempotency_key) DO NOTHING
so webhook or API retries never insert duplicate CRM follow-up tasks.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from pathlib import Path
from typing import Any, Optional

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATA_PATH = REPO_ROOT / "data" / "accounts_25.json"


def compute_idempotency_key(account_id: str, call_id: str, action_title: str) -> str:
    """Deterministic 24-hex idempotency key for CRM task write-back."""
    normalized = f"{account_id.strip()}:{call_id.strip()}:{action_title.lower().strip()}"
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:24]


class CRMStore:
    """SQLite-backed CRM store mirroring sql/schema.sql (PostgreSQL parity)."""

    def __init__(
        self,
        db_path: Optional[str | Path] = None,
        data_path: Optional[Path] = None,
    ) -> None:
        if db_path is None:
            if os.getenv("AWS_LAMBDA_FUNCTION_NAME"):
                db_path = Path("/tmp/deal_prep_crm.db")
            else:
                db_path = REPO_ROOT / ".deal_prep_crm.db"
        self.db_path = str(db_path)
        self.data_path = data_path or DEFAULT_DATA_PATH
        self._init_db()
        self._seed_if_empty()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS accounts (
                    account_id           TEXT PRIMARY KEY,
                    account_name         TEXT NOT NULL,
                    industry             TEXT NOT NULL,
                    segment              TEXT NOT NULL,
                    annual_recurring_usd INTEGER NOT NULL,
                    contracted_seats     INTEGER NOT NULL,
                    active_seats         INTEGER NOT NULL DEFAULT 0,
                    renewal_date         TEXT NOT NULL,
                    ae_owner             TEXT NOT NULL,
                    se_owner             TEXT NOT NULL,
                    region               TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS opportunities (
                    opportunity_id       TEXT PRIMARY KEY,
                    account_id           TEXT NOT NULL REFERENCES accounts(account_id) ON DELETE CASCADE,
                    opportunity_name     TEXT NOT NULL,
                    stage                TEXT NOT NULL,
                    amount_usd           INTEGER NOT NULL,
                    close_date           TEXT NOT NULL,
                    forecast_category    TEXT NOT NULL,
                    crm_notes            TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS crm_tasks (
                    task_id              TEXT PRIMARY KEY,
                    account_id           TEXT NOT NULL REFERENCES accounts(account_id) ON DELETE CASCADE,
                    call_id              TEXT NOT NULL,
                    action_title         TEXT NOT NULL,
                    owner                TEXT NOT NULL,
                    due_date             TEXT NOT NULL,
                    rationale            TEXT NOT NULL,
                    status               TEXT NOT NULL DEFAULT 'open',
                    idempotency_key      TEXT NOT NULL UNIQUE,
                    evidence_refs        TEXT NOT NULL DEFAULT '[]',
                    created_at           TEXT NOT NULL DEFAULT (datetime('now'))
                );

                CREATE INDEX IF NOT EXISTS idx_opp_account ON opportunities(account_id);
                CREATE INDEX IF NOT EXISTS idx_tasks_account ON crm_tasks(account_id);
                CREATE UNIQUE INDEX IF NOT EXISTS idx_tasks_idem ON crm_tasks(idempotency_key);
                """
            )

    def _seed_if_empty(self) -> None:
        if not self.data_path.exists():
            return
        with self._connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]
            if count > 0:
                return
            payload = json.loads(self.data_path.read_text(encoding="utf-8"))
            for acc in payload.get("accounts", []):
                conn.execute(
                    """
                    INSERT OR IGNORE INTO accounts (
                        account_id, account_name, industry, segment,
                        annual_recurring_usd, contracted_seats, active_seats,
                        renewal_date, ae_owner, se_owner, region
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        acc["account_id"],
                        acc["account_name"],
                        acc["industry"],
                        acc["segment"],
                        int(acc["annual_recurring_usd"]),
                        int(acc["contracted_seats"]),
                        int(acc.get("active_seats", 0)),
                        acc["renewal_date"],
                        acc["ae_owner"],
                        acc["se_owner"],
                        acc["region"],
                    ),
                )
                opp = acc["opportunity"]
                conn.execute(
                    """
                    INSERT OR IGNORE INTO opportunities (
                        opportunity_id, account_id, opportunity_name, stage,
                        amount_usd, close_date, forecast_category, crm_notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        opp["opportunity_id"],
                        acc["account_id"],
                        opp["opportunity_name"],
                        opp["stage"],
                        int(opp["amount_usd"]),
                        opp["close_date"],
                        opp["forecast_category"],
                        opp["crm_notes"],
                    ),
                )
                for task in acc.get("open_tasks", []):
                    idem = compute_idempotency_key(
                        acc["account_id"], task["call_id"], task["action_title"]
                    )
                    conn.execute(
                        """
                        INSERT INTO crm_tasks (
                            task_id, account_id, call_id, action_title, owner,
                            due_date, rationale, status, idempotency_key
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(idempotency_key) DO NOTHING
                        """,
                        (
                            task["task_id"],
                            acc["account_id"],
                            task["call_id"],
                            task["action_title"],
                            task["owner"],
                            task["due_date"],
                            task["rationale"],
                            task.get("status", "open"),
                            idem,
                        ),
                    )

    def list_accounts(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT a.*, o.opportunity_id, o.opportunity_name, o.stage,
                       o.amount_usd, o.close_date, o.forecast_category
                FROM accounts a
                LEFT JOIN opportunities o ON a.account_id = o.account_id
                ORDER BY a.account_id
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def get_account_opportunity(self, account_id: str) -> Optional[dict[str, Any]]:
        with self._connect() as conn:
            acc = conn.execute(
                "SELECT * FROM accounts WHERE account_id = ?", (account_id,)
            ).fetchone()
            if acc is None:
                return None
            opp = conn.execute(
                "SELECT * FROM opportunities WHERE account_id = ?", (account_id,)
            ).fetchone()
            tasks = self.list_open_tasks(account_id)
            return {
                "account": dict(acc),
                "opportunity": dict(opp) if opp else None,
                "open_tasks": tasks,
            }

    def list_open_tasks(self, account_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT task_id, account_id, call_id, action_title, owner,
                       due_date, rationale, status, idempotency_key, evidence_refs, created_at
                FROM crm_tasks
                WHERE account_id = ? AND status = 'open'
                ORDER BY created_at DESC, task_id ASC
                """,
                (account_id,),
            ).fetchall()
            results = []
            for r in rows:
                d = dict(r)
                try:
                    d["evidence_refs"] = json.loads(d.get("evidence_refs") or "[]")
                except json.JSONDecodeError:
                    d["evidence_refs"] = []
                results.append(d)
            return results

    def sync_crm_followup_task(
        self,
        account_id: str,
        call_id: str,
        action_title: str,
        owner: str,
        due_date: str,
        rationale: str,
        evidence_refs: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        """Idempotently write a CRM follow-up task using ON CONFLICT(idempotency_key) DO NOTHING."""
        idem_key = compute_idempotency_key(account_id, call_id, action_title)
        candidate_task_id = f"TSK-{idem_key[:8].upper()}"
        refs_json = json.dumps(evidence_refs or [])

        with self._connect() as conn:
            acc = conn.execute(
                "SELECT account_id FROM accounts WHERE account_id = ?", (account_id,)
            ).fetchone()
            if acc is None:
                raise KeyError(f"Unknown account_id: {account_id}")

            cur = conn.execute(
                """
                INSERT INTO crm_tasks (
                    task_id, account_id, call_id, action_title, owner,
                    due_date, rationale, status, idempotency_key, evidence_refs
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'open', ?, ?)
                ON CONFLICT(idempotency_key) DO NOTHING
                """,
                (
                    candidate_task_id,
                    account_id,
                    call_id,
                    action_title.strip(),
                    owner.strip(),
                    due_date.strip(),
                    rationale.strip(),
                    idem_key,
                    refs_json,
                ),
            )
            inserted = cur.rowcount > 0
            row = conn.execute(
                "SELECT task_id, idempotency_key FROM crm_tasks WHERE idempotency_key = ?",
                (idem_key,),
            ).fetchone()
            total_open = conn.execute(
                "SELECT COUNT(*) FROM crm_tasks WHERE account_id = ? AND status = 'open'",
                (account_id,),
            ).fetchone()[0]

        return {
            "status": "created" if inserted else "already_synced",
            "task_id": row["task_id"],
            "idempotency_key": row["idempotency_key"],
            "account_id": account_id,
            "call_id": call_id,
            "action_title": action_title.strip(),
            "owner": owner.strip(),
            "due_date": due_date.strip(),
            "rationale": rationale.strip(),
            "total_open_tasks_for_account": int(total_open),
        }
