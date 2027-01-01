import os
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from backend.app import app
from backend.database import init_db


@pytest.fixture
def client(monkeypatch):
    temp_dir = tempfile.mkdtemp()
    db_path = os.path.join(temp_dir, "test_api_meter.db")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_URL", raising=False)
    monkeypatch.delenv("INGEST_API_KEY", raising=False)
    init_db(db_path)

    app.config["TESTING"] = True
    app.config["DB_PATH"] = db_path
    app.config["INGEST_API_KEY"] = "test-secret-key"
    app.config["INGEST_MIN_INTERVAL_SECONDS"] = 2.0
    app.config["STALE_TIMEOUT_SECONDS"] = 25.0

    with app.test_client() as test_client:
        yield test_client

    app.config.pop("DB_PATH", None)
    app.config.pop("INGEST_API_KEY", None)
    app.config.pop("INGEST_MIN_INTERVAL_SECONDS", None)
    app.config.pop("STALE_TIMEOUT_SECONDS", None)


def _sample_esp32_payload():
    return {
        "ver": 1,
        "type": "real",
        "ts": "2027-01-01T11:00:00",
        "v": 225.4,
        "i": 0.44,
        "p": 99.2,
        "e_tot": 0.1250,
        "e_off": 0.0250,
        "e_nor": 0.0700,
        "e_pk": 0.0300,
        "tariff": "normal",
        "tariff_code": "NP",
        "rate": 6.0,
        "bill": 0.79,
        "relay": 0,
        "rtc_ok": True,
        "valid": True,
    }


def test_api_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "ok"
    assert data["database"] == "sqlite"
    assert data["ingest_key_configured"] is True
    assert "reading_count" not in data


def test_api_status_empty(client):
    res = client.get("/api/status")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "ok"
    assert data["esp32_connected"] is False
    assert data["is_stale"] is True
    assert data["port"] == "Wi-Fi Cloud"


def test_api_ingest_requires_configured_key(client):
    app.config["INGEST_API_KEY"] = ""
    res = client.post("/api/meter/ingest", json=_sample_esp32_payload())
    assert res.status_code == 503
    assert res.get_json()["success"] is False


def test_api_ingest_auth_rejected(client):
    # Missing header
    res_missing = client.post("/api/meter/ingest", json=_sample_esp32_payload())
    assert res_missing.status_code == 401

    # Wrong key
    res_wrong = client.post(
        "/api/meter/ingest",
        json=_sample_esp32_payload(),
        headers={"X-API-Key": "wrong-key"},
    )
    assert res_wrong.status_code == 401


def test_api_ingest_and_live_flow(client):
    res = client.post(
        "/api/meter/ingest",
        json=_sample_esp32_payload(),
        headers={"X-API-Key": "test-secret-key"},
    )
    assert res.status_code == 201
    body = res.get_json()
    assert body["success"] is True
    assert body["stored"] is True
    assert body["next_upload_seconds"] == 10

    # Immediate duplicate within min_interval should be accepted without double-storing
    res_dup = client.post(
        "/api/meter/ingest",
        json=_sample_esp32_payload(),
        headers={"X-API-Key": "test-secret-key"},
    )
    assert res_dup.status_code == 200
    assert res_dup.get_json()["stored"] is False

    # Status now reports connected
    res_status = client.get("/api/status")
    assert res_status.status_code == 200
    status = res_status.get_json()
    assert status["esp32_connected"] is True
    assert status["is_stale"] is False

    # Live returns latest ingested reading
    res_live = client.get("/api/meter/live")
    assert res_live.status_code == 200
    live = res_live.get_json()
    assert live["live"] is True
    assert live["connected"] is True
    assert live["data"]["voltage"] == 225.4
    assert live["data"]["power"] == 99.2
    assert live["data"]["tariff_code"] == "NP"

    # History returns 1 row
    res_hist = client.get("/api/meter/history?limit=10")
    assert res_hist.status_code == 200
    hist = res_hist.get_json()
    assert hist["count"] == 1


def test_api_ingest_validation(client):
    # Out of range voltage
    bad = _sample_esp32_payload()
    bad["v"] = 9999.0
    res = client.post(
        "/api/meter/ingest",
        json=bad,
        headers={"X-API-Key": "test-secret-key"},
    )
    assert res.status_code == 400
    assert "error" in res.get_json()

    # Missing power field
    missing = {"v": 220.0, "i": 0.4}
    res2 = client.post(
        "/api/meter/ingest",
        json=missing,
        headers={"X-API-Key": "test-secret-key"},
    )
    assert res2.status_code == 400


def test_api_meter_live(client):
    res = client.get("/api/meter/live")
    assert res.status_code == 200
    data = res.get_json()
    assert "live" in data
    assert "connected" in data


def test_api_meter_history_validation(client):
    # Valid limit
    res = client.get("/api/meter/history?limit=10")
    assert res.status_code == 200
    data = res.get_json()
    assert "records" in data

    # Invalid non-integer limit should return 400
    res_bad = client.get("/api/meter/history?limit=abc")
    assert res_bad.status_code == 400
    assert "error" in res_bad.get_json()


def test_api_relay_endpoint_removed(client):
    # Verify /api/relay is removed per Part 12 requirements (returns 404 or 405)
    res = client.post("/api/relay", json={"state": 1})
    assert res.status_code in (404, 405)


def test_api_synctime_ntp_mode(client):
    res = client.post("/api/meter/synctime")
    assert res.status_code == 200
    data = res.get_json()
    assert data["success"] is True
    assert data["mode"] == "ntp"


def test_api_simulation_endpoints(client):
    # GET simulation
    res = client.get("/api/simulation")
    assert res.status_code == 200
    data = res.get_json()
    assert "tariff_period" in data
    assert "tariff_rate" in data

    # Valid time update
    res_time = client.post("/api/simulation/time", json={"hour": 14, "minute": 30, "second": 0})
    assert res_time.status_code == 200
    assert res_time.get_json()["state"]["sim_hour"] == 14

    # Invalid time out of range
    res_bad_time = client.post("/api/simulation/time", json={"hour": 25, "minute": 0})
    assert res_bad_time.status_code == 400

    # Control update with valid watts
    res_ctrl = client.post("/api/simulation/control", json={"enabled": True, "use_live": False, "watts": 150.0})
    assert res_ctrl.status_code == 200
    assert res_ctrl.get_json()["state"]["enabled"] is True

    # Control update with negative watts
    res_bad_ctrl = client.post("/api/simulation/control", json={"watts": -50.0})
    assert res_bad_ctrl.status_code == 400

    # Reset
    res_reset = client.post("/api/simulation/reset")
    assert res_reset.status_code == 200
    assert res_reset.get_json()["state"]["energy_total"] == 0.0

    # Real meter readings must remain untouched
    assert client.get("/api/meter/history?limit=10").get_json()["count"] == 0


def test_api_daily_and_tariff_summaries(client):
    client.post(
        "/api/meter/ingest",
        json=_sample_esp32_payload(),
        headers={"X-API-Key": "test-secret-key"},
    )

    # Test GET /api/meter/daily
    res_daily = client.get("/api/meter/daily")
    assert res_daily.status_code == 200
    data_daily = res_daily.get_json()
    assert data_daily["count"] == 1
    assert "days" in data_daily

    # Test GET /api/meter/tariff-summary
    res_tariff = client.get("/api/meter/tariff-summary")
    assert res_tariff.status_code == 200
    data_tariff = res_tariff.get_json()
    assert "offpeak" in data_tariff
    assert "normal" in data_tariff
    assert "peak" in data_tariff
    assert "total" in data_tariff
    assert data_tariff["offpeak"]["rate"] == 4.0
    assert data_tariff["normal"]["rate"] == 6.0
    assert data_tariff["peak"]["rate"] == 9.0


def test_api_history_date_filtering(client):
    res = client.get("/api/meter/history?start=2026-01-01T00:00:00&end=2027-12-31T23:59:59&limit=10")
    assert res.status_code == 200
    data = res.get_json()
    assert "records" in data

    # Invalid characters in date filter should return 400
    res_bad = client.get("/api/meter/history?start=2026-01-01';DROP%20TABLE")
    assert res_bad.status_code == 400


def test_security_headers_and_no_wildcard_cors(client):
    res = client.get("/api/status", headers={"Origin": "https://evil.example"})
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "default-src 'self'" in res.headers.get("Content-Security-Policy", "")
    assert "no-store" in res.headers.get("Cache-Control", "")
    assert "Access-Control-Allow-Origin" not in res.headers


def test_security_csrf_blocks_cross_origin_post(client):
    res = client.post(
        "/api/simulation/reset",
        headers={"Origin": "https://attacker.example"},
    )
    assert res.status_code == 403


def test_security_xss_sanitization_on_ingest(client):
    payload = _sample_esp32_payload()
    payload["tariff"] = '<script>alert(1)</script>'
    payload["ts"] = '<img src=x onerror=alert(1)>'
    res = client.post(
        "/api/meter/ingest",
        json=payload,
        headers={"X-API-Key": "test-secret-key"},
    )
    assert res.status_code == 201

    live = client.get("/api/meter/live").get_json()["data"]
    assert live["tariff_period"] in ("offpeak", "normal", "peak")
    assert "<script>" not in live["tariff_period"]
    assert "<img" not in live["rtc_timestamp"]


def test_security_payload_too_large(client):
    big = "A" * (70 * 1024)
    res = client.post(
        "/api/meter/ingest",
        data=big,
        content_type="application/json",
        headers={"X-API-Key": "test-secret-key"},
    )
    assert res.status_code == 413


def test_security_auth_bruteforce_lockout(client):
    from backend import app as app_mod

    app_mod._rate_buckets.clear()
    app.config["ENABLE_RATE_LIMIT_IN_TESTS"] = True
    try:
        for _ in range(5):
            r = client.post(
                "/api/meter/ingest",
                json=_sample_esp32_payload(),
                headers={"X-API-Key": "wrong"},
            )
            assert r.status_code in (401, 429)

        # Even valid key from same IP is temporarily throttled after repeated failures
        locked = client.post(
            "/api/meter/ingest",
            json=_sample_esp32_payload(),
            headers={"X-API-Key": "test-secret-key"},
        )
        assert locked.status_code == 429
    finally:
        app.config.pop("ENABLE_RATE_LIMIT_IN_TESTS", None)
        app_mod._rate_buckets.clear()
