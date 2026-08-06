"""High-performance volatility regime switcher (Numba NATR + circular buffers).

NOT a live Strategy. Instantiated once by core.runtime / RegimeDetectionDaemon.
Hot path must never call evaluate_regime_state — only the daemon does.

Dual-band macro classification:
  natr >= trend_threshold -> TREND
  natr <= range_threshold -> RANGING_LOW_VOL
  else                    -> MEAN_REVERSION
"""

from __future__ import annotations

import numpy as np

try:
    from numba import jit
except ImportError:  # pragma: no cover
    def jit(*_args, **_kwargs):  # type: ignore
        def deco(fn):
            return fn

        return deco


from core.regime_manager import MacroRegime, RegimeStateContract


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
    """Fixed-capacity ring buffer + Numba NATR dual-band regime classifier."""

    def __init__(
        self,
        symbol: str,
        max_lookback: int = 200,
        trend_threshold: float = 0.02,
        range_threshold: float = 0.01,
        atr_period: int = 14,
        mode_threshold: float | None = None,
    ) -> None:
        self.symbol = symbol
        self.max_lookback = int(max_lookback)
        # Back-compat: mode_threshold aliases trend_threshold
        if mode_threshold is not None:
            trend_threshold = float(mode_threshold)
        self.trend_threshold = float(trend_threshold)
        self.range_threshold = float(range_threshold)
        if self.range_threshold >= self.trend_threshold:
            self.range_threshold = max(0.0, self.trend_threshold * 0.5)
        self.atr_period = int(atr_period)
        # Alias for older tests/callers
        self.mode_threshold = self.trend_threshold

        self._high_buffer = np.zeros(self.max_lookback, dtype=np.float64)
        self._low_buffer = np.zeros(self.max_lookback, dtype=np.float64)
        self._close_buffer = np.zeros(self.max_lookback, dtype=np.float64)
        self._work_high = np.zeros(self.max_lookback, dtype=np.float64)
        self._work_low = np.zeros(self.max_lookback, dtype=np.float64)
        self._work_close = np.zeros(self.max_lookback, dtype=np.float64)

        self._write_idx = 0
        self._count = 0

    @property
    def count(self) -> int:
        return self._count

    def update_ticks_and_shift(self, high: float, low: float, close: float) -> None:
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
            return (
                self._high_buffer[:n],
                self._low_buffer[:n],
                self._close_buffer[:n],
            )
        start = self._write_idx
        for i in range(n):
            j = (start + i) % n
            self._work_high[i] = self._high_buffer[j]
            self._work_low[i] = self._low_buffer[j]
            self._work_close[i] = self._close_buffer[j]
        return self._work_high, self._work_low, self._work_close

    def evaluate_regime_state(self, current_time_ns: int) -> RegimeStateContract:
        if self._count < (self.atr_period + 2):
            return RegimeStateContract(
                symbol=self.symbol,
                macro_regime=MacroRegime.UNKNOWN,
                normalized_atr=0.0,
                timestamp_ns=current_time_ns,
            )

        h, l, c = self._ordered_windows()
        normalized_atr = float(calculate_natr_fast(h, l, c, self.atr_period))

        if normalized_atr < 0:
            regime = MacroRegime.UNKNOWN
            normalized_atr = 0.0
        elif normalized_atr >= self.trend_threshold:
            regime = MacroRegime.TREND
        elif normalized_atr <= self.range_threshold:
            regime = MacroRegime.RANGING_LOW_VOL
        else:
            regime = MacroRegime.MEAN_REVERSION

        return RegimeStateContract(
            symbol=self.symbol,
            macro_regime=regime,
            normalized_atr=normalized_atr,
            timestamp_ns=current_time_ns,
        )


def suggest_regime(*_args, **_kwargs):
    raise RuntimeError(
        "suggest_regime removed from execution path; use VolatilityRegimeSwitcher via RegimeDetectionDaemon"
    )


def suggest_regime_from_bus(*_args, **_kwargs):
    raise RuntimeError(
        "suggest_regime_from_bus removed from execution path; use VolatilityRegimeSwitcher via RegimeDetectionDaemon"
    )
