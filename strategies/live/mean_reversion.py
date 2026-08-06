from typing import Optional

from utils.logger import log_event
from strategies.live.base import BaseStrategy


class Strategy(BaseStrategy):
    symbol = "ETH/USD"
    signal_timeframe = "15m"

    def __init__(self, bus, wallet_id, user_profile=None, **deps):
        super().__init__(bus, wallet_id, user_profile, **deps)
        self.lookback = 20
        self.deviation_threshold = 1.5

    def on_data(self, bar) -> Optional[dict]:
        if self.warming_up(self.lookback + 10, timeframe=self.signal_timeframe):
            return self.hold_warming()

        df = self.bars_df(timeframe=self.signal_timeframe, limit=self.lookback + 10)
        df["mean"] = df["close"].rolling(window=self.lookback).mean()
        df["std"] = df["close"].rolling(window=self.lookback).std()
        df["zscore"] = (df["close"] - df["mean"]) / df["std"]
        latest = df.iloc[-1]
        price = float(bar.close)

        if latest["zscore"] > self.deviation_threshold:
            log_event("SIGNAL_SELL", f"Mean Reversion: Sell signal (z={latest['zscore']:.2f})")
            return self.create_trade("sell", price)

        if latest["zscore"] < -self.deviation_threshold:
            log_event("SIGNAL_BUY", f"Mean Reversion: Buy signal (z={latest['zscore']:.2f})")
            return self.create_trade("buy", price)

        return {"signal": "hold", "price": price, "exposure": 0.0, "bar_ts": bar.timestamp}

    def create_trade(self, side, price):
        trade = {
            "side": side,
            "symbol": self.symbol,
            "price": price,
            "amount": 0.01,
            "strategy": "mean_reversion",
            "wallet": self.wallet_id,
            "exposure": 0.01,
        }
        log_event("TRADE_SIGNAL", f"{trade}")
        return trade
