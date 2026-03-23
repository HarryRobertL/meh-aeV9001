# tests/test_token_bucket_limiter.py

import time
import unittest
from core.token_bucket_limiter import TokenBucketLimiter

class TestTokenBucketLimiter(unittest.TestCase):
    def setUp(self):
        config = {
            "coinbase": {"burst": 3, "refresh_rate": 1},  # 3 tokens max, 1 token/sec
            "default": {"burst": 2, "refresh_rate": 1}
        }
        self.limiter = TokenBucketLimiter(config)

    def test_allow_under_limit(self):
        for _ in range(3):
            self.assertTrue(self.limiter.allow_request("coinbase", "user123"))

    def test_block_over_limit(self):
        for _ in range(3):
            self.limiter.allow_request("coinbase", "user123")
        self.assertFalse(self.limiter.allow_request("coinbase", "user123"))

    def test_reset_after_time(self):
        for _ in range(3):
            self.limiter.allow_request("coinbase", "user123")
        time.sleep(3.1)
        self.assertTrue(self.limiter.allow_request("coinbase", "user123"))

if __name__ == "__main__":
    unittest.main()
