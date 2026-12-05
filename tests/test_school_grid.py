"""The school grid replaces the old per slot school pickers.

Every screen that picks schools uses one grid with its own slots: four for a
single season, one for a dynasty, away and home for a quick game. The slots
are plain selects in the form, so the routes are unchanged. New seasons and
dynasties build fresh rosters, so their grids carry no team ratings; the
quick game plays the file rosters and shows theirs.
"""

import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("VIPERBALL_DB_PATH", os.path.join(tempfile.mkdtemp(), "grid.db"))


def _client():
    from fastapi.testclient import TestClient
    import main
    return TestClient(main.fastapi_app)


def _data(html):
    return json.loads(re.search(r'<script id="sg-data" type="application/json">(.*?)</script>', html, re.S).group(1))


def test_each_screen_has_one_grid_with_its_slots():
    c = _client()
    expect = {"/stats/college/new": ["human_0", "human_1", "human_2", "human_3"],
              "/stats/dynasty/new": ["coach_team"],
              "/stats/game-sim": ["away", "home"]}
    for path, slots in expect.items():
        html = c.get(path).text
        assert html.count("data-sg ") == 1, path
        assert re.findall(r'<select id="sg-([^"]+)"', html) == slots, path
        assert "data-tp" not in html and "team_picker.js" not in html, path
        assert "school_grid.js?v=" in html


def test_ratings_only_where_the_roster_is_real():
    c = _client()
    for path in ("/stats/college/new", "/stats/dynasty/new"):
        rows = _data(c.get(path).text)
        assert len(rows) >= 300 and all(r["r"] == [] for r in rows), path
    rows = _data(c.get("/stats/game-sim").text)
    assert any(r["r"] for r in rows)


def test_school_facts_are_institutional():
    from stats_site.router import _team_cards
    cards = {c["name"]: c for c in _team_cards()}
    g = cards["Gonzaga"]
    assert g["state"] == "WA" and g["region"] == "Pacific West"
    assert g["tier"] in (1, 2, 3, 4, 5)
    assert g["market_label"] and 0 <= g["market_pct"] <= 100
    assert 1 <= g["academics_conf_rank"] <= g["conf_size"]
    assert len(g["colors"]) == 2
    assert any(c["rivals"] for c in cards.values())


def test_quick_game_still_plays_from_the_grid_fields():
    c = _client()
    r = c.post("/stats/game-sim", data={"away": "gonzaga", "home": "boise_state", "weather": "clear", "seed": "7"},
               follow_redirects=False)
    assert r.status_code == 303 and "/stats/game-sim/" in r.headers["location"]
