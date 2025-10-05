# ==============================================
#  generator.py  —  Temple Crowd Sensor Simulator
# ==============================================
# This script simulates real-time sensor data for multiple temple zones.
# It pretends that IR / pressure sensors are counting people at various gates
# and updates a JSON file (zone_state.json) every 2 seconds.
# The output is then used by the dashboard for visualization and alerts.
# ==============================================

import json          # for writing output in JSON format
import random        # to add randomness / noise in counts
import time          # for adding time delays between updates
import math          # for realistic smooth crowd patterns (using Gaussian bumps)
from datetime import datetime  # for timestamps
from pathlib import Path       # for safely handling file paths across OSes

# ---------------- PATH SETUP ----------------
# This code figures out where to save the output JSON file.
# __file__ = current script path, .parents[1] = go up one directory (../)
# Then go inside the 'outputs' folder and create 'zone_state.json'.
OUT_FILE = Path(__file__).resolve().parents[1] / "outputs" / "zone_state.json"

# ---------------- ZONE CAPACITIES ----------------
# Each zone in the temple has three thresholds:
# safe    -> comfortable number of people
# warn    -> start of crowding
# danger  -> overcrowded, unsafe
zones = {
    "EAST_GATE":  {"safe": 1000, "warn": 1500, "danger": 2000},
    "MAIN_QUEUE": {"safe":  800, "warn": 1200, "danger": 1600},
    "SANCTUM":    {"safe":  500, "warn":  700, "danger":  900}
}

# ---------------- RUNTIME CONTROLS ----------------
# These variables let us simulate a "festival surge" or event spike.
# SURGE_ON       -> whether surge simulation is active
# SURGE_ZONES    -> which zones experience surge
# SURGE_MINUTE   -> after how many minutes from start the surge begins
# SURGE_DURATION -> how long the surge lasts
# SURGE_FACTOR   -> how intense the surge is (multiplies base count)
SURGE_ON       = True
SURGE_ZONES    = {"EAST_GATE", "MAIN_QUEUE"}
SURGE_MINUTE   = 0          # start now
SURGE_DURATION = 5          # minutes
SURGE_FACTOR   = 2.5


# Record the script start time so we can calculate runtime later
START_TS = datetime.now()

# ---------------- STATE COLOR DECISION ----------------
def state_for(count, caps):
    """
    Given the current count and capacity thresholds,
    returns the color status for that zone:
    - GREEN  : Safe
    - YELLOW : Getting crowded
    - RED    : Overcrowded / unsafe
    """
    if count > caps["danger"]:
        return "RED"
    if count > caps["warn"]:
        return "YELLOW"
    return "GREEN"

# ---------------- DAILY CROWD PATTERN ----------------
def baseline_multiplier(minute_of_day: int) -> float:
    """
    Simulates a realistic crowd pattern through the day.
    Uses Gaussian (bell curve) functions to create two peaks:
      - A small morning bump around 09:00 AM
      - A larger evening peak around 06:30 PM
    Returns a multiplier (e.g. 0.5x in early morning, 2x during peak)
    which scales each zone's 'safe' capacity.
    """
    morning_center = 540   # 9:00 AM in minutes (9*60)
    evening_center = 1110  # 6:30 PM in minutes (18*60 + 30)
    morning_width = 220    # width controls how wide the peak spreads
    evening_width = 380

    # Two Gaussian bumps (morning smaller, evening larger)
    morning = math.exp(-((minute_of_day - morning_center) ** 2) / (2 * morning_width ** 2)) * 0.5
    evening = math.exp(-((minute_of_day - evening_center) ** 2) / (2 * evening_width ** 2)) * 1.0

    # Add a small baseline so counts never drop to 0 even at night
    return 0.35 + (morning + evening) * 1.8

# ---------------- HELPER FOR RUNTIME MINUTES ----------------
def current_runtime_minutes(now_dt: datetime) -> int:
    """
    Returns how many minutes have passed since the script started.
    Used to trigger the festival surge at a fixed time after start.
    """
    return int((now_dt - START_TS).total_seconds() // 60)

# ---------------- CROWD COUNT SIMULATION ----------------
def simulate_count_for_zone(zone: str, caps: dict, now_dt: datetime) -> int:
    """
    Generates a realistic crowd count for one zone.
    Factors considered:
      - Time of day (via baseline_multiplier)
      - Random noise (jitter)
      - Optional festival surge window
      - Max cap to avoid unrealistically large numbers
    """
    # Convert current time into minutes of day (0–1439)
    minute_of_day = now_dt.hour * 60 + now_dt.minute
    # Get how many minutes since script started
    run_minutes = current_runtime_minutes(now_dt)

    # Compute base count as safe capacity × daily pattern
    mult = baseline_multiplier(minute_of_day)
    base = int(caps["safe"] * mult)

    # Add random variation (±25% of safe)
    jitter = random.randint(0, max(1, int(caps["safe"] * 0.25)))
    count = base + jitter

    # If surge is active and this zone is affected → spike the crowd
    if SURGE_ON and zone in SURGE_ZONES:
        if SURGE_MINUTE <= run_minutes < SURGE_MINUTE + SURGE_DURATION:
            count = int(count * SURGE_FACTOR)

    # Limit the count to avoid going too far above danger (cap at 120%)
    max_allowed = caps["danger"] + int(caps["danger"] * 0.2)
    return max(0, min(count, max_allowed))

# ---------------- MAIN UPDATE FUNCTION ----------------
def tick():
    """
    Called once every 2 seconds.
    Builds the full data frame for all zones,
    writes it to zone_state.json, and prints a log line.
    """
    frame = []                       # list to hold all zone readings
    now_dt = datetime.now()           # current datetime
    now_iso = now_dt.isoformat()      # formatted timestamp

    for zone, caps in zones.items():
        count = simulate_count_for_zone(zone, caps, now_dt)
        frame.append({
            "timestamp": now_iso,
            "zone_id": zone,
            "count": count,
            "state": state_for(count, caps)
        })

    # Save the frame as a pretty JSON file
    OUT_FILE.write_text(json.dumps(frame, indent=2), encoding="utf-8")

    # Print a console update message every cycle
    print(f"[{now_dt.strftime('%H:%M:%S')}] Updated {OUT_FILE.name}")

# ---------------- MAIN LOOP ----------------
if __name__ == "__main__":
    """
    The program keeps running forever, updating every 2 seconds.
    You can stop it manually with Ctrl + C.
    """
    while True:
        tick()          # simulate one frame and write JSON
        time.sleep(2)   # wait 2 seconds before next update
