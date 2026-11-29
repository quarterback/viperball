"""Game day pages: the preview before the human coach's next game, the
choices that simulate the week, and the live replay of a finished game."""
from pathlib import Path
import json
import random
import re
import shutil
import time

ROOT = Path(__file__).resolve().parents[1]


def _league(tmp_path, monkeypatch):
    monkeypatch.setenv("VIPERBALL_DB_PATH", str(tmp_path / "gd.db"))
    from fastapi.testclient import TestClient
    import api.main as api
    source = sorted((ROOT / "data" / "teams").glob("*.json"))
    selected = [source[round(i * (len(source) - 1) / 15)] for i in range(16)]
    league = tmp_path / "teams"
    league.mkdir()
    names = []
    for path in selected:
        shutil.copy(path, league / path.name)
        info = json.loads(path.read_text())["team_info"]
        names.append(info.get("school") or info["school_name"])
    monkeypatch.setattr(api, "TEAMS_DIR", str(league))
    random.seed(20261129)
    client = TestClient(api.app)
    sid = client.post("/sessions", json={}).json()["session_id"]
    base = f"/sessions/{sid}"
    client.post(base + "/season", json={"name": "Game day season", "ai_seed": 20261129,
        "human_teams": [names[0]], "games_per_team": 10, "playoff_size": 4, "bowl_count": 0,
        "conferences": {"East": names[:8], "West": names[8:]}}).raise_for_status()
    client.post(base + "/season/portal/skip").raise_for_status()
    return client, api, sid, names


def _wait_for_job(sid, limit=300):
    from api import sim_jobs
    end = time.time() + limit
    while sim_jobs.running(sid):
        assert time.time() < end, "sim job did not finish"
        time.sleep(0.5)
    job = sim_jobs.get(sid)
    assert job is None or not job.error, job.error


def test_game_day_flow(tmp_path, monkeypatch):
    client, api, sid, names = _league(tmp_path, monkeypatch)
    from stats_site.router import _next_human_game
    season = api.sessions[sid]["season"]
    nxt = _next_human_game(season)
    assert nxt and names[0] in (nxt["home"], nxt["away"])
    w, i = nxt["week"], nxt["game_idx"]
    prefix = f"/stats/college/{sid}"
    preview = prefix + f"/preview/{w}/{i}"

    # The preview of an unplayed game, built from real data.
    page = client.get(preview)
    assert page.status_code == 200, page.text[:400]
    for text in ("How do you want to play it?", "Watch it live", "Sim to halftime",
                 "Sim to the final", "Tale of the tape", "On the sidelines", "Players to watch"):
        assert text in page.text
    # Nothing that would need engine work, and nothing invented before kickoff.
    assert "Call the plays yourself" not in page.text
    assert "Coin toss" not in page.text and "Your adjustments" not in page.text

    # The live route sends an unplayed game back to the preview.
    r = client.get(prefix + f"/live/{w}/{i}", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].endswith(f"/preview/{w}/{i}")

    # A choice starts the same sim job the season page uses, week by week,
    # until the game is played, then lands on the live replay.
    r = client.post(preview, data={"then": "live"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].endswith("?then=live")
    for _ in range(20):
        _wait_for_job(sid)
        r = client.get(preview + "?then=live", follow_redirects=False)
        if r.status_code == 303:
            break
        assert "Earlier games first" in r.text
        client.post(preview, data={"then": "live"}, follow_redirects=False)
    assert r.status_code == 303, "game never got played"
    assert r.headers["location"] == f"/stats/college/{sid}/live/{w}/{i}"
    assert season.schedule  # same season object, game now final

    # The live page embeds the plays as JSON for live.js.
    live = client.get(prefix + f"/live/{w}/{i}")
    assert live.status_code == 200
    assert 'aria-live="polite"' in live.text and "/stats/static/live.js" in live.text
    raw = re.search(r'<script type="application/json" id="live-data">(.*?)</script>', live.text, re.S).group(1)
    data = json.loads(raw)
    assert data["plays"] and 0 < data["half"] <= len(data["plays"])
    first = data["plays"][0]
    for key in ("q", "c", "o", "sit", "call", "det", "hs", "as", "at", "to", "gain", "st"):
        assert key in first
    # Codes like ZB13 and HEAVY go in the chips, never in the sentence. A
    # position tag only comes before a surname, after a full first mention.
    for pl in data["plays"]:
        assert not re.search(r"\b[A-Z]{2}\d+\b(?! [A-Z])", pl["call"]), pl["call"]
        assert "—" not in pl["call"] and "HEAVY" not in pl["call"]
    assert "Halftime" in live.text and "First half numbers" in live.text

    # Sim to halftime opens the replay at the break; the game page is the final.
    r = client.get(preview + "?then=half", follow_redirects=False)
    assert r.headers["location"].endswith(f"/live/{w}/{i}?start=half")
    r = client.get(preview + "?then=final", follow_redirects=False)
    assert r.headers["location"].endswith(f"/game/{w}/{i}")

    # Every finished game can be replayed from its compact tape, even one
    # that did not keep its full play by play.
    other = None
    for wk in sorted({g.week for g in season.schedule}):
        games = [g for g in season.schedule if g.week == wk]
        for idx, g in enumerate(games):
            if g.completed and names[0] not in (g.home_team, g.away_team):
                other = (wk, idx)
                break
        if other:
            break
    assert other
    r = client.get(prefix + f"/live/{other[0]}/{other[1]}", follow_redirects=False)
    assert r.status_code == 200
    raw = re.search(r'<script type="application/json" id="live-data">(.*?)</script>', r.text, re.S).group(1)
    assert json.loads(raw)["plays"]
    page = client.get(prefix + f"/game/{other[0]}/{other[1]}")
    assert 'id="tab-field"' in page.text and 'id="tape-data"' in page.text

    # A game from an older save, with neither the full log nor the tape,
    # still goes to the game page.
    g = [x for x in season.schedule if x.week == other[0]][other[1]]
    g.full_result = {k: v for k, v in g.full_result.items() if k != "tape"}
    r = client.get(prefix + f"/live/{other[0]}/{other[1]}", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].endswith(f"/game/{other[0]}/{other[1]}")
    page = client.get(prefix + f"/game/{other[0]}/{other[1]}")
    assert page.status_code == 200 and 'id="tab-field"' not in page.text


def test_final_choice_lands_on_game_page(tmp_path, monkeypatch):
    client, api, sid, names = _league(tmp_path, monkeypatch)
    from stats_site.router import _next_human_game
    season = api.sessions[sid]["season"]
    nxt = _next_human_game(season)
    w, i = nxt["week"], nxt["game_idx"]
    preview = f"/stats/college/{sid}/preview/{w}/{i}"
    client.post(preview, data={"then": "final"}, follow_redirects=False)
    for _ in range(20):
        _wait_for_job(sid)
        r = client.get(preview + "?then=final", follow_redirects=False)
        if r.status_code == 303:
            break
        client.post(preview, data={"then": "final"}, follow_redirects=False)
    assert r.headers["location"] == f"/stats/college/{sid}/game/{w}/{i}"
    assert client.get(r.headers["location"]).status_code == 200
