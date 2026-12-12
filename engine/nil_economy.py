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

# The franchise player. A program at or under this place in the league's
# prestige order (0 lowest, 1 highest) may add one each offseason: a booster
# pays the gap between what the general manager can pay and what one player
# costs, to keep her or to land her from the portal or the recruiting class.
# The booster's money is not budget: it is tracked on its own, never counts
# against the budget and never carries over. Programs above the line never
# get one. Checked again every offseason from current prestige. Prestige
# follows the record closely, so a rich program coming off one bad year
# would slip under the line: a program must also be at or under the same
# place in the league's order of budgets.
FRANCHISE_CUTOFF = 2.0 / 3.0
#: Programs above the line get no franchise player, but boosters pay the raises
#: that keep their stars who asked for more, as many a season as STAR_KEEP_TIERS allows.
STAR_KEEP = True
#: How many stars a booster keeps each offseason, by place in the league's
#: prestige order (0 lowest, 1 highest): the biggest programs keep the most.
STAR_KEEP_TIERS = ((0.90, 3), (0.80, 2), (0.0, 1))


def star_keeps(dynasty, team: str, season=None) -> int:
    rank = prestige_rank(dynasty, team, season)
    for floor, n in STAR_KEEP_TIERS:
        if rank >= floor:
            return n
    return 1
FRANCHISE_MIN_Q = 0.80       # keep or transfer: better than this share of the league at her position
FRANCHISE_MIN_STARS = 4      # recruit: at least this many stars
FRANCHISE_MIN_FIT = 45.0     # she must fit the scheme (engine/motivation.py, 50 is neutral)
FRANCHISE_OVER = 1.10        # the booster's offer beats the best other offer by this much
FRANCHISE_CROWD = 2          # most boosters chasing one player
FRANCHISE_REACH = 4.0        # a booster only bids on a player this close to choosing the program

# Moving up. A general manager with a good name at a smaller program can be
# hired away by a bigger one that has an opening.
GM_MOVE_UP_REP = 58.0        # reputation a working GM needs to be noticed
GM_MOVE_UP_SEASONS = 2       # seasons at her program before she is noticed
GM_MOVE_UP_GAP = 0.15        # how much higher in the prestige order the new program must be

# The same for strength and conditioning coaches (her reputation is
# front_office.sc_reputation: her ratings, what her lines gained, her
# seasons and her programs' injuries).
SC_MOVE_UP_REP = 62.0
SC_MOVE_UP_SEASONS = 2
SC_MOVE_UP_GAP = 0.15
SC_POOL_KEEP = 30            # free S&C coaches the market remembers
SC_BOARD_NEW = 6             # newly available S&C coaches on the human's hire page
SC_BOARD_FREE = 8            # free agents shown there, best names first
SC_BOARD_WORKING = 12        # working coaches shown there, best names first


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
        st = {"v": 1, "gms": {}, "scs": {}, "gm_pool": [], "sc_pool": [], "identity": {},
              "books": {}, "pending": {}, "open": {}, "money_moves": {},
              "kept": {}, "events": {}, "user_fired": {},
              "user_fired_sc": {}, "sc_open": {}, "sc_board": {},
              "franchise": {}, "franchise_deals": {}, "portal_log": {}}
        try:
            dynasty.nil_state = st
        except Exception:
            pass
    for k, v in (("gms", {}), ("scs", {}), ("gm_pool", []), ("sc_pool", []), ("sc_alumni", {}),
                 ("identity", {}), ("books", {}),
                 ("pending", {}), ("open", {}), ("money_moves", {}), ("kept", {}),
                 ("events", {}), ("user_fired", {}), ("franchise", {}),
                 ("user_fired_sc", {}), ("sc_open", {}), ("sc_board", {}),
                 ("franchise_deals", {}), ("portal_log", {})):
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
                year: int, commitments: Dict[str, dict], seed: str,
                franchise: Optional[Dict[str, dict]] = None,
                pos_view: Optional[dict] = None) -> dict:
    """The GM's pay sheet for one season. `franchise` holds the program's
    booster deals (pay key -> {"booster", "since"}): a booster's money sits
    beside the pay and is not part of the budget or what was spent."""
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
            rest[key] = (PAY_FLOOR_W + q_of.get(id(p), 0.5) ** k) * position_value(getattr(p, "position", ""), team, year, pos_view)
    spread = _spread(max(0.0, payroll - committed), rest, PLAYER_CAP * budget)
    for key, a in spread.items():
        pay[key] = {"amount": _round_pay(a), "kind": "base"}
    for key, row in pay.items():
        p = by_key[key]
        row.update({"name": _pname(p), "pos": getattr(p, "position", ""),
                    "ovr": int(getattr(p, "overall", 0)), "year": getattr(p, "year", ""),
                    "q": round(q_of.get(id(p), 0.5), 3)})
    for key, deal in (franchise or {}).items():
        if key in pay and deal.get("booster", 0) > 0:
            pay[key].update({"franchise": True, "booster": _round_pay(deal["booster"]),
                             "since": deal.get("since")})
    spent = sum(r["amount"] for r in pay.values())
    return {"budget": int(budget), "spent": int(spent), "pay": pay, "gm": gm.get("id"),
            "rate": round(rate, 4),
            "booster": int(sum(r.get("booster", 0) for r in pay.values()))}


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
        if team not in st["scs"] and team not in st["sc_open"]:
            sc = fo.new_sc(f"{seed}:{team}:{year}:start", prestige.get(team, 50), year)
            # A program already has its S&C coach in place when the dynasty begins.
            sc["since"] = year - fo.srng("sc-tenure", seed, team).randint(0, 3)
            sc["team"] = team
            sc["history"] = [{"team": team, "from": sc["since"], "to": None}]
            st["scs"][team] = sc
        # Pay: one from before pay existed is priced here, the same each time.
        fo.ensure_sc_pay(st["scs"].get(team), team, prestige.get(team, 50), year)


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
    views = position_views(dynasty, {t: rosters[t] for t in teams}, year, season)
    for team in sorted(missing):
        gm = st["gms"][team]
        plan = plans.get(team)
        if plan:
            budget, market = plan["budget"], plan["market"]
        else:
            budget, market = next_budget(dynasty, team, year, season)
        # Booster deals last while the player stays; one for a player who
        # has left or graduated ends here.
        deals = st["franchise_deals"].get(team) or {}
        here = {pkey(p) for p in rosters[team]}
        for key in [k for k in deals if k not in here]:
            del deals[key]
        b = build_sheet(team, rosters[team], q_of, budget, gm, year, pending.get(team, {}), seed,
                        franchise=deals, pos_view=views.get(team))
        b.update({"market": market, "prestige": prestige.get(team, 50),
                  "sc": (st["scs"].get(team) or {}).get("id"), "hc": _hc_id(dynasty, team),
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


#: What the market thinks of each position: the middle of a range, not a
#: fixed number. Each year the whole market moves every position a little
#: (POSITION_YEAR), and each program has its own view on top of that
#: (POSITION_PROGRAM), so one program overpays for linemen in a year when
#: another will not. A player's ask follows the market's view for the year;
#: what a GM thinks she is worth and her share of the pay sheet follow the
#: program's. Draft slots follow the pick number alone. First pass numbers.
POSITION_VALUE = {"Zeroback": 1.5, "Viper": 1.3, "Halfback": 1.1, "Wingback": 1.1,
                  "Slotback": 1.1, "Defensive Line": 1.0, "Offensive Line": 0.9, "Keeper": 0.7,
                  # Thirteen a side (engine/thirteen.py). A Split End is paid like
                  # a flanker, an Upback a little under; the Concierge like a
                  # lineman; the Rover between a lineman and a Keeper; the Wide
                  # Monitor, the deep cover player, like a Keeper.
                  "Split End": 1.1, "Upback": 1.0, "Concierge": 0.85, "Rover": 0.85,
                  "Wide Monitor": 0.75}
POSITION_YEAR = (0.88, 1.14)
POSITION_PROGRAM = (0.75, 1.35)


def position_value(position, team=None, year=None, view: Optional[dict] = None) -> float:
    """`view` is the program's own factors by position for the year
    (position_views). Without one the program's view is a seeded roll."""
    pos = str(position or "")
    v = POSITION_VALUE.get(pos, 1.0)
    if year is not None:
        v *= fo.srng("position-year", year, pos).uniform(*POSITION_YEAR)
        if team is not None:
            if view and pos in view:
                v *= view[pos]
            else:
                v *= fo.srng("position-program", team, year, pos).uniform(*POSITION_PROGRAM)
    return v


#: A program's view of a position comes from its depth chart and its head
#: coach. Need: each overall point its starters sit under the league's
#: starters at the position adds NEED_SLOPE, inside NEED_BAND. Coach: a
#: position the scheme asks something special of is worth COACH_SCHEME more
#: (twice when both the school and the play caller ask), and each head coach
#: has tastes of her own inside COACH_TASTE that go with her when she moves.
NEED_SLOPE, NEED_BAND = 0.025, (0.80, 1.35)
COACH_SCHEME, COACH_TASTE = 0.09, (0.92, 1.12)


def position_views(dynasty, rosters: Dict[str, list], year: int, season=None) -> Dict[str, dict]:
    """Each program's value factors by position for `year`, kept in the
    NIL state so the pay sheet, the raises and the portal prices agree."""
    from .motivation import n_start
    st = state(dynasty)
    tops: Dict[str, Dict[str, float]] = {}
    for team, players in rosters.items():
        by: Dict[str, list] = {}
        for p in players:
            if getattr(p, "year", "") == "Graduate":
                continue
            by.setdefault(str(getattr(p, "position", "")), []).append(float(getattr(p, "overall", 0) or 0))
        tops[team] = {}
        for pos in POSITION_VALUE:
            n = n_start(pos)
            best = sorted(by.get(pos, []), reverse=True)[:n]
            # An empty starting place counts as a very weak starter.
            best += [20.0] * (n - len(best))
            tops[team][pos] = sum(best) / n
    league = {pos: (sum(t[pos] for t in tops.values()) / len(tops)) if tops else 0.0
              for pos in POSITION_VALUE}
    staffs = getattr(dynasty, "_coaching_staffs", {}) or {}
    styles = getattr(season, "style_configs", {}) or {}
    out: Dict[str, dict] = {}
    for team in rosters:
        prefs = {}
        try:
            from .coach_recruiting_fit import recruiting_preferences
            prefs = recruiting_preferences(staffs.get(team), styles.get(team)) or {}
        except Exception:
            prefs = {}
        hc = _hc_id(dynasty, team) or team
        view = {}
        for pos in POSITION_VALUE:
            need = _clamp(1.0 + NEED_SLOPE * (league[pos] - tops[team][pos]), *NEED_BAND)
            coach = 1.0 + COACH_SCHEME * min(2, len(prefs.get(pos) or []))
            coach *= fo.srng("coach-position", hc, pos).uniform(*COACH_TASTE)
            view[pos] = round(need * coach, 4)
        out[team] = view
    st.setdefault("pos_views", {})[str(year)] = out
    for y in list(st["pos_views"]):
        if int(y) < year - 2:
            del st["pos_views"][y]
    return out


def _pos_view(st: dict, team: str, year: int) -> Optional[dict]:
    return ((st.get("pos_views") or {}).get(str(year)) or {}).get(team)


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
        # One hired this offseason (after a coach left for the carousel)
        # did not work the season being booked.
        if sc is not None and int(sc.get("since", prev_year)) <= prev_year:
            fo.record_sc_season(sc, prev_year)


def _fill_vacancies(dynasty, vacancies: List[str], year: int, move_up: bool = False) -> List[dict]:
    """The GM market: stable matching between open seats and free GMs.

    With `move_up`, general managers who have done well at a smaller
    program are candidates too, for openings at programs well above their
    own. One who is hired away leaves an opening behind her, filled from
    the free market in a second pass."""
    from .coaching_portal import _gale_shapley
    st = state(dynasty)
    seed = _seed(dynasty)
    prestige = getattr(dynasty, "team_prestige", {}) or {}
    # General managers only: no coach and no S&C coach is ever a candidate.
    pool = [g for g in st["gm_pool"] if fo.is_gm(g) and g.get("age", 45) < 70]
    st["gen"] = gen = st.get("gen", 0) + 1
    for i in range(max(6, len(vacancies) + 4)):
        pool.append(fo.new_gm(f"{seed}:pool:{year}:{gen}:{i}", 30 + (i * 37) % 60, year))
    working: Dict[str, str] = {}     # GM id -> the program she works for now
    place: Dict[str, float] = {}
    if move_up:
        human = _human(dynasty)
        for team, g in sorted(st["gms"].items()):
            if team in vacancies or team == human or g.get("age", 45) >= 62 or not fo.is_gm(g):
                continue
            if (g.get("reputation", 50) >= GM_MOVE_UP_REP
                    and year - g.get("since", year) >= GM_MOVE_UP_SEASONS):
                working[g["id"]] = team
                place[team] = prestige_rank(dynasty, team)
                pool.append(g)
    by_id = {g["id"]: g for g in pool}
    rng = fo.srng("market", seed, year)
    team_prefs = {}
    gm_prefs: Dict[str, dict] = {g["id"]: {} for g in pool}
    for team in sorted(vacancies):
        p = prestige.get(team, 50)
        here = prestige_rank(dynasty, team) if working else 0.0
        ranked = sorted((g for g in pool if g["id"] not in working
                         or here - place[working[g["id"]]] >= GM_MOVE_UP_GAP),
                        key=lambda g: -fo.gm_team_score(g, p, rng))
        team_prefs[(team, "gm")] = [g["id"] for g in ranked[:10]]
        budget = (book(dynasty, year - 1).get(team) or {}).get("budget", 1_000_000)
        for g in ranked[:10]:
            if g.get("history") and g["history"][-1].get("team") == team and g["history"][-1].get("left") == "fired":
                continue   # a program does not rehire the GM it just fired
            gm_prefs[g["id"]][(team, "gm")] = fo.gm_job_score(g, p, budget, rng)
    matches = _gale_shapley(team_prefs, gm_prefs)
    hires = []
    opened = []
    for team in sorted(vacancies):
        gid = matches.get((team, "gm"))
        if gid:
            gm = by_id[gid]
            pool = [g for g in pool if g["id"] != gid]
            how = "hired from the market"
            if gid in working:
                # She moves up, and her old program needs a general manager.
                old = working[gid]
                fo.close_stint(gm, year, "moved up")
                del st["gms"][old]
                opened.append(old)
                how = f"hired away from {old}"
                _event(st, year, kind="moved", team=team, gm=fo.gm_name(gm), id=gm["id"], old=old)
        else:
            gm = fo.new_gm(f"{seed}:{team}:{year}:{gen}:fill", prestige.get(team, 50), year)
            how = "hired"
        fo.open_stint(gm, team, year, how)
        st["gms"][team] = gm
        hires.append({"team": team, "gm": fo.gm_name(gm), "id": gm["id"], "overall": fo.gm_overall(gm)})
        _event(st, year, kind="hired", team=team, gm=fo.gm_name(gm), id=gm["id"], how=how)
    # Keep a modest market: the best by reputation, newest generated last.
    pool = [g for g in pool if g["id"] not in working]
    pool.sort(key=lambda g: (-g.get("reputation", 50), g["id"]))
    st["gm_pool"] = pool[:40]
    if opened:
        hires += _fill_vacancies(dynasty, opened, year)
    return hires


def _fill_sc_vacancies(dynasty, vacancies: List[str], year: int, move_up: bool = False,
                       why: str = "") -> List[dict]:
    """The S&C market: stable matching between open seats and S&C coaches.

    Candidates are free S&C coaches (ones whose contracts were not
    renewed, plus newly generated ones) and, with `move_up`, working S&C
    coaches with a good name at a program well below the one that is
    hiring. One who moves up leaves a seat behind her, filled from the free
    market in a second pass. Only S&C cards are ever candidates: a general
    manager cannot take this seat."""
    from .coaching_portal import _gale_shapley
    st = state(dynasty)
    seed = _seed(dynasty)
    prestige = getattr(dynasty, "team_prestige", {}) or {}
    vacancies = sorted(set(vacancies))
    if not vacancies:
        return []
    pool = [s for s in st["sc_pool"] if fo.is_sc(s) and s.get("age", 45) < 62]
    st["sc_gen"] = gen = st.get("sc_gen", 0) + 1
    for i in range(max(4, len(vacancies) + 3)):
        pool.append(fo.new_sc(f"{seed}:scpool:{year}:{gen}:{i}", 25 + (i * 37) % 65, year))
    working: Dict[str, str] = {}
    place: Dict[str, float] = {}
    if move_up:
        human = _human(dynasty)
        for team, s in sorted(st["scs"].items()):
            if team in vacancies or team == human or not fo.is_sc(s) or s.get("age", 45) >= 60:
                continue
            if (fo.sc_reputation(s) >= SC_MOVE_UP_REP
                    and year - int(s.get("since", year)) >= SC_MOVE_UP_SEASONS):
                working[s["id"]] = team
                place[team] = prestige_rank(dynasty, team)
                pool.append(s)
    by_id = {s["id"]: s for s in pool}
    rng = fo.srng("sc-market", seed, year, gen)
    team_prefs = {}
    sc_prefs: Dict[str, dict] = {s["id"]: {} for s in pool}
    for team in vacancies:
        p = prestige.get(team, 50)
        here = prestige_rank(dynasty, team) if working else 0.0
        ranked = sorted((s for s in pool if s["id"] not in working
                         or here - place[working[s["id"]]] >= SC_MOVE_UP_GAP),
                        key=lambda s: -(fo.sc_overall(s) + 0.35 * fo.sc_reputation(s) + rng.uniform(-4, 4)))
        team_prefs[(team, "sc")] = [s["id"] for s in ranked[:10]]
        for s in ranked[:10]:
            hist = s.get("history") or []
            if hist and hist[-1].get("team") == team:
                continue   # a program does not rehire the one it just let go
            sc_prefs[s["id"]][(team, "sc")] = p + rng.uniform(-6, 6)
    matches = _gale_shapley(team_prefs, sc_prefs)
    hires, opened = [], []
    for team in vacancies:
        sid = matches.get((team, "sc"))
        how = "hired"
        if sid:
            new = by_id[sid]
            pool = [s for s in pool if s["id"] != sid]
            if sid in working:
                old = working[sid]
                hist = new.setdefault("history", [])
                if hist and hist[-1].get("to") is None:
                    hist[-1]["to"] = year
                    hist[-1]["left"] = f"moved up to {team}"
                del st["scs"][old]
                opened.append(old)
                how = f"hired away from {old}"
                _event(st, year, kind="sc_moved", team=team, sc=fo.sc_name(new), id=sid, old=old)
        else:
            new = fo.new_sc(f"{seed}:{team}:{year}:{gen}:sc", prestige.get(team, 50), year)
        new.update({"team": team, "since": year})
        fo.sign_sc(new, team, prestige.get(team, 50), year)
        new.setdefault("history", []).append({"team": team, "from": year, "to": None, "how": how})
        st["scs"][team] = new
        hires.append({"team": team, "sc": fo.sc_name(new), "id": new["id"], "how": how,
                      "salary": new["salary"], "years": new["contract"]})
        _event(st, year, kind="sc_hired", team=team, sc=fo.sc_name(new), id=new["id"],
               how=how, why=why, salary=new["salary"], years=new["contract"])
    pool = [s for s in pool if s["id"] not in working and s.get("history")]
    pool.sort(key=lambda s: (-fo.sc_reputation(s), s["id"]))
    st["sc_pool"] = pool[:SC_POOL_KEEP]
    if opened:
        hires += _fill_sc_vacancies(dynasty, opened, year, why="her coach moved up")
    return hires


def league_line_mean(dynasty, year: int) -> Optional[float]:
    """League mean of line points a lineman from S&C work in offseason `year`."""
    vals = [float(r.get("per_lineman", 0.0)) for team, sc in state(dynasty)["scs"].items()
            for r in (sc.get("lines") or [])[-1:]
            if r.get("year") == year and r.get("team") == team and r.get("ol_n", 0) + r.get("dl_n", 0) > 0]
    return sum(vals) / len(vals) if vals else None


def _sc_leaves(st: dict, team: str, sc: dict, year: int, reason: str) -> None:
    hist = sc.setdefault("history", [])
    if hist and hist[-1].get("to") is None:
        hist[-1]["to"] = year
        hist[-1]["left"] = reason
    sc["team"] = None
    del st["scs"][team]


def _sc_turnover(dynasty, teams: Iterable[str], year: int) -> None:
    """Retirements, AI firings for poor results, and contracts that run
    out. The human's S&C coach is never fired by the AI: the human decides,
    and her contract is renewed at her new price when it runs out."""
    st = state(dynasty)
    human = _human(dynasty)
    prestige = getattr(dynasty, "team_prestige", {}) or {}
    league_line = league_line_mean(dynasty, year - 1)
    vacancies = []
    for team in sorted(teams):
        sc = st["scs"].get(team)
        if sc is None:
            continue
        p = prestige.get(team, 50)
        fo.ensure_sc_pay(sc, team, p, year)
        reason, kind = None, "sc_out"
        if fo.retires(sc, year):
            reason = "retired"
        elif team != human and (why := fo.sc_fire_reasons(sc, team, year, league_line)):
            reason, kind = why, "sc_fired"
        elif sc.get("contract", 1) <= 0:
            keep = team == human or (fo.sc_overall(sc) >= 50
                                     and fo.srng("sc-renew", sc["id"], year).random() < 0.8)
            if keep:
                # Renewed at her price now: the assistants' raise.
                fo.sign_sc(sc, team, p, year, years=fo.srng("sc-contract", sc["id"], year).randint(2, 4))
                _event(st, year, kind="sc_renewed", team=team, sc=fo.sc_name(sc), id=sc["id"],
                       salary=sc["salary"], years=sc["contract"])
            else:
                reason = "contract not renewed"
        if reason:
            owed = fo.sc_buyout_owed(sc) if kind == "sc_fired" else 0
            _sc_leaves(st, team, sc, year, f"fired, {reason}" if kind == "sc_fired" else reason)
            if kind == "sc_fired":
                sc["fired"] = sc.get("fired", 0) + 1
            if reason != "retired":
                st["sc_pool"].append(sc)     # free to be hired elsewhere
            _event(st, year, kind=kind, team=team, sc=fo.sc_name(sc), id=sc["id"], why=reason,
                   buyout=owed)
            vacancies.append(team)
    if vacancies:
        _fill_sc_vacancies(dynasty, vacancies, year, move_up=True)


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
        _fill_vacancies(dynasty, vacancies, year, move_up=True)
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
    views = position_views(dynasty, live, year, season)
    fr_ok = franchise_programs(dynasty, teams, season,
                               budgets={t: plans[t]["budget"] for t in teams})
    fr_used: Dict[str, str] = {}
    star_used: Dict[str, int] = {}
    star_cap = {t: star_keeps(dynasty, t, season) for t in teams}
    fr_kept: set = set()
    st["franchise"][str(year)] = []
    for team in sorted(teams):
        gm = st["gms"][team]
        sheet = (prev_book.get(team) or {}).get("pay") or {}
        starters = _starters(live[team])
        wants = []
        for c in live[team]:
            if getattr(c, "transfer_count", 0) >= 1:
                continue
            row = sheet.get(pkey(c)) or {}
            # A franchise player counts what the booster pays her too.
            pay = row.get("amount", 0) + row.get("booster", 0)
            q = q_of.get(id(c), 0.5)
            r = fo.srng("whisper", seed, team, pkey(c), year)
            ask = market_value(curve, standing(c, q, prev)) * r.uniform(*GREED) * position_value(c.position, None, year)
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
            worth = gm_price(gm, curve, q, team, pkey(c), year, young=c.year in YOUNG) * position_value(c.position, team, year, views.get(team))
            star_keep = (STAR_KEEP and team not in fr_ok
                         and star_used.get(team, 0) < star_cap[team]
                         and wanted and q >= FRANCHISE_MIN_Q)
            if star_keep:
                # A program above the franchise line cannot land a franchise
                # player, but once a season a booster will pay the raise that
                # keeps one of its stars. The GM's money stays for the others.
                retention[id(c)] = KEPT_RETENTION
                pending.setdefault(team, {})[pkey(c)] = {"amount": pay, "kind": "kept"}
                kept_log.append({"team": team, "player": c.full_name, "pos": c.position,
                                 "ovr": c.overall, "was": pay, "now": ask, "franchise": True,
                                 "booster": int(raise_), "star_keep": True})
                fr_used[team] = "star kept"
                star_used[team] = star_used.get(team, 0) + 1
                fr_kept.add(id(c))
                _franchise_add(st, year, team, pkey(c), how="star kept", player=c.full_name,
                               pos=c.position, ovr=int(c.overall), q=round(q, 3),
                               price=int(ask), gm=int(pay), booster=int(raise_))
            elif wanted and worth >= GM_ACCEPT * ask and raise_ <= left:
                left -= raise_
                retention[id(c)] = KEPT_RETENTION
                pending.setdefault(team, {})[pkey(c)] = {"amount": ask, "kind": "kept"}
                programs[team].make_deal("retention", c.player_id, c.full_name, raise_, year)
                kept_log.append({"team": team, "player": c.full_name, "pos": c.position,
                                 "ovr": c.overall, "was": pay, "now": ask})
            elif (team in fr_ok and team not in fr_used and wanted and raise_ > left
                  and q >= FRANCHISE_MIN_Q):
                # The general manager cannot find the money. A booster steps
                # in and pays the gap: she is this year's franchise player.
                # The GM goes on paying what she makes now, the booster pays
                # the whole raise, and the money held to keep players stays
                # for the others.
                gm_part = 0.0
                booster = raise_
                retention[id(c)] = KEPT_RETENTION
                pending.setdefault(team, {})[pkey(c)] = {"amount": pay, "kind": "kept"}
                kept_log.append({"team": team, "player": c.full_name, "pos": c.position,
                                 "ovr": c.overall, "was": pay, "now": ask, "franchise": True,
                                 "booster": int(booster)})
                fr_used[team] = "kept"
                fr_kept.add(id(c))
                _franchise_add(st, year, team, pkey(c), how="kept", player=c.full_name,
                               pos=c.position, ovr=int(c.overall), q=round(q, 3),
                               price=int(ask), gm=int(pay + gm_part), booster=int(booster))
            else:
                seekers[id(c)] = {"asking": ask, "pay": pay,
                                  "why": "not wanted" if not wanted else
                                         "GM valued less" if worth < GM_ACCEPT * ask else "no money left"}
    st["kept"][str(year)] = kept_log
    st["open"][str(year)] = {"plans": plans, "curve": [round(x, 1) for x in curve],
                             "portal_left": {t: plans[t]["pools"]["portal"] * stretch(st["gms"][t])
                                             for t in teams},
                             "asked": asked, "kept": len(kept_log), "left": len(seekers),
                             "franchise_ok": sorted(fr_ok), "franchise_used": fr_used,
                             "franchise_bids": {}}
    dynasty._nil_programs = programs
    return {"programs": programs, "money_seekers": seekers, "player_retention": retention,
            "kept": kept_log, "asked": asked, "franchise_kept": fr_kept}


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
                         young=getattr(entry.player_card, "year", "") in YOUNG) * position_value(entry.position, team, year, _pos_view(st, team, year))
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
                             "portal", young=getattr(e.player_card, "year", "") in YOUNG) * position_value(e.position, team, year, _pos_view(st, team, year))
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


def gm_would_pay(dynasty, team: str, entry, year: int) -> bool:
    """Whether the GM would meet a money mover's asking, without spending
    anything (portal_pricer takes the money as it prices). For the portal
    list's Within budget filter. A player who asks for nothing is always
    in budget: the GM prices her offer from the portal money."""
    asking = getattr(entry, "asking", 0.0) or 0.0
    if asking <= 0:
        return True
    st = state(dynasty)
    gm = st["gms"].get(team)
    ctx = st["open"].get(str(year)) or {}
    curve = ctx.get("curve") or []
    if gm is None or not curve:
        return True
    have = (ctx.get("portal_left") or {}).get(team, asking * 3)
    worth = gm_price(gm, curve, getattr(entry, "quality", None) or 0.5, team, pkey(entry.player_card), year,
                     "portal", young=getattr(entry.player_card, "year", "") in YOUNG) * position_value(
                         entry.position, team, year, _pos_view(st, team, year))
    return asking <= have and worth >= GM_ACCEPT * asking


def portal_money_left(dynasty, team: str, year: int) -> Optional[float]:
    """What the GM has left for portal offers this year, or None before the
    GM has priced any."""
    ctx = state(dynasty)["open"].get(str(year)) or {}
    left = ctx.get("portal_left") or {}
    return left.get(team)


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


#: Draft slots. The first pick is paid what the market pays a player better
#: than DRAFT_SLOT_TOP of the league at her position, the last pick what it
#: pays one at DRAFT_SLOT_LOW, and no slot is more than DRAFT_SLOT_CAP of the
#: drafting program's budget.
DRAFT_SLOT_TOP, DRAFT_SLOT_LOW, DRAFT_SLOT_CAP = 0.70, 0.20, 0.125


def draft_slot(st: dict, year: int, pick: int, total: int, team: str) -> float:
    ctx = st["open"].get(str(year)) or {}
    curve = ctx.get("curve") or []
    u = (pick - 1) / max(1, total - 1)
    slot = market_value(curve, DRAFT_SLOT_TOP + (DRAFT_SLOT_LOW - DRAFT_SLOT_TOP) * u)
    budget = ((ctx.get("plans") or {}).get(team) or {}).get("budget", 0)
    if budget:
        slot = min(slot, DRAFT_SLOT_CAP * budget)
    return float(_round_pay(slot))


def record_portal(dynasty, portal, year: int, world=None) -> None:
    """Book transfers as commitments on their new program's next pay sheet,
    log every player who went into the portal for money, and log why every
    portal player left and where she landed."""
    st = state(dynasty)
    log = []
    for e in getattr(portal, "entries", []):
        dst = e.committed_to if e.committed_to != e.origin_team else None
        row = {"player": e.player_name, "pid": getattr(e.player_card, "player_id", ""),
               "pos": e.position, "ovr": e.overall, "year": getattr(e.player_card, "year", ""),
               "from": e.origin_team, "to": dst, "reason": e.reason,
               "why": getattr(e, "reason_text", e.reason),
               "also": list(getattr(e, "also", []) or [])}
        if world is not None and dst:
            # She has already been added to her new depth chart.
            row["starts"] = bool(world.starts(e.overall, e.position, dst))
            d_old, d_new = world.miles(e.player_card, e.origin_team), world.miles(e.player_card, dst)
            if d_old is not None and d_new is not None:
                row["miles_was"], row["miles_now"] = int(round(d_old)), int(round(d_new))
        log.append(row)
    log.sort(key=lambda r: -r["ovr"])
    # Every year is kept, so past portals can be looked up by season.
    st.setdefault("portal_log", {})[str(year)] = log
    pending = st["pending"].setdefault(str(year), {})
    moves = []
    draft_total = sum(1 for e in getattr(portal, "entries", []) if getattr(e, "draft_pick", 0))
    for e in getattr(portal, "entries", []):
        dst = e.committed_to
        if dst and dst != e.origin_team:
            offer = (e.nil_offers or {}).get(dst, 0.0)
            gm = st["gms"].get(dst) or {}
            bid = getattr(e, "franchise_bids", {}).get(dst)
            if bid:
                # A booster paid the gap: only the GM's part is pay.
                offer = bid["gm"]
                _franchise_use(st, year, dst, pkey(e.player_card), how="transfer",
                               player=e.player_name, pos=e.position, ovr=int(e.overall),
                               q=round(getattr(e, "quality", 0.5) or 0.5, 3), price=int(bid["price"]),
                               gm=int(bid["gm"]), booster=int(bid["booster"]), origin=e.origin_team)
            pick = getattr(e, "draft_pick", 0)
            if pick:
                # Drafted after the portal: the slot sets her pay, no bargaining.
                slot = draft_slot(st, year, pick, draft_total, dst)
                pending.setdefault(dst, {})[pkey(e.player_card)] = {"amount": slot, "kind": "draft"}
                for row in log:
                    if row["player"] == e.player_name and row["from"] == e.origin_team and row["to"] == dst:
                        row["draft"], row["slot"] = pick, int(slot)
            elif offer > 0:
                pending.setdefault(dst, {})[pkey(e.player_card)] = {
                    "amount": offer * close_factor(gm), "kind": "transfer"}
        if dst and dst != e.origin_team:
            # The move goes on her card, so her page shows where she has been.
            card = e.player_card
            hist = getattr(card, "moves", None)
            if hist is None:
                hist = card.moves = []
            if not any(m.get("year") == year and m.get("to") == dst for m in hist):
                paid = (pending.get(dst) or {}).get(pkey(card)) or {}
                hist.append({"year": int(year), "from": e.origin_team, "to": dst,
                             "why": getattr(e, "reason_text", e.reason),
                             "how": "draft" if getattr(e, "draft_pick", 0) else
                                    "franchise" if getattr(e, "franchise_bids", {}).get(dst) else "offer",
                             "pick": int(getattr(e, "draft_pick", 0) or 0),
                             "pay": int(paid.get("amount", 0) or 0)})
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
    from engine.international_recruiting import is_international
    st = state(dynasty)
    pending = st["pending"].setdefault(str(year), {})
    bids = (st["open"].get(str(year)) or {}).get("franchise_bids") or {}
    for team, recruits in (signed or {}).items():
        gm = st["gms"].get(team) or {}
        bid = bids.get(team) or {}
        for r in recruits:
            if getattr(r, "is_walkon", False):
                continue  # An unsigned offer does not become a NIL commitment.
            amt = (nil_offers.get(team) or {}).get(getattr(r, "recruit_id", ""), 0.0)
            key = f"{r.recruit_id}|{r.first_name} {r.last_name}"
            if bid.get("recruit") == r.recruit_id:
                # A booster paid the gap: only the GM's part is pay.
                amt = bid["gm"]
                _franchise_use(st, year, team, key, how="recruit", player=f"{r.first_name} {r.last_name}",
                               pos=r.position, ovr=int(r.true_overall), stars=int(r.stars),
                               price=int(bid["price"]), gm=int(bid["gm"]), booster=int(bid["booster"]))
            if amt > 0:
                pending.setdefault(team, {})[key] = {"amount": amt * close_factor(gm), "kind": "recruit"}
            if is_international(r):
                network = st.setdefault("recruiting_networks", {}).setdefault(team, {})
                network[r.region] = min(5, network.get(r.region, 0) + 1)


# --- the franchise player ---------------------------------------------------------

def franchise_programs(dynasty, teams: Iterable[str], season=None,
                       budgets: Optional[Dict[str, float]] = None) -> set:
    """Programs that may add a franchise player this offseason: those at or
    under FRANCHISE_CUTOFF in the league's prestige order right now, and,
    when `budgets` are given, at or under it in the order of budgets too."""
    if FRANCHISE_CUTOFF <= 0:
        return set()
    out = {t for t in teams if prestige_rank(dynasty, t, season) <= FRANCHISE_CUTOFF}
    if budgets:
        import bisect
        vals = sorted(budgets.values())
        out = {t for t in out
               if (bisect.bisect_left(vals, budgets.get(t, 0)) + 0.5) / len(vals) <= FRANCHISE_CUTOFF}
    return out


def _franchise_add(st: dict, year: int, team: str, key: str, **row) -> None:
    row.update({"team": team, "key": key, "year": year})
    st["franchise"].setdefault(str(year), []).append(row)
    st["franchise_deals"].setdefault(team, {})[key] = {
        "booster": row.get("booster", 0), "since": year, "how": row.get("how"),
        "player": row.get("player"), "pos": row.get("pos")}


def _franchise_use(st: dict, year: int, team: str, key: str, **row) -> None:
    """A booster's offer landed its player: the program's one for this year."""
    ctx = st["open"].get(str(year)) or {}
    used = ctx.setdefault("franchise_used", {})
    if team in used:
        return
    used[team] = row.get("how")
    _franchise_add(st, year, team, key, **row)


def _franchise_open(st: dict, year: int) -> List[str]:
    """Programs that still have this offseason's franchise player to use."""
    ctx = st["open"].get(str(year)) or {}
    used = ctx.get("franchise_used") or {}
    return [t for t in ctx.get("franchise_ok") or [] if t not in used]


def franchise_portal_offers(dynasty, portal, year: int, world, human: str = "") -> int:
    """Boosters at the smaller programs go after one portal player each.

    Run after the first round of offers and before the players choose. A
    program picks the best player in the portal who would be the best it
    has at her position, who fits its scheme, and whose price (what she is
    asking, or a little over the best offer she holds) is more than its
    general manager can pay. The GM pays what the portal money allows and
    the booster pays the rest. The user's program only does this for a
    player the head coach already offered. Returns offers made."""
    st = state(dynasty)
    ctx = st["open"].get(str(year)) or {}
    curve = ctx.get("curve") or []
    left = ctx.setdefault("portal_left", {})
    teams = _franchise_open(st, year)
    if not teams or not curve or world is None:
        return 0
    from .motivation import portal_score, recruit_core
    order = sorted(teams)
    fo.srng("franchise-portal", _seed(dynasty), year).shuffle(order)
    chased: Dict[int, int] = {}
    made = 0
    for team in order:
        best = None
        tops = {}
        for pos, rows in world.depth.get(team, {}).items():
            tops[pos] = max((o for o, _ in rows), default=0.0)
        for e in portal.get_available():
            if e.origin_team == team or chased.get(id(e), 0) >= FRANCHISE_CROWD:
                continue
            if team == human and team not in e.offers:
                continue
            q = getattr(e, "quality", 0.5) or 0.5
            if q < FRANCHISE_MIN_Q or e.overall <= tops.get(e.position, 0.0):
                continue
            if world.scheme(e.player_card, team) < FRANCHISE_MIN_FIT:
                continue
            others = [a for t, a in (e.nil_offers or {}).items() if t != team]
            price = max(e.asking or 0.0, FRANCHISE_OVER * max(others, default=0.0))
            have = max(0.0, left.get(team, 0.0)) + (e.nil_offers or {}).get(team, 0.0)
            if price <= have or price <= 0:
                continue          # the general manager can afford her without help
            if best is not None and (e.overall, e.player_name) <= (best[0].overall, best[0].player_name):
                continue
            # A booster does not bid on a player who would not come anyway.
            top = max(max(others, default=0.0), price)
            rivals = [portal_score(e, t, world, a, top, 0.0)
                      for t, a in (e.nil_offers or {}).items() if t != team]
            if rivals and portal_score(e, team, world, price, top, 0.0) < max(rivals) - FRANCHISE_REACH:
                continue
            best = (e, price, have)
        if best is None:
            continue
        e, price, have = best
        price = float(_round_pay(price))
        if team not in e.offers:
            portal.make_offer(team, e, nil_amount=price)
        e.nil_offers[team] = price
        left[team] = 0.0
        if not hasattr(e, "franchise_bids") or e.franchise_bids is None:
            e.franchise_bids = {}
        e.franchise_bids[team] = {"price": price, "gm": float(have), "booster": price - have}
        chased[id(e)] = chased.get(id(e), 0) + 1
        made += 1
    return made


def franchise_recruit_offers(dynasty, boards: dict, nil_offers: Dict[str, Dict[str, float]],
                             pool: list, year: int, world) -> int:
    """Boosters at the smaller programs go after one recruit each.

    Run after every program has made its offers and before signing. A
    program that has not used this offseason's franchise player picks the
    best recruit on its own board with FRANCHISE_MIN_STARS or more who fits
    its scheme and whose best offer elsewhere is more than its own general
    manager offered. The booster raises the offer to a little over that.
    Changes `nil_offers` in place. Returns offers made."""
    st = state(dynasty)
    ctx = st["open"].get(str(year)) or {}
    teams = [t for t in _franchise_open(st, year) if t in boards]
    if not teams or world is None:
        return 0
    bids = ctx.setdefault("franchise_bids", {})
    by_id = {r.recruit_id: r for r in pool}
    top_offer: Dict[str, float] = {}
    for team, offers in nil_offers.items():
        for rid, amt in (offers or {}).items():
            if amt > top_offer.get(rid, 0.0):
                top_offer[rid] = amt
    from .motivation import recruit_core
    max_nil = max(top_offer.values(), default=1.0) * FRANCHISE_OVER
    order = sorted(teams)
    fo.srng("franchise-recruit", _seed(dynasty), year).shuffle(order)
    chased: Dict[str, int] = {}
    made = 0
    for team in order:
        mine = nil_offers.setdefault(team, {})
        best = None
        for rid in getattr(boards[team], "offered", []) or []:
            r = by_id.get(rid)
            if r is None or r.signed or r.committed_to or r.stars < FRANCHISE_MIN_STARS:
                continue
            if chased.get(rid, 0) >= FRANCHISE_CROWD:
                continue
            if world.scheme(r, team) < FRANCHISE_MIN_FIT:
                continue
            own = mine.get(rid, 0.0)
            price = FRANCHISE_OVER * top_offer.get(rid, 0.0)
            if price <= own or top_offer.get(rid, 0.0) <= own:
                continue          # nobody is outbidding the general manager
            rank = (r.stars, r.true_overall, rid)
            if best is not None and rank <= best[0]:
                continue
            # A booster does not bid on a recruit who would not come anyway.
            rivals = [recruit_core(r, t, world, (nil_offers.get(t) or {}).get(rid, 0.0), max_nil)
                      for t in r.offers if t != team]
            if rivals and recruit_core(r, team, world, price, max_nil) < max(rivals) - FRANCHISE_REACH:
                continue
            best = (rank, r, price, own)
        if best is None:
            continue
        _, r, price, own = best
        price = float(_round_pay(price))
        mine[r.recruit_id] = price
        bids[team] = {"recruit": r.recruit_id, "price": price, "gm": float(own),
                      "booster": price - own}
        chased[r.recruit_id] = chased.get(r.recruit_id, 0) + 1
        made += 1
    return made


def franchise_rows(dynasty, year: Optional[int] = None) -> List[dict]:
    """Franchise players added in one offseason, or every one still on a
    booster deal when no year is given."""
    st = state(dynasty)
    if year is not None:
        rows = [dict(r) for r in st["franchise"].get(str(year), [])]
    else:
        rows = [dict(d, team=team, key=key) for team, deals in st["franchise_deals"].items()
                for key, d in deals.items()]
    rows.sort(key=lambda r: (-r.get("booster", 0), r.get("team", "")))
    return rows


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


def fire_sc(dynasty, team: str, year: int, by: str = "you") -> dict:
    """The head coach fires her S&C coach. Once a year, like the GM. The
    program owes the buyout (half her salary for each year left) from its
    coaching payroll. The seat stays open until the head coach hires from
    the S&C market; if it is still open when the next season starts, the
    market fills it (fill_open_sc)."""
    st = state(dynasty)
    if st["user_fired_sc"].get(str(year)) == team:
        raise ValueError("You already fired a strength and conditioning coach this year.")
    sc = st["scs"].get(team)
    if sc is None:
        raise ValueError("This program has no strength and conditioning coach to fire.")
    fo.ensure_sc_pay(sc, team, (getattr(dynasty, "team_prestige", {}) or {}).get(team, 50), year)
    owed = fo.sc_buyout_owed(sc)
    _sc_leaves(st, team, sc, year, "fired")
    sc["fired"] = sc.get("fired", 0) + 1
    if sc.get("history"):
        sc["history"][-1]["buyout"] = owed
    st["sc_pool"].append(sc)
    st["sc_open"][team] = int(year)
    st["user_fired_sc"][str(year)] = team
    _event(st, year, kind="sc_fired", team=team, sc=fo.sc_name(sc), id=sc["id"],
           why="fired by the head coach", by=by, buyout=owed)
    return {"fired": fo.sc_name(sc), "buyout": owed, "seat_open": True}


def _sc_board(dynasty, team: str, year: int) -> List[dict]:
    """Newly available S&C coaches for the human's hire page this year.
    Drawn once a year and kept, so the page shows the same names."""
    st = state(dynasty)
    board = st["sc_board"].get(team)
    if not board or board.get("year") != int(year):
        seed = _seed(dynasty)
        p = (getattr(dynasty, "team_prestige", {}) or {}).get(team, 50)
        cards = [fo.new_sc(f"{seed}:{team}:{year}:board:{i}",
                           max(20, min(95, p - 20 + (i * 41) % 40)), year) for i in range(SC_BOARD_NEW)]
        board = st["sc_board"][team] = {"year": int(year), "cards": cards}
    return board["cards"]


def sc_candidates(dynasty, team: str, year: int) -> List[dict]:
    """Who the human can hire as S&C coach: newly available coaches, free
    agents (S&C coaches let go, not renewed or fired, the one just fired
    here excepted), and working S&C coaches with a good name at a program
    well below this one, the same rule the AI market uses for hiring one
    away. Only S&C cards: a general manager is never a candidate."""
    st = state(dynasty)
    prestige = getattr(dynasty, "team_prestige", {}) or {}
    p = prestige.get(team, 50)
    rows = []

    def add(sc, source, from_team=None):
        if not fo.is_sc(sc):
            return
        hist = sc.get("history") or []
        if hist and hist[-1].get("team") == team and hist[-1].get("to") is not None:
            return   # a program does not rehire the one it just let go
        rows.append({"card": sc, "source": source, "from_team": from_team,
                     "asking": fo.sc_salary(sc, p, team, year),
                     "reputation": round(fo.sc_reputation(sc)),
                     "line_points": round(fo.sc_line_results(sc), 2),
                     "injury_edge_pct": round(100 * fo.sc_injury_edge(sc)),
                     "record_share": fo.sc_record_share(sc)})

    free = sorted((s for s in st["sc_pool"] if fo.is_sc(s) and s.get("age", 45) < 62),
                  key=lambda s: (-fo.sc_reputation(s), s["id"]))[:SC_BOARD_FREE]
    for s in free:
        add(s, "free agent")
    for s in _sc_board(dynasty, team, year):
        add(s, "new to the market")
    here = prestige_rank(dynasty, team)
    working = [(other, s) for other, s in sorted(st["scs"].items())
               if other != team and fo.is_sc(s) and s.get("age", 45) < 60
               and fo.sc_reputation(s) >= SC_MOVE_UP_REP
               and year - int(s.get("since", year)) >= SC_MOVE_UP_SEASONS
               and here - prestige_rank(dynasty, other) >= SC_MOVE_UP_GAP]
    working.sort(key=lambda t: (-fo.sc_reputation(t[1]), t[1]["id"]))
    for other, s in working[:SC_BOARD_WORKING]:
        add(s, "working", other)
    rows.sort(key=lambda r: (-(fo.sc_overall(r["card"]) + 0.35 * r["reputation"]), r["card"]["id"]))
    return rows


def hire_sc(dynasty, team: str, sc_id: str, year: int) -> dict:
    """The head coach hires an S&C coach into her open seat, at the
    coach's asking salary, on the coaches' contract model. One hired from
    another program leaves a seat there, filled from the market."""
    st = state(dynasty)
    if team in st["scs"]:
        raise ValueError("The seat is not open. Fire your strength and conditioning coach first.")
    row = next((r for r in sc_candidates(dynasty, team, year) if r["card"]["id"] == sc_id), None)
    if row is None:
        raise ValueError("That strength and conditioning coach is not available.")
    sc = row["card"]
    p = (getattr(dynasty, "team_prestige", {}) or {}).get(team, 50)
    how = "hired"
    if row["source"] == "working":
        old = row["from_team"]
        _sc_leaves(st, old, sc, year, f"moved up to {team}")
        how = f"hired away from {old}"
        _event(st, year, kind="sc_moved", team=team, sc=fo.sc_name(sc), id=sc_id, old=old)
        _fill_sc_vacancies(dynasty, [old], year, why="her coach was hired away")
    elif row["source"] == "free agent":
        st["sc_pool"] = [s for s in st["sc_pool"] if s.get("id") != sc_id]
    else:
        board = st["sc_board"].get(team) or {}
        board["cards"] = [s for s in board.get("cards", []) if s.get("id") != sc_id]
    sc.update({"team": team, "since": int(year)})
    fo.sign_sc(sc, team, p, year)
    sc.setdefault("history", []).append({"team": team, "from": int(year), "to": None, "how": how})
    st["scs"][team] = sc
    st["sc_open"].pop(team, None)
    _event(st, year, kind="sc_hired", team=team, sc=fo.sc_name(sc), id=sc_id, how=how,
           why="hired by the head coach", salary=sc["salary"], years=sc["contract"])
    return {"hired": fo.sc_name(sc), "salary": sc["salary"], "years": sc["contract"],
            "how": how, "sc": fo.sc_view(sc, year)}


def fill_open_sc(dynasty, year: int) -> List[dict]:
    """A seat the head coach left open is filled from the market when the
    season starts, so no program plays a season without one."""
    st = state(dynasty)
    open_seats = [t for t in st["sc_open"] if t not in st["scs"]]
    hires = _fill_sc_vacancies(dynasty, open_seats, year, why="the seat was still open") if open_seats else []
    for t in list(st["sc_open"]):
        if t in st["scs"]:
            del st["sc_open"][t]
    return hires


def staff_payroll(dynasty, team: str) -> dict:
    """What the program pays its staff a year: every coach's salary and
    the S&C coach's. This is the coaching payroll, apart from the NIL
    budget the GM runs."""
    staff = (getattr(dynasty, "_coaching_staffs", {}) or {}).get(team) or {}
    coaches = sum(int(getattr(c, "contract_salary", 0) or 0) for c in staff.values())
    sc = state(dynasty)["scs"].get(team) or {}
    return {"coaches": coaches, "sc": int(sc.get("salary", 0) or 0),
            "total": coaches + int(sc.get("salary", 0) or 0)}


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
