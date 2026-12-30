"""Yards saved against an average defender (December 7, 2026)."""
import glob
import json
import random

from engine import defense_credit as DC
from engine.game_engine import Player, ViperballEngine, load_team_from_json
from engine.viperball_metrics import apply_position_yards

FILES = sorted(glob.glob("data/teams/*.json"))


def _game(seed):
    random.seed(seed)
    home = load_team_from_json(FILES[3], fresh=True)
    away = load_team_from_json(FILES[9], fresh=True)
    return ViperballEngine(home, away, seed=seed).simulate_game()


def _plays(result):
    return json.dumps([(p.get("yards"), p.get("result")) for p in result["play_by_play"]])


def test_measuring_never_changes_the_game(monkeypatch):
    # Return coverage is a real contest (a better cover player shortens the
    # return), so it is held level here; everything else is measurement.
    monkeypatch.setattr(DC, "coverage_cut", lambda p: 0.0)
    measured = _game(41)
    monkeypatch.setattr(DC, "average_twin", lambda p, side="defense": p)
    same_twin = _game(41)
    assert _plays(measured) == _plays(same_twin)
    # Against herself a player saves and wins nothing.
    lines = [p for side in ("home", "away") for p in same_twin["player_stats"][side]]
    assert all(p.get("def_yards_saved", 0) == 0 and p.get("block_yards", 0) == 0 for p in lines)
    lines = [p for side in ("home", "away") for p in measured["player_stats"][side]]
    assert any(p.get("def_yards_saved", 0) for p in lines)
    assert any(p.get("block_yards", 0) for p in lines if p.get("position") == "Offensive Line")


def test_coverage_contest_shortens_returns_for_better_cover_players():
    eng = ViperballEngine.__new__(ViperballEngine)
    fast = Player(number=3, name="C", position="Keeper", speed=80, stamina=60,
                  kicking=50, lateral_skill=50, tackling=80)
    fast.awareness = 75
    slow = Player(number=4, name="D", position="Keeper", speed=30, stamina=60,
                  kicking=50, lateral_skill=50, tackling=30)
    slow.awareness = 30
    assert eng._coverage_contest(fast, 20) < 20 < eng._coverage_contest(slow, 20)
    assert fast.game_def_yards_saved > 0 > slow.game_def_yards_saved
    twin = DC.average_twin(fast)
    assert DC.coverage_cut(twin) == 0


def test_average_twin_changes_skill_only():
    p = Player(number=1, name="A", position="Keeper", speed=90, stamina=60,
               kicking=50, lateral_skill=50, tackling=95)
    p.game_energy = 40.0
    twin = DC.average_twin(p)
    assert twin is not p
    assert twin.tackling == DC.POSITION_AVERAGES["Keeper"]["tackling"]
    assert twin.game_energy == 40.0 and p.tackling == 95
    other = Player(number=2, name="B", position="Concierge", speed=50, stamina=50,
                   kicking=50, lateral_skill=50, tackling=50)
    assert DC.average_twin(other) is other


def test_yard_estimates_are_centered_per_snap_within_each_position():
    players = [
        dict(position="Keeper", def_yards_saved=300, defensive_snaps=600),
        dict(position="Keeper", def_yards_saved=-30, defensive_snaps=300),
        dict(position="Rover", def_yards_saved=80, defensive_snaps=600),
        dict(position="Offensive Line", block_yards=120, offensive_snaps=600),
        dict(position="Offensive Line", block_yards=-40, offensive_snaps=600),
        dict(position="Halfback"),
    ]
    apply_position_yards(players)
    assert [p["def_yards_above_avg"] for p in players] == [120, -120, 0, 0, 0, 0]
    assert [p["block_yards_above_avg"] for p in players] == [0, 0, 0, 80, -80, 0]
