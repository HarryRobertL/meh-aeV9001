from utils.logger import log_event
from strategies.live.base import BaseStrategy


class Strategy(BaseStrategy):
    symbol = "BTC/USD"

    def __init__(self, bus, wallet_id, user_profile=None, **deps):
        super().__init__(bus, wallet_id, user_profile, **deps)

    def run(self):
        if self.warming_up(100, timeframe="5m"):
            return self.hold_warming()

        df = self.bars_df(timeframe="5m", limit=100)
        df["ATR"] = df["high"].rolling(10).max() - df["low"].rolling(10).min()
        df["UpperBand"] = ((df["high"] + df["low"]) / 2) + 3 * df["ATR"]
        df["LowerBand"] = ((df["high"] + df["low"]) / 2) - 3 * df["ATR"]

        latest = df.iloc[-1]
        previous = df.iloc[-2]

        if previous["close"] < previous["LowerBand"] and latest["close"] > latest["LowerBand"]:
            log_event("SIGNAL_BUY", f"Supertrend buy for {self.symbol}")
            return self.create_trade("buy", float(latest["close"]))

        if previous["close"] > previous["UpperBand"] and latest["close"] < latest["UpperBand"]:
            log_event("SIGNAL_SELL", f"Supertrend sell for {self.symbol}")
            return self.create_trade("sell", float(latest["close"]))

        return {"signal": "hold", "price": float(latest["close"]), "exposure": 0.0}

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
