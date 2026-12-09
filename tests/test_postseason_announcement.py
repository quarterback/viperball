"""Selection day schedules the postseason; it does not play any games."""
import pickle

import pytest

from engine.season import BowlGame, Game, Season


def _make_season(size):
    names = [f"Team {i:02d}" for i in range(1, size + 7)]
    season = Season(name="Selection test", teams=dict.fromkeys(names))
    for record in season.standings.values():
        record.wins = 8
        record.losses = 4
    return season, names


def _set_selector(monkeypatch, names):
    def select(self, num_teams):
        self._playoff_bid_types = {
            name: "at-large" for name in names[:num_teams]
        }
        return [self.standings[name] for name in names[:num_teams]]
    monkeypatch.setattr(Season, "get_playoff_teams", select)


@pytest.mark.parametrize("size", [4, 8, 12, 16, 24, 32])
def test_selection_day_uses_same_fixtures_as_playoffs(monkeypatch, size):
    season, names = _make_season(size)
    _set_selector(monkeypatch, names)
    played = []

    def sim(self, game, verbose=False):
        assert not game.completed
        played.append(game)
        game.home_score, game.away_score = 30, 20
        game.completed = True

    monkeypatch.setattr(Season, "simulate_game", sim)
    season.announce_postseason(size, 3)
    assert not played
    assert len(season.postseason_field()) == size
    assert [t["team_name"] for t in season.postseason_field()] == names[:size]
    assert len(season.bowl_games) == 3
    assert all(not b.game.completed for b in season.bowl_games)
    assert all(not g.completed for g in season.playoff_bracket)
    initial = [(g.week, g.home_team, g.away_team) for g in season.playoff_bracket]
    initial_bowls = [(b.name, b.game.home_team, b.game.away_team) for b in season.bowl_games]
    assert len(initial) == {4: 2, 8: 4, 12: 4, 16: 8, 24: 8, 32: 16}[size]
    # Persist and restore the scheduled fields before any simulation.
    season = pickle.loads(pickle.dumps(season))
    season.announce_postseason(size, 1)
    assert initial_bowls == [(b.name, b.game.home_team, b.game.away_team) for b in season.bowl_games]
    assert not played
    # A subsequent change to the selector must not affect the announced field.
    _set_selector(monkeypatch, list(reversed(names)))
    season.simulate_bowls(3, size)
    assert len(played) == 3
    assert all(b.game.completed for b in season.bowl_games)
    season.simulate_playoff(size)
    assert len(played) == 3 + size - 1
    assert len(season.playoff_bracket) == size - 1
    assert all(g.completed for g in season.playoff_bracket)
    assert initial == [(g.week, g.home_team, g.away_team)
                       for g in season.playoff_bracket[:len(initial)]]
    playoff_teams = {name for g in season.playoff_bracket for name in (g.home_team, g.away_team)}
    bowl_teams = {name for b in season.bowl_games for name in (b.game.home_team, b.game.away_team)}
    assert playoff_teams == set(names[:size])
    assert playoff_teams.isdisjoint(bowl_teams)
    assert season.champion in playoff_teams
    assert [t["team_name"] for t in season.postseason_field()] == names[:size]


def test_no_bowls_when_disabled(monkeypatch):
    season, names = _make_season(4)
    _set_selector(monkeypatch, names)
    season.announce_postseason(4, 0)
    assert not season.bowl_games
    assert len(season.postseason_field()) == 4
    assert len(season.playoff_bracket) == 2
    # The old zero-means-auto direct simulation call cannot add bowls now.
    season.simulate_bowls(0, 4)
    assert not season.bowl_games


def test_migrate_old_save_after_bowls(monkeypatch):
    season, names = _make_season(4)
    season._playoff_field = names[:4]
    bowl = Game(week=1001, home_team=names[4], away_team=names[5],
                home_score=24, away_score=20, completed=True)
    season.bowl_games = [BowlGame(name="Existing Bowl", tier=1, game=bowl)]
    _set_selector(monkeypatch, list(reversed(names)))
    season.announce_postseason(4, 0)
    assert [t["team_name"] for t in season.postseason_field()] == names[:4]
    assert len(season.bowl_games) == 1
    assert season.bowl_games[0].game is bowl
    assert bowl.completed
    assert all(not g.completed for g in season.playoff_bracket)
