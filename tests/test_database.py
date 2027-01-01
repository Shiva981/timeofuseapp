import pytest
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from backend.database import init_db, insert_real_reading, get_latest_real_reading, get_real_history, insert_sim_record, get_db_connection

@pytest.fixture
def temp_db():
    temp_dir = tempfile.mkdtemp()
    db_path = os.path.join(temp_dir, "test_meter.db")
    init_db(db_path)
    yield db_path
    import gc
    gc.collect()
    try:
        if os.path.exists(db_path):
            os.remove(db_path)
    except OSError:
        pass

def test_db_initialization(temp_db):
    with get_db_connection(temp_db) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [r[0] for r in cursor.fetchall()]
        assert "real_meter_readings" in tables
        assert "simulation_records" in tables

def test_real_meter_logging_and_retrieval(temp_db):
    sample = {
        "ver": 1,
        "type": "real",
        "ts": "2026-10-31T18:00:00",
        "v": 230.5,
        "i": 1.25,
        "p": 288.1,
        "e_tot": 0.4520,
        "e_off": 0.1000,
        "e_nor": 0.2520,
        "e_pk": 0.1000,
        "tariff": "peak",
        "rate": 9.0,
        "bill": 2.81,
        "relay": 1,
        "rtc_ok": True,
        "valid": True
    }

    inserted = insert_real_reading(sample, db_path=temp_db)
    assert inserted is True

    latest = get_latest_real_reading(db_path=temp_db)
    assert latest is not None
    assert latest["voltage"] == 230.5
    assert latest["current"] == 1.25
    assert latest["power"] == 288.1
    assert latest["tariff_period"] == "peak"
    assert latest["relay_state"] == 1

def test_strict_isolation_real_and_simulation(temp_db):
    """Verify simulation records do not enter the real readings table."""
    sim_data = {
        "sim_timestamp": "2026-10-31T23:00:00",
        "load_power": 500.0,
        "energy_total": 0.5,
        "cost_total": 2.0,
        "energy_offpeak": 0.5,
        "energy_normal": 0.0,
        "energy_peak": 0.0,
        "tariff_period": "offpeak",
        "tariff_rate": 4.0
    }
    insert_sim_record(sim_data, db_path=temp_db)

    # Real readings table should be completely empty
    real_readings = get_real_history(db_path=temp_db)
    assert len(real_readings) == 0
