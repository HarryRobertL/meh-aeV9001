# tests/test_strategy_execution_bucket.py

import time
import unittest
from core.token_bucket_limiter import TokenBucketLimiter

def run_dummy_strategy(exchange, user_id, limiter):
    if not limiter.allow_request(exchange, user_id):
        return "RATE_LIMITED"
    return "TRADE_EXECUTED"

class TestStrategyWithTokenBucket(unittest.TestCase):
    def setUp(self):
        config = {
            "coinbase": {"burst": 2, "refresh_rate": 1}
        }
        self.limiter = TokenBucketLimiter(config)

    def test_trade_success(self):
        result = run_dummy_strategy("coinbase", "user123", self.limiter)
        self.assertEqual(result, "TRADE_EXECUTED")

    def test_trade_throttle(self):
        run_dummy_strategy("coinbase", "user123", self.limiter)
        run_dummy_strategy("coinbase", "user123", self.limiter)
        result = run_dummy_strategy("coinbase", "user123", self.limiter)
        self.assertEqual(result, "RATE_LIMITED")

    def test_refill_after_delay(self):
        run_dummy_strategy("coinbase", "user123", self.limiter)
        run_dummy_strategy("coinbase", "user123", self.limiter)
        time.sleep(2.1)
        result = run_dummy_strategy("coinbase", "user123", self.limiter)
        self.assertEqual(result, "TRADE_EXECUTED")

if __name__ == "__main__":
    unittest.main()
