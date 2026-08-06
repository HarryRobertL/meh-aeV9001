"""Hierarchical event-driven trading runtime (production hot path).

Vol daemon sets macro_regime; quant daemon sets active_trend_model.
Hot path only load()s SharedEngineState and routes on_data exclusively.
"""

from __future__ import annotations

import json
import os
import threading
from typing import Any, Dict, List, Optional, Tuple

from core.executor import Executor
from core.oms import OrderManagementSystem
from core.regime_manager import (
    AtomicEngineState,
    MacroRegime,
    QuantTrendVotingDaemon,
    RegimeDetectionDaemon,
    SharedEngineState,
    TacticalTrendSelection,
    resolve_active_strategy,
)
from data.collector import Bar, MarketDataBus
from strategies.meta.volatility_switcher import VolatilityRegimeSwitcher
from utils.logger import log_event
from utils.risk import RiskManager

ALL_LIVE_STRATEGIES: List[str] = [
    "mean_reversion",
    "breakout",
    "supertrend",
    "grid_trading",
]


def _load_strategy_config() -> Dict[str, Any]:
    path = os.path.join("config", "strategy_config.json")
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _parse_trend_default(name: str) -> TacticalTrendSelection:
    if str(name).upper() == "SUPERTREND":
        return TacticalTrendSelection.SUPERTREND
    return TacticalTrendSelection.BREAKOUT


class RegimeTradingRuntime:
    """Lifecycle: one vol switcher, vol+quant daemons, bar-driven exclusive OMS."""

    def __init__(
        self,
        bus: MarketDataBus,
        wallet_id: str,
        user_profile: Optional[dict] = None,
        *,
        oms: Optional[OrderManagementSystem] = None,
        risk: Optional[RiskManager] = None,
        executor: Optional[Executor] = None,
    ) -> None:
        self.bus = bus
        self.wallet_id = wallet_id
        self.user_profile = user_profile or {}
        self.oms = oms
        self.risk = risk or RiskManager(wallet_id)
        self.executor = executor or Executor(bus, wallet_id, oms=oms, risk=self.risk)

        cfg = _load_strategy_config()
        regime_cfg = cfg.get("regime") or {}
        quant_cfg = regime_cfg.get("quant") or {}
        md = cfg.get("market_data") or {}
        self._strategy_symbols: Dict[str, str] = dict(md.get("strategy_symbols") or {})

        self.regime_symbol = str(regime_cfg.get("symbol") or "BTC/USD")
        self.regime_timeframe = str(regime_cfg.get("timeframe") or "1m")
        self._daemon_interval_s = float(regime_cfg.get("daemon_interval_s") or 5.0)
        self._hysteresis_confirm = int(regime_cfg.get("hysteresis_confirm") or 2)
        self._min_dwell_s = float(regime_cfg.get("min_dwell_s") or 30.0)

        trend_th = float(
            regime_cfg.get("trend_threshold")
            or regime_cfg.get("mode_threshold")
            or 0.02
        )
        range_th = float(regime_cfg.get("range_threshold") or 0.01)

        default_trend = _parse_trend_default(
            str(quant_cfg.get("default_trend_model") or "BREAKOUT")
        )

        self.switcher = VolatilityRegimeSwitcher(
            symbol=self.regime_symbol,
            max_lookback=int(regime_cfg.get("max_lookback") or 200),
            trend_threshold=trend_th,
            range_threshold=range_th,
            atr_period=int(regime_cfg.get("atr_period") or 14),
        )
        self.atomic = AtomicEngineState(
            SharedEngineState(
                symbol=self.regime_symbol,
                macro_regime=MacroRegime.UNKNOWN,
                active_trend_model=default_trend,
            )
        )
        self.daemon = RegimeDetectionDaemon(
            self.switcher,
            self.atomic,
            interval_s=self._daemon_interval_s,
            hysteresis_confirm=self._hysteresis_confirm,
            min_dwell_s=self._min_dwell_s,
            on_shift=self._on_regime_shift,
        )
        self.quant_daemon = QuantTrendVotingDaemon(
            self.atomic,
            wallet_id,
            interval_s=float(quant_cfg.get("daemon_interval_s") or 10.0),
            hysteresis_confirm=int(quant_cfg.get("hysteresis_confirm") or 2),
            min_dwell_s=float(quant_cfg.get("min_dwell_s") or 60.0),
            default_model=default_trend,
        )

        self._strategies: Dict[str, Any] = {}
        self._symbol_to_strategy: Dict[Tuple[str, str], str] = {}
        self._started = False
        self._halt_latched = False
        self._lock = threading.Lock()

        for name in ALL_LIVE_STRATEGIES:
            self._ensure_strategy(name)

    def _ensure_strategy(self, name: str) -> Any:
        if name in self._strategies:
            return self._strategies[name]
        strat = self.executor._get_strategy(name, self.user_profile)
        self._strategies[name] = strat
        tf = getattr(strat, "signal_timeframe", "15m")
        sym = self._strategy_symbols.get(name) or getattr(strat, "symbol", None)
        if sym:
            self._symbol_to_strategy[(sym, tf)] = name
        return strat

    def start(self) -> None:
        with self._lock:
            if self._started:
                return
            self._seed_switcher_from_bus()
            self.bus.subscribe_bars(self.regime_symbol, self.regime_timeframe, self._on_bar)
            for (sym, tf), _name in list(self._symbol_to_strategy.items()):
                if (sym, tf) != (self.regime_symbol, self.regime_timeframe):
                    self.bus.subscribe_bars(sym, tf, self._on_bar)
            self.daemon.start()
            self.quant_daemon.start()
            try:
                self.daemon.evaluate_once()
            except Exception as exc:
                log_event("REGIME_BOOT_EVAL_ERROR", str(exc))
            self._started = True
            log_event(
                "REGIME_RUNTIME_START",
                {
                    "regime_symbol": self.regime_symbol,
                    "strategies": list(self._strategies.keys()),
                },
            )

    def stop(self) -> None:
        with self._lock:
            if not self._started:
                return
            self.quant_daemon.stop()
            self.daemon.stop()
            try:
                self.bus.unsubscribe_bars(self.regime_symbol, self.regime_timeframe, self._on_bar)
            except Exception:
                pass
            for (sym, tf) in list(self._symbol_to_strategy.keys()):
                try:
                    self.bus.unsubscribe_bars(sym, tf, self._on_bar)
                except Exception:
                    pass
            self._started = False
            log_event("REGIME_RUNTIME_STOP", "stopped")

    def _seed_switcher_from_bus(self) -> None:
        bars = self.bus.get_bars(
            self.regime_symbol,
            timeframe=self.regime_timeframe,
            limit=self.switcher.max_lookback,
        )
        for bar in bars:
            self.switcher.update_ticks_and_shift(bar.high, bar.low, bar.close)
        log_event(
            "REGIME_SWITCHER_SEEDED",
            f"{self.regime_symbol} bars={len(bars)} count={self.switcher.count}",
        )

    def _on_bar(self, symbol: str, timeframe: str, bar: Bar) -> None:
        try:
            if symbol == self.regime_symbol and timeframe == self.regime_timeframe:
                self.switcher.update_ticks_and_shift(bar.high, bar.low, bar.close)

            state = self.atomic.load()

            if state.macro_regime == MacroRegime.SYSTEM_HALT:
                self._handle_halt(state)
                return

            if state.macro_regime == MacroRegime.UNKNOWN:
                return

            active_name = resolve_active_strategy(state)
            if not active_name:
                return

            strat = self._strategies.get(active_name)
            if strat is None:
                return

            strat_sym = self._strategy_symbols.get(active_name) or getattr(strat, "symbol", None)
            strat_tf = getattr(strat, "signal_timeframe", "15m")
            if symbol != strat_sym or timeframe != strat_tf:
                return

            result = strat.on_data(bar)
            self.executor.dispatch_result(active_name, strat, result)
        except Exception as exc:
            log_event("REGIME_HOTPATH_ERROR", str(exc))

    def _on_regime_shift(self, old: SharedEngineState, new: SharedEngineState) -> None:
        if new.macro_regime == MacroRegime.SYSTEM_HALT:
            self._handle_halt(new)
        elif old.macro_regime == MacroRegime.SYSTEM_HALT:
            self._halt_latched = False

    def _handle_halt(self, state: SharedEngineState) -> None:
        if self._halt_latched:
            return
        self._halt_latched = True
        log_event("REGIME_SYSTEM_HALT", f"natr={state.current_volatility_score}")
        if self.oms is not None:
            try:
                self.oms.set_kill_switch(True)
                self.oms.hard_kill_switch_flatten_all()
            except Exception as exc:
                log_event("REGIME_HALT_FLATTEN_ERROR", str(exc))

    def snapshot(self) -> SharedEngineState:
        return self.atomic.load()
