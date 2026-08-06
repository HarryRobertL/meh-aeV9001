"""Regime detection foundation — immutable snapshot switch + hysteresis daemon.

Volatility / quant IP lives in strategies/meta; this module owns the SaaS
execution-state contract. Quant switcher may later vote via a documented hook;
routing today is volatility-driven only.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from enum import IntEnum
from typing import TYPE_CHECKING, Callable, Optional

from utils.audit_ledger import audit_event
from utils.logger import log_event

if TYPE_CHECKING:
    from strategies.meta.volatility_switcher import VolatilityRegimeSwitcher


class MarketRegime(IntEnum):
    UNKNOWN = 0
    MEAN_REVERSION = 1
    TREND_FOLLOWING = 2
    SYSTEM_HALT = 3


@dataclass(frozen=True, slots=True)
class RegimeStateContract:
    """IP-facing evaluation output from the volatility switcher."""

    symbol: str
    active_regime: MarketRegime
    normalized_atr: float
    timestamp_ns: int


@dataclass(frozen=True, slots=True)
class SharedEngineState:
    """Immutable snapshot swapped atomically for the hot trading path."""

    active_regime: MarketRegime = MarketRegime.UNKNOWN
    current_volatility_score: float = 0.0
    symbol: str = ""
    timestamp_ns: int = 0


class AtomicEngineState:
    """Pointer-swap holder: writers replace the whole frozen object under a lock."""

    def __init__(self, initial: Optional[SharedEngineState] = None) -> None:
        self._lock = threading.Lock()
        self._state = initial or SharedEngineState()

    def load(self) -> SharedEngineState:
        # CPython reference read is atomic; writers always assign a new object.
        return self._state

    def store(self, new_state: SharedEngineState) -> None:
        with self._lock:
            self._state = new_state


class RegimeDetectionDaemon:
    """Background evaluator: NATR + hysteresis every interval_s (default 5s)."""

    def __init__(
        self,
        switcher: "VolatilityRegimeSwitcher",
        atomic: AtomicEngineState,
        *,
        interval_s: float = 5.0,
        hysteresis_confirm: int = 2,
        min_dwell_s: float = 30.0,
        on_shift: Optional[Callable[[SharedEngineState, SharedEngineState], None]] = None,
    ) -> None:
        self._switcher = switcher
        self._atomic = atomic
        self._interval_s = float(interval_s)
        self._hysteresis_confirm = max(1, int(hysteresis_confirm))
        self._min_dwell_s = float(min_dwell_s)
        self._on_shift = on_shift
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._pending_regime: Optional[MarketRegime] = None
        self._pending_count = 0
        self._last_flip_monotonic = 0.0

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._loop,
            name="RegimeDetectionDaemon",
            daemon=True,
        )
        self._thread.start()
        log_event("REGIME_DAEMON_START", f"interval_s={self._interval_s}")

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        t = self._thread
        if t is not None:
            t.join(timeout=timeout)
        self._thread = None
        log_event("REGIME_DAEMON_STOP", "stopped")

    def evaluate_once(self) -> SharedEngineState:
        """Run one eval + hysteresis step (also used by tests)."""
        now_ns = time.time_ns()
        contract = self._switcher.evaluate_regime_state(now_ns)
        return self._apply_hysteresis(contract)

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self.evaluate_once()
            except Exception as exc:
                log_event("REGIME_DAEMON_ERROR", str(exc))
            self._stop.wait(self._interval_s)

    def _apply_hysteresis(self, contract: RegimeStateContract) -> SharedEngineState:
        current = self._atomic.load()
        candidate = contract.active_regime
        now_m = time.monotonic()

        audit_event(
            "REGIME_EVAL",
            symbol=contract.symbol,
            regime=int(candidate),
            normalized_atr=contract.normalized_atr,
            timestamp_ns=contract.timestamp_ns,
        )
        log_event(
            "REGIME_EVAL",
            {
                "symbol": contract.symbol,
                "regime": candidate.name,
                "natr": round(contract.normalized_atr, 6),
            },
        )

        if candidate == MarketRegime.UNKNOWN:
            # Warmup: publish score but do not force-flip away unless already UNKNOWN.
            if current.active_regime == MarketRegime.UNKNOWN:
                snap = SharedEngineState(
                    active_regime=MarketRegime.UNKNOWN,
                    current_volatility_score=contract.normalized_atr,
                    symbol=contract.symbol,
                    timestamp_ns=contract.timestamp_ns,
                )
                self._atomic.store(snap)
                return snap
            return current

        if candidate == current.active_regime:
            self._pending_regime = None
            self._pending_count = 0
            snap = SharedEngineState(
                active_regime=current.active_regime,
                current_volatility_score=contract.normalized_atr,
                symbol=contract.symbol,
                timestamp_ns=contract.timestamp_ns,
            )
            self._atomic.store(snap)
            return snap

        # Candidate differs from published regime.
        if self._pending_regime != candidate:
            self._pending_regime = candidate
            self._pending_count = 1
        else:
            self._pending_count += 1

        dwell_ok = (now_m - self._last_flip_monotonic) >= self._min_dwell_s
        # First publish out of UNKNOWN can bypass dwell so the engine can arm.
        if current.active_regime == MarketRegime.UNKNOWN:
            dwell_ok = True

        if self._pending_count < self._hysteresis_confirm or not dwell_ok:
            # Refresh vol score only; keep regime.
            snap = SharedEngineState(
                active_regime=current.active_regime,
                current_volatility_score=contract.normalized_atr,
                symbol=contract.symbol,
                timestamp_ns=contract.timestamp_ns,
            )
            self._atomic.store(snap)
            return snap

        new_state = SharedEngineState(
            active_regime=candidate,
            current_volatility_score=contract.normalized_atr,
            symbol=contract.symbol,
            timestamp_ns=contract.timestamp_ns,
        )
        log_event(
            "REGIME_SHIFT",
            f"{current.active_regime.name} -> {candidate.name} natr={contract.normalized_atr:.6f}",
        )
        audit_event(
            "REGIME_SHIFT",
            symbol=contract.symbol,
            from_regime=int(current.active_regime),
            to_regime=int(candidate),
            normalized_atr=contract.normalized_atr,
            timestamp_ns=contract.timestamp_ns,
        )
        self._atomic.store(new_state)
        self._last_flip_monotonic = now_m
        self._pending_regime = None
        self._pending_count = 0
        if self._on_shift is not None:
            try:
                self._on_shift(current, new_state)
            except Exception as exc:
                log_event("REGIME_SHIFT_HOOK_ERROR", str(exc))
        return new_state
