
import pandas as pd
import ccxt
from utils.logger import log_event

class Strategy:
    def __init__(self, exchange_client, wallet_id, user_profile):
        self.client = exchange_client
        self.wallet_id = wallet_id
        self.symbol = "ETH/USDT"
        self.user_profile = user_profile
        self.lookback = 20
        self.deviation_threshold = 1.5  # z-score entry point

    def run(self):
        candles = self.client.fetch_ohlcv(self.symbol, timeframe='15m', limit=self.lookback + 10)
        df = pd.DataFrame(candles, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])

        df['mean'] = df['close'].rolling(window=self.lookback).mean()
        df['std'] = df['close'].rolling(window=self.lookback).std()
        df['zscore'] = (df['close'] - df['mean']) / df['std']

        latest = df.iloc[-1]

        if latest['zscore'] > self.deviation_threshold:
            log_event("SIGNAL_SELL", f"Mean Reversion: Sell signal (z={latest['zscore']:.2f})")
            return self.create_trade("sell", latest['close'])

        elif latest['zscore'] < -self.deviation_threshold:
            log_event("SIGNAL_BUY", f"Mean Reversion: Buy signal (z={latest['zscore']:.2f})")
            return self.create_trade("buy", latest['close'])

        return {"signal": "hold", "price": latest['close'], "exposure": 0.0}

    def create_trade(self, side, price):
        trade = {
            "side": side,
            "symbol": self.symbol,
            "price": price,
            "amount": 0.015,
            "strategy": "mean_reversion",
            "wallet": self.wallet_id,
            "exposure": 0.015
        }
        log_event("TRADE_SIGNAL", f"{trade}")
        return trade
