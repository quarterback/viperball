"""Reopening a live save leaves box scores in the database until asked for."""
import gzip
import json
from types import SimpleNamespace


def _session():
    from engine.season import Game
    games = []
    for week in (1, 2, 3):
        g = Game(week=week, home_team=f"Home{week}", away_team=f"Away{week}",
                 home_score=21.5, away_score=14.0, completed=True)
        g.full_result = {"week": week, "plays": list(range(50))}
        games.append(g)
    games.append(Game(week=4, home_team="Home4", away_team="Away4"))
    season = SimpleNamespace(name="Test Season", teams={}, schedule=games,
                             playoff_bracket=[], bowl_games=[], champion=None)
    return {"season": season, "phase": "regular"}


def test_reopen_reads_box_scores_only_when_asked(tmp_path, monkeypatch):
    monkeypatch.setenv("VIPERBALL_DB_PATH", str(tmp_path / "lazy.db"))
    from engine import live_saves, season as S

    sid = "00000000-0000-0000-0000-00000000abcd"
    assert live_saves.save(sid, _session())

    reads = []
    original = S.StoredBoxScore.load
    monkeypatch.setattr(S.StoredBoxScore, "load",
                        lambda self: reads.append(self.suffix) or original(self))

    sess = live_saves.load(sid)
    games = sess["season"].schedule
    assert reads == []
    assert [g.has_full_result() for g in games] == [True, True, True, False]
    assert reads == []

    assert games[1].full_result == {"week": 2, "plays": list(range(50))}
    assert len(reads) == 1
    assert games[1].full_result["week"] == 2
    assert len(reads) == 1  # read once, then kept

    # Saving again keeps the unread results in the database.
    assert live_saves.save(sid, sess)
    assert len(reads) == 1
    again = live_saves.load(sid)
    assert [g.full_result and g.full_result["week"] for g in again["season"].schedule] == [1, 2, 3, None]

    # A save file stands alone, so it carries every result.
    path, _ = live_saves.write_file(sid, live_saves.load(sid))
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        assert fh.read()
    opened = live_saves.read_file(path, "00000000-0000-0000-0000-00000000beef")
    assert [g.full_result and g.full_result["week"] for g in opened["season"].schedule] == [1, 2, 3, None]
