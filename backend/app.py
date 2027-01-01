import hmac
import math
import os
import re
import threading
import time
from collections import defaultdict, deque
from typing import Any, Deque, Dict, Optional, Set, Tuple
from urllib.parse import urlparse

from flask import Flask, jsonify, request, send_from_directory

from .database import (
    DEFAULT_DB_PATH,
    check_db_health,
    get_backend_name,
    get_daily_energy_summary,
    get_latest_real_reading,
    get_real_history,
    get_tariff_energy_summary,
    insert_real_reading,
    now_local,
    parse_local_iso,
)
from .simulation_service import SimulationService, get_sim_tariff

FRONTEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))

DEFAULT_UPLOAD_INTERVAL_SECONDS = int(os.environ.get("UPLOAD_INTERVAL_SECONDS", "10"))
DEFAULT_STALE_TIMEOUT_SECONDS = float(os.environ.get("STALE_TIMEOUT_SECONDS", "25"))
DEFAULT_INGEST_MIN_INTERVAL_SECONDS = float(os.environ.get("INGEST_MIN_INTERVAL_SECONDS", "2.0"))
DEFAULT_PORT_LABEL = os.environ.get("METER_PORT_LABEL", "Wi-Fi Cloud")

# Security constraints
MAX_REQUEST_BYTES = 64 * 1024  # 64 KB
SAFE_TS_REGEX = re.compile(r"^[0-9T:\-\.Z+ ]{1,32}$")
ALLOWED_TARIFFS = ("offpeak", "normal", "peak")
CSP_POLICY = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "font-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'none'"
)

# Rate-limit windows (requests per 60s per client IP, per serverless instance)
INGEST_RATE_LIMIT_PER_MIN = int(os.environ.get("RATE_LIMIT_INGEST_PER_MIN", "20"))
AUTH_FAIL_LIMIT_PER_MIN = int(os.environ.get("RATE_LIMIT_AUTH_FAIL_PER_MIN", "5"))
WRITE_RATE_LIMIT_PER_MIN = int(os.environ.get("RATE_LIMIT_WRITE_PER_MIN", "60"))
READ_RATE_LIMIT_PER_MIN = int(os.environ.get("RATE_LIMIT_READ_PER_MIN", "180"))
_MAX_TRACKED_IPS = 2048

_rate_lock = threading.Lock()
_rate_buckets: Dict[Tuple[str, str], Deque[float]] = defaultdict(deque)

app = Flask(__name__, static_folder=FRONTEND_DIR)
app.config["MAX_CONTENT_LENGTH"] = MAX_REQUEST_BYTES
app.config["JSON_SORT_KEYS"] = False

sim_service = SimulationService()


# ---------------- SECURITY HELPERS ----------------
def _get_allowed_origins() -> Set[str]:
    raw = app.config.get("ALLOWED_ORIGINS")
    if raw is None:
        raw = os.environ.get("ALLOWED_ORIGINS", "")
    return {item.strip().rstrip("/") for item in str(raw).split(",") if item.strip()}


def _get_client_ip() -> str:
    # On Vercel, X-Forwarded-For contains the client IP first.
    forwarded = request.headers.get("X-Forwarded-For", "").strip()
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return (request.remote_addr or "unknown")[:64]


def _rate_limiting_active() -> bool:
    if app.config.get("TESTING") and not app.config.get("ENABLE_RATE_LIMIT_IN_TESTS"):
        return False
    return True


def _check_rate_limit(bucket_name: str, limit: int, window_seconds: float = 60.0) -> bool:
    """Returns True if allowed, False if rate limit exceeded."""
    if not _rate_limiting_active() or limit <= 0:
        return True
    now = time.monotonic()
    key = (bucket_name, _get_client_ip())
    cutoff = now - window_seconds

    with _rate_lock:
        # Prevent unbounded memory growth from spoofed/sprayed IPs
        if len(_rate_buckets) > _MAX_TRACKED_IPS:
            stale_keys = [k for k, dq in _rate_buckets.items() if not dq or dq[-1] < cutoff]
            for k in stale_keys:
                _rate_buckets.pop(k, None)
            if len(_rate_buckets) > _MAX_TRACKED_IPS:
                _rate_buckets.clear()

        dq = _rate_buckets[key]
        while dq and dq[0] < cutoff:
            dq.popleft()
        if len(dq) >= limit:
            return False
        dq.append(now)
        return True


def _record_auth_failure() -> bool:
    """Records a failed API key attempt; returns False if IP should be throttled."""
    return _check_rate_limit("auth_fail", AUTH_FAIL_LIMIT_PER_MIN)


def _is_auth_locked() -> bool:
    if not _rate_limiting_active():
        return False
    now = time.monotonic()
    cutoff = now - 60.0
    key = ("auth_fail", _get_client_ip())
    with _rate_lock:
        dq = _rate_buckets.get(key)
        if not dq:
            return False
        while dq and dq[0] < cutoff:
            dq.popleft()
        return len(dq) >= AUTH_FAIL_LIMIT_PER_MIN


def _is_allowed_origin(origin: str) -> bool:
    if not origin:
        return True
    normalized = origin.strip().rstrip("/")
    if normalized in _get_allowed_origins():
        return True
    # Allow same-origin requests matching request.host
    try:
        parsed = urlparse(normalized)
        return bool(parsed.netloc) and parsed.netloc.lower() == request.host.lower()
    except Exception:
        return False


def _reject_cross_origin_csrf() -> Optional[Tuple[Any, int]]:
    """Blocks cross-site browser POSTs to public dashboard control endpoints."""
    origin = request.headers.get("Origin", "").strip()
    if origin and not _is_allowed_origin(origin):
        return jsonify({"success": False, "error": "Cross-origin request denied"}), 403
    return None


def _sanitize_timestamp_param(val: Optional[str], field_name: str) -> Optional[str]:
    if not val:
        return None
    cleaned = val.strip()
    if not SAFE_TS_REGEX.match(cleaned):
        raise ValueError(f"Invalid '{field_name}' timestamp format")
    return cleaned


@app.after_request
def _apply_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    response.headers["Content-Security-Policy"] = CSP_POLICY

    if request.is_secure or request.headers.get("X-Forwarded-Proto", "").lower() == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store, max-age=0"

    # Explicit opt-in CORS only when ALLOWED_ORIGINS is configured (no wildcard *)
    origin = request.headers.get("Origin", "").strip().rstrip("/")
    if origin and origin in _get_allowed_origins():
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Vary"] = "Origin"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-API-Key"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"

    return response


@app.errorhandler(400)
def _handle_400(_err):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Bad request"}), 400
    return "Bad request", 400


@app.errorhandler(404)
def _handle_404(_err):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Not found"}), 404
    return "Not found", 404


@app.errorhandler(405)
def _handle_405(_err):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Method not allowed"}), 405
    return "Method not allowed", 405


@app.errorhandler(413)
def _handle_413(_err):
    return jsonify({"error": "Payload too large"}), 413


@app.errorhandler(429)
def _handle_429(_err):
    return jsonify({"error": "Too many requests"}), 429


@app.errorhandler(500)
def _handle_500(_err):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Internal server error"}), 500
    return "Internal server error", 500


# ---------------- HELPERS ----------------
def _get_active_db_path() -> str:
    return app.config.get("DB_PATH", DEFAULT_DB_PATH)


def _get_sim_service() -> SimulationService:
    db_path = _get_active_db_path()
    if os.path.abspath(sim_service.db_path) != os.path.abspath(db_path):
        return SimulationService(db_path=db_path)
    return sim_service


def _get_connection_status() -> Dict[str, Any]:
    """Determines ESP32 online/stale status from the most recent ingested DB reading."""
    latest = get_latest_real_reading(db_path=_get_active_db_path())
    if not latest:
        return {
            "connected": False,
            "is_stale": True,
            "port": DEFAULT_PORT_LABEL,
            "last_seen": None,
            "relay_state": 0,
            "latest_reading": None,
        }

    last_seen_str = latest.get("pc_timestamp")
    last_dt = parse_local_iso(last_seen_str)
    stale_timeout = float(app.config.get("STALE_TIMEOUT_SECONDS", DEFAULT_STALE_TIMEOUT_SECONDS))
    is_stale = True
    if last_dt is not None:
        elapsed = (now_local() - last_dt).total_seconds()
        is_stale = elapsed > stale_timeout

    return {
        "connected": not is_stale,
        "is_stale": is_stale,
        "port": DEFAULT_PORT_LABEL,
        "last_seen": last_seen_str,
        "relay_state": int(latest.get("relay_state", 0)),
        "latest_reading": latest,
    }


def _get_live_power_watts(status: Dict[str, Any]) -> float:
    if not status["connected"] or not status.get("latest_reading"):
        return 0.0
    try:
        return float(status["latest_reading"].get("power", 0.0))
    except (ValueError, TypeError):
        return 0.0


def _extract_api_key() -> str:
    key = request.headers.get("X-API-Key", "").strip()
    if key:
        return key
    auth = request.headers.get("Authorization", "").strip()
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return ""


def _require_ingest_auth() -> Optional[Tuple[Any, int]]:
    expected = (app.config.get("INGEST_API_KEY") or os.environ.get("INGEST_API_KEY") or "").strip()
    if not expected:
        return jsonify({
            "success": False,
            "error": "INGEST_API_KEY is not configured on the server",
        }), 503

    if _is_auth_locked():
        return jsonify({
            "success": False,
            "error": "Too many failed authentication attempts. Try again later.",
        }), 429

    provided = _extract_api_key()
    if not provided or not hmac.compare_digest(provided, expected):
        if not _record_auth_failure():
            return jsonify({
                "success": False,
                "error": "Too many failed authentication attempts. Try again later.",
            }), 429
        return jsonify({
            "success": False,
            "error": "Invalid or missing API key",
        }), 401
    return None


def _parse_finite_float(
    data: Dict[str, Any],
    keys: Tuple[str, ...],
    default: Optional[float],
    min_val: float,
    max_val: float,
    label: str,
) -> float:
    raw = None
    for k in keys:
        if k in data and data[k] is not None:
            raw = data[k]
            break
    if raw is None:
        if default is not None:
            return default
        raise ValueError(f"Missing required field '{label}'")
    try:
        val = float(raw)
    except (ValueError, TypeError):
        raise ValueError(f"Field '{label}' must be a valid number")
    if not math.isfinite(val) or val < min_val or val > max_val:
        raise ValueError(f"Field '{label}' must be between {min_val} and {max_val}")
    return val


def _validate_ingest_payload(data: Any) -> Dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")

    v = _parse_finite_float(data, ("v", "voltage"), None, 0.0, 500.0, "voltage")
    i = _parse_finite_float(data, ("i", "current"), None, 0.0, 100.0, "current")
    p = _parse_finite_float(data, ("p", "power"), None, 0.0, 100000.0, "power")

    e_off = _parse_finite_float(data, ("e_off", "energy_offpeak"), 0.0, 0.0, 1e9, "energy_offpeak")
    e_nor = _parse_finite_float(data, ("e_nor", "energy_normal"), 0.0, 0.0, 1e9, "energy_normal")
    e_pk = _parse_finite_float(data, ("e_pk", "energy_peak"), 0.0, 0.0, 1e9, "energy_peak")
    e_tot_default = e_off + e_nor + e_pk
    e_tot = _parse_finite_float(data, ("e_tot", "energy_total"), e_tot_default, 0.0, 1e9, "energy_total")

    now = now_local()
    default_period, default_rate = get_sim_tariff(now.hour, now.minute)

    # Strict allowlist to prevent stored XSS via dashboard badge class/text
    raw_tariff = data.get("tariff") if "tariff" in data else data.get("tariff_period")
    tariff = str(raw_tariff).strip().lower() if raw_tariff is not None else default_period
    if tariff not in ALLOWED_TARIFFS:
        tariff = default_period

    rate = _parse_finite_float(data, ("rate", "tariff_rate"), default_rate, 0.0, 1000.0, "tariff_rate")
    bill_default = (e_off * 4.0) + (e_nor * 6.0) + (e_pk * 9.0)
    bill = _parse_finite_float(data, ("bill",), bill_default, 0.0, 1e9, "bill")

    raw_relay = data.get("relay") if "relay" in data else data.get("relay_state", 0)
    try:
        relay = 1 if int(raw_relay) else 0
    except (ValueError, TypeError):
        relay = 0

    # Sanitize RTC timestamp string strictly
    raw_ts = data.get("ts") if "ts" in data else data.get("rtc_timestamp")
    rtc_ts = now.isoformat()
    if raw_ts is not None:
        candidate = str(raw_ts).strip()
        if SAFE_TS_REGEX.match(candidate):
            rtc_ts = candidate

    rtc_ok = bool(data.get("rtc_ok") if "rtc_ok" in data else data.get("rtc_valid", True))
    valid = bool(data.get("valid") if "valid" in data else data.get("data_valid", True))

    return {
        "ts": rtc_ts,
        "v": round(v, 2),
        "i": round(i, 3),
        "p": round(p, 2),
        "e_tot": round(e_tot, 6),
        "e_off": round(e_off, 6),
        "e_nor": round(e_nor, 6),
        "e_pk": round(e_pk, 6),
        "tariff": tariff,
        "rate": round(rate, 2),
        "bill": round(bill, 4),
        "relay": relay,
        "rtc_ok": rtc_ok,
        "valid": valid,
    }


# ---------------- STATIC FRONTEND ROUTES (LOCAL DEV) ----------------
@app.route("/")
def index():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/<path:path>")
def static_proxy(path):
    if path.startswith("api/"):
        return jsonify({"error": "Not found"}), 404
    return send_from_directory(FRONTEND_DIR, path)


# ---------------- HEALTH & SYSTEM STATUS ----------------
@app.route("/api/health", methods=["GET"])
def get_health():
    if not _check_rate_limit("read", READ_RATE_LIMIT_PER_MIN):
        return jsonify({"error": "Too many requests"}), 429

    health = check_db_health(db_path=_get_active_db_path())
    payload = {
        "status": "ok" if health.get("ok") else "error",
        "database": health.get("backend", get_backend_name(_get_active_db_path())),
        "ingest_key_configured": bool(
            (app.config.get("INGEST_API_KEY") or os.environ.get("INGEST_API_KEY") or "").strip()
        ),
    }
    if not health.get("ok"):
        payload["error"] = "Database connection check failed"
        return jsonify(payload), 503
    return jsonify(payload), 200


@app.route("/api/status", methods=["GET"])
def get_system_status():
    if not _check_rate_limit("read", READ_RATE_LIMIT_PER_MIN):
        return jsonify({"error": "Too many requests"}), 429

    status = _get_connection_status()
    return jsonify({
        "status": "ok",
        "esp32_connected": status["connected"],
        "is_stale": status["is_stale"],
        "port": status["port"],
        "last_seen": status["last_seen"],
        "relay_state": status["relay_state"],
    })


# ---------------- API ROUTES: ESP32 CLOUD INGEST ----------------
@app.route("/api/meter/ingest", methods=["POST"])
def post_meter_ingest():
    if not _check_rate_limit("ingest", INGEST_RATE_LIMIT_PER_MIN):
        return jsonify({"success": False, "error": "Rate limit exceeded"}), 429

    auth_error = _require_ingest_auth()
    if auth_error is not None:
        return auth_error

    raw = request.get_json(silent=True)
    if raw is None:
        return jsonify({"success": False, "error": "Invalid or empty JSON payload"}), 400

    try:
        reading = _validate_ingest_payload(raw)
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400

    min_interval = float(
        app.config.get("INGEST_MIN_INTERVAL_SECONDS", DEFAULT_INGEST_MIN_INTERVAL_SECONDS)
    )
    stored = insert_real_reading(
        reading,
        db_path=_get_active_db_path(),
        min_interval_seconds=min_interval,
    )

    return jsonify({
        "success": True,
        "stored": stored,
        "server_time": now_local().isoformat(),
        "next_upload_seconds": DEFAULT_UPLOAD_INTERVAL_SECONDS,
    }), (201 if stored else 200)


# ---------------- API ROUTES: REAL METER ----------------
@app.route("/api/meter/live", methods=["GET"])
def get_meter_live():
    if not _check_rate_limit("read", READ_RATE_LIMIT_PER_MIN):
        return jsonify({"error": "Too many requests"}), 429

    status = _get_connection_status()
    return jsonify({
        "live": status["connected"],
        "connected": status["connected"],
        "data": status["latest_reading"],
    })


@app.route("/api/meter/history", methods=["GET"])
def get_meter_history():
    if not _check_rate_limit("read", READ_RATE_LIMIT_PER_MIN):
        return jsonify({"error": "Too many requests"}), 429

    try:
        limit = int(request.args.get("limit", 100))
        limit = max(1, min(limit, 1000))
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid 'limit' parameter, must be an integer"}), 400

    try:
        start_ts = _sanitize_timestamp_param(request.args.get("start"), "start")
        end_ts = _sanitize_timestamp_param(request.args.get("end"), "end")
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    records = get_real_history(
        limit=limit,
        start_ts=start_ts,
        end_ts=end_ts,
        db_path=_get_active_db_path(),
    )
    return jsonify({
        "count": len(records),
        "records": records,
    })


@app.route("/api/meter/daily", methods=["GET"])
def get_meter_daily():
    if not _check_rate_limit("read", READ_RATE_LIMIT_PER_MIN):
        return jsonify({"error": "Too many requests"}), 429

    summaries = get_daily_energy_summary(db_path=_get_active_db_path())
    return jsonify({
        "count": len(summaries),
        "days": summaries,
    })


@app.route("/api/meter/tariff-summary", methods=["GET"])
def get_meter_tariff_summary():
    if not _check_rate_limit("read", READ_RATE_LIMIT_PER_MIN):
        return jsonify({"error": "Too many requests"}), 429

    summary = get_tariff_energy_summary(db_path=_get_active_db_path())
    return jsonify(summary)


@app.route("/api/meter/synctime", methods=["POST"])
def post_synctime():
    csrf_err = _reject_cross_origin_csrf()
    if csrf_err is not None:
        return csrf_err
    if not _check_rate_limit("write", WRITE_RATE_LIMIT_PER_MIN):
        return jsonify({"error": "Too many requests"}), 429

    return jsonify({
        "success": True,
        "mode": "ntp",
        "message": "Time sync is handled automatically by the ESP32 via NTP over Wi-Fi.",
        "synced_at": now_local().isoformat(),
    }), 200


# ---------------- API ROUTES: SIMULATION (ISOLATED & PERSISTED) ----------------
@app.route("/api/simulation", methods=["GET"])
def get_simulation():
    if not _check_rate_limit("read", READ_RATE_LIMIT_PER_MIN):
        return jsonify({"error": "Too many requests"}), 429

    status = _get_connection_status()
    live_power = _get_live_power_watts(status)
    return jsonify(_get_sim_service().sync_and_get_state(current_live_power=live_power))


@app.route("/api/simulation/control", methods=["POST"])
def post_sim_control():
    csrf_err = _reject_cross_origin_csrf()
    if csrf_err is not None:
        return csrf_err
    if not _check_rate_limit("write", WRITE_RATE_LIMIT_PER_MIN):
        return jsonify({"error": "Too many requests"}), 429

    data = request.get_json(silent=True) or {}
    enabled = bool(data.get("enabled", False))
    use_live = bool(data.get("use_live", True))
    try:
        watts = float(data.get("watts", 100.0))
        if not math.isfinite(watts) or watts < 0.0 or watts > 100000.0:
            return jsonify({"success": False, "error": "'watts' must be between 0 and 100000"}), 400
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "'watts' must be a valid number"}), 400

    status = _get_connection_status()
    live_power = _get_live_power_watts(status)
    state = _get_sim_service().update_controls_persisted(
        enabled=enabled,
        use_live_power=use_live,
        manual_watts=watts,
        current_live_power=live_power,
    )
    return jsonify({"success": True, "state": state})


@app.route("/api/simulation/time", methods=["POST"])
def post_sim_time():
    csrf_err = _reject_cross_origin_csrf()
    if csrf_err is not None:
        return csrf_err
    if not _check_rate_limit("write", WRITE_RATE_LIMIT_PER_MIN):
        return jsonify({"error": "Too many requests"}), 429

    data = request.get_json(silent=True) or {}
    try:
        hour = int(data.get("hour", 0))
        minute = int(data.get("minute", 0))
        second = int(data.get("second", 0))
        if not (0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second <= 59):
            return jsonify({"success": False, "error": "Time values out of valid range (0-23 hr, 0-59 min/sec)"}), 400
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "Time parameters must be valid integers"}), 400

    status = _get_connection_status()
    live_power = _get_live_power_watts(status)
    state = _get_sim_service().update_time_persisted(
        hour=hour,
        minute=minute,
        second=second,
        current_live_power=live_power,
    )
    return jsonify({"success": True, "state": state})


@app.route("/api/simulation/reset", methods=["POST"])
def post_sim_reset():
    csrf_err = _reject_cross_origin_csrf()
    if csrf_err is not None:
        return csrf_err
    if not _check_rate_limit("write", WRITE_RATE_LIMIT_PER_MIN):
        return jsonify({"error": "Too many requests"}), 429

    status = _get_connection_status()
    live_power = _get_live_power_watts(status)
    state = _get_sim_service().reset_persisted(current_live_power=live_power)
    return jsonify({"success": True, "state": state})


def main():
    port = int(os.environ.get("PORT", 5000))
    db_mode = get_backend_name(_get_active_db_path())
    print(f"[*] Starting Time-of-Use Smart Energy Meter Cloud Server ({db_mode}) on http://127.0.0.1:{port}")
    app.run(host="127.0.0.1", port=port, debug=False, threaded=True)


if __name__ == "__main__":
    main()
