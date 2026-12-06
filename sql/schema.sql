-- Revenue Deal-Prep Agent — PostgreSQL Schema (SQLite parity in crm_store.py)
-- Enforces deterministic idempotency on CRM follow-up task writes under webhook/API retries.

CREATE TABLE IF NOT EXISTS accounts (
    account_id          TEXT PRIMARY KEY,
    account_name        TEXT NOT NULL,
    industry            TEXT NOT NULL,
    segment             TEXT NOT NULL,
    annual_recurring_usd INTEGER NOT NULL,
    contracted_seats    INTEGER NOT NULL,
    renewal_date        DATE NOT NULL,
    ae_owner            TEXT NOT NULL,
    se_owner            TEXT NOT NULL,
    region              TEXT NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS opportunities (
    opportunity_id      TEXT PRIMARY KEY,
    account_id          TEXT NOT NULL REFERENCES accounts(account_id) ON DELETE CASCADE,
    opportunity_name    TEXT NOT NULL,
    stage               TEXT NOT NULL,
    amount_usd          INTEGER NOT NULL,
    close_date          DATE NOT NULL,
    forecast_category   TEXT NOT NULL,
    crm_notes           TEXT NOT NULL,
    last_activity_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS crm_tasks (
    task_id             TEXT PRIMARY KEY,
    account_id          TEXT NOT NULL REFERENCES accounts(account_id) ON DELETE CASCADE,
    call_id             TEXT NOT NULL,
    action_title        TEXT NOT NULL,
    owner               TEXT NOT NULL,
    due_date            DATE NOT NULL,
    rationale           TEXT NOT NULL,
    status              TEXT NOT NULL DEFAULT 'open',
    idempotency_key     TEXT NOT NULL UNIQUE,
    evidence_refs       TEXT NOT NULL DEFAULT '[]',
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_opportunities_account ON opportunities(account_id);
CREATE INDEX IF NOT EXISTS idx_crm_tasks_account ON crm_tasks(account_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_crm_tasks_idempotency_key ON crm_tasks(idempotency_key);
