import asyncio
import logging
import time
from typing import List

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from api.auth import AuthContext, require_scope, validate_websocket_auth
from api.config import get_api_keys
from api.env_bootstrap import load_env
from api.logging_config import configure_logging
from api.runtime import runtime
from api.schemas import (
    EngineStatus,
    LiveTrade,
    PatriciaState,
    RiskPolicy,
    RiskPolicyPatch,
    SloStatus,
    StrategyPatch,
    StrategyStatus,
    TradeLog,
    WsEvent,
)

load_env()
configure_logging()
logger = logging.getLogger("arbitrax.api")
app = FastAPI(title="ArbitraX Engine Adapter", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    logger.info("request %s %s", request.method, request.url.path)
    response = await call_next(request)
    latency_ms = (time.perf_counter() - start) * 1000.0
    runtime._store.record_request_metric(
        route=request.url.path,
        method=request.method,
        status_code=response.status_code,
        latency_ms=latency_ms,
    )
    logger.info("response %s %s %s %.2fms", request.method, request.url.path, response.status_code, latency_ms)
    return response


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": "http_error", "message": str(exc.detail), "path": request.url.path}},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"error": {"code": "validation_error", "message": "Invalid request", "details": exc.errors(), "path": request.url.path}},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled API error")
    return JSONResponse(
        status_code=500,
        content={"error": {"code": "internal_error", "message": "Internal server error", "path": request.url.path}},
    )


@app.get("/health")
def health() -> dict:
    status = runtime.status()
    slo = runtime.get_slo_status(window_minutes=60)
    return {"ok": True, "running": status.running, "health": status.health, "slo_status": slo.status}


@app.get("/engine/status", response_model=EngineStatus)
def get_engine_status(_: AuthContext = Depends(require_scope("engine:read"))) -> EngineStatus:
    return runtime.status()


@app.get("/trades/live", response_model=List[LiveTrade])
def get_live_trades(_: AuthContext = Depends(require_scope("trades:read"))) -> List[LiveTrade]:
    return runtime.get_live_trades()


@app.get("/trades/logs", response_model=List[TradeLog])
def get_trade_logs(_: AuthContext = Depends(require_scope("trades:read"))) -> List[TradeLog]:
    return runtime.get_trade_logs()


@app.get("/patricia/state", response_model=PatriciaState)
def get_patricia_state(_: AuthContext = Depends(require_scope("patricia:read"))) -> PatriciaState:
    return runtime.get_patricia_state()


@app.post("/engine/start")
def start_engine(_: AuthContext = Depends(require_scope("engine:control"))) -> dict:
    started = runtime.start()
    return {"started": started, "running": runtime.status().running}


@app.post("/engine/stop")
def stop_engine(_: AuthContext = Depends(require_scope("engine:control"))) -> dict:
    stopped = runtime.stop()
    return {"stopped": stopped, "running": runtime.status().running}


@app.get("/strategies", response_model=List[StrategyStatus])
def get_strategies(_: AuthContext = Depends(require_scope("strategies:read"))) -> List[StrategyStatus]:
    return runtime.list_strategies()


@app.patch("/strategies/{strategy_id}", response_model=StrategyStatus)
def patch_strategy(
    strategy_id: str,
    body: StrategyPatch,
    _: AuthContext = Depends(require_scope("strategies:write")),
) -> StrategyStatus:
    return runtime.patch_strategy(strategy_id, body)


@app.post("/strategies/{strategy_id}/enable", response_model=StrategyStatus)
def enable_strategy(strategy_id: str, _: AuthContext = Depends(require_scope("strategies:write"))) -> StrategyStatus:
    return runtime.patch_strategy(strategy_id, StrategyPatch(enabled=True))


@app.post("/strategies/{strategy_id}/disable", response_model=StrategyStatus)
def disable_strategy(strategy_id: str, _: AuthContext = Depends(require_scope("strategies:write"))) -> StrategyStatus:
    return runtime.patch_strategy(strategy_id, StrategyPatch(enabled=False))


@app.get("/risk/policy", response_model=RiskPolicy)
def get_risk_policy(_: AuthContext = Depends(require_scope("risk:read"))) -> RiskPolicy:
    return runtime.get_risk_policy()


@app.patch("/risk/policy", response_model=RiskPolicy)
def patch_risk_policy(body: RiskPolicyPatch, auth: AuthContext = Depends(require_scope("risk:write"))) -> RiskPolicy:
    return runtime.update_risk_policy(body, updated_by=f"key:{auth.key_id}")


@app.post("/risk/kill-switch/engage", response_model=RiskPolicy)
def engage_kill_switch(
    reason: str = Query(default="manual intervention"),
    auth: AuthContext = Depends(require_scope("risk:write")),
) -> RiskPolicy:
    return runtime.engage_kill_switch(reason=reason, updated_by=f"key:{auth.key_id}")


@app.post("/risk/kill-switch/release", response_model=RiskPolicy)
def release_kill_switch(
    reason: str = Query(default="manual release"),
    auth: AuthContext = Depends(require_scope("risk:write")),
) -> RiskPolicy:
    return runtime.release_kill_switch(reason=reason, updated_by=f"key:{auth.key_id}")


@app.get("/observability/slo", response_model=SloStatus)
def get_slo_status(
    window_minutes: int = Query(default=60, ge=5, le=1440),
    _: AuthContext = Depends(require_scope("observability:read")),
) -> SloStatus:
    return runtime.get_slo_status(window_minutes=window_minutes)


@app.get("/observability/metrics")
def metrics(_: AuthContext = Depends(require_scope("observability:read"))) -> Response:
    status = runtime.status()
    slo = runtime.get_slo_status(window_minutes=60)
    policy = runtime.get_risk_policy()
    lines = [
        "# HELP arbitrax_engine_running Engine runtime state",
        "# TYPE arbitrax_engine_running gauge",
        f"arbitrax_engine_running {1 if status.running else 0}",
        "# HELP arbitrax_engine_health Engine health state (healthy=2,degraded=1,stopped=0)",
        "# TYPE arbitrax_engine_health gauge",
        f"arbitrax_engine_health {2 if status.health == 'healthy' else (1 if status.health == 'degraded' else 0)}",
        "# HELP arbitrax_engine_open_trades Number of open trades",
        "# TYPE arbitrax_engine_open_trades gauge",
        f"arbitrax_engine_open_trades {status.metrics.open_trades}",
        "# HELP arbitrax_engine_realized_pnl Realized pnl",
        "# TYPE arbitrax_engine_realized_pnl gauge",
        f"arbitrax_engine_realized_pnl {status.metrics.realized_pnl}",
        "# HELP arbitrax_kill_switch_enabled Kill switch flag",
        "# TYPE arbitrax_kill_switch_enabled gauge",
        f"arbitrax_kill_switch_enabled {1 if policy.kill_switch_enabled else 0}",
        "# HELP arbitrax_slo_error_rate_percent 5xx error rate percentage",
        "# TYPE arbitrax_slo_error_rate_percent gauge",
        f"arbitrax_slo_error_rate_percent {slo.measured_error_rate_percent}",
    ]
    if slo.measured_p95_latency_ms is not None:
        lines.extend(
            [
                "# HELP arbitrax_slo_p95_latency_ms p95 request latency",
                "# TYPE arbitrax_slo_p95_latency_ms gauge",
                f"arbitrax_slo_p95_latency_ms {slo.measured_p95_latency_ms}",
            ]
        )
    return Response(content="\n".join(lines) + "\n", media_type="text/plain; version=0.0.4")


@app.get("/admin/auth/keys")
def list_auth_keys(_: AuthContext = Depends(require_scope("admin:read"))) -> list[dict]:
    keys = []
    for key in get_api_keys().values():
        keys.append(
            {
                "key_id": key.key_id,
                "active": key.active,
                "scopes": sorted(list(key.scopes)),
                "expires_at": key.expires_at.isoformat() if key.expires_at else None,
            }
        )
    return keys


@app.websocket("/ws/live")
async def ws_live(websocket: WebSocket):
    try:
        await validate_websocket_auth(websocket, required_scope="ws:live")
    except PermissionError:
        return
    await websocket.accept()
    try:
        cursor = int(websocket.query_params.get("cursor", "0"))
    except ValueError:
        cursor = 0
    try:
        while True:
            cursor, events = runtime.get_events_since(cursor)
            for event in events:
                await websocket.send_json(_event_to_json(event))
            await asyncio.sleep(1.0)
    except WebSocketDisconnect:
        logger.info("websocket disconnected")
        return


def _event_to_json(event: WsEvent) -> dict:
    return event.model_dump(mode="json")
