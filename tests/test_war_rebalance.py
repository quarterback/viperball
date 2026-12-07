"""WAR on a wins scale the league's own scoring sets (December 7, 2026)."""
from engine.viperball_metrics import (
    _war_parts, calculate_war, war_league_context, war_points_per_win,
)


def test_points_per_win_follows_league_scoring():
    assert 40 < war_points_per_win() < 50
    high = war_league_context([], [{"points": 40, "total_yards": 400}] * 100)
    assert war_points_per_win(high) > war_points_per_win()


def test_a_completion_is_counted_once():
    passer = _war_parts({"touches": 10, "yards": 0, "kick_passes_thrown": 10,
                         "kick_pass_passing_yards": 100})
    catcher = _war_parts({"touches": 10, "yards": 100, "kick_pass_receptions": 10,
                          "kick_pass_receiving_yards": 100})
    assert catcher["credited"] == 50
    assert passer["passing"] * 0.5 + catcher["credited"] == 100


def test_star_runner_is_worth_a_win_or_two_not_twelve():
    back = {"touches": 110, "yards": 1000, "fumbles": 2}
    war = calculate_war(back, "Halfback")
    assert 0.5 < war < 3


def test_no_volume_multiplier():
    one = calculate_war({"touches": 100, "yards": 500}, "Halfback")
    two = calculate_war({"touches": 200, "yards": 1000}, "Halfback")
    assert abs(two - 2 * one) <= 0.02


def test_turnovers_count_against_the_league_rate():
    base = {"touches": 200, "yards": 800, "fumbles": 4}
    sure = {**base, "fumbles": 0}
    loose = {**base, "fumbles": 12}
    assert calculate_war(sure, "Halfback") > calculate_war(base, "Halfback") > calculate_war(loose, "Halfback")
    passer = {"touches": 300, "yards": 0, "kick_passes_thrown": 300,
              "kick_pass_passing_yards": 2262, "kick_pass_interceptions_thrown": 4}
    picked = {**passer, "kick_pass_interceptions_thrown": 20}
    assert calculate_war(passer, "Zeroback") > calculate_war(picked, "Zeroback")


def test_old_lines_without_interceptions_get_no_credit_for_them():
    old = {"touches": 300, "yards": 0, "kick_passes_thrown": 300, "kick_pass_yards": 1200}
    assert calculate_war(old, "Zeroback") < 0
    players = [{"position": "Zeroback", "touches": 400, "yards": 0, "kick_passes_thrown": 400,
                "kick_pass_passing_yards": 3000, "kick_pass_interceptions_thrown": 0}]
    assert war_league_context(players, [])["int_rate"] == 0


def test_league_context_measures_positions_with_enough_touches():
    players = [{"position": "Halfback", "touches": 400, "yards": 2000},
               {"position": "Keeper", "touches": 5, "yards": 100}]
    ctx = war_league_context(players, [])
    assert ctx["touch_avg"]["Halfback"] == 5.0
    assert ctx["touch_avg"]["Keeper"] == 3.22
