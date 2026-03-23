from core.token_bucket_limiter import TokenBucketLimiter
import json

with open("config/rate_limiter_config.json") as f:
    config = json.load(f)

limiter = TokenBucketLimiter(config)


from utils.logger import log_event

class Router:
    def __init__(self, cex_client, dex_client=None):
        self.cex = cex_client
        self.dex = dex_client

    def execute_order(self, side, symbol, amount, price=None, preferred_route="auto"):
        try:
            if preferred_route == "cex" or (preferred_route == "auto" and self.cex):
                return self._route_cex(side, symbol, amount, price)
            elif preferred_route == "dex" and self.dex:
                return self._route_dex(side, symbol, amount, price)
            else:
                raise Exception("No viable route found")

        except Exception as e:
            log_event("ROUTER_ERROR", str(e))
            return {"status": "failed", "details": str(e)}

    def _route_cex(self, side, symbol, amount, price=None):
        try:
            if side == "buy":
                order = self.cex.create_market_buy_order(symbol, amount)
            else:
                order = self.cex.create_market_sell_order(symbol, amount)
            log_event("ROUTER_CEX", f"{side} {amount} {symbol} via CEX")
            return {"status": "success", "order": order, "route": "cex"}
        except Exception as e:
            raise Exception(f"CEX order failed: {e}")

    def _route_dex(self, side, symbol, amount, price=None):
        try:
            # Simulated DEX routing logic
            log_event("ROUTER_DEX", f"{side} {amount} {symbol} via DEX (simulated)")
            return {
                "status": "success",
                "order": {
                    "symbol": symbol,
                    "side": side,
                    "amount": amount,
                    "price": price
                },
                "route": "dex"
            }
        except Exception as e:
            raise Exception(f"DEX order failed: {e}")
