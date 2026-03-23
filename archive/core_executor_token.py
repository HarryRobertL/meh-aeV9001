# core/executor.py
# Updated to use TokenBucketLimiter (HFT-grade)

from core.token_bucket_limiter import TokenBucketLimiter
import json

with open("config/rate_limiter_config.json") as f:
    config = json.load(f)

limiter = TokenBucketLimiter(config)

def execute_trade(exchange, user_id, trade_fn):
    if limiter.allow_request(exchange, user_id):
        trade_fn()
    else:
        print(f"[TOKEN BUCKET] Trade skipped due to rate limit for {exchange}:{user_id}")
