"""Dynasty checkpoints must survive restart in every phase."""
import os
import sqlite3
from types import SimpleNamespace

import pytest


@pytest.fixture
def storage(tmp_path, monkeypatch):
    from engine import db, live_saves

    monkeypatch.setattr(db, "_db_path", tmp_path / "dynasty.db")
    monkeypatch.setattr(live_saves, "_secret_cache", b"dynasty-test-key")
    db.init_db()
    return db, live_saves


def dynasty_session():
    dynasty = SimpleNamespace(dynasty_name="Recovery test", current_year=1989,
                              coach=SimpleNamespace(name="Coach", team_name="Alpha"),
                              seasons={})
    return {"season": None, "dynasty": dynasty, "phase": "setup"}


def test_setup_and_offseason_round_trip(storage):
    db, saves = storage
    sid = "dynasty-setup"
    state = dynasty_session()
    assert saves.save(sid, state)
    resumed = saves.load(sid)
    assert resumed["phase"] == "setup"
    assert resumed["season"] is None
    assert resumed["dynasty"].coach.team_name == "Alpha"
    resumed["dynasty"].current_year = 1990
    resumed["phase"] = "offseason"
    resumed["offseason"] = {"phase": "portal", "commitments": ["Player A"]}
    assert saves.save(sid, resumed)
    reopened = saves.load(sid)
    assert reopened["dynasty"].current_year == 1990
    assert reopened["offseason"] == resumed["offseason"]
    assert reopened["phase"] == "offseason"
    meta = next(m for m in saves.list_all() if m["session_id"] == sid)
    assert meta["is_dynasty"] and meta["dynasty_year"] == 1990
    assert meta["phase"] == "offseason"
    path, filename = saves.write_file(sid, reopened)
    try:
        assert filename.endswith(".viperball")
        copy = saves.read_file(path, "copy")
        assert copy["offseason"] == resumed["offseason"]
        assert saves.load("copy")["phase"] == "offseason"
    finally:
        os.unlink(path)


def test_failed_checkpoint_preserves_previous_payload_and_metadata(storage):
    db, saves = storage
    state = dynasty_session()
    assert saves.save("test", state)
    previous = db.load_blob(saves.LIVE_TYPE, "test")
    meta = db.load_blob(saves.META_TYPE, "test")
    conn = sqlite3.connect(str(db.get_db_path()))
    try:
        conn.execute("""
            CREATE TRIGGER fail_metadata BEFORE UPDATE ON saves
            WHEN NEW.save_type = 'college_live_meta'
            BEGIN SELECT RAISE(ABORT, 'simulated write failure'); END
        """)
        conn.commit()
    finally:
        conn.close()
    state["dynasty"].current_year = 1990
    assert not saves.save("test", state)
    assert state["_save_error"]
    assert db.load_blob(saves.LIVE_TYPE, "test") == previous
    assert db.load_blob(saves.META_TYPE, "test") == meta
    assert saves.load("test")["dynasty"].current_year == 1989
    conn = sqlite3.connect(str(db.get_db_path()))
    try:
        conn.execute("DROP TRIGGER fail_metadata")
        conn.commit()
    finally:
        conn.close()
    assert saves.save("test", state)
    assert "_save_error" not in state
    assert saves.load("test")["dynasty"].current_year == 1990


def test_dynasty_index_prefers_playable_checkpoint(storage):
    from api.main import list_dynasties_endpoint
    db, saves = storage
    state = dynasty_session()
    state["dynasty"].current_year = 1990
    assert saves.save("live-dynasty", state)
    db.save_blob("dynasty", "live-dynasty", {"dynasty_name": "Old backup", "current_year": 1989})
    db.save_blob("dynasty", "backup-only", {"dynasty_name": "Legacy", "current_year": 1988})
    rows = {r["save_key"]: r for r in list_dynasties_endpoint()["dynasties"]}
    assert rows["live-dynasty"]["playable"]
    assert rows["live-dynasty"]["current_year"] == 1990
    assert not rows["backup-only"]["playable"]
