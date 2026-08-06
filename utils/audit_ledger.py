"""Append-only JSONL audit ledger for OMS lifecycle events."""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from typing import Any, Dict, Optional

_LOCK = threading.Lock()
DEFAULT_PATH = os.path.join("logs", "oms_audit.jsonl")


def _utcnow() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def audit_path() -> str:
    return os.getenv("ARBITRAX_OMS_AUDIT_PATH", DEFAULT_PATH)


def audit_event(event: str, **fields: Any) -> None:
    """Write one structured OMS audit record. Never raises to callers."""
    record: Dict[str, Any] = {
        "ts": _utcnow(),
        "event": event,
    }
    for key, value in fields.items():
        if value is not None:
            record[key] = value
    path = audit_path()
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        line = json.dumps(record, default=str, separators=(",", ":"))
        with _LOCK:
            with open(path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
    except Exception:
        pass


def read_audit_events(
    path: Optional[str] = None,
    since_ts: Optional[str] = None,
) -> list[Dict[str, Any]]:
    path = path or audit_path()
    if not os.path.exists(path):
        return []
    rows: list[Dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if since_ts and str(row.get("ts", "")) < since_ts:
                continue
            rows.append(row)
    return rows
