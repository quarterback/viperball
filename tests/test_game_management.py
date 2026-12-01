"""Game day management (engine/game_management.py): objectives, victory
formation, timeouts, late downs and staff advice."""
import random
from types import SimpleNamespace

import pytest

from engine import game_management as gmod
from engine.game_management import GameManager, win_chance, catch_up_chance


def _state(**kw):
    base = dict(home_score=0, away_score=0, quarter=4, time_remaining=300,
                possession="home", home_timeouts=4, away_timeouts=4, down=1,
                yards_to_go=20, field_position=30, play_number=1, kick_mode=False,
                three_min_warning_triggered=True, home_challenges=3, away_challenges=3)
    base.update(kw)
    return SimpleNamespace(**base)


def _manager(state, clock_stopped=False, **staff):
    # About one drive every 100 seconds so far, as in a real game.
    elapsed = (min(state.quarter, 4) - 1) * 600 + (600 - state.time_remaining)
    eng = SimpleNamespace(state=state, _game_clock_stopped=clock_stopped,
                          drive_log=[None] * max(0, int(elapsed / 100)),
                          play_log=[], drive_play_count=0, home_team=None, away_team=None,
                          weather_info={})
    gm = GameManager(eng, seed=7)
    for side in ("home", "away"):
        gm.staff[side].update(game_management=1.0, composure=1.0, clock=0.8, instincts=1.0)
        gm.staff[side].update(staff.get(side, {}))
    return gm


def test_staff_defaults_without_coaches():
    prof = gmod.read_staff(None, None)
    assert prof["has_staff"] is False and prof["has_sc"] is False
    assert 0.0 <= prof["sc_judgment"] <= 1.0


def test_sc_card_drives_line_judgment():
    good = gmod.read_staff({}, {}, {"kind": "sc", "id": "SC-1", "fitness": 92, "physio": 85, "line_play": 90})
    poor = gmod.read_staff({}, {}, {"kind": "sc", "id": "SC-2", "fitness": 30, "physio": 30, "line_play": 30})
    assert good["sc_judgment"] > poor["sc_judgment"]


def test_victory_formation_waits_for_the_window():
    # Kneels could run out 200 seconds, but victory formation waits until
    # the clock is under the play clock or 25 seconds, whichever is lower.
    gm = _manager(_state(home_score=10, time_remaining=200, away_timeouts=0))
    assert gm.kneel_window() == 25
    assert not gm.should_kneel()
    gm = _manager(_state(home_score=10, time_remaining=30, away_timeouts=0))
    assert not gm.should_kneel()


def test_victory_formation_counts_downs_timeouts_and_clock():
    # Inside the window: downs and timeouts still have to cover the clock.
    gm = _manager(_state(home_score=3, time_remaining=24, down=5, away_timeouts=3))
    assert gm.should_kneel()
    gm = _manager(_state(home_score=3, time_remaining=24, down=6, away_timeouts=3),
                  clock_stopped=True)
    assert not gm.should_kneel()
    # Never kneel while trailing or tied in the fourth.
    gm = _manager(_state(home_score=0, away_score=0, time_remaining=20, away_timeouts=0))
    assert not gm.should_kneel()


def test_leading_carrier_goes_down_short_only_before_the_final_kneel():
    gm = _manager(_state(home_score=4, time_remaining=28, down=2, away_timeouts=0),
                  home={"clock": 1.0})
    assert gm.go_down_short("home", first_down=True)
    # With a minute and a half left she scores: the offense still has to
    # run its offense, and victory formation is not available yet.
    gm = _manager(_state(home_score=4, time_remaining=90, down=2, away_timeouts=0),
                  home={"clock": 1.0})
    assert not gm.go_down_short("home", first_down=True)
    # Trailing or tied: always score.
    gm = _manager(_state(home_score=0, away_score=2, time_remaining=20, away_timeouts=0))
    assert not gm.go_down_short("home", first_down=True)


def _burning(dc_quality=1.0):
    gm = _manager(_state(home_score=5, time_remaining=200, possession="home"),
                  away={"dc_quality": dc_quality})
    gm.objective["home"] = "consume_clock"
    gm._evaluated["home"] = (1, "home", 4)
    gm.engine._front_adjust = {"home": 0.0, "away": 0.0}
    gm.engine._pass_adjust = {"home": 0.0, "away": 0.0}
    gm.engine._opp_kick_log = {"home": [], "away": []}
    return gm


def test_defense_loads_the_box_against_a_clock_burn():
    gm = _burning()
    assert gm.clock_burn_read("away") > 0.7
    assert gm.effective_front("away") > 0.15
    bias = gm.unit_bias("away", "defense")
    assert bias["stacked"] > 0 and bias["spread"] < 0
    # A slow staff sees it later and loads less.
    assert _burning(0.0).effective_front("away") < gm.effective_front("away")


def test_offense_answers_a_stacked_box_with_counters_not_more_dives():
    gm = _burning()
    counter = gm.offense_counter_bias("home")
    assert counter["counter"] > 0 and counter["draw"] > 0
    assert counter["dive_option"] < 0 and counter["power"] < 0
    assert "kick_pass" not in counter and "lateral_spread" not in counter


def test_bonus_possession_rule_shapes_possessions_and_ball_security():
    gm = _burning()
    gm.engine.bonus_possessions_enabled = True
    on = gm.unit_bias("home", "offense")["kick_pass"]
    gm.engine.bonus_possessions_enabled = False
    off = gm.unit_bias("home", "offense")["kick_pass"]
    assert on < off < 0
    assert gm.split_possessions(4, True, "home") == (2, 2)
    gm.engine._bonus_recipient = "home"
    gm.engine._bonus_drives_remaining = 1
    assert gm.split_possessions(4, True, "home") == (3, 2)
    assert gm.split_possessions(4, False, "away") == (2, 3)


def test_kneel_clock_runs_only_when_clock_was_running():
    gm = _manager(_state(home_score=5), clock_stopped=True)
    assert gm.kneel_seconds() <= 4
    gm = _manager(_state(home_score=5), clock_stopped=False)
    assert gm.kneel_seconds() >= 35


def test_timeout_reserve_uses_each_teams_own_clock_management():
    st = _state(quarter=3, time_remaining=400, possession="home")
    gm = _manager(st, home={"clock": 0.95}, away={"clock": 0.05})
    home_value = gm.reserve_value("home")
    away_value = gm.reserve_value("away")
    # Swap possession: the values follow the team, not the offense.
    st.possession = "away"
    assert gm.reserve_value("home") == pytest.approx(home_value)
    assert gm.reserve_value("away") == pytest.approx(away_value)
    assert home_value > away_value


def test_legacy_defensive_reserve_reads_defensive_clock_management():
    import inspect
    from engine.game_engine import ViperballEngine
    src = inspect.getsource(ViperballEngine.call_timeout)
    assert "_def_ideal_reserve = 1 if def_clock_mgmt > 0.5 else 0" in src
    assert "def_timeouts > _def_ideal_reserve" in src


def test_clock_stop_requests_only_on_a_running_clock():
    st = _state(home_score=0, away_score=5, quarter=4, time_remaining=90, possession="home")
    eng_running = _manager(st, clock_stopped=False)
    cats = {r["category"] for r in eng_running.timeout_requests()}
    assert "offensive_clock_stop" in cats
    eng_stopped = _manager(st, clock_stopped=True)
    cats = {r["category"] for r in eng_stopped.timeout_requests()}
    assert "offensive_clock_stop" not in cats


def test_late_objectives_follow_score_clock_and_possession():
    gm = _manager(_state(home_score=0, away_score=14, time_remaining=240, possession="home"))
    assert gm._candidate("home")[0] == "multi_score_comeback"
    assert gm._candidate("away")[0] in ("contain_explosive", "close_out", "protect_ball")
    gm = _manager(_state(home_score=5, away_score=0, time_remaining=200, possession="home"))
    assert gm._candidate("home")[0] == "consume_clock"
    assert gm._candidate("away")[0] == "force_possession_change"
    gm = _manager(_state(home_score=40, away_score=0, quarter=4, time_remaining=200))
    assert gm._candidate("home")[0] == "close_out"
    assert gm._candidate("away")[0] == "damage_limitation"


def test_objective_tilts_play_choices_without_new_systems():
    gm = _manager(_state(home_score=5, time_remaining=200))
    gm.objective["home"] = "consume_clock"
    gm._evaluated["home"] = (1, "home", 4)
    bias = gm.unit_bias("home", "offense")
    assert bias["power"] > 0 and bias["lateral_spread"] < 0
    assert all(abs(v) <= 0.6 for v in bias.values())


def test_win_chance_moves_the_right_way():
    assert win_chance(9, [25], [25]) > win_chance(0, [25], [25]) > win_chance(-9, [25], [25])
    assert win_chance(3, [], [25]) > win_chance(3, [], [25, 25])
    assert catch_up_chance(12, 1) < catch_up_chance(12, 3)


def test_kick_futility_uses_possessions_left():
    gm = _manager(_state(home_score=0, away_score=7, time_remaining=40, possession="home"))
    assert gm.kick_futile("home", 3)
    assert not gm.kick_futile("home", 9)
    gm = _manager(_state(home_score=0, away_score=7, time_remaining=550, possession="home"))
    assert not gm.kick_futile("home", 3)


def test_sixth_down_goes_for_it_when_the_kick_cannot_tie_late():
    from engine.game_engine import PlayType
    gm = _manager(_state(home_score=0, away_score=5, time_remaining=25, down=6,
                         field_position=70, possession="home"))
    values = {None: -1.0, PlayType.PLACE_KICK: 1.0}
    ctx = {"fp": 70, "ytg": 4, "p_go": 0.33, "kicks": {PlayType.PLACE_KICK: 0.8},
           "baseline": 20, "punt_spot": None}
    picks = [gm.sixth_down(dict(values), ctx) for _ in range(20)]
    assert picks.count(None) >= 18


def test_sixth_down_takes_the_tying_kick_late():
    from engine.game_engine import PlayType
    gm = _manager(_state(home_score=0, away_score=5, time_remaining=25, down=6,
                         field_position=72, possession="home"))
    values = {None: 0.0, PlayType.DROP_KICK: 0.0}
    ctx = {"fp": 72, "ytg": 15, "p_go": 0.28, "kicks": {PlayType.DROP_KICK: 0.75},
           "baseline": 20, "punt_spot": None}
    picks = [gm.sixth_down(dict(values), ctx) for _ in range(20)]
    assert picks.count(PlayType.DROP_KICK) >= 16


def test_scheme_reset_buys_an_adjustment():
    st = _state(quarter=2, time_remaining=400)
    gm = _manager(st)
    gm.engine.play_log = [SimpleNamespace(possession="home", play_type="run", play_family="power",
                                          yards_gained=-2),
                          SimpleNamespace(possession="home", play_type="run", play_family="power",
                                          yards_gained=-3)]
    gm.engine._drive_consecutive_negative = 2
    gm.after_timeout("home", "scheme_reset")
    assert gm.resets["home"]["avoid"] == "power"
    assert gm.engine._drive_consecutive_negative == 0
    assert gm.unit_bias("home", "offense")["power"] < 0
    for _ in range(gm.cfg["reset_plays"]):
        gm.tick_reset("home")
    assert "power" not in gm.unit_bias("home", "offense")


def test_oc_reads_the_coordinator_monitor_coverage_focus():
    """One coverage system: the engine's coordinator monitor picks the
    receiver; the OC looks elsewhere when an extra defender is on her."""
    gm = _manager(_state(quarter=2, time_remaining=400), home={"oc_quality": 1.0})
    star = SimpleNamespace(name="Star Viper", number=1, position="Viper")
    other = SimpleNamespace(name="Other", number=2, position="Wingback")
    gm.engine._cover_focus = {"home": (None, 0.0), "away": ("Star Viper", 0.6)}
    assert gm.coverage_focus("away") == "Star Viper"
    w = gm.receiver_lean("home", [star, other], [1.0, 1.0])
    assert w[0] < w[1]


def test_line_rotations_belong_to_sc_coach():
    gm = _manager(_state(), home={"sc_judgment": 0.95}, away={"sc_judgment": 0.2})
    assert gm.line_preference("home", "Offensive Line", 0.0) > gm.line_preference("away", "Offensive Line", 0.0)
    # Skill positions keep the head coach and coordinator's preference.
    assert gm.line_preference("home", "Viper", 0.3) == 0.3


def test_full_game_runs_with_and_without_game_management():
    from engine.coaching import generate_coaching_staff
    from engine.game_engine import V2_ENGINE_CONFIG, ViperballEngine, load_team_from_json
    from pathlib import Path
    paths = sorted(Path("data/teams").glob("*.json"))[:2]
    home = load_team_from_json(str(paths[0]), fresh=False)
    away = load_team_from_json(str(paths[1]), fresh=False)
    rng = random.Random(3)
    hs, aws = generate_coaching_staff("H", 60, rng=rng), generate_coaching_staff("A", 60, rng=rng)
    r = ViperballEngine(home, away, seed=11, home_coaching=hs, away_coaching=aws,
                        home_sc={"kind": "sc", "id": "SC-x", "fitness": 80, "physio": 70,
                                 "line_play": 75}).simulate_game()
    diag = r["game_management"]
    assert diag["objective_counts"]["home"]
    assert set(diag) >= {"objective_counts", "decisions", "log"}
    old = V2_ENGINE_CONFIG["game_management_enabled"]
    V2_ENGINE_CONFIG["game_management_enabled"] = False
    try:
        r2 = ViperballEngine(home, away, seed=11, home_coaching=hs, away_coaching=aws).simulate_game()
    finally:
        V2_ENGINE_CONFIG["game_management_enabled"] = old
    assert r2["game_management"] == {}
