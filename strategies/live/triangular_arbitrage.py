
import ccxt
from utils.logger import log_event

class Strategy:
    def __init__(self, exchange_client, wallet_id, user_profile):
        self.client = exchange_client
        self.wallet_id = wallet_id
        self.base_pair = "BTC/USDT"
        self.quote_pair = "ETH/USDT"
        self.cross_pair = "BTC/ETH"
        self.amount = 0.01

    def run(self):
        try:
            # Step 1: Get prices
            base_ticker = self.client.fetch_ticker(self.base_pair)
            quote_ticker = self.client.fetch_ticker(self.quote_pair)
            cross_ticker = self.client.fetch_ticker(self.cross_pair)

            price_base = base_ticker["ask"]
            price_quote = quote_ticker["bid"]
            price_cross = cross_ticker["bid"]

            # Step 2: Calculate implied arbitrage path
            implied_cross = price_base / price_quote
            spread = (price_cross - implied_cross) / implied_cross

            log_event("TRI_ARB_CHECK", f"Spread: {spread:.5f} | Actual: {price_cross:.4f} | Implied: {implied_cross:.4f}")

            if spread > 0.004:  # 0.4% profit threshold
                return self.create_trade("buy", spread, implied_cross, price_cross)
            elif spread < -0.004:
                return self.create_trade("sell", spread, implied_cross, price_cross)

            return {"signal": "hold", "spread": spread, "exposure": 0.0}

        except Exception as e:
            log_event("TRI_ARB_ERROR", str(e))
            return {"signal": "error", "details": str(e)}

    def create_trade(self, direction, spread, implied, actual):
        trade = {
            "side": direction,
            "symbol": f"{self.base_pair} > {self.quote_pair} > {self.cross_pair}",
            "spread": round(spread, 5),
            "implied": round(implied, 4),
            "actual": round(actual, 4),
            "amount": self.amount,
            "strategy": "triangular_arbitrage",
            "wallet": self.wallet_id,
            "exposure": self.amount
        }
        log_event("TRI_ARB_TRADE", f"{trade}")
        return trade
