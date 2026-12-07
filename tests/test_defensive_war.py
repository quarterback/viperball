"""Defensive WAR from yards saved against an average defender (December 7, 2026)."""
import glob
import json
import random

from engine import defense_credit as DC
from engine.game_engine import Player, ViperballEngine, load_team_from_json
from engine.viperball_metrics import _WAR_DEFENSE_SHARE, apply_war

FILES = sorted(glob.glob("data/teams/*.json"))


def _game(seed):
    random.seed(seed)
    home = load_team_from_json(FILES[3], fresh=True)
    away = load_team_from_json(FILES[9], fresh=True)
    return ViperballEngine(home, away, seed=seed).simulate_game()


def _plays(result):
    return json.dumps([(p.get("yards"), p.get("result")) for p in result["play_by_play"]])


def test_measuring_defense_never_changes_the_game(monkeypatch):
    measured = _game(41)
    monkeypatch.setattr(DC, "average_twin", lambda p: p)
    same_twin = _game(41)
    assert _plays(measured) == _plays(same_twin)
    # Against herself a defender saves nothing.
    assert all(p.get("def_yards_saved", 0) == 0
               for side in ("home", "away") for p in same_twin["player_stats"][side])
    assert any(p.get("def_yards_saved", 0) for side in ("home", "away")
               for p in measured["player_stats"][side])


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


def _line(pos, saved, snaps, touches=0, yards=0):
    return {"position": pos, "def_yards_saved": saved, "defensive_snaps": snaps,
            "touches": touches, "yards": yards}


def test_dwar_measures_against_the_position_and_shares_wins_with_offense():
    players = [_line("Keeper", 300, 600), _line("Keeper", -100, 600),
               _line("Defensive Line", 50, 600), _line("Defensive Line", 50, 600),
               _line("Halfback", 0, 0, touches=150, yards=900)]
    apply_war(players)
    good, poor, dl1, dl2, back = players
    # League yards saved at each position sum to zero.
    assert good["def_yards_above_avg"] + poor["def_yards_above_avg"] == 0
    assert dl1["def_yards_above_avg"] == 0
    assert good["dwar"] > dl1["dwar"] > poor["dwar"]
    for r in players:
        assert r["war"] == round(r["owar"] + r["dwar"], 2)
    share = sum(r["dwar"] for r in players) / sum(r["war"] for r in players)
    assert abs(share - _WAR_DEFENSE_SHARE) < 0.02


def test_old_lines_without_yards_saved_still_get_war():
    players = [{"position": "Halfback", "touches": 100, "yards": 500}]
    apply_war(players)
    assert players[0]["dwar"] == 0 and players[0]["war"] == players[0]["owar"]
