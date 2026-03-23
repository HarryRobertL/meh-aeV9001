
import pandas as pd
import numpy as np
from utils.logger import log_event

class Strategy:
    def __init__(self, exchange_client, wallet_id, user_profile):
        self.client = exchange_client
        self.wallet_id = wallet_id
        self.user_profile = user_profile
        self.symbol = "SOL/USDT"
        self.lookback = 50
        self.atr_period = 14
        self.mode_threshold = 0.02  # 2% normalized ATR

    def run(self):
        try:
            candles = self.client.fetch_ohlcv(self.symbol, timeframe='15m', limit=self.lookback)
            df = pd.DataFrame(candles, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])

            df["H-L"] = df["high"] - df["low"]
            df["H-PC"] = abs(df["high"] - df["close"].shift(1))
            df["L-PC"] = abs(df["low"] - df["close"].shift(1))
            df["TR"] = df[["H-L", "H-PC", "L-PC"]].max(axis=1)
            df["ATR"] = df["TR"].rolling(self.atr_period).mean()

            df.dropna(inplace=True)
            latest_atr = df["ATR"].iloc[-1]
            normalized_atr = latest_atr / df["close"].iloc[-1]

            if normalized_atr > self.mode_threshold:
                log_event("VOL_SWITCH", f"High Volatility Mode | nATR={normalized_atr:.4f}")
                return self.create_trade("activate_trend_following", normalized_atr)
            else:
                log_event("VOL_SWITCH", f"Low Volatility Mode | nATR={normalized_atr:.4f}")
                return self.create_trade("activate_mean_reversion", normalized_atr)

        except Exception as e:
            log_event("VOL_SWITCH_ERROR", str(e))
            return {"signal": "error", "details": str(e)}

    def create_trade(self, mode, volatility_score):
        trade = {
            "mode": mode,
            "symbol": self.symbol,
            "volatility_score": volatility_score,
            "strategy": "volatility_switcher",
            "wallet": self.wallet_id,
            "exposure": 0.0
        }
        log_event("VOL_SWITCH_DECISION", f"{trade}")
        return trade
