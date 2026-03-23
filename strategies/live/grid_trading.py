
import pandas as pd
import ccxt
from utils.logger import log_event

class Strategy:
    def __init__(self, exchange_client, wallet_id, user_profile):
        self.client = exchange_client
        self.wallet_id = wallet_id
        self.symbol = "SOL/USDT"
        self.grid_size = 7
        self.grid_spacing_pct = 0.006  # 0.6%
        self.amount_per_order = 0.5
        self.pause_on_trend = True

    def run(self):
        candles = self.client.fetch_ohlcv(self.symbol, timeframe='5m', limit=50)
        df = pd.DataFrame(candles, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])

        latest_price = df['close'].iloc[-1]

        if self.pause_on_trend and self.detect_strong_trend(df):
            log_event("GRID_PAUSED", f"Trend detected — pausing {self.symbol}")
            return {"signal": "hold", "price": latest_price, "exposure": 0.0}

        grid_levels = self.generate_grid(latest_price)
        signals = self.check_grid_signals(latest_price, grid_levels)

        if signals:
            for s in signals:
                log_event("GRID_SIGNAL", f"{s['side']} {self.symbol} @ {s['price']}")
            return signals[0]

        return {"signal": "hold", "price": latest_price, "exposure": 0.0}

    def generate_grid(self, base_price):
        spacing = base_price * self.grid_spacing_pct
        return [base_price + spacing * i for i in range(-self.grid_size // 2, self.grid_size // 2 + 1)]

    def check_grid_signals(self, price, grid_levels):
        signals = []
        for level in grid_levels:
            if abs(price - level) / level < self.grid_spacing_pct / 2:
                side = "buy" if price < level else "sell"
                signals.append(self.create_trade(side, price))
        return signals

    def detect_strong_trend(self, df):
        ema_fast = df['close'].ewm(span=5).mean()
        ema_slow = df['close'].ewm(span=20).mean()
        return ema_fast.iloc[-1] > ema_slow.iloc[-1] and ema_fast.iloc[-2] > ema_slow.iloc[-2]

    def create_trade(self, side, price):
        trade = {
            "side": side,
            "symbol": self.symbol,
            "price": price,
            "amount": self.amount_per_order,
            "strategy": "grid_trading",
            "wallet": self.wallet_id,
            "exposure": (price * self.amount_per_order) / 1000  # assuming $1000 account baseline
        }
        return trade
