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

She is also, in effect, the line coach. Her line play rating sets how much
the offensive and defensive linemen improve at pass block, run block, run
stop and the two pass rush ratings each offseason (engine/dev_stock.py,
the line pass in sc_player). Her career record (seasons, programs, what
her lines gained, injuries) builds a reputation, and a good one gets her
hired by a bigger program or into a coaching job (engine/sc_careers.py).

General managers and coaches are separate careers. A general manager is
only ever a general manager. No coach and no S&C coach ever becomes one,
and no general manager is ever a candidate for a coaching or S&C seat.
Every card carries its `kind` ("gm" or "sc") and the markets check it.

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
#: Line play is her teaching of the linemen: blocking, run stop, pass rush.
SC_BASE_RATINGS = ("fitness", "speed", "physio")
SC_RATINGS = SC_BASE_RATINGS + ("line_play", "replay")
SC_RATING_LABEL = {
    "fitness": "Fitness (strength and conditioning)",
    "speed": "Speed and agility work",
    "physio": "Physio (injury prevention and recovery)",
    "line_play": "Line play teaching (blocking, run stop, pass rush)",
    "replay": "Replay judgment (when to challenge a call)",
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
    for r in SC_BASE_RATINGS:
        sc[r] = _rating(rng, prestige, spread=15.0)
    sc.update({"team": None, "since": year, "contract": rng.randint(2, 4),
               "seasons": 0, "history": [], "last_year": None})
    sc_line_play(sc)
    sc_replay(sc)
    return sc


def is_gm(card) -> bool:
    """A general manager card. GM markets take nothing else."""
    return isinstance(card, dict) and card.get("kind", "gm") == "gm" and str(card.get("id", "")).startswith("GM-")


def is_sc(card) -> bool:
    """A strength and conditioning card. S&C markets and the coaching
    carousel's S&C candidates take nothing else."""
    return isinstance(card, dict) and card.get("kind", "sc") == "sc" and str(card.get("id", "")).startswith("SC-")


#: Line play teaching leans on fitness (a strong room builds strong lines)
#: with a personal draw of its own, so a fine fitness coach can still be an
#: ordinary teacher of technique and the other way round.
SC_LINE_FITNESS_W = 0.55
SC_LINE_DRAW = (52.0, 16.0)      # mean and spread of the personal draw


def sc_line_play(sc: Optional[dict]) -> int:
    """Her line play teaching rating, 25 to 95. A coach from before the
    rating existed gets hers here, drawn once from her id and stored, so
    the same coach always has the same number."""
    if not sc:
        return 50
    v = sc.get("line_play")
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return int(v)
    rng = srng("sc-line", sc.get("id", "sc"))
    v = _clamp(SC_LINE_FITNESS_W * float(sc.get("fitness", 50))
               + (1 - SC_LINE_FITNESS_W) * rng.gauss(*SC_LINE_DRAW))
    sc["line_play"] = v
    return v


#: Replay judgment is her own eye for video: watching the sideline replay and
#: telling the head coach whether a flag or a spot will be overturned. It has
#: nothing to do with fitness, so it is a personal draw of its own.
SC_REPLAY_DRAW = (55.0, 15.0)


def sc_replay(sc: Optional[dict]) -> int:
    """Her replay judgment rating, 25 to 95. A coach from before the rating
    existed gets hers here, drawn once from her id and stored."""
    if not sc:
        return 50
    v = sc.get("replay")
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return int(v)
    rng = srng("sc-replay", sc.get("id", "sc"))
    v = _clamp(rng.gauss(*SC_REPLAY_DRAW))
    sc["replay"] = v
    return v


def sc_overall(sc: dict) -> int:
    sc_line_play(sc)
    sc_replay(sc)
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


# --- her career record -------------------------------------------------------

LINE_LABEL = {"pass_block": "pass block", "run_block": "run block", "run_stop": "run stop",
              "pass_rush_strength": "pass rush strength",
              "pass_rush_technique": "pass rush technique"}
SC_LINES_KEEP = 12               # offseasons of line results kept on her card

# Reputation, 0 to 100, from what she is and what her lines did.
SC_REP_RATING_W = 0.60           # weight on her ratings (line play counts double)
SC_REP_LINE_W = 8.0              # points for each line point a lineman she taught, last three years
SC_REP_LINE_MAX = 3.5            # most line points a lineman that count
SC_REP_SEASON_W = 1.5            # points for each season worked
SC_REP_SEASON_MAX = 6
SC_REP_INJURY_W = 4.0            # most points for fewer (or more) injuries than the league


def record_sc_lines(sc: Optional[dict], year: int, team: str, summary: Optional[dict],
                    injuries: Optional[int] = None, league_injuries: Optional[float] = None) -> None:
    """Book one offseason of her line work on her card. `summary` comes
    from dev_stock.develop_team (report.sc_lines)."""
    if not sc or not summary:
        return
    rows = sc.setdefault("lines", [])
    if any(r.get("year") == year and r.get("team") == team for r in rows):
        return
    row = {"year": int(year), "team": team,
           "ol": summary.get("ol") or {}, "dl": summary.get("dl") or {},
           "ol_n": summary.get("ol_n", 0), "dl_n": summary.get("dl_n", 0),
           "per_lineman": summary.get("per_lineman", 0.0)}
    if injuries is not None and league_injuries:
        row["injuries"] = int(injuries)
        row["league_injuries"] = round(float(league_injuries), 2)
    rows.append(row)
    del rows[:-SC_LINES_KEEP]


def sc_line_results(sc: Optional[dict], last: int = 3) -> float:
    """Line points a lineman she taught, mean of her last offseasons."""
    rows = [r for r in ((sc or {}).get("lines") or []) if r.get("ol_n", 0) + r.get("dl_n", 0) > 0]
    rows = rows[-last:]
    if not rows:
        return 0.0
    return sum(float(r.get("per_lineman", 0.0)) for r in rows) / len(rows)


def sc_injury_edge(sc: Optional[dict], last: int = 3) -> float:
    """-1 to 1: how far below (good) or above the league her programs' injuries ran."""
    rows = [r for r in ((sc or {}).get("lines") or []) if r.get("league_injuries")]
    rows = rows[-last:]
    if not rows:
        return 0.0
    edge = sum((r["league_injuries"] - r["injuries"]) / r["league_injuries"] for r in rows) / len(rows)
    return max(-1.0, min(1.0, edge))


def sc_reputation(sc: Optional[dict]) -> float:
    """Her name in the profession, 0 to 100. Read by the S&C market and the
    coaching carousel (engine/sc_careers.py). Nothing here is random."""
    if not sc:
        return 0.0
    q = (2 * sc_line_play(sc) + sum(sc.get(r, 50) for r in SC_BASE_RATINGS)) / 5.0
    rep = (SC_REP_RATING_W * q
           + SC_REP_LINE_W * min(SC_REP_LINE_MAX, sc_line_results(sc))
           + SC_REP_SEASON_W * min(SC_REP_SEASON_MAX, sc.get("seasons", 0))
           + SC_REP_INJURY_W * sc_injury_edge(sc))
    return round(max(0.0, min(100.0, rep)), 1)


# --- her pay (the coaches' salary and contract model) -------------------------
#
# She is paid exactly as a line position coach is (engine/coaching.py,
# salary_from_record, and engine/position_staff.py, salary_cap): the same
# base from her visible ratings, the same record multiplier once she has
# three seasons, the same reputation term, the position coach's share for
# her seasons in the job, the same noise, and the same cap by the program's
# prestige. Her record is her lines and her injuries, read as a share from
# 0 to 1 the way a coach's win percentage is read. Contracts run 2 to 4
# years, the buyout is half the salary times the years, and a renewal is
# priced afresh (the assistants' raise). Pay comes from the program's
# coaching payroll, the same place coach salaries do, never from the NIL
# budget.

SC_PAY_LINE_MID = 2.0     # line points a lineman that reads as a .500 record
SC_PAY_LINE_W = 0.12      # record share for each line point above or below that
SC_PAY_INJURY_W = 0.25    # record share for her injury edge (minus 1 to 1)
SC_CONTRACT_YEARS = (2, 4)
SC_BUYOUT_SHARE = 0.5


def sc_record_share(sc: Optional[dict]) -> float:
    """Her record for pay, 0 to 1: her lines' gains and her injuries
    against the league over her last three offseasons."""
    v = (0.5 + SC_PAY_LINE_W * (sc_line_results(sc) - SC_PAY_LINE_MID)
         + SC_PAY_INJURY_W * sc_injury_edge(sc))
    return round(max(0.0, min(1.0, v)), 4)


def sc_salary(sc: dict, prestige: float, *salt) -> int:
    """Her market salary at a program of this prestige. The same coach at
    the same program in the same year always asks the same amount."""
    from .coaching import position_salary_mult, salary_from_record
    from .position_staff import salary_cap
    seasons = int(sc.get("seasons", 0))
    pay = salary_from_record(sc_overall(sc), seasons, sc_record_share(sc), 0,
                             sc_reputation(sc), position_salary_mult(seasons),
                             srng("sc-pay", sc.get("id"), *salt))
    return int(min(salary_cap(int(prestige)), pay))


def sign_sc(sc: dict, team: str, prestige: float, year: int, years: Optional[int] = None) -> dict:
    """A new contract (a hire or a renewal) at her current price."""
    salary = sc_salary(sc, prestige, team, year)
    if years is None:
        years = srng("sc-contract", sc.get("id"), team, year).randint(*SC_CONTRACT_YEARS)
    sc.update({"salary": salary, "contract": int(years), "contract_years": int(years),
               "buyout": int(salary * years * SC_BUYOUT_SHARE), "signed": int(year)})
    return sc


def ensure_sc_pay(sc: Optional[dict], team: str, prestige: float, year: int) -> Optional[dict]:
    """An S&C coach from before pay existed gets her contract here, priced
    as of when she was hired and the same every time. The years left on
    her card stay as they are."""
    if not sc or isinstance(sc.get("salary"), int):
        return sc
    since = int(sc.get("since", year) or year)
    left = int(sc.get("contract", 2))
    total = max(left, srng("sc-contract", sc.get("id"), team, since).randint(*SC_CONTRACT_YEARS))
    salary = sc_salary(sc, prestige, team, since)
    sc.update({"salary": salary, "contract_years": total,
               "buyout": int(salary * total * SC_BUYOUT_SHARE), "signed": since})
    return sc


#: An AI program fires its S&C coach the way it fires a coordinator: a poor
#: result over two offseasons, then a one in four draw.
SC_FIRE_TENURE = 2           # offseasons at the program before she can be fired
SC_FIRE_LINE_SHARE = 0.5     # her lines gained under half the league's, two years running
SC_FIRE_INJURY_OVER = 0.15   # her program's injuries ran 15 percent over the league, two years running
SC_FIRE_CHANCE = 0.25        # the coordinators' firing chance


def sc_fire_reasons(sc: dict, team: str, year: int, league_line: Optional[float]) -> Optional[str]:
    """Does an AI program fire its S&C coach this offseason? Returns the
    reason in plain words, or None. `league_line` is the league mean of
    line points a lineman last offseason. A stable draw decides."""
    if year - int(sc.get("since", year)) < SC_FIRE_TENURE:
        return None
    rows = [r for r in (sc.get("lines") or []) if r.get("team") == team][-2:]
    if len(rows) < 2:
        return None
    roll = srng("sc-fire", team, sc.get("id"), year).random()
    if roll >= SC_FIRE_CHANCE:
        return None
    if league_line and all(r.get("ol_n", 0) + r.get("dl_n", 0) > 0
                           and float(r.get("per_lineman", 0.0)) < SC_FIRE_LINE_SHARE * league_line
                           for r in rows):
        return "her lines did not improve"
    if all(r.get("league_injuries") and r.get("injuries") is not None
           and r["injuries"] > (1 + SC_FIRE_INJURY_OVER) * r["league_injuries"] for r in rows):
        return "injuries ran above the league"
    return None


def sc_buyout_owed(sc: Optional[dict]) -> int:
    """What firing her costs now: half her salary for each year left."""
    if not sc:
        return 0
    return int(int(sc.get("salary", 0) or 0) * max(0, int(sc.get("contract", 0))) * SC_BUYOUT_SHARE)


def sc_line_sentence(row: Optional[dict]) -> str:
    """One plain sentence for a year of her line work, for the staff views."""
    if not row:
        return ""
    best = []
    for side in ("ol", "dl"):
        vals = {a: v for a, v in (row.get(side) or {}).items() if v > 0}
        if vals:
            a = max(sorted(vals), key=lambda k: vals[k])
            best.append(f"{LINE_LABEL.get(a, a)} up {vals[a]:.1f}")
    if not best:
        return "Lines: no gain from her work last offseason"
    return "Lines: " + " and ".join(best) + " a player last offseason"


def sc_view(sc: Optional[dict], year: Optional[int] = None) -> Optional[dict]:
    if not sc:
        return None
    y = year or sc.get("since", 0)
    sc_line_play(sc)
    sc_replay(sc)
    rows = []
    for r in reversed(sc.get("lines") or []):
        rows.append({"year": r.get("year"), "team": r.get("team"),
                     "ol": [{"label": LINE_LABEL.get(a, a), "value": v}
                            for a, v in sorted((r.get("ol") or {}).items())],
                     "dl": [{"label": LINE_LABEL.get(a, a), "value": v}
                            for a, v in sorted((r.get("dl") or {}).items())],
                     "per_lineman": r.get("per_lineman", 0.0),
                     "injuries": r.get("injuries"), "league_injuries": r.get("league_injuries"),
                     "sentence": sc_line_sentence(r)})
    return {"id": sc["id"], "name": sc_name(sc), "gender": sc.get("gender"), "age": sc.get("age"),
            "overall": sc_overall(sc), "team": sc.get("team"), "since": sc.get("since"),
            "ratings": [{"key": r, "label": SC_RATING_LABEL[r], "value": sc.get(r, 50)} for r in SC_RATINGS],
            "injury_cut_pct": round((1 - sc_injury_mult(sc, y)) * 100, 1),
            "recovery_cut_pct": round((1 - sc_recovery_mult(sc)) * 100, 1),
            "tenure_pct": round(sc_tenure_factor(sc, y) * 100),
            "seasons": sc.get("seasons", 0), "reputation": round(sc_reputation(sc)),
            "line_sentence": rows[0]["sentence"] if rows else "",
            "lines": rows,
            "salary": sc.get("salary"), "contract": sc.get("contract"),
            "contract_years": sc.get("contract_years"), "buyout": sc_buyout_owed(sc),
            "fired": sc.get("fired", 0),
            "line_points": round(sc_line_results(sc), 2),
            "injury_edge_pct": round(100 * sc_injury_edge(sc)),
            "history": list(reversed(sc.get("history") or []))}


def record_sc_season(sc: dict, year: int) -> None:
    if sc.get("last_year") is not None and sc["last_year"] >= year:
        return
    sc["last_year"] = year
    sc["seasons"] = sc.get("seasons", 0) + 1
    sc["age"] = sc.get("age", 45) + 1
    sc["contract"] = max(0, sc.get("contract", 1) - 1)
    sc_line_play(sc)
    sc_replay(sc)
    rng = srng("sc-grow", sc["id"], year)
    for r in SC_RATINGS:
        if sc["age"] < 52 and rng.random() < 0.25:
            sc[r] = _clamp(sc.get(r, 50) + 1)
