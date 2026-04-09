"""
sensor_simulator.py — Realistic IoT Sensor Data Generator (v2)
==============================================================
Improvements in v2:
  - Motion: uses persistent state with streak logic — once triggered,
    stays active for 2-6 readings before clearing (realistic PIR behavior)
  - Temperature: slightly reduced high amplitude to reduce alert spam
  - Humidity: tighter inverse correlation
  - Alert cooldown tracking moved to main.py
"""

import math
import random
from datetime import datetime

# ─────────────────────────────────────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────────────────────────────────────

TEMP_BASE        = 26.0   # Average temperature (reduced to avoid constant alerts)
TEMP_AMPLITUDE   = 5.5    # Daily swing (±5.5°C)
TEMP_NOISE       = 0.4    # Small random jitter

HUM_BASE         = 57.0
HUM_AMPLITUDE    = 14.0
HUM_NOISE        = 1.8

LIGHT_MAX        = 920.0
LIGHT_NOISE      = 25.0

# Motion: realistic PIR behavior
# PIR sensors don't trigger every 5 seconds — they hold HIGH for a period
MOTION_TRIGGER_PROB_AWAKE  = 0.08   # 8% chance to START a motion event (per reading)
MOTION_TRIGGER_PROB_ASLEEP = 0.015  # 1.5% at night
MOTION_HOLD_MIN = 2   # Once triggered, stays active for 2–6 readings
MOTION_HOLD_MAX = 6

# Alert thresholds (slightly raised to reduce spam)
ALERT_THRESHOLDS = {
    "temperature": {"high": 33.5, "low": 17.0},
    "humidity":    {"high": 76.0, "low": 28.0},
    "light":       {"high": 910.0, "low": 5.0},
}

# ─────────────────────────────────────────────────────────────────────────────
# INTERNAL STATE (module-level)
# ─────────────────────────────────────────────────────────────────────────────

_motion_active   = False   # Is motion currently detected?
_motion_countdown = 0      # How many more readings to stay active


# ─────────────────────────────────────────────────────────────────────────────
# HELPER: time-of-day factor
# ─────────────────────────────────────────────────────────────────────────────

def get_time_of_day_factor() -> float:
    """
    Returns -1.0 (midnight, coldest/darkest) to +1.0 (noon, hottest/brightest).
    Uses a cosine wave centred at solar noon.
    """
    now = datetime.now()
    fraction = (now.hour + now.minute / 60 + now.second / 3600) / 24.0
    return math.cos(2 * math.pi * (fraction - 0.5))


# ─────────────────────────────────────────────────────────────────────────────
# SENSOR FUNCTIONS
# ─────────────────────────────────────────────────────────────────────────────

def get_temperature() -> float:
    factor = get_time_of_day_factor()
    noise  = random.uniform(-TEMP_NOISE, TEMP_NOISE)
    return round(TEMP_BASE + TEMP_AMPLITUDE * factor + noise, 2)


def get_humidity(temperature: float) -> float:
    factor = get_time_of_day_factor()
    noise  = random.uniform(-HUM_NOISE, HUM_NOISE)
    # Inverse correlation: hot → dry
    humidity = HUM_BASE - HUM_AMPLITUDE * factor + noise
    humidity += (TEMP_BASE - temperature) * 0.6
    return round(max(10.0, min(95.0, humidity)), 2)


def get_light() -> float:
    now  = datetime.now()
    hour = now.hour + now.minute / 60.0
    SUNRISE, SUNSET = 6.0, 19.0

    if hour < SUNRISE or hour > SUNSET:
        return round(random.uniform(0, 4), 2)

    day_fraction = (hour - SUNRISE) / (SUNSET - SUNRISE)
    light_factor = math.sin(math.pi * day_fraction)
    base_light   = LIGHT_MAX * light_factor
    noise        = random.uniform(-LIGHT_NOISE, LIGHT_NOISE)
    return round(max(0, base_light + noise), 2)


def get_motion() -> int:
    """
    Realistic PIR (Passive Infrared) motion detection.

    HOW REAL PIR SENSORS WORK:
      When a warm body moves, the sensor goes HIGH and stays HIGH for
      a configurable hold time (typically 3-30 seconds).
      It doesn't pulse every second. This simulates that behaviour.

    STATE MACHINE:
      IDLE:    small random chance to trigger
      ACTIVE:  stays high for MOTION_HOLD_MIN..MOTION_HOLD_MAX readings
      → back to IDLE after countdown expires
    """
    global _motion_active, _motion_countdown

    hour = datetime.now().hour
    is_awake = 8 <= hour <= 22

    if _motion_active:
        # Currently active — count down
        _motion_countdown -= 1
        if _motion_countdown <= 0:
            _motion_active = False
        return 1
    else:
        # Check if a new motion event starts
        prob = MOTION_TRIGGER_PROB_AWAKE if is_awake else MOTION_TRIGGER_PROB_ASLEEP
        if random.random() < prob:
            _motion_active    = True
            _motion_countdown = random.randint(MOTION_HOLD_MIN, MOTION_HOLD_MAX)
            return 1
        return 0


def check_thresholds(temperature: float, humidity: float, light: float) -> list:
    """Returns list of threshold breach dicts."""
    alerts = []
    checks = [
        ("temperature", temperature, "HIGH TEMP",    "°C"),
        ("humidity",    humidity,    "HIGH HUMIDITY", "%"),
        ("light",       light,       "HIGH LIGHT",   " lux"),
    ]
    for sensor, value, label, unit in checks:
        hi = ALERT_THRESHOLDS[sensor]["high"]
        lo = ALERT_THRESHOLDS[sensor]["low"]
        if value > hi:
            alerts.append({
                "sensor_type": sensor,
                "value":       value,
                "threshold":   hi,
                "direction":   "above",
                "message":     f"{label}: {value}{unit} exceeds {hi}{unit}"
            })
        elif value < lo:
            alerts.append({
                "sensor_type": sensor,
                "value":       value,
                "threshold":   lo,
                "direction":   "below",
                "message":     f"LOW {sensor.upper()}: {value}{unit} below {lo}{unit}"
            })
    return alerts


def get_all_readings() -> dict:
    """Returns all sensor values as a single dict."""
    temperature = get_temperature()
    humidity    = get_humidity(temperature)
    light       = get_light()
    motion      = get_motion()
    alerts      = check_thresholds(temperature, humidity, light)

    return {
        "temperature": temperature,
        "humidity":    humidity,
        "light":       light,
        "motion":      motion,
        "alerts":      alerts
    }


# ─────────────────────────────────────────────────────────────────────────────
# SELF-TEST
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 55)
    print("  SENSOR SIMULATOR v2 — SELF TEST")
    print("=" * 55)
    print(f"\n  Time factor: {get_time_of_day_factor():.3f}")
    print("\n  12 readings (watch motion persistence):\n")
    for i in range(12):
        r = get_all_readings()
        print(f"  [{i+1:2d}] T={r['temperature']:5.1f}C  H={r['humidity']:4.1f}%  "
              f"L={r['light']:6.1f}lux  Motion={'ON ' if r['motion'] else 'off'}  "
              f"Alerts={len(r['alerts'])}")
    print()
