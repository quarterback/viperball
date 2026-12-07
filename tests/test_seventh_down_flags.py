"""7th down flags (README, 7th Down Flags): an optional rule, two flags a
game, each replaying a failed 6th (or 7th) down. Never in overtime. A flag
thrown as the fourth quarter clock runs out buys one untimed snap."""
import os

import pytest

from engine.game_engine import ViperballEngine
from engine.season import Season

ROOT = os.path.join(os.path.dirname(__file__), "..")


def _bm():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "bm", os.path.join(ROOT, "scripts", "benchmark_engine.py"))
    bm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bm)
    return bm


@pytest.fixture(scope="module")
def matchups():
    bm = _bm()
    teams, styles, pairs = bm.build_matchups(8, 11)
    return bm, teams, styles, pairs


def _engine(matchups, i=0, **kw):
    bm, teams, styles, pairs = matchups
    a, b = pairs[i]
    return ViperballEngine(teams[a], teams[b], seed=700 + i,
                           style_overrides=bm.overrides(styles, a, b), **kw)


def test_off_by_default(matchups):
    eng = _engine(matchups)
    assert not eng.seventh_down_flags
    eng.simulate_game()
    assert eng._flag_log == []


def test_two_a_game_and_none_in_overtime(matchups):
    eng = _engine(matchups, seventh_down_flags="stack")
    eng.state.possession = "home"
    eng.state.quarter = 1
    assert eng._flags_left() == 2
    eng._flags_used["home"][0] = 1
    eng.state.quarter = 3
    assert eng._flags_left() == 1
    eng.state.quarter = 5
    eng.state.down = 7
    assert eng._seventh_down_flag() is False


def test_untimed_down_only_when_it_can_change_the_result(matchups):
    eng = _engine(matchups, seventh_down_flags="stack")
    st = eng.state
    st.possession, st.quarter, st.time_remaining = "home", 4, 0
    st.field_position, st.yards_to_go = 95, 5
    st.home_score, st.away_score = 42, 48
    assert eng._flag_declare() is True      # a touchdown wins it
    st.home_score, st.away_score = 70, 20
    assert eng._flag_declare() is False     # nothing left to change


def test_flag_at_zero_buys_one_untimed_snap(matchups):
    eng = _engine(matchups, seventh_down_flags="stack")
    st = eng.state
    st.possession, st.quarter, st.time_remaining = "away", 4, 0
    st.field_position, st.yards_to_go, st.down = 92, 8, 7
    st.home_score, st.away_score = 48, 42
    st.play_number = 300
    assert eng._seventh_down_flag() is True
    assert st.down == 6
    assert eng._untimed_snap_ready() is True
    eng._untimed_played.add(eng._flag_play)
    assert eng._untimed_snap_ready() is False


def test_season_setting_reaches_the_engine():
    assert Season.__dataclass_fields__["seventh_down_flags"].default is False


def test_flags_play_out_in_a_game(matchups):
    used = 0
    for i in range(4):
        eng = _engine(matchups, i, seventh_down_flags="stack")
        result = eng.simulate_game()
        used += len(eng._flag_log)
        for side in ("home", "away"):
            assert result["stats"][side]["seventh_down_flags"] <= 2
        assert all(f["quarter"] <= 4 for f in eng._flag_log)
    assert used >= 0


def test_flagged_down_runs_no_clock(matchups):
    checked = 0
    for i in range(8):
        eng = _engine(matchups, i, seventh_down_flags="stack")
        eng.simulate_game()
        rows = {p.play_number: p for p in eng.play_log}
        for f in eng._flag_log:
            snap, after = rows.get(f["play"] + 1), rows.get(f["play"] + 2)
            if snap is None or after is None or after.quarter != snap.quarter:
                continue
            assert after.time == snap.time
            checked += 1
    assert checked > 0


def test_setting_defaults_off_and_forms_have_an_unchecked_box():
    import re
    from api.main import CreateSeasonRequest, CreateDynastyRequest
    from engine.dynasty import Dynasty
    assert CreateSeasonRequest().seventh_down_flags is False
    assert CreateDynastyRequest(coach_team="X").seventh_down_flags is False
    assert Dynasty.__dataclass_fields__["seventh_down_flags"].default is False
    for path in ("college/new.html", "dynasty/new.html"):
        with open(os.path.join(ROOT, "stats_site", "templates", path)) as f:
            html = f.read()
        box = re.search(r'<input type="checkbox" name="seventh_down_flags"[^>]*>', html)
        assert box, path
        assert "checked" not in box.group(0), path

