import importlib
import os
import sys
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _load_app():
    db_path = Path(tempfile.gettempdir()) / "arbitrax_adapter_test.db"
    os.environ["ARBITRAX_DATABASE_URL"] = f"sqlite:///{db_path}"
    os.environ["ARBITRAX_API_TOKENS"] = "test-token"
    os.environ["ARBITRAX_API_KEYS_JSON"] = """
    [
      {"key_id":"viewer-key","token":"viewer-token","roles":["viewer"],"active":true},
      {"key_id":"operator-key","token":"operator-token","roles":["operator"],"active":true},
      {"key_id":"admin-key","token":"test-token","roles":["admin"],"active":true}
    ]
    """
    os.environ["ARBITRAX_DISABLE_ENGINE_LOOP"] = "1"
    os.environ["ARBITRAX_SKIP_LOG_INGEST"] = "1"

    # Reload modules so env configuration is re-read for this test process.
    import api.config
    import api.database
    import api.repository
    import api.runtime
    import api.app

    importlib.reload(api.config)
    importlib.reload(api.database)
    importlib.reload(api.repository)
    importlib.reload(api.runtime)
    importlib.reload(api.app)
    return api.app.app, api.runtime.runtime


def _auth_headers():
    return {"Authorization": "Bearer test-token"}


def _viewer_headers():
    return {"Authorization": "Bearer viewer-token"}


def _operator_headers():
    return {"Authorization": "Bearer operator-token"}


@pytest.fixture(scope="module")
def test_client_and_runtime():
    app, runtime = _load_app()
    client = TestClient(app)
    return client, runtime


def test_auth_rejection_and_acceptance(test_client_and_runtime):
    client, _ = test_client_and_runtime

    unauthorized = client.get("/engine/status")
    assert unauthorized.status_code == 401

    authorized = client.get("/engine/status", headers=_auth_headers())
    assert authorized.status_code == 200
    assert "running" in authorized.json()

    forbidden = client.post("/engine/start", headers=_viewer_headers())
    assert forbidden.status_code == 403


def test_start_stop_idempotency(test_client_and_runtime):
    client, _ = test_client_and_runtime

    start1 = client.post("/engine/start", headers=_auth_headers())
    assert start1.status_code == 200
    assert start1.json()["started"] is True

    start2 = client.post("/engine/start", headers=_auth_headers())
    assert start2.status_code == 200
    assert start2.json()["started"] is False

    stop1 = client.post("/engine/stop", headers=_auth_headers())
    assert stop1.status_code == 200
    assert stop1.json()["stopped"] is True

    stop2 = client.post("/engine/stop", headers=_auth_headers())
    assert stop2.status_code == 200
    assert stop2.json()["stopped"] is False


def test_event_ingestion_persistence_and_rest_reads(test_client_and_runtime):
    client, runtime = test_client_and_runtime

    runtime.ingest_event_for_test(
        "TRADE_EXECUTED",
        "{'id': 'trade_test_1', 'symbol': 'ETH/USD', 'strategy': 'arbitrage', 'side': 'buy', 'price': 3000, 'amount': 1.0, 'exposure': 10.0, 'latency_ms': 125}",
    )

    live_resp = client.get("/trades/live", headers=_auth_headers())
    assert live_resp.status_code == 200
    live_payload = live_resp.json()
    assert any(trade["id"] == "trade_test_1" for trade in live_payload)

    logs_resp = client.get("/trades/logs", headers=_auth_headers())
    assert logs_resp.status_code == 200
    log_payload = logs_resp.json()
    assert any(item["id"] == "trade_test_1" for item in log_payload)

    status_resp = client.get("/engine/status", headers=_auth_headers())
    assert status_resp.status_code == 200
    status_payload = status_resp.json()
    assert status_payload["metrics"]["total_trades"] >= 1


def test_websocket_auth_and_event_broadcast(test_client_and_runtime):
    client, runtime = test_client_and_runtime

    start_cursor = runtime._store.last_event_id()  # intentional internal check for test cursor replay
    with client.websocket_connect(f"/ws/live?token=test-token&cursor={start_cursor}") as ws:
        runtime.ingest_event_for_test(
            "PATRICIA_DECISION",
            "['mean_reversion', 'breakout']",
        )
        found_patricia = False
        for _ in range(6):
            payload = ws.receive_json()
            if payload.get("type") == "patricia_update":
                assert payload.get("sequence", 0) > 0
                found_patricia = True
                break
        assert found_patricia

    # Unauthorized connection should fail during handshake/early close.
    failed = False
    try:
        with client.websocket_connect("/ws/live?token=bad-token"):
            pass
    except Exception:
        failed = True
    assert failed


def test_strategy_state_mutation(test_client_and_runtime):
    client, _ = test_client_and_runtime

    strategies_resp = client.get("/strategies", headers=_auth_headers())
    assert strategies_resp.status_code == 200
    strategies = strategies_resp.json()
    assert len(strategies) > 0
    strategy_id = strategies[0]["strategy_id"]

    patch_resp = client.patch(f"/strategies/{strategy_id}", headers=_auth_headers(), json={"enabled": False})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["enabled"] is False

    refreshed = client.get("/strategies", headers=_auth_headers()).json()
    target = next(item for item in refreshed if item["strategy_id"] == strategy_id)
    assert target["enabled"] is False


def test_risk_policy_and_kill_switch_controls(test_client_and_runtime):
    client, _ = test_client_and_runtime

    get_policy = client.get("/risk/policy", headers=_operator_headers())
    assert get_policy.status_code == 200
    assert "kill_switch_enabled" in get_policy.json()

    patch_policy = client.patch(
        "/risk/policy",
        headers=_operator_headers(),
        json={"max_open_trades": 7, "max_notional_per_trade": 1500.0},
    )
    assert patch_policy.status_code == 200
    assert patch_policy.json()["max_open_trades"] == 7

    engage = client.post("/risk/kill-switch/engage?reason=test", headers=_operator_headers())
    assert engage.status_code == 200
    assert engage.json()["kill_switch_enabled"] is True

    blocked_start = client.post("/engine/start", headers=_operator_headers())
    assert blocked_start.status_code == 200
    assert blocked_start.json()["started"] is False

    release = client.post("/risk/kill-switch/release?reason=test_done", headers=_operator_headers())
    assert release.status_code == 200
    assert release.json()["kill_switch_enabled"] is False


def test_observability_endpoints(test_client_and_runtime):
    client, _ = test_client_and_runtime

    slo = client.get("/observability/slo", headers=_operator_headers())
    assert slo.status_code == 200
    assert "status" in slo.json()

    metrics = client.get("/observability/metrics", headers=_operator_headers())
    assert metrics.status_code == 200
    assert "arbitrax_engine_running" in metrics.text

    key_list = client.get("/admin/auth/keys", headers=_auth_headers())
    assert key_list.status_code == 200
    assert any(item["key_id"] == "admin-key" for item in key_list.json())

