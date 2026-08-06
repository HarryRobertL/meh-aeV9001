"""Advisory strategy allocator — NOT on the live execution path.

Executor / Patricia never import this module as a tradeable strategy.
Use from research notebooks or offline tooling only.
"""

from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd

from utils.logger import log_event
from utils.performance import get_strategy_metrics

# Live allowlist only — archived/meta names are never suggested for execution.
STRATEGY_POOL = [
    "mean_reversion",
    "supertrend",
    "breakout",
    "grid_trading",
]

ALLOCATION_THRESHOLDS = {
    "sharpe_min": 1.2,
    "drawdown_max": 0.15,
    "volatility_max": 0.25,
}


def suggest_allocations(wallet_id: str) -> Dict[str, Any]:
    """Return advisory weights; does not submit orders or emit trade intents."""
    metrics = get_strategy_metrics(wallet_id)
    if not metrics:
        log_event("QUANT_SWITCHER", "No strategy performance data found.")
        return {"signal": "hold", "strategies": [], "exposure": 0.0}

    rows = []
    for strategy, values in metrics.items():
        if strategy not in STRATEGY_POOL:
            continue
        rows.append(
            {
                "strategy": strategy,
                "pnl": values.get("pnl", 0.0),
                "sharpe": values.get("sharpe", 0.0),
                "drawdown": values.get("drawdown", 0.0),
            }
        )
    logs_df = pd.DataFrame(rows)
    if logs_df.empty:
        return {"signal": "hold", "strategies": [], "exposure": 0.0}

    decisions: List[Dict[str, Any]] = []
    for strategy in STRATEGY_POOL:
        row = logs_df[logs_df["strategy"] == strategy]
        if row.empty:
            continue
        sharpe = float(row["sharpe"].iloc[0])
        drawdown = float(row["drawdown"].iloc[0])
        volatility = abs(float(row["pnl"].iloc[0])) * 0.01

        if (
            sharpe > ALLOCATION_THRESHOLDS["sharpe_min"]
            and drawdown < ALLOCATION_THRESHOLDS["drawdown_max"]
            and volatility < ALLOCATION_THRESHOLDS["volatility_max"]
        ):
            weight = round(min(1.0, sharpe / 2), 2)
            decisions.append(
                {
                    "strategy": strategy,
                    "weight": weight,
                    "sharpe": round(sharpe, 2),
                    "drawdown": round(drawdown, 3),
                    "volatility": round(volatility, 3),
                }
            )

    if decisions:
        log_event("QUANT_SWITCH_ADVISORY", f"{decisions}")
        return {
            "signal": "allocate",
            "strategies": decisions,
            "exposure": sum(d["weight"] for d in decisions),
        }

    return {"signal": "hold", "strategies": [], "exposure": 0.0}
