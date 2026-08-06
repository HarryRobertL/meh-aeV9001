"""Bus-driven base contract for live strategies.

Strategies MUST NOT call REST (fetch_ohlcv / fetch_ticker / ccxt).
Hot path: on_data(bar). run() is a test/compat shim only.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, Dict, List, Optional

import pandas as pd

if TYPE_CHECKING:
    from data.collector import Bar, MarketDataBus, Quote


class BaseStrategy(ABC):
    symbol: str = "BTC/USD"
    symbols: List[str] = []
    # Timeframe used by run() shim when pulling the last bar
    signal_timeframe: str = "15m"

    def __init__(
        self,
        bus: "MarketDataBus",
        wallet_id: str,
        user_profile: Optional[dict] = None,
        **deps: Any,
    ) -> None:
        self.bus = bus
        self.wallet_id = wallet_id
        self.user_profile = user_profile or {}
        self._deps = deps

    def bars(
        self,
        symbol: Optional[str] = None,
        timeframe: str = "15m",
        limit: int = 50,
    ) -> List["Bar"]:
        return self.bus.get_bars(symbol or self.symbol, timeframe=timeframe, limit=limit)

    def bars_df(
        self,
        symbol: Optional[str] = None,
        timeframe: str = "15m",
        limit: int = 50,
    ) -> pd.DataFrame:
        rows = self.bars(symbol=symbol, timeframe=timeframe, limit=limit)
        if not rows:
            return pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume"])
        return pd.DataFrame(
            [
                {
                    "timestamp": b.timestamp,
                    "open": b.open,
                    "high": b.high,
                    "low": b.low,
                    "close": b.close,
                    "volume": b.volume,
                }
                for b in rows
            ]
        )

    def quote(self, symbol: Optional[str] = None) -> Optional["Quote"]:
        return self.bus.get_quote(symbol or self.symbol)

    def warming_up(self, lookback: int, timeframe: str = "15m", symbol: Optional[str] = None) -> bool:
        return len(self.bars(symbol=symbol, timeframe=timeframe, limit=lookback)) < lookback

    def hold_warming(self) -> Dict[str, Any]:
        return {"signal": "hold", "reason": "warming_up", "exposure": 0.0}

    @abstractmethod
    def on_data(self, bar: "Bar") -> Optional[dict]:
        """Event-driven hot path — called when a bar is pushed for this strategy's symbol."""
        raise NotImplementedError

    def run(self) -> dict:
        """Compat shim for unit tests — not used by RegimeTradingRuntime."""
        rows = self.bars(timeframe=self.signal_timeframe, limit=max(2, 1))
        if not rows:
            return self.hold_warming()
        result = self.on_data(rows[-1])
        return result if result is not None else {"signal": "hold", "exposure": 0.0}
