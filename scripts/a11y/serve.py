import os, sys, json
SP = os.path.dirname(os.path.abspath(__file__))
os.environ["VIPERBALL_DB_PATH"] = os.path.join(SP, "scratch.db")
REPO = sys.argv[1]
os.chdir(REPO); sys.path.insert(0, REPO)
from fastapi.testclient import TestClient
from api.main import app, sessions
c = TestClient(app)
sid = c.post("/sessions").json()["session_id"]
team = sys.argv[2] if len(sys.argv) > 2 else "Gonzaga"
r = c.post(f"/sessions/{sid}/dynasty", json={"coach_team": team, "coach_name": "Ada Lane"})
print("dyn", r.status_code, r.text[:300], flush=True)
r = c.post(f"/sessions/{sid}/dynasty/start-season", json={})
print("start", r.status_code, r.text[:200], flush=True)
r = c.post(f"/sessions/{sid}/season/simulate-week", json={})
print("week", r.status_code, r.text[:100], flush=True)
from engine import nil_economy as ne
dyn = sessions[sid]["dynasty"]
season = sessions[sid]["season"]
names = list(season.teams)[:6]
rows = []
for i, t in enumerate(names):
    p = season.teams[t].players[i]
    row = {"player": p.name, "pid": getattr(p, "player_id", ""), "pos": p.position, "ovr": 70 + i,
           "year": getattr(p, "year", "Junior"), "from": t,
           "to": names[(i + 1) % 6] if i % 3 else None,
           "reason": "playing_time", "why": "Wanted more playing time", "also": []}
    if i == 4:
        row["draft"] = 3
    rows.append(row)
ne.state(dyn).setdefault("portal_log", {})["2026"] = rows
json.dump({"sid": sid, "team": team, "teams": names, "player": rows[0]["player"],
           "pteam": rows[0]["from"]}, open(os.path.join(SP, "sess.json"), "w"))
import uvicorn
uvicorn.run(app, host="127.0.0.1", port=8765, log_level="warning")
