"""Conference realignment on the setup pages and in the dynasty hub, and the
bowls on or off switch.

Setup pages send every school as conf__<school>. The route refuses any
conference outside 8 to 20. In a dynasty a new map waits until the next
season starts.
"""

import html
import os
import random
import re
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("VIPERBALL_DB_PATH", os.path.join(tempfile.mkdtemp(), "realign.db"))


def _client():
    random.seed(2026)
    from fastapi.testclient import TestClient
    import main
    return TestClient(main.fastapi_app)


def _fields(page):
    return {html.unescape(k): html.unescape(v) for k, v in re.findall(r'name="(conf__[^"]+)" value="([^"]+)"', page)}


def test_setup_pages_carry_the_realign_screen_and_bowls_switch():
    c = _client()
    for path in ("/stats/college/new", "/stats/dynasty/new"):
        html = c.get(path).text
        assert "data-rl" in html and 'name="bowls"' in html and "rl-board" in html
        assert 'name="bowl_count"' not in html
        assert len(_fields(html)) >= 300


def test_size_check_and_bowls_on_season_setup():
    import api.main as api
    from stats_site.router import BOWL_GAMES
    c = _client()
    fields = _fields(c.get("/stats/college/new").text)
    big = sorted(t for t, conf in fields.items() if conf != "SEC")[:13]
    bad = {**fields, **{t: "SEC" for t in big}}
    r = c.post("/stats/college/new", data=bad, follow_redirects=False)
    assert "err=" in r.headers["location"] and "8%20to%2020" in r.headers["location"]

    base = {**fields, "name": "T", "playoff_size": "8", "ai_seed": "3"}
    on = c.post("/stats/college/new", data={**base, "bowls": "1"}, follow_redirects=False)
    off = c.post("/stats/college/new", data=base, follow_redirects=False)
    sid_on, sid_off = on.headers["location"].split("/")[3], off.headers["location"].split("/")[3]
    assert api.sessions[sid_on]["config"]["bowl_count"] == BOWL_GAMES
    assert api.sessions[sid_off]["config"]["bowl_count"] == 0


def test_dynasty_realign_waits_for_next_season_and_saves():
    import api.main as api
    from engine.db import serialize_dynasty, deserialize_dynasty
    c = _client()
    fields = _fields(c.get("/stats/dynasty/new").text)
    r = c.post("/stats/dynasty/new", data={**fields, "coach_team": "Gonzaga", "coach_name": "Ron",
                                           "bowls": "1"}, follow_redirects=False)
    sid = r.headers["location"].split("/")[3]
    dyn = api.sessions[sid]["dynasty"]
    assert dyn.bowl_count == 16
    assert "Save realignment" in c.get(f"/stats/dynasty/{sid}/?view=conferences").text

    cur = dyn.get_conferences_dict()
    a, b = sorted(cur)[:2]
    ta, tb = sorted(cur[a])[0], sorted(cur[b])[0]
    form = {f"conf__{t}": conf for conf, teams in cur.items() for t in teams}
    form[f"conf__{ta}"], form[f"conf__{tb}"] = b, a
    r = c.post(f"/stats/dynasty/{sid}/conferences", data=form, follow_redirects=False)
    assert "ok=" in r.headers["location"]
    assert ta in dyn.get_conferences_dict()[a]  # not yet
    assert deserialize_dynasty(serialize_dynasty(dyn)).pending_alignment == dyn.pending_alignment

    # A conference too small is refused by the API.
    small = dict(form)
    for t in sorted(cur[a])[1:4]:
        small[f"conf__{t}"] = "Tiny League"
    r = c.post(f"/stats/dynasty/{sid}/conferences", data=small, follow_redirects=False)
    assert "err=" in r.headers["location"]

    assert c.post(f"/sessions/{sid}/dynasty/start-season", json={}).status_code == 200
    now = dyn.get_conferences_dict()
    assert ta in now[b] and tb in now[a]
    assert not dyn.pending_alignment
