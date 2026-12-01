"""Bonus possessions are an optional rule, off by default (2026-12-01)."""
import os
import re

from engine.game_engine import V2_ENGINE_CONFIG, ViperballEngine
from engine.season import Season
from engine.dynasty import Dynasty

ROOT = os.path.join(os.path.dirname(__file__), "..")


def test_defaults_are_off():
    from api.main import CreateSeasonRequest, CreateDynastyRequest
    assert V2_ENGINE_CONFIG["bonus_possessions"] is False
    assert CreateSeasonRequest().bonus_possessions is False
    assert CreateDynastyRequest(coach_team="X").bonus_possessions is False
    assert Season.__dataclass_fields__["bonus_possessions"].default is False
    assert Dynasty.__dataclass_fields__["bonus_possessions"].default is False


def test_new_forms_have_an_unchecked_box():
    for path in ("college/new.html", "dynasty/new.html"):
        with open(os.path.join(ROOT, "stats_site", "templates", path)) as f:
            html = f.read()
        box = re.search(r'<input type="checkbox" name="bonus_possessions"[^>]*>', html)
        assert box, path
        assert "checked" not in box.group(0), path


def _games(bonus, n=3):
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "bm", os.path.join(ROOT, "scripts", "benchmark_engine.py"))
    bm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bm)
    teams, styles, pairs = bm.build_matchups(n, 7)
    out = []
    for i, (a, b) in enumerate(pairs):
        r = ViperballEngine(teams[a], teams[b], seed=50 + i,
                            style_overrides=bm.overrides(styles, a, b),
                            bonus_possessions=bonus).simulate_game()
        ints = sum(1 for p in r["play_by_play"] if p.get("result") in
                   ("kick_pass_intercepted", "lateral_intercepted", "int_return_td"))
        bonus_n = sum(r["stats"][s].get("bonus_possessions", 0) for s in ("home", "away"))
        drives = sum(1 for d in r["drive_summary"] if d.get("bonus_drive"))
        out.append((ints, bonus_n, drives))
    return out


def test_no_bonus_drives_when_off_and_some_when_on():
    off = _games(False)
    assert sum(i for i, _, _ in off) > 0
    assert all(b == 0 and d == 0 for _, b, d in off)
    on = _games(True)
    assert sum(b for _, b, _ in on) > 0
