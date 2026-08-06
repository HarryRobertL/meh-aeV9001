"""ARCHIVED — not on the live execution path. Class is ArchivedStrategy (inert to Executor)."""

from utils.logger import log_event
from strategies.live.base import BaseStrategy


class ArchivedStrategy(BaseStrategy):
    """Single-venue quote microstructure check (no cross-exchange mock)."""

    symbol = "BTC/USD"

    def __init__(self, bus, wallet_id, user_profile=None, **deps):
        super().__init__(bus, wallet_id, user_profile, **deps)
        self.spread_threshold = 0.003
        self.amount = 0.005

    def run(self):
        try:
            quote = self.quote(self.symbol)
            if quote is None or quote.bid <= 0 or quote.ask <= 0:
                return self.hold_warming()

            mid = (quote.bid + quote.ask) / 2.0
            spread = (quote.ask - quote.bid) / mid
            log_event(
                "ARBI_CHECK",
                f"Bid: {quote.bid} | Ask: {quote.ask} | Spread: {spread:.4%}",
            )

            # Wide spread = toxic / no-arb; tight spread hold.
            # Edge opportunity: if ask much above recent mid from bars, skip.
            if spread > self.spread_threshold:
                return {"signal": "hold", "spread": spread, "reason": "wide_spread", "exposure": 0.0}

            return {"signal": "hold", "spread": spread, "exposure": 0.0}
        except Exception as e:
            log_event("ARBI_ERROR", str(e))
            return {"signal": "error", "details": str(e)}
