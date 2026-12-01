from collections import Counter
from pathlib import Path
import random

import pytest

from engine import thirteen as XIII
from engine.game_engine import ViperballEngine, load_team_from_json, player_label
from engine.play_log import encode_tape, tape_plays
from engine.player_card import player_to_card
from engine.recruiting import generate_single_recruit

DATA = Path(__file__).resolve().parents[1] / "data"


def college_team(key):
    return load_team_from_json(DATA / "teams" / f"{key}.json")


def matchup(**kwargs):
    return ViperballEngine(college_team("alabama"), college_team("auburn"), seed=418, **kwargs)


def test_opening_rosters_and_recruits_have_distinct_positions():
    first, second = (college_team("alabama") for _ in range(2))
    depth = Counter(p.position for p in first.players)
    assert all(depth[role] == count for role, count in XIII.DEPTH.items())
    assert [(p.player_id, p.position) for p in first.players] == [
        (p.player_id, p.position) for p in second.players]
    assert len({p.number for p in first.players}) == len(first.players)
    for i, role in enumerate(XIII.POSITIONS):
        player = next(p for p in first.players if p.position == role)
        assert player.archetype in XIII.ARCHETYPES[role]
        assert player.overall == player_to_card(player, first.name).overall
        recruit = generate_single_recruit(str(i), position=role, rng=random.Random(i))
        card = recruit.to_player_card(first.name)
        assert card.position == role and card.archetype in XIII.ARCHETYPES[role]
        assert card.overall == recruit.true_overall


@pytest.mark.parametrize("group", ["nvl_teams", "wvl_teams", "al_teams"])
def test_professional_opening_rosters(group):
    team = load_team_from_json(next(iter(sorted((DATA / group).rglob("*.json")))))
    assert XIII.DEPTH.keys() <= {p.position for p in team.players}


def test_high_school_and_national_rosters():
    from engine.fiv import generate_single_national_team
    from engine.hs_league import _hs_engine_team, generate_hs_team

    school = _hs_engine_team(generate_hs_team("Example High", "OH", "Example", random.Random(9)))
    country = generate_single_national_team("USA", random.Random(9)).to_engine_team()
    for team in (school, country):
        assert set(XIII.POSITIONS) <= {p.position for p in team.players}
    e = ViperballEngine(school, country, seed=9, officiating_level="high_school")
    assert len(e._lineup(e.home_team, set(), "offense")) == XIII.PLAYERS_PER_SIDE
    assert len(e._lineup(e.away_team, set(), "defense")) == XIII.PLAYERS_PER_SIDE


def test_fatigue_rotates_concierge_then_injury_uses_attribute_fit():
    e = matchup()
    team = e.home_team

    def concierge():
        return next(p for p, role in e._lineup(
            team, e._unavailable_in_game(team), "offense") if role == XIII.CONCIERGE)

    starter = concierge()
    starter.game_energy = 5
    e._rotate_shifts()
    assert starter.game_shifts == 1
    backup = concierge()
    assert backup is not starter and backup.position == XIII.CONCIERGE
    e._injured_in_game(team).update({starter.name, backup.name})
    replacement = concierge()
    assert replacement.position != XIII.CONCIERGE
    assert replacement not in (starter, backup)
    e.state.possession = "home"
    assert replacement not in e._offense_skill(team)
    e._credit_snap_counts()
    assert e._snap_lineup["snapper"] == player_label(replacement)
    assert e._snap_lineup["snap_recipient"] != player_label(replacement)


def test_legal_assignments_in_full_game_and_compact_tape():
    e = matchup()
    game = e.simulate_game()
    snaps = []
    results = set()
    for p in game["play_by_play"]:
        snap = p.get("snap_lineup")
        if not snap:
            continue
        snaps.append((p, snap))
        off = Counter(snap["offense_roles"].values())
        defense = Counter(snap["defense_roles"].values())
        assert sum(off.values()) == sum(defense.values()) == XIII.PLAYERS_PER_SIDE
        assert off[XIII.CONCIERGE] == defense[XIII.ROVER] == defense[XIII.WIDE_MONITOR] == 1
        assert off[XIII.UPBACK] + off[XIII.SPLIT_END] == 1
        assert off[snap["personnel"]] == 1
        assert snap["offense_roles"][snap["snapper"]] == XIII.CONCIERGE
        assert snap["snap_recipient"] in snap["offense"] and snap["snap_recipient"] != snap["snapper"]
        assert snap["wide_monitor_depth"] == min(15, 100 - p["analytics_before"]["field_position"])
        if p["play_type"] == "kick_pass":
            assert snap["snapper"] not in p["players"][:2]
            rush = p.get("rush_event")
            if rush:
                monitor = next(name for name, role in snap["defense_roles"].items()
                               if role == XIII.WIDE_MONITOR)
                assert monitor in rush["coverage_players"] and monitor not in rush["rushers"]
                assert snap["snapper"] in rush["blockers"]
        results.add(snap["personnel"])
    assert len(snaps) > 100
    assert results == set(XIII.FLEX)
    decoded = tape_plays(encode_tape([p for p, _ in snaps]))
    for play, (_, snap) in zip(decoded, snaps, strict=True):
        stored = play["snap_lineup"]
        for key in ("snapper", "snap_recipient", "wide_monitor_depth", "rover_depth", "offense", "defense"):
            assert stored[key] == snap[key]
    from engine.box_score_ledger import scoring_ledger
    official = {side: data["score"] for side, data in game["final_score"].items()}
    ledger = scoring_ledger(game["play_by_play"], official)
    for side, score in official.items():
        assert ledger[side]["score_from_plays"] == score


def test_scheme_baselines_and_goal_line_exception():
    for style, expected in XIII.UPBACK_SHARE.items():
        share = XIII.upback_share(style, "adaptive", 1, 20, 30, 0, .5, 0, "")
        assert share == expected
    assert XIII.monitor_depth(20) == XIII.monitor_depth(85) == 15
    assert XIII.monitor_depth(97) == 3


def test_rover_can_join_existing_pressure_call_without_leaving_deep_empty():
    e = matchup()
    e.state.possession = "home"
    attack, defense = e.home_team, e.away_team
    rover = e._players_in_roles(defense, "defense", (XIII.ROVER,))[0]
    monitor = e._players_in_roles(defense, "defense", (XIII.WIDE_MONITOR,))[0]
    rover.pass_rush_technique = rover.pass_rush_strength = 96
    rover.agility = rover.speed = rover.power = 96
    e._active_defensive_call = {"blitz": True, "intended_rushers": 4, "alignment": "stacked"}
    plan = e._plan_kick_pass_rush(attack, defense)
    assert rover in plan["rushers"] and rover not in plan["coverage"]
    assert monitor in plan["coverage"] and monitor not in plan["rushers"]
