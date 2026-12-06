"""Gong-style discovery call transcripts store with [MM:SS] timestamped turns."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATA_PATH = REPO_ROOT / "data" / "accounts_25.json"


class TranscriptsStore:
    """Read-only Gong-style call transcript connector store."""

    def __init__(self, data_path: Optional[Path] = None) -> None:
        self.data_path = data_path or DEFAULT_DATA_PATH
        self._by_account: dict[str, list[dict[str, Any]]] = {}
        self._load()

    def _load(self) -> None:
        if not self.data_path.exists():
            return
        payload = json.loads(self.data_path.read_text(encoding="utf-8"))
        for acc in payload.get("accounts", []):
            self._by_account[acc["account_id"]] = acc.get("transcripts", [])

    def get_call_transcripts(self, account_id: str) -> dict[str, Any]:
        transcripts = self._by_account.get(account_id)
        if transcripts is None:
            return {"account_id": account_id, "found": False, "calls": [], "valid_timestamps": []}
        valid_ts: list[str] = []
        for call in transcripts:
            for turn in call.get("turns", []):
                ts = turn.get("ts")
                if ts:
                    valid_ts.append(ts)
        return {
            "account_id": account_id,
            "found": True,
            "call_count": len(transcripts),
            "calls": transcripts,
            "valid_timestamps": sorted(set(valid_ts)),
        }
