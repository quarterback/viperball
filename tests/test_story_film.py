"""The Ninth Point: the film's data hangs together and the site serves it."""
import json
from pathlib import Path

STORY = Path("stats_site/static/story")


def test_story_data_is_consistent():
    d = json.loads((STORY / "story.json").read_text())
    assert d["teams"]["h"]["name"] == "Yale"
    assert set(d["branches"]) == {"power", "kick_pass", "lateral", "coordinator"}
    for key, b in d["branches"].items():
        d3 = b["d3"]
        assert d3["choice"] in b["endings"], key
        assert len(b["endings"]) >= 2, key
        for opt, e in b["endings"].items():
            assert e["plays"] and len(e["win"]) == len(e["plays"]), (key, opt)
            assert all(0 <= w <= 1 for w in e["win"])
        assert len(b["win"]) == len(b["plays"])
    # The game as the coaches called it is the coordinator branch with the
    # head coach's own late call.
    co = d["branches"]["coordinator"]
    assert co["endings"][co["d3"]["choice"]]["final"] == d["actual"]["final"]
    assert len(d["follow"]) == 3


def test_story_page_and_route():
    from fastapi.testclient import TestClient
    import api.main as api
    c = TestClient(api.app)
    r = c.get("/stats/story", follow_redirects=False)
    assert r.status_code == 307 and r.headers["location"].endswith("/stats/static/story/index.html")
    page = c.get("/stats/static/story/index.html")
    assert page.status_code == 200 and "The Ninth Point" in page.text and "story.js" in page.text
    assert c.get("/stats/static/story/story.js").status_code == 200
    assert c.get("/stats/static/story/story.json").status_code == 200
    assert "/stats/story" in c.get("/stats/").text
