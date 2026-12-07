"""Season calendar (engine/season_calendar.py): every game gets a real date,
and schedules, scores, game pages and officials' logs show it."""
import json
import random
import shutil
import time
from datetime import date
from pathlib import Path
from types import SimpleNamespace as NS

from engine.season_calendar import (generate_viperball_season_calendar, game_date,
                                    game_phase, short_date, long_date)

ROOT = Path(__file__).resolve().parent.parent


def _season(regular_weeks=12, bowls=(), playoff_weeks=(998, 999, 1000), year=2026):
    sched = [NS(week=w) for w in range(1, regular_weeks + 1)]
    bracket = [NS(week=w) for w in playoff_weeks]
    bowl_games = [NS(tier=t, game=NS(week=1001 + i)) for i, t in enumerate(bowls)]
    return NS(schedule=sched, playoff_bracket=bracket, bowl_games=bowl_games, calendar_year=year)


def test_calendar_anchors_2026():
    cal = {r["week"]: r for r in generate_viperball_season_calendar(2026)}
    assert cal[13]["date"] == "2026-11-28" and cal[13]["phase"] == "Rivalry Week"
    assert cal[16]["date"] == "2026-12-19"
    assert cal[17]["date"] == "2027-01-01"
    assert cal[18]["date"] == "2027-01-08"
    assert cal[19]["date"] == "2027-01-18"


def test_regular_season_ends_on_rivalry_week():
    s = _season(12)
    assert game_date(s, 12) == date(2026, 11, 28)
    assert game_phase(s, 12) == "Rivalry Week"
    assert game_date(s, 1) == date(2026, 9, 12)
    short = _season(8)
    assert game_date(short, 8) == date(2026, 11, 28)


def test_playoff_rounds():
    s = _season(12, playoff_weeks=(997, 998, 999, 1000))
    assert game_date(s, 997) == date(2026, 12, 19)
    assert game_date(s, 998) == date(2027, 1, 1)
    assert game_date(s, 999) == date(2027, 1, 8)
    assert game_date(s, 1000) == date(2027, 1, 18)
    big = _season(12, playoff_weeks=(996, 997, 998, 999, 1000))
    assert game_date(big, 996) == date(2026, 12, 19)
    assert game_date(big, 997) == date(2026, 12, 26)
    assert game_phase(big, 997) == "Playoff Second Round"


def test_bowls_run_mid_december_to_new_years_day():
    s = _season(12, bowls=(1, 1, 2, 2) + (3,) * 12)
    days = [game_date(s, 1001 + i) for i in range(16)]
    assert days[0] == days[1] == date(2027, 1, 1)
    assert days[2] == days[3] == date(2026, 12, 31)
    assert min(days) == date(2026, 12, 19)
    assert all(date(2026, 12, 19) <= d <= date(2027, 1, 1) for d in days)
    assert len(set(days)) < len(days)          # several on some days


def test_formats():
    d = date(2026, 11, 28)
    assert short_date(d) == "Sat, Nov 28"
    assert long_date(d) == "Saturday, November 28, 2026"


def test_pages_show_dates(tmp_path, monkeypatch):
    monkeypatch.setenv("VIPERBALL_DB_PATH", str(tmp_path / "c.db"))
    from fastapi.testclient import TestClient
    import api.main as api
    from api import sim_jobs
    src = sorted((ROOT / "data" / "teams").glob("*.json"))
    sel = [src[round(i * (len(src) - 1) / 15)] for i in range(16)]
    league = tmp_path / "teams"
    league.mkdir()
    names = []
    for f in sel:
        shutil.copy(f, league / f.name)
        info = json.loads(f.read_text())["team_info"]
        names.append(info.get("school") or info["school_name"])
    monkeypatch.setattr(api, "TEAMS_DIR", str(league))
    random.seed(3)
    client = TestClient(api.app)
    sid = client.post("/sessions", json={}).json()["session_id"]
    base = f"/sessions/{sid}"
    client.post(base + "/season", json={"name": "Calendar", "ai_seed": 3, "games_per_team": 4,
                                        "playoff_size": 4, "bowl_count": 3,
                                        "conferences": {"A": names[:8], "B": names[8:]}}).raise_for_status()
    client.post(base + "/season/portal/skip")

    def wait():
        end = time.time() + 300
        while sim_jobs.running(sid):
            assert time.time() < end
            time.sleep(0.3)
    client.post(base + "/season/simulate-rest", json={}).raise_for_status()
    wait()
    client.post(base + "/season/bowls").raise_for_status()
    wait()
    client.post(base + "/season/playoffs").raise_for_status()
    wait()
    season = api.sessions[sid]["season"]
    last = max(g.week for g in season.schedule)
    stats = f"/stats/college/{sid}"
    sched = client.get(stats + "/schedule").text
    assert "Sat, Nov 28" in sched and ">Date<" in sched
    assert "Bowl games" in sched and "Bowls (Wk" not in sched
    week = client.get(stats + f"/week/{last}").text
    assert "Saturday, November 28, 2026, Rivalry Week" in week
    bowls = client.get(stats + "/week/1001").text
    assert "to January 1, 2027" in bowls or "2026" in bowls
    game = client.get(stats + f"/game/{last}/0").text
    assert "Saturday, November 28, 2026" in game
    final = client.get(stats + "/game/1000/0").text
    assert "Monday, January 18, 2027" in final and "National Championship" in final
    ref = next(c for c in season.referee_pool.cards.values() if c.game_log)
    page = client.get(stats + f"/referee/{ref.full_name}").text
    assert ">Date<" in page and ("Sat, " in page or "Fri, " in page or "Mon, " in page)


def test_any_start_year():
    from engine.season_calendar import season_year
    old = _season(12, playoff_weeks=(998, 999, 1000), year=1985)
    assert game_date(old, 12) == date(1985, 11, 30)
    assert game_date(old, 1000) == date(1986, 1, 20)
    named = NS(calendar_year=None, name="1995 CVL Season")
    assert season_year(named) == 1995
    assert season_year(NS(calendar_year=None, name="Spring league")) == 2026
