"""Programs a player adds: home state, starting level, colors, staff and roster.

Covers the single season setup form and the dynasty Programs form.
"""

import os
import random
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("VIPERBALL_DB_PATH", os.path.join(tempfile.mkdtemp(), "custom.db"))


def test_spec_needs_a_known_home_state():
    from engine.custom_programs import make_spec
    with pytest.raises(ValueError, match="home state"):
        make_spec("Lake Erie Tech", "ACC")
    with pytest.raises(ValueError, match="isn't a state"):
        make_spec("Lake Erie Tech", "ACC", state="Ohio")
    spec = make_spec("Lake Erie Tech", "ACC", state="oh", program_archetype="regional_power",
                     colors=["#0A7D4F", "green", "#ffd400"])
    assert spec["state"] == "OH"
    assert spec["prestige"] == 56  # middle of Regional Power, 45 to 68
    assert spec["colors"] == ["#0a7d4f", "#ffd400"]


def _client():
    random.seed(2026)
    from fastapi.testclient import TestClient
    import main
    return TestClient(main.fastapi_app)


def test_single_season_adds_and_coaches_a_new_program():
    import api.main as api
    from stats_site.router import _setup_data, _team_colors
    c = _client()
    page = c.get("/stats/college/new")
    assert page.status_code == 200 and 'name="np0_state"' in page.text
    conf = sorted(_setup_data()["conferences"])[0]
    r = c.post("/stats/college/new", follow_redirects=False, data={
        "name": "T", "playoff_size": "8", "ai_seed": "7",
        "np0_team_name": "Lake Erie Tech", "np0_conference": conf, "np0_city": "Sandusky",
        "np0_state": "OH", "np0_program_archetype": "regional_power",
        "np0_color1": "#0a7d4f", "np0_color2": "#ffd400", "np0_coach": "1",
    })
    assert r.status_code == 303 and "err=" not in r.headers["location"]
    season = api.sessions[r.headers["location"].split("/")[3]]["season"]
    team = season.teams["Lake Erie Tech"]
    assert (team.state, team.city, team.prestige) == ("OH", "Sandusky", 56)
    assert len(team.players) > 30
    assert season.human_teams == ["Lake Erie Tech"]
    assert "Lake Erie Tech" in season.coaching_staffs
    assert "Lake Erie Tech" in season.conferences[conf]
    assert _team_colors("Lake Erie Tech") == ["#0a7d4f", "#ffd400"]


def test_single_season_rejects_a_program_without_a_state():
    c = _client()
    r = c.post("/stats/college/new", follow_redirects=False, data={
        "name": "T", "np0_team_name": "Nowhere State", "np0_conference": "ACC",
    })
    assert "err=" in r.headers["location"] and "home%20state" in r.headers["location"]


def test_dynasty_program_keeps_state_and_colors():
    import api.main as api
    c = _client()
    sid = c.post("/sessions", json={}).json()["session_id"]
    c.post(f"/sessions/{sid}/dynasty", json={"coach_team": "Gonzaga", "dynasty_name": "T"}).raise_for_status()
    conf = next(iter(api.sessions[sid]["dynasty"].conferences))
    r = c.post("/stats/do", follow_redirects=False, data={
        "_path": f"/sessions/{sid}/dynasty/program/add", "_back": "/stats/",
        "team_name": "Columbia Gorge", "conference": conf, "state": "OR", "city": "Hood River",
        "program_archetype": "underdog", "color1": "#1d4ed8", "color2": "#f97316",
    })
    assert "err=" not in r.headers["location"]
    spec = api.sessions[sid]["dynasty"].custom_programs[-1]
    assert (spec["state"], spec["prestige"], spec["colors"]) == ("OR", 19, ["#1d4ed8", "#f97316"])
    c.post(f"/sessions/{sid}/dynasty/start-season", json={}).raise_for_status()
    team = api.sessions[sid]["season"].teams["Columbia Gorge"]
    assert (team.state, team.city) == ("OR", "Hood River")
