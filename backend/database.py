import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterator, List, Optional, Tuple
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None  # type: ignore

try:
    import psycopg2
    import psycopg2.extras
except ImportError:  # pragma: no cover
    psycopg2 = None  # type: ignore

DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "meter_data.db")
DEFAULT_TIMEZONE_NAME = os.environ.get("APP_TIMEZONE", "Asia/Kolkata")
IST_FALLBACK = timezone(timedelta(hours=5, minutes=30))

_schema_lock = threading.Lock()
_pg_schema_initialized_for: Optional[str] = None
_sqlite_schema_initialized_paths: set = set()

# Local logging interval cache (used only in SQLite fallback mode when min_interval > 0)
_last_logged_time: Optional[datetime] = None


def get_app_tz():
    """Returns the configured application timezone (defaults to IST / Asia/Kolkata)."""
    if ZoneInfo is not None:
        try:
            return ZoneInfo(DEFAULT_TIMEZONE_NAME)
        except Exception:
            pass
    return IST_FALLBACK


def now_local() -> datetime:
    """Returns current timestamp as a naive datetime in the app's local timezone (IST)."""
    return datetime.now(get_app_tz()).replace(tzinfo=None)


def parse_local_iso(ts: Optional[str]) -> Optional[datetime]:
    """Parses an ISO timestamp string into a naive local datetime for elapsed-time math."""
    if not ts:
        return None
    try:
        raw = str(ts).strip()
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is not None:
            dt = dt.astimezone(get_app_tz()).replace(tzinfo=None)
        return dt
    except (ValueError, TypeError):
        return None


def get_database_url() -> Optional[str]:
    """
    Returns the normalized PostgreSQL connection URL from environment variables
    (DATABASE_URL or POSTGRES_URL), or None when running in local SQLite mode.
    """
    url = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL") or ""
    url = url.strip()
    if not url:
        return None

    # psycopg2 expects postgresql:// rather than postgres://
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]

    # Ensure sslmode=require for Neon / remote Postgres unless explicitly specified
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if host not in ("localhost", "127.0.0.1", "::1"):
        query = dict(parse_qsl(parsed.query, keep_blank_values=True))
        if "sslmode" not in query:
            query["sslmode"] = "require"
            parsed = parsed._replace(query=urlencode(query))
            url = urlunparse(parsed)

    return url


def is_postgres_mode(db_path: Optional[str] = None) -> bool:
    """
    Returns True if queries should target PostgreSQL (Neon), False for SQLite.
    When an explicit sqlite db_path (different from default) is passed by tests
    or migration tools, SQLite is always used.
    """
    if db_path is not None and os.path.abspath(db_path) != os.path.abspath(DEFAULT_DB_PATH):
        return False
    return get_database_url() is not None


def get_backend_name(db_path: Optional[str] = None) -> str:
    return "postgres" if is_postgres_mode(db_path) else "sqlite"


def get_db_connection(db_path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Opens a SQLite connection (used for local dev, unit tests, and backups)."""
    conn = sqlite3.connect(db_path, timeout=10.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
    except Exception:
        pass
    return conn


@contextmanager
def _pg_connection(db_url: Optional[str] = None) -> Iterator[Any]:
    if psycopg2 is None:
        raise RuntimeError(
            "psycopg2-binary is required for PostgreSQL mode. Install it from requirements.txt."
        )
    url = db_url or get_database_url()
    if not url:
        raise RuntimeError("DATABASE_URL / POSTGRES_URL is not configured.")
    conn = psycopg2.connect(url, connect_timeout=10)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _init_sqlite_schema(db_path: str) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS real_meter_readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pc_timestamp TEXT NOT NULL,
                rtc_timestamp TEXT,
                voltage REAL NOT NULL,
                current REAL NOT NULL,
                power REAL NOT NULL,
                energy_total REAL NOT NULL,
                energy_offpeak REAL NOT NULL,
                energy_normal REAL NOT NULL,
                energy_peak REAL NOT NULL,
                tariff_period TEXT NOT NULL,
                tariff_rate REAL NOT NULL,
                bill REAL NOT NULL,
                relay_state INTEGER NOT NULL,
                rtc_valid INTEGER NOT NULL DEFAULT 1,
                data_valid INTEGER NOT NULL DEFAULT 1
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_real_readings_ts
            ON real_meter_readings(pc_timestamp)
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS simulation_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pc_timestamp TEXT NOT NULL,
                sim_timestamp TEXT NOT NULL,
                load_power REAL NOT NULL,
                energy_total REAL NOT NULL,
                cost_total REAL NOT NULL,
                energy_offpeak REAL NOT NULL,
                energy_normal REAL NOT NULL,
                energy_peak REAL NOT NULL,
                tariff_period TEXT NOT NULL,
                tariff_rate REAL NOT NULL
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_sim_records_ts
            ON simulation_records(pc_timestamp)
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS simulation_state (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                enabled INTEGER NOT NULL DEFAULT 0,
                sim_hour INTEGER NOT NULL DEFAULT 23,
                sim_minute INTEGER NOT NULL DEFAULT 0,
                sim_second INTEGER NOT NULL DEFAULT 0,
                use_live_power INTEGER NOT NULL DEFAULT 1,
                manual_load_watts REAL NOT NULL DEFAULT 100.0,
                energy_offpeak REAL NOT NULL DEFAULT 0.0,
                energy_normal REAL NOT NULL DEFAULT 0.0,
                energy_peak REAL NOT NULL DEFAULT 0.0,
                energy_total REAL NOT NULL DEFAULT 0.0,
                cost_total REAL NOT NULL DEFAULT 0.0,
                last_step_time TEXT NOT NULL
            )
        """)

        cursor.execute(
            """
            INSERT OR IGNORE INTO simulation_state (
                id, enabled, sim_hour, sim_minute, sim_second,
                use_live_power, manual_load_watts,
                energy_offpeak, energy_normal, energy_peak, energy_total,
                cost_total, last_step_time
            ) VALUES (1, 0, 23, 0, 0, 1, 100.0, 0.0, 0.0, 0.0, 0.0, 0.0, ?)
            """,
            (now_local().isoformat(),),
        )
        conn.commit()


def _init_pg_schema(db_url: str) -> None:
    with _pg_connection(db_url) as conn:
        with conn.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS real_meter_readings (
                    id SERIAL PRIMARY KEY,
                    pc_timestamp TEXT NOT NULL,
                    rtc_timestamp TEXT,
                    voltage DOUBLE PRECISION NOT NULL,
                    current DOUBLE PRECISION NOT NULL,
                    power DOUBLE PRECISION NOT NULL,
                    energy_total DOUBLE PRECISION NOT NULL,
                    energy_offpeak DOUBLE PRECISION NOT NULL,
                    energy_normal DOUBLE PRECISION NOT NULL,
                    energy_peak DOUBLE PRECISION NOT NULL,
                    tariff_period TEXT NOT NULL,
                    tariff_rate DOUBLE PRECISION NOT NULL,
                    bill DOUBLE PRECISION NOT NULL,
                    relay_state INTEGER NOT NULL,
                    rtc_valid INTEGER NOT NULL DEFAULT 1,
                    data_valid INTEGER NOT NULL DEFAULT 1
                )
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_real_readings_ts
                ON real_meter_readings(pc_timestamp)
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS simulation_records (
                    id SERIAL PRIMARY KEY,
                    pc_timestamp TEXT NOT NULL,
                    sim_timestamp TEXT NOT NULL,
                    load_power DOUBLE PRECISION NOT NULL,
                    energy_total DOUBLE PRECISION NOT NULL,
                    cost_total DOUBLE PRECISION NOT NULL,
                    energy_offpeak DOUBLE PRECISION NOT NULL,
                    energy_normal DOUBLE PRECISION NOT NULL,
                    energy_peak DOUBLE PRECISION NOT NULL,
                    tariff_period TEXT NOT NULL,
                    tariff_rate DOUBLE PRECISION NOT NULL
                )
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_sim_records_ts
                ON simulation_records(pc_timestamp)
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS simulation_state (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    enabled INTEGER NOT NULL DEFAULT 0,
                    sim_hour INTEGER NOT NULL DEFAULT 23,
                    sim_minute INTEGER NOT NULL DEFAULT 0,
                    sim_second INTEGER NOT NULL DEFAULT 0,
                    use_live_power INTEGER NOT NULL DEFAULT 1,
                    manual_load_watts DOUBLE PRECISION NOT NULL DEFAULT 100.0,
                    energy_offpeak DOUBLE PRECISION NOT NULL DEFAULT 0.0,
                    energy_normal DOUBLE PRECISION NOT NULL DEFAULT 0.0,
                    energy_peak DOUBLE PRECISION NOT NULL DEFAULT 0.0,
                    energy_total DOUBLE PRECISION NOT NULL DEFAULT 0.0,
                    cost_total DOUBLE PRECISION NOT NULL DEFAULT 0.0,
                    last_step_time TEXT NOT NULL
                )
            """)

            cursor.execute(
                """
                INSERT INTO simulation_state (
                    id, enabled, sim_hour, sim_minute, sim_second,
                    use_live_power, manual_load_watts,
                    energy_offpeak, energy_normal, energy_peak, energy_total,
                    cost_total, last_step_time
                ) VALUES (1, 0, 23, 0, 0, 1, 100.0, 0.0, 0.0, 0.0, 0.0, 0.0, %s)
                ON CONFLICT (id) DO NOTHING
                """,
                (now_local().isoformat(),),
            )


def init_db(db_path: str = DEFAULT_DB_PATH, force: bool = False) -> None:
    """Initializes schema on the active database (PostgreSQL on Vercel, SQLite locally)."""
    global _pg_schema_initialized_for

    if is_postgres_mode(db_path):
        db_url = get_database_url()
        assert db_url is not None
        with _schema_lock:
            if not force and _pg_schema_initialized_for == db_url:
                return
            _init_pg_schema(db_url)
            _pg_schema_initialized_for = db_url
    else:
        abs_path = os.path.abspath(db_path)
        with _schema_lock:
            if not force and abs_path in _sqlite_schema_initialized_paths and os.path.exists(abs_path):
                return
            _init_sqlite_schema(abs_path)
            _sqlite_schema_initialized_paths.add(abs_path)


def _normalize_reading_values(reading: Dict[str, Any], server_ts: str) -> Tuple[Any, ...]:
    """Accepts both compact ESP32 keys (v, i, p, e_tot...) and full DB column names."""
    rtc_ts = reading.get("ts") if "ts" in reading else reading.get("rtc_timestamp")
    voltage = reading.get("v") if "v" in reading else reading.get("voltage", 0.0)
    current = reading.get("i") if "i" in reading else reading.get("current", 0.0)
    power = reading.get("p") if "p" in reading else reading.get("power", 0.0)
    e_tot = reading.get("e_tot") if "e_tot" in reading else reading.get("energy_total", 0.0)
    e_off = reading.get("e_off") if "e_off" in reading else reading.get("energy_offpeak", 0.0)
    e_nor = reading.get("e_nor") if "e_nor" in reading else reading.get("energy_normal", 0.0)
    e_pk = reading.get("e_pk") if "e_pk" in reading else reading.get("energy_peak", 0.0)
    tariff = reading.get("tariff") if "tariff" in reading else reading.get("tariff_period", "offpeak")
    rate = reading.get("rate") if "rate" in reading else reading.get("tariff_rate", 4.0)
    bill = reading.get("bill", 0.0)
    relay = reading.get("relay") if "relay" in reading else reading.get("relay_state", 0)
    rtc_ok = reading.get("rtc_ok") if "rtc_ok" in reading else reading.get("rtc_valid", True)
    valid = reading.get("valid") if "valid" in reading else reading.get("data_valid", True)

    return (
        server_ts,
        str(rtc_ts) if rtc_ts is not None else None,
        float(voltage),
        float(current),
        float(power),
        float(e_tot),
        float(e_off),
        float(e_nor),
        float(e_pk),
        str(tariff).lower(),
        float(rate),
        float(bill),
        1 if int(relay) else 0,
        1 if bool(rtc_ok) else 0,
        1 if bool(valid) else 0,
    )


def _enrich_reading_row(row: Dict[str, Any]) -> Dict[str, Any]:
    """Ensures dashboard-friendly tariff_code is present alongside standard DB columns."""
    out = dict(row)
    period = str(out.get("tariff_period") or "offpeak").lower()
    if "peak" in period and "off" not in period:
        out["tariff_code"] = "PP"
    elif "normal" in period:
        out["tariff_code"] = "NP"
    else:
        out["tariff_code"] = "OP"
    return out


def insert_real_reading(
    reading: Dict[str, Any],
    db_path: str = DEFAULT_DB_PATH,
    force: bool = False,
    min_interval_seconds: Optional[float] = None,
) -> bool:
    """
    Inserts a real meter reading into the active database.
    By default enforces a ~2.8s deduplication interval in SQLite mode (preserving legacy behavior).
    In cloud ingest mode, callers can pass min_interval_seconds (e.g. 2.0 or 0.0).
    """
    global _last_logged_time
    init_db(db_path)
    now = now_local()
    now_str = now.isoformat()
    values = _normalize_reading_values(reading, now_str)

    if is_postgres_mode(db_path):
        interval = 0.0 if (force or min_interval_seconds is None) else float(min_interval_seconds)
        with _pg_connection() as conn:
            with conn.cursor() as cursor:
                if interval > 0.0:
                    cursor.execute(
                        "SELECT pc_timestamp FROM real_meter_readings ORDER BY id DESC LIMIT 1"
                    )
                    prev = cursor.fetchone()
                    if prev:
                        prev_dt = parse_local_iso(prev[0])
                        if prev_dt is not None and (now - prev_dt).total_seconds() < interval:
                            return False

                cursor.execute(
                    """
                    INSERT INTO real_meter_readings (
                        pc_timestamp, rtc_timestamp, voltage, current, power,
                        energy_total, energy_offpeak, energy_normal, energy_peak,
                        tariff_period, tariff_rate, bill, relay_state, rtc_valid, data_valid
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    values,
                )
        return True

    # SQLite mode
    if min_interval_seconds is not None:
        interval = 0.0 if force else float(min_interval_seconds)
        if interval > 0.0:
            latest = get_latest_real_reading(db_path=db_path)
            if latest:
                prev_dt = parse_local_iso(latest.get("pc_timestamp"))
                if prev_dt is not None and (now - prev_dt).total_seconds() < interval:
                    return False
    elif not force and os.path.abspath(db_path) == os.path.abspath(DEFAULT_DB_PATH) and _last_logged_time is not None:
        if (now - _last_logged_time).total_seconds() < 2.8:
            return False

    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO real_meter_readings (
                pc_timestamp, rtc_timestamp, voltage, current, power,
                energy_total, energy_offpeak, energy_normal, energy_peak,
                tariff_period, tariff_rate, bill, relay_state, rtc_valid, data_valid
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            values,
        )
        conn.commit()
        if os.path.abspath(db_path) == os.path.abspath(DEFAULT_DB_PATH):
            _last_logged_time = now
        return True


def get_latest_real_reading(db_path: str = DEFAULT_DB_PATH) -> Optional[Dict[str, Any]]:
    init_db(db_path)

    if is_postgres_mode(db_path):
        with _pg_connection() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                cursor.execute("SELECT * FROM real_meter_readings ORDER BY id DESC LIMIT 1")
                row = cursor.fetchone()
                return _enrich_reading_row(row) if row else None

    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM real_meter_readings ORDER BY id DESC LIMIT 1")
        row = cursor.fetchone()
        return _enrich_reading_row(dict(row)) if row else None


def get_real_history(
    limit: int = 100,
    start_ts: Optional[str] = None,
    end_ts: Optional[str] = None,
    db_path: str = DEFAULT_DB_PATH,
) -> List[Dict[str, Any]]:
    init_db(db_path)
    safe_limit = max(1, min(int(limit), 1000))

    if is_postgres_mode(db_path):
        query = "SELECT * FROM real_meter_readings WHERE 1=1"
        params: List[Any] = []
        if start_ts:
            query += " AND pc_timestamp >= %s"
            params.append(start_ts)
        if end_ts:
            query += " AND pc_timestamp <= %s"
            params.append(end_ts)
        query += " ORDER BY id DESC LIMIT %s"
        params.append(safe_limit)

        with _pg_connection() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                cursor.execute(query, params)
                rows = cursor.fetchall()
                return [_enrich_reading_row(r) for r in reversed(rows)]

    query = "SELECT * FROM real_meter_readings WHERE 1=1"
    params_sq: List[Any] = []
    if start_ts:
        query += " AND pc_timestamp >= ?"
        params_sq.append(start_ts)
    if end_ts:
        query += " AND pc_timestamp <= ?"
        params_sq.append(end_ts)
    query += " ORDER BY id DESC LIMIT ?"
    params_sq.append(safe_limit)

    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(query, params_sq)
        rows = cursor.fetchall()
        return [_enrich_reading_row(dict(r)) for r in reversed(rows)]


def get_daily_energy_summary(db_path: str = DEFAULT_DB_PATH) -> List[Dict[str, Any]]:
    """Returns day-by-day aggregated consumption and cost."""
    init_db(db_path)

    if is_postgres_mode(db_path):
        with _pg_connection() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                cursor.execute("""
                    SELECT
                        substr(pc_timestamp, 1, 10) AS log_date,
                        MIN(energy_total) AS e_start,
                        MAX(energy_total) AS e_end,
                        ROUND((MAX(energy_total) - MIN(energy_total))::numeric, 4)::double precision AS net_energy_kwh,
                        ROUND((MAX(energy_offpeak) - MIN(energy_offpeak))::numeric, 4)::double precision AS net_offpeak_kwh,
                        ROUND((MAX(energy_normal) - MIN(energy_normal))::numeric, 4)::double precision AS net_normal_kwh,
                        ROUND((MAX(energy_peak) - MIN(energy_peak))::numeric, 4)::double precision AS net_peak_kwh,
                        ROUND((MAX(bill) - MIN(bill))::numeric, 2)::double precision AS net_cost_inr,
                        COUNT(*) AS reading_count
                    FROM real_meter_readings
                    GROUP BY substr(pc_timestamp, 1, 10)
                    ORDER BY log_date ASC
                """)
                return [dict(r) for r in cursor.fetchall()]

    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT
                substr(pc_timestamp, 1, 10) AS log_date,
                MIN(energy_total) AS e_start,
                MAX(energy_total) AS e_end,
                ROUND(MAX(energy_total) - MIN(energy_total), 4) AS net_energy_kwh,
                ROUND(MAX(energy_offpeak) - MIN(energy_offpeak), 4) AS net_offpeak_kwh,
                ROUND(MAX(energy_normal) - MIN(energy_normal), 4) AS net_normal_kwh,
                ROUND(MAX(energy_peak) - MIN(energy_peak), 4) AS net_peak_kwh,
                ROUND(MAX(bill) - MIN(bill), 2) AS net_cost_inr,
                COUNT(*) AS reading_count
            FROM real_meter_readings
            GROUP BY substr(pc_timestamp, 1, 10)
            ORDER BY log_date ASC
        """)
        return [dict(r) for r in cursor.fetchall()]


def get_tariff_energy_summary(db_path: str = DEFAULT_DB_PATH) -> Dict[str, Any]:
    """Returns cumulative breakdown across ToU tiers from latest reading."""
    latest = get_latest_real_reading(db_path)
    if not latest:
        return {
            "offpeak": {"energy_kwh": 0.0, "rate": 4.0, "cost_inr": 0.0},
            "normal": {"energy_kwh": 0.0, "rate": 6.0, "cost_inr": 0.0},
            "peak": {"energy_kwh": 0.0, "rate": 9.0, "cost_inr": 0.0},
            "total": {"energy_kwh": 0.0, "bill_inr": 0.0},
        }
    e_off = float(latest.get("energy_offpeak", 0.0))
    e_nor = float(latest.get("energy_normal", 0.0))
    e_pk = float(latest.get("energy_peak", 0.0))
    e_tot = float(latest.get("energy_total", 0.0))
    return {
        "offpeak": {"energy_kwh": round(e_off, 4), "rate": 4.0, "cost_inr": round(e_off * 4.0, 2)},
        "normal": {"energy_kwh": round(e_nor, 4), "rate": 6.0, "cost_inr": round(e_nor * 6.0, 2)},
        "peak": {"energy_kwh": round(e_pk, 4), "rate": 9.0, "cost_inr": round(e_pk * 9.0, 2)},
        "total": {"energy_kwh": round(e_tot, 4), "bill_inr": round(float(latest.get("bill", 0.0)), 2)},
    }


def insert_sim_record(sim_data: Dict[str, Any], db_path: str = DEFAULT_DB_PATH) -> None:
    init_db(db_path)
    now_str = now_local().isoformat()
    values = (
        now_str,
        sim_data.get("sim_timestamp", now_str),
        float(sim_data.get("load_power", 0.0)),
        float(sim_data.get("energy_total", 0.0)),
        float(sim_data.get("cost_total", 0.0)),
        float(sim_data.get("energy_offpeak", 0.0)),
        float(sim_data.get("energy_normal", 0.0)),
        float(sim_data.get("energy_peak", 0.0)),
        str(sim_data.get("tariff_period", "offpeak")),
        float(sim_data.get("tariff_rate", 4.0)),
    )

    if is_postgres_mode(db_path):
        with _pg_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO simulation_records (
                        pc_timestamp, sim_timestamp, load_power, energy_total, cost_total,
                        energy_offpeak, energy_normal, energy_peak, tariff_period, tariff_rate
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    values,
                )
        return

    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO simulation_records (
                pc_timestamp, sim_timestamp, load_power, energy_total, cost_total,
                energy_offpeak, energy_normal, energy_peak, tariff_period, tariff_rate
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            values,
        )
        conn.commit()


def get_sim_state_row(db_path: str = DEFAULT_DB_PATH) -> Dict[str, Any]:
    """Reads the persisted single-row simulation state (creates default row if missing)."""
    init_db(db_path)
    default_ts = now_local().isoformat()

    if is_postgres_mode(db_path):
        with _pg_connection() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                cursor.execute("SELECT * FROM simulation_state WHERE id = 1")
                row = cursor.fetchone()
                if row:
                    return dict(row)
                cursor.execute(
                    """
                    INSERT INTO simulation_state (
                        id, enabled, sim_hour, sim_minute, sim_second,
                        use_live_power, manual_load_watts,
                        energy_offpeak, energy_normal, energy_peak, energy_total,
                        cost_total, last_step_time
                    ) VALUES (1, 0, 23, 0, 0, 1, 100.0, 0.0, 0.0, 0.0, 0.0, 0.0, %s)
                    ON CONFLICT (id) DO NOTHING
                    """,
                    (default_ts,),
                )
                cursor.execute("SELECT * FROM simulation_state WHERE id = 1")
                return dict(cursor.fetchone())

    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM simulation_state WHERE id = 1")
        row = cursor.fetchone()
        if row:
            return dict(row)
        cursor.execute(
            """
            INSERT OR IGNORE INTO simulation_state (
                id, enabled, sim_hour, sim_minute, sim_second,
                use_live_power, manual_load_watts,
                energy_offpeak, energy_normal, energy_peak, energy_total,
                cost_total, last_step_time
            ) VALUES (1, 0, 23, 0, 0, 1, 100.0, 0.0, 0.0, 0.0, 0.0, 0.0, ?)
            """,
            (default_ts,),
        )
        conn.commit()
        cursor.execute("SELECT * FROM simulation_state WHERE id = 1")
        return dict(cursor.fetchone())


def save_sim_state_row(state: Dict[str, Any], db_path: str = DEFAULT_DB_PATH) -> None:
    """Persists the single-row simulation state to the active database."""
    init_db(db_path)
    params = (
        1 if state.get("enabled") else 0,
        int(state.get("sim_hour", 23)),
        int(state.get("sim_minute", 0)),
        int(state.get("sim_second", 0)),
        1 if state.get("use_live_power", True) else 0,
        float(state.get("manual_load_watts", 100.0)),
        float(state.get("energy_offpeak", 0.0)),
        float(state.get("energy_normal", 0.0)),
        float(state.get("energy_peak", 0.0)),
        float(state.get("energy_total", 0.0)),
        float(state.get("cost_total", 0.0)),
        str(state.get("last_step_time") or now_local().isoformat()),
    )

    if is_postgres_mode(db_path):
        with _pg_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO simulation_state (
                        id, enabled, sim_hour, sim_minute, sim_second,
                        use_live_power, manual_load_watts,
                        energy_offpeak, energy_normal, energy_peak, energy_total,
                        cost_total, last_step_time
                    ) VALUES (1, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        enabled = EXCLUDED.enabled,
                        sim_hour = EXCLUDED.sim_hour,
                        sim_minute = EXCLUDED.sim_minute,
                        sim_second = EXCLUDED.sim_second,
                        use_live_power = EXCLUDED.use_live_power,
                        manual_load_watts = EXCLUDED.manual_load_watts,
                        energy_offpeak = EXCLUDED.energy_offpeak,
                        energy_normal = EXCLUDED.energy_normal,
                        energy_peak = EXCLUDED.energy_peak,
                        energy_total = EXCLUDED.energy_total,
                        cost_total = EXCLUDED.cost_total,
                        last_step_time = EXCLUDED.last_step_time
                    """,
                    params,
                )
        return

    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO simulation_state (
                id, enabled, sim_hour, sim_minute, sim_second,
                use_live_power, manual_load_watts,
                energy_offpeak, energy_normal, energy_peak, energy_total,
                cost_total, last_step_time
            ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                enabled = excluded.enabled,
                sim_hour = excluded.sim_hour,
                sim_minute = excluded.sim_minute,
                sim_second = excluded.sim_second,
                use_live_power = excluded.use_live_power,
                manual_load_watts = excluded.manual_load_watts,
                energy_offpeak = excluded.energy_offpeak,
                energy_normal = excluded.energy_normal,
                energy_peak = excluded.energy_peak,
                energy_total = excluded.energy_total,
                cost_total = excluded.cost_total,
                last_step_time = excluded.last_step_time
            """,
            params,
        )
        conn.commit()


def check_db_health(db_path: str = DEFAULT_DB_PATH) -> Dict[str, Any]:
    """Quick connectivity check for /api/health without exposing secrets."""
    backend = get_backend_name(db_path)
    try:
        init_db(db_path)
        if backend == "postgres":
            with _pg_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute("SELECT COUNT(*) FROM real_meter_readings")
                    count = int(cursor.fetchone()[0])
        else:
            with get_db_connection(db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*) FROM real_meter_readings")
                count = int(cursor.fetchone()[0])
        return {"ok": True, "backend": backend, "reading_count": count}
    except Exception as exc:
        return {"ok": False, "backend": backend, "error": str(exc)}


def backup_database(dest_path: Optional[str] = None, db_path: str = DEFAULT_DB_PATH) -> str:
    """Creates a hot, atomic backup of the local SQLite database."""
    if dest_path is None:
        timestamp_str = now_local().strftime("%Y%m%d_%H%M%S")
        backup_dir = os.path.join(os.path.dirname(os.path.abspath(db_path)), "backups")
        os.makedirs(backup_dir, exist_ok=True)
        dest_path = os.path.join(backup_dir, f"meter_data_backup_{timestamp_str}.db")

    with get_db_connection(db_path) as src_conn:
        with sqlite3.connect(dest_path) as dst_conn:
            src_conn.backup(dst_conn)

    return dest_path
