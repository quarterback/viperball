"""Annual and weekly awards follow the recorded performance, not attributes."""
from types import SimpleNamespace

from engine import awards as A
from engine import media_awards as M
from engine.season import Season, Game, BowlGame
from engine.weekly_honors import weekly_honors


def _player(name, overall, position="Zeroback"):
    return SimpleNamespace(name=name, overall=overall, position=position, year="Freshman")


def _game(week, home, away, home_players, away_players, completed=True):
    return Game(week=week, home_team=home, away_team=away,
                home_score=30 if completed else None, away_score=20 if completed else None,
                completed=completed,
                full_result={"player_stats": {"home": home_players, "away": away_players}}
                if completed else None)


def _box(name, yards, position="Zeroback"):
    return dict(name=name, position=position, kick_passes_thrown=20,
                kick_passes_completed=12, kick_pass_yards=yards,
                kick_pass_tds=2, kick_pass_receiving_yards=0,
                kick_pass_receiving_tds=0, offensive_snaps=50,
                conversions=4)


def _season():
    low = _player("Producer", 20)
    high = _player("Less productive", 99)
    bench = _player("Bench star", 100)
    teams = {
        "Alpha": SimpleNamespace(players=[low, bench], prestige=50),
        "Beta": SimpleNamespace(players=[high], prestige=50),
    }
    s = Season(name="2026 CVL Season", teams=teams,
               conferences={"One": ["Alpha", "Beta"]},
               team_conferences={"Alpha": "One", "Beta": "One"})
    for t in s.standings.values():
        t.wins = 10
        t.losses = 2
        t.games_played = 12
        t.points_for = 360
        t.points_against = 240
    s.schedule = [_game(w, "Alpha", "Beta", [_box(low.name, 300)],
                        [_box(high.name, 120)]) for w in range(1, 13)]
    return s, low, high, bench


def _winners(honors):
    return [(a.award_name, a.player_name, a.team_name, level)
            for a, level in honors.all_winners()]


def test_player_attributes_cannot_change_annual_winners():
    s, low, high, bench = _season()
    s.playoff_bracket = [_game(1000, "Alpha", "Beta", [_box(low.name, 300)],
                               [_box(high.name, 120)])]
    s.champion = "Alpha"
    first = A.compute_season_awards(s, 2026, s.conferences)
    first.media_awards = M.compute_media_awards(s, 2026, s.conferences)
    assert first.get_award("Best Zeroback").player_name == low.name
    assert first.get_award("Persephone Award").player_name == low.name
    assert first.all_american_first.slots[0].player_name == low.name
    assert all(a.player_name != bench.name for a, _ in first.all_winners())
    low.overall, high.overall, bench.overall = 99, 20, 1
    second = A.compute_season_awards(s, 2026, s.conferences)
    second.media_awards = M.compute_media_awards(s, 2026, s.conferences)
    assert _winners(first) == _winners(second)


def test_final_honors_wait_for_every_postseason_game_and_stay_fixed(monkeypatch):
    s, low, high, _ = _season()
    assert A.finalize_season_awards(s) is None
    assert not hasattr(s, "_final_season_honors")
    s.playoff_bracket = [_game(1000, "Alpha", "Beta", [], [], completed=False)]
    assert A.finalize_season_awards(s) is None
    s.playoff_bracket[0] = _game(1000, "Alpha", "Beta", [_box(low.name, 300)],
                                 [_box(high.name, 120)])
    s.champion = "Alpha"
    s.bowl_games = [BowlGame("Bowl", 3, _game(1001, "Alpha", "Beta", [], [], completed=False))]
    assert A.finalize_season_awards(s) is None
    s.bowl_games = []
    final = A.finalize_season_awards(s)
    assert final.year == 2026
    assert final.media_awards
    assert final is s._final_season_honors

    def unexpected(*args, **kwargs):
        raise AssertionError("annual awards calculated twice")

    monkeypatch.setattr(A, "compute_season_awards", unexpected)
    monkeypatch.setattr(M, "compute_media_awards", unexpected)
    assert A.finalize_season_awards(s) is final


def test_missing_box_scores_do_not_create_rating_based_awards():
    s, _, _, _ = _season()
    for g in s.schedule:
        g.full_result = None
    honors = A.compute_season_awards(s, 2026, s.conferences)
    assert not honors.individual_awards
    assert not honors.all_american_first.slots
    assert not honors.all_freshman.slots
    assert not honors.all_conference_teams["One"]["first"].slots


def test_bowls_and_receiving_yards_count_exactly_once():
    s, _, _, _ = _season()
    receiver = dict(name="Receiver", position="Split End",
                    kick_pass_receiving_yards=100, kick_pass_receiving_tds=1,
                    kick_pass_receptions=4, yards=100)
    s.bowl_games = [BowlGame("Bowl", 3, _game(1001, "Alpha", "Beta", [receiver], []))]
    data = A._aggregate_player_season_stats(s)["Alpha"]["Receiver"]
    assert data["games"] == 1
    assert data["kick_pass_receiving_yards"] == 100
    all_stats, _, postseason = M._aggregate_stats(s)
    assert all_stats["Alpha"]["Receiver"]["kick_pass_receiving_yards"] == 100
    assert postseason["Alpha"]["Receiver"]["games"] == 1


def test_weekly_honors_include_new_roles_and_ignore_repeat_wins():
    s, low, high, _ = _season()
    rover = _player("Rover", 15, "Rover")
    s.teams["Alpha"].players.append(rover)
    line = dict(name=rover.name, position="Rover", tackles=20, sacks=4,
                tfl=5, def_ints=3, stops=4, defensive_snaps=55)
    s.schedule = [_game(w, "Alpha", "Beta", [line], [_box(high.name, 100)])
                  for w in (1, 2)]
    s._compute_weekly_awards(1, [s.schedule[0]])
    s._compute_weekly_awards(2, [s.schedule[1]])
    assert [a["player_name"] for a in s.weekly_awards
            if a["award"] == "National Player of the Week"] == [rover.name] * 2
    assert [a["player_name"] for a in s.weekly_awards
            if a["award"] == "One Player of the Week"] == [rover.name] * 2
    previous = list(s.weekly_awards)
    rover.overall, high.overall = 100, 1
    s._compute_weekly_awards(2, [s.schedule[1]])
    assert s.weekly_awards == previous
    assert "3 INT" in next(a["stat_line"] for a in previous
                           if a["award"] == "National Player of the Week")


def test_partial_week_has_no_honors():
    s, low, high, _ = _season()
    s.schedule = [_game(1, "Alpha", "Beta", [_box(low.name, 300)], []),
                  _game(1, "Beta", "Alpha", [], [], completed=False)]
    s._compute_weekly_awards(1, [s.schedule[0]])
    assert not s.weekly_awards
