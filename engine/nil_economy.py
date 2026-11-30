"""The NIL economy: program budgets, what every player is paid, and the
transfer whisperer.

Money is an abstract amount called bucks, written with the Astral sign
(₳). Program budgets run from ₳50,000 to ₳20,000,000 a year, set by
prestige, the home market, last season's results and the boosters the
general manager brings in.

Money never reaches the field. Nothing here writes a rating, chemistry or
anything the game sim reads. It moves players: a player who thinks the
portal market would pay her more than her program does may enter the
portal, and the only way to keep her is the GM meeting her demand.

How a year runs
---------------
* When a season starts (`ensure`) every program has a GM, an S&C coach and
  a budget, and its GM sets the pay sheet for the season: commitments made
  in the offseason first (players kept with a raise, transfers and recruits
  at the amount they signed for), then the rest of the payroll spread over
  the roster by quality. Stars make a lot, the end of the bench almost
  nothing.
* After the season (`offseason_open`) the GMs' seasons are booked, AI head
  coaches fire GMs whose results or spending were bad, the GM market fills
  the empty seats, next year's budgets are set, and the whisperer runs: each
  player compares her pay to what the market pays players like her. Those
  who want more ask the GM; the GM meets the demand or the player enters the
  portal (through populate_portal) asking that amount.
* In the portal and on signing day the GM prices every offer
  (`portal_pricer`, `gm_recruit_offers`); signings are booked as
  commitments for next year's pay sheet (`record_portal`, `record_signings`).

Everything draws from stable streams keyed on the dynasty, team, player
and year, so none of it moves the season's main rng.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from . import front_office as fo

VERSION = "vb-nil-v1"
BUCK = "₳"   # ₳, the Astral sign

BUDGET_MIN = 50_000
BUDGET_MAX = 20_000_000
MARKET_SCORE = {"small": 0.0, "medium": 0.4, "large": 0.7, "mega": 1.0}
MARKET_LABEL = {"small": "Small", "medium": "Medium", "large": "Large", "mega": "Major"}

#: Budget score weights (0 to 1 each). The score maps to a budget on a log
#: scale between BUDGET_MIN and BUDGET_MAX.
W_PRESTIGE, W_MARKET, W_SUCCESS, W_BOOSTERS = 0.58, 0.14, 0.14, 0.08
IDENTITY = 0.06          # fixed per program per world: its money identity
SMOOTH = 0.5             # share of last year's budget kept (log scale)
OVERSPEND_CARRY = 0.10   # most of a budget an overspend can take off next year

PLAYER_CAP = 0.20        # no player takes more than this share of a budget
PAY_FLOOR_W = 0.003      # weight of the weakest player against a star's 1.0
SPEND_PLAN = 0.95        # a GM plans to spend this share of the budget

# Whisperer
CONTENT_RATIO = 1.35     # asking up to this times current pay: content
CONTENT_GAP = 2_500      # asking less than this over current pay: content
SEEK_BASE, SEEK_SLOPE, SEEK_CAP = 0.02, 0.07, 0.35
LOYALTY_DAMP = 0.8
GREED = (0.95, 1.20)
KEPT_RETENTION = 0.6     # portal retention bonus for a player the GM kept
GM_ACCEPT = 0.75        # a GM meets a demand up to 1/0.75 of what she thinks a player is worth

MARKET_BINS = 40
MARKET_PCT = 0.75        # the market a player sees: this percentile of pay


def fmt(amount, short: bool = False) -> str:
    """₳1,234,567, or ₳1.2M and ₳450K when short."""
    try:
        a = float(amount or 0)
    except (TypeError, ValueError):
        a = 0.0
    if short:
        if a >= 1_000_000:
            return f"{BUCK}{a / 1_000_000:.1f}M"
        if a >= 10_000:
            return f"{BUCK}{a / 1000:.0f}K"
        if a >= 1000:
            return f"{BUCK}{a / 1000:.1f}K"
    return f"{BUCK}{int(round(a)):,}"


def _clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


# --- state ----------------------------------------------------------------------

def state(dynasty) -> dict:
    """The dynasty's NIL and front office state, created on first use. Old
    saves (database or pickle) simply have none yet."""
    st = getattr(dynasty, "nil_state", None)
    if not isinstance(st, dict) or not st:
        st = {"v": 1, "gms": {}, "scs": {}, "gm_pool": [], "identity": {},
              "books": {}, "pending": {}, "open": {}, "money_moves": {},
              "kept": {}, "events": {}, "user_fired": {}}
        try:
            dynasty.nil_state = st
        except Exception:
            pass
    for k, v in (("gms", {}), ("scs", {}), ("gm_pool", []), ("identity", {}), ("books", {}),
                 ("pending", {}), ("open", {}), ("money_moves", {}), ("kept", {}),
                 ("events", {}), ("user_fired", {})):
        st.setdefault(k, v)
    return st


def _seed(dynasty) -> str:
    return str(getattr(dynasty, "dynasty_name", "") or "viperball")


def _human(dynasty) -> str:
    return getattr(getattr(dynasty, "coach", None), "team_name", "") or ""


def book(dynasty, year) -> Dict[str, dict]:
    return state(dynasty)["books"].get(str(year), {})


def latest_year(dynasty) -> Optional[int]:
    years = [int(y) for y in state(dynasty)["books"]]
    return max(years) if years else None


def gm_for(dynasty, team: str) -> Optional[dict]:
    return state(dynasty)["gms"].get(team)


def sc_for(dynasty, team: str) -> Optional[dict]:
    return state(dynasty)["scs"].get(team)


def _event(st: dict, year: int, **kw) -> None:
    st["events"].setdefault(str(year), []).append(kw)


# --- home market (fixes the "always medium" market tier) ------------------------

_STATE_BY_SCHOOL: Optional[Dict[str, str]] = None


def _school_states() -> Dict[str, str]:
    global _STATE_BY_SCHOOL
    if _STATE_BY_SCHOOL is None:
        out = {}
        d = Path(__file__).resolve().parents[1] / "data" / "teams"
        for f in sorted(d.glob("*.json")):
            try:
                info = json.loads(f.read_text()).get("team_info", {})
            except (OSError, ValueError):
                continue
            if info.get("school_name") and info.get("state"):
                out[info["school_name"]] = info["state"]
        _STATE_BY_SCHOOL = out
    return _STATE_BY_SCHOOL


def home_state(team: str, dynasty=None, season=None) -> str:
    """A program's home state: the live season, then custom programs, then
    the team files."""
    if season is not None:
        t = (getattr(season, "teams", {}) or {}).get(team)
        if t is not None and getattr(t, "state", ""):
            return t.state
        s = (getattr(season, "team_states", {}) or {}).get(team)
        if s:
            return s
    for spec in (getattr(dynasty, "custom_programs", None) or []) if dynasty is not None else []:
        if isinstance(spec, dict) and spec.get("team_name") == team and spec.get("state"):
            return spec["state"]
    return _school_states().get(team, "")


def market_tier(team: str, dynasty=None, season=None) -> str:
    from .nil_system import estimate_market_tier
    st = home_state(team, dynasty, season)
    return estimate_market_tier(st) if st else "medium"


# --- budgets ----------------------------------------------------------------------

def identity(dynasty, team: str) -> float:
    st = state(dynasty)
    if team not in st["identity"]:
        st["identity"][team] = round(fo.srng("identity", _seed(dynasty), team).uniform(-IDENTITY, IDENTITY), 4)
    return st["identity"][team]


def season_success(dynasty, team: str, year: int) -> Optional[float]:
    """0 to 1 from a season's record and postseason, None if not played."""
    h = (getattr(dynasty, "team_histories", {}) or {}).get(team)
    rec = (getattr(h, "season_records", {}) or {}).get(year) if h is not None else None
    if not rec:
        return None
    w, l = rec.get("wins", 0), rec.get("losses", 0)
    wp = w / max(1, w + l)
    return _clamp(0.75 * wp + 0.15 * bool(rec.get("playoff")) + 0.10 * bool(rec.get("champion")))


def prestige_map(dynasty, season=None) -> Dict[str, float]:
    """Program prestige: the dynasty's, or a new dynasty's team ratings
    before its first season has set any."""
    out = {}
    for t, obj in (getattr(season, "teams", {}) or {}).items():
        if getattr(obj, "prestige", None) is not None:
            out[t] = obj.prestige
    out.update(getattr(dynasty, "team_prestige", {}) or {})
    return out


def prestige_rank(dynasty, team: str, season=None) -> float:
    """A program's prestige as its place in the league, 0 (lowest) to 1."""
    retired = set(getattr(dynasty, "retired_programs", []) or [])
    pm = prestige_map(dynasty, season)
    vals = sorted(v for t, v in pm.items() if t not in retired)
    if len(vals) < 2:
        return 0.5
    import bisect
    p = pm.get(team, 50)
    lo, hi = bisect.bisect_left(vals, p), bisect.bisect_right(vals, p)
    return (lo + 0.5 * (hi - lo)) / len(vals)


def target_budget(pn: float, market: str, success: float, boosters_u: float,
                  ident: float = 0.0) -> float:
    """`pn` is the program's prestige rank, 0 to 1."""
    pn = _clamp(pn)
    score = (W_PRESTIGE * pn + W_MARKET * MARKET_SCORE.get(market, 0.4) + W_SUCCESS * success
             + W_BOOSTERS * boosters_u * (0.5 + 0.5 * success) + ident)
    score = _clamp(score)
    return BUDGET_MIN * (BUDGET_MAX / BUDGET_MIN) ** score


def next_budget(dynasty, team: str, year: int, season=None) -> Tuple[int, str]:
    """The budget for season `year`, and the market tier."""
    prestige = prestige_map(dynasty, season).get(team, 50)
    market = market_tier(team, dynasty, season)
    succ = season_success(dynasty, team, year - 1)
    if succ is None:
        succ = 0.3 + 0.4 * _clamp((prestige - 10) / 85.0)
    gm = gm_for(dynasty, team) or {}
    target = target_budget(prestige_rank(dynasty, team, season), market, succ, fo.unit(gm.get("boosters", 50)), identity(dynasty, team))
    prev = book(dynasty, year - 1).get(team)
    if prev and prev.get("budget"):
        target = math.exp(SMOOTH * math.log(prev["budget"]) + (1 - SMOOTH) * math.log(target))
        over = max(0.0, prev.get("spent", 0) - prev["budget"])
        target -= min(OVERSPEND_CARRY * target, over)
    return int(round(_clamp(target, BUDGET_MIN, BUDGET_MAX), -3)), market


# --- quality and the pay sheet ------------------------------------------------------

def _pname(p) -> str:
    return getattr(p, "full_name", None) or getattr(p, "name", "") or ""


def pkey(p) -> str:
    """Pay sheet key within a team. Ids repeat across teams, so a sheet is
    always read per team."""
    return f"{getattr(p, 'player_id', '') or ''}|{_pname(p)}"


def quality_map(rosters: Dict[str, list]) -> Dict[int, float]:
    """Each player's quality, 0 to 1: the share of players at her position,
    league wide, she rates above. Keyed by object id."""
    by_pos: Dict[str, List[float]] = {}
    for players in rosters.values():
        for p in players:
            by_pos.setdefault(getattr(p, "position", ""), []).append(float(getattr(p, "overall", 0)))
    for v in by_pos.values():
        v.sort()
    import bisect
    out = {}
    for players in rosters.values():
        for p in players:
            vals = by_pos[getattr(p, "position", "")]
            o = float(getattr(p, "overall", 0))
            lo = bisect.bisect_left(vals, o)
            hi = bisect.bisect_right(vals, o)
            out[id(p)] = (lo + 0.5 * (hi - lo)) / max(1, len(vals))
    return out


def _spread(pool: float, weights: Dict[str, float], cap: float) -> Dict[str, float]:
    """Split `pool` by weight with no share over `cap` (water filling)."""
    out = {k: 0.0 for k in weights}
    free = dict(weights)
    left = pool
    for _ in range(8):
        tw = sum(free.values())
        if tw <= 0 or left <= 0:
            break
        over = {}
        for k, w in free.items():
            a = left * w / tw
            if out[k] + a > cap:
                over[k] = cap - out[k]
        if not over:
            for k, w in free.items():
                out[k] += left * w / tw
            left = 0
            break
        for k, a in over.items():
            out[k] += a
            left -= a
            del free[k]
    return out


def _round_pay(a: float) -> int:
    if a >= 100_000:
        return int(round(a, -3))
    if a >= 1_000:
        return int(round(a, -1))
    return int(round(a))


def build_sheet(team: str, players: list, q_of: Dict[int, float], budget: int, gm: dict,
                year: int, commitments: Dict[str, dict], seed: str) -> dict:
    """The GM's pay sheet for one season."""
    rng = fo.srng("sheet", seed, team, year)
    bu = fo.unit(gm.get("budgeting", 50))
    rate = _clamp(SPEND_PLAN + rng.gauss(0.0, 0.015 + 0.07 * (1 - bu)), 0.80, 1.12)
    payroll = budget * rate
    k = fo.gm_persona(gm)["k"]
    pay: Dict[str, dict] = {}
    committed = 0.0
    rest = {}
    by_key = {}
    for p in players:
        key = pkey(p)
        by_key[key] = p
        c = commitments.get(key)
        if c:
            pay[key] = {"amount": _round_pay(c["amount"]), "kind": c.get("kind", "kept")}
            committed += c["amount"]
        else:
            rest[key] = PAY_FLOOR_W + q_of.get(id(p), 0.5) ** k
    spread = _spread(max(0.0, payroll - committed), rest, PLAYER_CAP * budget)
    for key, a in spread.items():
        pay[key] = {"amount": _round_pay(a), "kind": "base"}
    for key, row in pay.items():
        p = by_key[key]
        row.update({"name": _pname(p), "pos": getattr(p, "position", ""),
                    "ovr": int(getattr(p, "overall", 0)), "year": getattr(p, "year", ""),
                    "q": round(q_of.get(id(p), 0.5), 3)})
    spent = sum(r["amount"] for r in pay.values())
    return {"budget": int(budget), "spent": int(spent), "pay": pay, "gm": gm.get("id"),
            "rate": round(rate, 4)}


# --- making sure every program is staffed and paid ---------------------------------

def _staff_up(dynasty, teams: Iterable[str], year: int) -> None:
    st = state(dynasty)
    seed = _seed(dynasty)
    prestige = getattr(dynasty, "team_prestige", {}) or {}
    for team in sorted(teams):
        if team not in st["gms"]:
            gm = fo.new_gm(f"{seed}:{team}:{year}:start", prestige.get(team, 50), year)
            fo.open_stint(gm, team, year, "hired")
            st["gms"][team] = gm
        if team not in st["scs"]:
            sc = fo.new_sc(f"{seed}:{team}:{year}:start", prestige.get(team, 50), year)
            # A program already has its S&C coach in place when the dynasty begins.
            sc["since"] = year - fo.srng("sc-tenure", seed, team).randint(0, 3)
            sc["team"] = team
            sc["history"] = [{"team": team, "from": sc["since"], "to": None}]
            st["scs"][team] = sc


def _hc_id(dynasty, team: str) -> Optional[str]:
    staff = (getattr(dynasty, "_coaching_staffs", {}) or {}).get(team) or {}
    hc = staff.get("head_coach")
    return getattr(hc, "coach_id", None) if hc is not None else None


def ensure(dynasty, rosters: Dict[str, list], year: Optional[int] = None, season=None) -> dict:
    """Every program in `rosters` has a GM, an S&C coach and a pay sheet for
    season `year`. Old saves get theirs here, drawn the same way each time.
    Returns the year's book."""
    year = int(year if year is not None else getattr(dynasty, "current_year", 2026))
    st = state(dynasty)
    teams = [t for t in rosters if t not in set(getattr(dynasty, "retired_programs", []) or [])]
    _staff_up(dynasty, teams, year)
    books = st["books"].setdefault(str(year), {})
    missing = [t for t in teams if t not in books]
    if not missing:
        return books
    q_of = quality_map({t: rosters[t] for t in teams})
    pending = st["pending"].get(str(year), {})
    seed = _seed(dynasty)
    prestige = prestige_map(dynasty, season)
    plans = st["open"].get(str(year), {}).get("plans", {})
    for team in sorted(missing):
        gm = st["gms"][team]
        plan = plans.get(team)
        if plan:
            budget, market = plan["budget"], plan["market"]
        else:
            budget, market = next_budget(dynasty, team, year, season)
        b = build_sheet(team, rosters[team], q_of, budget, gm, year, pending.get(team, {}), seed)
        b.update({"market": market, "prestige": prestige.get(team, 50),
                  "sc": st["scs"][team]["id"], "hc": _hc_id(dynasty, team),
                  "gm_name": fo.gm_name(gm)})
        books[team] = b
    _prune(st, year)
    try:
        dynasty.nil_history[year] = {t: summary_row(b) for t, b in books.items()}
    except Exception:
        pass
    return books


def _prune(st: dict, year: int, keep: int = 4) -> None:
    """Keep full pay sheets for recent seasons; older ones keep a summary."""
    for y in list(st["books"]):
        if int(y) < year - keep:
            for b in st["books"][y].values():
                if "pay" in b:
                    top = sorted(b["pay"].values(), key=lambda r: -r["amount"])[:3]
                    b["top"] = top
                    del b["pay"]
    for y in list(st["open"]):
        if int(y) < year - 1:
            del st["open"][y]
    for y in list(st["pending"]):
        if int(y) < year:
            del st["pending"][y]


def summary_row(b: dict) -> dict:
    pay = b.get("pay") or {}
    top = max(pay.values(), key=lambda r: r["amount"]) if pay else (b.get("top") or [None])[0]
    return {"budget": b.get("budget", 0), "spent": b.get("spent", 0), "gm": b.get("gm_name", ""),
            "market": b.get("market", ""), "players": len(pay),
            "top_player": (top or {}).get("name"), "top_amount": (top or {}).get("amount", 0)}


def rosters_from_season(season) -> Dict[str, list]:
    return {t: list(getattr(obj, "players", []) or []) for t, obj in (getattr(season, "teams", {}) or {}).items()}


def injury_mults(dynasty, teams: Iterable[str], year: int) -> Dict[str, float]:
    return {t: fo.sc_injury_mult(sc_for(dynasty, t), year) for t in teams if sc_for(dynasty, t)}


# --- the market a player sees --------------------------------------------------------

def market_curve(rosters: Dict[str, list], q_of: Dict[int, float], pay_book: Dict[str, dict]) -> List[float]:
    """For each quality band, the pay the market gives players in it (the
    MARKET_PCT percentile of league pay for that band and its neighbours)."""
    bins: List[List[float]] = [[] for _ in range(MARKET_BINS)]
    for team, players in rosters.items():
        sheet = (pay_book.get(team) or {}).get("pay") or {}
        for p in players:
            row = sheet.get(pkey(p))
            if row is None:
                continue
            b = min(MARKET_BINS - 1, int(q_of.get(id(p), 0.5) * MARKET_BINS))
            bins[b].append(row["amount"])
    curve = []
    for i in range(MARKET_BINS):
        vals = sorted(x for j in (i - 1, i, i + 1) if 0 <= j < MARKET_BINS for x in bins[j])
        curve.append(vals[min(len(vals) - 1, int(MARKET_PCT * len(vals)))] if vals else 0.0)
    # Never let a better band be worth less than a worse one.
    for i in range(1, MARKET_BINS):
        curve[i] = max(curve[i], curve[i - 1])
    return curve


def market_value(curve: List[float], q: float) -> float:
    if not curve:
        return 0.0
    x = _clamp(q) * MARKET_BINS - 0.5
    i = int(math.floor(x))
    t = x - i
    a = curve[max(0, min(MARKET_BINS - 1, i))]
    b = curve[max(0, min(MARKET_BINS - 1, i + 1))]
    return a + (b - a) * t


def standing(card, q: float, prev_year: int) -> float:
    """How good a player believes she is: her quality plus last season's
    honors and playing time."""
    bump = 0.0
    for a in getattr(card, "career_awards", []) or []:
        if a.get("year") != prev_year:
            continue
        name = str(a.get("award", ""))
        if "All-American" in name or a.get("level") == "national":
            bump = max(bump, 0.05)
        elif "All-Conference" in name or "All Conference" in name:
            bump = max(bump, 0.025)
        else:
            bump = max(bump, 0.03)
    games = None
    for s in getattr(card, "career_seasons", []) or []:
        if getattr(s, "season_year", None) == prev_year:
            games = getattr(s, "games_played", None)
    if games is not None:
        if games >= 8:
            bump += 0.02
        elif games <= 2:
            bump -= 0.05
    return _clamp(q + bump)


def _starters(cards: list) -> set:
    from .roster_continuity import COLLEGE_DEPTH
    out = set()
    by_pos: Dict[str, list] = {}
    for c in cards:
        by_pos.setdefault(c.position, []).append(c)
    for pos, group in by_pos.items():
        group.sort(key=lambda c: -c.overall)
        n = max(1, round(COLLEGE_DEPTH.get(pos, 4) * 0.5))
        out.update(id(c) for c in group[:n])
    return out


YOUNG = ("Freshman", "Sophomore")


def gm_price(gm: dict, curve: List[float], q: float, *salt, young: bool = False) -> float:
    """What a GM believes a player is worth. A weak judge's price wanders:
    judging potential for young players, judging ability for the rest. A GM
    who works well with young players values them a little higher."""
    judge = gm.get("judging_potential" if young else "judging_ability", gm.get("evaluation", 50))
    err = fo.srng("eval", gm.get("id"), *salt).gauss(0.0, 0.30 * (1 - fo.unit(judge)))
    lift = 1.0 + (0.12 * (fo.unit(gm.get("youngsters", 50)) - 0.5) if young else 0.0)
    return market_value(curve, q) * math.exp(err) * lift


def stretch(gm: dict) -> float:
    """How far past a pool a GM will go. Careless budgeters stretch."""
    return 1.0 + 0.25 * (1 - fo.unit(gm.get("budgeting", 50)))


def close_factor(gm: dict) -> float:
    """Share of an agreed offer a signing ends up costing (negotiation)."""
    return 1.0 - 0.12 * fo.unit(gm.get("negotiation", 50))


# --- the offseason -----------------------------------------------------------------

def _book_seasons(dynasty, prev_year: int) -> None:
    """Book the season just played for every GM and S&C coach."""
    st = state(dynasty)
    for team, b in book(dynasty, prev_year).items():
        gm = st["gms"].get(team)
        h = (getattr(dynasty, "team_histories", {}) or {}).get(team)
        rec = (getattr(h, "season_records", {}) or {}).get(prev_year, {}) if h is not None else {}
        w, l = rec.get("wins", 0), rec.get("losses", 0)
        pn = _clamp((b.get("prestige", 50) - 10) / 85.0)
        expected = 0.25 + 0.5 * pn
        b["shortfall"] = round(expected - w / max(1, w + l), 4) if (w + l) else None
        b["overspend"] = round(b.get("spent", 0) / max(1, b.get("budget", 1)) - 1, 4)
        if gm is not None and gm.get("id") == b.get("gm"):
            fo.record_gm_season(gm, team, prev_year, w, l, expected, max(0.0, b["overspend"]))
            fo.stint_add(gm, w, l)
        sc = st["scs"].get(team)
        if sc is not None:
            fo.record_sc_season(sc, prev_year)


def _fill_vacancies(dynasty, vacancies: List[str], year: int) -> List[dict]:
    """The GM market: stable matching between open seats and free GMs."""
    from .coaching_portal import _gale_shapley
    st = state(dynasty)
    seed = _seed(dynasty)
    prestige = getattr(dynasty, "team_prestige", {}) or {}
    pool = [g for g in st["gm_pool"] if g.get("age", 45) < 70]
    st["gen"] = gen = st.get("gen", 0) + 1
    for i in range(max(6, len(vacancies) + 4)):
        pool.append(fo.new_gm(f"{seed}:pool:{year}:{gen}:{i}", 30 + (i * 37) % 60, year))
    by_id = {g["id"]: g for g in pool}
    rng = fo.srng("market", seed, year)
    team_prefs = {}
    gm_prefs: Dict[str, dict] = {g["id"]: {} for g in pool}
    for team in sorted(vacancies):
        p = prestige.get(team, 50)
        ranked = sorted(pool, key=lambda g: -fo.gm_team_score(g, p, rng))
        team_prefs[(team, "gm")] = [g["id"] for g in ranked[:10]]
        budget = (book(dynasty, year - 1).get(team) or {}).get("budget", 1_000_000)
        for g in ranked[:10]:
            if g.get("history") and g["history"][-1].get("team") == team and g["history"][-1].get("left") == "fired":
                continue   # a program does not rehire the GM it just fired
            gm_prefs[g["id"]][(team, "gm")] = fo.gm_job_score(g, p, budget, rng)
    matches = _gale_shapley(team_prefs, gm_prefs)
    hires = []
    for team in sorted(vacancies):
        gid = matches.get((team, "gm"))
        if gid:
            gm = by_id[gid]
            pool = [g for g in pool if g["id"] != gid]
            how = "hired from the market"
        else:
            gm = fo.new_gm(f"{seed}:{team}:{year}:{gen}:fill", prestige.get(team, 50), year)
            how = "hired"
        fo.open_stint(gm, team, year, how)
        st["gms"][team] = gm
        hires.append({"team": team, "gm": fo.gm_name(gm), "id": gm["id"], "overall": fo.gm_overall(gm)})
        _event(st, year, kind="hired", team=team, gm=fo.gm_name(gm), id=gm["id"], how=how)
    # Keep a modest market: the best by reputation, newest generated last.
    pool.sort(key=lambda g: (-g.get("reputation", 50), g["id"]))
    st["gm_pool"] = pool[:40]
    return hires


def _sc_turnover(dynasty, teams: Iterable[str], year: int) -> None:
    st = state(dynasty)
    seed = _seed(dynasty)
    prestige = getattr(dynasty, "team_prestige", {}) or {}
    for team in sorted(teams):
        sc = st["scs"].get(team)
        if sc is None:
            continue
        reason = None
        if fo.retires(sc, year):
            reason = "retired"
        elif sc.get("contract", 1) <= 0:
            keep = fo.sc_overall(sc) >= 50 and fo.srng("sc-renew", sc["id"], year).random() < 0.8
            if keep:
                sc["contract"] = fo.srng("sc-contract", sc["id"], year).randint(2, 4)
            else:
                reason = "contract not renewed"
        if reason:
            hist = sc.setdefault("history", [])
            if hist and hist[-1].get("to") is None:
                hist[-1]["to"] = year
            new = fo.new_sc(f"{seed}:{team}:{year}:sc", prestige.get(team, 50), year)
            new.update({"team": team, "since": year,
                        "history": [{"team": team, "from": year, "to": None}]})
            st["scs"][team] = new
            _event(st, year, kind="sc", team=team, out=fo.sc_name(sc), into=fo.sc_name(new), why=reason)


def offseason_open(dynasty, cards: Dict[str, list], year: int, season=None) -> dict:
    """Run the front office side of the offseason before the portal opens.

    `cards` are the offseason player cards (team -> PlayerCards, graduates
    included; they are skipped). Returns the NIL programs for the portal and
    recruiting code, plus `money_seekers` and `player_retention` for
    populate_portal, keyed by id(card).
    """
    from .nil_system import NILProgram
    st = state(dynasty)
    seed = _seed(dynasty)
    prev = year - 1
    human = _human(dynasty)
    retired = set(getattr(dynasty, "retired_programs", []) or [])
    teams = [t for t in cards if t not in retired]
    _staff_up(dynasty, teams, prev)
    if not book(dynasty, prev):
        # An old save that never had a pay sheet: build last season's now.
        ensure(dynasty, cards, prev, season)
    _book_seasons(dynasty, prev)

    # Retirements and AI firings, then the market fills the seats.
    vacancies = []
    prev_book = book(dynasty, prev)
    prev2 = book(dynasty, prev - 1)
    for team in sorted(teams):
        gm = st["gms"].get(team)
        if gm is None:
            continue
        if fo.retires(gm, year):
            fo.close_stint(gm, year, "retired")
            _event(st, year, kind="retired", team=team, gm=fo.gm_name(gm), id=gm["id"])
            vacancies.append(team)
            continue
        if team == human:
            continue
        b = prev_book.get(team) or {}
        h = (getattr(dynasty, "team_histories", {}) or {}).get(team)
        rec = (getattr(h, "season_records", {}) or {}).get(prev, {}) if h is not None else {}
        old_budget = (prev2.get(team) or {}).get("budget")
        drop = 1 - b.get("budget", 1) / old_budget if old_budget else 0.0
        why = fo.fire_reasons(
            gm, team, year, wins=rec.get("wins", 0), losses=rec.get("losses", 0),
            expected=0.25 + 0.5 * _clamp((b.get("prestige", 50) - 10) / 85.0),
            overspend=max(0.0, b.get("overspend", 0.0)), budget_drop=drop,
            new_head_coach=bool(b.get("hc")) and _hc_id(dynasty, team) not in (None, b.get("hc")),
            prev_shortfall=(prev2.get(team) or {}).get("shortfall"))
        if why is None and gm.get("contract", 1) <= 0:
            # Contract up: renewed unless the year was poor.
            if gm.get("reputation", 50) < 42 and fo.srng("renew", gm["id"], year).random() < 0.6:
                why = "contract not renewed"
            else:
                gm["contract"] = fo.srng("gm-renew", gm["id"], year).randint(2, 4)
        if why:
            fo.close_stint(gm, year, "fired")
            gm["fired"] = gm.get("fired", 0) + 1
            st["gm_pool"].append(gm)
            _event(st, year, kind="fired", team=team, gm=fo.gm_name(gm), id=gm["id"], why=why,
                   by="head coach")
            vacancies.append(team)
    if vacancies:
        _fill_vacancies(dynasty, vacancies, year)
    _sc_turnover(dynasty, teams, year)
    _staff_up(dynasty, teams, year)

    # Budgets and the GM's split for the coming season.
    plans = {}
    programs = {}
    for team in sorted(teams):
        budget, market = next_budget(dynasty, team, year, season)
        gm = st["gms"][team]
        split = fo.gm_persona(gm)["split"]
        plans[team] = {"budget": budget, "market": market,
                       "pools": {k: int(budget * v) for k, v in split.items()}}
        prog = NILProgram(team_name=team, annual_budget=budget)
        prog.retention_pool = plans[team]["pools"]["retention"]
        prog.portal_pool = plans[team]["pools"]["portal"]
        prog.recruiting_pool = plans[team]["pools"]["recruiting"]
        programs[team] = prog

    # The whisperer.
    live = {t: [c for c in cards[t] if getattr(c, "year", "") != "Graduate"] for t in teams}
    q_of = quality_map(live)
    curve = market_curve(live, q_of, prev_book)
    seekers: Dict[int, dict] = {}
    retention: Dict[int, float] = {}
    kept_log, asked = [], 0
    pending = st["pending"].setdefault(str(year), {})
    for team in sorted(teams):
        gm = st["gms"][team]
        sheet = (prev_book.get(team) or {}).get("pay") or {}
        starters = _starters(live[team])
        wants = []
        for c in live[team]:
            if getattr(c, "transfer_count", 0) >= 1:
                continue
            pay = (sheet.get(pkey(c)) or {}).get("amount", 0)
            q = q_of.get(id(c), 0.5)
            r = fo.srng("whisper", seed, team, pkey(c), year)
            ask = market_value(curve, standing(c, q, prev)) * r.uniform(*GREED)
            if ask <= pay * CONTENT_RATIO or ask - pay < CONTENT_GAP:
                continue
            p_seek = SEEK_BASE + SEEK_SLOPE * math.log2(ask / max(500.0, pay))
            p_seek = min(SEEK_CAP, p_seek) * (1 - LOYALTY_DAMP * float(getattr(c, "loyalty", 0.5) or 0))
            p_seek *= {"Senior": 0.7, "Freshman": 0.8}.get(getattr(c, "year", ""), 1.0)
            if r.random() >= p_seek:
                continue
            wants.append((q, c, int(round(ask, -2)), pay))
        asked += len(wants)
        left = programs[team].retention_pool * stretch(gm)
        for q, c, ask, pay in sorted(wants, key=lambda t: (-t[0], pkey(t[1]))):
            raise_ = ask - pay
            wanted = id(c) in starters or q >= 0.55
            worth = gm_price(gm, curve, q, team, pkey(c), year, young=c.year in YOUNG)
            if wanted and worth >= GM_ACCEPT * ask and raise_ <= left:
                left -= raise_
                retention[id(c)] = KEPT_RETENTION
                pending.setdefault(team, {})[pkey(c)] = {"amount": ask, "kind": "kept"}
                programs[team].make_deal("retention", c.player_id, c.full_name, raise_, year)
                kept_log.append({"team": team, "player": c.full_name, "pos": c.position,
                                 "ovr": c.overall, "was": pay, "now": ask})
            else:
                seekers[id(c)] = {"asking": ask, "pay": pay,
                                  "why": "not wanted" if not wanted else
                                         "GM valued less" if worth < GM_ACCEPT * ask else "no money left"}
    st["kept"][str(year)] = kept_log
    st["open"][str(year)] = {"plans": plans, "curve": [round(x, 1) for x in curve],
                             "portal_left": {t: plans[t]["pools"]["portal"] * stretch(st["gms"][t])
                                             for t in teams},
                             "asked": asked, "kept": len(kept_log), "left": len(seekers)}
    dynasty._nil_programs = programs
    return {"programs": programs, "money_seekers": seekers, "player_retention": retention,
            "kept": kept_log, "asked": asked}


def portal_pricer(dynasty, year: int) -> Callable:
    """The GMs' price on portal offers. Returns f(team, entry, rank, base)."""
    st = state(dynasty)
    ctx = st["open"].get(str(year)) or {}
    curve = ctx.get("curve") or []
    left = ctx.setdefault("portal_left", {})

    def price(team: str, entry, rank: int, base: float) -> float:
        gm = st["gms"].get(team)
        if gm is None or not curve:
            return base
        q = getattr(entry, "quality", None)
        if q is None:
            q = 0.5
        worth = gm_price(gm, curve, q, team, pkey(entry.player_card), year, "portal",
                         young=getattr(entry.player_card, "year", "") in YOUNG)
        have = left.get(team, base * 3)
        asking = getattr(entry, "asking", 0.0) or 0.0
        if asking > 0 and asking <= have and worth >= GM_ACCEPT * asking:
            amount = asking
        else:
            amount = min(base, worth * 1.1, max(0.0, have))
        amount = _round_pay(max(0.0, amount))
        left[team] = max(0.0, have - amount)
        return float(amount)
    return price


def gm_money_offers(dynasty, portal, cards: Dict[str, list], year: int,
                    skip: Iterable[str] = (), per_team: int = 2) -> int:
    """GMs with portal money go after players who left their school for
    money. Only a player the coach would start (better than the program's
    last starter at her position) and only at her asking price, which the
    GM must think she is worth and be able to pay. Returns offers made."""
    st = state(dynasty)
    movers = [e for e in getattr(portal, "entries", []) if getattr(e, "money_move", False)
              and e.committed_to is None and not e.withdrawn]
    if not movers:
        return 0
    from .roster_continuity import COLLEGE_DEPTH
    price = portal_pricer(dynasty, year)
    ctx = st["open"].get(str(year)) or {}
    curve = ctx.get("curve") or []
    left = ctx.get("portal_left") or {}
    if not curve:
        return 0
    skip = set(skip)
    made = 0
    for team in sorted(cards):
        if team in skip or team not in st["gms"]:
            continue
        by_pos: Dict[str, List[int]] = {}
        for c in cards[team]:
            if getattr(c, "year", "") != "Graduate":
                by_pos.setdefault(c.position, []).append(c.overall)
        bar = {}
        for pos, vals in by_pos.items():
            vals.sort(reverse=True)
            n = max(1, round(COLLEGE_DEPTH.get(pos, 4) * 0.5))
            bar[pos] = vals[n - 1] if len(vals) >= n else 0
        wants = sorted((e for e in movers if e.origin_team != team and team not in e.offers
                        and e.overall > bar.get(e.position, 0)),
                       key=lambda e: (-e.overall, e.player_name))
        n = 0
        for e in wants:
            if n >= per_team:
                break
            gm = st["gms"][team]
            have = left.get(team, 0.0)
            worth = gm_price(gm, curve, getattr(e, "quality", 0.5) or 0.5, team, pkey(e.player_card), year,
                             "portal", young=getattr(e.player_card, "year", "") in YOUNG)
            if e.asking > have or worth < GM_ACCEPT * e.asking:
                continue
            amount = price(team, e, 0, e.asking)
            if amount >= e.asking and portal.make_offer(team, e, nil_amount=amount):
                n += 1
                made += 1
    return made


def gm_will_pay(dynasty, team: str, entry, year: int) -> Optional[float]:
    """For an instant signing: the GM pays a money mover's asking, or says no."""
    asking = getattr(entry, "asking", 0.0) or 0.0
    if asking <= 0:
        return 0.0
    amount = portal_pricer(dynasty, year)(team, entry, 0, asking)
    return amount if amount >= asking else None


def gm_recruit_offers(dynasty, team: str, recruits: list, scholarships: int,
                      pool: float) -> Dict[str, float]:
    """The GM's NIL offers on the recruits the head coach chose, best first,
    on the same shares the AI programs use."""
    out = {}
    ranked = sorted(recruits, key=lambda r: (-getattr(r, "stars", 0), -getattr(r, "true_overall", 0),
                                             getattr(r, "recruit_id", "")))
    for i, r in enumerate(ranked[:max(0, scholarships)]):
        out[r.recruit_id] = float(_round_pay(pool * (0.30 if i == 0 else 0.15 / max(1, i))))
    return out


def tag_portal(portal, cards: Dict[str, list]) -> None:
    """Give each portal entry its quality, for GM pricing."""
    q_of = quality_map({t: [c for c in cs if getattr(c, "year", "") != "Graduate"] for t, cs in cards.items()})
    for e in getattr(portal, "entries", []):
        e.quality = q_of.get(id(e.player_card), 0.5)


def record_portal(dynasty, portal, year: int) -> None:
    """Book transfers as commitments on their new program's next pay sheet
    and log every player who went into the portal for money."""
    st = state(dynasty)
    pending = st["pending"].setdefault(str(year), {})
    moves = []
    for e in getattr(portal, "entries", []):
        dst = e.committed_to
        if dst and dst != e.origin_team:
            offer = (e.nil_offers or {}).get(dst, 0.0)
            gm = st["gms"].get(dst) or {}
            if offer > 0:
                pending.setdefault(dst, {})[pkey(e.player_card)] = {
                    "amount": offer * close_factor(gm), "kind": "transfer"}
        if getattr(e, "money_move", False):
            moves.append({"player": e.player_name, "pos": e.position, "ovr": e.overall,
                          "from": e.origin_team, "was": getattr(e, "previous_pay", 0),
                          "asking": getattr(e, "asking", 0), "to": dst if dst != e.origin_team else None,
                          "signed_for": (e.nil_offers or {}).get(dst, 0.0) if dst else 0.0,
                          "offers": len(e.offers or [])})
    moves.sort(key=lambda m: -m["asking"])
    st["money_moves"][str(year)] = moves


def record_signings(dynasty, signed: Dict[str, list], nil_offers: Dict[str, Dict[str, float]],
                    year: int) -> None:
    st = state(dynasty)
    pending = st["pending"].setdefault(str(year), {})
    for team, recruits in (signed or {}).items():
        gm = st["gms"].get(team) or {}
        for r in recruits:
            amt = (nil_offers.get(team) or {}).get(getattr(r, "recruit_id", ""), 0.0)
            if amt > 0:
                key = f"{r.recruit_id}|{r.first_name} {r.last_name}"
                pending.setdefault(team, {})[key] = {"amount": amt * close_factor(gm), "kind": "recruit"}


# --- the user's one lever ------------------------------------------------------------

def fire_gm(dynasty, team: str, year: int, by: str = "you") -> dict:
    """The head coach fires the GM. A replacement comes from the GM market
    at once. Allowed once a year per program."""
    st = state(dynasty)
    if st["user_fired"].get(str(year)) == team:
        raise ValueError("You already fired a general manager this year.")
    gm = st["gms"].get(team)
    if gm is None:
        raise ValueError("This program has no general manager.")
    fo.close_stint(gm, year, "fired")
    gm["fired"] = gm.get("fired", 0) + 1
    st["gm_pool"].append(gm)
    del st["gms"][team]
    _event(st, year, kind="fired", team=team, gm=fo.gm_name(gm), id=gm["id"],
           why="fired by the head coach", by=by)
    _fill_vacancies(dynasty, [team], year)
    st["user_fired"][str(year)] = team
    new = st["gms"][team]
    # The new GM takes over the books from here.
    b = book(dynasty, year).get(team)
    if b is not None:
        b["gm_name"] = fo.gm_name(new)
    return {"fired": fo.gm_name(gm), "hired": fo.gm_name(new), "gm": fo.gm_view(new, year)}


# --- views for the stats site --------------------------------------------------------

def league_rows(dynasty, year: int) -> List[dict]:
    st = state(dynasty)
    rows = []
    for team, b in book(dynasty, year).items():
        pay = b.get("pay") or {}
        top = sorted(pay.values(), key=lambda r: -r["amount"])[:1] or (b.get("top") or [])[:1]
        gm = st["gms"].get(team)
        rows.append({"team": team, "budget": b.get("budget", 0), "spent": b.get("spent", 0),
                     "pct": round(100 * b.get("spent", 0) / max(1, b.get("budget", 1))),
                     "market": MARKET_LABEL.get(b.get("market"), b.get("market", "")),
                     "gm": b.get("gm_name") or fo.gm_name(gm), "gm_overall": fo.gm_overall(gm) if gm else None,
                     "top": top[0] if top else None, "players": len(pay)})
    rows.sort(key=lambda r: -r["budget"])
    return rows


def team_pay_rows(dynasty, team: str, year: int) -> List[dict]:
    b = book(dynasty, year).get(team) or {}
    rows = [dict(r, key=k) for k, r in (b.get("pay") or {}).items()]
    rows.sort(key=lambda r: -r["amount"])
    return rows


def biggest_deals(dynasty, year: int, n: int = 25) -> List[dict]:
    out = []
    for team, b in book(dynasty, year).items():
        for r in (b.get("pay") or {}).values():
            out.append(dict(r, team=team))
    out.sort(key=lambda r: -r["amount"])
    return out[:n]


def team_history(dynasty, team: str) -> List[dict]:
    rows = []
    for y, books in sorted(state(dynasty)["books"].items(), key=lambda kv: -int(kv[0])):
        b = books.get(team)
        if b:
            rows.append({"year": int(y), "budget": b.get("budget", 0), "spent": b.get("spent", 0),
                         "gm": b.get("gm_name", ""), "market": MARKET_LABEL.get(b.get("market"), "")})
    return rows


def years(dynasty) -> List[int]:
    return sorted((int(y) for y in state(dynasty)["books"]), reverse=True)
