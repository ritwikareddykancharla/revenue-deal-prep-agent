"""Generate hand-drawn Excalidraw (.excalidraw + .svg) diagrams for
revenue-deal-prep-agent, writing to both docs/ and web/.
"""

from __future__ import annotations

import json
import random
import shutil
import uuid
from pathlib import Path
from xml.sax.saxutils import escape

REPO_ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = REPO_ROOT / "docs"
WEB_DIR = REPO_ROOT / "web"
DOCS_DIR.mkdir(parents=True, exist_ok=True)
WEB_DIR.mkdir(parents=True, exist_ok=True)

FONT = "'Virgil', 'Segoe Print', 'Comic Sans MS', sans-serif"


def _jitter_rect_path(x: float, y: float, w: float, h: float, r: float, rng: random.Random) -> str:
    def j(v: float, amp: float = 1.35) -> float:
        return round(v + rng.uniform(-amp, amp), 1)

    pts = [
        f"M {j(x + r)} {j(y)}",
        f"Q {j(x + w / 2)} {j(y)} {j(x + w - r)} {j(y)}",
        f"Q {j(x + w)} {j(y)} {j(x + w)} {j(y + r)}",
        f"Q {j(x + w)} {j(y + h / 2)} {j(x + w)} {j(y + h - r)}",
        f"Q {j(x + w)} {j(y + h)} {j(x + w - r)} {j(y + h)}",
        f"Q {j(x + w / 2)} {j(y + h)} {j(x + r)} {j(y + h)}",
        f"Q {j(x)} {j(y + h)} {j(x)} {j(y + h - r)}",
        f"Q {j(x)} {j(y + h / 2)} {j(x)} {j(y + r)}",
        f"Q {j(x)} {j(y)} {j(x + r)} {j(y)}",
    ]
    return " ".join(pts)


def _svg_header(width: int, height: int, title: str, subtitle: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
        "  <defs>",
        '    <marker id="ex-arr" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7.5" markerHeight="7.5" orient="auto-start-reverse">',
        '      <path d="M 1 1.5 L 8.8 5 L 1 8.5" fill="none" stroke="#1e293b" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>',
        "    </marker>",
        '    <pattern id="ex-grid" width="24" height="24" patternUnits="userSpaceOnUse">',
        '      <path d="M 24 0 L 0 0 0 24" fill="none" stroke="#e2e8f0" stroke-width="0.7" opacity="0.65"/>',
        "    </pattern>",
        "  </defs>",
        f'  <rect x="0" y="0" width="{width}" height="{height}" rx="8" fill="#FCFBF8"/>',
        f'  <rect x="0" y="0" width="{width}" height="{height}" rx="8" fill="url(#ex-grid)"/>',
        f'  <text x="32" y="38" font-family="{FONT}" font-size="22" font-weight="700" fill="#0f172a">{escape(title)}</text>',
        f'  <text x="32" y="61" font-family="{FONT}" font-size="13.5" fill="#475569">{escape(subtitle)}</text>',
    ]


def _svg_box(
    x: float,
    y: float,
    w: float,
    h: float,
    fill: str,
    stroke: str,
    header: str,
    lines: list[str],
    rng: random.Random,
    badge: str = "",
) -> list[str]:
    out = [
        f'  <path d="{_jitter_rect_path(x + 2, y + 3, w, h, 10, rng)}" fill="#cbd5e1" opacity="0.35"/>',
        f'  <path d="{_jitter_rect_path(x, y, w, h, 10, rng)}" fill="{fill}" stroke="{stroke}" stroke-width="2.1" stroke-linejoin="round"/>',
    ]
    if badge:
        bw = max(56, len(badge) * 6.8 + 14)
        out.append(
            f'  <rect x="{x + w - bw - 10:.1f}" y="{y + 8:.1f}" width="{bw:.1f}" height="18" rx="4" fill="{stroke}" opacity="0.14"/>'
            f'<text x="{x + w - bw / 2 - 10:.1f}" y="{y + 20.5:.1f}" text-anchor="middle" font-family="{FONT}" font-size="10.5" font-weight="700" fill="{stroke}">{escape(badge)}</text>'
        )
    out.append(
        f'  <text x="{x + 14:.1f}" y="{y + 26:.1f}" font-family="{FONT}" font-size="14.5" font-weight="700" fill="#0f172a">{escape(header)}</text>'
    )
    for idx, ln in enumerate(lines):
        out.append(
            f'  <text x="{x + 14:.1f}" y="{y + 46 + idx * 17:.1f}" font-family="{FONT}" font-size="11.8" fill="#334155">{escape(ln)}</text>'
        )
    return out


def _svg_arrow(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    label: str,
    rng: random.Random,
    color: str = "#1e293b",
    dashed: bool = False,
    label_dy: float = -12.0,
) -> list[str]:
    mx = (x1 + x2) / 2.0 + rng.uniform(-1.8, 1.8)
    my = (y1 + y2) / 2.0 + rng.uniform(-1.8, 1.8)
    dash = ' stroke-dasharray="7 5"' if dashed else ""
    out = [
        f'  <path d="M {x1:.1f} {y1:.1f} Q {mx:.1f} {my:.1f} {x2:.1f} {y2:.1f}" fill="none" stroke="{color}" stroke-width="2.1" stroke-linecap="round"{dash} marker-end="url(#ex-arr)"/>'
    ]
    if label:
        bw = max(56.0, len(label) * 6.9 + 16.0)
        lx = mx - bw / 2.0
        ly = my + label_dy - 10.0
        out.append(
            f'  <rect x="{lx:.1f}" y="{ly:.1f}" width="{bw:.1f}" height="20" rx="4" fill="#FCFBF8" stroke="{color}" stroke-width="1.1"/>'
            f'<text x="{mx:.1f}" y="{ly + 14:.1f}" text-anchor="middle" font-family="{FONT}" font-size="11.2" font-weight="700" fill="{color}">{escape(label)}</text>'
        )
    return out


def _excalidraw_doc(nodes: list[dict]) -> dict:
    elements = []
    for n in nodes:
        rid = str(uuid.uuid4())
        elements.append(
            {
                "id": rid,
                "type": "rectangle",
                "x": n["x"],
                "y": n["y"],
                "width": n["w"],
                "height": n["h"],
                "strokeColor": n["stroke"],
                "backgroundColor": n["fill"],
                "fillStyle": "solid",
                "strokeWidth": 2,
                "roughness": 1,
                "roundness": {"type": 3},
                "opacity": 100,
            }
        )
        elements.append(
            {
                "id": str(uuid.uuid4()),
                "type": "text",
                "x": n["x"] + 12,
                "y": n["y"] + 12,
                "width": n["w"] - 24,
                "height": n["h"] - 24,
                "text": n["header"] + "\n" + "\n".join(n["lines"]),
                "fontSize": 14,
                "fontFamily": 1,
                "strokeColor": "#0f172a",
            }
        )
    return {
        "type": "excalidraw",
        "version": 2,
        "source": "revenue-deal-prep-agent",
        "elements": elements,
        "appState": {"viewBackgroundColor": "#FCFBF8", "gridSize": 24},
    }


def build_architecture_diagram() -> tuple[dict, str]:
    rng = random.Random(42)
    width, height = 1360, 500
    svg = _svg_header(
        width,
        height,
        "Revenue & Deal-Prep Agent — Multi-MCP System Architecture",
        "Parallel FastMCP connectors (CRM + Call Transcripts + Billing), Bedrock synthesis, citation verifier, and idempotent CRM write-back",
    )

    nodes = [
        {
            "x": 30, "y": 170, "w": 215, "h": 145,
            "fill": "#eef2ff", "stroke": "#4338ca", "badge": "CloudFront + S3",
            "header": "Deal-Prep Workbench",
            "lines": [
                "Select account (25 enterprise)",
                "Parallel vs Sequential toggle",
                "Clickable [MM:SS] & INV cards",
                "Slack Block-Kit copy export",
                "3x retry CRM sync trigger",
            ],
        },
        {
            "x": 295, "y": 160, "w": 245, "h": 165,
            "fill": "#f8fafc", "stroke": "#334155", "badge": "FastAPI / Lambda",
            "header": "Parallel MCP Orchestrator",
            "lines": [
                "asyncio.gather fan-out",
                "Per-connector timeout guard",
                "Graceful partial degradation",
                "Routes /api/brief & /api/sync",
                "Rate-limiter Lambda Layer v2",
            ],
        },
        {
            "x": 605, "y": 90, "w": 265, "h": 105,
            "fill": "#ecfdf5", "stroke": "#047857", "badge": "FastMCP #1",
            "header": "crm_mcp (Salesforce-style)",
            "lines": [
                "get_account_opportunity()",
                "list_open_tasks()",
                "sync_crm_followup_task() [WRITE]",
            ],
        },
        {
            "x": 605, "y": 215, "w": 265, "h": 95,
            "fill": "#eff6ff", "stroke": "#1d4ed8", "badge": "FastMCP #2",
            "header": "transcripts_mcp (Gong-style)",
            "lines": [
                "get_call_transcripts()",
                "Timestamped [MM:SS] turns",
                "Read-only discovery records",
            ],
        },
        {
            "x": 605, "y": 330, "w": 265, "h": 105,
            "fill": "#fff7ed", "stroke": "#c2410c", "badge": "FastMCP #3",
            "header": "billing_mcp (Stripe-style)",
            "lines": [
                "get_billing_and_api_logs()",
                "INV-xxxx invoices & disputes",
                "LOG-xxxx 4xx/5xx & retries",
            ],
        },
        {
            "x": 935, "y": 105, "w": 195, "h": 120,
            "fill": "#fefce8", "stroke": "#a16207", "badge": "AWS Bedrock",
            "header": "Claude Haiku 4.5",
            "lines": [
                "Strict Pydantic DealBrief",
                "Cross-source synthesis",
                "Risk + Blockers + Actions",
                "Tenacity retry backoff",
            ],
        },
        {
            "x": 935, "y": 260, "w": 195, "h": 125,
            "fill": "#fdf2f8", "stroke": "#be185d", "badge": "Deterministic",
            "header": "Citation Link Verifier",
            "lines": [
                "Checks every [MM:SS] ref",
                "Checks INV-xxx & LOG-xxx",
                "Attaches verbatim excerpt",
                "Flags unverified refs",
            ],
        },
        {
            "x": 1165, "y": 105, "w": 170, "h": 120,
            "fill": "#eef2ff", "stroke": "#4338ca", "badge": "Export",
            "header": "Slack + Deal Brief",
            "lines": [
                "#deal-room Markdown",
                "Slack Block-Kit JSON",
                "Verified citation badges",
                "Degraded banner if any",
            ],
        },
        {
            "x": 1165, "y": 260, "w": 170, "h": 125,
            "fill": "#ecfdf5", "stroke": "#047857", "badge": "Idempotent",
            "header": "CRM Write-Back DB",
            "lines": [
                "PostgreSQL / SQLite DDL",
                "SHA-256 idempotency_key",
                "ON CONFLICT DO NOTHING",
                "0 duplicates on retry",
            ],
        },
    ]

    for n in nodes:
        svg.extend(_svg_box(n["x"], n["y"], n["w"], n["h"], n["fill"], n["stroke"], n["header"], n["lines"], rng, n["badge"]))

    # Arrows
    svg.extend(_svg_arrow(245, 242, 295, 242, "HTTPS", rng, "#4338ca"))
    svg.extend(_svg_arrow(540, 210, 605, 142, "async #1", rng, "#047857"))
    svg.extend(_svg_arrow(540, 245, 605, 260, "async #2", rng, "#1d4ed8"))
    svg.extend(_svg_arrow(540, 285, 605, 380, "async #3", rng, "#c2410c"))
    svg.extend(_svg_arrow(870, 150, 935, 155, "context", rng, "#334155"))
    svg.extend(_svg_arrow(870, 260, 935, 180, "", rng, "#334155"))
    svg.extend(_svg_arrow(870, 375, 935, 200, "", rng, "#334155"))
    svg.extend(_svg_arrow(1032, 225, 1032, 260, "verify", rng, "#be185d"))
    svg.extend(_svg_arrow(1130, 165, 1165, 165, "render", rng, "#4338ca"))
    svg.extend(_svg_arrow(1130, 322, 1165, 322, "sync", rng, "#047857", dashed=True))

    svg.append("</svg>")
    return _excalidraw_doc(nodes), "\n".join(svg)


def build_sequence_diagram() -> tuple[dict, str]:
    rng = random.Random(99)
    width, height = 1360, 560
    svg = _svg_header(
        width,
        height,
        "Parallel MCP Fetch, Citation Verification & Idempotent CRM Sync Sequence",
        "Concurrent 3-connector fan-out with timeout isolation, verified citations, and zero-duplicate CRM task write-back under retries",
    )

    actors = [
        ("AE / SE UI", 105, "#4338ca", "#eef2ff"),
        ("Orchestrator", 325, "#334155", "#f8fafc"),
        ("3x FastMCP", 575, "#047857", "#ecfdf5"),
        ("AWS Bedrock", 830, "#a16207", "#fefce8"),
        ("Citation Verifier", 1055, "#be185d", "#fdf2f8"),
        ("CRM Ledger DB", 1255, "#047857", "#ecfdf5"),
    ]

    nodes = []
    for name, cx, stroke, fill in actors:
        x = cx - 80
        nodes.append({"x": x, "y": 84, "w": 160, "h": 42, "fill": fill, "stroke": stroke, "header": name, "lines": []})
        svg.append(f'  <path d="{_jitter_rect_path(x, 84, 160, 42, 8, rng)}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
        svg.append(f'  <text x="{cx}" y="110" text-anchor="middle" font-family="{FONT}" font-size="13.5" font-weight="700" fill="#0f172a">{escape(name)}</text>')
        svg.append(f'  <line x1="{cx}" y1="126" x2="{cx}" y2="530" stroke="#94a3b8" stroke-width="1.6" stroke-dasharray="6 5"/>')

    # Parallel fan-out highlight band
    svg.append(f'  <rect x="295" y="182" width="320" height="84" rx="8" fill="#ecfdf5" stroke="#047857" stroke-width="1.4" stroke-dasharray="5 4" opacity="0.65"/>')
    svg.append(f'  <text x="308" y="199" font-family="{FONT}" font-size="11.2" font-weight="700" fill="#047857">par asyncio.gather (timeout=1.5s/connector)</text>')

    steps = [
        (105, 325, 160, "1. POST /api/brief (account_id, parallel)", "#4338ca", False),
        (325, 575, 214, "2a. crm_mcp + transcripts_mcp + billing_mcp", "#047857", False),
        (575, 325, 250, "2b. Merged records + timings (or degraded flag)", "#047857", True),
        (325, 830, 296, "3. Synthesize strict DealBrief JSON (Claude Haiku 4.5)", "#a16207", False),
        (830, 325, 336, "4. Raw DealBrief JSON with [MM:SS] / INV / LOG refs", "#a16207", True),
        (325, 1055, 376, "5. Verify every evidence_ref against fetched index", "#be185d", False),
        (1055, 105, 416, "6. Render verified DealBrief + Slack Block-Kit export", "#4338ca", True),
        (105, 1255, 462, "7. POST /api/sync-task (3x webhook retry simulation)", "#047857", False),
        (1255, 105, 504, "8. Attempt #1: created | #2 & #3: already_synced (0 dupes)", "#047857", True),
    ]
    for x1, x2, y, lbl, col, dashed in steps:
        svg.extend(_svg_arrow(x1, y, x2, y, lbl, rng, col, dashed=dashed, label_dy=-11.0))

    svg.append("</svg>")
    return _excalidraw_doc(nodes), "\n".join(svg)


def main() -> None:
    arch_json, arch_svg = build_architecture_diagram()
    seq_json, seq_svg = build_sequence_diagram()

    (DOCS_DIR / "architecture.excalidraw").write_text(json.dumps(arch_json, indent=2), encoding="utf-8")
    (DOCS_DIR / "architecture.svg").write_text(arch_svg, encoding="utf-8")
    (DOCS_DIR / "sequence_diagram.excalidraw").write_text(json.dumps(seq_json, indent=2), encoding="utf-8")
    (DOCS_DIR / "sequence_diagram.svg").write_text(seq_svg, encoding="utf-8")

    for name in ("architecture.excalidraw", "architecture.svg", "sequence_diagram.excalidraw", "sequence_diagram.svg"):
        shutil.copy2(DOCS_DIR / name, WEB_DIR / name)

    print("Generated Excalidraw .svg and .excalidraw diagrams in docs/ and web/.")


if __name__ == "__main__":
    main()
