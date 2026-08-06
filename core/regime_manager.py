"""Hierarchical regime foundation — macro vol lane + tactical trend voter.

Volatility daemon sets MacroRegime (structure). Quant daemon sets
TacticalTrendSelection (breakout vs supertrend). Hot path load()s one
immutable SharedEngineState and routes exclusively.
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


class MacroRegime(IntEnum):
    UNKNOWN = 0
    MEAN_REVERSION = 1
    RANGING_LOW_VOL = 2
    TREND = 3
    SYSTEM_HALT = 4


class TacticalTrendSelection(IntEnum):
    BREAKOUT = 0
    SUPERTREND = 1


@dataclass(frozen=True, slots=True)
class RegimeStateContract:
    """IP-facing evaluation output from the volatility switcher."""

    symbol: str
    macro_regime: MacroRegime
    normalized_atr: float
    timestamp_ns: int


@dataclass(frozen=True, slots=True)
class SharedEngineState:
    """Immutable snapshot swapped atomically for the hot trading path."""

    macro_regime: MacroRegime = MacroRegime.UNKNOWN
    active_trend_model: TacticalTrendSelection = TacticalTrendSelection.BREAKOUT
    current_volatility_score: float = 0.0
    symbol: str = ""
    timestamp_ns: int = 0


class AtomicEngineState:
    """Pointer-swap holder: writers replace the whole frozen object under a lock."""

    def __init__(self, initial: Optional[SharedEngineState] = None) -> None:
        self._lock = threading.Lock()
        self._state = initial or SharedEngineState()

    def load(self) -> SharedEngineState:
        return self._state

    def store(self, new_state: SharedEngineState) -> None:
        with self._lock:
            self._state = new_state


def resolve_active_strategy(state: SharedEngineState) -> Optional[str]:
    """Exclusive strategy name for the hot path (or None)."""
    if state.macro_regime in (MacroRegime.UNKNOWN, MacroRegime.SYSTEM_HALT):
        return None
    if state.macro_regime == MacroRegime.MEAN_REVERSION:
        return "mean_reversion"
    if state.macro_regime == MacroRegime.RANGING_LOW_VOL:
        return "grid_trading"
    if state.macro_regime == MacroRegime.TREND:
        if state.active_trend_model == TacticalTrendSelection.SUPERTREND:
            return "supertrend"
        return "breakout"
    return None


class RegimeDetectionDaemon:
    """Background evaluator: NATR bands + hysteresis every interval_s (default 5s).

    Preserves active_trend_model on every snapshot write.
    """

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
        self._pending_regime: Optional[MacroRegime] = None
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

    def _snap(
        self,
        current: SharedEngineState,
        *,
        macro_regime: MacroRegime,
        natr: float,
        symbol: str,
        timestamp_ns: int,
    ) -> SharedEngineState:
        return SharedEngineState(
            macro_regime=macro_regime,
            active_trend_model=current.active_trend_model,
            current_volatility_score=natr,
            symbol=symbol,
            timestamp_ns=timestamp_ns,
        )

    def _apply_hysteresis(self, contract: RegimeStateContract) -> SharedEngineState:
        current = self._atomic.load()
        candidate = contract.macro_regime
        now_m = time.monotonic()

        audit_event(
            "REGIME_EVAL",
            symbol=contract.symbol,
            macro_regime=int(candidate),
            normalized_atr=contract.normalized_atr,
            timestamp_ns=contract.timestamp_ns,
            active_trend_model=int(current.active_trend_model),
        )
        log_event(
            "REGIME_EVAL",
            {
                "symbol": contract.symbol,
                "macro": candidate.name,
                "natr": round(contract.normalized_atr, 6),
                "trend_model": current.active_trend_model.name,
            },
        )

        if candidate == MacroRegime.UNKNOWN:
            if current.macro_regime == MacroRegime.UNKNOWN:
                snap = self._snap(
                    current,
                    macro_regime=MacroRegime.UNKNOWN,
                    natr=contract.normalized_atr,
                    symbol=contract.symbol,
                    timestamp_ns=contract.timestamp_ns,
                )
                self._atomic.store(snap)
                return snap
            return current

        if candidate == current.macro_regime:
            self._pending_regime = None
            self._pending_count = 0
            snap = self._snap(
                current,
                macro_regime=current.macro_regime,
                natr=contract.normalized_atr,
                symbol=contract.symbol,
                timestamp_ns=contract.timestamp_ns,
            )
            self._atomic.store(snap)
            return snap

        if self._pending_regime != candidate:
            self._pending_regime = candidate
            self._pending_count = 1
        else:
            self._pending_count += 1

        dwell_ok = (now_m - self._last_flip_monotonic) >= self._min_dwell_s
        if current.macro_regime == MacroRegime.UNKNOWN:
            dwell_ok = True

        if self._pending_count < self._hysteresis_confirm or not dwell_ok:
            snap = self._snap(
                current,
                macro_regime=current.macro_regime,
                natr=contract.normalized_atr,
                symbol=contract.symbol,
                timestamp_ns=contract.timestamp_ns,
            )
            self._atomic.store(snap)
            return snap

        new_state = self._snap(
            current,
            macro_regime=candidate,
            natr=contract.normalized_atr,
            symbol=contract.symbol,
            timestamp_ns=contract.timestamp_ns,
        )
        log_event(
            "REGIME_SHIFT",
            f"{current.macro_regime.name} -> {candidate.name} natr={contract.normalized_atr:.6f}",
        )
        audit_event(
            "REGIME_SHIFT",
            symbol=contract.symbol,
            from_regime=int(current.macro_regime),
            to_regime=int(candidate),
            normalized_atr=contract.normalized_atr,
            timestamp_ns=contract.timestamp_ns,
            active_trend_model=int(current.active_trend_model),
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


class QuantTrendVotingDaemon:
    """Background voter: breakout vs supertrend every interval_s (default 10s).

    Only mutates active_trend_model; preserves macro_regime and NATR fields.
    """

    def __init__(
        self,
        atomic: AtomicEngineState,
        wallet_id: str,
        *,
        interval_s: float = 10.0,
        hysteresis_confirm: int = 2,
        min_dwell_s: float = 60.0,
        default_model: TacticalTrendSelection = TacticalTrendSelection.BREAKOUT,
        on_shift: Optional[Callable[[SharedEngineState, SharedEngineState], None]] = None,
    ) -> None:
        self._atomic = atomic
        self._wallet_id = wallet_id
        self._interval_s = float(interval_s)
        self._hysteresis_confirm = max(1, int(hysteresis_confirm))
        self._min_dwell_s = float(min_dwell_s)
        self._default_model = default_model
        self._on_shift = on_shift
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._pending: Optional[TacticalTrendSelection] = None
        self._pending_count = 0
        self._last_flip_monotonic = 0.0

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._loop,
            name="QuantTrendVotingDaemon",
            daemon=True,
        )
        self._thread.start()
        log_event("QUANT_DAEMON_START", f"interval_s={self._interval_s}")

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        t = self._thread
        if t is not None:
            t.join(timeout=timeout)
        self._thread = None
        log_event("QUANT_DAEMON_STOP", "stopped")

    def evaluate_once(self) -> SharedEngineState:
        from strategies.meta.quant_model_switcher import vote_trend_model

        current = self._atomic.load()
        candidate = vote_trend_model(
            self._wallet_id,
            default=self._default_model,
        )
        return self._apply_hysteresis(current, candidate)

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self.evaluate_once()
            except Exception as exc:
                log_event("QUANT_DAEMON_ERROR", str(exc))
            self._stop.wait(self._interval_s)

    def _apply_hysteresis(
        self,
        current: SharedEngineState,
        candidate: TacticalTrendSelection,
    ) -> SharedEngineState:
        now_m = time.monotonic()
        audit_event(
            "QUANT_VOTE_EVAL",
            candidate=int(candidate),
            current=int(current.active_trend_model),
            macro_regime=int(current.macro_regime),
        )

        if candidate == current.active_trend_model:
            self._pending = None
            self._pending_count = 0
            return current

        if self._pending != candidate:
            self._pending = candidate
            self._pending_count = 1
        else:
            self._pending_count += 1

        dwell_ok = (now_m - self._last_flip_monotonic) >= self._min_dwell_s
        # First flip from default cold-start still requires confirm, but allow dwell bypass
        # if never flipped (last_flip == 0).
        if self._last_flip_monotonic == 0.0:
            dwell_ok = True

        if self._pending_count < self._hysteresis_confirm or not dwell_ok:
            return current

        new_state = SharedEngineState(
            macro_regime=current.macro_regime,
            active_trend_model=candidate,
            current_volatility_score=current.current_volatility_score,
            symbol=current.symbol,
            timestamp_ns=time.time_ns(),
        )
        log_event(
            "QUANT_TREND_SHIFT",
            f"{current.active_trend_model.name} -> {candidate.name}",
        )
        audit_event(
            "QUANT_TREND_SHIFT",
            from_model=int(current.active_trend_model),
            to_model=int(candidate),
            macro_regime=int(current.macro_regime),
        )
        self._atomic.store(new_state)
        self._last_flip_monotonic = now_m
        self._pending = None
        self._pending_count = 0
        if self._on_shift is not None:
            try:
                self._on_shift(current, new_state)
            except Exception as exc:
                log_event("QUANT_SHIFT_HOOK_ERROR", str(exc))
        return new_state
