"""Alpaca paper trading REST broker."""

from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional

import httpx

from utils.logger import log_event

try:
    from api.env_bootstrap import load_env

    load_env()
except Exception:
    pass


def resolve_trading_base_url() -> str:
    """
    Paper by default. Live URL only when:
      ARBITRAX_TRADING_MODE=live
      ARBITRAX_LIVE_TRADING=1
      logs/soak_passed.json exists with passed=true
    """
    paper = os.getenv("ALPACA_PAPER_BASE_URL", "https://paper-api.alpaca.markets/v2")
    live = os.getenv("ALPACA_LIVE_BASE_URL", "https://api.alpaca.markets/v2")
    mode = os.getenv("ARBITRAX_TRADING_MODE", "paper").strip().lower()
    live_flag = os.getenv("ARBITRAX_LIVE_TRADING", "0").strip().lower() in {"1", "true", "yes"}
    soak_path = os.getenv("ARBITRAX_SOAK_PASSED_PATH", os.path.join("logs", "soak_passed.json"))
    soak_ok = False
    if os.path.exists(soak_path):
        try:
            import json

            with open(soak_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            soak_ok = bool(data.get("passed"))
        except Exception:
            soak_ok = False
    if mode == "live" and live_flag and soak_ok:
        log_event("BROKER_MODE", f"LIVE trading endpoint enabled: {live}")
        return live
    if mode == "live" and (not live_flag or not soak_ok):
        log_event(
            "BROKER_MODE",
            f"Live requested but gate failed live_flag={live_flag} soak_ok={soak_ok}; using paper",
        )
    return paper


class AlpacaBrokerError(RuntimeError):
    def __init__(self, status: int, body: str):
        super().__init__(f"alpaca_{status}:{body[:300]}")
        self.status = status
        self.body = body


class AlpacaBroker:
    """Thin sync client for Alpaca paper/live trading endpoints."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> None:
        self.api_key = api_key or os.getenv("ALPACA_API_KEY", "")
        self.api_secret = api_secret or os.getenv("ALPACA_API_SECRET", "")
        self.base_url = (base_url or resolve_trading_base_url()).rstrip("/")
        self._client: Optional[httpx.Client] = None

    @property
    def configured(self) -> bool:
        return bool(self.api_key and self.api_secret)

    def _session(self) -> httpx.Client:
        if self._client is None or self._client.is_closed:
            self._client = httpx.Client(
                base_url=self.base_url,
                headers={
                    "APCA-API-KEY-ID": self.api_key,
                    "APCA-API-SECRET-KEY": self.api_secret,
                },
                timeout=httpx.Timeout(10.0, connect=5.0),
            )
        return self._client

    def close(self) -> None:
        if self._client is not None and not self._client.is_closed:
            self._client.close()

    def request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[dict] = None,
        json: Optional[dict] = None,
        retries: int = 5,
    ) -> Any:
        if not self.configured:
            raise AlpacaBrokerError(0, "missing_alpaca_credentials")
        backoff = 0.25
        last_err: Optional[Exception] = None
        for _ in range(retries):
            try:
                resp = self._session().request(method, path, params=params, json=json)
                if resp.status_code == 429:
                    retry_after = float(resp.headers.get("Retry-After", backoff))
                    time.sleep(retry_after)
                    backoff = min(backoff * 2, 8.0)
                    continue
                if resp.status_code >= 500:
                    time.sleep(backoff)
                    backoff = min(backoff * 2, 8.0)
                    continue
                if resp.status_code >= 400:
                    raise AlpacaBrokerError(resp.status_code, resp.text)
                if resp.status_code == 204 or not resp.content:
                    return {}
                return resp.json()
            except AlpacaBrokerError:
                raise
            except Exception as exc:
                last_err = exc
                time.sleep(backoff)
                backoff = min(backoff * 2, 8.0)
        raise AlpacaBrokerError(0, f"retries_exhausted:{last_err}")

    def get_account(self) -> Dict[str, Any]:
        return self.request("GET", "/account")

    def get_positions(self) -> List[Dict[str, Any]]:
        data = self.request("GET", "/positions")
        return data if isinstance(data, list) else []

    def get_position(self, symbol: str) -> Optional[Dict[str, Any]]:
        try:
            return self.request("GET", f"/positions/{_encode_symbol(symbol)}")
        except AlpacaBrokerError as exc:
            if exc.status == 404:
                return None
            raise

    def get_open_orders(self) -> List[Dict[str, Any]]:
        data = self.request("GET", "/orders", params={"status": "open", "limit": 500})
        return data if isinstance(data, list) else []

    def get_order(self, order_id: str) -> Dict[str, Any]:
        return self.request("GET", f"/orders/{order_id}")

    def get_order_by_client_id(self, client_order_id: str) -> Optional[Dict[str, Any]]:
        try:
            return self.request(
                "GET",
                "/orders:by_client_order_id",
                params={"client_order_id": client_order_id},
            )
        except AlpacaBrokerError as exc:
            if exc.status == 404:
                return None
            raise

    def get_orders(self, status: str = "all", limit: int = 100) -> List[Dict[str, Any]]:
        data = self.request("GET", "/orders", params={"status": status, "limit": limit, "direction": "desc"})
        return data if isinstance(data, list) else []

    def submit_order(
        self,
        *,
        symbol: str,
        side: str,
        qty: float,
        order_type: str = "market",
        time_in_force: str = "gtc",
        limit_price: Optional[float] = None,
        client_order_id: Optional[str] = None,
        notional: Optional[float] = None,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "symbol": symbol,
            "side": side.lower(),
            "type": order_type,
            "time_in_force": time_in_force,
        }
        if client_order_id:
            payload["client_order_id"] = client_order_id
        if notional is not None:
            payload["notional"] = str(round(float(notional), 2))
        else:
            payload["qty"] = _fmt_qty(qty)
        if limit_price is not None and order_type == "limit":
            payload["limit_price"] = str(round(float(limit_price), 2))

        log_event("ALPACA_SUBMIT", f"{payload}")
        return self.request("POST", "/orders", json=payload)

    def cancel_order(self, order_id: str) -> Dict[str, Any]:
        return self.request("DELETE", f"/orders/{order_id}")

    def cancel_all(self) -> Any:
        log_event("ALPACA_CANCEL_ALL", "Cancelling all open orders")
        return self.request("DELETE", "/orders")

    def wait_order_terminal(
        self,
        order_id: str,
        timeout_s: float = 15.0,
        poll_s: float = 0.5,
    ) -> Dict[str, Any]:
        terminal = {"filled", "canceled", "expired", "rejected", "done_for_day"}
        deadline = time.time() + timeout_s
        last: Dict[str, Any] = {}
        while time.time() < deadline:
            last = self.get_order(order_id)
            if str(last.get("status", "")).lower() in terminal:
                return last
            time.sleep(poll_s)
        return last


def _encode_symbol(symbol: str) -> str:
    # Alpaca path encoding for crypto pairs
    return symbol.replace("/", "%2F")


def _fmt_qty(qty: float) -> str:
    # Crypto supports fractional qty; trim trailing zeros.
    text = f"{float(qty):.8f}".rstrip("0").rstrip(".")
    return text or "0"
