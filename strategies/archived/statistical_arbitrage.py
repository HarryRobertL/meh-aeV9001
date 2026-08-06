"""ARCHIVED — not on the live execution path. Class is ArchivedStrategy (inert to Executor)."""

import pandas as pd
from utils.logger import log_event
from strategies.live.base import BaseStrategy


class ArchivedStrategy(BaseStrategy):
    symbol = "ETH/USD"
    symbols = ["ETH/USD", "ETC/USD"]

    def __init__(self, bus, wallet_id, user_profile=None, **deps):
        super().__init__(bus, wallet_id, user_profile, **deps)
        self.asset_a = "ETH/USD"
        self.asset_b = "ETC/USD"
        self.lookback = 100
        self.spread_threshold = 2.0

    def run(self):
        try:
            if self.warming_up(self.lookback, timeframe="5m", symbol=self.asset_a):
                return self.hold_warming()
            if self.warming_up(self.lookback, timeframe="5m", symbol=self.asset_b):
                return self.hold_warming()

            df_a = self.bars_df(symbol=self.asset_a, timeframe="5m", limit=self.lookback)
            df_b = self.bars_df(symbol=self.asset_b, timeframe="5m", limit=self.lookback)

            merged = pd.merge(
                df_a[["timestamp", "close"]],
                df_b[["timestamp", "close"]],
                on="timestamp",
                suffixes=("_a", "_b"),
            )
            if merged.empty:
                return self.hold_warming()

            merged["spread"] = merged["close_a"] - merged["close_b"]
            spread_mean = merged["spread"].mean()
            spread_std = merged["spread"].std()
            z_score = (merged["spread"].iloc[-1] - spread_mean) / (spread_std + 1e-6)

            log_event("STAT_ARB", f"Spread: {merged['spread'].iloc[-1]:.2f} | z-score: {z_score:.2f}")

            if z_score > self.spread_threshold:
                return self.create_trade(
                    "short_a_long_b",
                    float(merged["close_a"].iloc[-1]),
                    float(merged["close_b"].iloc[-1]),
                    float(z_score),
                )
            if z_score < -self.spread_threshold:
                return self.create_trade(
                    "long_a_short_b",
                    float(merged["close_a"].iloc[-1]),
                    float(merged["close_b"].iloc[-1]),
                    float(z_score),
                )

            return {"signal": "hold", "z_score": float(z_score), "exposure": 0.0}
        except Exception as e:
            log_event("STAT_ARB_ERROR", str(e))
            return {"signal": "error", "details": str(e)}

    def create_trade(self, side, price_a, price_b, z_score):
        trade = {
            "side": side,
            "pair": f"{self.asset_a} vs {self.asset_b}",
            "price_a": price_a,
            "price_b": price_b,
            "z_score": z_score,
            "amount": 0.75,
            "strategy": "statistical_arbitrage",
            "wallet": self.wallet_id,
            "exposure": 0.75,
        }
        log_event("STAT_ARB_TRADE", f"{trade}")
        return trade
