import numpy as np
import pandas as pd
from utils.logger import log_event
from utils.performance import get_strategy_metrics
from strategies.live.base import BaseStrategy


class Strategy(BaseStrategy):
    symbol = "BTC/USD"

    def __init__(self, bus, wallet_id, user_profile=None, **deps):
        super().__init__(bus, wallet_id, user_profile, **deps)
        self.strategy_pool = [
            "supertrend",
            "mean_reversion",
            "grid_trading",
            "breakout",
            "arbitrage",
            "triangular_arbitrage",
            "sentiment_nlp",
            "statistical_arbitrage",
            "volatility_switcher",
        ]
        self.allocation_thresholds = {
            "sharpe_min": 1.2,
            "drawdown_max": 0.15,
            "volatility_max": 0.25,
        }

    def run(self):
        metrics = get_strategy_metrics(self.wallet_id)
        if not metrics:
            log_event("QUANT_SWITCHER", "No strategy performance data found.")
            return {"signal": "hold", "exposure": 0.0}

        # Build a synthetic frame from log-backed metrics for allocation.
        rows = []
        for strategy, values in metrics.items():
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
            return {"signal": "hold", "exposure": 0.0}

        decisions = []
        for strategy in self.strategy_pool:
            row = logs_df[logs_df["strategy"] == strategy]
            if row.empty:
                continue
            sharpe = float(row["sharpe"].iloc[0])
            drawdown = float(row["drawdown"].iloc[0])
            volatility = abs(float(row["pnl"].iloc[0])) * 0.01

            if (
                sharpe > self.allocation_thresholds["sharpe_min"]
                and drawdown < self.allocation_thresholds["drawdown_max"]
                and volatility < self.allocation_thresholds["volatility_max"]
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
            log_event("QUANT_SWITCH_DECISION", f"{decisions}")
            return {
                "signal": "allocate",
                "strategies": decisions,
                "exposure": sum(d["weight"] for d in decisions),
            }

        return {"signal": "hold", "exposure": 0.0}
