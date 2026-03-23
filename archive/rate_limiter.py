# rate_limiter.py
# High-Frequency Trading (HFT) grade API Rate Limiter
# Used in ArbitraX to prevent exchange bans and ensure optimal API usage

import time
import threading
from collections import defaultdict, deque
import json

class RateLimiter:
    def __init__(self, config_path="config/rate_limiter_config.json"):
        self.lock = threading.Lock()
        self.calls = defaultdict(deque)  # {key: deque[timestamps]}
        self.load_config(config_path)

    def load_config(self, path):
        with open(path, "r") as f:
            self.config = json.load(f)  # {"binance": {"max_calls": 1200, "window": 60}, ...}

    def allow_request(self, exchange, user_id):
        key = f"{exchange}_{user_id}"
        now = time.time()
        limit = self.config.get(exchange, {"max_calls": 60, "window": 10})
        max_calls = limit["max_calls"]
        window = limit["window"]

        with self.lock:
            q = self.calls[key]
            while q and now - q[0] > window:
                q.popleft()
            if len(q) < max_calls:
                q.append(now)
                return True
            return False

    def wait_for_slot(self, exchange, user_id):
        while not self.allow_request(exchange, user_id):
            time.sleep(0.05)  # Short delay to retry quickly
