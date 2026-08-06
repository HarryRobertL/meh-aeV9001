"""Quant trend model voter — breakout vs supertrend (daemon-only).

NOT a live Strategy. QuantTrendVotingDaemon calls vote_trend_model every ~10s.
Hot path must never invoke this module.
"""

from __future__ import annotations

from typing import Any, Dict, List

from core.regime_manager import TacticalTrendSelection
from utils.logger import log_event
from utils.performance import get_strategy_metrics

TREND_CANDIDATES = ("breakout", "supertrend")

ALLOCATION_THRESHOLDS = {
    "sharpe_min": 1.2,
    "drawdown_max": 0.15,
    "volatility_max": 0.25,
}

STRATEGY_POOL = [
    "mean_reversion",
    "supertrend",
    "breakout",
    "grid_trading",
]


def _score(metrics: Dict[str, float]) -> float:
    sharpe = float(metrics.get("sharpe", 0.0))
    drawdown = float(metrics.get("drawdown", 0.0))
    pnl = float(metrics.get("pnl", 0.0))
    sign = 1.0 if pnl > 0 else (-1.0 if pnl < 0 else 0.0)
    return sharpe - (2.0 * drawdown) + (0.1 * sign)


def vote_trend_model(
    wallet_id: str,
    *,
    default: TacticalTrendSelection = TacticalTrendSelection.BREAKOUT,
) -> TacticalTrendSelection:
    """Pick breakout vs supertrend by Patricia-style score. Cold start → default."""
    metrics = get_strategy_metrics(wallet_id) or {}
    scored: List[tuple[str, float]] = []
    for name in TREND_CANDIDATES:
        m = metrics.get(name)
        if not m:
            continue
        # Require at least some signal that metrics exist (any key).
        if not isinstance(m, dict):
            continue
        scored.append((name, _score(m)))

    if len(scored) < 1:
        return default

    scored.sort(key=lambda x: x[1], reverse=True)
    winner = scored[0][0]
    log_event(
        "QUANT_VOTE",
        {"winner": winner, "scores": {n: round(s, 4) for n, s in scored}},
    )
    if winner == "supertrend":
        return TacticalTrendSelection.SUPERTREND
    return TacticalTrendSelection.BREAKOUT


def suggest_allocations(wallet_id: str) -> Dict[str, Any]:
    """Legacy advisory allocator kept for research tooling / tests."""
    metrics = get_strategy_metrics(wallet_id)
    if not metrics:
        log_event("QUANT_SWITCHER", "No strategy performance data found.")
        return {"signal": "hold", "strategies": [], "exposure": 0.0}

    decisions: List[Dict[str, Any]] = []
    for strategy in STRATEGY_POOL:
        values = metrics.get(strategy)
        if not values:
            continue
        sharpe = float(values.get("sharpe", 0.0))
        drawdown = float(values.get("drawdown", 0.0))
        volatility = abs(float(values.get("pnl", 0.0))) * 0.01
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
