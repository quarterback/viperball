"""Stats built from Viperball's own rules replace WPA.

A team gets six downs to gain 20 yards. Series, conversions, 6th down
choices, snap kick points, lateral chains and field flips are counted from
the play by play (engine/native_stats.py). Players get conversions and
stops instead of WPA, and no page shows WPA any more.
"""

import json
import random
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _play(side, down, result, play_type="run", fp=40, players=None, defenders=None, yards=5, poss=None):
    return {"snap_possession": side, "possession": poss or side, "down": down, "result": result,
            "play_type": play_type, "field_position": fp, "yards": yards,
            "players": players or [f"HB1 {side} back"], "defenders": defenders or []}


def test_series_conversions_and_stops_from_play_by_play():
    from engine.native_stats import team_native_stats, player_credits
    plays = [
        # Home converts on 3rd down; a 1st down penalty does not start a new set.
        _play("home", 1, "penalty", "penalty"),
        _play("home", 1, "gain"),
        _play("home", 2, "gain"),
        _play("home", 3, "first_down", players=["SB2 Ana Ruiz"]),
        # Next set: fails and punts on 6th down.
        _play("home", 1, "gain"), _play("home", 2, "gain"), _play("home", 3, "gain"),
        _play("home", 4, "gain"), _play("home", 5, "gain"),
        _play("home", 6, "punt", "punt", fp=35),
        # Away starts at its own 20 (the home team's 80): a 45 yard flip.
        _play("away", 1, "gain", fp=20), _play("away", 2, "gain"), _play("away", 3, "gain"),
        _play("away", 4, "gain"), _play("away", 5, "gain"),
        _play("away", 6, "turnover_on_downs", defenders=["DL9 Kim Lee"], poss="home"),
        # Home snap kicks on 6th down and makes it.
        _play("home", 1, "gain"), _play("home", 2, "gain"), _play("home", 3, "gain"),
        _play("home", 4, "gain"), _play("home", 5, "gain"),
        _play("home", 6, "successful_kick", "drop_kick"),
    ]
    home = team_native_stats(plays, "home")
    away = team_native_stats(plays, "away")
    assert home["series"] == 3 and home["series_converted"] == 1
    assert home["conversion_rate"] == 33.3 and home["downs_per_conversion"] == 3.0
    assert home["sixth_down"]["punt"] == 1 and home["sixth_down"]["snap_kick_made"] == 1
    assert home["snap_kick_points_per_try"] == 5.0
    assert home["field_flip_per_punt"] == 45.0
    assert away["series"] == 1 and away["series_converted"] == 0
    assert away["sixth_down"]["went_for_it"] == 1 and away["sixth_down"]["converted"] == 0
    credit = player_credits(plays)
    assert credit[("home", "SB2 Ana Ruiz")]["conversions"] == 1
    assert credit[("home", "DL9 Kim Lee")]["stops"] == 1


def test_every_game_counts_series_and_credits_match():
    import glob
    from engine.game_engine import ViperballEngine, load_team_from_json
    files = sorted(glob.glob(str(ROOT / "data" / "teams" / "*.json")))
    random.seed(4)
    for g in range(3):
        a, b = random.sample(files, 2)
        r = ViperballEngine(load_team_from_json(a), load_team_from_json(b), seed=g).simulate_game()
        for side in ("home", "away"):
            nat = r["stats"][side]["native"]
            assert nat["series"] > 5 and 0 <= nat["conversion_rate"] <= 100
            assert sum(p.get("conversions", 0) for p in r["player_stats"][side]) == nat["series_converted"]


def test_pages_show_series_stats_and_no_wpa(tmp_path, monkeypatch):
    monkeypatch.setenv("VIPERBALL_DB_PATH", str(tmp_path / "series.db"))
    from fastapi.testclient import TestClient
    import api.main as api
    source = sorted((ROOT / "data" / "teams").glob("*.json"))
    selected = [source[round(i * (len(source) - 1) / 7)] for i in range(8)]
    league = tmp_path / "teams"
    league.mkdir()
    names = []
    for path in selected:
        shutil.copy(path, league / path.name)
        info = json.loads(path.read_text())["team_info"]
        names.append(info.get("school") or info["school_name"])
    monkeypatch.setattr(api, "TEAMS_DIR", str(league))
    random.seed(20261206)
    client = TestClient(api.app)
    sid = client.post("/sessions", json={}).json()["session_id"]
    base = f"/sessions/{sid}"
    client.post(base + "/season", json={"name": "Series season", "ai_seed": 20261206,
        "games_per_team": 7, "playoff_size": 0, "bowl_count": 0,
        "conferences": {"One": names}}).raise_for_status()
    client.post(base + "/season/portal/skip")
    client.post(base + "/season/simulate-week", json={}).raise_for_status()
    import re
    import time
    from api import sim_jobs
    end = time.time() + 300
    while sim_jobs.running(sid):
        assert time.time() < end
        time.sleep(0.5)
    prefix = f"/stats/college/{sid}"
    links = re.findall(r'/stats/college/' + sid + r'/game/(\d+)/(\d+)', client.get(prefix + "/schedule").text)
    assert links, "no finished game found"
    week, idx = links[0]
    game_path = prefix + f"/game/{week}/{idx}"
    game = client.get(game_path)
    assert game.status_code == 200, game.text[:300]
    assert "SERIES" in game.text and "Series efficiency" in game.text and ">CNV<" in game.text
    # Box score style: made-att with a hyphen, never spelled out.
    import re as _re
    assert _re.search(r'class="num">\d+-\d+</td><td><abbr[^>]*>Series efficiency', game.text)
    for spelled in ("made it)", " good)", "made of tried", "went for it "):
        assert spelled not in game.text, spelled
    team = names[0]
    for path in (game_path, prefix + "/players?cat=impact", prefix + f"/team/{team}",
                 prefix + "/analytics?sort=conversions"):
        page = client.get(path)
        assert page.status_code == 200, (path, page.text[:300])
        assert "WPA" not in page.text and "Win probability added" not in page.text, path
    players = client.get(prefix + "/players?cat=impact&sort=conversions").text
    assert "CNV" in players and "STP" in players

    # The same completed week feeds the tables, player pages, exports and agent.
    from api import mcp_server
    data = f"/stats/data/college/{sid}"
    rows = client.get(data + "/players.json").json()
    passer = max(rows, key=lambda p: p["kick_pass_yards"])
    assert passer["kick_pass_yards"] > 0
    assert not {"war", "owar", "bwar", "dwar", "yar", "vpr", "zbr"}.intersection(passer)
    for stat in ("kick_pass_yards", "def_ints", "series_plays", "disruption", "all_purpose_yards"):
        leaders = mcp_server.get_leaders(stat=stat, session_id=sid)["leaders"]
        assert leaders[0]["value"] == max(p[stat] for p in rows), stat
    card = client.get(prefix + "/player/" + passer["team"] + "/" + passer["name"] + "?view=detail")
    assert card.status_code == 200 and "Yards per attempt" in card.text
    digest = client.get(data + "/digest.md").text
    assert "#### Kick passing" in digest and passer["name"] in digest
    assert "#### Tackles" in digest and "#### Series plays" in digest
    assert "WAR" not in digest
    for cat, label in (("offense", "APY"), ("kickpass", "Y/ATT"), ("kicking", "PTS"),
                       ("defense", "DIS/G"), ("line", "Snaps"), ("impact", "Series plays")):
        page = client.get(prefix + "/players", params={"cat": cat})
        assert page.status_code == 200 and label in page.text, cat
        assert "WAR" not in page.text and "ZBR" not in page.text
    for view in ("players", "player_compare", "glossary"):
        page = client.get(prefix + "/analytics", params={"view": view})
        assert page.status_code == 200 and "WAR" not in page.text and "ZBR" not in page.text
    report = client.get(prefix + "/analytics", params={"view": "players", "export": "csv",
                        "columns": "games_played,blocks,series_plays", "sort": "blocks"})
    import csv
    import io
    exported = list(csv.DictReader(io.StringIO(report.text)))
    assert len(exported) == len(rows)
    assert int(exported[0]["Blocks"]) == max(p["blocks"] for p in rows)
