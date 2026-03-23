
import pandas as pd
import numpy as np
from utils.logger import log_event

class Strategy:
    def __init__(self, exchange_client, wallet_id, user_profile):
        self.client = exchange_client
        self.wallet_id = wallet_id
        self.user_profile = user_profile
        self.asset_a = "ETH/USDT"
        self.asset_b = "ETC/USDT"
        self.lookback = 100
        self.spread_threshold = 2.0  # z-score

    def run(self):
        try:
            prices_a = self.client.fetch_ohlcv(self.asset_a, timeframe='5m', limit=self.lookback)
            prices_b = self.client.fetch_ohlcv(self.asset_b, timeframe='5m', limit=self.lookback)

            df_a = pd.DataFrame(prices_a, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
            df_b = pd.DataFrame(prices_b, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])

            # Align timestamps and calculate spread
            merged = pd.merge(df_a[['timestamp', 'close']], df_b[['timestamp', 'close']], on='timestamp', suffixes=('_a', '_b'))
            merged['spread'] = merged['close_a'] - merged['close_b']
            spread_mean = merged['spread'].mean()
            spread_std = merged['spread'].std()
            z_score = (merged['spread'].iloc[-1] - spread_mean) / (spread_std + 1e-6)

            log_event("STAT_ARB", f"Spread: {merged['spread'].iloc[-1]:.2f} | z-score: {z_score:.2f}")

            if z_score > self.spread_threshold:
                return self.create_trade("short_a_long_b", merged['close_a'].iloc[-1], merged['close_b'].iloc[-1], z_score)
            elif z_score < -self.spread_threshold:
                return self.create_trade("long_a_short_b", merged['close_a'].iloc[-1], merged['close_b'].iloc[-1], z_score)

            return {"signal": "hold", "z_score": z_score, "exposure": 0.0}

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
            "exposure": 0.75
        }
        log_event("STAT_ARB_TRADE", f"{trade}")
        return trade
