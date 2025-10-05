TEAM SETUP – How to run the Sensors & Alerts pipeline locally

Owner: Shriyans (Systems & Sensors Prototype)

===========================================================
0) REPO AND PREREQUISITES

Clone the repo:
git clone https://github.com/
<your-username>/darshanos-sih2025.git
cd darshanos-sih2025

Use Python 3.10 or later.

Windows (PowerShell):
cd sensors
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

macOS/Linux:
cd sensors
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

If requirements.txt is missing, install manually:
pip install numpy pandas pyyaml

===========================================================

START THE LIVE SIMULATION (TWO TERMINALS)
===========================================================

Open two terminals at darshanos-sih2025/sensors.

Terminal A – Sensor Simulator:
python simulator/generator.py
You will see logs every 2 seconds like:
[16:08:27] Updated zone_state.json
🚌 Event started at EAST_GATE: 5 ticks (x1.4)
🔦 IR burst at MAIN_QUEUE: +97

Terminal B – Alert Engine:
python aggregator/state_machine.py
This watches the snapshot and appends alerts when zones flip YELLOW or RED or hit panic/evac escalations.

Optional Terminal C – Tail alerts:
Windows:
Get-Content outputs/alerts.ndjson -Wait
macOS/Linux:
tail -f outputs/alerts.ndjson

===========================================================
2) WHERE IS THE DATA I SHOULD USE?

Live snapshot (poll every 1–2 seconds):
sensors/outputs/zone_state.json
Fields: timestamp, zone_id, count, state

Alert stream (read line-by-line):
sensors/outputs/alerts.ndjson
Each line: ts, zone_id, level, reason, metrics, suggestion

Consumers by role:

Dashboard:
- Color zones by “state” from zone_state.json.
- Show toast or list item for each new line in alerts.ndjson.

ML / Prediction:
- Use zone_state.json snapshots as “actuals” to validate short-term forecasts.
- Optionally log snapshots to CSV for training.

Example quick logger (Python):
import json, time, csv, pathlib
out = pathlib.Path("sensors/outputs/zone_state.json")
with open("sensors/outputs/snapshot_log.csv","a",newline="") as f:
w = csv.writer(f)
w.writerow(["timestamp","zone_id","count","state"])
while True:
data = json.loads(out.read_text())
for row in data:
w.writerow([row["timestamp"], row["zone_id"], row["count"], row["state"]])
time.sleep(2)

Emergency / Volunteer:
- Trigger workflows on new alert lines (RED first, then panic/evac).
- Use the “suggestion” field directly for PA or TTS.

===========================================================
3) TUNING FOR DEMOS (INSTANT RESULTS)

Open sensors/simulator/generator.py and set:

SURGE_ON       = True
SURGE_ZONES    = {"EAST_GATE", "MAIN_QUEUE"}
SURGE_MINUTE   = 0          # instant surge for demo
SURGE_DURATION = 6
SURGE_FACTOR   = 1.9


Lower thresholds to make YELLOW/RED fire faster if needed:
zones = {
"EAST_GATE": {"safe":600, "warn":900, "danger":1200},
"MAIN_QUEUE": {"safe":500, "warn":800, "danger":1100},
"SANCTUM": {"safe":300, "warn":500, "danger":700}
}

===========================================================
4) FILE FORMATS (FOR DEVS)

zone_state.json – rewritten every 2 seconds
[
{ "timestamp":"2025-10-05T16:08:27.558383",
"zone_id":"EAST_GATE",
"count":2400,
"state":"RED" },
{ "timestamp":"2025-10-05T16:08:27.558383",
"zone_id":"MAIN_QUEUE",
"count":1920,
"state":"RED" }
]

alerts.ndjson – append-only stream (one JSON object per line)
{"ts":"2025-10-05T16:08:27.559131","zone_id":"MAIN_QUEUE","level":"RED","reason":"capacity_danger","metrics":{"count":1920,"state":"RED"},"suggestion":"Open extra lane, divert 20% to alternate gate, trigger PA message"}
{"ts":"2025-10-05T16:08:32.102003","zone_id":"MAIN_QUEUE","level":"RED","reason":"panic_risk","metrics":{"count":1890,"state":"RED","danger":1600},"suggestion":"Hold intake immediately, open overflow gate, push calming PA message."}
{"ts":"2025-10-05T16:08:35.442311","zone_id":"MAIN_QUEUE","level":"RED","reason":"evacuation_advice","metrics":{"count":1805,"state":"RED","red_sustain_ticks":5},"suggestion":"Stage marshals, open overflow corridor for MAIN_QUEUE, prepare phased evacuation route."}

===========================================================
5) COMMON ISSUES & QUICK FIXES

“watching zone_state.json” but no alerts:
Alerts fire only on state changes or escalations.
Set SURGE_MINUTE = 0 or lower thresholds.
Ensure both scripts are running.

Windows cannot activate venv:
Run PowerShell as Admin once:
Set-ExecutionPolicy RemoteSigned -Scope CurrentUser
Then:
venv\Scripts\activate

Nothing appears when tailing alerts:
Normal until first alert is written; keep window open.

Git keeps tracking zone_state.json:
Run:
git rm --cached sensors/outputs/zone_state.json
