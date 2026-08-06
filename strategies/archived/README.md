# strategies/archived

Inactive strategy source kept for reference. **Not** on the live execution path.

| Module | Former role |
|--------|-------------|
| `arbitrage.py` | Cross-venue arb |
| `triangular_arbitrage.py` | Triangular arb |
| `sentiment_nlp.py` | NLP sentiment |
| `statistical_arbitrage.py` | Pairs / stat arb |

- Classes renamed to `ArchivedStrategy` so Executor cannot load them
- Live allowlist is only: mean_reversion, breakout, supertrend, grid_trading
- Do not re-add these under `strategies/live/` without an explicit allowlist change
