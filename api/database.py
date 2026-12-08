
import os
import sqlite3
from pathlib import Path
from contextlib import contextmanager


BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "sentinel.db"

# Docker ortamında DB_PATH değişkeni kullanılabilir.
DB_PATH = Path(os.getenv("DB_PATH", str(DEFAULT_DB_PATH)))


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row

    return connection


@contextmanager
def database_connection():
    connection = get_connection()

    try:
        with connection:
            yield connection
    finally:
        connection.close()


def create_tables():
    with database_connection() as connection:
        cursor = connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS devices (
                id TEXT PRIMARY KEY,
                type TEXT NOT NULL,
                first_seen TEXT,
                last_seen TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                device_id TEXT,
                attack_type TEXT,
                rule_score REAL,
                ml_score REAL,
                risk_level TEXT,
                message TEXT
            )
        """)


def upsert_device(device_id, device_type, timestamp):
    with database_connection() as connection:
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO devices (id, type, first_seen, last_seen)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                type = excluded.type,
                last_seen = excluded.last_seen
        """, (device_id, device_type, timestamp, timestamp))


def get_devices():
    with database_connection() as connection:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT id, type, first_seen, last_seen
            FROM devices
            ORDER BY id
        """)

        devices = cursor.fetchall()

        return [dict(device) for device in devices]


def add_event(
    ts,
    device_id,
    attack_type,
    rule_score,
    ml_score,
    risk_level,
    message
):
    with database_connection() as connection:
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO events (
                ts,
                device_id,
                attack_type,
                rule_score,
                ml_score,
                risk_level,
                message
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            ts,
            device_id,
            attack_type,
            rule_score,
            ml_score,
            risk_level,
            message
        ))



def get_events(since=None, risk=None, limit=100):
    with database_connection() as connection:
        cursor = connection.cursor()

        query = "SELECT * FROM events WHERE 1=1"
        params = []

        if since:
            query += " AND ts >= ?"
            params.append(since)

        if risk:
            placeholders = ",".join("?" for _ in risk)
            query += f" AND risk_level IN ({placeholders})"
            params.extend(risk)

        query += " ORDER BY ts DESC, id DESC LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)

        events = cursor.fetchall()

        return [dict(event) for event in events]


def get_stats():
    with database_connection() as connection:
        cursor = connection.cursor()

        cursor.execute("SELECT COUNT(*) FROM devices")
        total_devices = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM events")
        total_events = cursor.fetchone()[0]

        cursor.execute("""
            SELECT risk_level, COUNT(*) AS count
            FROM events
            GROUP BY risk_level
        """)

        risk_counts = cursor.fetchall()

        stats = {
            "total_devices": total_devices,
            "total_events": total_events,
            "risk_counts": {
                "low": 0,
                "medium": 0,
                "high": 0
            }
        }

        for row in risk_counts:
            if row["risk_level"] in stats["risk_counts"]:
                stats["risk_counts"][row["risk_level"]] = row["count"]

        return stats


def check_tables():
    with database_connection() as connection:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
        """)

        tables = cursor.fetchall()

        for table in tables:
            print(table["name"])


if __name__ == "__main__":
    create_tables()
    check_tables()
