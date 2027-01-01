import pytest
import os
import sys
import tempfile
import sqlite3

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from backend.database import init_db, insert_real_reading, get_db_connection, backup_database

def test_db_wal_mode_and_backup():
    temp_dir = tempfile.mkdtemp()
    db_path = os.path.join(temp_dir, "test_wal_meter.db")
    backup_path = os.path.join(temp_dir, "test_backup.db")

    init_db(db_path)

    # Verify WAL mode is active
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("PRAGMA journal_mode")
        mode = cursor.fetchone()[0]
        assert mode.lower() in ("wal", "memory")

    # Insert a test record
    sample = {
        "ver": 1,
        "type": "real",
        "ts": "2026-11-01T11:00:00",
        "v": 225.0,
        "i": 0.44,
        "p": 99.0,
        "e_tot": 0.05,
        "e_off": 0.0,
        "e_nor": 0.05,
        "e_pk": 0.0,
        "tariff": "normal",
        "rate": 6.0,
        "bill": 0.30,
        "relay": 0,
        "rtc_ok": True,
        "valid": True
    }
    insert_real_reading(sample, db_path=db_path)

    # Perform hot backup
    result_path = backup_database(dest_path=backup_path, db_path=db_path)
    assert os.path.exists(result_path)

    # Verify backup contains the exact data
    with sqlite3.connect(result_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT voltage, current, power, tariff_period FROM real_meter_readings")
        row = cursor.fetchone()
        assert row is not None
        assert row[0] == 225.0
        assert row[1] == 0.44
        assert row[2] == 99.0
        assert row[3] == "normal"
