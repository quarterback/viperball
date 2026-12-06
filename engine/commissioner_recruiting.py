"""Commissioner recruiting: independent school plans, funded offers and scouting.

All schools use the existing annual recruiting allocation. Aid is a one-year
entry scholarship, not NIL pay or a new source of money. Offers reserve the
full quoted cost until signing; only accepted offers become commitments.
"""
from copy import deepcopy
import math
import random

from engine.international_recruiting import is_international
from scripts.feeder_markets import FEEDER_MARKETS

FULL_AID = 30_000
AID_FRACTIONS = (0., .25, .5, .75, 1.)
SCOUT_POINTS = 30
MARKET_COST = 4
KNOWN_MARKET_COST = 1


def aid_cost(fraction):
    if fraction not in AID_FRACTIONS:
        raise ValueError("Choose no aid, a quarter, half, three quarters or full aid.")
    return int(FULL_AID * fraction)


def plan_for(dynasty, year, team, *, create=False):
    from engine.nil_economy import state
    st = state(dynasty)
    if create:
        plans = st.setdefault("commissioner_recruiting", {}).setdefault(str(year), {})
        return plans.setdefault(team, {"offers": {}, "reports": {}, "markets": [],
                                      "scouting_spent": 0, "auto_fill": True})
    return st.get("commissioner_recruiting", {}).get(str(year), {}).get(team, {
        "offers": {}, "reports": {}, "markets": [], "scouting_spent": 0, "auto_fill": True,
    })


def networks(dynasty, team):
    from engine.nil_economy import state
    return state(dynasty).get("recruiting_networks", {}).get(team, {})


def market_access(dynasty, year, team, region):
    return region in plan_for(dynasty, year, team)["markets"]


def open_market(dynasty, year, team, region):
    from engine.nil_economy import state
    if region not in FEEDER_MARKETS:
        raise ValueError("Unknown recruiting territory.")
    plan = plan_for(dynasty, year, team, create=True)
    if region in plan["markets"]:
        return
    cost = KNOWN_MARKET_COST if networks(dynasty, team).get(region, 0) else MARKET_COST
    if plan["scouting_spent"] + cost > SCOUT_POINTS:
        raise ValueError("Not enough scouting points.")
    plan["markets"].append(region)
    plan["scouting_spent"] += cost
    network = state(dynasty).setdefault("recruiting_networks", {}).setdefault(team, {})
    network[region] = min(5, network.get(region, 0) + 1)


def scout(dynasty, year, team, recruit, level, scouting_error=3):
    from engine.recruiting import scout_recruit
    if level not in ("basic", "full"):
        raise ValueError("Invalid scouting level.")
    if is_international(recruit) and not market_access(dynasty, year, team, recruit.region):
        raise ValueError("Open this recruiting territory first.")
    plan = plan_for(dynasty, year, team, create=True)
    current = plan["reports"].get(recruit.recruit_id)
    if current and (current["level"] == "full" or current["level"] == level):
        return current
    cost = 1 if level == "basic" else (2 if current else 3)
    if plan["scouting_spent"] + cost > SCOUT_POINTS:
        raise ValueError("Not enough scouting points.")
    r = deepcopy(recruit)
    r.scout_level, r.scouted_attrs = "none", {}
    rng = random.Random(f"{getattr(dynasty, 'dynasty_name', '')}:{year}:{team}:{r.recruit_id}:{level}")
    report = scout_recruit(r, level=level, rng=rng, scouting_error=scouting_error)
    plan["reports"][r.recruit_id] = {"level": level, "report": report}
    plan["scouting_spent"] += cost
    return plan["reports"][r.recruit_id]


def reserved(plan):
    return sum(int(v["nil"]) + aid_cost(v["aid"]) for v in plan["offers"].values())


def program_budget(dynasty, team):
    p = (getattr(dynasty, "_nil_programs", None) or {}).get(team)
    if p is None:
        raise ValueError("This program has no current recruiting allocation.")
    return max(0, int(p.recruiting_pool)), max(0, int(p.annual_budget))


def set_offer(dynasty, year, team, recruit, fraction, nil, vacancies):
    from engine.nil_economy import PLAYER_CAP
    if vacancies <= 0:
        raise ValueError("This program has no open roster places.")
    if recruit.signed or recruit.committed_to:
        raise ValueError("This player is already committed.")
    if is_international(recruit) and not market_access(dynasty, year, team, recruit.region):
        raise ValueError("Open this recruiting territory first.")
    aid = aid_cost(fraction)
    budget, annual = program_budget(dynasty, team)
    if not math.isfinite(nil) or nil < 0 or nil != int(nil):
        raise ValueError("NIL must be a nonnegative whole amount.")
    if nil > int(PLAYER_CAP * annual):
        raise ValueError("NIL exceeds the program's per-player limit.")
    plan = plan_for(dynasty, year, team, create=True)
    old = plan["offers"].get(recruit.recruit_id)
    old_cost = (old["nil"] + aid_cost(old["aid"])) if old else 0
    if reserved(plan) - old_cost + aid + nil > budget:
        raise ValueError("This offer exceeds unreserved recruiting funds.")
    if not old and len(plan["offers"]) >= max(15, vacancies * 2):
        raise ValueError("This board has reached its offer limit.")
    plan["offers"][recruit.recruit_id] = {"aid": fraction, "nil": int(nil)}
    return plan["offers"][recruit.recruit_id]


def withdraw(dynasty, year, team, recruit_id):
    plan_for(dynasty, year, team, create=True)["offers"].pop(recruit_id, None)


def _automatic_aid(recruit, remaining):
    if not is_international(recruit):
        return 0.
    wanted = 1. if recruit.stars >= 4 else .5 if recruit.stars == 3 else .25
    return max(f for f in AID_FRACTIONS if f <= wanted and aid_cost(f) <= remaining)


def merge_funding(dynasty, year, pool, boards, cash, budgets):
    """Overlay commissioner offers on the CPU boards, then reserve real funds.

    Auto-fill remains on unless explicitly disabled. The board/offer links
    are rebuilt before the existing phased solver sees the market.
    """
    from engine.nil_economy import PLAYER_CAP
    by_id = {r.recruit_id: r for r in pool}
    result_cash, aid = {}, {}
    for team, board in boards.items():
        plan = plan_for(dynasty, year, team)
        budget = max(0, int(budgets.get(team, 0)))
        try:
            _, annual = program_budget(dynasty, team)
        except ValueError:
            annual = budget
        limit = max(0, int(PLAYER_CAP * annual))
        manual = {rid: v for rid, v in plan["offers"].items()
                  if rid in by_id and not by_id[rid].signed and not by_id[rid].committed_to}
        if board.scholarships_available <= 0:
            manual = {}
        manual_cost = sum(v["nil"] + aid_cost(v["aid"]) for v in manual.values())
        if manual_cost > budget or any(v["nil"] > limit for v in manual.values()):
            raise ValueError(f"{team}: recruiting allocation changed; revise the offers.")
        previous = list(board.offered)
        # Remove only this school's links. Other schools can bid for the same player.
        for rid in previous:
            r = by_id.get(rid)
            if r and team in r.offers:
                r.offers.remove(team)
        board.offered = []
        board.max_offers = max(board.max_offers, len(manual), board.scholarships_available * 2)
        result_cash[team], aid[team] = {}, {}
        for rid, v in manual.items():
            if board.offer(by_id[rid]):
                result_cash[team][rid] = int(v["nil"])
                aid[team][rid] = float(v["aid"])
        remaining = budget - manual_cost
        # A staff keeps its ordinary recruiting board and competes for any
        # remaining targets with the money left after the manual offers.
        if not plan.get("auto_fill", True) or board.scholarships_available <= 0:
            continue
        old_cash = cash.get(team, {})
        for rid in previous:
            r = by_id.get(rid)
            if rid in manual or r is None or r.signed or r.committed_to:
                continue
            if not board.offer(r):
                continue
            frac = _automatic_aid(r, remaining)
            a = aid_cost(frac)
            amount = min(remaining - a, limit, max(0, int(old_cash.get(rid, 0))))
            remaining -= a + amount
            result_cash[team][rid] = amount
            if frac:
                aid[team][rid] = frac
    return result_cash, aid


def decision_offers(cash, aid):
    """Education and NIL contribute to affordability, while accounting stays separate."""
    return {team: {rid: cash.get(team, {}).get(rid, 0) + aid_cost(aid.get(team, {}).get(rid, 0.))
                   for rid in set(cash.get(team, {})) | set(aid.get(team, {}))}
            for team in set(cash) | set(aid)}
