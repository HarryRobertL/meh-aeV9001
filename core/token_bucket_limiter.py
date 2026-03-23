# core/token_bucket_limiter.py
# Coinbase-style token bucket limiter for HFT engines

import time
import threading
from collections import defaultdict

class TokenBucketLimiter:
    def __init__(self, config):
        self.config = config  # {'binance': {'burst': 1200, 'refresh_rate': 20}, ...}
        self.buckets = defaultdict(lambda: {'tokens': 0, 'last_checked': time.time()})
        self.lock = threading.Lock()

    def _refill(self, exchange, user_id):
        key = f"{exchange}_{user_id}"
        now = time.time()
        burst = self.config.get(exchange, {}).get('burst', 60)
        rate = self.config.get(exchange, {}).get('refresh_rate', 1)

        bucket = self.buckets[key]
        elapsed = now - bucket['last_checked']
        bucket['last_checked'] = now

        refill = elapsed * rate
        bucket['tokens'] = min(burst, bucket['tokens'] + refill)

    def allow_request(self, exchange, user_id):
        with self.lock:
            self._refill(exchange, user_id)
            key = f"{exchange}_{user_id}"
            if self.buckets[key]['tokens'] >= 1:
                self.buckets[key]['tokens'] -= 1
                return True
            return False

    def wait_for_slot(self, exchange, user_id):
        while not self.allow_request(exchange, user_id):
            time.sleep(0.01)  # Try again in 10ms
