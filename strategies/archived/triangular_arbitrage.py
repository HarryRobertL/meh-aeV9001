"""ARCHIVED — not on the live execution path. Class is ArchivedStrategy (inert to Executor)."""

from utils.logger import log_event
from strategies.live.base import BaseStrategy


class ArchivedStrategy(BaseStrategy):
    symbol = "BTC/USD"
    symbols = ["BTC/USD", "ETH/USD", "BTC/ETH"]

    def __init__(self, bus, wallet_id, user_profile=None, **deps):
        super().__init__(bus, wallet_id, user_profile, **deps)
        self.base_pair = "BTC/USD"
        self.quote_pair = "ETH/USD"
        self.cross_pair = "BTC/ETH"
        self.amount = 0.01

    def run(self):
        try:
            base_q = self.quote(self.base_pair)
            quote_q = self.quote(self.quote_pair)
            cross_q = self.quote(self.cross_pair)

            if not base_q or not quote_q:
                return self.hold_warming()

            price_base = base_q.ask
            price_quote = quote_q.bid
            if price_base <= 0 or price_quote <= 0:
                return self.hold_warming()

            implied_cross = price_base / price_quote
            if cross_q and cross_q.bid > 0:
                price_cross = cross_q.bid
            else:
                # Cross not streamed — cannot safely arb
                return {
                    "signal": "hold",
                    "reason": "cross_quote_unavailable",
                    "implied": implied_cross,
                    "exposure": 0.0,
                }

            spread = (price_cross - implied_cross) / implied_cross
            log_event(
                "TRI_ARB_CHECK",
                f"Spread: {spread:.5f} | Actual: {price_cross:.4f} | Implied: {implied_cross:.4f}",
            )

            if spread > 0.004:
                return self.create_trade("buy", spread, implied_cross, price_cross)
            if spread < -0.004:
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
            "exposure": self.amount,
        }
        log_event("TRI_ARB_TRADE", f"{trade}")
        return trade
