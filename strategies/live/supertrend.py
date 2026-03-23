
import pandas as pd
import ccxt
from utils.logger import log_event

class Strategy:
    def __init__(self, exchange_client, wallet_id, user_profile):
        self.client = exchange_client
        self.wallet_id = wallet_id
        self.symbol = "BTC/USDT"
        self.user_profile = user_profile

    def run(self):
        candles = self.client.fetch_ohlcv(self.symbol, timeframe='5m', limit=100)
        df = pd.DataFrame(candles, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
        df['ATR'] = df['high'].rolling(10).max() - df['low'].rolling(10).min()
        df['UpperBand'] = ((df['high'] + df['low']) / 2) + 3 * df['ATR']
        df['LowerBand'] = ((df['high'] + df['low']) / 2) - 3 * df['ATR']

        latest = df.iloc[-1]
        previous = df.iloc[-2]

        if previous['close'] < previous['LowerBand'] and latest['close'] > latest['LowerBand']:
            log_event("SIGNAL_BUY", f"Supertrend buy for {self.symbol}")
            return self.create_trade("buy", latest['close'])

        elif previous['close'] > previous['UpperBand'] and latest['close'] < latest['UpperBand']:
            log_event("SIGNAL_SELL", f"Supertrend sell for {self.symbol}")
            return self.create_trade("sell", latest['close'])

        return {"signal": "hold", "price": latest['close'], "exposure": 0.0}

    def create_trade(self, side, price):
        # Simulated trade object — replace with exchange live order
        trade = {
            "side": side,
            "symbol": self.symbol,
            "price": price,
            "amount": 0.01,
            "strategy": "supertrend",
            "wallet": self.wallet_id,
            "exposure": 0.01  # 1% of portfolio
        }
        log_event("TRADE_SIGNAL", f"{trade}")
        return trade
