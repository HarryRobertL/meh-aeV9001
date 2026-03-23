# tests/test_rate_limiter.py

import time
import unittest
from core.rate_limiter import RateLimiter

class TestRateLimiter(unittest.TestCase):
    def setUp(self):
        # Use a local, lightweight config
        self.limiter = RateLimiter()
        self.limiter.config = {
            "binance": {"max_calls": 3, "window": 2},  # small window for fast tests
            "default": {"max_calls": 2, "window": 1}
        }

    def test_allow_under_limit(self):
        for _ in range(3):
            self.assertTrue(self.limiter.allow_request("binance", "user123"))

    def test_block_over_limit(self):
        for _ in range(3):
            self.limiter.allow_request("binance", "user123")
        self.assertFalse(self.limiter.allow_request("binance", "user123"))

    def test_reset_after_window(self):
        for _ in range(3):
            self.limiter.allow_request("binance", "user123")
        time.sleep(2.1)
        self.assertTrue(self.limiter.allow_request("binance", "user123"))

    def test_isolated_user_keys(self):
        self.limiter.allow_request("binance", "userA")
        self.limiter.allow_request("binance", "userB")
        self.assertTrue(self.limiter.allow_request("binance", "userA"))
        self.assertTrue(self.limiter.allow_request("binance", "userB"))

    def test_isolated_exchange_keys(self):
        self.limiter.allow_request("binance", "user123")
        self.limiter.allow_request("kucoin", "user123")
        self.assertTrue(self.limiter.allow_request("binance", "user123"))
        self.assertTrue(self.limiter.allow_request("kucoin", "user123"))

if __name__ == '__main__':
    unittest.main()
