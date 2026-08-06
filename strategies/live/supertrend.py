from typing import Optional

from utils.logger import log_event
from strategies.live.base import BaseStrategy


class Strategy(BaseStrategy):
    """Allowlisted but inactive in regime router — kept for future TREND sub-switch."""

    symbol = "BTC/USD"
    signal_timeframe = "5m"

    def __init__(self, bus, wallet_id, user_profile=None, **deps):
        super().__init__(bus, wallet_id, user_profile, **deps)

    def on_data(self, bar) -> Optional[dict]:
        if self.warming_up(100, timeframe=self.signal_timeframe):
            return self.hold_warming()

        df = self.bars_df(timeframe=self.signal_timeframe, limit=100)
        df["ATR"] = df["high"].rolling(10).max() - df["low"].rolling(10).min()
        df["UpperBand"] = ((df["high"] + df["low"]) / 2) + 3 * df["ATR"]
        df["LowerBand"] = ((df["high"] + df["low"]) / 2) - 3 * df["ATR"]

        latest = df.iloc[-1]
        previous = df.iloc[-2]
        price = float(bar.close)

        if previous["close"] < previous["LowerBand"] and latest["close"] > latest["LowerBand"]:
            log_event("SIGNAL_BUY", f"Supertrend buy for {self.symbol}")
            return self.create_trade("buy", price)

        if previous["close"] > previous["UpperBand"] and latest["close"] < latest["UpperBand"]:
            log_event("SIGNAL_SELL", f"Supertrend sell for {self.symbol}")
            return self.create_trade("sell", price)

        return {"signal": "hold", "price": price, "exposure": 0.0, "bar_ts": bar.timestamp}

    def create_trade(self, side, price):
        trade = {
            "side": side,
            "symbol": self.symbol,
            "price": price,
            "amount": 0.002,
            "strategy": "supertrend",
            "wallet": self.wallet_id,
            "exposure": 0.002,
        }
        log_event("TRADE_SIGNAL", f"{trade}")
        return trade
