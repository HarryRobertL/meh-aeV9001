# Paper Soak Checklist (3–7 days before live)

Do not set `ARBITRAX_LIVE_TRADING=1` until this checklist is complete.

## Daily (each soak day)

- [ ] Engine running on **paper** (`ARBITRAX_TRADING_MODE=paper`)
- [ ] Only allowlisted strategies active: mean_reversion, supertrend, breakout, grid_trading
- [ ] Review `logs/oms_audit.jsonl` for the day: every `TRADE_FILLED` has `client_order_id`
- [ ] Reconcile Alpaca paper blotter vs audit — no unexplained `ax_*` fills
- [ ] Note rejects (`ORDER_REJECTED`) and clamps (`ORDER_CLAMPED`); confirm reasons make sense
- [ ] Run round-trip summary: `python -m utils.round_trips --summary`

## Once during soak

- [ ] Kill-switch drill: `POST /risk/kill-switch/engage` with Bearer token
  - Confirm open orders cancelled
  - Confirm positions flattened (or already flat)
  - Confirm audit events `KILL_SWITCH` + `FLATTEN` / sells present
- [ ] Restart API mid-session; confirm no duplicate submits for same bar (`duplicate_client_order_id` or `ORDER_ADOPTED`)

## End of soak (gate)

```powershell
cd c:\dev\trading-botV1
python scripts/paper_soak_report.py --days 3 --write-pass --require-venue-check
```

- [ ] Report exits 0 and writes `logs/soak_passed.json` with `"passed": true`
- [ ] You can explain every paper fill from the last 3+ days

## Live enable (after soak)

Only then in `.env`:

```
ARBITRAX_TRADING_MODE=live
ARBITRAX_LIVE_TRADING=1
ALPACA_LIVE_BASE_URL=https://api.alpaca.markets/v2
```

Use **live** API keys (not paper). Keep notional caps tiny for the first live week.
