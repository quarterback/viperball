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
