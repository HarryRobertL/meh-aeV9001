from typing import Optional

from utils.logger import log_event
from strategies.live.base import BaseStrategy


class Strategy(BaseStrategy):
    symbol = "AVAX/USD"
    signal_timeframe = "15m"

    def __init__(self, bus, wallet_id, user_profile=None, **deps):
        super().__init__(bus, wallet_id, user_profile, **deps)
        self.lookback = 20
        self.buffer_pct = 0.004
        self.amount = 0.5

    def on_data(self, bar) -> Optional[dict]:
        if self.warming_up(self.lookback + 10, timeframe=self.signal_timeframe):
            return self.hold_warming()

        df = self.bars_df(timeframe=self.signal_timeframe, limit=self.lookback + 10)
        resistance = float(df["high"].rolling(self.lookback).max().iloc[-2])
        support = float(df["low"].rolling(self.lookback).min().iloc[-2])
        current_price = float(bar.close)

        upper_trigger = resistance * (1 + self.buffer_pct)
        lower_trigger = support * (1 - self.buffer_pct)

        if current_price > upper_trigger:
            log_event("BREAKOUT_BUY", f"{self.symbol} broke above resistance @ {current_price:.3f}")
            return self.create_trade("buy", current_price)

        if current_price < lower_trigger:
            log_event("BREAKOUT_SELL", f"{self.symbol} broke below support @ {current_price:.3f}")
            return self.create_trade("sell", current_price)

        return {"signal": "hold", "price": current_price, "exposure": 0.0, "bar_ts": bar.timestamp}

    def create_trade(self, side, price):
        trade = {
            "side": side,
            "symbol": self.symbol,
            "price": price,
            "amount": self.amount,
            "strategy": "breakout",
            "wallet": self.wallet_id,
            "exposure": (price * self.amount) / 1000,
        }
        log_event("TRADE_SIGNAL", f"{trade}")
        return trade
