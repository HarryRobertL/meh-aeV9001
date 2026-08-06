"""Deterministic / durable client_order_id helpers for OMS idempotency."""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
from typing import Any, Dict, Optional, Set

_LOCK = threading.Lock()
DEFAULT_STORE = os.path.join("logs", "oms_submitted_ids.json")


def normalize_symbol(symbol: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", symbol).upper()


def make_client_order_id(
    strategy_id: str,
    symbol: str,
    side: str,
    signal_key: str,
    *,
    max_len: int = 48,
) -> str:
    """
    Deterministic Alpaca client_order_id.
    Same strategy/symbol/side/bar key => same id (restart-safe).
    """
    strat = re.sub(r"[^a-z0-9]", "", strategy_id.lower())[:12] or "strat"
    sym = normalize_symbol(symbol)[:10] or "SYM"
    sd = side.lower()[:1]
    key = str(signal_key)
    digest = hashlib.sha1(f"{strategy_id}|{symbol}|{side}|{key}".encode()).hexdigest()[:10]
    raw = f"ax_{strat}_{sym}_{sd}_{digest}"
    return raw[:max_len]


def submitted_store_path() -> str:
    return os.getenv("ARBITRAX_OMS_SUBMITTED_PATH", DEFAULT_STORE)


def load_submitted_ids(path: Optional[str] = None) -> Dict[str, Any]:
    path = path or submitted_store_path()
    if not os.path.exists(path):
        return {"ids": {}}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {"ids": {}}
        data.setdefault("ids", {})
        return data
    except Exception:
        return {"ids": {}}


def has_submitted_id(client_order_id: str, path: Optional[str] = None) -> bool:
    data = load_submitted_ids(path)
    return client_order_id in data.get("ids", {})


def record_submitted_id(
    client_order_id: str,
    meta: Optional[Dict[str, Any]] = None,
    path: Optional[str] = None,
) -> None:
    path = path or submitted_store_path()
    with _LOCK:
        data = load_submitted_ids(path)
        data.setdefault("ids", {})
        data["ids"][client_order_id] = meta or {}
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, sort_keys=True)
        os.replace(tmp, path)


def known_client_order_ids(path: Optional[str] = None) -> Set[str]:
    data = load_submitted_ids(path)
    return set(data.get("ids", {}).keys())
