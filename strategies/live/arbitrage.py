
import ccxt
from utils.logger import log_event

class Strategy:
    def __init__(self, exchange_client, wallet_id, user_profile):
        self.wallet_id = wallet_id
        self.user_profile = user_profile
        self.primary_exchange = exchange_client
        self.secondary_exchange = self.mock_secondary_exchange()
        self.symbol = "BTC/USDT"
        self.spread_threshold = 0.003  # 0.3% arbitrage trigger
        self.amount = 0.005

    def run(self):
        try:
            ticker_primary = self.primary_exchange.fetch_ticker(self.symbol)
            ticker_secondary = self.secondary_exchange.fetch_ticker(self.symbol)

            ask_primary = ticker_primary['ask']
            bid_secondary = ticker_secondary['bid']

            spread = (bid_secondary - ask_primary) / ask_primary

            log_event("ARBI_CHECK", f"Primary Ask: {ask_primary} | Secondary Bid: {bid_secondary} | Spread: {spread:.4%}")

            if spread > self.spread_threshold:
                return self.create_trade("buy_on_primary_sell_on_secondary", spread, ask_primary, bid_secondary)

            return {"signal": "hold", "spread": spread, "exposure": 0.0}

        except Exception as e:
            log_event("ARBI_ERROR", str(e))
            return {"signal": "error", "details": str(e)}

    def create_trade(self, direction, spread, buy_price, sell_price):
        trade = {
            "side": direction,
            "symbol": self.symbol,
            "buy_price": buy_price,
            "sell_price": sell_price,
            "spread": spread,
            "amount": self.amount,
            "strategy": "arbitrage",
            "wallet": self.wallet_id,
            "exposure": self.amount
        }
        log_event("ARBI_TRADE", f"{trade}")
        return trade

    def mock_secondary_exchange(self):
        class DummyExchange:
            def fetch_ticker(self, symbol):
                import random
                return {
                    "bid": random.uniform(29700, 30200),
                    "ask": random.uniform(29700, 30200)
                }
        return DummyExchange()
