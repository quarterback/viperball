"""Thirteen a side: roster rules, the NIL market, coaching and game
management know the five new positions and the Deep End name."""
from engine import thirteen as XIII


def test_nil_market_values_every_position():
    from engine.nil_economy import POSITION_VALUE
    for pos in XIII.POSITIONS:
        assert pos in POSITION_VALUE
    assert POSITION_VALUE["Split End"] >= POSITION_VALUE["Upback"] > POSITION_VALUE["Wide Monitor"]


def test_portal_and_roster_targets_include_new_positions():
    from engine.transfer_portal import _PORTAL_DEPTH
    from engine.roster_continuity import COLLEGE_DEPTH, COLLEGE_ROSTER_TARGET
    for pos, depth in XIII.DEPTH.items():
        assert _PORTAL_DEPTH[pos] == depth
        assert COLLEGE_DEPTH[pos] == depth
    assert COLLEGE_ROSTER_TARGET == XIII.STANDARD_ROSTER_SIZE


def test_fcs_fill_teams_have_the_new_positions():
    from engine.season import generate_fcs_team
    team = generate_fcs_team("Fill State", "Fillers")
    positions = [p.position for p in team.players]
    for pos in XIII.POSITIONS:
        assert positions.count(pos) == XIII.DEPTH[pos]


def test_injuries_know_new_positions():
    from engine.injuries import _BASE_INJURY_PROB, POSITION_FLEXIBILITY
    for pos in XIII.POSITIONS:
        assert pos in _BASE_INJURY_PROB and POSITION_FLEXIBILITY[pos][0] == pos


def test_coaching_portal_areas_cover_new_positions():
    from engine.coaching_portal import _get_area_positions
    assert {"Concierge", "Upback", "Split End"} <= _get_area_positions("oc")
    assert {"Rover", "Wide Monitor"} <= _get_area_positions("dc")
    assert "Wide Monitor" in _get_area_positions("pos_kicks")


def test_deep_end_reads_as_keeper():
    from engine.player_card import PlayerCard, card_to_player
    assert XIII.canonical_position("Deep End") == "Keeper"
    card = PlayerCard.from_dict({"player_id": "x", "first_name": "A", "last_name": "B",
                                 "number": 3, "position": "Deep End"})
    assert card.position == "Keeper"
    card.position = "Deep End"
    assert card_to_player(card).position == "Keeper"


def test_live_objective_steers_upback_or_split_end():
    args = ("balanced", "adaptive", 1, 20, 30, 0, .5, 0)
    neutral = XIII.upback_share(*args, "normal")
    assert XIII.upback_share(*args, "close_out") > neutral
    assert XIII.upback_share(*args, "protect_ball") > neutral
    assert XIII.upback_share(*args, "multi_score_comeback") < neutral


def test_offense_fallback_list_excludes_new_defenders():
    import inspect
    from engine.game_engine import ViperballEngine
    assert "XIII.DEFENSE" in inspect.getsource(ViperballEngine._offense_all)


def test_awards_have_slots_and_groups_for_new_roles():
    from engine import awards
    groups = {awards._pos_group(p) for p in XIII.POSITIONS}
    assert groups == {"concierge", "upback", "split_end", "rover", "wide_monitor"}
    assert awards._pos_group("Slotback") == "back"
    assert awards._pos_group("Deep End") == "keeper_def"
    slot_groups = {g for g, _, _ in awards._AA_SLOTS}
    assert groups <= slot_groups
    assert {"rover", "wide_monitor"} <= set(awards.DEFENSIVE_GROUPS)
    se = {"games": 10, "kick_pass_receiving_yards": 600, "kick_pass_receptions": 40, "tds": 5}
    assert awards._stat_score_for_group(se, "split_end") > 0
    assert "rec yds" in awards._format_stat_line(se, "split_end")


def test_rotation_profiles_are_role_specific():
    from engine.game_engine import V2_ENGINE_CONFIG
    prof = V2_ENGINE_CONFIG["rotation_profiles"]
    for role in XIII.POSITIONS:
        assert prof[role]["slots"] == 1
        assert prof[role]["side"] == ("offense" if role in XIII.OFFENSE else "defense")
    assert prof["Concierge"]["load"] > prof["Wide Monitor"]["load"]
    assert prof["Wide Monitor"]["out"] < prof["Rover"]["out"]


def test_concierge_and_wide_monitor_are_never_seagulls():
    import inspect
    from engine.game_engine import ViperballEngine
    assert set(XIII.NEVER_SEAGULL) == {"Concierge", "Wide Monitor"}
    assert "XIII.NEVER_SEAGULL" in inspect.getsource(ViperballEngine._seagull_listing)


def test_role_profiles_follow_the_role_table():
    for role in XIII.POSITIONS:
        w = XIII.PROFILES[role]
        assert abs(sum(w.values()) - 1.0) < 1e-3
        core = XIII._weights(XIII.CORE[role], XIII.CORE_SHARE)
        assert abs(sum(core.values()) - XIII.CORE_SHARE) < 1e-6
        assert set(core) <= set(w)
    assert XIII.CORE_ATTRIBUTES["Split End"] == ("speed", "agility", "hands")
    assert XIII.ARCHETYPES["Concierge"]["cc_technician"][1] == ("hands", "awareness")
    assert XIII.RATING_MAP["Carrying"] == ("hands", "power")


def test_archetype_compares_peaks_by_average():
    # A Technician (two peaks) is not beaten just because Anchor lists three.
    base = {"power": 50, "agility": 50, "awareness": 80, "hands": 85,
            "run_block": 50, "pass_block": 50, "stamina": 50}
    off = XIII.STAT_OFFSETS["Concierge"]
    rating = lambda s: base.get(s, 50) + off.get(s, 0)
    assert XIII.archetype_for("Concierge", rating) == "cc_technician"


def test_bad_snap_chance_follows_technique():
    assert XIII.bad_snap_chance(90) < XIII.bad_snap_chance(50) < XIII.bad_snap_chance(30)
    lo, hi = XIII.BAD_SNAP_RANGE
    assert XIII.bad_snap_chance(99) >= lo and XIII.bad_snap_chance(0) <= hi
