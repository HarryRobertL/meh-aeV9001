"""Deterministic Patricia strategy selector — AI ranking without randomness."""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Tuple

from utils.logger import log_event
from utils.performance import get_strategy_metrics
from utils.strategy_state import load_strategy_state

DEFAULT_ALLOWLIST = [
    "mean_reversion",
    "supertrend",
    "breakout",
    "grid_trading",
]

DEFAULT_PATRICIA = {
    "max_active": 3,
    "min_sharpe": 1.2,
    "max_drawdown": 0.15,
    "require_positive_pnl": True,
    "fallback": "top_k_by_score",
}


def _load_config() -> Dict[str, Any]:
    path = os.path.join("config", "strategy_config.json")
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def score_strategy(metrics: Dict[str, float]) -> float:
    sharpe = float(metrics.get("sharpe", 0.0))
    drawdown = float(metrics.get("drawdown", 0.0))
    pnl = float(metrics.get("pnl", 0.0))
    sign = 1.0 if pnl > 0 else (-1.0 if pnl < 0 else 0.0)
    return sharpe - (2.0 * drawdown) + (0.1 * sign)


class Patricia:
    def __init__(self, user_id: str):
        self.user_id = user_id
        self.memory: Dict[str, Any] = {}
        cfg = _load_config()
        self.allowlist: List[str] = list(
            cfg.get("live_allowlist") or cfg.get("active_strategies") or DEFAULT_ALLOWLIST
        )
        self.patricia_cfg: Dict[str, Any] = {
            **DEFAULT_PATRICIA,
            **(cfg.get("patricia") or {}),
        }

    def get_active_strategies(self) -> List[str]:
        try:
            log_event("PATRICIA_WAKE", f"Evaluating optimal strategy mix for {self.user_id}")
            strategy_state = load_strategy_state()
            pool = [
                s
                for s in self.allowlist
                if strategy_state.get(s, True)
            ]
            if not pool:
                log_event(
                    "PATRICIA_DECISION",
                    {"selected": [], "scores": {}, "reason": "empty_allowlist"},
                )
                return []

            performance_data = get_strategy_metrics(self.user_id)
            scored: List[Tuple[str, float, Dict[str, float]]] = []
            for strat in pool:
                metrics = performance_data.get(strat, {"sharpe": 0.0, "drawdown": 1.0, "pnl": 0.0})
                scored.append((strat, score_strategy(metrics), metrics))

            # Stable sort: higher score first, then name ascending for ties
            scored.sort(key=lambda x: (-x[1], x[0]))

            min_sharpe = float(self.patricia_cfg.get("min_sharpe", 1.2))
            max_dd = float(self.patricia_cfg.get("max_drawdown", 0.15))
            require_pnl = bool(self.patricia_cfg.get("require_positive_pnl", True))
            max_active = int(self.patricia_cfg.get("max_active", 3))
            fallback = str(self.patricia_cfg.get("fallback", "top_k_by_score"))

            passed = []
            for name, _sc, metrics in scored:
                sharpe = float(metrics.get("sharpe", 0.0))
                drawdown = float(metrics.get("drawdown", 1.0))
                pnl = float(metrics.get("pnl", 0.0))
                if sharpe > min_sharpe and drawdown < max_dd and (not require_pnl or pnl > 0):
                    passed.append(name)

            reason = "threshold_pass"
            if passed:
                selected = passed[:max_active]
            elif fallback == "top_k_by_score":
                selected = [name for name, _, _ in scored[:max_active]]
                reason = "top_k_by_score"
            else:
                selected = []
                reason = "fail_closed_empty"

            scores = {name: round(sc, 6) for name, sc, _ in scored}
            decision = {"selected": selected, "scores": scores, "reason": reason}
            self.memory["last_decision"] = decision
            log_event("PATRICIA_DECISION", decision)
            # Keep string list for legacy runtime parsers that expect list-like
            log_event("STRATEGIES_SELECTED", selected)
            return selected

        except Exception as e:
            log_event("PATRICIA_ERROR", str(e))
            return []
