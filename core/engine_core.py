from core.token_bucket_limiter import TokenBucketLimiter
import json

with open("config/rate_limiter_config.json") as f:
    config = json.load(f)

limiter = TokenBucketLimiter(config)


from core.token_bucket_limiter import TokenBucketLimiter
limiter = TokenBucketLimiter(config)
import os
import json
from utils.logger import log_event
from utils.risk import RiskManager
from core.executor import Executor
from ai_layer.patricia import Patricia
from utils.connectors import load_wallet, load_exchange_client, load_user_profile

class EngineCore:
    def __init__(self, user_id, wallet_id):
        self.user_id = user_id
        self.wallet_id = wallet_id
        self.user_profile = load_user_profile(user_id)
        self.wallet = load_wallet(wallet_id)
        self.exchange_client = load_exchange_client(wallet_id)
        self.executor = Executor(self.exchange_client, wallet_id)
        self.risk_manager = RiskManager(user_id)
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
    # For demo/test: replace with actual runtime parameters or CLI args
    core = EngineCore(user_id="demo_user_001", wallet_id="wallet_abc123")
    core.run()
