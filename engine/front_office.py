"""The front office: a general manager and a strength and conditioning coach
for every program.

People only. The money they handle lives in engine/nil_economy.py.

The general manager sits beside the head coach and the staff. The GM runs
every NIL and portal dollar: the budget, what each player is paid, and
whether a player's demand is met. The head coach decides who the program
wants; the GM decides what gets funded. The GM works on their own: the
user has no say over a GM's decisions. The only lever is firing the GM,
which an AI head coach does on their own and the user can do with the Fire
GM button.

The strength and conditioning coach is a staff seat that never calls a
play. A good one builds speed and agility and strength and conditioning in
every player a little each offseason (engine/dev_stock.py, sc_player) and
lowers the injury rate and shortens recovery (engine/injuries.py,
team_injury_mult and team_recovery_mult). A poor one
adds little or nothing. Neither ever makes a player worse.

Cards are plain dicts so live saves (pickles) and the database save carry
them without a class to version. Every draw comes from a stable stream
keyed on the dynasty seed, team, year and card id, so creating, firing or
replacing a front office never moves the season's main rng.
"""
from __future__ import annotations

import math
import random
from typing import Dict, List, Optional

from .coach_roles import stable_rng

VERSION = "vb-frontoffice-v1"

#: Modeled on a football club's director of football: judging ability and
#: potential, negotiating, working with young players, plus the money side
#: (budgeting, boosters) a college GM carries.
GM_RATINGS = ("judging_ability", "judging_potential", "negotiation", "youngsters",
              "budgeting", "boosters")
GM_RATING_LABEL = {
    "judging_ability": "Judging ability",
    "judging_potential": "Judging potential",
    "negotiation": "Negotiation",
    "youngsters": "Working with young players",
    "budgeting": "Budgeting",
    "boosters": "Booster relations",
}
GM_RATING_HELP = {
    "judging_ability": "How true the GM's price on a proven player is.",
    "judging_potential": "How true the GM's price on a young player is.",
    "negotiation": "How much less a new signing costs once agreed.",
    "youngsters": "How much of the money goes to keeping and landing young players.",
    "budgeting": "How close spending lands to the plan.",
    "boosters": "How much booster money arrives each year, and how fast it returns after a bad one.",
}
#: Modeled on a club's fitness coach and physio: fitness builds the body,
#: speed work builds movement, physio prevents injuries and speeds recovery.
SC_RATINGS = ("fitness", "speed", "physio")
SC_RATING_LABEL = {
    "fitness": "Fitness (strength and conditioning)",
    "speed": "Speed and agility work",
    "physio": "Physio (injury prevention and recovery)",
}

#: A GM persona shapes how the pay is spread across the roster. The
#: exponent is applied to a player's quality share (0 to 1).
PERSONAS = {
    "stars": {"label": "Pays for stars", "k": 5.5,
              "split": {"retention": 0.15, "portal": 0.15, "recruiting": 0.12}},
    "balanced": {"label": "Balanced", "k": 4.5,
                 "split": {"retention": 0.12, "portal": 0.12, "recruiting": 0.14}},
    "depth": {"label": "Spreads the money", "k": 3.2,
              "split": {"retention": 0.10, "portal": 0.10, "recruiting": 0.16}},
}

ATTR_MIN, ATTR_MAX = 25, 95


def unit(v) -> float:
    """A 25 to 95 rating as 0 to 1."""
    try:
        return max(0.0, min(1.0, (float(v) - ATTR_MIN) / (ATTR_MAX - ATTR_MIN)))
    except (TypeError, ValueError):
        return 0.5


def srng(*parts) -> random.Random:
    return stable_rng(VERSION + ":" + ":".join(str(p) for p in parts))


def _clamp(v, lo=ATTR_MIN, hi=ATTR_MAX) -> int:
    return int(max(lo, min(hi, round(v))))


def _name(rng: random.Random) -> dict:
    from .coaching import _FEMALE_FIRST, _MALE_FIRST, _NEUTRAL_FIRST, _SURNAMES
    roll = rng.random()
    if roll < 0.45:
        gender, first = "female", rng.choice(_FEMALE_FIRST)
    elif roll < 0.85:
        gender, first = "male", rng.choice(_MALE_FIRST)
    else:
        gender, first = "neutral", rng.choice(_NEUTRAL_FIRST)
    return {"first": first, "last": rng.choice(_SURNAMES), "gender": gender}


def _rating(rng, prestige: int, spread: float = 11.0) -> int:
    base = 42 + 0.25 * max(0, min(100, prestige))
    return _clamp(rng.gauss(base, spread))


# --- general managers ------------------------------------------------------------

def new_gm(key: str, prestige: int = 50, year: int = 2026) -> dict:
    """A newly generated general manager. `key` makes the draw stable."""
    rng = srng("gm", key)
    gm = {"kind": "gm", "id": "GM-" + "%08x" % rng.getrandbits(32)}
    gm.update(_name(rng))
    gm["age"] = rng.randint(31, 58)
    for r in GM_RATINGS:
        gm[r] = _rating(rng, prestige)
    gm["ambition"] = round(rng.betavariate(2.0, 2.0), 3)   # hidden
    gm["persona"] = rng.choices(("stars", "balanced", "depth"), weights=(3, 5, 3))[0]
    gm["background"] = rng.choice((
        "former collective director", "former recruiting coordinator",
        "former athletic department fundraiser", "former agent",
        "former director of player personnel", "former team operations director",
    ))
    gm.update({"team": None, "since": year, "contract": rng.randint(2, 4),
               "reputation": round(40 + 0.2 * prestige + rng.uniform(-6, 6), 1),
               "seasons": 0, "wins": 0, "losses": 0, "fired": 0,
               "overspend_years": [], "history": [], "last_year": None})
    return gm


def gm_overall(gm: dict) -> int:
    return int(round(sum(gm.get(r, 50) for r in GM_RATINGS) / len(GM_RATINGS)))


def gm_name(gm: Optional[dict]) -> str:
    if not gm:
        return ""
    return f"{gm.get('first', '')} {gm.get('last', '')}".strip()


def gm_persona(gm: dict) -> dict:
    return PERSONAS.get(gm.get("persona"), PERSONAS["balanced"])


def gm_view(gm: Optional[dict], year: Optional[int] = None) -> Optional[dict]:
    """What a page shows for a general manager."""
    if not gm:
        return None
    hist = gm.get("history") or []
    return {
        "id": gm["id"], "name": gm_name(gm), "gender": gm.get("gender"),
        "age": gm.get("age"), "overall": gm_overall(gm),
        "ratings": [{"key": r, "label": GM_RATING_LABEL[r], "value": gm.get(r, 50),
                     "help": GM_RATING_HELP[r]} for r in GM_RATINGS],
        "persona": gm_persona(gm)["label"], "background": gm.get("background", ""),
        "team": gm.get("team"), "since": gm.get("since"),
        "years": (max(0, (year or gm.get("since", 0)) - gm.get("since", 0)) + 1) if gm.get("team") else 0,
        "contract": gm.get("contract"), "reputation": round(gm.get("reputation", 50)),
        "seasons": gm.get("seasons", 0), "wins": gm.get("wins", 0), "losses": gm.get("losses", 0),
        "fired": gm.get("fired", 0), "history": list(reversed(hist)),
    }


def record_gm_season(gm: dict, team: str, year: int, wins: int, losses: int,
                     expected: float, overspend: float) -> None:
    """One season in the books for a GM: record, reputation, a year older."""
    if gm.get("last_year") is not None and gm["last_year"] >= year:
        return
    gm["last_year"] = year
    gm["seasons"] = gm.get("seasons", 0) + 1
    gm["wins"] = gm.get("wins", 0) + wins
    gm["losses"] = gm.get("losses", 0) + losses
    wp = wins / max(1, wins + losses)
    target = 50 + 45 * (wp - expected) + 20 * (wp - 0.5) - 60 * max(0.0, overspend)
    gm["reputation"] = round(max(0.0, min(100.0, 0.8 * gm.get("reputation", 50) + 0.2 * target)), 1)
    if overspend > 0.03:
        gm.setdefault("overspend_years", []).append(year)
    gm["age"] = gm.get("age", 45) + 1
    gm["contract"] = max(0, gm.get("contract", 1) - 1)
    # A GM learns the job slowly; past 62 the edge fades.
    rng = srng("gm-grow", gm["id"], year)
    for r in GM_RATINGS:
        step = 1 if rng.random() < (0.30 if gm["age"] < 50 else 0.15) else 0
        if gm["age"] >= 62 and rng.random() < 0.3:
            step -= 1
        gm[r] = _clamp(gm.get(r, 50) + step)


def open_stint(gm: dict, team: str, year: int, how: str) -> None:
    gm["team"] = team
    gm["since"] = year
    gm["contract"] = srng("gm-contract", gm["id"], team, year).randint(2, 5)
    gm.setdefault("history", []).append({"team": team, "from": year, "to": None,
                                          "wins": 0, "losses": 0, "how": how, "left": None})


def close_stint(gm: dict, year: int, why: str) -> None:
    hist = gm.setdefault("history", [])
    if hist and hist[-1].get("to") is None:
        hist[-1]["to"] = year
        hist[-1]["left"] = why
    gm["team"] = None


def stint_add(gm: dict, wins: int, losses: int) -> None:
    hist = gm.get("history") or []
    if hist and hist[-1].get("to") is None:
        hist[-1]["wins"] = hist[-1].get("wins", 0) + wins
        hist[-1]["losses"] = hist[-1].get("losses", 0) + losses


def retirement_chance(age: int) -> float:
    if age < 62:
        return 0.0
    if age >= 78:
        return 1.0
    return min(0.6, 0.04 * (age - 61))


def retires(card: dict, year: int) -> bool:
    return srng("retire", card["id"], year).random() < retirement_chance(card.get("age", 45))


def fire_reasons(gm: dict, team: str, year: int, *, wins: int, losses: int,
                 expected: float, overspend: float, budget_drop: float,
                 new_head_coach: bool, prev_shortfall: Optional[float]) -> Optional[str]:
    """Does an AI head coach fire this GM this offseason? Returns the reason
    in plain words, or None. A stable draw per team and year decides."""
    tenure = year - gm.get("since", year)
    wp = wins / max(1, wins + losses)
    shortfall = expected - wp
    rng = srng("fire", team, gm["id"], year)
    roll = rng.random()
    recent_over = [y for y in gm.get("overspend_years", []) if y >= year - 3]
    if overspend > 0.08 and roll < 0.55:
        return "overspent the budget"
    if overspend > 0.03 and len(recent_over) >= 2 and roll < 0.60:
        return "kept overspending"
    if (tenure >= 2 and shortfall > 0.18 and prev_shortfall is not None
            and prev_shortfall > 0.12 and roll < 0.40):
        return "losing seasons"
    if budget_drop > 0.30 and shortfall > 0.10 and tenure >= 1 and roll < 0.25:
        return "boosters stopped giving"
    if new_head_coach and roll < 0.08:
        return "the new head coach wanted their own GM"
    return None


def gm_team_score(gm: dict, prestige: int, rng: random.Random) -> float:
    """How a program ranks a GM candidate."""
    return gm_overall(gm) + 0.35 * gm.get("reputation", 50) - 3 * gm.get("fired", 0) + rng.uniform(-4, 4)


def gm_job_score(gm: dict, prestige: int, budget: float, rng: random.Random) -> float:
    """How a GM ranks a job: ambitious GMs care more about the program."""
    amb = gm.get("ambition", 0.5)
    return (0.4 + amb) * prestige + 6 * math.log10(max(1.0, budget)) + rng.uniform(-6, 6)


# --- strength and conditioning ---------------------------------------------------

def new_sc(key: str, prestige: int = 50, year: int = 2026) -> dict:
    rng = srng("sc", key)
    sc = {"kind": "sc", "id": "SC-" + "%08x" % rng.getrandbits(32)}
    sc.update(_name(rng))
    sc["age"] = rng.randint(28, 60)
    # Wider spread than coaches: some programs have a poor one.
    for r in SC_RATINGS:
        sc[r] = _rating(rng, prestige, spread=15.0)
    sc.update({"team": None, "since": year, "contract": rng.randint(2, 4),
               "seasons": 0, "history": [], "last_year": None})
    return sc


def sc_overall(sc: dict) -> int:
    return int(round(sum(sc.get(r, 50) for r in SC_RATINGS) / len(SC_RATINGS)))


def sc_name(sc: Optional[dict]) -> str:
    return gm_name(sc)


def sc_years(sc: Optional[dict], year: int) -> int:
    """Full seasons this coach has had with the program before `year`."""
    if not sc:
        return 0
    return max(0, int(year) - int(sc.get("since", year)))


def sc_tenure_factor(sc: Optional[dict], year: int) -> float:
    """A program's strength work builds over seasons with the same coach."""
    return min(1.0, 0.55 + 0.15 * sc_years(sc, year))


#: Best case: an elite, settled S&C coach cuts injuries by this share.
SC_INJURY_CUT = 0.18


def sc_injury_mult(sc: Optional[dict], year: int) -> float:
    """Injury rate multiplier for the program, 0.82 to 1.0. Never above 1."""
    if not sc:
        return 1.0
    d = unit(sc.get("physio", 50)) ** 1.3
    cut = SC_INJURY_CUT * d * (0.7 + 0.3 * sc_tenure_factor(sc, year))
    return round(max(1.0 - SC_INJURY_CUT, min(1.0, 1.0 - cut)), 4)


#: Best case: an elite physio returns players this share sooner.
SC_RECOVERY_CUT = 0.20


def sc_recovery_mult(sc: Optional[dict]) -> float:
    """Injury recovery time multiplier, 0.80 to 1.0. Never above 1."""
    if not sc:
        return 1.0
    d = unit(sc.get("physio", 50)) ** 1.3
    return round(max(1.0 - SC_RECOVERY_CUT, 1.0 - SC_RECOVERY_CUT * d), 4)


def sc_view(sc: Optional[dict], year: Optional[int] = None) -> Optional[dict]:
    if not sc:
        return None
    y = year or sc.get("since", 0)
    return {"id": sc["id"], "name": sc_name(sc), "gender": sc.get("gender"), "age": sc.get("age"),
            "overall": sc_overall(sc), "team": sc.get("team"), "since": sc.get("since"),
            "ratings": [{"key": r, "label": SC_RATING_LABEL[r], "value": sc.get(r, 50)} for r in SC_RATINGS],
            "injury_cut_pct": round((1 - sc_injury_mult(sc, y)) * 100, 1),
            "recovery_cut_pct": round((1 - sc_recovery_mult(sc)) * 100, 1),
            "tenure_pct": round(sc_tenure_factor(sc, y) * 100),
            "history": list(reversed(sc.get("history") or []))}


def record_sc_season(sc: dict, year: int) -> None:
    if sc.get("last_year") is not None and sc["last_year"] >= year:
        return
    sc["last_year"] = year
    sc["seasons"] = sc.get("seasons", 0) + 1
    sc["age"] = sc.get("age", 45) + 1
    sc["contract"] = max(0, sc.get("contract", 1) - 1)
    rng = srng("sc-grow", sc["id"], year)
    for r in SC_RATINGS:
        if sc["age"] < 52 and rng.random() < 0.25:
            sc[r] = _clamp(sc.get(r, 50) + 1)
