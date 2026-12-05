"""Dynasty saves take less space, and playbook menus show what a book holds.

A dynasty's backup copy is stored compressed with its list fields beside it,
older plain copies are compressed at start, and deleting a playable dynasty
deletes its copy. The Saves page and the health check show free space, and
a full disk gets a message that says so. Each playbook menu gets a card built
from the book's packages.
"""

import html
import os
import re
import sqlite3
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("VIPERBALL_DB_PATH", os.path.join(tempfile.mkdtemp(), "space.db"))


def _client():
    from fastapi.testclient import TestClient
    import main
    return TestClient(main.fastapi_app)


def _dynasty(c):
    page = c.get("/stats/dynasty/new").text
    fields = {html.unescape(k): html.unescape(v) for k, v in re.findall(r'name=\"(conf__[^\"]+)\" value=\"([^\"]+)\"', page)}
    r = c.post("/stats/dynasty/new", data={**fields, "coach_team": "Portland", "coach_name": "Ron", "bowls": "1"},
               follow_redirects=False)
    assert "err=" not in r.headers["location"]
    return r.headers["location"].split("/")[3]


def test_dynasty_copy_is_compressed_and_goes_with_its_save():
    from engine import db as vdb
    c = _client()
    sid = _dynasty(c)
    con = sqlite3.connect(vdb._db_path)
    data = con.execute("SELECT data FROM saves WHERE save_type='dynasty' AND save_key=?", (sid,)).fetchone()[0]
    assert data.startswith('{"packed": 1')
    assert vdb.load_dynasty(sid).coach.team_name == "Portland"
    listed = [d for d in c.get("/dynasties").json()["dynasties"] if d["save_key"] == sid][0]
    assert listed["coach_team"] == "Portland"

    # An older plain copy is compressed and still opens.
    vdb.save_blob("dynasty", "old_plain", vdb.serialize_dynasty(vdb.load_dynasty(sid)), label="Old")
    assert vdb.compress_dynasty_copies() >= 1
    assert vdb.load_dynasty("old_plain") is not None

    # The Saves page lists the dynasty once, with its size, and deleting it
    # removes the copy too.
    html = c.get("/stats/saves").text
    assert html.count(f"dynasty::{sid}") == 0 and "Save storage:" in html and " MB</td>" in html
    assert c.delete(f"/api/saves/college_live::{sid}").status_code == 204
    assert con.execute("SELECT COUNT(*) FROM saves WHERE save_type='dynasty' AND save_key=?", (sid,)).fetchone()[0] == 0


def test_health_shows_storage_and_full_disk_message():
    from engine import live_saves
    c = _client()
    st = c.get("/api/health").json()["save_storage"]
    assert st["free_mb"] is not None and st["total_mb"]
    assert live_saves._disk_full(sqlite3.OperationalError("database or disk is full"))
    assert not live_saves._disk_full(ValueError("something else"))


def test_playbook_cards_cover_every_book_and_page_loads_them():
    from engine.custom_playbooks import house_books
    from stats_site.style_scouting import playbook_cards
    cards = playbook_cards()
    for b in house_books():
        entry = cards["books"][b["id"]]
        assert entry["packages"] and all(p in cards["packages"] for p in entry["packages"])
    html = _client().get("/stats/college/new").text
    assert 'data-book="offense"' in html and "book_card.js?v=" in html and 'id="bk-data"' in html
    assert 'label="Ironclad (Power I)"' in html


def test_one_time_clear_of_saved_games_keeps_playbooks():
    from engine import db as vdb
    con = sqlite3.connect(vdb._db_path)
    con.execute("DELETE FROM saves WHERE save_type='maintenance'")
    con.commit()
    for t, k in (("dynasty", "old_a"), ("college_live", "old_b"), ("college_live_meta", "old_b"),
                 ("box_score", "old_b__w1__A_at_B"), ("season_archive", "old_c"), ("pro_league", "old_d")):
        vdb.save_blob(t, k, {"x": 1})
    vdb.save_blob("playbook", "my_book", {"name": "Mine"})
    assert vdb.clear_saved_games_once() >= 6
    left = {r[0] for r in con.execute("SELECT DISTINCT save_type FROM saves")}
    assert left <= {"playbook", "maintenance"} and vdb.load_blob("playbook", "my_book") == {"name": "Mine"}
    # Runs once only.
    vdb.save_blob("college_live_meta", "new_game", {"x": 2})
    assert vdb.clear_saved_games_once() == 0
    assert vdb.load_blob("college_live_meta", "new_game") == {"x": 2}


def test_saves_file_reset_runs_once_on_the_server_only(tmp_path, monkeypatch):
    from engine import db as vdb
    old = vdb.get_db_path()
    try:
        path = tmp_path / "viperball.db"
        vdb.set_db_path(path)
        vdb.init_db()
        vdb.save_blob("college_live", "old_game", {"x": 1})
        vdb.save_blob("playbook", "my_book", {"name": "Mine"})
        # Not on Fly, or under the tests: nothing happens.
        monkeypatch.delenv("FLY_APP_NAME", raising=False)
        assert vdb.reset_saves_file_once() is False
        monkeypatch.setenv("FLY_APP_NAME", "viperball")
        monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
        assert vdb.reset_saves_file_once() is True
        assert vdb.load_blob("college_live", "old_game") is None
        assert vdb.load_blob("playbook", "my_book") == {"name": "Mine"}
        assert vdb.clear_saved_games_once() == 0
        # Once only.
        vdb.save_blob("college_live", "new_game", {"x": 2})
        assert vdb.reset_saves_file_once() is False
        assert vdb.load_blob("college_live", "new_game") == {"x": 2}
    finally:
        vdb.set_db_path(old)
