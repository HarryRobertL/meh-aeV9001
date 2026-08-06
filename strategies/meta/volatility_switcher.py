"""High-performance volatility regime switcher (Numba NATR + circular buffers).

NOT a live Strategy. Instantiated once by core.runtime / RegimeDetectionDaemon.
Hot path must never call evaluate_regime_state — only the daemon does.
"""

from __future__ import annotations

from typing import Optional

import numpy as np

try:
    from numba import jit
except ImportError:  # pragma: no cover - numba required in production
    def jit(*_args, **_kwargs):  # type: ignore
        def deco(fn):
            return fn

        return deco


from core.regime_manager import MarketRegime, RegimeStateContract


@jit(nopython=True, cache=True)
def calculate_natr_fast(
    highs: np.ndarray,
    lows: np.ndarray,
    closes: np.ndarray,
    atr_period: int,
) -> float:
    """Zero-Pandas NATR on contiguous OHLC windows (daemon cadence)."""
    n = len(closes)
    if n < atr_period + 1:
        return -1.0

    tr_len = n - 1
    total_tr = 0.0
    # Rolling sum over the last atr_period true ranges without a full TR alloc.
    # Compute TR on the fly for the window ending at the latest bar.
    start = tr_len - atr_period
    if start < 0:
        return -1.0
    for i in range(start + 1, n):
        hl = highs[i] - lows[i]
        h_pc = abs(highs[i] - closes[i - 1])
        l_pc = abs(lows[i] - closes[i - 1])
        tr = hl
        if h_pc > tr:
            tr = h_pc
        if l_pc > tr:
            tr = l_pc
        total_tr += tr

    atr = total_tr / atr_period
    latest_close = closes[n - 1]
    if latest_close <= 0.0:
        return -1.0
    return atr / latest_close


class VolatilityRegimeSwitcher:
    """Fixed-capacity ring buffer + Numba NATR regime classifier."""

    def __init__(
        self,
        symbol: str,
        max_lookback: int = 200,
        mode_threshold: float = 0.02,
        atr_period: int = 14,
    ) -> None:
        self.symbol = symbol
        self.max_lookback = int(max_lookback)
        self.mode_threshold = float(mode_threshold)
        self.atr_period = int(atr_period)

        self._high_buffer = np.zeros(self.max_lookback, dtype=np.float64)
        self._low_buffer = np.zeros(self.max_lookback, dtype=np.float64)
        self._close_buffer = np.zeros(self.max_lookback, dtype=np.float64)
        # Scratch for ordered contiguous views when the ring is full (reused).
        self._work_high = np.zeros(self.max_lookback, dtype=np.float64)
        self._work_low = np.zeros(self.max_lookback, dtype=np.float64)
        self._work_close = np.zeros(self.max_lookback, dtype=np.float64)

        self._write_idx = 0
        self._count = 0

    @property
    def count(self) -> int:
        return self._count

    def update_ticks_and_shift(self, high: float, low: float, close: float) -> None:
        """Append one OHLCV close into the circular buffer (no buffer reallocation)."""
        i = self._write_idx
        self._high_buffer[i] = high
        self._low_buffer[i] = low
        self._close_buffer[i] = close
        self._write_idx = (i + 1) % self.max_lookback
        if self._count < self.max_lookback:
            self._count += 1

    def seed_from_ohlc(
        self,
        highs: np.ndarray,
        lows: np.ndarray,
        closes: np.ndarray,
    ) -> None:
        """Bootstrap rings from historical arrays (bootstrap only)."""
        n = min(len(closes), self.max_lookback)
        if n <= 0:
            return
        self._count = 0
        self._write_idx = 0
        for i in range(len(closes) - n, len(closes)):
            self.update_ticks_and_shift(float(highs[i]), float(lows[i]), float(closes[i]))

    def _ordered_windows(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        n = self._count
        if n == 0:
            empty = np.empty(0, dtype=np.float64)
            return empty, empty, empty
        if n < self.max_lookback:
            # Filled 0..n-1 in order; write_idx == n
            return (
                self._high_buffer[:n],
                self._low_buffer[:n],
                self._close_buffer[:n],
            )
        start = self._write_idx  # oldest
        for i in range(n):
            j = (start + i) % n
            self._work_high[i] = self._high_buffer[j]
            self._work_low[i] = self._low_buffer[j]
            self._work_close[i] = self._close_buffer[j]
        return self._work_high, self._work_low, self._work_close

    def evaluate_regime_state(self, current_time_ns: int) -> RegimeStateContract:
        """Daemon-only: classify regime from ring buffers."""
        if self._count < (self.atr_period + 2):
            return RegimeStateContract(
                symbol=self.symbol,
                active_regime=MarketRegime.UNKNOWN,
                normalized_atr=0.0,
                timestamp_ns=current_time_ns,
            )

        h, l, c = self._ordered_windows()
        normalized_atr = float(calculate_natr_fast(h, l, c, self.atr_period))

        if normalized_atr < 0:
            regime = MarketRegime.UNKNOWN
            normalized_atr = 0.0
        elif normalized_atr > self.mode_threshold:
            regime = MarketRegime.TREND_FOLLOWING
        else:
            regime = MarketRegime.MEAN_REVERSION

        return RegimeStateContract(
            symbol=self.symbol,
            active_regime=regime,
            normalized_atr=normalized_atr,
            timestamp_ns=current_time_ns,
        )


# Back-compat advisory names (research tooling) — not used by Executor.
def suggest_regime(*_args, **_kwargs):
    raise RuntimeError(
        "suggest_regime removed from execution path; use VolatilityRegimeSwitcher via RegimeDetectionDaemon"
    )


def suggest_regime_from_bus(*_args, **_kwargs):
    raise RuntimeError(
        "suggest_regime_from_bus removed from execution path; use VolatilityRegimeSwitcher via RegimeDetectionDaemon"
    )
