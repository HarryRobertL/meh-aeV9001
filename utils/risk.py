
import random
from utils.logger import log_event

class RiskManager:
    def __init__(self, user_id):
        self.user_id = user_id
        self.daily_loss_limit = -0.10  # -10% daily cap
        self.strategy_drawdown_limit = 0.15  # 15% per strategy
        self.max_exposure_per_trade = 0.05  # 5% capital per trade

    def daily_limit_ok(self):
        current_pnl = self._get_daily_pnl()
        if current_pnl < self.daily_loss_limit:
            log_event("RISK_LIMIT", f"User {self.user_id} exceeded daily loss limit ({current_pnl})")
            return False
        return True

    def strategy_allowed(self, strategy_name):
        drawdown = self._get_strategy_drawdown(strategy_name)
        if drawdown > self.strategy_drawdown_limit:
            log_event("STRATEGY_BLOCKED", f"{strategy_name} blocked due to high drawdown ({drawdown})")
            return False
        return True

    def evaluate_trade(self, trade_result):
        exposure = trade_result.get("exposure", 0.0)
        if exposure > self.max_exposure_per_trade:
            log_event("TRADE_REJECTED", f"Exposure {exposure} exceeds limit.")
            return False
        return True

    def _get_daily_pnl(self):
        # TODO: replace with actual DB lookup or API
        return random.uniform(-0.15, 0.05)  # Simulated for now

    def _get_strategy_drawdown(self, strategy_name):
        # TODO: replace with actual DB lookup or performance log read
        return random.uniform(0.0, 0.25)  # Simulated for now
