"""Coach money: coaching pools, market asks, automatic extensions, booster
gap fills, the promotion annuity and the internal first look.

Every program has a coaching pool, in bucks, that pays its head coach, its
coordinators, its position coaches and its strength and conditioning coach.
The pool is set from the program's prestige and home market the first time
the program is seen, moves toward the level its prestige calls for every
year after, and never falls below where it started.

A coach's salary ask works like a player's NIL ask: her standing (ratings,
record, reputation and honors) places her among the coaches who hold her
kind of job, and she asks what the coach at that place in the league is paid
now. The market therefore moves with what programs actually pay. A program
pays up to its cap for the seat, a share of its pool. A signed contract is
never repriced while it runs; only new deals, renewals and extensions are.

Head coaches earn automatic extensions after a season (conference title or
bowl win, playoff, deepest playoff round). A booster pays the gap when a
program in the upper half of the league cannot meet its head coach's ask.

Assistants build a promotion annuity: each season served adds to a balance
that compounds, more for coordinators than position coaches, more at a
winning program. The balance is her appeal for head coaching jobs.

When a seat opens, the program's own staff get the first look.

Saved in the dynasty's NIL state under "coach_money" (plain JSON) and on
each coach card under career_development["money"]. Saves without either
start empty. No draw here touches the carousel's random stream: every roll
is a stable stream keyed by the coach, the program and the year.
"""
from __future__ import annotations

import bisect
import math
from typing import Dict, Iterable, List, Optional, Tuple

from .coach_roles import POSITION_ROLES, POSITION_DISCIPLINE, stable_rng

VERSION = "vb-coach-money-v1"

# --- the coaching pool -------------------------------------------------------
POOL_MIN = 3_500_000        # the pool of the smallest program in the smallest market
POOL_MAX = 32_000_000       # the pool of the biggest program in the biggest market
POOL_W_PRESTIGE = 0.80      # weight of prestige in the pool score
POOL_W_MARKET = 0.20        # weight of the home market
PRESTIGE_LO, PRESTIGE_HI = 20.0, 80.0   # prestige read as 0 to 1 between these
POOL_SMOOTH = 0.5           # share of last year's pool kept (log scale) when it moves
POOL_IDENTITY = 0.5         # share of the program's NIL money identity used here

# Share of the pool each seat is meant to take, and how far over its share a
# program will go for the right coach (still limited by the room it has).
ROLE_SHARE = {"head_coach": 0.45, "oc": 0.10, "dc": 0.10, "stc": 0.05,
              "position": 0.035, "sc": 0.03}
ROLE_STRETCH = 1.25
ROOM_FLOOR = 0.80           # a seat can always be filled at this share of its share

# --- the market ---------------------------------------------------------------
OPEN_Q = (0.60, 1.10)       # opening contracts: share of the seat's share, by standing
PAY_FLOOR = 0.60            # a program pays at least this share of the seat's share:
                            # the same coach costs more at a bigger program
GREED = (0.92, 1.12)        # a coach's ask moves this much around the market price
MARKET_MIN_N = 8            # fewer contracts than this in a group: price from pools

# --- automatic head coach extensions -------------------------------------------
EXT_CONF_OR_BOWL = 1        # a conference title or a bowl win (not both)
EXT_PLAYOFF = 1             # a playoff appearance, on top
EXT_DEEP = {"semifinal": 2, "final": 3, "title": 5}   # deepest round, counted once
EXT_MAX_LEFT = 8            # most years a head coach can have left after extensions
EXT_RAISE = 0.05            # the least an extension raises her pay

# --- booster gap fills (head coaches only) --------------------------------------
# By place in the league's prestige order: the share of the program's head
# coach cap a booster will add on top. Programs in the lower half have none.
BOOSTER_TIERS = ((0.90, 1.00), (0.75, 0.60), (0.50, 0.35))
COUNTER_PREMIUM = 1.10      # to keep a head coach a bigger program wants, beat its price by this

# --- head coaches hired away ---------------------------------------------------
PURSUIT_REP = 62.0          # reputation a sitting head coach needs to be pursued
PURSUIT_SEASONS = 2         # seasons at her program first
PURSUIT_GAP = 8             # the pursuing program must be this much higher in prestige

# --- the promotion annuity -----------------------------------------------------
PROMOTION_ANNUITY = True
ANNUITY_RATE = {"oc": 1.0, "dc": 1.0, "stc": 0.75, "position": 0.5}
ANNUITY_GROWTH = 0.10       # the balance compounds by this each season served
ANNUITY_SUCCESS = 1.0       # a season's success (0 to 1) adds this share to the deposit
ANNUITY_BONUS = {"conference": 0.5, "playoff": 0.5, "champion": 1.0}
APPEAL_SCALE = 0.8          # appeal points for each unit of balance
APPEAL_CAP = 10.0           # the most appeal she can carry
APPEAL_HOT = 6.0            # appeal that puts a ready assistant on head coach lists

# --- the internal first look ---------------------------------------------------
INTERNAL_MARGIN = 4.0       # an insider gets the job within this of the best outsider,
INTERNAL_PCT = 0.75         # or when she beats this share of the outsiders the program could pay
INTERNAL_MIN_YEARS = 1      # seasons on the staff before she is looked at


def _clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def group(role: str) -> str:
    if role == "head_coach":
        return "head_coach"
    if role in ("oc", "dc"):
        return "coord"
    if role == "stc":
        return "stc"
    return "position"


def share(role: str) -> float:
    return ROLE_SHARE.get(role, ROLE_SHARE["position"])


# --- state --------------------------------------------------------------------

def state(dynasty) -> dict:
    from . import nil_economy as ne
    st = ne.state(dynasty)
    cm = st.get("coach_money")
    if not isinstance(cm, dict):
        cm = {}
        st["coach_money"] = cm
    for k in ("pools", "log", "boosted"):
        cm.setdefault(k, {})
    cm.setdefault("opened", False)
    return cm


def money(card) -> dict:
    """The money record on a coach card (career_development["money"])."""
    cd = getattr(card, "career_development", None)
    if not isinstance(cd, dict):
        cd = {}
        try:
            card.career_development = cd
        except Exception:
            pass
    m = cd.get("money")
    if not isinstance(m, dict):
        m = {}
        cd["money"] = m
    m.setdefault("log", [])
    return m


def booster_of(card) -> int:
    m = (getattr(card, "career_development", None) or {}).get("money") or {}
    return int(m.get("booster", 0) or 0)


def total_pay(card) -> int:
    return int(getattr(card, "contract_salary", 0) or 0) + booster_of(card)


def _log(dynasty, log_year: int, **row) -> None:
    state(dynasty)["log"].setdefault(str(log_year), []).append(row)


def _card_log(card, **row) -> None:
    m = money(card)
    m["log"].append(row)
    m["log"] = m["log"][-40:]


# --- prestige and the pool --------------------------------------------------------

def prestige_now(dynasty, season=None) -> Dict[str, float]:
    """Prestige as of now: the dynasty's, overlaid by the season's own
    per game prestige when a season is at hand."""
    from . import nil_economy as ne
    pm = dict(ne.prestige_map(dynasty, season))
    live = getattr(season, "team_prestige", None) if season is not None else None
    if isinstance(live, dict):
        pm.update(live)
    return pm


def prestige_norm(prestige: float) -> float:
    """Raw prestige read as 0 to 1, for when there is no league to rank in."""
    return _clamp((float(prestige) - PRESTIGE_LO) / (PRESTIGE_HI - PRESTIGE_LO))


def pool_from_place(place: float, market: str = "medium", ident: float = 0.0) -> float:
    """The pool a program's place in the prestige order (0 lowest, 1
    highest) and home market call for."""
    from .nil_economy import MARKET_SCORE
    score = _clamp(POOL_W_PRESTIGE * _clamp(place)
                   + POOL_W_MARKET * MARKET_SCORE.get(market, 0.4) + ident)
    return POOL_MIN * (POOL_MAX / POOL_MIN) ** score


def pool_target(prestige: float, market: str = "medium", ident: float = 0.0) -> float:
    """The same from raw prestige (used for position coach and S&C caps,
    which know only a program's prestige)."""
    return pool_from_place(prestige_norm(prestige), market, ident)


def places(prestige: Dict[str, float], teams: Iterable[str]) -> Dict[str, float]:
    """Each program's place in the league's prestige order, 0 to 1 (ties
    share the middle of their places)."""
    teams = list(teams)
    vals = sorted(float(prestige.get(t, 50)) for t in teams)
    out = {}
    for t in teams:
        p = float(prestige.get(t, 50))
        lo, hi = bisect.bisect_left(vals, p), bisect.bisect_right(vals, p)
        out[t] = (lo + 0.5 * (hi - lo)) / len(vals) if len(vals) > 1 else 0.5
    return out


def _target_for(dynasty, team: str, place: float) -> float:
    from . import nil_economy as ne
    return pool_from_place(place, ne.market_tier(team, dynasty),
                           POOL_IDENTITY * ne.identity(dynasty, team))


def active_teams(dynasty) -> List[str]:
    retired = set(getattr(dynasty, "retired_programs", []) or [])
    staffs = getattr(dynasty, "_coaching_staffs", {}) or {}
    return sorted(t for t in staffs if t not in retired)


def ensure_pools(dynasty, year: int, prestige: Optional[Dict[str, float]] = None,
                 teams: Optional[Iterable[str]] = None) -> Dict[str, int]:
    """Set this year's pool for every program, once a year. A new program's
    pool is its starting pool, from its place in the league's prestige order
    and its home market. After that the pool moves halfway (on a log scale)
    toward what its place calls for each year, so it grows when the program
    climbs, and it never falls below the start."""
    cm = state(dynasty)
    pm = prestige if prestige is not None else prestige_now(dynasty)
    league = active_teams(dynasty) or list(teams or [])
    place = places(pm, league)
    out = {}
    for team in sorted(teams if teams is not None else league):
        p = float(pm.get(team, 50))
        rec = cm["pools"].get(team)
        if rec is None:
            start = int(round(_target_for(dynasty, team, place.get(team, 0.5)), -3))
            rec = cm["pools"][team] = {"start": start, "by_year": {str(year): start},
                                       "prestige": {str(year): round(p, 1)}}
        elif str(year) not in rec["by_year"]:
            prev = pool(dynasty, team, year - 1)
            target = _target_for(dynasty, team, place.get(team, 0.5))
            moved = math.exp(POOL_SMOOTH * math.log(max(1, prev)) + (1 - POOL_SMOOTH) * math.log(target))
            rec["by_year"][str(year)] = int(round(max(rec["start"], moved), -3))
            rec.setdefault("prestige", {})[str(year)] = round(p, 1)
            for y in sorted(rec["by_year"], key=int)[:-15]:
                rec["by_year"].pop(y, None)
                rec["prestige"].pop(y, None)
        out[team] = rec["by_year"][str(year)]
    return out


def pool(dynasty, team: str, year: int) -> int:
    rec = state(dynasty)["pools"].get(team)
    if not rec:
        return int(pool_target(prestige_now(dynasty).get(team, 50)))
    by = rec["by_year"]
    if str(year) in by:
        return int(by[str(year)])
    earlier = [int(y) for y in by if int(y) <= year]
    return int(by[str(max(earlier))]) if earlier else int(rec["start"])


def committed(dynasty, team: str, staff: Optional[dict] = None, skip_role: Optional[str] = None) -> int:
    """What the pool pays now: every coach's salary (booster money is not
    pool money) and the S&C coach's."""
    from . import nil_economy as ne
    staff = staff if staff is not None else (getattr(dynasty, "_coaching_staffs", {}) or {}).get(team) or {}
    total = sum(int(getattr(c, "contract_salary", 0) or 0) for r, c in staff.items() if r != skip_role)
    sc = ne.sc_for(dynasty, team)
    if sc and isinstance(sc.get("salary"), int):
        total += sc["salary"]
    return total


# --- standing and the market ------------------------------------------------------

def appeal(card) -> float:
    """Her promotion annuity read as appeal for head coaching jobs."""
    if not PROMOTION_ANNUITY or getattr(card, "role", "") == "head_coach":
        return 0.0
    m = (getattr(card, "career_development", None) or {}).get("money") or {}
    bal = float((m.get("annuity") or {}).get("balance", 0.0))
    return min(APPEAL_CAP, APPEAL_SCALE * bal)


def standing(card, role: str) -> float:
    """What the market sees, 0 to about 110: her visible ratings, her name
    in the profession, her record once she has three seasons, her honors,
    and for an assistant looking at a head coaching job, her appeal."""
    from .coach_career import reputation
    seasons = int(getattr(card, "seasons_coached", 0) or 0)
    wp = float(getattr(card, "win_percentage", 0.5) or 0.0) if seasons >= 3 else 0.5
    honors = min(10.0, 2.0 * getattr(card, "championships", 0)
                 + 0.6 * getattr(card, "conference_titles", 0)
                 + 0.3 * getattr(card, "playoff_appearances", 0))
    s = (0.40 * getattr(card, "visible_score", 50) + 0.35 * reputation(card)
         + 0.15 * 100 * wp + honors)
    if role == "head_coach" and getattr(card, "role", "") != "head_coach":
        s += 0.5 * appeal(card)
    return s


def _interp(curve: List[float], pct: float) -> float:
    if not curve:
        return 0.0
    x = _clamp(pct) * (len(curve) - 1)
    i = int(x)
    if i >= len(curve) - 1:
        return curve[-1]
    return curve[i] + (curve[i + 1] - curve[i]) * (x - i)


class Market:
    """The coaching market for one offseason (or one season's opening),
    built from every contract in the league at that moment."""

    def __init__(self, dynasty, year: int, prestige: Optional[Dict[str, float]] = None,
                 staffs: Optional[Dict[str, dict]] = None):
        from . import nil_economy as ne
        self.d = dynasty
        self.year = int(year)
        self.pm = prestige if prestige is not None else prestige_now(dynasty)
        self.staffs = staffs if staffs is not None else (getattr(dynasty, "_coaching_staffs", {}) or {})
        self.cm = state(dynasty)
        self.seed = ne._seed(dynasty)
        self.human = ne._human(dynasty)
        self.refresh()

    def refresh(self) -> None:
        pays: Dict[str, List[float]] = {}
        stands: Dict[str, List[float]] = {}
        retired = set(getattr(self.d, "retired_programs", []) or [])
        for team, staff in self.staffs.items():
            if team in retired:
                continue
            for role, card in (staff or {}).items():
                g = group(role)
                pay = total_pay(card)
                if pay > 0:
                    pays.setdefault(g, []).append(float(pay))
                stands.setdefault(g, []).append(standing(card, role))
        self.pays = {g: sorted(v) for g, v in pays.items()}
        self.stands = {g: sorted(v) for g, v in stands.items()}

    def percentile(self, card, role: str) -> float:
        vals = self.stands.get(group(role)) or []
        if len(vals) < 2:
            return 0.5
        s = standing(card, role)
        lo, hi = bisect.bisect_left(vals, s), bisect.bisect_right(vals, s)
        return _clamp((lo + 0.5 * (hi - lo)) / len(vals))

    def prestige(self, team: str) -> float:
        return float(self.pm.get(team, 50))

    def pool(self, team: str) -> int:
        return pool(self.d, team, self.year)

    def cap(self, team: str, role: str, staff: Optional[dict] = None) -> int:
        """The most the program pays for this seat from its pool: up to
        ROLE_STRETCH times the seat's share, as far as the room left allows,
        but never under ROOM_FLOOR of the share."""
        p = self.pool(team)
        top = p * share(role) * ROLE_STRETCH
        staff = staff if staff is not None else self.staffs.get(team) or {}
        room = p - committed(self.d, team, staff, skip_role=role)
        return int(round(min(top, max(p * share(role) * ROOM_FLOOR, room)), -3))

    def floor(self, team: str, role: str, cap: Optional[int] = None) -> int:
        """The least the program pays anyone in the seat: PAY_FLOOR of the
        seat's share of its pool, never over the cap."""
        c = self.cap(team, role) if cap is None else cap
        return int(min(c, round(self.pool(team) * share(role) * PAY_FLOOR, -3)))

    def ask(self, card, role: str) -> int:
        """Her asking salary for this kind of job: the pay of the coach at
        her place in the league, moved a little by her own greed."""
        g = group(role)
        curve = self.pays.get(g) or []
        pct = self.percentile(card, role)
        if len(curve) >= MARKET_MIN_N:
            price = _interp(curve, pct)
        else:
            mid = pool_target(50) * share(role)
            price = mid * (OPEN_Q[0] + (OPEN_Q[1] - OPEN_Q[0]) * pct) * 1.4 ** (2 * pct - 1)
        r = stable_rng(f"{VERSION}:ask:{self.seed}:{getattr(card, 'coach_id', '')}:{role}:{self.year}")
        return int(round(price * r.uniform(*GREED), -3))

    # --- boosters ---
    def booster_room(self, team: str) -> int:
        """How much a booster will add to a head coach deal this offseason:
        a share of the head coach cap set by the program's place in the
        prestige order, times its GM's booster rating (0.5 to 1.5). Once a
        season per program."""
        from . import nil_economy as ne
        if team in (self.cm["boosted"].get(str(self.year)) or []):
            return 0
        rank = ne.prestige_rank(self.d, team)
        tier = next((s for floor, s in BOOSTER_TIERS if rank >= floor), 0.0)
        if tier <= 0:
            return 0
        gm = ne.gm_for(self.d, team) or {}
        boost = 0.5 + _clamp(float(gm.get("boosters", 50)) / 100.0)
        return int(round(self.pool(team) * share("head_coach") * ROLE_STRETCH * tier * boost, -3))

    def _use_booster(self, team: str) -> None:
        self.cm["boosted"].setdefault(str(self.year), []).append(team)
        for y in sorted(self.cm["boosted"], key=int)[:-6]:
            self.cm["boosted"].pop(y, None)

    def afford(self, team: str, role: str, card) -> bool:
        a = self.ask(card, role)
        c = self.cap(team, role)
        if a <= c:
            return True
        return role == "head_coach" and a - c <= self.booster_room(team)

    # --- contracts ---
    def _apply(self, card, team, role, salary, booster, years, kind, ask, extra=None) -> dict:
        card.contract_salary = int(salary)
        card.contract_years_remaining = int(years)
        card.contract_buyout = int((salary + booster) * years * 0.5)
        card.year_signed = self.year
        m = money(card)
        m["booster"] = int(booster)
        m["signed_year"] = self.year
        m["signed_team"] = team
        row = {"year": self.year, "kind": kind, "team": team, "role": role,
               "salary": int(salary), "booster": int(booster), "years": int(years), "ask": int(ask)}
        if extra:
            row.update(extra)
        _card_log(card, **row)
        return row

    def sign(self, card, team: str, role: str, years: int, kind: str = "hired",
             want: Optional[int] = None) -> dict:
        """A new deal: she is paid her ask up to the seat's cap. A head coach
        whose ask is over the cap has the gap paid by a booster when the
        program has one; anyone else takes the cap. `want` replaces the ask
        when a program has made her a set offer (hiring her away)."""
        a = self.ask(card, role) if want is None else int(want)
        c = self.cap(team, role)
        booster = 0
        if a <= c:
            salary = max(a, self.floor(team, role, c))
        else:
            salary = c
            if role == "head_coach":
                room = self.booster_room(team)
                if a - c <= room:
                    booster = a - c
        row = self._apply(card, team, role, salary, booster, years, kind, a)
        if booster:
            self._use_booster(team)
            _log(self.d, self.year, kind="booster", why="hire" if kind != "promotion" else "promotion",
                 team=team, coach=card.full_name, coach_id=card.coach_id, role=role,
                 salary=int(salary), booster=int(booster), ask=int(a))
        return row

    def renew(self, card, team: str, role: str, years: int) -> bool:
        """Her contract is up and both sides want to go on. She asks the
        market; the program pays up to its cap and, for a head coach, a
        booster pays the gap if it can. Otherwise she goes to the market."""
        a = self.ask(card, role)
        c = self.cap(team, role)
        if a <= c:
            self._apply(card, team, role, max(a, self.floor(team, role, c)), 0, years, "renewed", a)
            return True
        if role == "head_coach":
            room = self.booster_room(team)
            if a - c <= room:
                self._apply(card, team, role, c, a - c, years, "renewed", a)
                self._use_booster(team)
                _log(self.d, self.year, kind="booster", why="keep", team=team, coach=card.full_name,
                     coach_id=card.coach_id, role=role, salary=int(c), booster=int(a - c), ask=int(a))
                return True
        _card_log(card, year=self.year, kind="priced_out", team=team, role=role, ask=int(a), cap=int(c))
        _log(self.d, self.year, kind="priced_out", team=team, coach=card.full_name,
             coach_id=card.coach_id, role=role, ask=int(a), cap=int(c))
        return False

    def can_counter(self, home: str, card, need: int) -> bool:
        """Could her program pay `need` a year to keep her (pool up to the
        cap, the rest from a booster)?"""
        c = max(self.cap(home, "head_coach"), int(getattr(card, "contract_salary", 0) or 0))
        return need <= c or need - c <= self.booster_room(home)

    def counter(self, card, home: str, pursuer: str, need: Optional[int] = None) -> bool:
        """A bigger program wants her. Her program keeps her only by beating
        the price: her ask times COUNTER_PREMIUM (and, on the ladder, at
        least the other program's offer), from the pool up to the cap and the
        rest from a booster. Returns True when she stays."""
        if need is None:
            need = int(round(self.ask(card, "head_coach") * COUNTER_PREMIUM, -3))
        need = max(int(need), total_pay(card))
        c = max(self.cap(home, "head_coach"), int(getattr(card, "contract_salary", 0) or 0))
        years = max(int(getattr(card, "contract_years_remaining", 0) or 0), 4)
        if need <= c:
            self._apply(card, home, "head_coach", need, 0, years, "kept", need, {"pursuer": pursuer})
            _log(self.d, self.year, kind="kept", team=home, pursuer=pursuer, coach=card.full_name,
                 coach_id=card.coach_id, role="head_coach", salary=need, booster=0)
            return True
        room = self.booster_room(home)
        if need - c <= room:
            self._apply(card, home, "head_coach", c, need - c, years, "kept", need, {"pursuer": pursuer})
            self._use_booster(home)
            _log(self.d, self.year, kind="booster", why="counter", team=home, pursuer=pursuer,
                 coach=card.full_name, coach_id=card.coach_id, role="head_coach",
                 salary=int(c), booster=int(need - c), ask=int(need))
            return True
        return False


# --- opening contracts ----------------------------------------------------------

def open_books(dynasty, year: int, season=None) -> bool:
    """The first time the coaching money runs in a dynasty: set every
    program's starting pool and price the opening staffs from it (the seat's
    share of the pool, from 0.60 to 1.10 of it by the coach's standing among
    coaches in that kind of job). Years left are kept. Runs once."""
    cm = state(dynasty)
    if cm.get("opened"):
        return False
    pm = prestige_now(dynasty, season)
    ensure_pools(dynasty, year, pm)
    mk = Market(dynasty, year, pm)
    for team in active_teams(dynasty):
        p = mk.pool(team)
        for role, card in sorted(((dynasty._coaching_staffs or {}).get(team) or {}).items()):
            q = OPEN_Q[0] + (OPEN_Q[1] - OPEN_Q[0]) * mk.percentile(card, role)
            salary = int(round(p * share(role) * q, -3))
            years = int(getattr(card, "contract_years_remaining", 0) or 0) or 2
            card.contract_salary = salary
            card.contract_buyout = int(salary * years * 0.5)
            m = money(card)
            m["booster"] = 0
            m["signed_year"] = int(getattr(card, "year_signed", year) or year)
            m["signed_team"] = team
    cm["opened"] = True
    return True


def season_open(dynasty, year: int, season=None) -> None:
    """Called when a season starts: opening contracts the first time, and
    this year's pools for any program that has none yet."""
    open_books(dynasty, year, season)
    ensure_pools(dynasty, year, prestige_now(dynasty, season))


# --- automatic extensions ---------------------------------------------------------

def extension_years(rec: Optional[dict]) -> Tuple[int, List[str]]:
    """Years a head coach's contract grows after a season, and why: one for
    a conference title or a bowl win (one at most from the two), one for a
    playoff appearance, and for the deepest playoff round reached, two for a
    semifinal, three for a final, five for a national title."""
    if not rec:
        return 0, []
    n, why = 0, []
    if rec.get("conference_champion") or rec.get("bowl_win"):
        n += EXT_CONF_OR_BOWL
        why.append("conference title" if rec.get("conference_champion") else "bowl win")
    if rec.get("playoff"):
        n += EXT_PLAYOFF
        why.append("playoff")
    if rec.get("champion"):
        n += EXT_DEEP["title"]
        why.append("national title")
    elif rec.get("finalist"):
        n += EXT_DEEP["final"]
        why.append("final")
    elif rec.get("final_four"):
        n += EXT_DEEP["semifinal"]
        why.append("semifinal")
    return n, why


def apply_extensions(dynasty, market: Market, season_year: int,
                     teams: Optional[Iterable[str]] = None) -> List[dict]:
    """Extend every head coach who earned it last season. The added years
    come with a raise: from now on she is paid her market ask or five
    percent more than now, whichever is higher, never less than now. The
    pool pays up to the cap (or what she makes now, if that is more) and a
    booster pays any gap above it when the program has one; with no booster
    the raise stops at what the pool can pay."""
    out = []
    staffs = getattr(dynasty, "_coaching_staffs", {}) or {}
    for team in sorted(teams if teams is not None else active_teams(dynasty)):
        hc = (staffs.get(team) or {}).get("head_coach")
        hist = (getattr(dynasty, "team_histories", {}) or {}).get(team)
        rec = (getattr(hist, "season_records", {}) or {}).get(season_year) if hist else None
        if hc is None:
            continue
        m = money(hc)
        if (m.get("last_extension") or {}).get("season") == season_year:
            continue
        n, why = extension_years(rec)
        if n <= 0:
            continue
        before_years = int(hc.contract_years_remaining or 0)
        new_years = min(EXT_MAX_LEFT, before_years + n)
        added = new_years - before_years
        salary, booster = int(hc.contract_salary or 0), booster_of(hc)
        want = max(int(round((salary + booster) * (1 + EXT_RAISE), -3)), market.ask(hc, "head_coach"))
        cap = max(salary, market.cap(team, "head_coach"))
        new_salary = min(max(salary, want - booster), cap)
        gap = want - booster - new_salary
        new_booster = booster
        if gap > 0:
            room = market.booster_room(team)
            if room > 0:
                add = min(gap, room)
                new_booster += add
                market._use_booster(team)
                _log(dynasty, market.year, kind="booster", why="extension", team=team, coach=hc.full_name,
                     coach_id=hc.coach_id, role="head_coach", salary=int(new_salary),
                     booster=int(add), ask=int(want))
        hc.contract_years_remaining = new_years
        hc.contract_salary = int(new_salary)
        hc.contract_buyout = int((new_salary + new_booster) * new_years * 0.5)
        m["booster"] = int(new_booster)
        row = {"season": season_year, "year": market.year, "years": added, "earned": n,
               "reasons": why, "salary_before": salary + booster,
               "salary_after": int(new_salary + new_booster), "booster": int(new_booster)}
        m["last_extension"] = row
        _card_log(hc, kind="extension", team=team, role="head_coach", **row)
        _log(dynasty, market.year, kind="extension", team=team, coach=hc.full_name, coach_id=hc.coach_id,
             role="head_coach", **row)
        out.append(dict(row, team=team, coach_id=hc.coach_id))
    return out


# --- the promotion annuity ----------------------------------------------------------

def annuity_season(card, role: str, year: int, success: float, conference: bool = False,
                   playoff: bool = False, champion: bool = False) -> Optional[float]:
    """One season served as an assistant: the balance compounds by
    ANNUITY_GROWTH and takes a deposit of her kind's rate (coordinator 1,
    special teams 0.75, position coach 0.5) times one plus the season's
    success, plus the honors bonuses. Returns the new balance."""
    if role == "head_coach":
        return None
    kind = role if role in ANNUITY_RATE else ("position" if role in POSITION_ROLES else None)
    if kind is None:
        return None
    m = money(card)
    a = m.setdefault("annuity", {"balance": 0.0, "years": 0, "last": None})
    if a.get("last") is not None and int(a["last"]) >= int(year):
        return a["balance"]
    rate = ANNUITY_RATE[kind]
    deposit = rate * (1 + ANNUITY_SUCCESS * _clamp(success)
                      + ANNUITY_BONUS["conference"] * bool(conference)
                      + ANNUITY_BONUS["playoff"] * bool(playoff)
                      + ANNUITY_BONUS["champion"] * bool(champion))
    a["balance"] = round(float(a.get("balance", 0.0)) * (1 + ANNUITY_GROWTH) + deposit, 4)
    a["years"] = int(a.get("years", 0)) + 1
    a["last"] = int(year)
    return a["balance"]


# --- the internal first look ------------------------------------------------------

def feeders(role: str) -> Tuple[str, ...]:
    """Seats on the same staff whose holder is looked at first for a seat."""
    if role == "head_coach":
        return ("oc", "dc", "stc")
    if role in ("oc", "dc", "stc"):
        return tuple(r for r in POSITION_ROLES if POSITION_DISCIPLINE[r] == role)
    return ()


def insider_ok(card, role: str) -> bool:
    """An insider may be looked at for the seat: any coordinator for head
    coach; for a coordinator seat, a position coach of that side who
    qualifies or has three seasons teaching it."""
    from .coach_career import ensure
    from .coach_roles import qualifies, experience
    st = ensure(card)
    if sum((st.get("role_years") or {}).values()) + sum((st.get("legacy_role_years") or {}).values()) < INTERNAL_MIN_YEARS:
        return False
    if role == "head_coach":
        return card.role in ("oc", "dc", "stc")
    if qualifies(card, role, st):
        return True
    return POSITION_DISCIPLINE.get(card.role) == role and experience(card, card.role, st) >= 3


# --- new deals made in the carousel ------------------------------------------------

def settle_new(dynasty, market: Market, staffs: Dict[str, dict], hires: Optional[List[dict]] = None) -> List[dict]:
    """Price every contract the carousel signed this offseason that the
    money has not priced yet (portal hires, generated fills, alumni,
    position seats newly funded, S&C coaches moving into coaching): her ask,
    up to the seat's cap, and a booster's gap for a head coach."""
    reasons = {h.get("coach_id"): h.get("reason") for h in (hires or [])}
    rows = []
    for team in sorted(staffs):
        for role, card in sorted((staffs.get(team) or {}).items()):
            m = money(card)
            if int(getattr(card, "year_signed", 0) or 0) != market.year or m.get("signed_year") == market.year:
                continue
            years = int(card.contract_years_remaining or 0) or 2
            row = market.sign(card, team, role, years, kind=reasons.get(card.coach_id) or "hired")
            rows.append(dict(row, coach_id=card.coach_id))
            mv = (card.career_development or {}).get("moves") or []
            if mv and mv[-1].get("year") == market.year and mv[-1].get("to_team") == team:
                mv[-1]["salary"] = row["salary"] + row["booster"]
    by_id = {r["coach_id"]: r for r in rows}
    for h in hires or []:
        r = by_id.get(h.get("coach_id"))
        if r is not None and r["team"] == h.get("to_team"):
            h["salary"], h["booster"] = r["salary"], r["booster"]
    return rows


# --- views for the site --------------------------------------------------------------

REASON_WORDS = {"conference title": "conference title", "bowl win": "bowl win", "playoff": "playoff",
                "semifinal": "semifinal", "final": "final", "national title": "national title"}


def pool_view(dynasty, team: str, year: int) -> dict:
    """The program's coaching pool this year: where it started, this year's
    pool, what is committed to salaries and the room left. Booster money is
    shown apart; it is not pool money."""
    rec = state(dynasty)["pools"].get(team) or {}
    staff = (getattr(dynasty, "_coaching_staffs", {}) or {}).get(team) or {}
    p = pool(dynasty, team, year) if rec else 0
    com = committed(dynasty, team, staff)
    hist = [{"year": int(y), "pool": v} for y, v in sorted((rec.get("by_year") or {}).items(), key=lambda kv: int(kv[0]))]
    return {"start": int(rec.get("start", 0)), "pool": p, "committed": com, "room": p - com,
            "booster": sum(booster_of(c) for c in staff.values()), "history": hist, "has": bool(rec)}


def coach_row(card, year: int) -> dict:
    """Money facts for one coach: booster money on her deal and the
    extension her last season earned."""
    m = (getattr(card, "career_development", None) or {}).get("money") or {}
    ext = m.get("last_extension") or {}
    last = ext if ext.get("season") == year - 1 and ext.get("years", 0) > 0 else None
    return {"booster": int(m.get("booster", 0) or 0),
            "ext_years": int(last["years"]) if last else 0,
            "ext_why": ", ".join(REASON_WORDS.get(r, r) for r in last["reasons"]) if last else "",
            "appeal": round(appeal(card), 1)}


LOG_KINDS = ("poached", "coord_hired", "lateral", "upgrade", "stayed", "extension", "booster", "promotion",
             "kept", "priced_out")


def news(dynasty, year: Optional[int] = None, kinds: Iterable[str] = LOG_KINDS) -> Tuple[Optional[int], List[dict]]:
    """The coaching money news of one offseason (the latest when no year is
    given): extensions, booster gap fills, internal promotions, head coaches
    kept against a bigger program, and coaches priced out."""
    log = state(dynasty)["log"]
    if year is None:
        years = [int(y) for y, rows in log.items() if rows]
        year = max(years) if years else None
    if year is None:
        return None, []
    kinds = set(kinds)
    rows = [dict(r) for r in log.get(str(year), []) if r.get("kind") in kinds]
    order = {k: i for i, k in enumerate(LOG_KINDS)}
    rows.sort(key=lambda r: (order.get(r["kind"], 9), -(r.get("years") or 0), -(r.get("booster") or 0), r.get("team", "")))
    return year, rows


def career_moves(card) -> List[dict]:
    """Extensions, promotions, new deals and booster money from her card,
    newest first, for the coach page."""
    m = (getattr(card, "career_development", None) or {}).get("money") or {}
    return list(reversed(m.get("log") or []))
