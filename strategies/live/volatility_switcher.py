from utils.logger import log_event
from strategies.live.base import BaseStrategy


class Strategy(BaseStrategy):
    symbol = "BTC/USD"

    def __init__(self, bus, wallet_id, user_profile=None, **deps):
        super().__init__(bus, wallet_id, user_profile, **deps)
        self.lookback = 50
        self.atr_period = 14
        self.mode_threshold = 0.02

    def run(self):
        try:
            if self.warming_up(self.lookback, timeframe="15m"):
                return self.hold_warming()

            df = self.bars_df(timeframe="15m", limit=self.lookback)
            df["H-L"] = df["high"] - df["low"]
            df["H-PC"] = abs(df["high"] - df["close"].shift(1))
            df["L-PC"] = abs(df["low"] - df["close"].shift(1))
            df["TR"] = df[["H-L", "H-PC", "L-PC"]].max(axis=1)
            df["ATR"] = df["TR"].rolling(self.atr_period).mean()
            df.dropna(inplace=True)
            if df.empty:
                return self.hold_warming()

            latest_atr = float(df["ATR"].iloc[-1])
            normalized_atr = latest_atr / float(df["close"].iloc[-1])

            if normalized_atr > self.mode_threshold:
                log_event("VOL_SWITCH", f"High Volatility Mode | nATR={normalized_atr:.4f}")
                return self.create_trade("activate_trend_following", normalized_atr)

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
            "exposure": 0.0,
        }
        log_event("VOL_SWITCH_DECISION", f"{trade}")
        return trade
