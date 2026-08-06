"""Regime-aware event-driven trading runtime (production hot path).

Distinct from api.runtime (FastAPI façade). Bars update the volatility ring;
the daemon alone evaluates NATR; this runtime only load()s SharedEngineState
and routes on_data to the exclusive active strategy.
"""

from __future__ import annotations

import json
import os
import threading
from typing import Any, Dict, Optional, Tuple

from core.executor import Executor
from core.oms import OrderManagementSystem
from core.regime_manager import (
    AtomicEngineState,
    MarketRegime,
    RegimeDetectionDaemon,
    SharedEngineState,
)
from data.collector import Bar, MarketDataBus
from strategies.meta.volatility_switcher import VolatilityRegimeSwitcher
from utils.logger import log_event
from utils.risk import RiskManager

# Exclusive router: supertrend / grid_trading intentionally omitted.
DEFAULT_ROUTER: Dict[MarketRegime, str] = {
    MarketRegime.MEAN_REVERSION: "mean_reversion",
    MarketRegime.TREND_FOLLOWING: "breakout",
}


def _load_strategy_config() -> Dict[str, Any]:
    path = os.path.join("config", "strategy_config.json")
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


class RegimeTradingRuntime:
    """Singleton-style lifecycle: one switcher, one daemon, bar-driven OMS."""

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
        md = cfg.get("market_data") or {}
        self._strategy_symbols: Dict[str, str] = dict(md.get("strategy_symbols") or {})

        self.regime_symbol = str(regime_cfg.get("symbol") or "BTC/USD")
        self.regime_timeframe = str(regime_cfg.get("timeframe") or "1m")
        self._daemon_interval_s = float(regime_cfg.get("daemon_interval_s") or 5.0)
        self._hysteresis_confirm = int(regime_cfg.get("hysteresis_confirm") or 2)
        self._min_dwell_s = float(regime_cfg.get("min_dwell_s") or 30.0)

        router_cfg = regime_cfg.get("router") or {}
        self._router: Dict[MarketRegime, str] = dict(DEFAULT_ROUTER)
        if "MEAN_REVERSION" in router_cfg:
            self._router[MarketRegime.MEAN_REVERSION] = str(router_cfg["MEAN_REVERSION"])
        if "TREND_FOLLOWING" in router_cfg:
            self._router[MarketRegime.TREND_FOLLOWING] = str(router_cfg["TREND_FOLLOWING"])

        # Instantiated EXACTLY once — never rebuild on the loop.
        self.switcher = VolatilityRegimeSwitcher(
            symbol=self.regime_symbol,
            max_lookback=int(regime_cfg.get("max_lookback") or 200),
            mode_threshold=float(regime_cfg.get("mode_threshold") or 0.02),
            atr_period=int(regime_cfg.get("atr_period") or 14),
        )
        self.atomic = AtomicEngineState(
            SharedEngineState(symbol=self.regime_symbol, active_regime=MarketRegime.UNKNOWN)
        )
        self.daemon = RegimeDetectionDaemon(
            self.switcher,
            self.atomic,
            interval_s=self._daemon_interval_s,
            hysteresis_confirm=self._hysteresis_confirm,
            min_dwell_s=self._min_dwell_s,
            on_shift=self._on_regime_shift,
        )

        self._strategies: Dict[str, Any] = {}
        self._symbol_to_strategy: Dict[Tuple[str, str], str] = {}
        self._started = False
        self._halt_latched = False
        self._lock = threading.Lock()

        for name in self._router.values():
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
            # Also subscribe strategy symbols on regime timeframe if they share BTC — already covered.
            # Subscribe each strategy symbol on its signal TF (done above).
            self.daemon.start()
            # Arm initial regime without waiting full interval (still hysteresis-aware).
            try:
                self.daemon.evaluate_once()
            except Exception as exc:
                log_event("REGIME_BOOT_EVAL_ERROR", str(exc))
            self._started = True
            log_event(
                "REGIME_RUNTIME_START",
                {
                    "regime_symbol": self.regime_symbol,
                    "router": {k.name: v for k, v in self._router.items()},
                },
            )

    def stop(self) -> None:
        with self._lock:
            if not self._started:
                return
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
        """Hot path: ring update for regime symbol; snapshot read + exclusive on_data."""
        try:
            if symbol == self.regime_symbol and timeframe == self.regime_timeframe:
                # Update ring only — never evaluate NATR here.
                self.switcher.update_ticks_and_shift(bar.high, bar.low, bar.close)

            state = self.atomic.load()

            if state.active_regime == MarketRegime.SYSTEM_HALT:
                self._handle_halt(state)
                return

            if state.active_regime == MarketRegime.UNKNOWN:
                return

            active_name = self._router.get(state.active_regime)
            if not active_name:
                return

            strat = self._strategies.get(active_name)
            if strat is None:
                return

            # Exclusive: only the active strategy's symbol/timeframe triggers evaluation.
            strat_sym = self._strategy_symbols.get(active_name) or getattr(strat, "symbol", None)
            strat_tf = getattr(strat, "signal_timeframe", "15m")
            if symbol != strat_sym or timeframe != strat_tf:
                return

            result = strat.on_data(bar)
            self.executor.dispatch_result(active_name, strat, result)
        except Exception as exc:
            log_event("REGIME_HOTPATH_ERROR", str(exc))

    def _on_regime_shift(self, old: SharedEngineState, new: SharedEngineState) -> None:
        if new.active_regime == MarketRegime.SYSTEM_HALT:
            self._handle_halt(new)
        elif old.active_regime == MarketRegime.SYSTEM_HALT:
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
