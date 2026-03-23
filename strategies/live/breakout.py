
import pandas as pd
import ccxt
from utils.logger import log_event

class Strategy:
    def __init__(self, exchange_client, wallet_id, user_profile):
        self.client = exchange_client
        self.wallet_id = wallet_id
        self.symbol = "AVAX/USDT"
        self.lookback = 20
        self.buffer_pct = 0.004  # 0.4% above resistance / below support
        self.amount = 1.0

    def run(self):
        candles = self.client.fetch_ohlcv(self.symbol, timeframe='15m', limit=self.lookback + 10)
        df = pd.DataFrame(candles, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])

        resistance = df['high'].rolling(self.lookback).max().iloc[-2]
        support = df['low'].rolling(self.lookback).min().iloc[-2]
        current_price = df['close'].iloc[-1]

        upper_trigger = resistance * (1 + self.buffer_pct)
        lower_trigger = support * (1 - self.buffer_pct)

        if current_price > upper_trigger:
            log_event("BREAKOUT_BUY", f"{self.symbol} broke above resistance @ {current_price:.3f}")
            return self.create_trade("buy", current_price)

        elif current_price < lower_trigger:
            log_event("BREAKOUT_SELL", f"{self.symbol} broke below support @ {current_price:.3f}")
            return self.create_trade("sell", current_price)

        return {"signal": "hold", "price": current_price, "exposure": 0.0}

    def create_trade(self, side, price):
        trade = {
            "side": side,
            "symbol": self.symbol,
            "price": price,
            "amount": self.amount,
            "strategy": "breakout",
            "wallet": self.wallet_id,
            "exposure": (price * self.amount) / 1000
        }
        log_event("TRADE_SIGNAL", f"{trade}")
        return trade
