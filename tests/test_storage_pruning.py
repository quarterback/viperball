"""Saves keep only what a dynasty uses.

Box scores last for the season being played. Finished seasons keep scores
and team stat lines. Past recruiting years keep their rankings and recruit
lists. Graduate pools keep the two newest classes. The high school pages
link to the recruiting classes instead of the retired recruiting section.
"""

from pathlib import Path
from types import SimpleNamespace

from engine import db, live_saves


def game(week, home, away, result=None):
    g = SimpleNamespace(week=week, home_team=home, away_team=away, completed=True)
    g.__dict__["full_result"] = result
    return g


def box_keys(sid):
    return db.box_score_keys(sid)


def test_only_the_current_seasons_box_scores_stay(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "_db_path", tmp_path / "s.db")
    db.init_db()
    sid = "dyn1"
    for week, home, away in ((1, "A", "B"), (2, "C", "D"), (3, "E", "F")):
        db.save_box_score(sid, week, home, away, {"final_score": {}})
    db.save_box_score("other", 1, "A", "B", {"final_score": {}})
    season = SimpleNamespace(schedule=[game(1, "A", "B")], playoff_bracket=[], bowl_games=[])
    deleted = live_saves.prune_box_scores(sid, {"season": season, "dynasty": object()})
    assert deleted == 2
    assert box_keys(sid) == {f"{sid}__w1__B_at_A"}
    assert box_keys("other")  # another session is untouched
    # Between seasons a dynasty keeps none.
    live_saves.prune_box_scores(sid, {"season": None, "dynasty": object()})
    assert box_keys(sid) == set()
    # A session with neither a season nor a dynasty is left alone.
    assert live_saves.prune_box_scores("other", {}) == 0 and box_keys("other")
    assert "reusable_mb" in db.disk_status()


def test_finished_seasons_keep_scores_and_team_stats_only():
    full = {"final_score": {"home": 21}, "stats": {"home": {"total_yards": 300}},
            "play_by_play": [{"x": 1}] * 50, "drive_summary": [1, 2], "player_stats": {"a": 1}}
    past = SimpleNamespace(schedule=[game(1, "A", "B", dict(full))], playoff_bracket=[], bowl_games=[])
    current = SimpleNamespace(schedule=[game(1, "A", "B", dict(full))], playoff_bracket=[], bowl_games=[])
    dynasty = SimpleNamespace(seasons={2026: past, 2027: current}, current_year=2027, recruiting_history={
        2026: {"class_rankings": [("A", 3.1, 20)], "recruits": [{"name": "Kim"}], "signing_log": [1] * 100,
               "walkon_details": {"A": [1]}, "phase_summary": {"p": 1}},
        2027: {"class_rankings": [], "recruits": [], "signing_log": [1]},
    })
    assert live_saves.slim_past_seasons({"dynasty": dynasty, "season": current}) == 1
    kept = past.schedule[0].__dict__["full_result"]
    assert set(kept) == {"final_score", "stats"} and kept["stats"]["home"]["total_yards"] == 300
    assert "play_by_play" in current.schedule[0].__dict__["full_result"]
    assert set(dynasty.recruiting_history[2026]) == {"class_rankings", "recruits"}
    assert "signing_log" in dynasty.recruiting_history[2027]
    # A second pass has nothing left to do.
    assert live_saves.slim_past_seasons({"dynasty": dynasty, "season": current}) == 0


def test_graduate_pools_keep_the_two_newest_classes(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "_db_path", tmp_path / "s.db")
    db.init_db()
    for year in (2026, 2027, 2028, 2029):
        db.save_graduating_pool("Mine", [], year)
    keys = {m["save_key"] for m in db.list_saves(save_type=db._BRIDGE_TYPE)}
    assert keys == {"Mine_graduates_2028", "Mine_graduates_2029"}


def test_high_school_pages_link_to_the_recruiting_classes():
    root = Path(__file__).resolve().parent.parent / "stats_site" / "templates" / "high_school"
    text = "".join(p.read_text() for p in root.glob("*.html"))
    assert "/stats/recruiting" not in text
    assert "/recruits" in (root / "_tabs.html").read_text()
