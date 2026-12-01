"""Engine tuning batch, 2026-12-01: targeted checks for each change."""
import random
from types import SimpleNamespace

from engine.game_engine import V2_ENGINE_CONFIG, ViperballEngine


def _bare_engine():
    eng = ViperballEngine.__new__(ViperballEngine)
    eng._turnover_return = lambda y: y
    return eng


def test_kick_lateral_return_uses_the_ordinary_lateral_formula():
    assert V2_ENGINE_CONFIG["int_return_kick_lateral"] == V2_ENGINE_CONFIG["int_return_lateral"]
    eng = _bare_engine()
    fast = SimpleNamespace(speed=95, agility=95)
    slow = SimpleNamespace(speed=40, agility=40)
    random.seed(3)
    f = sum(eng._interception_return_yards(fast, "kick_lateral") for _ in range(2000))
    random.seed(3)
    s = sum(eng._interception_return_yards(slow, "kick_lateral") for _ in range(2000))
    # Talent now matters, and the old flat 35 yard average is gone.
    assert f > s
    assert s / 2000 < 30


def test_receiver_focus_needs_one_dominant_receiver():
    from engine.defensive_commitments import receiver_focus
    name, strength, t, y = receiver_focus({"A": 6, "B": 3}, {"A": 90, "B": 20})
    assert name == "A" and 0 < strength <= 1 and t == 6 and y == 90
    # Spread production: no focus.
    assert receiver_focus({"A": 5, "B": 5}, {"A": 50, "B": 45})[0] is None
    # Too little evidence: no focus.
    assert receiver_focus({"A": 2}, {"A": 60})[0] is None


def test_run_recognition_reacts_sooner_with_new_settings():
    from engine.defensive_commitments import front_target
    runs = [4, 5, 3, 4, 6, 2]
    old = front_target(runs, {})
    new = front_target(runs, {}, heat_ypc=V2_ENGINE_CONFIG["dc_run_heat_ypc"],
                       success_yards=V2_ENGINE_CONFIG["dc_run_success_yards"],
                       success_par=V2_ENGINE_CONFIG["dc_run_success_par"],
                       success_weight=V2_ENGINE_CONFIG["dc_run_success_weight"])
    assert new > old
    # Held runs still draw no response.
    assert front_target([1, 0, 2, -1, 1], {}, heat_ypc=3.5, success_par=.4,
                        success_weight=.8) == 0.0


def test_both_scoring_kicks_are_valued_on_their_own():
    from engine.game_engine import PlayType
    assert V2_ENGINE_CONFIG["snap_kick_bar_scale"] == 0.55
    eng = _bare_engine()
    weak_snap = eng._scoring_kick_value(PlayType.DROP_KICK, 0.30, 0.90, 0)
    sure_place = eng._scoring_kick_value(PlayType.PLACE_KICK, 0.30, 0.90, 0)
    assert sure_place > weak_snap
    good_snap = eng._scoring_kick_value(PlayType.DROP_KICK, 0.80, 0.85, 0)
    place = eng._scoring_kick_value(PlayType.PLACE_KICK, 0.80, 0.85, 0)
    assert good_snap > place


def test_procedural_scale_is_one_constant():
    from engine.officiating import foul_class
    assert V2_ENGINE_CONFIG["procedural_penalty_scale"] == 0.85
    assert foul_class("False Start") == "procedural"
    assert foul_class("Unnecessary Roughness") != "procedural"
    assert V2_ENGINE_CONFIG["sack_rate_scale"] == 0.85


def test_passing_yards_reconcile_with_receiving_yards():
    import importlib.util
    import os
    root = os.path.join(os.path.dirname(__file__), "..")
    spec = importlib.util.spec_from_file_location(
        "recon", os.path.join(root, "scripts", "benchmark_boxscore_reconciliation.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    summary, failures = mod.run(games=4)
    assert summary["games_sides"] == 8
    assert failures == []
