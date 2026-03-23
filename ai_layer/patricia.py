
import random
from utils.logger import log_event
from utils.performance import get_strategy_metrics
from utils.strategy_state import load_strategy_state

class Patricia:
    def __init__(self, user_id):
        self.user_id = user_id
        self.memory = {}

    def get_active_strategies(self):
        try:
            log_event("PATRICIA_WAKE", f"Evaluating optimal strategy mix for {self.user_id}")
            strategy_pool = [
                "supertrend",
                "mean_reversion",
                "grid_trading",
                "arbitrage",
                "triangular_arbitrage",
                "breakout",
                "sentiment_nlp",
                "quant_model_switcher",
                "statistical_arbitrage",
                "volatility_switcher"
            ]
            strategy_state = load_strategy_state()
            enabled_pool = [strategy for strategy in strategy_pool if strategy_state.get(strategy, True)]
            if enabled_pool:
                strategy_pool = enabled_pool

            performance_data = get_strategy_metrics(self.user_id)

            selected_strategies = []
            for strat in strategy_pool:
                metrics = performance_data.get(strat, {})
                sharpe = metrics.get("sharpe", 1.0)
                drawdown = metrics.get("drawdown", 0.0)
                pnl = metrics.get("pnl", 0.0)

                # Basic AI logic: Sharpe > 1.2, drawdown < 15%, recent PnL positive
                if sharpe > 1.2 and drawdown < 0.15 and pnl > 0:
                    selected_strategies.append(strat)

            # Fallback logic: if no strategy passes filters, run 3 randomly
            if not selected_strategies:
                log_event("PATRICIA_FALLBACK", "No strategy passed filters, picking 3 randomly.")
                selected_strategies = random.sample(strategy_pool, 3)

            log_event("PATRICIA_DECISION", selected_strategies)
            return selected_strategies

        except Exception as e:
            log_event("PATRICIA_ERROR", str(e))
            return random.sample(strategy_pool, 3)  # safety fallback
