
# ArbitraX Backtest Suite

This folder contains production-grade backtest modules for all 10 ArbitraX trading strategies.

---

## 📦 How to Run Backtests (Step-by-Step)

### 1. Install Dependencies
You must have Python and the following libraries:
```bash
pip install pandas torch transformers
```

### 2. Prepare Your Historical Data
Download CSV data for any of the following crash periods:
- 2008_crash
- 2020_covid_crash
- 2022_inflation_crash

You can use the script `arbitrax_ccxt_fetcher.py` to generate these.

Place all `.csv` files under:
```
data/historical/{crash_name}/
```

---

## 📈 Backtest Strategy Breakdown

### ✅ 1. Supertrend (Deborah)
**File**: `supertrend_backtest.py`  
**Input CSV**: OHLCV format  
**How to Run**:
```bash
python strategies/backtest/supertrend_backtest.py
```

---

### ✅ 2. Mean Reversion (Freya)
**File**: `mean_reversion_backtest.py`  
**Input CSV**: OHLCV format  
**How to Run**:
```bash
python strategies/backtest/mean_reversion_backtest.py
```

---

### ✅ 3. Grid Trading (Sophie)
**File**: `grid_trading_backtest.py`  
**Input CSV**: OHLCV format  
**How to Run**:
```bash
python strategies/backtest/grid_trading_backtest.py
```

---

### ✅ 4. Breakout (Nigel)
**File**: `breakout_backtest.py`  
**Input CSV**: OHLCV format  
**How to Run**:
```bash
python strategies/backtest/breakout_backtest.py
```

---

### ✅ 5. Arbitrage (Oliver)
**File**: `arbitrage_backtest.py`  
**Input CSVs**:
- `BTC_USDT_BINANCE.csv`
- `BTC_USDT_DEX.csv`  
**How to Run**:
```bash
python strategies/backtest/arbitrage_backtest.py
```

---

### ✅ 6. Triangular Arbitrage (Liam)
**File**: `triangular_arbitrage_backtest.py`  
**Input CSVs**:
- `BTC_USDT.csv`
- `ETH_USDT.csv`
- `BTC_ETH.csv`  
**How to Run**:
```bash
python strategies/backtest/triangular_arbitrage_backtest.py
```

---

### ✅ 7. Sentiment/NLP (Theo)
**File**: `sentiment_nlp_backtest.py`  
**Input CSV Format**:
```
datetime,headline
2020-03-01T10:00:00Z,Bitcoin drops as pandemic worsens
```
**How to Run**:
```bash
python strategies/backtest/sentiment_nlp_backtest.py
```

> Requires `transformers`, `torch`, and FinBERT model

---

### ✅ 8. Statistical Arbitrage
**File**: `statistical_arbitrage_backtest.py` (coming next)  
**Input CSVs**:
- `ETH_USDT.csv`
- `ETC_USDT.csv`  
**How to Run**:
```bash
python strategies/backtest/statistical_arbitrage_backtest.py
```

---

### ✅ 9. Volatility Switcher
**File**: `volatility_switcher_backtest.py` (coming next)  
**Input CSV**: OHLCV format  
**How to Run**:
```bash
python strategies/backtest/volatility_switcher_backtest.py
```

---

### ✅ 10. Quant Model Switcher (Patricia)
**File**: `quant_model_switcher_backtest.py`  
**Input CSV Format**:
```
timestamp,strategy,pnl
2020-03-01T00:00:00Z,supertrend,0.004
```
**How to Run**:
```bash
python strategies/backtest/quant_model_switcher_backtest.py
```

---

## 🧠 Output Metrics (All Strategies)
Every backtest returns:
- Final Return %
- Win Rate %
- Total Number of Trades
- Logged via `utils/logger.py`

---

## 🛠️ Note on Data
If you see:
- `timestamp`: it should be Unix ms (`1583020800000`)
- `datetime`: use `2020-03-01T00:00:00Z`

---

## Need Help?
Each backtest is plug-and-play once data is added. If you encounter issues, double check:
- File paths
- Column names
- Package versions
