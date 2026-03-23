from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import Header, HTTPException, WebSocket, status

from api.config import ApiKeyConfig, get_api_keys


@dataclass(frozen=True)
class AuthContext:
    token: str
    key_id: str
    scopes: frozenset[str]


def _is_expired(key: ApiKeyConfig) -> bool:
    return key.expires_at is not None and key.expires_at <= datetime.now(timezone.utc)


def _has_scope(scopes: frozenset[str], required_scope: str) -> bool:
    return "*" in scopes or required_scope in scopes


def _validate_token(raw_token: str | None) -> AuthContext:
    token = (raw_token or "").strip()
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")

    key = get_api_keys().get(token)
    if key is None or not key.active or _is_expired(key):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    return AuthContext(token=token, key_id=key.key_id, scopes=key.scopes)


def require_auth(authorization: str | None = Header(default=None)) -> AuthContext:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    token = authorization.replace("Bearer ", "", 1).strip()
    return _validate_token(token)


def require_scope(scope: str):
    async def _scope_dependency(authorization: str | None = Header(default=None)) -> AuthContext:
        auth = require_auth(authorization)
        if not _has_scope(auth.scopes, scope):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Missing scope: {scope}")
        return auth

    return _scope_dependency


def require_any_scope(*scopes: str):
    async def _scope_dependency(authorization: str | None = Header(default=None)) -> AuthContext:
        auth = require_auth(authorization)
        if "*" in auth.scopes:
            return auth
        if not any(scope in auth.scopes for scope in scopes):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required scopes ({', '.join(scopes)})",
            )
        return auth

    return _scope_dependency


async def validate_websocket_auth(websocket: WebSocket, required_scope: str = "ws:live") -> AuthContext:
    query_token = websocket.query_params.get("token")
    header_auth = websocket.headers.get("authorization", "")
    header_token = header_auth.replace("Bearer ", "", 1).strip() if header_auth.startswith("Bearer ") else None
    token = query_token or header_token
    try:
        auth = _validate_token(token)
    except HTTPException:
        await websocket.close(code=4401, reason="Unauthorized")
        raise PermissionError("Unauthorized websocket connection")

    if not _has_scope(auth.scopes, required_scope):
        await websocket.close(code=4403, reason="Forbidden")
        raise PermissionError("Forbidden websocket scope")
    return auth

