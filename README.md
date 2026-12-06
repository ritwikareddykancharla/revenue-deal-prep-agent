# Revenue & Deal-Prep Agent (`revenue-deal-prep-agent`)

[![CI — Revenue Deal-Prep Agent](https://github.com/ritwikareddykancharla/revenue-deal-prep-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/ritwikareddykancharla/revenue-deal-prep-agent/actions/workflows/ci.yml)

**Live Serverless Workbench:** https://d1znj6o9m9ax6u.cloudfront.net/

---

## Why This Exists

Preparing for a complex enterprise customer call usually means digging through three separate tools: CRM notes, past call transcripts, and live API/billing usage logs—then manually piecing together what is actually blocked.

This repository packages that workflow into a single multi-system deal-prep agent built on four concrete engineering patterns:

- **Parallel MCP connectors** — Queries Salesforce-style CRM records (`crm_mcp`), Gong-style discovery call transcripts (`transcripts_mcp`), and Stripe-style billing invoices plus API error logs (`billing_mcp`) concurrently over three separate FastMCP servers with per-connector timeout budgets and graceful partial degradation.
- **Cited synthesis brief** — Synthesizes renewal risk, technical blockers, billing anomalies, commercial risks, and recommended follow-ups with Claude Haiku 4.5 on AWS Bedrock, then runs a deterministic citation link verifier on every `[MM:SS]` transcript timestamp and `INV`/`LOG` identifier before rendering or syncing.
- **Safe, idempotent CRM write-back** — Writes follow-up tasks back to CRM using a deterministic SHA-256 `idempotency_key` with `UNIQUE(idempotency_key)` and `ON CONFLICT DO NOTHING`, turning webhook and API retries into `already_synced` no-ops instead of duplicate tasks.
- **Reusable org pattern** — Isolates read-only discovery connectors from guarded CRM mutations, exports briefs directly as Slack Markdown or Slack Block-Kit JSON, and ships with a 25-account live AWS Bedrock benchmark and 16 offline contract tests.

---

## Architecture & Execution Sequence

![System and Connector Architecture](docs/architecture.svg)

![Parallel MCP Fetch and Idempotent CRM Sync Sequence](docs/sequence_diagram.svg)

---

## Live 25-Account AWS Bedrock Benchmark

Evaluated 100% live on AWS Bedrock in `us-west-2` with Claude Haiku 4.5 across 25 multi-source enterprise customer accounts containing 53 ground-truth technical and billing blockers.

| Metric | CRM-Only Baseline | 3-Connector Parallel MCP | Measured Delta |
| :--- | :---: | :---: | :---: |
| **Cross-Source Blocker Recall** | 1.9% (1/53) | **100.0% (53/53)** | **+98.1 pp** |
| **Billing & API Anomaly Recall** | 0.0% | **97.6%** | **+97.6 pp** |
| **Renewal Risk Classification Accuracy** | 24.0% | **64.0%** | **+40.0 pp** |
| **Citation Evidence-Link Verification** | CRM-only refs | **100.0% (142/142)** | Deterministic check |
| **MCP Connector Fetch Latency (p95)** | 585 ms (sequential) | **250 ms (parallel)** | **2.34× faster fetch** |
| **End-to-End Brief Generation (p95)** | 22,101 ms (sequential) | **21,767 ms (parallel)** | **−334 ms saved** |
| **Duplicate CRM Writes (29.9% Retries)** | Unprotected retry risk | **0 duplicates** | **29/29 retries absorbed** |
| **Avg Cost per Brief (Live Bedrock)** | — | **\$0.00774** | Total spend: **\$0.2891** |

Raw per-account live traces and aggregated metrics are checked in at [benchmarks/live_bedrock_25accounts.jsonl](benchmarks/live_bedrock_25accounts.jsonl) and [benchmarks/results.json](benchmarks/results.json). Median end-to-end parallel latency across the 25 live runs was 9,885 ms under shared Bedrock request pacing, with 97 unique CRM tasks synced and 29 simulated webhook retries cleanly blocked as `already_synced`.

---

## Quick Start

### 1. Local Environment & Offline Contract Tests
```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/pytest -v
```

### 2. Run the FastAPI Workbench Locally
```bash
.venv/bin/uvicorn backend.app.main:app --reload --port 8000
# Open http://localhost:8000/
```

### 3. Run the Three Separate FastMCP Servers
```bash
.venv/bin/fastmcp run backend/app/mcp_servers.py:crm_mcp
.venv/bin/fastmcp run backend/app/mcp_servers.py:transcripts_mcp
.venv/bin/fastmcp run backend/app/mcp_servers.py:billing_mcp
```

### 4. Local PostgreSQL Schema + API via Docker Compose
```bash
docker compose up --build
```

### 5. Re-Run the 25-Account Live AWS Bedrock Benchmark
```bash
eval "$(aws configure export-credentials --profile portfolio --format env)"
export AWS_REGION=us-west-2
PYTHONPATH=. .venv/bin/python benchmarks/run_benchmark.py --max-workers 2
```

---

## Repository Structure

```text
revenue-deal-prep-agent/
├── backend/
│   ├── app/
│   │   ├── connectors/
│   │   │   ├── crm_store.py           # PostgreSQL-parity SQLite CRM + idempotent task writes
│   │   │   ├── transcripts_store.py   # Gong-style [MM:SS] discovery call transcripts
│   │   │   └── billing_store.py       # Stripe-style INV-xxxx invoices & LOG-xxxx API logs
│   │   ├── bedrock_client.py          # AWS Bedrock Claude Haiku 4.5 client + tenacity backoff
│   │   ├── citation_verifier.py       # Deterministic [MM:SS] / INV / LOG citation verifier
│   │   ├── main.py                    # FastAPI ASGI server (/api/brief, /api/sync-task, ...)
│   │   ├── mcp_servers.py             # 3 separate FastMCP servers (crm, transcripts, billing)
│   │   ├── orchestrator.py            # Parallel vs sequential asyncio.gather orchestrator
│   │   └── schemas.py                 # Strict Pydantic v2 DealBrief & SyncTask contracts
│   └── lambda_handler.py              # AWS Lambda Function URL handler for CloudFront /api/*
├── benchmarks/
│   ├── live_bedrock_25accounts.jsonl  # Raw live AWS Bedrock traces across all 25 accounts
│   ├── results.json                   # Aggregated benchmark metrics and retry stress test
│   └── run_benchmark.py               # Live 25-account AWS Bedrock evaluation harness
├── data/
│   └── accounts_25.json               # 25 multi-source enterprise customer accounts
├── docs/
│   ├── architecture.{svg,excalidraw}  # System & connector architecture diagram
│   └── sequence_diagram.{svg,excalidraw} # Parallel fetch & idempotent sync sequence diagram
├── scripts/
│   ├── deploy_cloudfront.sh           # S3 OAC + Lambda (rate-limiter layer) + CloudFront deploy
│   ├── generate_accounts.py           # Deterministic 25-account enterprise dataset generator
│   └── generate_excalidraw.py         # Hand-drawn Excalidraw SVG & JSON generator
├── sql/
│   └── schema.sql                     # PostgreSQL DDL with UNIQUE(crm_tasks.idempotency_key)
├── tests/
│   └── test_deal_prep_agent.py        # 16 offline contract tests
├── web/
│   └── index.html                     # Interactive Revenue Ops Blueprint workbench UI
├── Dockerfile
├── docker-compose.yml
└── .github/workflows/ci.yml
```
