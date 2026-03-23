# Test Suite

This folder contains backend and strategy-level tests for ArbitraX.

## Coverage Areas

- API integration (`test_api_integration.py`)
- Strategy execution behavior (`test_strategy_execution*.py`)
- Rate limiter and token bucket behavior (`test_rate_limiter.py`, `test_token_bucket_limiter.py`)

## Run

```bash
source .venv/bin/activate
python -m pytest tests/test_api_integration.py -q
python -m pytest tests -q
```
