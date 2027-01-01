"""
Optional one-time migration script: import local SQLite history (backend/meter_data.db)
into your Neon PostgreSQL database.

Usage (PowerShell):
    $env:DATABASE_URL="postgresql://USER:PASSWORD@HOST/neondb?sslmode=require"
    & "D:\timeofuseapp\.venv\Scripts\python.exe" -m backend.migrate_sqlite_to_postgres
"""
import argparse
import os
import sqlite3
import sys

from .database import (
    DEFAULT_DB_PATH,
    _init_pg_schema,
    _pg_connection,
    get_database_url,
)


def migrate(sqlite_path: str, batch_size: int = 200) -> int:
    if not os.path.exists(sqlite_path):
        print(f"[-] SQLite database not found: {sqlite_path}")
        return 1

    db_url = get_database_url()
    if not db_url:
        print("[-] DATABASE_URL (or POSTGRES_URL) environment variable is required.")
        return 1

    print(f"[*] Ensuring PostgreSQL schema exists...")
    _init_pg_schema(db_url)

    with sqlite3.connect(sqlite_path) as src_conn:
        src_conn.row_factory = sqlite3.Row
        cur = src_conn.cursor()
        cur.execute("""
            SELECT
                pc_timestamp, rtc_timestamp, voltage, current, power,
                energy_total, energy_offpeak, energy_normal, energy_peak,
                tariff_period, tariff_rate, bill, relay_state, rtc_valid, data_valid
            FROM real_meter_readings
            ORDER BY id ASC
        """)
        rows = cur.fetchall()

    total = len(rows)
    if total == 0:
        print("[*] No readings found in SQLite database. Nothing to migrate.")
        return 0

    print(f"[*] Found {total} real meter readings in {sqlite_path}. Uploading to PostgreSQL...")

    insert_sql = """
        INSERT INTO real_meter_readings (
            pc_timestamp, rtc_timestamp, voltage, current, power,
            energy_total, energy_offpeak, energy_normal, energy_peak,
            tariff_period, tariff_rate, bill, relay_state, rtc_valid, data_valid
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """

    uploaded = 0
    with _pg_connection(db_url) as dst_conn:
        with dst_conn.cursor() as dst_cur:
            for start in range(0, total, batch_size):
                chunk = [tuple(r) for r in rows[start:start + batch_size]]
                dst_cur.executemany(insert_sql, chunk)
                uploaded += len(chunk)
                print(f"    Uploaded {uploaded}/{total}...")

    print(f"[+] Migration complete! {uploaded} readings copied to PostgreSQL.")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Migrate local SQLite real_meter_readings to Neon PostgreSQL."
    )
    parser.add_argument(
        "--sqlite-path",
        default=DEFAULT_DB_PATH,
        help="Path to local SQLite meter_data.db (default: backend/meter_data.db)",
    )
    args = parser.parse_args()
    sys.exit(migrate(args.sqlite_path))


if __name__ == "__main__":
    main()
