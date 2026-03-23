
import pandas as pd
import numpy as np
import datetime
from utils.logger import log_event
from utils.performance import fetch_strategy_performance_logs

class Strategy:
    def __init__(self, exchange_client, wallet_id, user_profile):
        self.client = exchange_client
        self.wallet_id = wallet_id
        self.user_profile = user_profile
        self.strategy_pool = [
            "supertrend",
            "mean_reversion",
            "grid_trading",
            "breakout",
            "arbitrage",
            "triangular_arbitrage",
            "sentiment_nlp",
            "statistical_arbitrage",
            "volatility_switcher"
        ]
        self.allocation_thresholds = {
            "sharpe_min": 1.2,
            "drawdown_max": 0.15,
            "volatility_max": 0.25
        }

    def run(self):
        logs_df = fetch_strategy_performance_logs(self.wallet_id)
        if logs_df.empty:
            log_event("QUANT_SWITCHER", "No strategy performance data found.")
            return {"signal": "hold", "exposure": 0.0}

        decisions = []
        for strategy in self.strategy_pool:
            strat_df = logs_df[logs_df["strategy"] == strategy].copy()
            if strat_df.empty or len(strat_df) < 10:
                continue

            strat_df["returns"] = strat_df["pnl"].pct_change().fillna(0)
            sharpe = np.mean(strat_df["returns"]) / (np.std(strat_df["returns"]) + 1e-6)
            drawdown = self.calculate_max_drawdown(strat_df["returns"].cumsum())
            volatility = np.std(strat_df["returns"])

            if sharpe > self.allocation_thresholds["sharpe_min"] and drawdown < self.allocation_thresholds["drawdown_max"]:
                weight = round(min(1.0, sharpe / 2), 2)
                decisions.append({
                    "strategy": strategy,
                    "weight": weight,
                    "sharpe": round(sharpe, 2),
                    "drawdown": round(drawdown, 3),
                    "volatility": round(volatility, 3)
                })

        if decisions:
            log_event("QUANT_SWITCH_DECISION", f"{decisions}")
            return {
                "signal": "allocate",
                "strategies": decisions,
                "exposure": sum([d["weight"] for d in decisions])
            }

        return {"signal": "hold", "exposure": 0.0}

    def calculate_max_drawdown(self, cumulative_returns):
        peak = cumulative_returns.cummax()
        drawdown = (cumulative_returns - peak)
        return abs(drawdown.min())
