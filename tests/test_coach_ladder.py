"""The coaching ladder (engine/coach_ladder.py): sitting head coaches hired
away by bigger programs, the four career tracks, firing against
expectation, and the season rows and moves kept on coach cards."""
import json
import random

from engine import coach_ladder as cl
from engine import coach_money as cm
from engine.coaching import CoachCard, generate_coaching_staff
from engine.coaching_portal import CoachingPortal, run_coaching_match
from engine.dynasty import create_dynasty

TEAMS = [f"T{i:02d}" for i in range(20)]


def _dynasty(seed=5):
    rng = random.Random(seed)
    dyn = create_dynasty("Ladder", "Coach", TEAMS[0], starting_year=2026)
    dyn.add_conference("A", TEAMS[:10])
    dyn.add_conference("B", TEAMS[10:])
    dyn.team_prestige = {t: 20 + 3 * i for i, t in enumerate(TEAMS)}
    dyn._coaching_staffs = {t: generate_coaching_staff(t, prestige=dyn.team_prestige[t], rng=rng)
                            for t in TEAMS}
    cm.open_books(dyn, 2026)
    return dyn


def _seasons(dyn, years, star=None, star_wins=11):
    """Records drawn from place: wins rise with the program's place; the
    star program wins `star_wins` of 12."""
    for y in years:
        for i, t in enumerate(TEAMS):
            w = star_wins if t == star else 2 + (8 * i) // len(TEAMS)
            dyn.team_histories[t].season_records[y] = {"wins": w, "losses": 12 - w,
                                                       "conference_champion": t == star}


def _rows(dyn, team, card, years):
    places = cl.resource_places(dyn, 2026, TEAMS)
    for y in years:
        ctx = cl.season_context(dyn, y, None, TEAMS)
        cl.record_season_row(card, "head_coach", team, y, dyn.team_histories[team].season_records[y], ctx)
    return places


def test_tiers_and_expectation_follow_the_league():
    assert cl.tier_of(0.1) == 1 and cl.tier_of(0.6) == 2 and cl.tier_of(0.9) == 3
    assert cl.tier_name(3) == "destination"
    dyn = _dynasty()
    _seasons(dyn, [2026])
    exp = cl.expected_map(dyn, 2026, TEAMS)
    # The expectation comes from the programs near it, so it rises with place.
    assert exp[TEAMS[-1]] > exp[TEAMS[0]]
    assert abs(exp[TEAMS[10]] - dyn.team_histories[TEAMS[10]].season_records[2026]["wins"] / 12) < 0.15


def test_overachiever_has_ladder_value_and_season_rows_save():
    dyn = _dynasty()
    star = TEAMS[3]
    _seasons(dyn, [2025, 2026], star=star)
    hc = dyn._coaching_staffs[star]["head_coach"]
    places = _rows(dyn, star, hc, [2025, 2026])
    rows = cl.hc_rows(hc, star)
    assert [r["year"] for r in rows] == [2026, 2025]
    assert rows[0]["wins"] == 11 and rows[0]["expected_wins"] < 6
    assert rows[0]["postseason"] == "" and rows[0]["tier"] == 1
    v, info = cl.ladder_value(dyn, hc, star, 2027, places)
    assert info["over"] > 0.3 and v >= cl.HOT_BAR
    plain = dyn._coaching_staffs[TEAMS[4]]["head_coach"]
    _rows(dyn, TEAMS[4], plain, [2025, 2026])
    assert cl.ladder_value(dyn, plain, TEAMS[4], 2027, places)[0] < v
    # Rows survive a save round trip; a card without them still loads.
    back = CoachCard.from_dict(json.loads(json.dumps(hc.to_dict())))
    assert cl.hc_rows(back, star)[0]["wins"] == 11
    d = hc.to_dict()
    d["career_development"].pop("seasons")
    d["career_development"].pop("moves", None)
    old = CoachCard.from_dict(json.loads(json.dumps(d)))
    assert cl.seasons_of(old) == [] and cl.moves_of(old) == []


def test_bigger_program_hires_away_the_small_program_winner():
    dyn = _dynasty()
    star = TEAMS[3]
    _seasons(dyn, [2025, 2026], star=star)
    hc = dyn._coaching_staffs[star]["head_coach"]
    _rows(dyn, star, hc, [2025, 2026])
    big = TEAMS[18]
    portal = CoachingPortal(year=2027)
    portal.add_vacancy(big, "head_coach")
    mk = cm.Market(dyn, 2027)
    staffs = dyn._coaching_staffs
    # Her program cannot match; nothing ties her there.
    mk.can_counter = lambda home, card, need: False
    hc.alma_mater = ""
    run_coaching_match(portal, staffs, dyn.team_prestige, year=2027, rng=random.Random(1),
                       money=mk, human_team=TEAMS[0])
    assert staffs[big]["head_coach"] is hc
    assert staffs[star]["head_coach"] is not hc   # her seat was filled behind her
    row = [h for h in portal.hires if h["coach_id"] == hc.coach_id][0]
    assert row["reason"] == "poached" and row["track"] == "stair_step"
    assert row["to_tier"] > row["from_tier"]
    move = cl.moves_of(hc)[-1]
    assert move["kind"] == "poached" and move["to_team"] == big and move["salary"] > 0
    assert any(e["kind"] == "poached" for e in cm.news(dyn, 2027)[1])


def test_lifer_with_a_match_often_stays():
    dyn = _dynasty()
    hc = dyn._coaching_staffs[TEAMS[12]]["head_coach"]
    places = cl.ladder_places(dyn, 2027, TEAMS)
    base = cl.stay_chance(hc, TEAMS[12], TEAMS[19], places, dyn.team_prestige, True, 2027)
    hc.alma_mater = TEAMS[12]
    hc.year_signed = 2014
    tied = cl.stay_chance(hc, TEAMS[12], TEAMS[19], places, dyn.team_prestige, True, 2027)
    assert tied > base
    assert cl.stay_chance(hc, TEAMS[12], TEAMS[19], places, dyn.team_prestige, False, 2027) < tied


def test_firing_reads_expectation_not_a_flat_350():
    dyn = _dynasty()
    small, big = TEAMS[1], TEAMS[17]
    _seasons(dyn, [2024, 2025, 2026])
    for t, w in ((small, 3), (big, 4)):
        for y in (2024, 2025, 2026):
            dyn.team_histories[t].season_records[y] = {"wins": w, "losses": 12 - w}
    places = cl.resource_places(dyn, 2026, TEAMS)
    hs, hb = dyn._coaching_staffs[small]["head_coach"], dyn._coaching_staffs[big]["head_coach"]
    _rows(dyn, small, hs, [2024, 2025, 2026])
    _rows(dyn, big, hb, [2024, 2025, 2026])
    # 3 and 9 is about what a small program expects; 4 and 8 at a big one is not.
    assert not cl.fires(dyn, hs, small, 2027, places)
    assert cl.fires(dyn, hb, big, 2027, places)


def test_tracks_are_named():
    staff = generate_coaching_staff("X", rng=random.Random(4))
    oc = staff["oc"]
    assert cl.track_for_hc(oc, "oc", "X", "Y") == "coordinator"
    assert cl.track_for_hc(oc, "oc", "X", "X", internal=True) == "in_place"
    oc.career_development["ever_head_coach"] = True
    assert cl.track_for_hc(oc, "oc", "X", "Y") == "hybrid"
    assert cl.track_for_hc(staff["head_coach"], "head_coach", "X", "Y") == "stair_step"
    assert cl.TRACKS["lateral"] == "lateral step down"


def test_full_offseason_with_the_ladder_keeps_rows_and_moves():
    dyn = _dynasty(seed=11)
    dyn.current_year = 2027
    _seasons(dyn, [2026], star=TEAMS[2])
    hist = dyn.run_coaching_offseason({}, rng=random.Random(7))
    assert hist["portal_hires"] is not None
    for t, staff in dyn._coaching_staffs.items():
        for card in staff.values():
            for r in cl.seasons_of(card):
                assert {"year", "team", "role", "wins", "losses", "expected_wins"} <= set(r)
