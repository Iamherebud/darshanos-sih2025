# ------------------------------------------------------------
# state_machine.py
# Purpose:
#   Watch the live zone snapshot produced by generator.py
#   (sensors/outputs/zone_state.json), derive alert levels,
#   debounce/noise-filter them, and append human-readable
#   alerts to sensors/outputs/alerts.ndjson.
#
# Run:
#   In one terminal (from sensors/):  python simulator\generator.py
#   In another (from sensors/):       python aggregator\state_machine.py
#   Watch alerts:                     Get-Content .\outputs\alerts.ndjson -Wait
# ------------------------------------------------------------

import json
import time
from datetime import datetime
from pathlib import Path

# ----- Paths -----
ROOT = Path(__file__).resolve().parents[1]            # sensors/
STATE_FILE = ROOT / "outputs" / "zone_state.json"     # generator output (snapshot, rewritten every 2s)
ALERTS_FILE = ROOT / "outputs" / "alerts.ndjson"      # append-only alerts stream

# Ensure outputs folder exists (safe if already exists)
(ALERTS_FILE.parent).mkdir(parents=True, exist_ok=True)

# ----- Debounce memory -----
# We keep last seen state + how long we've been in it (ticks) to avoid flicker.
last_state = {}     # { "ZONE_ID": "GREEN"|"YELLOW"|"RED" }
steady_ticks = {}   # { "ZONE_ID": int }  consecutive ticks at the current state

# Tunables: how many consecutive reads before we "confirm" a state change?
DEBOUNCE_TICKS_YELLOW = 2   # ~2 seconds if we poll every 1s
DEBOUNCE_TICKS_RED    = 2

# Optionally suppress repeated identical alerts within this many seconds
REPEAT_SUPPRESS_SEC = 30
last_alert_time = {}  # {("ZONE_ID","LEVEL"): epoch_seconds}

def now_iso() -> str:
    """Return current time in ISO-8601 string."""
    return datetime.now().isoformat()

def now_epoch() -> float:
    """Return current epoch seconds (float)."""
    return time.time()

def suggestion_for(zone_id: str, level: str) -> str:
    """Simple playbook text based on level; you can specialize per zone if needed."""
    if level == "RED":
        return "Open extra lane, divert 20% to alternate gate, trigger PA message"
    if level == "YELLOW":
        return "Pre-alert volunteers; prepare signage; slow intake if possible"
    return "Normal"

def confirm_threshold(level: str) -> int:
    """How many steady ticks needed to confirm this level."""
    return DEBOUNCE_TICKS_RED if level == "RED" else DEBOUNCE_TICKS_YELLOW

def write_alert(zone_id: str, level: str, reason: str, metrics: dict):
    """Append one alert line to alerts.ndjson with suppression window."""
    key = (zone_id, level)
    tnow = now_epoch()
    # Suppress repeated identical alerts within REPEAT_SUPPRESS_SEC
    if key in last_alert_time and (tnow - last_alert_time[key]) < REPEAT_SUPPRESS_SEC:
        return
    last_alert_time[key] = tnow

    alert = {
        "ts": now_iso(),
        "zone_id": zone_id,
        "level": level,                   # YELLOW or RED
        "reason": reason,                 # capacity_warn|capacity_danger
        "metrics": metrics,               # {"count": ..., "state": ...}
        "suggestion": suggestion_for(zone_id, level)
    }
    with ALERTS_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(alert) + "\n")

def process_snapshot(snapshot: list):
    """
    snapshot is the JSON array from zone_state.json:
    [
      {"timestamp": "...", "zone_id": "MAIN_QUEUE", "count": 1234, "state": "YELLOW"},
      ...
    ]
    We confirm transitions into YELLOW/RED (with debounce) and emit alerts.
    """
    for item in snapshot:
        zid   = item.get("zone_id", "UNKNOWN")
        level = item.get("state", "GREEN")         # generator already mapped GREEN/YELLOW/RED
        count = int(item.get("count", 0))

        prev = last_state.get(zid, "GREEN")

        # If same as previous, increase steady tick count; else reset
        if level == prev:
            steady_ticks[zid] = steady_ticks.get(zid, 0) + 1
        else:
            steady_ticks[zid] = 1  # first tick in the new state

        # Only act when transitioning *into* YELLOW/RED and confirmed by debounce ticks
        if level in ("YELLOW", "RED") and level != prev:
            if steady_ticks[zid] >= confirm_threshold(level):
                # Emit alert line
                reason = "capacity_danger" if level == "RED" else "capacity_warn"
                write_alert(
                    zone_id=zid,
                    level=level,
                    reason=reason,
                    metrics={"count": count, "state": level}
                )

        # Update last seen state after processing
        last_state[zid] = level

def main_loop():
    """
    Poll zone_state.json once per second.
    If file is missing or temporarily invalid (being written), we wait and retry.
    """
    print(f"[{now_iso()}] state_machine: watching {STATE_FILE}")
    # Touch alerts file so `-Wait` watchers see it immediately
    ALERTS_FILE.touch(exist_ok=True)

    while True:
        try:
            if not STATE_FILE.exists():
                time.sleep(1.0)
                continue

            # Read the snapshot written by generator.py (atomic enough for our demo)
            raw = STATE_FILE.read_text(encoding="utf-8").strip()
            if not raw:
                time.sleep(1.0)
                continue

            data = json.loads(raw)  # should be a list of zone dicts
            if isinstance(data, list):
                process_snapshot(data)

        except json.JSONDecodeError:
            # File might be mid-write; brief wait and try again
            time.sleep(0.5)
        except Exception as e:
            # Log unexpected errors and keep running (demo resilience)
            print(f"[{now_iso()}] state_machine error: {e}")
            time.sleep(1.0)

        # Poll rate ~1 Hz
        time.sleep(1.0)

if __name__ == "__main__":
    try:
        main_loop()
    except KeyboardInterrupt:
        print(f"\n[{now_iso()}] state_machine: stopped by user")
