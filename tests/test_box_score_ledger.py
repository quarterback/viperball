"""BOX-01 critical invariants: score ownership, bonus counts and player-credit parity."""
import pytest

from engine.box_score_ledger import scoring_ledger
from engine.viperball_metrics import calculate_scoring_profile, calculate_to_margin


def game_plays(*events):
    home = away = 0.0
    plays = []
    for result, typ, snap, scorer, points in events:
        if scorer == "home":
            home += points
        else:
            away += points
        plays.append({
            "result": result, "play_type": typ,
            "possession": snap, "snap_possession": snap,
            "home_score": home, "away_score": away,
        })
    return plays


def test_return_td_and_bell_are_credited_to_defender_only_once():
    plays = game_plays(
        ("touchdown", "run", "home", "home", 9),
        ("int_return_td", "kick_pass", "home", "away", 6),
        ("fumble", "run", "home", "away", 0.5),
        ("successful_kick", "drop_kick", "away", "away", 5),
    )
    ledger = scoring_ledger(plays, {"home": 9, "away": 11.5})
    assert ledger["home"]["counts"]["rush_td"] == 1
    # An interception returned for a touchdown is a discount: 6 points.
    assert ledger["away"]["counts"]["discount"] == 1
    assert ledger["away"]["points"]["discount"] == 6
    assert ledger["away"]["counts"]["return_td"] == 0
    assert ledger["away"]["points"]["bell"] == 0.5
    assert ledger["away"]["score_from_plays"] == 11.5
    assert ledger["away"]["score_consistent"]
    assert calculate_to_margin(plays, "home") == -2


def test_combined_defensive_return_and_recovery_bell():
    # A blocked kick returned all the way is a discount (6) plus the bell.
    plays = game_plays(("blocked_kick", "drop_kick", "home", "away", 6.5))
    ledger = scoring_ledger(plays, {"home": 0, "away": 6.5})
    assert ledger["away"]["counts"]["discount"] == 1
    assert ledger["away"]["counts"]["bell"] == 1
    assert ledger["away"]["points"]["discount"] + ledger["away"]["points"]["bell"] == 6.5


def test_bonus_drive_is_an_annotation_not_a_new_score():
    plays = game_plays(("successful_kick", "drop_kick", "home", "home", 5))
    drives = [{"team": "home", "bonus_drive": True, "result": "successful_kick"}]
    profile = calculate_scoring_profile(
        plays, drives, "home", {"official_score": 5, "bonus_possession_scores": 1})
    assert profile["total_pts"] == 5
    assert profile["dk_pts"] == 5
    assert profile["bonus_scores"] == 1
    assert profile["bonus_pts"] == 0
    assert profile["dk_pct"] == 100


def test_safety_pindown_and_half_point_sum_to_final():
    plays = game_plays(
        ("safety", "run", "home", "away", 2),
        ("pindown", "punt", "away", "away", 1),
        ("fumble", "lateral_chain", "home", "away", 0.5),
    )
    profile = calculate_scoring_profile(plays, [], "away", {"official_score": 3.5})
    assert profile["safeties"] == profile["pindowns"] == profile["bells"] == 1
    assert profile["score_consistent"]
    assert profile["total_pts"] == 3.5


def test_unlogged_score_is_exposed_not_covered_with_estimated_bonus():
    plays = game_plays(("touchdown", "run", "home", "home", 9))
    profile = calculate_scoring_profile(plays, [], "home", {"official_score": 14})
    assert not profile["score_consistent"]
    assert profile["unrecorded_pts"] == 5
    assert profile["rush_tds"] == 1
    assert profile["total_pts"] == 14


def test_legacy_profile_does_not_double_count_bonus():
    plays = [{"possession": "home", "play_type": "drop_kick", "result": "successful_kick"}]
    profile = calculate_scoring_profile(
        plays, [{"team": "home", "bonus_drive": True, "result": "successful_kick"}], "home")
    assert profile["total_pts"] == 5
    assert profile["bonus_scores"] == 1
    assert profile["bonus_pts"] == 0


def test_turnover_margin_counts_lateral_and_kick_interceptions_once():
    plays = [
        {"possession": "home", "snap_possession": "away", "result": "int_return_td"},
        {"possession": "away", "snap_possession": "away", "result": "lateral_intercepted"},
        {"possession": "home", "snap_possession": "home", "result": "kick_pass_intercepted"},
        {"possession": "home", "snap_possession": "home", "result": "safety"},
    ]
    assert calculate_to_margin(plays, "home") == 1
    assert calculate_to_margin(plays, "away") == -1


def test_drive_reconciliation_excludes_bells_safeties_and_return_scores():
    from engine.box_score_ledger import reconcile_drive_scoring
    from engine.viperball_metrics import calculate_ppd

    plays = game_plays(
        ("fumble", "run", "home", "home", 0.5),
        ("successful_kick", "drop_kick", "home", "home", 5),
        ("blocked_kick", "place_kick", "away", "home", 6.5),
        ("pindown", "punt", "home", "home", 1),
        ("safety", "run", "away", "home", 2),
        # Overtime marker: no points and no drive.
        ("overtime", "overtime", "away", "away", 0),
        ("successful_kick", "place_kick", "away", "away", 3),
    )
    drives = [
        {"team": "home", "play_log_start": 0, "play_log_end": 2, "delta_cost": 0},
        {"team": "away", "play_log_start": 2, "play_log_end": 3, "delta_cost": -3},
        {"team": "home", "play_log_start": 3, "play_log_end": 4, "delta_cost": 3},
        {"team": "away", "play_log_start": 4, "play_log_end": 5, "delta_cost": -3},
        {"team": "away", "play_log_start": 6, "play_log_end": 7, "delta_cost": 0,
         "quarter": 5, "bonus_drive": True},
    ]
    methods, teams = reconcile_drive_scoring(plays, drives, {"home": 15, "away": 3})
    assert [sum(m.values()) for m in methods] == [5, 0, 1, 0, 3]
    home = teams["home"]
    assert home["drive_points"] == 6
    assert home["non_drive_points"] == 9
    assert home["non_drive_by_method"]["bell"] == 1
    assert home["non_drive_by_method"]["discount"] == 6
    assert home["non_drive_by_method"]["safety"] == 2
    assert all(t["score_consistent"] and t["unreconciled_points"] == 0 for t in teams.values())
    for d, m in zip(drives, methods):
        d["offensive_points"] = sum(m.values())
    assert calculate_ppd(drives, "home") == 3
    assert calculate_ppd(drives, "away") == 1


def test_drive_reconciliation_handles_unassigned_events_and_missing_points():
    from engine.box_score_ledger import reconcile_drive_scoring

    plays = game_plays(
        ("pindown", "punt", "away", "away", 1),
        ("successful_kick", "place_kick", "home", "home", 3),
    )
    drives = [{"team": "home", "play_log_start": 1, "play_log_end": 2}]
    methods, teams = reconcile_drive_scoring(plays, drives, {"home": 3.5, "away": 1})
    assert methods[0]["pk"] == 3
    assert teams["away"]["non_drive_by_method"]["pindown"] == 1
    assert teams["home"]["unreconciled_points"] == 0.5
    assert not teams["home"]["score_consistent"]
    assert reconcile_drive_scoring(plays, [{"team": "home"}], {"home": 3, "away": 1}) is None
    assert reconcile_drive_scoring(plays, drives + drives, {"home": 3, "away": 1}) is None
