from core.token_bucket_limiter import TokenBucketLimiter
import json
import os

_config_path = os.path.join("config", "rate_limiter_config.json")
with open(_config_path) as f:
    config = json.load(f)

limiter = TokenBucketLimiter(config)

from utils.logger import log_event
from utils.risk import RiskManager
from core.executor import Executor
from core.alpaca_broker import AlpacaBroker
from core.oms import OrderManagementSystem
from ai_layer.patricia import Patricia
from utils.connectors import load_wallet, load_user_profile
from data.collector import MarketDataBus


class EngineCore:
    def __init__(self, user_id, wallet_id, bus=None, oms=None, broker=None):
        self.user_id = user_id
        self.wallet_id = wallet_id
        self.user_profile = load_user_profile(user_id)
        self.wallet = load_wallet(wallet_id)
        self.bus = bus or MarketDataBus.get()
        self.broker = broker or AlpacaBroker()
        self.risk_manager = RiskManager(user_id)
        self.oms = oms or OrderManagementSystem(self.broker, self.risk_manager)
        self.risk_manager.bind_oms(self.oms)
        self.executor = Executor(self.bus, wallet_id, oms=self.oms, risk=self.risk_manager)
        self.strategy_decider = Patricia(user_id)

    def run(self):
        try:
            log_event("ENGINE_START", f"User: {self.user_id} | Wallet: {self.wallet_id}")
            if not self.risk_manager.daily_limit_ok():
                log_event("RISK_HALT", f"User {self.user_id} reached daily loss cap.")
                return

            strategies_to_run = self.strategy_decider.get_active_strategies()
            log_event("STRATEGIES_SELECTED", strategies_to_run)

            for strategy_name in strategies_to_run:
                if self.risk_manager.strategy_allowed(strategy_name):
                    self.executor.execute_strategy(strategy_name, self.user_profile)
                else:
                    log_event("STRATEGY_SKIPPED", f"{strategy_name} blocked by risk policy.")

        except Exception as e:
            log_event("ENGINE_ERROR", str(e))


if __name__ == "__main__":
    from data.collector import bootstrap_market_data
    from ai_layer.finbert_worker import FinBertWorker

    bus, collector = bootstrap_market_data()
    FinBertWorker.get().bootstrap()
    core = EngineCore(user_id="demo_user_001", wallet_id="wallet_abc123", bus=bus)
    try:
        core.oms.reconcile()
        core.oms.bind_market_bus(bus)
        core.oms.start_bracket_monitor(bus)
        core.run()
    finally:
        core.oms.stop_bracket_monitor()
        collector.stop()
        core.broker.close()
