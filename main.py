"""
main.py — IoT Dashboard Flask Web Application
==============================================
This is the HEART of the project — the backend server.

WHAT IS FLASK?
  Flask is a lightweight Python web framework.
  A "web framework" helps you build web applications easily.
  Think of Flask as a smart waiter at a restaurant:
    - Customer (browser) makes a request: "I want the latest temperature data"
    - Flask waiter takes the request, goes to the kitchen (database)
    - Returns the food (JSON data) back to the customer

WHAT IS AN API?
  API = Application Programming Interface
  It's a way for programs to talk to each other.
  Our frontend (JavaScript) will ask our Flask backend:
    "Hey, give me the latest sensor data!" → Flask returns JSON

WHAT IS JSON?
  JSON = JavaScript Object Notation
  It's a format for sending data between programs, like:
  {"temperature": 25.7, "humidity": 60.2, "light": 800.0}
  Both Python and JavaScript can read/write JSON easily.

HOW THE APP WORKS:
  1. App starts → initializes DB → starts background thread
  2. Background thread generates sensor data every 5 seconds
  3. Browser loads the dashboard page
  4. JavaScript (dashboard.js) keeps calling our API endpoints
  5. API endpoints return fresh data from the database
  6. JavaScript updates the charts and cards on screen

BACKGROUND THREADS:
  Imagine the sensor simulator as an employee working in a back room,
  continuously taking measurements every 5 seconds.
  A "thread" is like having two employees: one handles web requests,
  the other keeps collecting sensor data — simultaneously.
"""

import os
import sys
import json
import threading   # For running the sensor loop in the background
import time        # For the sleep() function (pause execution)
import logging
from datetime import datetime
from io import StringIO, BytesIO

# Force UTF-8 so that logger emoji don't crash on Windows terminals
if sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

from flask import (
    Flask,
    render_template,   # Renders HTML templates
    jsonify,           # Converts Python dicts to JSON responses
    request,
    send_file,         # Sends files (CSV download)
    abort
)
from flask_cors import CORS  # Allows cross-origin requests (important for local dev)

# Import our custom modules
import database as db
import sensor_simulator as sim

# ─────────────────────────────────────────────────────────────────────────────
# LOGGING SETUP
# ─────────────────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# FLASK APP INITIALIZATION
# ─────────────────────────────────────────────────────────────────────────────

# Create the Flask application instance
app = Flask(__name__)
CORS(app)

# Configuration
SENSOR_INTERVAL  = 5    # Seconds between each simulated sensor reading
MAX_HISTORY      = 100  # Maximum readings to return in history API
ALERT_COOLDOWN_S = 90   # Seconds before the SAME sensor alert can fire again

# Alert cooldown tracker: {sensor_type: last_alert_timestamp}
# Prevents the alert log from being spammed (e.g. temp slightly above threshold
# every single reading). An alert is only logged once per ALERT_COOLDOWN_S seconds.
_alert_last_fired: dict = {}  # e.g. {"temperature": 1712650200.0}


# ─────────────────────────────────────────────────────────────────────────────
# BACKGROUND SENSOR THREAD
# ─────────────────────────────────────────────────────────────────────────────

# This flag controls whether the sensor loop keeps running
# When set to False, the loop stops. We set it to False when the app shuts down.
sensor_thread_running = False


def sensor_loop():
    """
    Runs continuously in a background thread, generating and storing sensor data.

    THREAD EXPLAINED:
      Normally Python runs code one line at a time (single-threaded).
      A thread allows Python to do TWO things at once:
        Thread 1 (main thread): Handle web browser requests
        Thread 2 (this thread): Continuously collect sensor data

    ANALOGY: Like a restaurant that has one waiter serving customers AND
    a cook in the back constantly preparing ingredients — both working at the same time.

    DAEMON THREAD:
      We mark this thread as a "daemon" in the startup code (daemon=True).
      Daemon threads automatically stop when the main program exits.
      Without daemon=True, the thread would keep running even after you
      press Ctrl+C to stop the server.
    """
    global sensor_thread_running
    logger.info("[START] Sensor simulation thread started.")

    while sensor_thread_running:
        try:
            # Generate all sensor readings for this moment
            readings = sim.get_all_readings()

            # Save to database
            db.insert_reading(
                temperature=readings["temperature"],
                humidity=readings["humidity"],
                light=readings["light"],
                motion=readings["motion"]
            )

            # Save any alerts to the alerts table (with cooldown to prevent spam)
            for alert in readings.get("alerts", []):
                key     = alert["sensor_type"]
                now_ts  = time.time()
                last_ts = _alert_last_fired.get(key, 0)

                if now_ts - last_ts >= ALERT_COOLDOWN_S:
                    # Cooldown expired — log this alert
                    _alert_last_fired[key] = now_ts
                    db.insert_alert(
                        sensor_type=alert["sensor_type"],
                        value=alert["value"],
                        threshold=alert["threshold"],
                        direction=alert["direction"],
                        message=alert["message"]
                    )
                    logger.warning(f"[ALERT] {alert['message']}")

        except Exception as e:
            # Log the error but don't crash — keep the loop running
            logger.error(f"[ERROR] Error in sensor loop: {e}")

        # Wait before next reading
        # time.sleep() pauses this thread for N seconds
        time.sleep(SENSOR_INTERVAL)

    logger.info("[STOP] Sensor simulation thread stopped.")


# ─────────────────────────────────────────────────────────────────────────────
# ROUTES — PAGE ROUTES (return HTML pages)
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    """
    Main dashboard page.

    FLASK ROUTING EXPLAINED:
      @app.route("/") is a "decorator" — it tells Flask:
      "When a browser visits the URL '/', call this function."

      render_template("index.html") looks in the /templates folder
      and returns that HTML file to the browser.
    """
    count = db.get_reading_count()
    return render_template("index.html", reading_count=count)


@app.route("/statistics")
def statistics():
    """Statistics page with detailed sensor analysis."""
    return render_template("statistics.html")


@app.route("/about")
def about():
    """About page describing the project."""
    return render_template("about.html")


# ─────────────────────────────────────────────────────────────────────────────
# API ROUTES — return JSON data (used by JavaScript)
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/api/current")
def api_current():
    """
    API endpoint: Returns the most recent sensor reading.

    URL: GET /api/current
    Response: JSON object with latest temperature, humidity, light, motion

    EXAMPLE RESPONSE:
    {
      "success": true,
      "data": {
        "id": 142,
        "temperature": 26.7,
        "humidity": 58.3,
        "light": 812.4,
        "motion": 0,
        "timestamp": "2024-01-15 14:30:25"
      },
      "timestamp": "2024-01-15T14:30:25.123456"
    }

    HOW JavaScript CALLS THIS:
      fetch('/api/current')
        .then(response => response.json())
        .then(data => console.log(data.data.temperature))
    """
    try:
        latest = db.get_latest_reading()
        if latest is None:
            return jsonify({
                "success": False,
                "error": "No data available yet. Please wait a few seconds."
            }), 404

        return jsonify({
            "success":   True,
            "data":      latest,
            "timestamp": datetime.now().isoformat()
        })

    except Exception as e:
        logger.error(f"Error in /api/current: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/history")
def api_history():
    """
    API endpoint: Returns historical sensor readings for graphs.

    URL: GET /api/history?limit=100
    Query Parameter: limit (optional, default 100)

    WHAT ARE QUERY PARAMETERS?
      The "?limit=50" part of a URL is a query parameter.
      It lets the browser tell the server "give me only 50 readings".
      In Flask, we read it with: request.args.get("limit", 100)

    RESPONSE FORMAT: Structured for Chart.js consumption
    {
      "success": true,
      "labels": ["14:25:00", "14:25:05", ...],  ← X-axis timestamps
      "datasets": {
        "temperature": [25.1, 25.3, ...],
        "humidity":    [58.2, 57.9, ...],
        "light":       [800.0, 810.0, ...]
      }
    }
    """
    try:
        limit = int(request.args.get("limit", MAX_HISTORY))
        limit = max(10, min(limit, 500))  # Clamp between 10 and 500

        history = db.get_history(limit=limit)

        if not history:
            return jsonify({
                "success": True,
                "labels":   [],
                "datasets": {"temperature": [], "humidity": [], "light": [], "motion": []}
            })

        # Format timestamps for chart labels (just time portion)
        labels = []
        for row in history:
            ts = row.get("timestamp", "")
            try:
                # Parse timestamp and format as HH:MM:SS
                dt = datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
                labels.append(dt.strftime("%H:%M:%S"))
            except (ValueError, TypeError):
                labels.append(ts[-8:] if ts else "")

        return jsonify({
            "success": True,
            "count":   len(history),
            "labels":  labels,
            "datasets": {
                "temperature": [row["temperature"] for row in history],
                "humidity":    [row["humidity"]    for row in history],
                "light":       [row["light"]       for row in history],
                "motion":      [row["motion"]      for row in history],
            }
        })

    except Exception as e:
        logger.error(f"Error in /api/history: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/stats")
def api_stats():
    """
    API endpoint: Returns statistical summary (min/max/avg) for all sensors.

    URL: GET /api/stats
    """
    try:
        stats = db.get_statistics()
        return jsonify({
            "success": True,
            "stats":   stats
        })

    except Exception as e:
        logger.error(f"Error in /api/stats: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/alerts")
def api_alerts():
    """
    API endpoint: Returns recent threshold alerts.

    URL: GET /api/alerts?limit=20
    """
    try:
        limit  = int(request.args.get("limit", 20))
        alerts = db.get_alerts(limit=limit)
        return jsonify({
            "success": True,
            "alerts":  alerts,
            "count":   len(alerts)
        })

    except Exception as e:
        logger.error(f"Error in /api/alerts: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


# ─────────────────────────────────────────────────────────────────────────────
# EXPORT ROUTES
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/api/export/csv")
def export_csv():
    """
    API endpoint: Triggers a CSV download in the browser.

    URL: GET /api/export/csv
    Response: CSV file download (not JSON)

    HOW FILE DOWNLOADS WORK:
      Instead of returning JSON, we return a file.
      The Content-Disposition header tells the browser to download the file
      rather than display it.

      send_file() is Flask's built-in way to send files.
    """
    try:
        import csv
        history = db.get_history(limit=1000)

        if not history:
            return jsonify({"success": False, "error": "No data to export"}), 404

        # Build CSV in memory (no need to save to disk)
        # StringIO creates a file-like object in RAM
        output = StringIO()
        writer = csv.DictWriter(
            output,
            fieldnames=["id", "timestamp", "temperature", "humidity", "light", "motion"]
        )
        writer.writeheader()
        for row in history:
            writer.writerow({
                "id":          row["id"],
                "timestamp":   row["timestamp"],
                "temperature": row["temperature"],
                "humidity":    row["humidity"],
                "light":       row["light"],
                "motion":      row["motion"],
            })

        # Move cursor to beginning of the StringIO object
        output.seek(0)

        # Convert string to bytes (required by send_file)
        byte_output = BytesIO(output.getvalue().encode("utf-8"))

        filename = f"iot_sensor_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        return send_file(
            byte_output,
            mimetype="text/csv",
            as_attachment=True,
            download_name=filename
        )

    except Exception as e:
        logger.error(f"Error in /api/export/csv: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/export/pdf")
def export_pdf():
    """
    API endpoint: Generates and downloads a PDF report.

    Uses the reportlab library to create a professional PDF with:
    - Project title and timestamp
    - Statistics table
    - Recent readings table
    """
    try:
        from reportlab.lib.pagesizes import letter, A4
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch
        from reportlab.platypus import (SimpleDocTemplate, Table, TableStyle,
                                        Paragraph, Spacer, HRFlowable)
        from reportlab.lib.enums import TA_CENTER, TA_LEFT

        buffer = BytesIO()
        doc    = SimpleDocTemplate(buffer, pagesize=A4,
                                   topMargin=0.75*inch, bottomMargin=0.75*inch)
        styles = getSampleStyleSheet()
        story  = []

        # ── Title ──
        title_style = ParagraphStyle(
            "CustomTitle",
            parent=styles["Title"],
            fontSize=22,
            textColor=colors.HexColor("#6366f1"),
            spaceAfter=6,
            alignment=TA_CENTER
        )
        story.append(Paragraph("🌐 IoT Sensor Dashboard Report", title_style))
        story.append(Paragraph(
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            styles["Normal"]
        ))
        story.append(Spacer(1, 0.3*inch))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#6366f1")))
        story.append(Spacer(1, 0.2*inch))

        # ── Statistics Section ──
        stats = db.get_statistics()
        story.append(Paragraph("📊 Sensor Statistics", styles["Heading2"]))
        story.append(Spacer(1, 0.1*inch))

        if "error" not in stats:
            stat_data = [
                ["Sensor", "Minimum", "Maximum", "Average"],
                ["Temperature (°C)",
                 str(stats["temperature"]["min"]),
                 str(stats["temperature"]["max"]),
                 str(stats["temperature"]["avg"])],
                ["Humidity (%)",
                 str(stats["humidity"]["min"]),
                 str(stats["humidity"]["max"]),
                 str(stats["humidity"]["avg"])],
                ["Light (lux)",
                 str(stats["light"]["min"]),
                 str(stats["light"]["max"]),
                 str(stats["light"]["avg"])],
            ]

            stat_table = Table(stat_data, colWidths=[2.5*inch, 1.2*inch, 1.2*inch, 1.2*inch])
            stat_table.setStyle(TableStyle([
                ("BACKGROUND",  (0, 0), (-1, 0), colors.HexColor("#6366f1")),
                ("TEXTCOLOR",   (0, 0), (-1, 0), colors.white),
                ("FONTNAME",    (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE",    (0, 0), (-1, 0), 11),
                ("ALIGN",       (0, 0), (-1, -1), "CENTER"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                 [colors.HexColor("#f0f0ff"), colors.white]),
                ("GRID",        (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
                ("FONTSIZE",    (0, 1), (-1, -1), 10),
                ("TOPPADDING",  (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]))
            story.append(stat_table)
            story.append(Spacer(1, 0.1*inch))
            story.append(Paragraph(
                f"Total Readings: {stats['total_readings']} | "
                f"Motion Events: {stats['motion_events']}",
                styles["Normal"]
            ))

        story.append(Spacer(1, 0.3*inch))

        # ── Recent Readings ──
        story.append(Paragraph("📋 Recent Sensor Readings (Last 30)", styles["Heading2"]))
        story.append(Spacer(1, 0.1*inch))

        history = db.get_history(limit=30)
        if history:
            reading_data = [["#", "Timestamp", "Temp (°C)", "Humidity (%)", "Light (lux)", "Motion"]]
            for i, row in enumerate(reversed(history), 1):
                reading_data.append([
                    str(i),
                    row["timestamp"],
                    str(row["temperature"]),
                    str(row["humidity"]),
                    str(row["light"]),
                    "Yes" if row["motion"] else "No"
                ])

            reading_table = Table(
                reading_data,
                colWidths=[0.4*inch, 1.7*inch, 1*inch, 1.1*inch, 1*inch, 0.8*inch]
            )
            reading_table.setStyle(TableStyle([
                ("BACKGROUND",    (0, 0), (-1, 0), colors.HexColor("#1e1b4b")),
                ("TEXTCOLOR",     (0, 0), (-1, 0), colors.white),
                ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
                ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
                ("ROWBACKGROUNDS",(0, 1), (-1, -1),
                 [colors.HexColor("#f8f8ff"), colors.white]),
                ("GRID",          (0, 0), (-1, -1), 0.5, colors.HexColor("#dddddd")),
                ("FONTSIZE",      (0, 0), (-1, -1), 8),
                ("TOPPADDING",    (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            story.append(reading_table)

        doc.build(story)
        buffer.seek(0)

        filename = f"iot_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        return send_file(
            buffer,
            mimetype="application/pdf",
            as_attachment=True,
            download_name=filename
        )

    except ImportError:
        return jsonify({
            "success": False,
            "error":   "reportlab not installed. Run: pip install reportlab"
        }), 500
    except Exception as e:
        logger.error(f"Error in /api/export/pdf: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


# ─────────────────────────────────────────────────────────────────────────────
# ERROR HANDLERS
# ─────────────────────────────────────────────────────────────────────────────

@app.errorhandler(404)
def not_found(error):
    """Custom 404 — page not found."""
    if request.path.startswith("/api/"):
        return jsonify({"success": False, "error": "Endpoint not found"}), 404
    return render_template("index.html"), 404


@app.errorhandler(500)
def server_error(error):
    """Custom 500 — internal server error."""
    return jsonify({"success": False, "error": "Internal server error"}), 500


# ─────────────────────────────────────────────────────────────────────────────
# APPLICATION STARTUP
# ─────────────────────────────────────────────────────────────────────────────

def start_sensor_thread():
    """Starts the background sensor simulation thread."""
    global sensor_thread_running
    sensor_thread_running = True

    # threading.Thread creates a new thread
    # target = the function to run in that thread
    # daemon = True means it will stop when the main program stops
    thread = threading.Thread(target=sensor_loop, daemon=True)
    thread.start()
    logger.info(f"[OK] Sensor thread started (interval: {SENSOR_INTERVAL}s)")


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("  IoT SENSOR MONITORING DASHBOARD")
    print("  Built with Flask + SQLite + Chart.js")
    print("=" * 60)

    # Step 1: Initialize the database (creates tables if they don't exist)
    print("\n[*] Initializing database...")
    db.init_db()

    # Step 2: Start the background sensor loop
    print("[*] Starting sensor simulation...")
    start_sensor_thread()

    # Step 3: Print startup info for the developer
    print("\n[OK] Dashboard ready!")
    print("   -> Open your browser and go to: http://127.0.0.1:5000")
    print(f"   -> Sensor data updates every {SENSOR_INTERVAL} seconds")
    print("   -> Press Ctrl+C to stop the server\n")
    print("=" * 60 + "\n")

    # Step 4: Start the Flask development server
    # debug=True   -> automatically reloads when you save changes to files
    # use_reloader=False -> prevents Flask from starting TWO sensor threads
    #                       (Flask debug mode starts the app twice by default)
    app.run(
        host="127.0.0.1",   # Only accessible from this computer
        port=5000,           # URL: http://127.0.0.1:5000
        debug=True,
        use_reloader=False   # IMPORTANT: prevents duplicate sensor threads!
    )
