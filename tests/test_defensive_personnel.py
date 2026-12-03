"""Defensive personnel and the new schemes (engine/defensive_personnel.py)."""
import random
from copy import deepcopy
from types import SimpleNamespace

from engine import defensive_personnel as DP
from engine import field_width as FW
from engine.playbook_catalog import get_package
from engine.presnap import presnap_foul_scale


def test_every_group_fields_eleven():
    for name in DP.PERSONNEL:
        assert sum(DP.counts(name)) == 11, name
    assert DP.counts("dime") == (3, 6, 2) and DP.counts("prevent") == (4, 4, 3)


def test_the_situation_picks_the_group():
    base = {"down": 1, "ytg": 20, "fp": 30, "quarter": 1, "time_remaining": 900, "lead": 0,
            "offense_style": "ground_control", "pressure": 0.5}
    assert DP.situation(base)[0] == "base"
    assert DP.situation({**base, "down": 5, "ytg": 2})[0] == "goal_line"
    assert DP.situation({**base, "down": 5, "ytg": 14})[0] == "dime"
    assert DP.situation({**base, "down": 5, "ytg": 14, "pressure": 0.8})[0] == "three_four"
    assert DP.situation({**base, "quarter": 4, "time_remaining": 200, "lead": 7})[0] == "prevent"
    assert DP.situation({**base, "offense_style": "east_coast"})[0] == "nickel"
    assert DP.situation({**base, "recent_inside_rate": 0.6})[0] == "single_high"


def test_adaptable_coordinators_change_more():
    assert DP.use_chance({"adaptability": .9, "stubbornness": .1}) > DP.use_chance(
        {"adaptability": .2, "stubbornness": .9})


def test_cover_players_and_keepers_move_the_kick_pass():
    assert DP.coverage_factor("base", "quick_kick") == 1.0
    assert DP.coverage_factor("dime", "quick_kick") < 1.0
    assert DP.coverage_factor("goal_line", "quick_kick") > 1.0
    assert DP.coverage_factor("single_high", "bomb") > DP.coverage_factor("single_high", "quick_kick")
    assert DP.coverage_factor("three_four", "quick_kick", edge_rush=True) == 1.0


def _lineup(line, backs, keepers):
    mk = lambda i, s: SimpleNamespace(name=f"p{i}", speed=s)
    out = [(mk(i, 30), "Defensive Line") for i in range(line)]
    out += [(mk(10 + i, 40 + i), "Midfield") for i in range(backs)]
    out += [(mk(20 + i, 45), "Keeper") for i in range(keepers)]
    return out


def test_base_channels_are_unchanged_and_personnel_moves_the_box():
    base = FW.assign_channels(_lineup(5, 4, 2), FW.MIDDLE, "balanced", 1.0, rng=random.Random(1))
    again = FW.assign_channels(_lineup(5, 4, 2), FW.MIDDLE, "balanced", 1.0, rng=random.Random(1),
                               fair_shift=0, force_box=())
    assert base["value"] == again["value"] and FW.box_value(base) == 0.0
    dime = FW.assign_channels(_lineup(3, 6, 2), FW.MIDDLE, "balanced", 1.0, rng=random.Random(1),
                              fair_shift=2)
    assert FW.box_value(dime) > 0  # a light box for inside runs
    assert max(dime["value"].values()) < max(base["value"].values())  # the sides are harder
    goal = FW.assign_channels(_lineup(6, 3, 2), FW.MIDDLE, "balanced", 1.0, rng=random.Random(1),
                              fair_shift=-1)
    assert FW.box_value(goal) < 0


def test_pack_line_cuts_gains_past_the_line():
    assert DP.pack_line_cut(60, 20, 1.0) == 20 - round(10 * DP.PACK_LINE_CUT)
    assert DP.pack_line_cut(60, 5, 1.0) == 5
    assert DP.pack_line_cut(75, 10, 1.0) == 10


def test_a_personnel_change_draws_substitution_flags():
    assert presnap_foul_scale("Illegal Substitution", {"defense_personnel_change": True}) > 1
    assert presnap_foul_scale("Illegal Substitution", {"defense_personnel_change": False}) == 1.0


def test_schemes_are_in_the_catalog():
    schools = {DP.PACK_LINE: {"drift", "fortress", "lockdown"}, DP.MONSTER: {"rotation", "swarm", "lockdown"},
               DP.TRIANGLE_TWO: {"shadow", "lockdown", "chaos"}, DP.BLANKET: {"fortress", "drift", "swarm"}}
    for pid, fams in schools.items():
        pkg = get_package(pid)
        assert pkg["side"] == "defense" and set(pkg["compatible_families"]) == fams


def _game(seed=11, package=None, dstyle="drift"):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    from benchmark_defensive_coaches import coach, dc_variant
    from engine.game_engine import ViperballEngine, load_team_from_json
    from engine.team_installation import new_installation
    home = load_team_from_json("data/teams/alabama.json", fresh=True)
    away = load_team_from_json("data/teams/duke.json", fresh=True)
    staff = {"head_coach": coach("p-hc", "head_coach"), "oc": coach("p-oc", "oc"),
             "dc": dc_variant("selective_pressure")}
    opp = {"head_coach": coach("p-a", "head_coach"), "oc": coach("p-aoc", "oc"),
           "dc": dc_variant("turnover_hunt")}
    if package:
        rec = new_installation(away.name, opp, "ghost", dstyle, 2026)
        rec["defense"].update(familiarity=1.0, family_familiarity=1.0,
                              packages=[{"package_id": package, "familiarity": 1.0}])
        away.installation = rec
    random.seed(seed)
    return ViperballEngine(home, away, seed=seed, neutral_site=True, weather="clear",
                           home_coaching=deepcopy(staff), away_coaching=deepcopy(opp),
                           style_overrides={away.name + "_defense": dstyle}).simulate_game()


def test_personnel_snaps_field_eleven_and_are_logged():
    game = _game()
    groups = set()
    for side in ("home", "away"):
        groups |= set(game["defensive_personnel"].get(side, {}))
    assert groups - {"base"}, "some snap should use a group other than base"
    for play in game["play_by_play"]:
        lineup = play.get("snap_lineup") or {}
        if lineup.get("defense"):
            assert len(lineup["defense"]) == 13, play.get("defense_personnel")


def test_no_personnel_calls_without_defensive_coordinators():
    from engine.game_engine import V2_ENGINE_CONFIG
    old = V2_ENGINE_CONFIG.get("defensive_coach_tactics_enabled", True)
    V2_ENGINE_CONFIG["defensive_coach_tactics_enabled"] = False
    try:
        game = _game()
    finally:
        V2_ENGINE_CONFIG["defensive_coach_tactics_enabled"] = old
    for side in ("home", "away"):
        assert set(game["defensive_personnel"].get(side, {})) <= {"base"}


def test_schemes_act_in_a_full_game():
    # Monster and Blanket act on every snap they are called; Pack Line only
    # when a gain runs into the pack, so it is checked over more games.
    acted = {}
    for pid, style, seeds in ((DP.PACK_LINE, "drift", (11, 12, 13, 14)),
                              (DP.MONSTER, "rotation", (11,)), (DP.BLANKET, "fortress", (11,))):
        total = 0
        for seed in seeds:
            game = _game(seed, pid, style)
            assert game["defensive_coach_tactics"]["away"]["packages"]["selected"].get(pid, 0) > 0
            total += sum(game["defensive_schemes"].get("away", {}).get(pid, {}).values())
        acted[pid] = total
    assert all(v > 0 for v in acted.values()), acted
