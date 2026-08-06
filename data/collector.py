"""
Unified Alpaca crypto market-data bus.

- One process-wide MarketDataBus singleton
- One-time REST bar seed (collector only)
- Long-lived WebSocket with reconnect / backoff
- Synthetic feeder when Alpaca credentials are absent (tests / offline)
"""

from __future__ import annotations

import asyncio
import json
import os
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Callable, Deque, Dict, Iterable, List, Optional, Tuple

import httpx
import numpy as np

try:
    from api.env_bootstrap import load_env

    load_env()
except Exception:
    pass

from utils.logger import log_event

TickCallback = Callable[[str, "Quote"], None]
BarCallback = Callable[[str, str, "Bar"], None]

TIMEFRAME_MS = {
    "1m": 60_000,
    "1Min": 60_000,
    "5m": 300_000,
    "5Min": 300_000,
    "15m": 900_000,
    "15Min": 900_000,
}

ALPACA_TF = {
    "1m": "1Min",
    "1Min": "1Min",
    "5m": "5Min",
    "5Min": "5Min",
    "15m": "15Min",
    "15Min": "15Min",
}


@dataclass(slots=True)
class Bar:
    timestamp: int  # ms epoch
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass(slots=True)
class Quote:
    symbol: str
    bid: float
    ask: float
    bid_sz: float = 0.0
    ask_sz: float = 0.0
    ts_exchange_ns: int = 0
    ts_local_ns: int = 0


@dataclass(slots=True)
class TradeTick:
    symbol: str
    price: float
    size: float
    ts_exchange_ns: int = 0
    ts_local_ns: int = 0


@dataclass
class BusStats:
    published_quotes: int = 0
    published_trades: int = 0
    published_bars: int = 0
    dropped: int = 0
    ws_reconnects: int = 0


class MarketDataBus:
    """Process-wide singleton fan-in for quotes, trades, and OHLCV rings."""

    _instance: Optional["MarketDataBus"] = None
    _instance_lock = threading.Lock()

    def __init__(self, maxlen: int = 50_000, bar_capacity: int = 500) -> None:
        self._lock = threading.RLock()
        self.maxlen = maxlen
        self.bar_capacity = bar_capacity
        self.stats = BusStats()
        self._latest_quote: Dict[str, Quote] = {}
        self._quote_rings: Dict[str, Deque[Quote]] = defaultdict(lambda: deque(maxlen=maxlen))
        self._trade_rings: Dict[str, Deque[TradeTick]] = defaultdict(lambda: deque(maxlen=maxlen))
        # (symbol, timeframe) -> deque[Bar]
        self._bars: Dict[Tuple[str, str], Deque[Bar]] = defaultdict(
            lambda: deque(maxlen=bar_capacity)
        )
        self._subscribers: Dict[str, List[TickCallback]] = defaultdict(list)
        # (symbol, timeframe) -> bar push callbacks
        self._bar_subscribers: Dict[Tuple[str, str], List[BarCallback]] = defaultdict(list)
        # forming bar state for trade aggregation: (symbol, tf) -> Bar
        self._forming: Dict[Tuple[str, str], Bar] = {}

    @classmethod
    def get(cls) -> "MarketDataBus":
        with cls._instance_lock:
            if cls._instance is None:
                cls._instance = MarketDataBus()
            return cls._instance

    @classmethod
    def reset_for_tests(cls) -> "MarketDataBus":
        with cls._instance_lock:
            cls._instance = MarketDataBus()
            return cls._instance

    def subscribe(self, symbol: str, callback: TickCallback) -> None:
        with self._lock:
            if callback not in self._subscribers[symbol]:
                self._subscribers[symbol].append(callback)

    def unsubscribe(self, symbol: str, callback: TickCallback) -> None:
        with self._lock:
            cbs = self._subscribers.get(symbol, [])
            if callback in cbs:
                cbs.remove(callback)

    def subscribe_bars(self, symbol: str, timeframe: str, callback: BarCallback) -> None:
        key = (symbol, _norm_tf(timeframe))
        with self._lock:
            if callback not in self._bar_subscribers[key]:
                self._bar_subscribers[key].append(callback)

    def unsubscribe_bars(self, symbol: str, timeframe: str, callback: BarCallback) -> None:
        key = (symbol, _norm_tf(timeframe))
        with self._lock:
            cbs = self._bar_subscribers.get(key, [])
            if callback in cbs:
                cbs.remove(callback)

    def get_quote(self, symbol: str) -> Optional[Quote]:
        with self._lock:
            return self._latest_quote.get(symbol)

    def get_bars(self, symbol: str, timeframe: str = "15m", limit: int = 50) -> List[Bar]:
        key = (symbol, _norm_tf(timeframe))
        with self._lock:
            ring = self._bars.get(key)
            if not ring:
                return []
            if limit <= 0:
                return list(ring)
            return list(ring)[-limit:]

    def get_bars_array(
        self, symbol: str, timeframe: str = "15m", limit: int = 50
    ) -> np.ndarray:
        bars = self.get_bars(symbol, timeframe=timeframe, limit=limit)
        if not bars:
            return np.empty((0, 6), dtype=np.float64)
        return np.array(
            [[b.timestamp, b.open, b.high, b.low, b.close, b.volume] for b in bars],
            dtype=np.float64,
        )

    def publish_quote(self, quote: Quote) -> None:
        with self._lock:
            ring = self._quote_rings[quote.symbol]
            if len(ring) == ring.maxlen:
                self.stats.dropped += 1
            ring.append(quote)
            self._latest_quote[quote.symbol] = quote
            self.stats.published_quotes += 1
            callbacks = list(self._subscribers.get(quote.symbol, []))
        for cb in callbacks:
            try:
                cb(quote.symbol, quote)
            except Exception:
                continue

    def publish_trade(self, trade: TradeTick) -> None:
        with self._lock:
            ring = self._trade_rings[trade.symbol]
            if len(ring) == ring.maxlen:
                self.stats.dropped += 1
            ring.append(trade)
            self.stats.published_trades += 1
            for tf in ("1m", "5m", "15m"):
                self._aggregate_trade_locked(trade, tf)
            # synthetic mid quote if none yet
            if trade.symbol not in self._latest_quote:
                q = Quote(
                    symbol=trade.symbol,
                    bid=trade.price,
                    ask=trade.price,
                    ts_exchange_ns=trade.ts_exchange_ns,
                    ts_local_ns=trade.ts_local_ns,
                )
                self._latest_quote[trade.symbol] = q

    def publish_bar(self, symbol: str, timeframe: str, bar: Bar) -> None:
        key = (symbol, _norm_tf(timeframe))
        with self._lock:
            ring = self._bars[key]
            if ring and ring[-1].timestamp == bar.timestamp:
                ring[-1] = bar
            else:
                if len(ring) == ring.maxlen:
                    self.stats.dropped += 1
                ring.append(bar)
            self.stats.published_bars += 1
            callbacks = list(self._bar_subscribers.get(key, []))
        for cb in callbacks:
            try:
                cb(symbol, key[1], bar)
            except Exception:
                continue

    def seed_bars(self, symbol: str, timeframe: str, bars: Iterable[Bar]) -> None:
        """Fill rings silently (no subscriber fan-out — avoids bootstrap storms)."""
        key = (symbol, _norm_tf(timeframe))
        with self._lock:
            ring = self._bars[key]
            ring.clear()
            for bar in bars:
                ring.append(bar)
                self.stats.published_bars += 1

    def _aggregate_trade_locked(self, trade: TradeTick, timeframe: str) -> None:
        tf = _norm_tf(timeframe)
        bucket_ms = TIMEFRAME_MS[tf]
        ts_ms = trade.ts_exchange_ns // 1_000_000 if trade.ts_exchange_ns else int(time.time() * 1000)
        bucket = (ts_ms // bucket_ms) * bucket_ms
        key = (trade.symbol, tf)
        forming = self._forming.get(key)
        if forming is None or forming.timestamp != bucket:
            if forming is not None:
                self._bars[key].append(forming)
            self._forming[key] = Bar(
                timestamp=bucket,
                open=trade.price,
                high=trade.price,
                low=trade.price,
                close=trade.price,
                volume=trade.size,
            )
        else:
            forming.high = max(forming.high, trade.price)
            forming.low = min(forming.low, trade.price)
            forming.close = trade.price
            forming.volume += trade.size


def _norm_tf(timeframe: str) -> str:
    tf = timeframe.strip()
    if tf in ("1Min", "1m"):
        return "1m"
    if tf in ("5Min", "5m"):
        return "5m"
    if tf in ("15Min", "15m"):
        return "15m"
    return tf


def _default_symbols() -> List[str]:
    raw = os.getenv(
        "ARBITRAX_MD_SYMBOLS",
        "BTC/USD,ETH/USD,SOL/USD,AVAX/USD,ETC/USD,BTC/ETH",
    )
    return [s.strip() for s in raw.split(",") if s.strip()]


class AlpacaCryptoCollector:
    """One-time REST seed + long-lived Alpaca crypto WebSocket publisher."""

    def __init__(
        self,
        bus: Optional[MarketDataBus] = None,
        symbols: Optional[List[str]] = None,
    ) -> None:
        self.bus = bus or MarketDataBus.get()
        self.symbols = symbols or _default_symbols()
        self.api_key = os.getenv("ALPACA_API_KEY", "")
        self.api_secret = os.getenv("ALPACA_API_SECRET", "")
        self.data_url = os.getenv("ALPACA_DATA_URL", "https://data.alpaca.markets").rstrip("/")
        self.stream_url = os.getenv(
            "ALPACA_CRYPTO_STREAM_URL",
            "wss://stream.data.alpaca.markets/v1beta3/crypto/us",
        )
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._seeded = False
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    @property
    def credentials_present(self) -> bool:
        return bool(self.api_key and self.api_secret)

    def seed_bars_once(
        self,
        timeframes: Optional[List[str]] = None,
        limit: int = 200,
        force: bool = False,
    ) -> None:
        """One-time historical REST seed. Never call from strategies."""
        if self._seeded and not force:
            return
        timeframes = timeframes or ["1m", "5m", "15m"]
        if not self.credentials_present:
            self._seed_synthetic(timeframes, limit)
            self._seeded = True
            log_event("MD_SEED", "Synthetic bar seed (no Alpaca credentials)")
            return

        headers = {
            "APCA-API-KEY-ID": self.api_key,
            "APCA-API-SECRET-KEY": self.api_secret,
        }
        symbols_param = ",".join(self.symbols)
        try:
            with httpx.Client(timeout=30.0, headers=headers) as client:
                for tf in timeframes:
                    alpaca_tf = ALPACA_TF.get(tf, tf)
                    url = f"{self.data_url}/v1beta3/crypto/us/bars"
                    resp = client.get(
                        url,
                        params={
                            "symbols": symbols_param,
                            "timeframe": alpaca_tf,
                            "limit": limit,
                        },
                    )
                    if resp.status_code >= 400:
                        log_event("MD_SEED_ERROR", f"{resp.status_code}: {resp.text[:200]}")
                        continue
                    payload = resp.json()
                    bars_by_symbol = payload.get("bars") or {}
                    for symbol, rows in bars_by_symbol.items():
                        parsed = [_parse_alpaca_bar(row) for row in rows]
                        self.bus.seed_bars(symbol, tf, parsed)
            self._seeded = True
            log_event("MD_SEED", f"Seeded bars for {self.symbols} tfs={timeframes}")
        except Exception as exc:
            log_event("MD_SEED_ERROR", str(exc))
            self._seed_synthetic(timeframes, limit)
            self._seeded = True

    def _seed_synthetic(self, timeframes: List[str], limit: int) -> None:
        now_ms = int(time.time() * 1000)
        bases = {
            "BTC/USD": 65000.0,
            "ETH/USD": 3500.0,
            "SOL/USD": 150.0,
            "AVAX/USD": 35.0,
            "ETC/USD": 25.0,
            "BTC/ETH": 18.5,
        }
        for symbol in self.symbols:
            px = bases.get(symbol, 100.0)
            for tf in timeframes:
                step = TIMEFRAME_MS[_norm_tf(tf)]
                bars: List[Bar] = []
                price = px
                for i in range(limit, 0, -1):
                    ts = now_ms - i * step
                    # deterministic walk
                    delta = ((i % 7) - 3) * 0.001 * price
                    o = price
                    c = price + delta
                    h = max(o, c) * 1.0005
                    l = min(o, c) * 0.9995
                    bars.append(Bar(ts, o, h, l, c, volume=1.0 + (i % 5)))
                    price = c
                self.bus.seed_bars(symbol, tf, bars)
                mid = bars[-1].close
                self.bus.publish_quote(
                    Quote(symbol=symbol, bid=mid * 0.9999, ask=mid * 1.0001, ts_local_ns=time.time_ns())
                )

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._thread_main, name="alpaca-md-bus", daemon=True)
        self._thread.start()
        log_event("MD_WS_START", f"Market data thread started symbols={self.symbols}")

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._loop and self._loop.is_running():
            self._loop.call_soon_threadsafe(lambda: None)
        if self._thread:
            self._thread.join(timeout=timeout)
        log_event("MD_WS_STOP", "Market data thread stopped")

    def _thread_main(self) -> None:
        loop = asyncio.new_event_loop()
        self._loop = loop
        asyncio.set_event_loop(loop)
        try:
            if self.credentials_present:
                loop.run_until_complete(self.run_forever())
            else:
                loop.run_until_complete(self._synthetic_forever())
        finally:
            loop.close()
            self._loop = None

    async def run_forever(self) -> None:
        backoff = 0.5
        while not self._stop.is_set():
            try:
                await self._ws_session()
                backoff = 0.5
            except Exception as exc:
                self.bus.stats.ws_reconnects += 1
                log_event("MD_WS_RECONNECT", f"{exc} backoff={backoff}")
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 30.0)

    async def _ws_session(self) -> None:
        try:
            import websockets
        except ImportError as exc:
            raise RuntimeError("websockets package required for Alpaca MD stream") from exc

        async with websockets.connect(self.stream_url, ping_interval=20, ping_timeout=20) as ws:
            await ws.send(
                json.dumps(
                    {
                        "action": "auth",
                        "key": self.api_key,
                        "secret": self.api_secret,
                    }
                )
            )
            await ws.send(
                json.dumps(
                    {
                        "action": "subscribe",
                        "trades": self.symbols,
                        "quotes": self.symbols,
                        "bars": self.symbols,
                    }
                )
            )
            log_event("MD_WS_AUTH", f"Subscribed {self.symbols}")
            while not self._stop.is_set():
                try:
                    raw = await asyncio.wait_for(ws.recv(), timeout=1.0)
                except asyncio.TimeoutError:
                    continue
                await self._handle_ws_payload(raw)

    async def _handle_ws_payload(self, raw: str) -> None:
        try:
            messages = json.loads(raw)
        except json.JSONDecodeError:
            return
        if isinstance(messages, dict):
            messages = [messages]
        now_ns = time.time_ns()
        for ev in messages:
            msg_type = ev.get("T") or ev.get("t")
            symbol = ev.get("S") or ev.get("symbol")
            if not symbol:
                continue
            if msg_type in ("q", "Q"):
                self.bus.publish_quote(
                    Quote(
                        symbol=symbol,
                        bid=float(ev.get("bp") or ev.get("bid_price") or 0),
                        ask=float(ev.get("ap") or ev.get("ask_price") or 0),
                        bid_sz=float(ev.get("bs") or ev.get("bid_size") or 0),
                        ask_sz=float(ev.get("as") or ev.get("ask_size") or 0),
                        ts_local_ns=now_ns,
                    )
                )
            elif msg_type in ("t", "T"):
                self.bus.publish_trade(
                    TradeTick(
                        symbol=symbol,
                        price=float(ev.get("p") or ev.get("price") or 0),
                        size=float(ev.get("s") or ev.get("size") or 0),
                        ts_local_ns=now_ns,
                    )
                )
            elif msg_type in ("b", "B"):
                bar = Bar(
                    timestamp=_parse_ts_ms(ev.get("t") or ev.get("Timestamp")),
                    open=float(ev.get("o") or ev.get("Open") or 0),
                    high=float(ev.get("h") or ev.get("High") or 0),
                    low=float(ev.get("l") or ev.get("Low") or 0),
                    close=float(ev.get("c") or ev.get("Close") or 0),
                    volume=float(ev.get("v") or ev.get("Volume") or 0),
                )
                self.bus.publish_bar(symbol, "1m", bar)

    async def _synthetic_forever(self) -> None:
        """Deterministic tick drip for offline / unit tests."""
        while not self._stop.is_set():
            now_ns = time.time_ns()
            for symbol in self.symbols:
                q = self.bus.get_quote(symbol)
                mid = ((q.bid + q.ask) / 2) if q else 100.0
                mid *= 1.0 + (((now_ns // 1_000_000) % 11) - 5) * 1e-6
                self.bus.publish_quote(
                    Quote(
                        symbol=symbol,
                        bid=mid * 0.9999,
                        ask=mid * 1.0001,
                        ts_local_ns=now_ns,
                    )
                )
                self.bus.publish_trade(
                    TradeTick(symbol=symbol, price=mid, size=0.01, ts_local_ns=now_ns)
                )
            await asyncio.sleep(1.0)


_collector: Optional[AlpacaCryptoCollector] = None
_collector_lock = threading.Lock()


def get_collector(symbols: Optional[List[str]] = None) -> AlpacaCryptoCollector:
    global _collector
    with _collector_lock:
        if _collector is None:
            _collector = AlpacaCryptoCollector(bus=MarketDataBus.get(), symbols=symbols)
        elif symbols:
            _collector.symbols = symbols
        return _collector


def bootstrap_market_data(symbols: Optional[List[str]] = None) -> Tuple[MarketDataBus, AlpacaCryptoCollector]:
    """Engine bootstrap: seed once, start long-lived WS thread."""
    bus = MarketDataBus.get()
    collector = get_collector(symbols=symbols)
    if symbols:
        collector.symbols = symbols
    collector.seed_bars_once()
    collector.start()
    return bus, collector


def _parse_alpaca_bar(row: dict) -> Bar:
    return Bar(
        timestamp=_parse_ts_ms(row.get("t") or row.get("Timestamp")),
        open=float(row.get("o") or row.get("Open") or 0),
        high=float(row.get("h") or row.get("High") or 0),
        low=float(row.get("l") or row.get("Low") or 0),
        close=float(row.get("c") or row.get("Close") or 0),
        volume=float(row.get("v") or row.get("Volume") or 0),
    )


def _parse_ts_ms(value) -> int:
    if value is None:
        return int(time.time() * 1000)
    if isinstance(value, (int, float)):
        # ns vs ms heuristic
        v = int(value)
        return v // 1_000_000 if v > 10_000_000_000_000 else v
    text = str(value).replace("Z", "+00:00")
    try:
        from datetime import datetime

        dt = datetime.fromisoformat(text)
        return int(dt.timestamp() * 1000)
    except Exception:
        return int(time.time() * 1000)


if __name__ == "__main__":
    bus, collector = bootstrap_market_data()
    try:
        while True:
            q = bus.get_quote("BTC/USD")
            bars = bus.get_bars("BTC/USD", "1m", limit=3)
            print(q, len(bars), bus.stats)
            time.sleep(2)
    except KeyboardInterrupt:
        collector.stop()
