import json
import random
import time
from datetime import datetime
from pathlib import Path

# ---- paths ----
# this file is in sensors/simulator/, we write to sensors/outputs/
OUT_FILE = Path(__file__).resolve().parents[1] / "outputs" / "zone_state.json"

# ---- zone capacities (simple starter numbers) ----
zones = {
    "EAST_GATE":  {"safe": 1000, "warn": 1500, "danger": 2000},
    "MAIN_QUEUE": {"safe":  800, "warn": 1200, "danger": 1600},
    "SANCTUM":    {"safe":  500, "warn":  700, "danger":  900}
}

def state_for(count, caps):
    if count > caps["danger"]:
        return "RED"
    if count > caps["warn"]:
        return "YELLOW"
    return "GREEN"

def tick():
    frame = []
    now = datetime.now().isoformat()
    for zone, caps in zones.items():
        # simulate a random crowd count (some noise above danger to show RED)
        count = random.randint(0, caps["danger"] + 200)
        frame.append({
            "timestamp": now,
            "zone_id": zone,
            "count": count,
            "state": state_for(count, caps)
        })
    OUT_FILE.write_text(json.dumps(frame, indent=2), encoding="utf-8")
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Updated {OUT_FILE.name}")

if __name__ == "__main__":
    # update every 2 seconds
    while True:
        tick()
        time.sleep(2)
