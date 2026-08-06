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
from core.runtime import RegimeTradingRuntime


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
        # Patricia retained for dashboard / metrics — not used for multi-strategy routing.
        self.strategy_decider = Patricia(user_id)
        self.regime_runtime = RegimeTradingRuntime(
            bus=self.bus,
            wallet_id=wallet_id,
            user_profile=self.user_profile,
            oms=self.oms,
            risk=self.risk_manager,
            executor=self.executor,
        )

    def start_regime_runtime(self) -> None:
        self.regime_runtime.start()

    def stop_regime_runtime(self) -> None:
        self.regime_runtime.stop()

    def run(self):
        """Heartbeat / risk gate only — trading is bar-driven via RegimeTradingRuntime."""
        try:
            log_event("ENGINE_HEARTBEAT", f"User: {self.user_id} | Wallet: {self.wallet_id}")
            if not self.risk_manager.daily_limit_ok():
                log_event("RISK_HALT", f"User {self.user_id} reached daily loss cap.")
                return
            snap = self.regime_runtime.snapshot()
            log_event(
                "REGIME_SNAPSHOT",
                {
                    "macro": snap.macro_regime.name,
                    "trend_model": snap.active_trend_model.name,
                    "natr": round(snap.current_volatility_score, 6),
                    "symbol": snap.symbol,
                },
            )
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
        core.start_regime_runtime()
        core.run()
    finally:
        core.stop_regime_runtime()
        core.oms.stop_bracket_monitor()
        collector.stop()
        core.broker.close()
