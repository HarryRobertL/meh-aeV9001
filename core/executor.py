from core.token_bucket_limiter import TokenBucketLimiter
import json
import os
import importlib

_config_path = os.path.join("config", "rate_limiter_config.json")
with open(_config_path) as f:
    config = json.load(f)

limiter = TokenBucketLimiter(config)

from utils.logger import log_event
from utils.risk import RiskManager
from core.oms import OrderManagementSystem, signal_to_intent


class Executor:
    def __init__(self, bus, wallet_id, oms: OrderManagementSystem | None = None, risk: RiskManager | None = None):
        self.bus = bus
        self.wallet_id = wallet_id
        self.oms = oms
        self.risk = risk or RiskManager(wallet_id)
        self._strategy_cache = {}

    def execute_strategy(self, strategy_name, user_profile):
        try:
            strategy = self._get_strategy(strategy_name, user_profile)

            log_event("STRATEGY_START", f"Running {strategy_name} for {self.wallet_id}")
            result = strategy.run()

            if result is None:
                return

            if not self.risk.evaluate_trade(result):
                log_event("TRADE_BLOCKED", f"{strategy_name} blocked by risk filters.")
                return

            intent = signal_to_intent(strategy_name, result)
            if intent is None:
                # Non-executable signal (hold / meta)
                if result.get("signal") not in (None, "hold"):
                    log_event("SIGNAL_SKIPPED", f"{strategy_name} | {result}")
                return

            if self.oms is None:
                log_event("TRADE_BLOCKED", "OMS not configured — refusing to fake-fill")
                return

            mid = None
            quote = self.bus.get_quote(intent.symbol)
            if quote is not None and quote.bid > 0 and quote.ask > 0:
                mid = (quote.bid + quote.ask) / 2.0
                if intent.mark_price is None:
                    intent.mark_price = mid

            order = self.oms.submit(intent, mids={intent.symbol: mid} if mid else None)
            if order.state.value in {"FILLED", "PARTIAL", "SUBMITTED"}:
                payload = {
                    "id": intent.client_order_id,
                    "symbol": intent.symbol,
                    "side": intent.side,
                    "amount": order.filled_qty or intent.qty,
                    "price": order.avg_px or intent.mark_price or 0.0,
                    "strategy": strategy_name,
                    "exchange": "alpaca_paper",
                    "status": "executed" if order.state.value == "FILLED" else order.state.value.lower(),
                    "exposure": round((order.filled_qty or intent.qty) * (order.avg_px or intent.mark_price or 0.0), 4),
                    "venue_order_id": order.venue_order_id,
                }
                log_event("TRADE_EXECUTED", payload)
            else:
                log_event(
                    "TRADE_BLOCKED",
                    f"{strategy_name} rejected: {order.last_error or order.state.value}",
                )

        except ModuleNotFoundError:
            log_event("STRATEGY_ERROR", f"Strategy {strategy_name} not found.")
        except Exception as e:
            log_event("EXECUTOR_ERROR", str(e))

    def _get_strategy(self, strategy_name, user_profile):
        cached = self._strategy_cache.get(strategy_name)
        if cached is not None:
            return cached
        strategy_module = importlib.import_module(f"strategies.live.{strategy_name}")
        strategy = strategy_module.Strategy(self.bus, self.wallet_id, user_profile)
        self._strategy_cache[strategy_name] = strategy
        return strategy
