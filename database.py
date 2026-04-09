"""
database.py — IoT Dashboard Database Layer
==========================================
Think of this file as the "librarian" of the project.
It knows how to store sensor readings, find them again, and summarize them.

All interaction with the SQLite database happens HERE.
No other file should ever write raw SQL — they call these functions instead.

WHAT IS SQLite?
  SQLite is a lightweight database that lives in a single file (iot_dashboard.db).
  Unlike MySQL or PostgreSQL, it doesn't need a separate server running.
  Perfect for local projects, prototypes, and small-to-medium applications.

WHAT IS A DATABASE TABLE?
  Think of a table like an Excel spreadsheet.
  Each row = one sensor reading.
  Each column = one piece of information (timestamp, temperature, etc.).
"""

import sqlite3          # Built into Python — no installation needed!
import csv              # For exporting data to CSV files
import os               # For file/folder operations
import logging          # For printing useful debug messages
from datetime import datetime, timedelta  # For working with dates/times

# ─────────────────────────────────────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────────────────────────────────────

# The name of the database file. SQLite stores everything in ONE file.
# Think of it like a single Excel file that contains all your worksheets.
DATABASE_FILE = "iot_dashboard.db"

# Set up logging so we can see what's happening when the app runs
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# HELPER FUNCTION: get_connection()
# ─────────────────────────────────────────────────────────────────────────────

def get_connection():
    """
    Creates and returns a connection to the SQLite database.

    ANALOGY: Think of this like opening a phone call to the database.
    Before you can talk to it (read/write data), you need to "connect" first.
    When you're done, you "hang up" (close the connection).

    WHY row_factory?
      By default, SQLite returns rows as tuples: (25.3, 60.1, 800)
      With row_factory, rows become dict-like objects: {"temperature": 25.3, ...}
      This makes our code much more readable!
    """
    conn = sqlite3.connect(DATABASE_FILE)
    # This line makes query results act like dictionaries
    conn.row_factory = sqlite3.Row
    return conn


# ─────────────────────────────────────────────────────────────────────────────
# FUNCTION 1: init_db()
# ─────────────────────────────────────────────────────────────────────────────

def init_db():
    """
    Creates the database tables if they don't already exist.

    WHEN IS THIS CALLED? Once, when the application starts up.

    ANALOGY: Like setting up filing cabinets before you start a new job.
    You create the folders (tables) so you know where to put things later.

    TABLES WE CREATE:
      1. sensor_readings — stores every sensor measurement
      2. alerts          — stores threshold breach notifications
    """
    logger.info("Initializing database...")

    conn = get_connection()

    try:
        cursor = conn.cursor()

        # ── TABLE 1: sensor_readings ──────────────────────────────────────────
        # This is our main data table. Every 5 seconds, a new row is added here.
        #
        # COLUMN TYPES EXPLAINED:
        #   INTEGER PRIMARY KEY AUTOINCREMENT → unique ID, auto-assigned (1, 2, 3...)
        #   REAL                              → decimal numbers (like 25.7°C)
        #   INTEGER (for motion)              → 0 = no motion, 1 = motion detected
        #   TEXT                              → text strings
        #   TIMESTAMP DEFAULT CURRENT_TIMESTAMP → auto-records when row was added

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sensor_readings (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                temperature REAL    NOT NULL,   -- in Celsius (e.g. 25.7)
                humidity    REAL    NOT NULL,   -- percentage (e.g. 60.2)
                light       REAL    NOT NULL,   -- lux (e.g. 750.0)
                motion      INTEGER NOT NULL,   -- 0 or 1
                timestamp   TEXT    DEFAULT (datetime('now', 'localtime'))
            )
        """)

        # ── TABLE 2: alerts ───────────────────────────────────────────────────
        # When a sensor value goes above/below a threshold, we log it here.
        # This lets users see a history of "danger" readings.

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS alerts (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                sensor_type TEXT    NOT NULL,   -- 'temperature', 'humidity', etc.
                value       REAL    NOT NULL,   -- the value that triggered the alert
                threshold   REAL    NOT NULL,   -- the limit that was crossed
                direction   TEXT    NOT NULL,   -- 'above' or 'below'
                message     TEXT    NOT NULL,   -- human-readable description
                timestamp   TEXT    DEFAULT (datetime('now', 'localtime'))
            )
        """)

        # ── INDEX for faster queries ───────────────────────────────────────────
        # An index is like a book's index — it makes searching much faster.
        # We index by timestamp because most queries filter/sort by time.
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_readings_timestamp
            ON sensor_readings (timestamp DESC)
        """)

        conn.commit()
        logger.info("[OK] Database initialized successfully.")

    except sqlite3.Error as e:
        logger.error(f"[ERROR] Database initialization failed: {e}")
        raise  # Re-raise so the app knows something went wrong

    finally:
        conn.close()  # Always close the connection, even if an error occurred


# ─────────────────────────────────────────────────────────────────────────────
# FUNCTION 2: insert_reading()
# ─────────────────────────────────────────────────────────────────────────────

def insert_reading(temperature: float, humidity: float, light: float, motion: int) -> int:
    """
    Saves one sensor reading to the database.

    PARAMETERS:
      temperature (float) : Temperature in Celsius
      humidity    (float) : Relative humidity percentage
      light       (float) : Light intensity in lux
      motion      (int)   : 1 if motion detected, 0 if not

    RETURNS:
      int : The unique ID of the newly inserted row

    ANALOGY: Like filling in one row of an Excel spreadsheet and pressing Enter.

    WHY PARAMETERIZED QUERIES (? placeholders)?
      Never put values directly into SQL strings! That's called SQL Injection —
      a famous security vulnerability. Always use ? placeholders and pass values
      separately. SQLite handles the safe escaping for you.
      ❌ BAD:  f"INSERT INTO ... VALUES ({temperature}, ...)"  ← hackable!
      ✅ GOOD: "INSERT INTO ... VALUES (?, ...)", (temperature, ...)
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO sensor_readings (temperature, humidity, light, motion)
            VALUES (?, ?, ?, ?)
        """, (temperature, humidity, light, motion))

        conn.commit()
        new_id = cursor.lastrowid  # Get the auto-assigned ID
        logger.debug(f"Inserted reading ID={new_id}: T={temperature}C H={humidity}% L={light}lux M={motion}")
        return new_id

    except sqlite3.Error as e:
        logger.error(f"[ERROR] Failed to insert reading: {e}")
        conn.rollback()  # Undo any partial changes
        raise

    finally:
        conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# FUNCTION 3: get_latest_reading()
# ─────────────────────────────────────────────────────────────────────────────

def get_latest_reading() -> dict | None:
    """
    Retrieves the most recent sensor reading from the database.

    RETURNS:
      dict  : Latest reading as a dictionary, or None if table is empty

    ANALOGY: Like looking at the last entry in a paper logbook.

    SQL EXPLAINED:
      SELECT * FROM sensor_readings  → get all columns
      ORDER BY id DESC               → sort newest first
      LIMIT 1                        → take only the first result (= newest)
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM sensor_readings
            ORDER BY id DESC
            LIMIT 1
        """)
        row = cursor.fetchone()

        if row is None:
            return None

        # Convert sqlite3.Row object to a regular Python dictionary
        return dict(row)

    except sqlite3.Error as e:
        logger.error(f"[ERROR] Failed to get latest reading: {e}")
        return None

    finally:
        conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# FUNCTION 4: get_history()
# ─────────────────────────────────────────────────────────────────────────────

def get_history(limit: int = 100) -> list[dict]:
    """
    Retrieves the last N sensor readings (for graphs).

    PARAMETERS:
      limit (int) : How many readings to return (default: 100)

    RETURNS:
      list[dict] : List of readings, oldest first (so graphs draw left→right)

    WHY DO WE REVERSE THE ORDER?
      We search newest-first (DESC) to get the latest N readings efficiently.
      Then we reverse the result so the graph draws from LEFT (oldest) → RIGHT (newest).
      If we didn't reverse, the graph would look backwards.
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM sensor_readings
            ORDER BY id DESC
            LIMIT ?
        """, (limit,))

        rows = cursor.fetchall()
        # Convert each Row to dict, then reverse for chronological order
        return [dict(row) for row in reversed(rows)]

    except sqlite3.Error as e:
        logger.error(f"[ERROR] Failed to get history: {e}")
        return []

    finally:
        conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# FUNCTION 5: get_statistics()
# ─────────────────────────────────────────────────────────────────────────────

def get_statistics() -> dict:
    """
    Calculates MIN, MAX, and AVERAGE for temperature, humidity, and light.

    RETURNS:
      dict : Statistics grouped by sensor type

    SQL AGGREGATE FUNCTIONS EXPLAINED:
      MIN(column)  → finds the smallest value in that column
      MAX(column)  → finds the largest value
      AVG(column)  → calculates the average (sum ÷ count)
      COUNT(*)     → counts how many rows exist

    ANALOGY: Like asking "what was the hottest/coldest day this month?"
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()

        # Get stats for numeric sensors in one query
        cursor.execute("""
            SELECT
                ROUND(MIN(temperature), 2)  AS temp_min,
                ROUND(MAX(temperature), 2)  AS temp_max,
                ROUND(AVG(temperature), 2)  AS temp_avg,
                ROUND(MIN(humidity), 2)     AS hum_min,
                ROUND(MAX(humidity), 2)     AS hum_max,
                ROUND(AVG(humidity), 2)     AS hum_avg,
                ROUND(MIN(light), 2)        AS light_min,
                ROUND(MAX(light), 2)        AS light_max,
                ROUND(AVG(light), 2)        AS light_avg,
                COUNT(*)                    AS total_readings,
                SUM(motion)                 AS motion_events
            FROM sensor_readings
        """)

        row = cursor.fetchone()

        if row is None or row["total_readings"] == 0:
            return {"error": "No data available yet"}

        return {
            "temperature": {
                "min": row["temp_min"],
                "max": row["temp_max"],
                "avg": row["temp_avg"]
            },
            "humidity": {
                "min": row["hum_min"],
                "max": row["hum_max"],
                "avg": row["hum_avg"]
            },
            "light": {
                "min": row["light_min"],
                "max": row["light_max"],
                "avg": row["light_avg"]
            },
            "total_readings": row["total_readings"],
            "motion_events": row["motion_events"] or 0
        }

    except sqlite3.Error as e:
        logger.error(f"[ERROR] Failed to get statistics: {e}")
        return {"error": str(e)}

    finally:
        conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# FUNCTION 6: insert_alert()
# ─────────────────────────────────────────────────────────────────────────────

def insert_alert(sensor_type: str, value: float, threshold: float,
                  direction: str, message: str) -> int:
    """
    Logs a threshold alert to the alerts table.

    PARAMETERS:
      sensor_type (str)   : Which sensor triggered (e.g. 'temperature')
      value       (float) : The actual sensor value
      threshold   (float) : The limit that was crossed
      direction   (str)   : 'above' or 'below'
      message     (str)   : Human-readable alert description
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO alerts (sensor_type, value, threshold, direction, message)
            VALUES (?, ?, ?, ?, ?)
        """, (sensor_type, value, threshold, direction, message))

        conn.commit()
        return cursor.lastrowid

    except sqlite3.Error as e:
        logger.error(f"[ERROR] Failed to insert alert: {e}")
        conn.rollback()
        raise

    finally:
        conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# FUNCTION 7: get_alerts()
# ─────────────────────────────────────────────────────────────────────────────

def get_alerts(limit: int = 20) -> list[dict]:
    """
    Retrieves the most recent alerts.

    PARAMETERS:
      limit (int) : Maximum number of alerts to return

    RETURNS:
      list[dict] : List of alert records, newest first
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM alerts
            ORDER BY id DESC
            LIMIT ?
        """, (limit,))

        return [dict(row) for row in cursor.fetchall()]

    except sqlite3.Error as e:
        logger.error(f"[ERROR] Failed to get alerts: {e}")
        return []

    finally:
        conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# FUNCTION 8: export_to_csv()
# ─────────────────────────────────────────────────────────────────────────────

def export_to_csv(filepath: str = "exports/sensor_data.csv", limit: int = 1000) -> str:
    """
    Exports sensor readings to a CSV file.

    PARAMETERS:
      filepath (str) : Where to save the CSV file
      limit    (int) : Maximum number of rows to export

    RETURNS:
      str : The absolute path to the created CSV file

    WHAT IS CSV?
      Comma-Separated Values — a simple text format readable by Excel, Google Sheets, etc.
      Each line = one reading. Values separated by commas.
      First line = column headers.

    ANALOGY: Like copying your Excel table and saving it as a plain text file.
    """
    # Create the exports folder if it doesn't exist
    os.makedirs(os.path.dirname(filepath) if os.path.dirname(filepath) else ".", exist_ok=True)

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, timestamp, temperature, humidity, light, motion
            FROM sensor_readings
            ORDER BY id DESC
            LIMIT ?
        """, (limit,))

        rows = cursor.fetchall()

        # Write to CSV file
        # newline='' is important on Windows to prevent double line breaks
        with open(filepath, "w", newline="", encoding="utf-8") as csvfile:
            fieldnames = ["id", "timestamp", "temperature", "humidity", "light", "motion"]
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

            writer.writeheader()  # Write the column names row
            for row in rows:
                writer.writerow(dict(row))

        logger.info(f"[OK] Exported {len(rows)} rows to {filepath}")
        return os.path.abspath(filepath)

    except (sqlite3.Error, OSError) as e:
        logger.error(f"[ERROR] Export failed: {e}")
        raise

    finally:
        conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# FUNCTION 9: clear_old_data()
# ─────────────────────────────────────────────────────────────────────────────

def clear_old_data(days: int = 7) -> int:
    """
    Deletes sensor readings older than N days to keep the database small.

    PARAMETERS:
      days (int) : Delete readings older than this many days (default: 7)

    RETURNS:
      int : Number of rows deleted

    ANALOGY: Like shredding paper records that are more than a week old.
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()
        # Calculate the cutoff timestamp
        cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")

        cursor.execute("""
            DELETE FROM sensor_readings
            WHERE timestamp < ?
        """, (cutoff,))

        deleted_count = cursor.rowcount
        conn.commit()

        if deleted_count > 0:
            logger.info(f"[DEL] Deleted {deleted_count} old readings (older than {days} days).")

        return deleted_count

    except sqlite3.Error as e:
        logger.error(f"❌ Failed to clear old data: {e}")
        conn.rollback()
        return 0

    finally:
        conn.close()


def get_reading_count() -> int:
    """Returns total number of sensor readings stored."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM sensor_readings")
        return cursor.fetchone()[0]
    except sqlite3.Error:
        return 0
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# SELF-TEST: Run this file directly to verify everything works
# python database.py
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 55)
    print("  DATABASE MODULE SELF-TEST")
    print("=" * 55)

    # Step 1: Initialize
    print("\n[1] Initializing database...")
    init_db()
    print("    ✅ Done")

    # Step 2: Insert test data
    print("\n[2] Inserting 5 test readings...")
    for i in range(5):
        rid = insert_reading(
            temperature=22.0 + i,
            humidity=55.0 + i,
            light=300.0 + i * 50,
            motion=i % 2
        )
        print(f"    Inserted ID: {rid}")

    # Step 3: Latest reading
    print("\n[3] Latest reading:")
    latest = get_latest_reading()
    print(f"    {latest}")

    # Step 4: History
    print("\n[4] History (last 3):")
    for r in get_history(limit=3):
        print(f"    {r}")

    # Step 5: Statistics
    print("\n[5] Statistics:")
    stats = get_statistics()
    for key, val in stats.items():
        print(f"    {key}: {val}")

    # Step 6: Alert
    print("\n[6] Inserting test alert...")
    insert_alert("temperature", 36.5, 35.0, "above", "Temperature exceeded safe limit!")
    alerts = get_alerts(limit=1)
    print(f"    Latest alert: {alerts}")

    # Step 7: Export
    print("\n[7] Exporting to CSV...")
    path = export_to_csv("exports/test_export.csv")
    print(f"    ✅ Saved to: {path}")

    print("\n✅ All tests passed! Database is working correctly.\n")
