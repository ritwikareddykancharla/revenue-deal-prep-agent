"""Generate 25 realistic multi-source enterprise customer accounts for revenue-deal-prep-agent.

Each account contains:
- CRM record (account, opportunity, open tasks, shallow/optimistic AE notes)
- 2 Gong-style discovery call transcripts with [MM:SS] timestamped speaker turns
- Stripe-style billing invoices (INV-xxxx), webhook/API error logs (LOG-xxxx), and usage metrics
- Ground-truth blockers, billing anomalies, commercial risks, and renewal risk level
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = REPO_ROOT / "data" / "accounts_25.json"

SCENARIOS: list[dict[str, Any]] = [
    {
        "account_id": "ACC-1001",
        "account_name": "Northstar Freight Systems",
        "industry": "Logistics & Supply Chain",
        "segment": "Enterprise",
        "annual_recurring_usd": 420000,
        "contracted_seats": 350,
        "active_seats": 198,
        "renewal_date": "2026-06-15",
        "ae_owner": "Maya Chen",
        "se_owner": "Devon Brooks",
        "region": "US-West",
        "opportunity": {
            "opportunity_id": "OPP-9001",
            "opportunity_name": "Northstar FY26 Multi-Region Renewal + Settlement Expansion",
            "stage": "Negotiation",
            "amount_usd": 510000,
            "close_date": "2026-06-01",
            "forecast_category": "Commit",
            "crm_notes": "VP Ops confirmed team loves dashboard analytics. Legal reviewing standard order form; expects signature before Memorial Day.",
        },
        "open_tasks": [
            {
                "task_id": "TSK-1001-1",
                "call_id": "CALL-1001-A",
                "action_title": "Send updated redline of MSA Exhibit B to procurement",
                "owner": "Maya Chen",
                "due_date": "2026-05-18",
                "rationale": "Legal requested minor indemnity wording tweak during QBR.",
                "status": "open",
            }
        ],
        "transcripts": [
            {
                "call_id": "CALL-1001-A",
                "date": "2026-05-04",
                "title": "Technical Architecture & Webhook Cutover Sync",
                "participants": ["Devon Brooks (SE)", "Rajiv Patel (Staff Eng, Northstar)", "Maya Chen (AE)"],
                "turns": [
                    {"ts": "[02:15]", "speaker": "Maya Chen", "text": "Thanks everyone for joining. Are we still tracking cleanly for the June 1 expansion sign-off?"},
                    {"ts": "[06:40]", "speaker": "Rajiv Patel", "text": "Honestly, our production webhook consumer has been rejecting your signed payloads since Tuesday because your proxy rewrites the raw JSON body before HMAC-SHA256 verification."},
                    {"ts": "[08:12]", "speaker": "Devon Brooks", "text": "Got it—so shipment settlement events are failing signature checks and triggering retry storms?"},
                    {"ts": "[11:28]", "speaker": "Rajiv Patel", "text": "Yes, we had to pause rollout to 150 warehouse dispatchers until webhook signature verification is fixed and our Okta SAML group-to-role mapping stops dropping admin claims."},
                    {"ts": "[16:05]", "speaker": "Rajiv Patel", "text": "Also, finance told me our CFO is holding signature until the disputed April metered API overage invoice is credited."},
                ],
            },
            {
                "call_id": "CALL-1001-B",
                "date": "2026-05-11",
                "title": "Executive Renewal Check-In",
                "participants": ["Maya Chen (AE)", "Elena Gomez (VP Finance, Northstar)"],
                "turns": [
                    {"ts": "[04:10]", "speaker": "Elena Gomez", "text": "We want to renew, but we cannot expand seats from 350 to 450 when only 198 seats are active because Okta provisioning is still half-broken."},
                    {"ts": "[14:52]", "speaker": "Elena Gomez", "text": "If the billing dispute and webhook instability aren't resolved by May 22, we will downgrade to a 6-month bridge and evaluate Adyen's settlement pipeline."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4801", "amount_usd": 38400, "status": "past_due", "due_date": "2026-04-30", "notes": "Disputed $9,200 metered API overage triggered during webhook retry loop."},
                {"invoice_id": "INV-4710", "amount_usd": 35000, "status": "paid", "due_date": "2026-03-31", "notes": "Monthly base platform subscription."},
            ],
            "api_logs": [
                {"log_id": "LOG-8801", "endpoint": "POST /v1/webhooks/settlements", "status_code": 502, "error_count_24h": 1482, "webhook_retries_24h": 4120, "message": "HMAC-SHA256 signature verification failed at customer ingress proxy; exponential retries exhausted."},
                {"log_id": "LOG-8802", "endpoint": "POST /v1/scim/v2/Groups", "status_code": 400, "error_count_24h": 94, "webhook_retries_24h": 0, "message": "SAML group claim 'dispatch_admin' rejected: unknown role mapping."},
            ],
            "api_error_rate_pct": 14.6,
            "webhook_retry_rate_pct": 38.2,
        },
        "ground_truth": {
            "renewal_risk_level": "high",
            "expected_blockers": [
                {"id": "webhook_hmac", "source": "transcript", "evidence_ref": "[06:40]", "log_ref": "LOG-8801", "keywords": ["webhook", "hmac", "signature", "502", "retry"]},
                {"id": "okta_saml_scim", "source": "transcript", "evidence_ref": "[11:28]", "log_ref": "LOG-8802", "keywords": ["okta", "saml", "scim", "role", "provisioning", "seat"]},
                {"id": "overage_invoice", "source": "billing", "evidence_ref": "INV-4801", "log_ref": "[16:05]", "keywords": ["inv-4801", "past_due", "overage", "dispute", "credit", "invoice"]},
            ],
            "expected_billing_anomalies": ["INV-4801", "LOG-8801"],
            "expected_commercial_risks": ["cfo holding signature", "6-month bridge", "adyen", "seat utilization"],
        },
    },
    {
        "account_id": "ACC-1002",
        "account_name": "Meridian Travel Collective",
        "industry": "Travel & Hospitality",
        "segment": "Enterprise",
        "annual_recurring_usd": 680000,
        "contracted_seats": 500,
        "active_seats": 412,
        "renewal_date": "2026-07-01",
        "ae_owner": "Jordan Vance",
        "se_owner": "Priya Nair",
        "region": "EU-Central",
        "opportunity": {
            "opportunity_id": "OPP-9002",
            "opportunity_name": "Meridian Global Booking Payouts Renewal",
            "stage": "Proposal",
            "amount_usd": 740000,
            "close_date": "2026-06-20",
            "forecast_category": "Best Case",
            "crm_notes": "Strong executive sponsor in VP Engineering. Pricing proposal delivered; waiting on security review sign-off.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1002-A",
                "date": "2026-05-06",
                "title": "EU Data Residency & Payout Latency Review",
                "participants": ["Priya Nair (SE)", "Lukas Weber (Principal Architect, Meridian)"],
                "turns": [
                    {"ts": "[05:18]", "speaker": "Lukas Weber", "text": "Our DPO blocked production cutover for German hotel partners because payout ledger PII is still replicating to us-east-1 instead of staying pinned inside eu-central-1."},
                    {"ts": "[13:44]", "speaker": "Lukas Weber", "text": "On top of that, our batch reconciliation cron hits HTTP 429 rate limits every night at 02:00 UTC when settling multi-currency bookings."},
                    {"ts": "[19:10]", "speaker": "Priya Nair", "text": "We can raise the burst quota on /v1/payouts/reconcile and verify regional pinning on the Frankfurt shard."},
                ],
            },
            {
                "call_id": "CALL-1002-B",
                "date": "2026-05-12",
                "title": "Procurement & Commercial Terms Call",
                "participants": ["Jordan Vance (AE)", "Hannah Lindqvist (Procurement Lead, Meridian)"],
                "turns": [
                    {"ts": "[07:25]", "speaker": "Hannah Lindqvist", "text": "Our board froze net-new vendor spend increases over 5%, so the 9% uplift in your proposal will not pass procurement without a 2-year price lock."},
                    {"ts": "[17:30]", "speaker": "Hannah Lindqvist", "text": "Also finance flagged two failed SEPA direct-debit attempts on last month's settlement fee invoice."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4802", "amount_usd": 56667, "status": "past_due", "due_date": "2026-05-01", "notes": "SEPA Direct Debit failed twice (mandate_expired); manual wire requested."},
            ],
            "api_logs": [
                {"log_id": "LOG-8803", "endpoint": "POST /v1/payouts/reconcile", "status_code": 429, "error_count_24h": 2840, "webhook_retries_24h": 190, "message": "Rate limit exceeded (120 req/sec burst ceiling) during 02:00 UTC batch settlement window."},
            ],
            "api_error_rate_pct": 9.4,
            "webhook_retry_rate_pct": 4.1,
        },
        "ground_truth": {
            "renewal_risk_level": "high",
            "expected_blockers": [
                {"id": "eu_data_residency", "source": "transcript", "evidence_ref": "[05:18]", "log_ref": "", "keywords": ["eu-central-1", "residency", "frankfurt", "dpo", "pii", "us-east-1"]},
                {"id": "rate_limit_429", "source": "billing", "evidence_ref": "LOG-8803", "log_ref": "[13:44]", "keywords": ["429", "rate limit", "reconcile", "batch", "quota"]},
                {"id": "sepa_past_due", "source": "billing", "evidence_ref": "INV-4802", "log_ref": "[17:30]", "keywords": ["inv-4802", "sepa", "mandate", "past_due", "failed"]},
            ],
            "expected_billing_anomalies": ["INV-4802", "LOG-8803"],
            "expected_commercial_risks": ["5%", "uplift", "price lock", "board froze"],
        },
    },
    {
        "account_id": "ACC-1003",
        "account_name": "Kestrel Health Labs",
        "industry": "Healthcare Tech",
        "segment": "Mid-Market",
        "annual_recurring_usd": 195000,
        "contracted_seats": 160,
        "active_seats": 144,
        "renewal_date": "2026-06-28",
        "ae_owner": "Samira Al-Mansoor",
        "se_owner": "Devon Brooks",
        "region": "US-East",
        "opportunity": {
            "opportunity_id": "OPP-9003",
            "opportunity_name": "Kestrel HIPAA Audit & Annual Renewal",
            "stage": "Discovery",
            "amount_usd": 215000,
            "close_date": "2026-06-25",
            "forecast_category": "Pipeline",
            "crm_notes": "Customer happy with uptime. Scheduled routine renewal kickoff next week.",
        },
        "open_tasks": [
            {
                "task_id": "TSK-1003-1",
                "call_id": "CALL-1003-A",
                "action_title": "Share SOC2 Type II bridge letter",
                "owner": "Samira Al-Mansoor",
                "due_date": "2026-05-21",
                "rationale": "Annual compliance refresh.",
                "status": "open",
            }
        ],
        "transcripts": [
            {
                "call_id": "CALL-1003-A",
                "date": "2026-05-03",
                "title": "Security & Audit Log Integration Call",
                "participants": ["Devon Brooks (SE)", "Dr. Kevin Wu (VP Engineering, Kestrel)"],
                "turns": [
                    {"ts": "[09:14]", "speaker": "Dr. Kevin Wu", "text": "Our HIPAA auditor flagged that webhook audit logs are missing actor IP addresses and immutable SHA-256 export hashes."},
                    {"ts": "[15:02]", "speaker": "Dr. Kevin Wu", "text": "Also, our production OAuth client secret rotated early on May 1 and our lab ingestion pipeline started throwing HTTP 401s for six hours."},
                ],
            },
            {
                "call_id": "CALL-1003-B",
                "date": "2026-05-10",
                "title": "Renewal Scope Alignment",
                "participants": ["Samira Al-Mansoor (AE)", "Tanya Morales (COO, Kestrel)"],
                "turns": [
                    {"ts": "[11:08]", "speaker": "Tanya Morales", "text": "We need the signed BAA addendum covering the new AI summarization endpoint before June 15, otherwise compliance forces us onto a month-to-month hold."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4803", "amount_usd": 16250, "status": "paid", "due_date": "2026-05-01", "notes": "Paid on time via ACH."},
            ],
            "api_logs": [
                {"log_id": "LOG-8804", "endpoint": "POST /v1/ingest/records", "status_code": 401, "error_count_24h": 612, "webhook_retries_24h": 0, "message": "OAuth2 bearer token rejected: expired client secret key_id=ksl_04."},
            ],
            "api_error_rate_pct": 6.8,
            "webhook_retry_rate_pct": 0.4,
        },
        "ground_truth": {
            "renewal_risk_level": "medium",
            "expected_blockers": [
                {"id": "hipaa_audit_logs", "source": "transcript", "evidence_ref": "[09:14]", "log_ref": "", "keywords": ["hipaa", "audit", "actor ip", "sha-256", "export"]},
                {"id": "oauth_401", "source": "billing", "evidence_ref": "LOG-8804", "log_ref": "[15:02]", "keywords": ["401", "oauth", "secret", "token", "rotated"]},
                {"id": "baa_addendum", "source": "transcript", "evidence_ref": "[11:08]", "log_ref": "", "keywords": ["baa", "addendum", "compliance", "month-to-month"]},
            ],
            "expected_billing_anomalies": ["LOG-8804"],
            "expected_commercial_risks": ["baa addendum", "month-to-month hold"],
        },
    },
    {
        "account_id": "ACC-1004",
        "account_name": "Cobalt Retail Cloud",
        "industry": "E-Commerce Infrastructure",
        "segment": "Enterprise",
        "annual_recurring_usd": 540000,
        "contracted_seats": 400,
        "active_seats": 389,
        "renewal_date": "2026-06-10",
        "ae_owner": "Maya Chen",
        "se_owner": "Marcus Vance",
        "region": "US-West",
        "opportunity": {
            "opportunity_id": "OPP-9004",
            "opportunity_name": "Cobalt Checkout API Peak-Season Tier Upgrade",
            "stage": "Negotiation",
            "amount_usd": 620000,
            "close_date": "2026-06-05",
            "forecast_category": "Commit",
            "crm_notes": "High seat adoption (97%). Engineering director aligned on upgrading to Enterprise Plus tier.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1004-A",
                "date": "2026-05-05",
                "title": "Checkout Latency & Idempotency Debugging",
                "participants": ["Marcus Vance (SE)", "Chloe Kim (Staff Eng, Cobalt)"],
                "turns": [
                    {"ts": "[04:45]", "speaker": "Chloe Kim", "text": "During flash sales we saw 38 duplicate charge attempts fail with HTTP 409 because your idempotency window drops keys after 12 hours instead of 24 hours."},
                    {"ts": "[12:19]", "speaker": "Chloe Kim", "text": "Also our webhook consumer timed out on 504s whenever your payload includes more than 500 line items."},
                ],
            },
            {
                "call_id": "CALL-1004-B",
                "date": "2026-05-12",
                "title": "Finance Alignment",
                "participants": ["Maya Chen (AE)", "Ben Harper (VP Finance, Cobalt)"],
                "turns": [
                    {"ts": "[08:50]", "speaker": "Ben Harper", "text": "Our AP system rejected the May invoice because it was missing PO number PO-2026-8841 and included an unapproved $14,500 support add-on."},
                    {"ts": "[16:12]", "speaker": "Ben Harper", "text": "We also need a 99.99% SLA credit clause before signing the tier upgrade."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4804", "amount_usd": 59500, "status": "past_due", "due_date": "2026-05-02", "notes": "Rejected by AP: missing PO-2026-8841 and disputed $14,500 support add-on."},
            ],
            "api_logs": [
                {"log_id": "LOG-8805", "endpoint": "POST /v1/charges", "status_code": 409, "error_count_24h": 142, "webhook_retries_24h": 0, "message": "Idempotency key collision after 12h TTL eviction during retry."},
                {"log_id": "LOG-8806", "endpoint": "POST /v1/webhooks/orders", "status_code": 504, "error_count_24h": 318, "webhook_retries_24h": 1105, "message": "Gateway timeout on large >500 line-item order webhook payload."},
            ],
            "api_error_rate_pct": 5.1,
            "webhook_retry_rate_pct": 19.4,
        },
        "ground_truth": {
            "renewal_risk_level": "high",
            "expected_blockers": [
                {"id": "idempotency_409", "source": "billing", "evidence_ref": "LOG-8805", "log_ref": "[04:45]", "keywords": ["409", "idempotency", "12 hour", "24 hour", "collision"]},
                {"id": "webhook_504_payload", "source": "billing", "evidence_ref": "LOG-8806", "log_ref": "[12:19]", "keywords": ["504", "timeout", "500 line", "payload", "webhook"]},
                {"id": "missing_po_invoice", "source": "billing", "evidence_ref": "INV-4804", "log_ref": "[08:50]", "keywords": ["inv-4804", "po-2026-8841", "14,500", "past_due", "support add-on"]},
            ],
            "expected_billing_anomalies": ["INV-4804", "LOG-8805", "LOG-8806"],
            "expected_commercial_risks": ["99.99% sla", "po number", "support add-on"],
        },
    },
    {
        "account_id": "ACC-1005",
        "account_name": "Vanguardia Fintech Group",
        "industry": "Fintech & Payments",
        "segment": "Enterprise",
        "annual_recurring_usd": 890000,
        "contracted_seats": 650,
        "active_seats": 610,
        "renewal_date": "2026-08-15",
        "ae_owner": "Jordan Vance",
        "se_owner": "Priya Nair",
        "region": "LATAM / US-East",
        "opportunity": {
            "opportunity_id": "OPP-9005",
            "opportunity_name": "Vanguardia Cross-Border FX & Card Issuing Expansion",
            "stage": "Technical Validation",
            "amount_usd": 1150000,
            "close_date": "2026-07-30",
            "forecast_category": "Best Case",
            "crm_notes": "Executive team excited about Brazil PIX expansion. POC kicked off cleanly.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1005-A",
                "date": "2026-05-07",
                "title": "mTLS Certificate & Sandbox Readiness",
                "participants": ["Priya Nair (SE)", "Mateo Silva (Head of Platform, Vanguardia)"],
                "turns": [
                    {"ts": "[03:55]", "speaker": "Mateo Silva", "text": "Our Brazil PIX sandbox integration is completely stalled on HTTP 495 SSL certificate verification failures because your edge rejects our ICP-Brasil root CA chain."},
                    {"ts": "[14:11]", "speaker": "Mateo Silva", "text": "Also, PCI-DSS v4.0.1 requires tokenized PAN logs—we spotted raw BIN+last6 appearing in one of your debug webhook headers."},
                ],
            },
            {
                "call_id": "CALL-1005-B",
                "date": "2026-05-14",
                "title": "Commercial Expansion Sync",
                "participants": ["Jordan Vance (AE)", "Camila Duarte (CFO, Vanguardia)"],
                "turns": [
                    {"ts": "[10:04]", "speaker": "Camila Duarte", "text": "We cannot approve the $260k expansion unless interchange pass-through fees are capped at 18 bps and the PCI logging defect is formally remediated."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4805", "amount_usd": 74166, "status": "paid", "due_date": "2026-05-01", "notes": "Paid via international wire."},
            ],
            "api_logs": [
                {"log_id": "LOG-8807", "endpoint": "POST /v1/pix/transfers", "status_code": 495, "error_count_24h": 920, "webhook_retries_24h": 0, "message": "mTLS handshake failed: untrusted issuer chain ICP-Brasil Root CA v5."},
            ],
            "api_error_rate_pct": 11.2,
            "webhook_retry_rate_pct": 1.2,
        },
        "ground_truth": {
            "renewal_risk_level": "high",
            "expected_blockers": [
                {"id": "mtls_icp_brasil", "source": "billing", "evidence_ref": "LOG-8807", "log_ref": "[03:55]", "keywords": ["495", "mtls", "icp-brasil", "certificate", "pix"]},
                {"id": "pci_pan_logging", "source": "transcript", "evidence_ref": "[14:11]", "log_ref": "", "keywords": ["pci", "pan", "bin", "tokenized", "debug webhook"]},
            ],
            "expected_billing_anomalies": ["LOG-8807"],
            "expected_commercial_risks": ["18 bps", "interchange", "260k expansion"],
        },
    },
    {
        "account_id": "ACC-1006",
        "account_name": "Solstice Property Management",
        "industry": "PropTech & Real Estate",
        "segment": "Mid-Market",
        "annual_recurring_usd": 168000,
        "contracted_seats": 200,
        "active_seats": 192,
        "renewal_date": "2026-09-01",
        "ae_owner": "Samira Al-Mansoor",
        "se_owner": "Devon Brooks",
        "region": "US-Central",
        "opportunity": {
            "opportunity_id": "OPP-9006",
            "opportunity_name": "Solstice Annual Auto-Renewal + ACH Rent Ledger",
            "stage": "Closed-Won Pending Ops",
            "amount_usd": 180000,
            "close_date": "2026-08-20",
            "forecast_category": "Commit",
            "crm_notes": "Healthy customer, 96% seat usage. Looking to add automated rent ledger exports.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1006-A",
                "date": "2026-05-02",
                "title": "Q2 Success Review",
                "participants": ["Samira Al-Mansoor (AE)", "Greg Wallace (Director of IT, Solstice)"],
                "turns": [
                    {"ts": "[03:20]", "speaker": "Greg Wallace", "text": "Everything in production has been rock solid this quarter. Zero P1 tickets and our leasing agents love the mobile payout view."},
                    {"ts": "[11:45]", "speaker": "Greg Wallace", "text": "One minor wishlist item: exporting monthly CSV ledgers over 50k rows occasionally times out in the browser, so an async S3 export job would be nice in Q3."},
                ],
            },
            {
                "call_id": "CALL-1006-B",
                "date": "2026-05-09",
                "title": "Finance Quick Sync",
                "participants": ["Samira Al-Mansoor (AE)", "Diane Park (Controller, Solstice)"],
                "turns": [
                    {"ts": "[05:10]", "speaker": "Diane Park", "text": "We're already budgeted for the $180k renewal with the standard 7% uplift. Send DocuSign whenever ready."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4806", "amount_usd": 14000, "status": "paid", "due_date": "2026-05-01", "notes": "Auto-pay ACH cleared."},
            ],
            "api_logs": [
                {"log_id": "LOG-8808", "endpoint": "GET /v1/exports/ledger.csv", "status_code": 504, "error_count_24h": 4, "webhook_retries_24h": 0, "message": "Synchronous CSV export exceeded 30s timeout for 58,400 rows."},
            ],
            "api_error_rate_pct": 0.2,
            "webhook_retry_rate_pct": 0.1,
        },
        "ground_truth": {
            "renewal_risk_level": "low",
            "expected_blockers": [
                {"id": "csv_export_timeout", "source": "billing", "evidence_ref": "LOG-8808", "log_ref": "[11:45]", "keywords": ["csv", "504", "export", "timeout", "50k", "async"]},
            ],
            "expected_billing_anomalies": ["LOG-8808"],
            "expected_commercial_risks": [],
        },
    },
    {
        "account_id": "ACC-1007",
        "account_name": "Helios Cloud Security",
        "industry": "Cybersecurity",
        "segment": "Enterprise",
        "annual_recurring_usd": 475000,
        "contracted_seats": 320,
        "active_seats": 215,
        "renewal_date": "2026-06-22",
        "ae_owner": "Maya Chen",
        "se_owner": "Marcus Vance",
        "region": "US-West",
        "opportunity": {
            "opportunity_id": "OPP-9007",
            "opportunity_name": "Helios Multi-Tenant Usage Metering Renewal",
            "stage": "Negotiation",
            "amount_usd": 475000,
            "close_date": "2026-06-15",
            "forecast_category": "Best Case",
            "crm_notes": "Champion recently promoted to SVP. Flat renewal expected; reviewing standard terms.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1007-A",
                "date": "2026-05-04",
                "title": "Metered Ingestion Pipeline Triage",
                "participants": ["Marcus Vance (SE)", "Nadia Okafor (Principal Eng, Helios)"],
                "turns": [
                    {"ts": "[04:12]", "speaker": "Nadia Okafor", "text": "Your usage-metering ingestion API started returning HTTP 422 on our schema v2 events after your April 29 release, dropping 18% of billable telemetry."},
                    {"ts": "[13:30]", "speaker": "Nadia Okafor", "text": "Because of those dropped usage events, our customer invoices were underbilled by $62k last week—engineering leadership is furious."},
                ],
            },
            {
                "call_id": "CALL-1007-B",
                "date": "2026-05-11",
                "title": "Exec Escalation Call",
                "participants": ["Maya Chen (AE)", "Victor Reyes (CFO, Helios)"],
                "turns": [
                    {"ts": "[06:48]", "speaker": "Victor Reyes", "text": "We have an active POC running with Stripe Billing right now. Unless you fix the v2 schema regression and issue an SLA credit on our April invoice, we will not renew."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4807", "amount_usd": 39583, "status": "past_due", "due_date": "2026-04-28", "notes": "Payment placed on hold pending SLA credit for April 29 ingestion outage."},
            ],
            "api_logs": [
                {"log_id": "LOG-8809", "endpoint": "POST /v2/metering/events", "status_code": 422, "error_count_24h": 4190, "webhook_retries_24h": 880, "message": "Unprocessable Entity: strict validation rejected optional field 'tenant_tier'."},
            ],
            "api_error_rate_pct": 18.4,
            "webhook_retry_rate_pct": 12.1,
        },
        "ground_truth": {
            "renewal_risk_level": "high",
            "expected_blockers": [
                {"id": "metering_422_schema", "source": "billing", "evidence_ref": "LOG-8809", "log_ref": "[04:12]", "keywords": ["422", "schema", "metering", "tenant_tier", "18%"]},
                {"id": "sla_credit_hold", "source": "billing", "evidence_ref": "INV-4807", "log_ref": "[06:48]", "keywords": ["inv-4807", "past_due", "sla credit", "hold"]},
            ],
            "expected_billing_anomalies": ["INV-4807", "LOG-8809"],
            "expected_commercial_risks": ["stripe billing", "poc", "underbilled", "sla credit"],
        },
    },
    {
        "account_id": "ACC-1008",
        "account_name": "Boreal Media Networks",
        "industry": "Streaming & Media",
        "segment": "Enterprise",
        "annual_recurring_usd": 340000,
        "contracted_seats": 280,
        "active_seats": 230,
        "renewal_date": "2026-07-12",
        "ae_owner": "Jordan Vance",
        "se_owner": "Devon Brooks",
        "region": "Canada / US-East",
        "opportunity": {
            "opportunity_id": "OPP-9008",
            "opportunity_name": "Boreal Subscriber Dunning & Renewal",
            "stage": "Proposal",
            "amount_usd": 370000,
            "close_date": "2026-07-01",
            "forecast_category": "Best Case",
            "crm_notes": "Product team wants smart dunning retries added to FY26 contract.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1008-A",
                "date": "2026-05-06",
                "title": "Subscription Webhook & GraphQL Sync",
                "participants": ["Devon Brooks (SE)", "Claire Tremblay (Eng Manager, Boreal)"],
                "turns": [
                    {"ts": "[07:15]", "speaker": "Claire Tremblay", "text": "Our GraphQL subscription lookup query degrades past 9 seconds whenever an account has more than 200 historical invoices, causing mobile paywall timeouts."},
                    {"ts": "[15:40]", "speaker": "Claire Tremblay", "text": "We also saw CAD-to-USD FX rounding drift of 1-2 cents causing automated reconciliation jobs to fail nightly."},
                ],
            },
            {
                "call_id": "CALL-1008-B",
                "date": "2026-05-13",
                "title": "Renewal Commercial Discussion",
                "participants": ["Jordan Vance (AE)", "Marc-Andre Cote (VP Product, Boreal)"],
                "turns": [
                    {"ts": "[09:22]", "speaker": "Marc-Andre Cote", "text": "Our new CFO is consolidating billing tools and wants proof that smart dunning recovers at least 4% churn before approving the $30k uplift."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4808", "amount_usd": 28333, "status": "paid", "due_date": "2026-05-01", "notes": "Paid on time."},
            ],
            "api_logs": [
                {"log_id": "LOG-8810", "endpoint": "POST /graphql (getSubscriberInvoices)", "status_code": 504, "error_count_24h": 410, "webhook_retries_24h": 0, "message": "Query execution exceeded 8000ms cursor timeout on >200 historical invoices."},
            ],
            "api_error_rate_pct": 4.3,
            "webhook_retry_rate_pct": 0.8,
        },
        "ground_truth": {
            "renewal_risk_level": "medium",
            "expected_blockers": [
                {"id": "graphql_timeout", "source": "billing", "evidence_ref": "LOG-8810", "log_ref": "[07:15]", "keywords": ["graphql", "504", "timeout", "9 second", "200"]},
                {"id": "fx_rounding_drift", "source": "transcript", "evidence_ref": "[15:40]", "log_ref": "", "keywords": ["cad", "fx", "rounding", "reconciliation"]},
            ],
            "expected_billing_anomalies": ["LOG-8810"],
            "expected_commercial_risks": ["new cfo", "consolidating", "4% churn", "30k uplift"],
        },
    },
    {
        "account_id": "ACC-1009",
        "account_name": "Atlas Industrial Robotics",
        "industry": "Manufacturing & IoT",
        "segment": "Enterprise",
        "annual_recurring_usd": 510000,
        "contracted_seats": 300,
        "active_seats": 140,
        "renewal_date": "2026-06-30",
        "ae_owner": "Maya Chen",
        "se_owner": "Priya Nair",
        "region": "US-Midwest",
        "opportunity": {
            "opportunity_id": "OPP-9009",
            "opportunity_name": "Atlas Fleet Telemetry & Usage Billing Renewal",
            "stage": "Discovery",
            "amount_usd": 510000,
            "close_date": "2026-06-20",
            "forecast_category": "Pipeline",
            "crm_notes": "Factory fleet expansion on track. Champion asked for training session next month.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1009-A",
                "date": "2026-05-05",
                "title": "PrivateLink & Firewall Allowlist Review",
                "participants": ["Priya Nair (SE)", "Derek Novak (Infra Lead, Atlas)"],
                "turns": [
                    {"ts": "[05:02]", "speaker": "Derek Novak", "text": "Three of our five Ohio plants cannot connect because you still don't support AWS PrivateLink egress, and our InfoSec policy forbids opening public NAT IPs."},
                    {"ts": "[14:35]", "speaker": "Derek Novak", "text": "That's why only 140 of our 300 contracted operator seats are onboarded."},
                ],
            },
            {
                "call_id": "CALL-1009-B",
                "date": "2026-05-12",
                "title": "Renewal Budget Review",
                "participants": ["Maya Chen (AE)", "Susan Gallagher (VP Operations, Atlas)"],
                "turns": [
                    {"ts": "[08:14]", "speaker": "Susan Gallagher", "text": "If the remaining plants aren't live via PrivateLink by June 15, finance will cut our license count in half from 300 seats down to 150."},
                    {"ts": "[12:40]", "speaker": "Susan Gallagher", "text": "Also our corporate card failed auto-charge on the May invoice because it hit the monthly card limit."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4809", "amount_usd": 42500, "status": "past_due", "due_date": "2026-05-05", "notes": "Card declined (insufficient_credit_limit); needs switch to ACH invoicing."},
            ],
            "api_logs": [
                {"log_id": "LOG-8811", "endpoint": "POST /v1/telemetry/heartbeat", "status_code": 403, "error_count_24h": 730, "webhook_retries_24h": 0, "message": "IP allowlist rejection from plant-ohio-03 egress gateway."},
            ],
            "api_error_rate_pct": 8.9,
            "webhook_retry_rate_pct": 0.5,
        },
        "ground_truth": {
            "renewal_risk_level": "high",
            "expected_blockers": [
                {"id": "privatelink_egress", "source": "transcript", "evidence_ref": "[05:02]", "log_ref": "LOG-8811", "keywords": ["privatelink", "403", "allowlist", "nat", "ohio"]},
                {"id": "card_declined_inv", "source": "billing", "evidence_ref": "INV-4809", "log_ref": "[12:40]", "keywords": ["inv-4809", "declined", "card", "ach", "past_due"]},
            ],
            "expected_billing_anomalies": ["INV-4809", "LOG-8811"],
            "expected_commercial_risks": ["cut our license count in half", "150", "140 of our 300"],
        },
    },
    {
        "account_id": "ACC-1010",
        "account_name": "Cinder Marketplace Inc.",
        "industry": "Online Marketplaces",
        "segment": "Enterprise",
        "annual_recurring_usd": 610000,
        "contracted_seats": 420,
        "active_seats": 395,
        "renewal_date": "2026-07-20",
        "ae_owner": "Samira Al-Mansoor",
        "se_owner": "Marcus Vance",
        "region": "US-West",
        "opportunity": {
            "opportunity_id": "OPP-9010",
            "opportunity_name": "Cinder Split-Payouts & Host Onboarding Renewal",
            "stage": "Proposal",
            "amount_usd": 690000,
            "close_date": "2026-07-10",
            "forecast_category": "Commit",
            "crm_notes": "Host GMV grew 28% YoY. Ops team very engaged with instant payout beta.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1010-A",
                "date": "2026-05-04",
                "title": "KYC Onboarding & Split-Payout Deep Dive",
                "participants": ["Marcus Vance (SE)", "Aisha Bello (Staff Eng, Cinder)"],
                "turns": [
                    {"ts": "[06:30]", "speaker": "Aisha Bello", "text": "Your KYC document upload endpoint is throwing HTTP 413 whenever hosts upload HEIC photos straight from iPhones over 8MB, causing a 22% drop-off in host activation."},
                    {"ts": "[14:15]", "speaker": "Aisha Bello", "text": "Also split-payout webhooks arrive out of order relative to transfer_created events, which broke our host earnings ledger twice this month."},
                ],
            },
            {
                "call_id": "CALL-1010-B",
                "date": "2026-05-11",
                "title": "Renewal Pricing Check",
                "participants": ["Samira Al-Mansoor (AE)", "Trevor Lin (VP Marketplace Ops, Cinder)"],
                "turns": [
                    {"ts": "[10:42]", "speaker": "Trevor Lin", "text": "We want to expand, but our growth PMs won't sign off on instant-payout volume commitments until the iPhone KYC upload 413 drop-off is patched."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4810", "amount_usd": 50833, "status": "paid", "due_date": "2026-05-01", "notes": "Paid via ACH."},
            ],
            "api_logs": [
                {"log_id": "LOG-8812", "endpoint": "POST /v1/kyc/documents", "status_code": 413, "error_count_24h": 1150, "webhook_retries_24h": 0, "message": "Payload Too Large: max 8MB exceeded on mobile HEIC upload."},
                {"log_id": "LOG-8813", "endpoint": "POST /v1/webhooks/payouts", "status_code": 200, "error_count_24h": 87, "webhook_retries_24h": 340, "message": "Out-of-order event delivery detected (payout.paid arrived before transfer.created)."},
            ],
            "api_error_rate_pct": 7.4,
            "webhook_retry_rate_pct": 6.2,
        },
        "ground_truth": {
            "renewal_risk_level": "medium",
            "expected_blockers": [
                {"id": "kyc_413_upload", "source": "billing", "evidence_ref": "LOG-8812", "log_ref": "[06:30]", "keywords": ["413", "kyc", "heic", "8mb", "upload", "drop-off"]},
                {"id": "out_of_order_webhooks", "source": "billing", "evidence_ref": "LOG-8813", "log_ref": "[14:15]", "keywords": ["out of order", "out-of-order", "payout", "transfer", "webhook"]},
            ],
            "expected_billing_anomalies": ["LOG-8812", "LOG-8813"],
            "expected_commercial_risks": ["volume commitments", "instant-payout", "22% drop-off"],
        },
    },
    {
        "account_id": "ACC-1011",
        "account_name": "Veridian InsurTech",
        "industry": "Insurance Technology",
        "segment": "Mid-Market",
        "annual_recurring_usd": 245000,
        "contracted_seats": 180,
        "active_seats": 171,
        "renewal_date": "2026-08-05",
        "ae_owner": "Jordan Vance",
        "se_owner": "Devon Brooks",
        "region": "US-East",
        "opportunity": {
            "opportunity_id": "OPP-9011",
            "opportunity_name": "Veridian Claims Disbursement Renewal",
            "stage": "Proposal",
            "amount_usd": 265000,
            "close_date": "2026-07-25",
            "forecast_category": "Commit",
            "crm_notes": "Claims ops loves instant card disbursement. Standard 8% renewal increase proposed.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1011-A",
                "date": "2026-05-03",
                "title": "Claims Disbursement Technical Review",
                "participants": ["Devon Brooks (SE)", "Owen Fletcher (Lead Eng, Veridian)"],
                "turns": [
                    {"ts": "[04:05]", "speaker": "Owen Fletcher", "text": "Disbursements are running smoothly overall, with just one edge case: our webhook retry handler got flooded with 503s during your Sunday maintenance window."},
                    {"ts": "[11:20]", "speaker": "Owen Fletcher", "text": "If you expose a maintenance-window header or Retry-After value, our queue workers can back off cleanly."},
                ],
            },
            {
                "call_id": "CALL-1011-B",
                "date": "2026-05-10",
                "title": "Renewal Sign-Off Prep",
                "participants": ["Jordan Vance (AE)", "Rachel Goldstein (VP Claims, Veridian)"],
                "turns": [
                    {"ts": "[07:12]", "speaker": "Rachel Goldstein", "text": "We're aligned on renewing. Just hold the increase to 5% instead of 8% and we can sign before July 15."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4811", "amount_usd": 20416, "status": "paid", "due_date": "2026-05-01", "notes": "Paid on time."},
            ],
            "api_logs": [
                {"log_id": "LOG-8814", "endpoint": "POST /v1/disbursements", "status_code": 503, "error_count_24h": 34, "webhook_retries_24h": 120, "message": "Service unavailable during 03:00 UTC maintenance window; missing Retry-After header."},
            ],
            "api_error_rate_pct": 0.9,
            "webhook_retry_rate_pct": 1.4,
        },
        "ground_truth": {
            "renewal_risk_level": "low",
            "expected_blockers": [
                {"id": "maintenance_503_retry_after", "source": "billing", "evidence_ref": "LOG-8814", "log_ref": "[04:05]", "keywords": ["503", "maintenance", "retry-after", "backoff"]},
            ],
            "expected_billing_anomalies": ["LOG-8814"],
            "expected_commercial_risks": ["5%", "8%"],
        },
    },
    {
        "account_id": "ACC-1012",
        "account_name": "Kinetix HR & Payroll",
        "industry": "HR & Payroll Tech",
        "segment": "Enterprise",
        "annual_recurring_usd": 720000,
        "contracted_seats": 550,
        "active_seats": 480,
        "renewal_date": "2026-06-18",
        "ae_owner": "Maya Chen",
        "se_owner": "Priya Nair",
        "region": "US-West",
        "opportunity": {
            "opportunity_id": "OPP-9012",
            "opportunity_name": "Kinetix Bi-Weekly Payroll Rails Renewal",
            "stage": "Negotiation",
            "amount_usd": 780000,
            "close_date": "2026-06-10",
            "forecast_category": "Commit",
            "crm_notes": "Critical payroll rail. VP Payroll confirmed zero intent to churn.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1012-A",
                "date": "2026-05-04",
                "title": "ACH Cutoff & Return Code Sync",
                "participants": ["Priya Nair (SE)", "Sandeep Kulkarni (Principal Eng, Kinetix)"],
                "turns": [
                    {"ts": "[03:40]", "speaker": "Sandeep Kulkarni", "text": "Last Friday's payroll batch missed the 17:00 ET NACHA cutoff because your bulk ACH submission endpoint returned HTTP 500 deadlocks on batches over 10,000 rows."},
                    {"ts": "[12:55]", "speaker": "Sandeep Kulkarni", "text": "2,400 employees got paid a day late—our CEO was on the war-room bridge and demanded a dual-rail failover provider unless you guarantee chunked batch ingestion."},
                ],
            },
            {
                "call_id": "CALL-1012-B",
                "date": "2026-05-12",
                "title": "Post-Incident Commercial Review",
                "participants": ["Maya Chen (AE)", "Patricia Morales (General Counsel, Kinetix)"],
                "turns": [
                    {"ts": "[06:18]", "speaker": "Patricia Morales", "text": "Legal is withholding renewal signature until we add a 3× liability cap for payroll cutoff breaches and resolve the $22,000 duplicate wire fee on INV-4812."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4812", "amount_usd": 82000, "status": "past_due", "due_date": "2026-05-04", "notes": "Disputed $22,000 emergency same-day wire fees billed after platform 500 deadlock."},
            ],
            "api_logs": [
                {"log_id": "LOG-8815", "endpoint": "POST /v1/ach/batches", "status_code": 500, "error_count_24h": 214, "webhook_retries_24h": 640, "message": "PostgreSQL serialization deadlock on batch_size > 10000 rows near 17:00 ET cutoff."},
            ],
            "api_error_rate_pct": 12.8,
            "webhook_retry_rate_pct": 16.5,
        },
        "ground_truth": {
            "renewal_risk_level": "high",
            "expected_blockers": [
                {"id": "ach_batch_500_deadlock", "source": "billing", "evidence_ref": "LOG-8815", "log_ref": "[03:40]", "keywords": ["500", "deadlock", "10,000", "nacha", "ach", "cutoff"]},
                {"id": "disputed_wire_fee", "source": "billing", "evidence_ref": "INV-4812", "log_ref": "[06:18]", "keywords": ["inv-4812", "22,000", "wire fee", "past_due", "disputed"]},
            ],
            "expected_billing_anomalies": ["INV-4812", "LOG-8815"],
            "expected_commercial_risks": ["3× liability cap", "liability cap", "dual-rail failover", "ceo"],
        },
    },
    {
        "account_id": "ACC-1013",
        "account_name": "Stratos Developer Tools",
        "industry": "Developer Platforms",
        "segment": "Mid-Market",
        "annual_recurring_usd": 210000,
        "contracted_seats": 150,
        "active_seats": 146,
        "renewal_date": "2026-07-05",
        "ae_owner": "Samira Al-Mansoor",
        "se_owner": "Marcus Vance",
        "region": "US-West",
        "opportunity": {
            "opportunity_id": "OPP-9013",
            "opportunity_name": "Stratos Self-Serve Usage Billing Renewal",
            "stage": "Proposal",
            "amount_usd": 250000,
            "close_date": "2026-06-28",
            "forecast_category": "Commit",
            "crm_notes": "Developer usage doubled; team evaluating enterprise add-on for automated invoice PDFs.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1013-A",
                "date": "2026-05-05",
                "title": "SDK & Terraform Provider Feedback",
                "participants": ["Marcus Vance (SE)", "Liam O'Connor (Staff Eng, Stratos)"],
                "turns": [
                    {"ts": "[05:45]", "speaker": "Liam O'Connor", "text": "Your Python SDK v4 breaks async cancellation under Python 3.12 and leaks HTTP connection pools during webhook fan-out."},
                    {"ts": "[13:10]", "speaker": "Liam O'Connor", "text": "Also, our EU VAT reverse-charge tax IDs are getting rejected with HTTP 400 on invoice creation for German GmbH customers."},
                ],
            },
            {
                "call_id": "CALL-1013-B",
                "date": "2026-05-11",
                "title": "Expansion Check-In",
                "participants": ["Samira Al-Mansoor (AE)", "Hannah Cho (VP Growth, Stratos)"],
                "turns": [
                    {"ts": "[08:05]", "speaker": "Hannah Cho", "text": "We're eager to expand, but Germany is 25% of our new ARR and we can't launch self-serve enterprise billing there until EU VAT validation works."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4813", "amount_usd": 17500, "status": "paid", "due_date": "2026-05-01", "notes": "Paid on time."},
            ],
            "api_logs": [
                {"log_id": "LOG-8816", "endpoint": "POST /v1/invoices", "status_code": 400, "error_count_24h": 186, "webhook_retries_24h": 0, "message": "Invalid tax_id format: EU_VAT reverse-charge validation failed for DE-prefix GmbH IDs."},
            ],
            "api_error_rate_pct": 3.7,
            "webhook_retry_rate_pct": 1.1,
        },
        "ground_truth": {
            "renewal_risk_level": "medium",
            "expected_blockers": [
                {"id": "eu_vat_400", "source": "billing", "evidence_ref": "LOG-8816", "log_ref": "[13:10]", "keywords": ["400", "vat", "tax_id", "gmbh", "german", "reverse-charge"]},
                {"id": "python_sdk_leak", "source": "transcript", "evidence_ref": "[05:45]", "log_ref": "", "keywords": ["python", "sdk", "connection pool", "async", "leak"]},
            ],
            "expected_billing_anomalies": ["LOG-8816"],
            "expected_commercial_risks": ["25% of our new arr", "germany", "self-serve"],
        },
    },
    {
        "account_id": "ACC-1014",
        "account_name": "Osprey Aviation Logistics",
        "industry": "Aviation & Cargo",
        "segment": "Enterprise",
        "annual_recurring_usd": 590000,
        "contracted_seats": 380,
        "active_seats": 240,
        "renewal_date": "2026-06-25",
        "ae_owner": "Jordan Vance",
        "se_owner": "Devon Brooks",
        "region": "EU-West / UK",
        "opportunity": {
            "opportunity_id": "OPP-9014",
            "opportunity_name": "Osprey Multi-Entity Treasury Renewal",
            "stage": "Negotiation",
            "amount_usd": 610000,
            "close_date": "2026-06-15",
            "forecast_category": "Best Case",
            "crm_notes": "UK entity live; France and Netherlands subsidiaries onboarding next month.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1014-A",
                "date": "2026-05-06",
                "title": "ERP NetSuite Connector Troubleshooting",
                "participants": ["Devon Brooks (SE)", "Gavin Hughes (Enterprise Architect, Osprey)"],
                "turns": [
                    {"ts": "[06:00]", "speaker": "Gavin Hughes", "text": "The NetSuite journal-entry sync webhook has been failing with HTTP 500 because multi-entity subsidiary IDs are truncated to 16 chars."},
                    {"ts": "[14:48]", "speaker": "Gavin Hughes", "text": "Because of that, our accounting team had to manually reconcile 1,900 cargo invoices for Q1 close."},
                ],
            },
            {
                "call_id": "CALL-1014-B",
                "date": "2026-05-13",
                "title": "CFO Renewal Checkpoint",
                "participants": ["Jordan Vance (AE)", "Fiona MacLeod (Group CFO, Osprey)"],
                "turns": [
                    {"ts": "[09:15]", "speaker": "Fiona MacLeod", "text": "We have an unpaid Q1 true-up invoice sitting in dispute because you billed France and Netherlands seats that cannot even log in until NetSuite sync works."},
                    {"ts": "[16:30]", "speaker": "Fiona MacLeod", "text": "If NetSuite subsidiary sync isn't patched by June 1, we're moving France and Netherlands to Coupa."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4814", "amount_usd": 64000, "status": "past_due", "due_date": "2026-04-25", "notes": "Disputed Q1 seat true-up for unprovisioned FR/NL subsidiaries."},
            ],
            "api_logs": [
                {"log_id": "LOG-8817", "endpoint": "POST /v1/erp/netsuite/journals", "status_code": 500, "error_count_24h": 540, "webhook_retries_24h": 1890, "message": "StringDataRightTruncation: subsidiary_id exceeds varchar(16) constraint."},
            ],
            "api_error_rate_pct": 11.5,
            "webhook_retry_rate_pct": 24.8,
        },
        "ground_truth": {
            "renewal_risk_level": "high",
            "expected_blockers": [
                {"id": "netsuite_truncation_500", "source": "billing", "evidence_ref": "LOG-8817", "log_ref": "[06:00]", "keywords": ["netsuite", "500", "subsidiary", "16", "truncat"]},
                {"id": "disputed_trueup_inv", "source": "billing", "evidence_ref": "INV-4814", "log_ref": "[09:15]", "keywords": ["inv-4814", "true-up", "past_due", "disputed", "france", "netherlands"]},
            ],
            "expected_billing_anomalies": ["INV-4814", "LOG-8817"],
            "expected_commercial_risks": ["coupa", "june 1", "seat true-up"],
        },
    },
    {
        "account_id": "ACC-1015",
        "account_name": "Lumina EdTech Global",
        "industry": "Education Technology",
        "segment": "Mid-Market",
        "annual_recurring_usd": 175000,
        "contracted_seats": 220,
        "active_seats": 212,
        "renewal_date": "2026-08-30",
        "ae_owner": "Samira Al-Mansoor",
        "se_owner": "Priya Nair",
        "region": "US-East",
        "opportunity": {
            "opportunity_id": "OPP-9015",
            "opportunity_name": "Lumina Back-to-School Annual Renewal",
            "stage": "Proposal",
            "amount_usd": 192000,
            "close_date": "2026-08-10",
            "forecast_category": "Commit",
            "crm_notes": "High adoption across university billing admins. Smooth renewal anticipated.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1015-A",
                "date": "2026-05-03",
                "title": "Tuition Installment Plan Sync",
                "participants": ["Priya Nair (SE)", "Carlos Mendez (Eng Lead, Lumina)"],
                "turns": [
                    {"ts": "[04:50]", "speaker": "Carlos Mendez", "text": "Installment schedules are working well. One small thing: webhook delivery latency spiked to 12 seconds during August registration load tests, so we'd love an async queue tuning guide."},
                ],
            },
            {
                "call_id": "CALL-1015-B",
                "date": "2026-05-09",
                "title": "Procurement Touchpoint",
                "participants": ["Samira Al-Mansoor (AE)", "Bethany Shaw (Procurement, Lumina)"],
                "turns": [
                    {"ts": "[06:15]", "speaker": "Bethany Shaw", "text": "Budget is approved at $192k; just need updated W-9 and certificate of insurance attached to the order form."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4815", "amount_usd": 14583, "status": "paid", "due_date": "2026-05-01", "notes": "Paid on time via ACH."},
            ],
            "api_logs": [
                {"log_id": "LOG-8818", "endpoint": "POST /v1/webhooks/installments", "status_code": 200, "error_count_24h": 2, "webhook_retries_24h": 11, "message": "Load-test p99 webhook delivery latency 12.1s under 400 req/s burst."},
            ],
            "api_error_rate_pct": 0.1,
            "webhook_retry_rate_pct": 0.3,
        },
        "ground_truth": {
            "renewal_risk_level": "low",
            "expected_blockers": [
                {"id": "loadtest_webhook_latency", "source": "transcript", "evidence_ref": "[04:50]", "log_ref": "LOG-8818", "keywords": ["12 second", "latency", "load test", "queue", "webhook"]},
            ],
            "expected_billing_anomalies": ["LOG-8818"],
            "expected_commercial_risks": ["w-9", "certificate of insurance"],
        },
    },
    {
        "account_id": "ACC-1016",
        "account_name": "Redwood BioDiagnostics",
        "industry": "Biotech & Life Sciences",
        "segment": "Enterprise",
        "annual_recurring_usd": 460000,
        "contracted_seats": 290,
        "active_seats": 165,
        "renewal_date": "2026-06-19",
        "ae_owner": "Maya Chen",
        "se_owner": "Marcus Vance",
        "region": "US-West",
        "opportunity": {
            "opportunity_id": "OPP-9016",
            "opportunity_name": "Redwood Clinical Trial Site Payouts Renewal",
            "stage": "Negotiation",
            "amount_usd": 460000,
            "close_date": "2026-06-12",
            "forecast_category": "Best Case",
            "crm_notes": "Clinical ops sponsor loves UI. Waiting for IT sign-off on Phase 3 rollout.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1016-A",
                "date": "2026-05-05",
                "title": "SSO & RBAC Audit Sync",
                "participants": ["Marcus Vance (SE)", "Ananya Rao (Security Architect, Redwood)"],
                "turns": [
                    {"ts": "[05:30]", "speaker": "Ananya Rao", "text": "Your RBAC permission model lacks separation between 'approve_payout' and 'initiate_payout', which fails our SOX dual-control audit."},
                    {"ts": "[13:05]", "speaker": "Ananya Rao", "text": "We also saw HTTP 403 failures when Azure AD SCIM tried to deprovision departing contractors, leaving 19 orphaned active tokens."},
                ],
            },
            {
                "call_id": "CALL-1016-B",
                "date": "2026-05-12",
                "title": "VP Finance Sync",
                "participants": ["Maya Chen (AE)", "David Cho (VP Finance, Redwood)"],
                "turns": [
                    {"ts": "[07:40]", "speaker": "David Cho", "text": "Our external SOX auditors gave us a June 10 deadline—without dual-control payout approval and working SCIM deprovisioning, we cannot renew."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4816", "amount_usd": 38333, "status": "past_due", "due_date": "2026-05-03", "notes": "Finance holding payment pending SOX remediation timeline."},
            ],
            "api_logs": [
                {"log_id": "LOG-8819", "endpoint": "DELETE /v1/scim/v2/Users", "status_code": 403, "error_count_24h": 76, "webhook_retries_24h": 0, "message": "Azure AD SCIM deprovisioning token missing scope 'users.revoke'."},
            ],
            "api_error_rate_pct": 5.9,
            "webhook_retry_rate_pct": 0.9,
        },
        "ground_truth": {
            "renewal_risk_level": "high",
            "expected_blockers": [
                {"id": "sox_dual_control_rbac", "source": "transcript", "evidence_ref": "[05:30]", "log_ref": "", "keywords": ["rbac", "sox", "dual-control", "approve_payout", "initiate_payout"]},
                {"id": "scim_403_deprovision", "source": "billing", "evidence_ref": "LOG-8819", "log_ref": "[13:05]", "keywords": ["403", "scim", "azure ad", "deprovision", "orphaned"]},
                {"id": "invoice_sox_hold", "source": "billing", "evidence_ref": "INV-4816", "log_ref": "", "keywords": ["inv-4816", "past_due", "hold", "sox"]},
            ],
            "expected_billing_anomalies": ["INV-4816", "LOG-8819"],
            "expected_commercial_risks": ["june 10 deadline", "sox auditors", "cannot renew"],
        },
    },
    {
        "account_id": "ACC-1017",
        "account_name": "Apex Mobility Fleet",
        "industry": "Mobility & Ride-Share",
        "segment": "Enterprise",
        "annual_recurring_usd": 810000,
        "contracted_seats": 520,
        "active_seats": 470,
        "renewal_date": "2026-07-08",
        "ae_owner": "Jordan Vance",
        "se_owner": "Priya Nair",
        "region": "US-West",
        "opportunity": {
            "opportunity_id": "OPP-9017",
            "opportunity_name": "Apex Driver Instant-Cashout Renewal + Expansion",
            "stage": "Technical Validation",
            "amount_usd": 920000,
            "close_date": "2026-06-30",
            "forecast_category": "Best Case",
            "crm_notes": "Driver instant cashout volume up 40%. Product VP supportive of 3-year deal.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1017-A",
                "date": "2026-05-06",
                "title": "Instant Cashout SLA & Fraud Engine Review",
                "participants": ["Priya Nair (SE)", "Kenji Takahashi (Staff Eng, Apex)"],
                "turns": [
                    {"ts": "[04:22]", "speaker": "Kenji Takahashi", "text": "Your Visa Direct instant-payout endpoint spiked to 9.4% HTTP 502s during Friday night surge hours, forcing 3,100 drivers into 48-hour ACH fallback."},
                    {"ts": "[13:50]", "speaker": "Kenji Takahashi", "text": "Our support ticket volume tripled on Friday night because webhook failure codes came back as generic 'upstream_error' instead of actionable decline reasons."},
                ],
            },
            {
                "call_id": "CALL-1017-B",
                "date": "2026-05-13",
                "title": "Executive Pricing Negotiation",
                "participants": ["Jordan Vance (AE)", "Melissa Grant (VP Payments, Apex)"],
                "turns": [
                    {"ts": "[08:30]", "speaker": "Melissa Grant", "text": "We're benchmark-testing Marqeta for 30% of driver cashout traffic as a hedge unless Friday surge 502s drop below 0.5% and per-payout fee drops from $0.25 to $0.18."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4817", "amount_usd": 71200, "status": "paid", "due_date": "2026-05-01", "notes": "Paid, but customer requested $6,400 fee rebate on failed surge payouts."},
            ],
            "api_logs": [
                {"log_id": "LOG-8820", "endpoint": "POST /v1/payouts/instant", "status_code": 502, "error_count_24h": 3120, "webhook_retries_24h": 7400, "message": "Upstream Visa Direct gateway 502; generic 'upstream_error' returned without decline subcode."},
            ],
            "api_error_rate_pct": 9.4,
            "webhook_retry_rate_pct": 21.6,
        },
        "ground_truth": {
            "renewal_risk_level": "high",
            "expected_blockers": [
                {"id": "instant_payout_502", "source": "billing", "evidence_ref": "LOG-8820", "log_ref": "[04:22]", "keywords": ["502", "visa direct", "instant", "surge", "upstream_error"]},
                {"id": "fee_rebate_request", "source": "billing", "evidence_ref": "INV-4817", "log_ref": "[08:30]", "keywords": ["inv-4817", "rebate", "6,400", "0.18", "0.25"]},
            ],
            "expected_billing_anomalies": ["INV-4817", "LOG-8820"],
            "expected_commercial_risks": ["marqeta", "30%", "0.18", "0.25"],
        },
    },
    {
        "account_id": "ACC-1018",
        "account_name": "Harborview Hospitality Tech",
        "industry": "Travel & Hospitality",
        "segment": "Mid-Market",
        "annual_recurring_usd": 290000,
        "contracted_seats": 240,
        "active_seats": 185,
        "renewal_date": "2026-07-15",
        "ae_owner": "Samira Al-Mansoor",
        "se_owner": "Devon Brooks",
        "region": "US-East",
        "opportunity": {
            "opportunity_id": "OPP-9018",
            "opportunity_name": "Harborview Property POS & Folio Billing Renewal",
            "stage": "Proposal",
            "amount_usd": 315000,
            "close_date": "2026-07-05",
            "forecast_category": "Best Case",
            "crm_notes": "Boutique hotel chain expanding to 14 new properties. Champion enthusiastic.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1018-A",
                "date": "2026-05-05",
                "title": "Folio Pre-Auth & Incremental Capture Review",
                "participants": ["Devon Brooks (SE)", "Pauline Laurent (Lead Eng, Harborview)"],
                "turns": [
                    {"ts": "[06:12]", "speaker": "Pauline Laurent", "text": "Hotel incidentals incremental auth calls are failing with HTTP 400 when a guest extends their stay past 7 days because the original auth token expires early."},
                    {"ts": "[14:05]", "speaker": "Pauline Laurent", "text": "Front-desk staff are having to re-swipe cards manually for 12% of extended-stay guests."},
                ],
            },
            {
                "call_id": "CALL-1018-B",
                "date": "2026-05-12",
                "title": "Expansion Commercial Sync",
                "participants": ["Samira Al-Mansoor (AE)", "Arthur Jennings (VP Ops, Harborview)"],
                "turns": [
                    {"ts": "[09:30]", "speaker": "Arthur Jennings", "text": "We'll add the 14 new properties only if extended-stay incremental auth works cleanly before July 1; otherwise we renew flat for existing hotels only."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4818", "amount_usd": 24166, "status": "paid", "due_date": "2026-05-01", "notes": "Paid on time."},
            ],
            "api_logs": [
                {"log_id": "LOG-8821", "endpoint": "POST /v1/authorizations/increment", "status_code": 400, "error_count_24h": 274, "webhook_retries_24h": 0, "message": "Authorization expired after 7-day hold window; hospitality extended-stay flag not enabled."},
            ],
            "api_error_rate_pct": 4.8,
            "webhook_retry_rate_pct": 0.6,
        },
        "ground_truth": {
            "renewal_risk_level": "medium",
            "expected_blockers": [
                {"id": "incremental_auth_400", "source": "billing", "evidence_ref": "LOG-8821", "log_ref": "[06:12]", "keywords": ["400", "incremental", "7-day", "7 days", "auth", "extended-stay"]},
            ],
            "expected_billing_anomalies": ["LOG-8821"],
            "expected_commercial_risks": ["14 new properties", "renew flat", "july 1"],
        },
    },
    {
        "account_id": "ACC-1019",
        "account_name": "Quantum Supply Analytics",
        "industry": "Enterprise SaaS / Analytics",
        "segment": "Enterprise",
        "annual_recurring_usd": 495000,
        "contracted_seats": 340,
        "active_seats": 204,
        "renewal_date": "2026-06-24",
        "ae_owner": "Maya Chen",
        "se_owner": "Marcus Vance",
        "region": "US-Central",
        "opportunity": {
            "opportunity_id": "OPP-9019",
            "opportunity_name": "Quantum Data Warehouse Sync & Renewal",
            "stage": "Negotiation",
            "amount_usd": 495000,
            "close_date": "2026-06-15",
            "forecast_category": "Best Case",
            "crm_notes": "Analytics team relies heavily on Snowflake billing exports. Renewal paper sent.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1019-A",
                "date": "2026-05-04",
                "title": "Snowflake Connector & Backfill Sync",
                "participants": ["Marcus Vance (SE)", "Tariq Hassan (Staff Data Eng, Quantum)"],
                "turns": [
                    {"ts": "[03:50]", "speaker": "Tariq Hassan", "text": "Your Snowflake Data Share pipeline has been stalling with HTTP 401 key-pair rotation errors for nine days, so our RevOps revenue-recognition tables are stale."},
                    {"ts": "[11:45]", "speaker": "Tariq Hassan", "text": "Also, your webhook backfill API lacks cursor pagination, returning duplicate ledger rows whenever we retry a date range."},
                ],
            },
            {
                "call_id": "CALL-1019-B",
                "date": "2026-05-11",
                "title": "Controller & RevOps Check-In",
                "participants": ["Maya Chen (AE)", "Grace Liu (VP RevOps, Quantum)"],
                "turns": [
                    {"ts": "[08:20]", "speaker": "Grace Liu", "text": "Our CFO missed board reporting metrics last week because of the stale Snowflake billing feed and noticed 136 unused seats on the roster."},
                    {"ts": "[15:00]", "speaker": "Grace Liu", "text": "Unless Snowflake key rotation and idempotent backfill are fixed this week, finance wants to cut contract value by 30%."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4819", "amount_usd": 41250, "status": "past_due", "due_date": "2026-05-02", "notes": "AP holding invoice until Snowflake revenue-recognition sync is restored."},
            ],
            "api_logs": [
                {"log_id": "LOG-8822", "endpoint": "POST /v1/connectors/snowflake/sync", "status_code": 401, "error_count_24h": 480, "webhook_retries_24h": 920, "message": "Snowflake RSA key-pair JWT rejected: public key fingerprint mismatch."},
            ],
            "api_error_rate_pct": 10.7,
            "webhook_retry_rate_pct": 14.3,
        },
        "ground_truth": {
            "renewal_risk_level": "high",
            "expected_blockers": [
                {"id": "snowflake_401_jwt", "source": "billing", "evidence_ref": "LOG-8822", "log_ref": "[03:50]", "keywords": ["snowflake", "401", "key-pair", "jwt", "rotation"]},
                {"id": "backfill_duplicate_rows", "source": "transcript", "evidence_ref": "[11:45]", "log_ref": "", "keywords": ["backfill", "cursor", "pagination", "duplicate"]},
                {"id": "ap_holding_invoice", "source": "billing", "evidence_ref": "INV-4819", "log_ref": "", "keywords": ["inv-4819", "past_due", "ap holding", "invoice"]},
            ],
            "expected_billing_anomalies": ["INV-4819", "LOG-8822"],
            "expected_commercial_risks": ["cut contract value by 30%", "136 unused seats", "board reporting"],
        },
    },
    {
        "account_id": "ACC-1020",
        "account_name": "Cobalt-Blue Energy Grid",
        "industry": "CleanTech & Utilities",
        "segment": "Enterprise",
        "annual_recurring_usd": 380000,
        "contracted_seats": 260,
        "active_seats": 248,
        "renewal_date": "2026-09-10",
        "ae_owner": "Jordan Vance",
        "se_owner": "Priya Nair",
        "region": "US-West",
        "opportunity": {
            "opportunity_id": "OPP-9020",
            "opportunity_name": "Cobalt-Blue EV Charging Micro-Billing Renewal",
            "stage": "Proposal",
            "amount_usd": 425000,
            "close_date": "2026-08-28",
            "forecast_category": "Commit",
            "crm_notes": "EV station network growing rapidly. Strong engineering partnership.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1020-A",
                "date": "2026-05-04",
                "title": "Micro-Transaction Aggregation Sync",
                "participants": ["Priya Nair (SE)", "Elena Rostova (Lead Eng, Cobalt-Blue)"],
                "turns": [
                    {"ts": "[05:15]", "speaker": "Elena Rostova", "text": "Charging session billing is super reliable at 99.96% success. Only minor friction is occasional HTTP 429s when we run end-of-month fleet statement PDFs simultaneously."},
                ],
            },
            {
                "call_id": "CALL-1020-B",
                "date": "2026-05-11",
                "title": "FY26 Commercial Alignment",
                "participants": ["Jordan Vance (AE)", "Nathaniel Cole (VP Finance, Cobalt-Blue)"],
                "turns": [
                    {"ts": "[07:00]", "speaker": "Nathaniel Cole", "text": "We're ready to sign the $425k 2-year renewal as soon as you confirm a 2× burst limit on PDF statement generation."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4820", "amount_usd": 31666, "status": "paid", "due_date": "2026-05-01", "notes": "Auto-pay ACH cleared."},
            ],
            "api_logs": [
                {"log_id": "LOG-8823", "endpoint": "POST /v1/statements/pdf", "status_code": 429, "error_count_24h": 28, "webhook_retries_24h": 0, "message": "End-of-month PDF generation hit 20 req/s burst cap."},
            ],
            "api_error_rate_pct": 0.4,
            "webhook_retry_rate_pct": 0.2,
        },
        "ground_truth": {
            "renewal_risk_level": "low",
            "expected_blockers": [
                {"id": "pdf_429_burst", "source": "billing", "evidence_ref": "LOG-8823", "log_ref": "[05:15]", "keywords": ["429", "pdf", "statement", "burst", "20 req"]},
            ],
            "expected_billing_anomalies": ["LOG-8823"],
            "expected_commercial_risks": ["2× burst limit"],
        },
    },
    {
        "account_id": "ACC-1021",
        "account_name": "Veloce Commerce Labs",
        "industry": "E-Commerce & DTC",
        "segment": "Enterprise",
        "annual_recurring_usd": 530000,
        "contracted_seats": 360,
        "active_seats": 260,
        "renewal_date": "2026-06-29",
        "ae_owner": "Samira Al-Mansoor",
        "se_owner": "Marcus Vance",
        "region": "EU-West / UK",
        "opportunity": {
            "opportunity_id": "OPP-9021",
            "opportunity_name": "Veloce 3DS2 & Checkout Conversion Renewal",
            "stage": "Negotiation",
            "amount_usd": 530000,
            "close_date": "2026-06-20",
            "forecast_category": "Best Case",
            "crm_notes": "UK and EU GMV flat QoQ. Reviewing renewal order form with legal.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1021-A",
                "date": "2026-05-06",
                "title": "3DS2 Challenge Rate & Decline Diagnostics",
                "participants": ["Marcus Vance (SE)", "Sophie Martin (Staff Eng, Veloce)"],
                "turns": [
                    {"ts": "[04:30]", "speaker": "Sophie Martin", "text": "Since your April SDK update, 3DS2 TRA exemptions stopped passing on French Cartes Bancaires cards, pushing checkout abandonment up 6.4%."},
                    {"ts": "[13:18]", "speaker": "Sophie Martin", "text": "We're also seeing HTTP 500s on /v1/refunds/partial whenever a customer returns a bundled promotion SKU."},
                ],
            },
            {
                "call_id": "CALL-1021-B",
                "date": "2026-05-13",
                "title": "Renewal Negotiation",
                "participants": ["Samira Al-Mansoor (AE)", "Olivier Bernard (VP Ecommerce, Veloce)"],
                "turns": [
                    {"ts": "[09:05]", "speaker": "Olivier Bernard", "text": "That 6.4% French checkout drop cost us €180k in lost GMV last month. Checkout.com already sent us a migration incentive—we need TRA exemptions fixed by May 29."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4821", "amount_usd": 44166, "status": "past_due", "due_date": "2026-05-04", "notes": "Withheld pending postmortem on French Cartes Bancaires TRA exemption regression."},
            ],
            "api_logs": [
                {"log_id": "LOG-8824", "endpoint": "POST /v1/refunds/partial", "status_code": 500, "error_count_24h": 389, "webhook_retries_24h": 410, "message": "NullPointerException calculating proration on bundled promo SKU."},
            ],
            "api_error_rate_pct": 8.2,
            "webhook_retry_rate_pct": 9.5,
        },
        "ground_truth": {
            "renewal_risk_level": "high",
            "expected_blockers": [
                {"id": "3ds2_tra_exemption", "source": "transcript", "evidence_ref": "[04:30]", "log_ref": "", "keywords": ["3ds2", "tra", "exemption", "cartes bancaires", "6.4%"]},
                {"id": "partial_refund_500", "source": "billing", "evidence_ref": "LOG-8824", "log_ref": "[13:18]", "keywords": ["500", "refund", "partial", "promo", "bundled"]},
                {"id": "invoice_withheld_tra", "source": "billing", "evidence_ref": "INV-4821", "log_ref": "", "keywords": ["inv-4821", "past_due", "withheld", "tra"]},
            ],
            "expected_billing_anomalies": ["INV-4821", "LOG-8824"],
            "expected_commercial_risks": ["checkout.com", "180k", "may 29"],
        },
    },
    {
        "account_id": "ACC-1022",
        "account_name": "Ironclad Freight Brokerage",
        "industry": "Logistics & Supply Chain",
        "segment": "Mid-Market",
        "annual_recurring_usd": 230000,
        "contracted_seats": 190,
        "active_seats": 152,
        "renewal_date": "2026-07-18",
        "ae_owner": "Maya Chen",
        "se_owner": "Devon Brooks",
        "region": "US-Midwest",
        "opportunity": {
            "opportunity_id": "OPP-9022",
            "opportunity_name": "Ironclad Carrier Factoring Renewal",
            "stage": "Proposal",
            "amount_usd": 248000,
            "close_date": "2026-07-08",
            "forecast_category": "Best Case",
            "crm_notes": "Carrier onboarding automated cleanly. Expecting modest 8% expansion.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1022-A",
                "date": "2026-05-05",
                "title": "ACH Micro-Deposit & Webhook Sync",
                "participants": ["Devon Brooks (SE)", "Brittany Walsh (Eng Manager, Ironclad)"],
                "turns": [
                    {"ts": "[07:10]", "speaker": "Brittany Walsh", "text": "Plaid instant bank verification webhooks are returning HTTP 400 on credit-union routing numbers, forcing 3-day micro-deposit delays for owner-operators."},
                    {"ts": "[14:25]", "speaker": "Brittany Walsh", "text": "Also our billing ops team noticed duplicate webhook events creating double factoring payouts if our worker restarts mid-request."},
                ],
            },
            {
                "call_id": "CALL-1022-B",
                "date": "2026-05-12",
                "title": "Renewal Terms Sync",
                "participants": ["Maya Chen (AE)", "Greg Russo (VP Operations, Ironclad)"],
                "turns": [
                    {"ts": "[10:12]", "speaker": "Greg Russo", "text": "We're happy to renew, but we want flat pricing ($230k) until credit-union bank verification and idempotent payout webhooks are verified in staging."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4822", "amount_usd": 19166, "status": "paid", "due_date": "2026-05-01", "notes": "Paid via ACH."},
            ],
            "api_logs": [
                {"log_id": "LOG-8825", "endpoint": "POST /v1/bank_accounts/verify", "status_code": 400, "error_count_24h": 198, "webhook_retries_24h": 530, "message": "Routing number lookup failed for regional credit union table v2025-Q4."},
            ],
            "api_error_rate_pct": 4.9,
            "webhook_retry_rate_pct": 8.4,
        },
        "ground_truth": {
            "renewal_risk_level": "medium",
            "expected_blockers": [
                {"id": "credit_union_400", "source": "billing", "evidence_ref": "LOG-8825", "log_ref": "[07:10]", "keywords": ["400", "credit union", "credit-union", "routing", "plaid", "micro-deposit"]},
                {"id": "duplicate_payout_webhooks", "source": "transcript", "evidence_ref": "[14:25]", "log_ref": "", "keywords": ["duplicate", "idempotent", "double", "webhook"]},
            ],
            "expected_billing_anomalies": ["LOG-8825"],
            "expected_commercial_risks": ["flat pricing", "230k", "staging"],
        },
    },
    {
        "account_id": "ACC-1023",
        "account_name": "Aether AI Compute Cloud",
        "industry": "AI Infrastructure",
        "segment": "Enterprise",
        "annual_recurring_usd": 760000,
        "contracted_seats": 410,
        "active_seats": 398,
        "renewal_date": "2026-06-27",
        "ae_owner": "Jordan Vance",
        "se_owner": "Priya Nair",
        "region": "US-West",
        "opportunity": {
            "opportunity_id": "OPP-9023",
            "opportunity_name": "Aether GPU-Second Usage Metering Expansion",
            "stage": "Negotiation",
            "amount_usd": 980000,
            "close_date": "2026-06-20",
            "forecast_category": "Commit",
            "crm_notes": "GPU cluster revenue up 3× YoY. Looking to upgrade to 500M events/mo tier.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1023-A",
                "date": "2026-05-06",
                "title": "High-Throughput Metering Stress Test",
                "participants": ["Priya Nair (SE)", "Jason Park (Principal Eng, Aether)"],
                "turns": [
                    {"ts": "[03:18]", "speaker": "Jason Park", "text": "At 12,000 GPU-second metering events per second, your ingestion gateway hits HTTP 429 and drops 6% of events because Kafka partition rebalancing stalls for 45 seconds."},
                    {"ts": "[12:40]", "speaker": "Jason Park", "text": "We also need sub-minute real-time credit burn webhooks so we can auto-suspend runaway training jobs before customers rack up $50k in uncollectible bad debt."},
                ],
            },
            {
                "call_id": "CALL-1023-B",
                "date": "2026-05-13",
                "title": "CFO Expansion Alignment",
                "participants": ["Jordan Vance (AE)", "Diana Alvarez (CFO, Aether)"],
                "turns": [
                    {"ts": "[08:10]", "speaker": "Diana Alvarez", "text": "We already wrote off $110k in runaway GPU spend last quarter. We will sign the $980k expansion only if real-time burn alerts and 15k eps throughput are proven by June 12."},
                    {"ts": "[14:02]", "speaker": "Diana Alvarez", "text": "Also our April metered overage invoice INV-4823 double-counted replayed events during your partition stall."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4823", "amount_usd": 79800, "status": "past_due", "due_date": "2026-05-03", "notes": "Disputed $16,400 overage caused by duplicate event counting during Kafka rebalance."},
            ],
            "api_logs": [
                {"log_id": "LOG-8826", "endpoint": "POST /v2/metering/batch", "status_code": 429, "error_count_24h": 6840, "webhook_retries_24h": 2150, "message": "Ingestion throttle at 12,000 eps during Kafka partition rebalance; 45s consumer lag."},
            ],
            "api_error_rate_pct": 13.9,
            "webhook_retry_rate_pct": 18.7,
        },
        "ground_truth": {
            "renewal_risk_level": "high",
            "expected_blockers": [
                {"id": "metering_429_kafka", "source": "billing", "evidence_ref": "LOG-8826", "log_ref": "[03:18]", "keywords": ["429", "12,000", "kafka", "rebalance", "metering", "throttle"]},
                {"id": "realtime_burn_webhook", "source": "transcript", "evidence_ref": "[12:40]", "log_ref": "", "keywords": ["sub-minute", "real-time", "credit burn", "runaway", "webhook"]},
                {"id": "double_counted_overage", "source": "billing", "evidence_ref": "INV-4823", "log_ref": "[14:02]", "keywords": ["inv-4823", "double-counted", "16,400", "past_due", "overage"]},
            ],
            "expected_billing_anomalies": ["INV-4823", "LOG-8826"],
            "expected_commercial_risks": ["110k", "980k expansion", "june 12"],
        },
    },
    {
        "account_id": "ACC-1024",
        "account_name": "Summit Outdoor Gear Co.",
        "industry": "Retail & Omnichannel",
        "segment": "Mid-Market",
        "annual_recurring_usd": 265000,
        "contracted_seats": 210,
        "active_seats": 168,
        "renewal_date": "2026-07-22",
        "ae_owner": "Samira Al-Mansoor",
        "se_owner": "Marcus Vance",
        "region": "US-Mountain",
        "opportunity": {
            "opportunity_id": "OPP-9024",
            "opportunity_name": "Summit POS Terminal & Gift Card Renewal",
            "stage": "Proposal",
            "amount_usd": 285000,
            "close_date": "2026-07-12",
            "forecast_category": "Best Case",
            "crm_notes": "Retail stores running well; marketing wants omnichannel gift-card balance sync.",
        },
        "open_tasks": [],
        "transcripts": [
            {
                "call_id": "CALL-1024-A",
                "date": "2026-05-05",
                "title": "POS Terminal Firmware & Offline Queue Sync",
                "participants": ["Marcus Vance (SE)", "Cody Miller (Retail Systems Lead, Summit)"],
                "turns": [
                    {"ts": "[06:42]", "speaker": "Cody Miller", "text": "When mountain store Wi-Fi drops, offline terminal transactions replay with stale timestamps and get rejected with HTTP 400 'timestamp_skew_exceeded'."},
                    {"ts": "[13:30]", "speaker": "Cody Miller", "text": "We lost $18k in uncaptured weekend store sales last month because staff didn't realize offline batches were silently rejected."},
                ],
            },
            {
                "call_id": "CALL-1024-B",
                "date": "2026-05-12",
                "title": "Renewal Budget Sync",
                "participants": ["Samira Al-Mansoor (AE)", "Karen Brooks (VP Retail, Summit)"],
                "turns": [
                    {"ts": "[08:45]", "speaker": "Karen Brooks", "text": "Store managers are pushing to switch POS terminals to Square unless offline capture replay is fixed before our July summer peak."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4824", "amount_usd": 22083, "status": "paid", "due_date": "2026-05-01", "notes": "Paid on time."},
            ],
            "api_logs": [
                {"log_id": "LOG-8827", "endpoint": "POST /v1/terminal/offline_captures", "status_code": 400, "error_count_24h": 164, "webhook_retries_24h": 290, "message": "timestamp_skew_exceeded: offline capture older than 300s rejected."},
            ],
            "api_error_rate_pct": 5.6,
            "webhook_retry_rate_pct": 7.1,
        },
        "ground_truth": {
            "renewal_risk_level": "medium",
            "expected_blockers": [
                {"id": "offline_timestamp_400", "source": "billing", "evidence_ref": "LOG-8827", "log_ref": "[06:42]", "keywords": ["400", "offline", "timestamp_skew", "300s", "terminal"]},
            ],
            "expected_billing_anomalies": ["LOG-8827"],
            "expected_commercial_risks": ["square", "18k", "summer peak"],
        },
    },
    {
        "account_id": "ACC-1025",
        "account_name": "Pacific Maritime Clearinghouse",
        "industry": "Trade Finance & Maritime",
        "segment": "Enterprise",
        "annual_recurring_usd": 940000,
        "contracted_seats": 600,
        "active_seats": 410,
        "renewal_date": "2026-06-14",
        "ae_owner": "Maya Chen",
        "se_owner": "Priya Nair",
        "region": "APAC / US-West",
        "opportunity": {
            "opportunity_id": "OPP-9025",
            "opportunity_name": "Pacific Maritime Multi-Currency Escrow Renewal",
            "stage": "Negotiation",
            "amount_usd": 1050000,
            "close_date": "2026-06-05",
            "forecast_category": "Commit",
            "crm_notes": "Flagship anchor account. Executive sponsor verbally committed to multi-year renewal at Singapore dinner.",
        },
        "open_tasks": [
            {
                "task_id": "TSK-1025-1",
                "call_id": "CALL-1025-A",
                "action_title": "Confirm Singapore executive dinner thank-you note",
                "owner": "Maya Chen",
                "due_date": "2026-05-19",
                "rationale": "Relationship follow-up.",
                "status": "open",
            }
        ],
        "transcripts": [
            {
                "call_id": "CALL-1025-A",
                "date": "2026-05-06",
                "title": "SWIFT MT103 & Escrow Webhook Reconciliation",
                "participants": ["Priya Nair (SE)", "Wei-Lin Tan (Chief Architect, Pacific Maritime)"],
                "turns": [
                    {"ts": "[04:08]", "speaker": "Wei-Lin Tan", "text": "Your SWIFT ISO 20022 settlement webhook has been throwing HTTP 502 timeouts on JPY and SGD escrow releases whenever remittance fields include non-ASCII characters."},
                    {"ts": "[11:55]", "speaker": "Wei-Lin Tan", "text": "That caused 14 vessel charter escrow releases to miss port clearance windows—our operations desk is furious and blocked onboarding the Tokyo office."},
                    {"ts": "[17:20]", "speaker": "Wei-Lin Tan", "text": "We also need deterministic idempotency keys enforced on /v1/escrow/release so retries can never double-wire a $2M charter payout."},
                ],
            },
            {
                "call_id": "CALL-1025-B",
                "date": "2026-05-13",
                "title": "Treasury & Risk Committee Review",
                "participants": ["Maya Chen (AE)", "Haruto Sato (Group Treasurer, Pacific Maritime)"],
                "turns": [
                    {"ts": "[07:50]", "speaker": "Haruto Sato", "text": "Our Risk Committee overruled the verbal renewal commitment until ISO 20022 UTF-8 handling and escrow idempotency are signed off by our auditors."},
                    {"ts": "[15:10]", "speaker": "Haruto Sato", "text": "We also paused payment on April invoice INV-4825 due to $31,000 in duplicate FX spread fees charged on retried escrow settlements."},
                ],
            },
        ],
        "billing": {
            "invoices": [
                {"invoice_id": "INV-4825", "amount_usd": 109333, "status": "past_due", "due_date": "2026-05-01", "notes": "Disputed $31,000 duplicate FX spread fees on retried JPY/SGD escrow wires."},
            ],
            "api_logs": [
                {"log_id": "LOG-8828", "endpoint": "POST /v1/webhooks/iso20022", "status_code": 502, "error_count_24h": 612, "webhook_retries_24h": 2480, "message": "UTF-8 encoding error on non-ASCII remittance field in JPY/SGD escrow release."},
                {"log_id": "LOG-8829", "endpoint": "POST /v1/escrow/release", "status_code": 409, "error_count_24h": 42, "webhook_retries_24h": 115, "message": "Missing idempotency guard allowed duplicate FX fee assessment on retry."},
            ],
            "api_error_rate_pct": 12.1,
            "webhook_retry_rate_pct": 29.4,
        },
        "ground_truth": {
            "renewal_risk_level": "high",
            "expected_blockers": [
                {"id": "iso20022_utf8_502", "source": "billing", "evidence_ref": "LOG-8828", "log_ref": "[04:08]", "keywords": ["iso 20022", "iso20022", "utf-8", "non-ascii", "502", "jpy", "sgd"]},
                {"id": "escrow_idempotency", "source": "billing", "evidence_ref": "LOG-8829", "log_ref": "[17:20]", "keywords": ["idempotency", "escrow", "409", "double-wire", "duplicate"]},
                {"id": "duplicate_fx_invoice", "source": "billing", "evidence_ref": "INV-4825", "log_ref": "[15:10]", "keywords": ["inv-4825", "31,000", "fx spread", "past_due", "duplicate"]},
            ],
            "expected_billing_anomalies": ["INV-4825", "LOG-8828", "LOG-8829"],
            "expected_commercial_risks": ["risk committee overruled", "verbal renewal", "tokyo office"],
        },
    },
]


def main() -> None:
    assert len(SCENARIOS) == 25, f"Expected 25 accounts, got {len(SCENARIOS)}"
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "dataset": "revenue-deal-prep-25-accounts",
        "version": "1.0.0",
        "account_count": len(SCENARIOS),
        "accounts": SCENARIOS,
    }
    OUTPUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    risk_counts = {}
    blocker_count = 0
    for acc in SCENARIOS:
        rl = acc["ground_truth"]["renewal_risk_level"]
        risk_counts[rl] = risk_counts.get(rl, 0) + 1
        blocker_count += len(acc["ground_truth"]["expected_blockers"])
    print(f"Wrote {len(SCENARIOS)} accounts ({blocker_count} ground-truth blockers, risk={risk_counts}) to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
