"""A team in the playoff never plays a bowl (README, Postseason). The field
is picked before the bowls and kept; if too few teams are left, fewer
bowls are played."""
import json
import random
import shutil
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _season(tmp_path, monkeypatch, n=10, playoff=4, bowls=4):
    monkeypatch.setenv("VIPERBALL_DB_PATH", str(tmp_path / "b.db"))
    from fastapi.testclient import TestClient
    import api.main as api
    from api import sim_jobs
    src = sorted((ROOT / "data" / "teams").glob("*.json"))
    sel = [src[round(i * (len(src) - 1) / (n - 1))] for i in range(n)]
    league = tmp_path / "teams"
    league.mkdir()
    names = []
    for f in sel:
        shutil.copy(f, league / f.name)
        info = json.loads(f.read_text())["team_info"]
        names.append(info.get("school") or info["school_name"])
    monkeypatch.setattr(api, "TEAMS_DIR", str(league))
    random.seed(7)
    client = TestClient(api.app)
    sid = client.post("/sessions", json={}).json()["session_id"]
    base = f"/sessions/{sid}"
    client.post(base + "/season", json={"name": "Bowl field", "ai_seed": 7, "games_per_team": 5,
                                        "playoff_size": playoff, "bowl_count": bowls,
                                        "conferences": {"One": names}}).raise_for_status()
    client.post(base + "/season/portal/skip")
    client.post(base + "/season/simulate-rest", json={}).raise_for_status()
    end = time.time() + 300
    while sim_jobs.running(sid):
        assert time.time() < end
        time.sleep(0.3)
    return client, base, api.sessions[sid]["season"], sim_jobs, sid


def _wait(sim_jobs, sid):
    end = time.time() + 300
    while sim_jobs.running(sid):
        assert time.time() < end
        time.sleep(0.3)


def test_playoff_teams_never_play_a_bowl(tmp_path, monkeypatch):
    client, base, season, sim_jobs, sid = _season(tmp_path, monkeypatch)
    # Pick a playoff field that differs from the top of the standings, the
    # way auto bids and the power index can.
    worst = [t for t in season.get_standings_sorted()][-4:]
    monkeypatch.setattr(season, "get_playoff_teams", lambda n=4: worst[:n])
    client.post(base + "/season/bowls").raise_for_status()
    _wait(sim_jobs, sid)
    bowl_teams = {x for bg in season.bowl_games for x in (bg.game.home_team, bg.game.away_team)}
    field = {t.team_name for t in worst}
    assert bowl_teams and not (bowl_teams & field)
    # Only six teams are left, so at most three bowls are played.
    assert len(season.bowl_games) <= 3
    client.post(base + "/season/playoffs").raise_for_status()
    _wait(sim_jobs, sid)
    played = {x for g in season.playoff_bracket for x in (g.home_team, g.away_team)}
    assert played <= field
    assert not (played & bowl_teams)
