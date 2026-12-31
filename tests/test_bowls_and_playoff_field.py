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
    # Pick a field that differs from the top of the standings before the
    # final regular-season week announces it.
    from engine.season import Season
    monkeypatch.setattr(Season, "get_playoff_teams",
                        lambda self, n=4: self.get_standings_sorted()[-n:])
    client, base, season, sim_jobs, sid = _season(tmp_path, monkeypatch)
    field = {t.team_name for t in season.get_standings_sorted()[-4:]}
    # Both fields are announced, but no postseason game has been played.
    assert season._postseason_announced
    assert set(season.playoff_seeds) == field
    assert season.playoff_bracket and all(not g.completed for g in season.playoff_bracket)
    assert season.bowl_games and all(not b.game.completed for b in season.bowl_games)
    assert all(g.home_score is None and g.away_score is None for g in season.playoff_bracket)
    assert season.champion is None
    bowl_teams = {x for bg in season.bowl_games for x in (bg.game.home_team, bg.game.away_team)}
    assert bowl_teams and not (bowl_teams & field)
    before = list(season.postseason_field())
    bowls = [(b.name, b.game.home_team, b.game.away_team) for b in season.bowl_games]
    opening = [(g.home_team, g.away_team) for g in season.playoff_bracket]
    response = client.get(base + "/season/playoff-bracket")
    response.raise_for_status()
    assert response.json()["field"] == before
    assert len(response.json()["bracket"]) == len(opening)
    assert response.json()["rounds"]
    response = client.get(base + "/season/bowl-results")
    response.raise_for_status()
    assert all(not b["game"]["completed"] for b in response.json()["bowl_results"])
    # The postseason page shows one section at a time: the field, the
    # results and the bowls each have their own view.
    views = {v: client.get(f"/stats/college/{sid}/playoffs?view={v}") for v in ("field", "results", "bowls")}
    for page in views.values():
        page.raise_for_status()
    assert "Playoff field (4 teams)" in views["field"].text
    assert "The postseason field is final" in views["field"].text
    assert "Scheduled" in views["results"].text + views["bowls"].text
    # The selected teams are retained even if the selector would now change.
    monkeypatch.setattr(Season, "get_playoff_teams",
                        lambda self, n=4: self.get_standings_sorted()[:n])
    client.post(base + "/season/bowls").raise_for_status()
    _wait(sim_jobs, sid)
    assert all(b.game.completed for b in season.bowl_games)
    assert not any(g.completed for g in season.playoff_bracket)
    assert before == season.postseason_field()
    assert bowls == [(b.name, b.game.home_team, b.game.away_team) for b in season.bowl_games]
    # Only six teams are left, so at most three bowls are played.
    assert len(season.bowl_games) <= 3
    client.post(base + "/season/playoffs").raise_for_status()
    _wait(sim_jobs, sid)
    played = {x for g in season.playoff_bracket for x in (g.home_team, g.away_team)}
    assert played == field
    assert not (played & bowl_teams)
    assert all(g.completed for g in season.playoff_bracket)
    assert len(season.playoff_bracket) == 3
    assert opening == [(g.home_team, g.away_team) for g in season.playoff_bracket[:len(opening)]]
    assert before == season.postseason_field()
    assert season.champion in field
