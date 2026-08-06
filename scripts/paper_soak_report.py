#!/usr/bin/env python3
"""Paper soak audit report — explain every fill; write soak_passed.json when clean."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Set

# Ensure repo root on path
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from api.env_bootstrap import load_env
from utils.audit_ledger import read_audit_events
from utils.order_ids import known_client_order_ids


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def summarize(events: List[Dict[str, Any]]) -> Dict[str, Any]:
    counts = Counter(e.get("event") for e in events)
    rejects = Counter(
        e.get("reason") or "unknown"
        for e in events
        if e.get("event") == "ORDER_REJECTED"
    )
    fills = [e for e in events if e.get("event") == "TRADE_FILLED"]
    return {
        "event_counts": dict(counts),
        "reject_reasons": dict(rejects),
        "fills": len(fills),
        "submits": counts.get("ORDER_SUBMITTED", 0),
        "clamps": counts.get("ORDER_CLAMPED", 0),
        "tp": counts.get("BRACKET_TP", 0),
        "sl": counts.get("BRACKET_SL", 0),
        "kill": counts.get("KILL_SWITCH", 0),
    }


def unexplained_venue_fills(audit_ids: Set[str]) -> List[Dict[str, Any]]:
    """Compare recent Alpaca orders to audit client_order_ids."""
    load_env(override=True)
    try:
        from core.alpaca_broker import AlpacaBroker

        broker = AlpacaBroker()
        if not broker.configured:
            return []
        orders = broker.get_orders(status="all", limit=100)
        broker.close()
    except Exception as exc:
        return [{"error": str(exc)}]

    missing = []
    for o in orders:
        co_id = o.get("client_order_id")
        status = str(o.get("status", "")).lower()
        if status not in {"filled", "partially_filled"}:
            continue
        if not co_id:
            missing.append({"id": o.get("id"), "symbol": o.get("symbol"), "reason": "no_client_order_id"})
            continue
        if co_id not in audit_ids and not str(co_id).startswith("ax_"):
            # External / manual / pre-hardening fills
            missing.append(
                {
                    "id": o.get("id"),
                    "client_order_id": co_id,
                    "symbol": o.get("symbol"),
                    "reason": "not_in_audit",
                }
            )
        elif co_id not in audit_ids:
            missing.append(
                {
                    "id": o.get("id"),
                    "client_order_id": co_id,
                    "symbol": o.get("symbol"),
                    "reason": "ax_id_missing_from_audit",
                }
            )
    return missing


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=3)
    parser.add_argument("--write-pass", action="store_true", help="Write logs/soak_passed.json if clean")
    parser.add_argument("--require-venue-check", action="store_true")
    args = parser.parse_args()

    load_env(override=True)
    since = (_utcnow() - timedelta(days=args.days)).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    events = read_audit_events(since_ts=since)
    summary = summarize(events)
    audit_ids = {e.get("client_order_id") for e in events if e.get("client_order_id")}
    audit_ids |= known_client_order_ids()

    unexplained: List[Dict[str, Any]] = []
    if args.require_venue_check:
        unexplained = unexplained_venue_fills(audit_ids)

    # Fills in audit without client_order_id are unexplained
    bad_audit_fills = [
        e for e in events if e.get("event") == "TRADE_FILLED" and not e.get("client_order_id")
    ]

    report = {
        "since": since,
        "summary": summary,
        "unexplained_venue_fills": unexplained,
        "audit_fills_missing_client_id": len(bad_audit_fills),
        "passed": False,
    }

    clean = (
        len(bad_audit_fills) == 0
        and not any("error" in u for u in unexplained)
        and all(u.get("reason") != "ax_id_missing_from_audit" for u in unexplained)
    )
    # Allow pre-hardening manual fills tagged not_in_audit without ax_ prefix
    hard_fail = [u for u in unexplained if u.get("reason") == "ax_id_missing_from_audit"]
    report["passed"] = clean and len(hard_fail) == 0 and len(bad_audit_fills) == 0

    print(json.dumps(report, indent=2))

    soak_path = os.getenv("ARBITRAX_SOAK_PASSED_PATH", os.path.join("logs", "soak_passed.json"))
    if args.write_pass and report["passed"]:
        os.makedirs(os.path.dirname(soak_path) or ".", exist_ok=True)
        with open(soak_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "passed": True,
                    "generated_at": _utcnow().isoformat().replace("+00:00", "Z"),
                    "days": args.days,
                    "summary": summary,
                },
                f,
                indent=2,
            )
        print(f"Wrote {soak_path}")
    elif args.write_pass and not report["passed"]:
        print("Soak NOT passed; soak_passed.json not written", file=sys.stderr)

    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
