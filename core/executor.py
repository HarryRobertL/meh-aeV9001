from core.token_bucket_limiter import TokenBucketLimiter
import json

with open("config/rate_limiter_config.json") as f:
    config = json.load(f)

limiter = TokenBucketLimiter(config)


import importlib
from utils.logger import log_event
from utils.risk import RiskManager

class Executor:
    def __init__(self, exchange_client, wallet_id):
        self.exchange_client = exchange_client
        self.wallet_id = wallet_id
        self.risk = RiskManager(wallet_id)

    def execute_strategy(self, strategy_name, user_profile):
        try:
            strategy_module = importlib.import_module(f"strategies.live.{strategy_name}")
            strategy = strategy_module.Strategy(self.exchange_client, self.wallet_id, user_profile)
            
            log_event("STRATEGY_START", f"Running {strategy_name} for {self.wallet_id}")
            result = strategy.run()
            
            if self.risk.evaluate_trade(result):
                log_event("TRADE_EXECUTED", f"{strategy_name} | {result}")
            else:
                log_event("TRADE_BLOCKED", f"{strategy_name} blocked by risk filters.")

        except ModuleNotFoundError:
            log_event("STRATEGY_ERROR", f"Strategy {strategy_name} not found.")
        except Exception as e:
            log_event("EXECUTOR_ERROR", str(e))
