import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional


@dataclass(frozen=True)
class ApiKeyConfig:
    key_id: str
    token: str
    scopes: frozenset[str]
    active: bool = True
    expires_at: Optional[datetime] = None


ROLE_SCOPES: dict[str, set[str]] = {
    "viewer": {
        "engine:read",
        "trades:read",
        "patricia:read",
        "strategies:read",
        "health:read",
        "ws:live",
        "observability:read",
    },
    "trader": {
        "engine:read",
        "engine:control",
        "trades:read",
        "patricia:read",
        "strategies:read",
        "strategies:write",
        "ws:live",
        "health:read",
        "risk:read",
    },
    "operator": {
        "engine:read",
        "engine:control",
        "trades:read",
        "patricia:read",
        "strategies:read",
        "strategies:write",
        "risk:read",
        "risk:write",
        "ws:live",
        "health:read",
        "observability:read",
        "admin:read",
    },
    "admin": {"*"},
}


def get_database_url() -> str:
    return os.getenv("ARBITRAX_DATABASE_URL", "sqlite:///./arbitrax_adapter.db")


def get_db_pool_size() -> int:
    return max(1, int(os.getenv("ARBITRAX_DB_POOL_SIZE", "10")))


def get_db_max_overflow() -> int:
    return max(0, int(os.getenv("ARBITRAX_DB_MAX_OVERFLOW", "20")))


def get_db_pool_recycle_seconds() -> int:
    return max(30, int(os.getenv("ARBITRAX_DB_POOL_RECYCLE_SECONDS", "1800")))


def get_db_pool_timeout_seconds() -> int:
    return max(1, int(os.getenv("ARBITRAX_DB_POOL_TIMEOUT_SECONDS", "30")))


def get_db_retry_attempts() -> int:
    return max(1, int(os.getenv("ARBITRAX_DB_RETRY_ATTEMPTS", "3")))


def get_db_retry_backoff_ms() -> int:
    return max(10, int(os.getenv("ARBITRAX_DB_RETRY_BACKOFF_MS", "100")))


def get_slo_error_budget_percent() -> float:
    return max(0.0, min(100.0, float(os.getenv("ARBITRAX_SLO_ERROR_BUDGET_PERCENT", "0.1"))))


def get_slo_p95_latency_ms() -> int:
    return max(10, int(os.getenv("ARBITRAX_SLO_P95_LATENCY_MS", "500")))


def get_risk_max_open_trades() -> int:
    return max(1, int(os.getenv("ARBITRAX_RISK_MAX_OPEN_TRADES", "50")))


def get_risk_max_daily_loss() -> float:
    return float(os.getenv("ARBITRAX_RISK_MAX_DAILY_LOSS", "5000"))


def get_risk_max_notional_per_trade() -> float:
    return float(os.getenv("ARBITRAX_RISK_MAX_NOTIONAL_PER_TRADE", "100000"))


def get_risk_max_warnings_before_halt() -> int:
    return max(1, int(os.getenv("ARBITRAX_RISK_MAX_WARNINGS_BEFORE_HALT", "10")))


def _parse_optional_ts(value: str | None) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
    except Exception:
        return None


def _expand_roles(roles: list[str]) -> set[str]:
    scopes: set[str] = set()
    for role in roles:
        scopes.update(ROLE_SCOPES.get(role, set()))
    return scopes


def get_api_keys() -> dict[str, ApiKeyConfig]:
    """
    Supports key rotation via ARBITRAX_API_KEYS_JSON.

    Expected JSON:
    [
      {"key_id":"key-2026-01","token":"...","roles":["viewer"],"active":true},
      {"key_id":"key-2026-02","token":"...","scopes":["engine:read","ws:live"]}
    ]

    Backward compatibility:
    ARBITRAX_API_TOKENS="token1,token2" => viewer-scoped keys.
    """
    raw = os.getenv("ARBITRAX_API_KEYS_JSON", "").strip()
    parsed_keys: list[ApiKeyConfig] = []
    if raw:
        try:
            data = json.loads(raw)
            if isinstance(data, list):
                for idx, entry in enumerate(data):
                    if not isinstance(entry, dict):
                        continue
                    token = str(entry.get("token", "")).strip()
                    if not token:
                        continue
                    key_id = str(entry.get("key_id", f"key-{idx+1}")).strip() or f"key-{idx+1}"
                    active = bool(entry.get("active", True))
                    expires_at = _parse_optional_ts(str(entry.get("expires_at", "")).strip() or None)
                    roles = entry.get("roles", [])
                    role_scopes = _expand_roles([str(role) for role in roles if str(role).strip()])
                    explicit_scopes = {str(scope).strip() for scope in entry.get("scopes", []) if str(scope).strip()}
                    scopes = frozenset(role_scopes.union(explicit_scopes) or {"engine:read", "ws:live"})
                    parsed_keys.append(
                        ApiKeyConfig(
                            key_id=key_id,
                            token=token,
                            scopes=scopes,
                            active=active,
                            expires_at=expires_at,
                        )
                    )
        except Exception:
            parsed_keys = []

    if not parsed_keys:
        tokens = os.getenv("ARBITRAX_API_TOKENS", "dev-token")
        parsed_keys = [
            ApiKeyConfig(
                key_id=f"legacy-{idx+1}",
                token=token.strip(),
                scopes=frozenset(ROLE_SCOPES["admin"]),
                active=True,
            )
            for idx, token in enumerate(tokens.split(","))
            if token.strip()
        ]

    return {item.token: item for item in parsed_keys}

