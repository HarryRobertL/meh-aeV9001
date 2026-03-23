# tests/test_strategy_execution.py

import unittest
from core.rate_limiter import RateLimiter
import time

# Example dummy strategy
def run_supertrend_strategy(exchange, user_id, limiter):
    if not limiter.allow_request(exchange, user_id):
        return "RATE_LIMITED"
    # Simulate a successful trade logic
    return "TRADE_EXECUTED"

class TestSupertrendStrategyWithLimiter(unittest.TestCase):
    def setUp(self):
        self.limiter = RateLimiter()
        self.limiter.config = {
            "binance": {"max_calls": 2, "window": 2},
            "default": {"max_calls": 1, "window": 1}
        }

    def test_strategy_runs_when_allowed(self):
        result = run_supertrend_strategy("binance", "user123", self.limiter)
        self.assertEqual(result, "TRADE_EXECUTED")

    def test_strategy_blocks_when_limited(self):
        run_supertrend_strategy("binance", "user123", self.limiter)
        run_supertrend_strategy("binance", "user123", self.limiter)
        result = run_supertrend_strategy("binance", "user123", self.limiter)
        self.assertEqual(result, "RATE_LIMITED")

    def test_strategy_resets_after_window(self):
        run_supertrend_strategy("binance", "user123", self.limiter)
        run_supertrend_strategy("binance", "user123", self.limiter)
        time.sleep(2.1)
        result = run_supertrend_strategy("binance", "user123", self.limiter)
        self.assertEqual(result, "TRADE_EXECUTED")

if __name__ == '__main__':
    unittest.main()
