"""Coach money: pools, asks, extensions, booster gap fills, the promotion
annuity and the internal first look (engine/coach_money.py)."""
import json
import random

from engine import coach_money as cm
from engine.coaching import CoachCard, generate_coaching_staff
from engine.coaching_portal import CoachingPortal, CoachingPortalEntry, run_coaching_match
from engine.dynasty import create_dynasty

TEAMS = [f"T{i:02d}" for i in range(12)]


def _dynasty(seed=5):
    rng = random.Random(seed)
    dyn = create_dynasty("Money", "Coach", TEAMS[0], starting_year=2026)
    dyn.add_conference("A", TEAMS[:6])
    dyn.add_conference("B", TEAMS[6:])
    dyn.team_prestige = {t: 20 + 6 * i for i, t in enumerate(TEAMS)}
    dyn._coaching_staffs = {t: generate_coaching_staff(t, prestige=dyn.team_prestige[t], rng=rng)
                            for t in TEAMS}
    return dyn


def test_extension_years_follow_the_rules():
    assert cm.extension_years({"conference_champion": True, "bowl_win": True}) == (1, ["conference title"])
    assert cm.extension_years({"bowl_win": True})[0] == 1
    assert cm.extension_years({"conference_champion": True, "playoff": True})[0] == 2
    assert cm.extension_years({"playoff": True, "final_four": True})[0] == 3
    assert cm.extension_years({"conference_champion": True, "playoff": True, "finalist": True})[0] == 5
    n, why = cm.extension_years({"conference_champion": True, "playoff": True, "champion": True})
    assert n == 7 and why == ["conference title", "playoff", "national title"]
    assert cm.extension_years({"wins": 9})[0] == 0


def test_opening_pools_scale_with_prestige_and_contracts_stay_signed():
    dyn = _dynasty()
    cm.open_books(dyn, 2026)
    pools = [cm.pool(dyn, t, 2026) for t in TEAMS]
    assert pools[-1] > 3 * pools[0]
    hc = {t: dyn._coaching_staffs[t]["head_coach"].contract_salary for t in TEAMS}
    assert hc[TEAMS[-1]] > hc[TEAMS[0]]
    # Prestige climbs: the pool grows, the signed deal does not move.
    dyn.team_prestige[TEAMS[0]] = 95
    cm.ensure_pools(dyn, 2027)
    assert cm.pool(dyn, TEAMS[0], 2027) > cm.pool(dyn, TEAMS[0], 2026)
    assert dyn._coaching_staffs[TEAMS[0]]["head_coach"].contract_salary == hc[TEAMS[0]]
    # Prestige falls: the pool never drops below where it started.
    dyn.team_prestige[TEAMS[-1]] = 1
    for y in (2027, 2028, 2029):
        cm.ensure_pools(dyn, y)
    assert cm.pool(dyn, TEAMS[-1], 2029) == cm.state(dyn)["pools"][TEAMS[-1]]["start"]


def test_booster_only_for_upper_half_and_once_a_season():
    dyn = _dynasty()
    cm.open_books(dyn, 2026)
    mk = cm.Market(dyn, 2027)
    assert mk.booster_room(TEAMS[0]) == 0
    top = TEAMS[-1]
    assert mk.booster_room(top) > 0
    hc = dyn._coaching_staffs[top]["head_coach"]
    hc.career_development["money"]["booster"] = 0
    # Force an ask over the cap, inside the booster's reach.
    cap = mk.cap(top, "head_coach")
    mk.ask = lambda card, role: cap + mk.booster_room(top) // 2
    assert mk.renew(hc, top, "head_coach", 4)
    assert cm.booster_of(hc) > 0 and hc.contract_salary == cap
    assert mk.booster_room(top) == 0
    assert any(e["kind"] == "booster" for e in cm.state(dyn)["log"]["2027"])


def test_extension_adds_years_and_never_cuts_pay():
    dyn = _dynasty()
    cm.open_books(dyn, 2026)
    team = TEAMS[5]
    dyn.team_histories[team].season_records[2026] = {"wins": 11, "losses": 1, "conference_champion": True,
                                                     "playoff": True, "final_four": True}
    hc = dyn._coaching_staffs[team]["head_coach"]
    hc.contract_years_remaining = 2
    before = cm.total_pay(hc)
    mk = cm.Market(dyn, 2027)
    rows = cm.apply_extensions(dyn, mk, 2026)
    assert [r["years"] for r in rows] == [4]
    assert hc.contract_years_remaining == 6
    assert cm.total_pay(hc) >= before
    last = hc.career_development["money"]["last_extension"]
    assert last["reasons"] == ["conference title", "playoff", "semifinal"]
    assert cm.coach_row(hc, 2027)["ext_years"] == 4
    # Applied once per season.
    assert cm.apply_extensions(dyn, mk, 2026) == []


def test_promotion_annuity_compounds_and_coordinators_build_faster():
    rng = random.Random(3)
    staff = generate_coaching_staff("X", rng=rng)
    oc, pos = staff["oc"], generate_coaching_staff("X", rng=rng)["dc"]
    pos.role = "pos_dl"
    for y in range(2026, 2031):
        cm.annuity_season(oc, "oc", y, 0.8, conference=True)
        cm.annuity_season(pos, "pos_dl", y, 0.8, conference=True)
    a = oc.career_development["money"]["annuity"]
    assert a["years"] == 5
    assert cm.appeal(oc) > cm.appeal(pos) > 0
    # Compounding: the fifth deposit adds more than the first did.
    b1 = 1.0 * (1 + 0.8 + 0.5)
    assert a["balance"] > 5 * b1
    for y in range(2031, 2045):
        cm.annuity_season(oc, "oc", y, 1.0)
    assert cm.appeal(oc) == cm.APPEAL_CAP
    cm.PROMOTION_ANNUITY = False
    try:
        assert cm.appeal(oc) == 0.0
    finally:
        cm.PROMOTION_ANNUITY = True


def test_internal_first_look_promotes_and_opens_her_seat():
    dyn = _dynasty()
    cm.open_books(dyn, 2026)
    team = TEAMS[6]
    staffs = dyn._coaching_staffs
    oc = staffs[team]["oc"]
    for a in ("instincts", "leadership", "composure", "rotations", "development", "recruiting"):
        setattr(oc, a, 92)
    oc.career_development["role_years"]["oc"] = 4
    portal = CoachingPortal(year=2027)
    portal.add_vacancy(team, "head_coach")
    weak = generate_coaching_staff("", prestige=0, rng=random.Random(9))["head_coach"]
    for a in ("instincts", "leadership", "composure", "rotations", "development", "recruiting"):
        setattr(weak, a, 30)
    portal.add_entry(CoachingPortalEntry(weak, "", "free_agent", 2027, ["head_coach"]))
    mk = cm.Market(dyn, 2027)
    mk.ask = lambda card, role: 100_000  # everyone is affordable here
    run_coaching_match(portal, staffs, dyn.team_prestige, year=2027, rng=random.Random(1),
                       money=mk, human_team=TEAMS[0])
    assert staffs[team]["head_coach"] is oc and oc.role == "head_coach"
    assert staffs[team]["oc"] is not oc
    promo = [h for h in portal.hires if h["reason"] == "internal_promotion"]
    assert promo[0]["coach_id"] == oc.coach_id and promo[0]["previous_role"] == "oc"
    assert any(e["kind"] == "promotion" for e in cm.state(dyn)["log"]["2027"])


def test_old_saves_without_money_still_load():
    card = generate_coaching_staff("A", rng=random.Random(2))["dc"]
    d = card.to_dict()
    d["career_development"].pop("money", None)
    old = CoachCard.from_dict(json.loads(json.dumps(d)))
    assert cm.booster_of(old) == 0 and cm.appeal(old) == 0.0
    assert cm.coach_row(old, 2027)["ext_years"] == 0
    dyn = create_dynasty("Old", "Coach", "A")
    dyn.nil_state = {"v": 1}
    assert cm.state(dyn)["pools"] == {}
    assert cm.pool_view(dyn, "A", 2027)["has"] is False


def test_carousel_runs_with_money_and_prices_every_new_deal():
    dyn = _dynasty(seed=11)
    dyn.current_year = 2027
    for i, t in enumerate(TEAMS):
        dyn.team_histories[t].season_records[2026] = {"wins": i % 12, "losses": 12 - i % 12,
                                                      "conference_champion": t in ("T05", "T11"),
                                                      "playoff": i >= 8, "champion": t == "T11"}
    hist = dyn.run_coaching_offseason({}, rng=random.Random(7))
    assert set(hist["money"]["pools"]) == set(TEAMS)
    t11 = [e for e in hist["money"]["extensions"] if e["team"] == "T11"]
    assert t11 and t11[0]["earned"] == 7 and t11[0]["years"] >= 1
    for t, staff in dyn._coaching_staffs.items():
        for card in staff.values():
            if card.year_signed == 2027:
                assert card.career_development["money"].get("signed_year") == 2027
