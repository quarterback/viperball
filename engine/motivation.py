"""What a player cares about besides money.

Every player has a small motivation profile: five weights that add to one.

* money         the NIL money
* playing_time  being on the field
* scheme        playing in a scheme that suits her skills
* home          staying close to home (a few would rather get away)
* prestige      winning at a big program

The profile starts on the recruit, from the preference fields she already
has (engine/recruiting.py), goes onto her player card when she signs, and
is read again when she chooses a school in the portal and when she decides
each offseason whether to leave. A player from before this existed, or from
an old save, gets hers from a stream seeded on her own id and name, the same
every time.

Motivations move players, never ratings. Nothing here is read by the game
sim. Every draw comes from a stream of the player's own.

Three places use it:

* `recruit_score`: how much a recruit likes a school that offered.
* `portal_score`: how much a portal player likes a school that offered.
* `leave_decisions`: the one offseason decision to enter the portal, with
  its reasons. Money is one of them (the NIL whisperer in
  engine/nil_economy.py); the general manager can only answer that one.
"""
from __future__ import annotations

import random
from types import SimpleNamespace
from typing import Dict, Iterable, List, Optional

from .home_miles import miles as state_miles

DRIVERS = ("money", "playing_time", "scheme", "home", "prestige")

#: The weight of each driver for a player who cares an ordinary amount.
BASE = {"prestige": 0.30, "playing_time": 0.20, "scheme": 0.17, "home": 0.21, "money": 0.12}
#: How far one player's weights spread from the base (0 = all the same).
SHARP = 2.4
#: Home: share of players who would rather go away, and who do not care.
AWAY_SHARE = 0.08
INDIFFERENT_SHARE = 0.27
#: Lower rated recruits care more about getting on the field.
STAR_PT = {5: 0.80, 4: 0.90, 3: 1.00, 2: 1.15, 1: 1.25}
#: Higher rated recruits care more about the size of the program.
STAR_PRESTIGE = {5: 1.25, 4: 1.10, 3: 1.00, 2: 0.90, 1: 0.80}

LABEL = {
    "money": "the money",
    "playing_time": "playing time",
    "scheme": "a scheme that fits her",
    "home": "staying close to home",
    "away": "getting away from home",
    "prestige": "winning at a big program",
}
SHORT = {"money": "Money", "playing_time": "Playing time", "scheme": "Scheme fit",
         "home": "Close to home", "away": "Away from home", "prestige": "Big program"}

# Recruit and portal choice
NEAR_FULL, NEAR_ZERO = 100.0, 1300.0     # miles: full marks inside, none beyond
AWAY_FULL = 900.0                        # miles at which "away" is satisfied
FAR_SCORE = 30.0                         # every school, for a player from abroad
FIT_FULL = 0.045                         # recruiting_fit at which scheme fit is 0 or 100
STAKES_PT = 14.0                         # points off for a school where she would never play
STAKES_SCHEME = 10.0                     # points off for a scheme that does not suit her
STAKES_BELOW = 30.0                      # the score under which the points start coming off
CORE_SHARE = 0.86                        # the profile's share of a recruit's score
REASON_TILT = 2.0                        # a portal player weighs what she left over this much more

# The offseason decision to leave (yearly chance at ordinary interest)
PT_RATE = 0.70
SCHEME_RATE = 0.27
SCHEME_NEW_COACH = 1.8
HOME_RATE = 0.16
PROGRAM_RATE = 0.10
CARE_POWER = 1.3
LEAVE_CAP = 0.60
LOYALTY_DAMP = 0.6
HOMESICK_FROM, HOMESICK_FULL = 350.0, 1250.0

REASON_TEXT = {
    "seeking_playing_time": "Wanted more playing time",
    "scheme_fit": "The scheme did not fit her",
    "coaching_change": "Left after the coaching change",
    "closer_to_home": "Wanted to be closer to home",
    "nil_opportunity": "Wanted more money",
    "program_direction": "Wanted a stronger program",
    "fresh_start": "Wanted a fresh start",
    "graduate_transfer": "Graduate transfer",
}
REASON_DRIVER = {"seeking_playing_time": "playing_time", "scheme_fit": "scheme",
                 "coaching_change": "scheme", "closer_to_home": "home",
                 "nil_opportunity": "money", "program_direction": "prestige"}


def _clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def n_start(position: str) -> int:
    """Starters at a position, as the NIL side counts them."""
    from .roster_continuity import COLLEGE_DEPTH
    return max(1, round(COLLEGE_DEPTH.get(position, 4) * 0.5))


# --- the profile -----------------------------------------------------------------

def _ident(obj):
    pid = getattr(obj, "player_id", None) or getattr(obj, "recruit_id", "") or ""
    name = getattr(obj, "full_name", None) or getattr(obj, "name", "") or ""
    return pid, name


def _own(obj) -> random.Random:
    pid, name = _ident(obj)
    return random.Random(f"motivation:{pid}:{name}")


def _is_usa(obj) -> bool:
    country = getattr(obj, "hometown_country", None)
    if country is not None:
        return (country or "USA") == "USA"
    region = getattr(obj, "region", None)
    if region is not None:
        from .recruiting import _REGIONS
        return region in _REGIONS
    return True


def home_state_of(obj) -> str:
    st = getattr(obj, "hometown_state", None)
    if st is None:
        town = getattr(obj, "hometown", "") or ""
        st = town.split(",")[-1].strip() if "," in town else ""
    return st if _is_usa(obj) else ""


def _build(u: Dict[str, float], obj, stars: int) -> dict:
    """Weights from how much she cares about each driver (0 to 1 each)."""
    r = _own(obj)
    mode = r.random()
    u_scheme = r.random()
    if u.get("scheme") is None:
        u["scheme"] = u_scheme
    away = False
    home_factor = 1.0
    if not home_state_of(obj):
        home_factor = 0.15            # from abroad: every school is far
    elif mode < AWAY_SHARE:
        away, home_factor = True, 0.7
    elif mode < AWAY_SHARE + INDIFFERENT_SHARE:
        home_factor = 0.2
    w = {}
    for k in DRIVERS:
        w[k] = BASE[k] * (2.718281828 ** (SHARP * (_clamp(u.get(k, 0.5)) - 0.5)))
    w["home"] *= home_factor
    w["playing_time"] *= STAR_PT.get(int(stars or 3), 1.0)
    w["prestige"] *= STAR_PRESTIGE.get(int(stars or 3), 1.0)
    total = sum(w.values())
    out = {k: round(w[k] / total, 4) for k in DRIVERS}
    out["away"] = away
    return out


def profile_from_recruit(r) -> dict:
    """A recruit's profile, from the preference fields she already has."""
    stars = int(getattr(r, "stars", 3) or 3)
    pt_base = 0.05 if stars >= 4 else (0.15 if stars >= 3 else 0.25)
    u = {
        "money": (getattr(r, "prefers_nil", 0.045) - 0.01) / 0.07,
        "playing_time": getattr(r, "prefers_playing_time", pt_base) / pt_base - 0.5,
        "home": (getattr(r, "prefers_geography", 0.25) - 0.10) / 0.30,
        "prestige": 0.5 * ((getattr(r, "prefers_prestige", 0.4) - 0.20) / 0.40
                           + (getattr(r, "prefers_program_success", 0.3) - 0.15) / 0.30),
        "scheme": None,
    }
    return _build(u, r, stars)


def derive(obj) -> dict:
    """A profile for a player who never had one, from her own stream."""
    r = random.Random("motivation-u:%s:%s" % _ident(obj))
    u = {k: r.random() for k in DRIVERS}
    u["scheme"] = None
    stars = getattr(obj, "original_stars", 0) or getattr(obj, "potential", 3) or 3
    return _build(u, obj, stars)


def profile_of(obj) -> dict:
    """The profile of a recruit, a player card, a season player or a portal entry."""
    card = getattr(obj, "player_card", None)
    if card is not None:
        obj = card
    stored = getattr(obj, "motivation", None)
    if isinstance(stored, dict) and all(k in stored for k in DRIVERS):
        return stored
    if hasattr(obj, "prefers_playing_time") and hasattr(obj, "recruit_id"):
        return profile_from_recruit(obj)
    return derive(obj)


def top_drivers(profile: dict, n: int = 2) -> List[str]:
    """What she cares most about, strongest first, by how far each weight
    sits above an ordinary player's."""
    rel = {k: profile.get(k, BASE[k]) / BASE[k] for k in DRIVERS}
    order = sorted(DRIVERS, key=lambda k: (-rel[k], k))
    out = [order[0]]
    for k in order[1:n]:
        if rel[k] >= 1.15 and rel[k] >= 0.6 * rel[order[0]]:
            out.append(k)
    return ["away" if (k == "home" and profile.get("away")) else k for k in out]


def describe(profile: dict) -> str:
    """Plain words: 'Cares most about playing time and staying close to home.'"""
    tops = top_drivers(profile)
    text = "Cares most about " + " and ".join(LABEL[k] for k in tops) + "."
    rel = {k: profile.get(k, BASE[k]) / BASE[k] for k in DRIVERS}
    low = min(DRIVERS, key=lambda k: (rel[k], k))
    if rel[low] <= 0.45:
        little = {"money": "Money matters little to her.",
                  "playing_time": "She is willing to wait her turn.",
                  "scheme": "She will play in any scheme.",
                  "home": "She does not mind how far from home she plays.",
                  "prestige": "The size of the program matters little to her."}[low]
        text += " " + little
    return text


def bars(profile: dict) -> List[dict]:
    """The five weights for a small table on the site, largest first."""
    rows = [{"key": k, "label": SHORT["away" if (k == "home" and profile.get("away")) else k],
             "pct": int(round(100 * profile.get(k, 0)))} for k in DRIVERS]
    rows.sort(key=lambda r: -r["pct"])
    return rows


def care(profile: dict, driver: str) -> float:
    """How much more than an ordinary player she cares about a driver."""
    return profile.get(driver, BASE[driver]) / BASE[driver]


# --- the world a player looks at -------------------------------------------------

def _skills(obj):
    """An object recruiting_fit can read (true_ ratings and a position)."""
    if hasattr(obj, "true_speed"):
        return obj
    from .coach_recruiting_fit import ATTRS
    return SimpleNamespace(position=getattr(obj, "position", ""),
                           **{"true_" + a: getattr(obj, a, None) for a in ATTRS})


def _get(p, key, default=None):
    return p.get(key, default) if isinstance(p, dict) else getattr(p, key, default)


class World:
    """What every school looks like to a player: where it is, what its
    coaches want at her position, who is ahead of her and how big it is."""

    def __init__(self, states=None, prefs=None, rosters=None, prestige=None, budgets=None):
        self.states: Dict[str, str] = dict(states or {})
        self.prefs: Dict[str, dict] = dict(prefs or {})
        self.prestige: Dict[str, float] = dict(prestige or {})
        self.budgets: Dict[str, float] = dict(budgets or {})
        self._rank = self._ranks(self.prestige)
        self._money_rank = self._ranks(self.budgets)
        self.depth: Dict[str, Dict[str, list]] = {}
        for team, players in (rosters or {}).items():
            d = self.depth.setdefault(team, {})
            for p in players:
                if _get(p, "year", "") == "Graduate":
                    continue
                ovr = _get(p, "overall", None)
                if ovr is None:
                    continue
                d.setdefault(_get(p, "position", ""), []).append(
                    [float(ovr), _get(p, "year", "") in ("Freshman", "Sophomore")])

    @staticmethod
    def _ranks(values: Dict[str, float]) -> Dict[str, float]:
        """Each program's place in the league, 0 (lowest) to 100."""
        import bisect
        vals = sorted(values.values())
        return {t: 100.0 * (bisect.bisect_left(vals, p) + 0.5 * (bisect.bisect_right(vals, p)
                            - bisect.bisect_left(vals, p))) / max(1, len(vals))
                for t, p in values.items()}

    @classmethod
    def build(cls, dynasty, rosters, year: int, season=None, style_configs=None) -> "World":
        from . import nil_economy
        from .coach_recruiting_fit import recruiting_preferences
        teams = list(rosters)
        states = {t: nil_economy.home_state(t, dynasty, season) for t in teams}
        staffs = getattr(dynasty, "_coaching_staffs", {}) or {}
        styles = style_configs
        if styles is None:
            styles = dict(getattr(season, "style_configs", {}) or {})
            try:
                from .coach_school_continuity import planned_schools
                styles.update(planned_schools(dynasty, year))
            except Exception:
                pass
        prefs = {}
        for t in teams:
            try:
                prefs[t] = recruiting_preferences(staffs.get(t), styles.get(t))
            except Exception:
                prefs[t] = {}
        st = nil_economy.state(dynasty)
        plans = (st["open"].get(str(year)) or {}).get("plans") or {}
        budgets = {t: p.get("budget", 0) for t, p in plans.items()}
        if not budgets:
            for y in (year, year - 1):
                budgets = {t: b.get("budget", 0) for t, b in nil_economy.book(dynasty, y).items()}
                if budgets:
                    break
        return cls(states, prefs, rosters, nil_economy.prestige_map(dynasty, season), budgets)

    # distance
    def miles(self, obj, team: str) -> Optional[float]:
        return state_miles(home_state_of(obj), self.states.get(team, ""))

    def home(self, profile: dict, obj, team: str) -> float:
        d = self.miles(obj, team)
        if d is None:
            return FAR_SCORE
        if profile.get("away"):
            return 100.0 * _clamp(d / AWAY_FULL)
        return 100.0 * _clamp(1.0 - (d - NEAR_FULL) / (NEAR_ZERO - NEAR_FULL))

    # scheme
    def fit(self, obj, team: str) -> float:
        from .coach_recruiting_fit import recruiting_fit
        try:
            return recruiting_fit(_skills(obj), self.prefs.get(team) or {})
        except Exception:
            return 0.0

    def scheme(self, obj, team: str) -> float:
        """0 to 100. 50 is a school whose scheme asks nothing special of her position."""
        return 50.0 + 50.0 * _clamp(self.fit(obj, team) / FIT_FULL, -1.0, 1.0)

    # playing time
    def _ahead(self, team: str, position: str, overall: float, young_only=False, strict=False) -> int:
        rows = self.depth.get(team, {}).get(position, [])
        if strict:
            return sum(1 for o, y in rows if o > overall and (y or not young_only))
        return sum(1 for o, y in rows if o >= overall and (y or not young_only))

    def pt_recruit(self, overall: float, position: str, team: str) -> float:
        """A freshman's view: 100 if she starts at once, about 70 if the
        players ahead of her will be gone by her third year, low if she is
        buried behind players of her own age."""
        n = n_start(position)
        now = self._ahead(team, position, overall)
        if now < n:
            return 100.0
        later = self._ahead(team, position, overall, young_only=True)
        if later < n:
            return 75.0 - 8.0 * min(3, now - n)
        return max(5.0, 42.0 - 14.0 * (later - n))

    def pt_transfer(self, overall: float, position: str, team: str) -> float:
        """A transfer's view: she wants to play now."""
        n = n_start(position)
        better = self._ahead(team, position, overall, strict=True)
        if better < n:
            return 100.0
        return max(5.0, 50.0 - 18.0 * (better - n))

    def starts(self, overall: float, position: str, team: str) -> bool:
        return self._ahead(team, position, overall, strict=True) < n_start(position)

    def add(self, team: str, position: str, overall: float, young: bool = True) -> None:
        self.depth.setdefault(team, {}).setdefault(position, []).append([float(overall), young])

    def remove(self, team: str, position: str, overall: float) -> None:
        rows = self.depth.get(team, {}).get(position, [])
        for i, (o, _) in enumerate(rows):
            if o == float(overall):
                del rows[i]
                return

    def prestige_score(self, team: str, bonus: float = 0.0) -> float:
        """0 to 100: how big a program it is. Its prestige, its place in the
        league by prestige, and its place by budget, which moves more slowly
        than one season's record."""
        raw = self.prestige.get(team, 50)
        rank = self._rank.get(team, 50.0)
        if self._money_rank:
            v = 0.30 * raw + 0.30 * rank + 0.40 * self._money_rank.get(team, 50.0)
        else:
            v = 0.5 * raw + 0.5 * rank
        return _clamp((v + bonus) / 100.0) * 100.0


def money_score(amount: float, top: float) -> float:
    """0 to 100 on a log scale: ₳1,000 is nothing, the largest offer is 100."""
    import math
    if amount <= 1000 or top <= 1000:
        return 0.0
    return 100.0 * _clamp((math.log10(amount) - 3.0) / max(0.3, math.log10(top) - 3.0))


def _stakes(pt: float, scheme: float) -> float:
    """Points off for a school where she would never play or does not fit.
    Close to table stakes: it applies whatever else she cares about."""
    return (STAKES_PT * _clamp((STAKES_BELOW - pt) / STAKES_BELOW)
            + STAKES_SCHEME * _clamp((STAKES_BELOW - scheme) / STAKES_BELOW))


def recruit_parts(recruit, team: str, world: World, nil_offer: float = 0.0,
                  max_nil: float = 0.0, prestige_bonus: float = 0.0) -> dict:
    """The five scores (0 to 100) a school gets from a recruit."""
    profile = profile_of(recruit)
    return {
        "money": money_score(nil_offer, max_nil),
        "playing_time": world.pt_recruit(recruit.true_overall, recruit.position, team),
        "scheme": world.scheme(recruit, team),
        "home": world.home(profile, recruit, team),
        "prestige": world.prestige_score(team, prestige_bonus),
    }


def recruit_score(recruit, team: str, world: World, nil_offer: float, max_nil: float,
                  coach_score: float = 50.0, infra_score: float = 50.0,
                  success_wobble: float = 0.0, noise: float = 0.0,
                  prestige_bonus: float = 0.0) -> float:
    """How much a recruit likes a school that offered, 0 to 100."""
    profile = profile_of(recruit)
    parts = recruit_parts(recruit, team, world, nil_offer, max_nil, prestige_bonus)
    parts["prestige"] = _clamp((parts["prestige"] + 0.25 * success_wobble) / 100.0) * 100.0
    core = sum(profile[k] * parts[k] for k in DRIVERS)
    rest = (1.0 - CORE_SHARE) / 2.0
    score = (CORE_SHARE * core + rest * coach_score + rest * infra_score
             - _stakes(parts["playing_time"], parts["scheme"]) + noise)
    return max(0.0, min(100.0, score))


def recruit_core(recruit, team: str, world: World, nil_offer: float, max_nil: float) -> float:
    """A recruit's score for a school without the coaches, the facilities
    and chance: what a staff can work out about how much she wants them."""
    profile = profile_of(recruit)
    parts = recruit_parts(recruit, team, world, nil_offer, max_nil)
    return (sum(profile[k] * parts[k] for k in DRIVERS)
            - _stakes(parts["playing_time"], parts["scheme"]))


def portal_profile(entry) -> dict:
    """A portal player's profile, leaning on what she left over."""
    profile = dict(profile_of(entry))
    driver = REASON_DRIVER.get(getattr(entry, "reason", ""))
    if driver:
        profile[driver] = profile[driver] * REASON_TILT
        total = sum(profile[k] for k in DRIVERS)
        for k in DRIVERS:
            profile[k] = profile[k] / total
        if driver == "home":
            profile["away"] = False
    return profile


def portal_parts(entry, team: str, world: World, nil_amt: float = 0.0, max_nil: float = 0.0) -> dict:
    card = entry.player_card
    profile = portal_profile(entry)
    asking = getattr(entry, "asking", 0.0) or 0.0
    if asking > 0:
        money = min(100.0, 100.0 * nil_amt / asking)
    else:
        money = money_score(nil_amt, max_nil)
    return {
        "money": money,
        "playing_time": world.pt_transfer(entry.overall, entry.position, team),
        "scheme": world.scheme(card, team),
        "home": world.home(profile, card, team),
        "prestige": world.prestige_score(team),
    }


def portal_score(entry, team: str, world: World, nil_amt: float, max_nil: float,
                 noise: float = 0.0) -> float:
    profile = portal_profile(entry)
    parts = portal_parts(entry, team, world, nil_amt, max_nil)
    core = sum(profile[k] * parts[k] for k in DRIVERS)
    return core - _stakes(parts["playing_time"], parts["scheme"]) + noise


# --- the offseason decision to leave ---------------------------------------------

_YEAR_PT = {"Freshman": 0.6, "Sophomore": 0.85, "Junior": 1.0, "Senior": 0.8}
_YEAR_HOME = {"Freshman": 1.3, "Sophomore": 1.2, "Junior": 0.7, "Senior": 0.35}


def _games_last(card, prev_year: int) -> Optional[int]:
    for s in getattr(card, "career_seasons", []) or []:
        y = s.get("season_year") if isinstance(s, dict) else getattr(s, "season_year", None)
        if y == prev_year:
            return s.get("games_played") if isinstance(s, dict) else getattr(s, "games_played", None)
    return None


def pressures(card, team: str, world: World, *, quality: float = 0.5, depth_rank: int = 0,
              blocked: bool = True, games_share: Optional[float] = None,
              loss_rate: float = 0.5, new_coach: bool = False) -> Dict[str, float]:
    """Her yearly chance of leaving for each reason other than money."""
    profile = profile_of(card)
    year = getattr(card, "year", "")
    out: Dict[str, float] = {}

    # Playing time: she is not a starter and believes she should be playing.
    n = n_start(getattr(card, "position", ""))
    if depth_rank >= n:
        stars = getattr(card, "original_stars", 0) or 0
        # Her standing: a backup who would start at many other programs
        # expects to play; one near the bottom of the league knows her place.
        expect = _clamp((quality - 0.20) / 0.35)
        if stars >= 4:
            expect = max(expect, 0.6)
        path = 1.0 if blocked else 0.55
        played = 1.0
        if games_share is not None and games_share < 0.5:
            played = 1.2                     # she barely got on the field
        p = (PT_RATE * care(profile, "playing_time") ** CARE_POWER * expect * path
             * _YEAR_PT.get(year, 0.8) * played)
        if p > 0.004:
            out["seeking_playing_time"] = p

    # Scheme: the coaches coming in want other skills at her position.
    misfit = _clamp((45.0 - world.scheme(card, team)) / 35.0)
    if misfit > 0:
        p = SCHEME_RATE * care(profile, "scheme") ** CARE_POWER * misfit * (SCHEME_NEW_COACH if new_coach else 1.0)
        if p > 0.004:
            out["scheme_fit"] = p

    # Home: she cares, and she is far away.
    if not profile.get("away"):
        d = world.miles(card, team)
        if d is not None and d > HOMESICK_FROM:
            far = _clamp((d - HOMESICK_FROM) / (HOMESICK_FULL - HOMESICK_FROM))
            p = HOME_RATE * care(profile, "home") ** CARE_POWER * far * _YEAR_HOME.get(year, 0.8)
            if p > 0.004:
                out["closer_to_home"] = p

    # The program: she wants to win and it is losing.
    losing = _clamp((loss_rate - 0.5) / 0.4)
    if losing > 0 and quality >= 0.5:
        p = PROGRAM_RATE * care(profile, "prestige") ** CARE_POWER * losing * _clamp((quality - 0.3) / 0.5)
        if p > 0.004:
            out["program_direction"] = p
    return out


def team_context(cards: list) -> Dict[int, dict]:
    """Depth chart rank at her position and whether the players ahead of
    her will still be there, for every player on a roster. Keyed by id."""
    by_pos: Dict[str, list] = {}
    for c in cards:
        if getattr(c, "year", "") != "Graduate":
            by_pos.setdefault(c.position, []).append(c)
    out = {}
    for pos, group in by_pos.items():
        group.sort(key=lambda c: -c.overall)
        n = n_start(pos)
        for i, c in enumerate(group):
            staying = sum(1 for o in group[:i] if getattr(o, "year", "") != "Senior")
            out[id(c)] = {"depth_rank": i, "blocked": staying >= n}
    return out


def leave_decisions(cards: Dict[str, list], world: World, year: int, seed: str, *,
                    quality: Dict[int, float], team_records: Dict[str, tuple],
                    new_coach: Iterable[str] = (), retention: Optional[Dict[str, float]] = None,
                    player_retention: Optional[Dict[int, float]] = None,
                    skip: Iterable[int] = (),
                    lifer_keep: Optional[Dict[str, float]] = None) -> Dict[int, dict]:
    """Who enters the portal for a reason other than money, and why.

    One decision per player: her reasons each carry a chance, the chances
    combine, one draw from her own stream decides, and the largest reason is
    named as the main one. Returns id(card) -> {"reason", "also", "chance"}.
    """
    prev = year - 1
    new_coach = set(new_coach)
    retention = retention or {}
    player_retention = player_retention or {}
    skip = set(skip)
    lifer_keep = lifer_keep or {}
    out: Dict[int, dict] = {}
    for team in sorted(cards):
        roster = [c for c in cards[team] if getattr(c, "year", "") != "Graduate"]
        ctx = team_context(roster)
        games = [_games_last(c, prev) for c in roster]
        team_games = max([g for g in games if g is not None], default=0)
        w, l = team_records.get(team, (5, 5))
        loss_rate = l / max(1, w + l)
        for c, g in zip(roster, games):
            if id(c) in skip or getattr(c, "transfer_count", 0) >= 1:
                continue
            info = ctx.get(id(c), {})
            ps = pressures(c, team, world, quality=quality.get(id(c), 0.5),
                           depth_rank=info.get("depth_rank", 0), blocked=info.get("blocked", True),
                           games_share=(g / team_games) if (g is not None and team_games) else None,
                           loss_rate=loss_rate, new_coach=team in new_coach)
            if not ps:
                continue
            damp = max(0.25, 1.0 - LOYALTY_DAMP * float(getattr(c, "loyalty", 0.5) or 0))
            keep = min(0.95, retention.get(team, 0.0) + player_retention.get(id(c), 0.0)
                       + lifer_keep.get(team, 0.0))
            damp *= max(0.3, 1.0 - keep)
            stay = 1.0
            for p in ps.values():
                stay *= 1.0 - min(LEAVE_CAP, p * damp)
            chance = min(LEAVE_CAP, 1.0 - stay)
            pid, name = _ident(c)
            if random.Random(f"leave:{seed}:{year}:{team}:{pid}:{name}").random() >= chance:
                continue
            order = sorted(ps, key=lambda k: (-ps[k], k))
            out[id(c)] = {"reason": order[0],
                          "also": [k for k in order[1:] if ps[k] >= 0.5 * ps[order[0]]],
                          "chance": round(chance, 3),
                          "new_coach": team in new_coach and order[0] == "scheme_fit"}
    return out


def at_risk(cards: list, team: str, world: World, *, quality: Dict[int, float],
            loss_rate: float = 0.5, new_coach: bool = False, prev_year: Optional[int] = None,
            floor: float = 0.08) -> List[dict]:
    """Players on a roster who may leave for a reason other than money."""
    roster = [c for c in cards if getattr(c, "year", "") != "Graduate"]
    ctx = team_context(roster)
    rows = []
    for c in roster:
        if getattr(c, "transfer_count", 0) >= 1:
            continue
        info = ctx.get(id(c), {})
        ps = pressures(c, team, world, quality=quality.get(id(c), 0.5),
                       depth_rank=info.get("depth_rank", 0), blocked=info.get("blocked", True),
                       loss_rate=loss_rate, new_coach=new_coach)
        if not ps:
            continue
        damp = max(0.25, 1.0 - LOYALTY_DAMP * float(getattr(c, "loyalty", 0.5) or 0))
        stay = 1.0
        for p in ps.values():
            stay *= 1.0 - min(LEAVE_CAP, p * damp)
        chance = 1.0 - stay
        if chance < floor:
            continue
        main = max(ps, key=lambda k: (ps[k], k))
        rows.append({"name": getattr(c, "full_name", None) or getattr(c, "name", ""),
                     "pos": c.position, "ovr": int(c.overall), "year": getattr(c, "year", ""),
                     "reason": main, "why": RISK_TEXT.get(main, REASON_TEXT.get(main, main)),
                     "level": "High" if chance >= 0.22 else "Some", "chance": round(chance, 3)})
    rows.sort(key=lambda r: -r["chance"])
    return rows


RISK_TEXT = {
    "seeking_playing_time": "Wants to play and is behind the starters",
    "scheme_fit": "The scheme does not suit her",
    "closer_to_home": "A long way from home",
    "program_direction": "Wants to win and the program is losing",
}


# --- the offseason, as the app and the dynasty run it ----------------------------

def changed_coach(dynasty, teams: Iterable[str], year: int) -> set:
    """Programs whose head coach is not the one who coached last season."""
    from . import nil_economy
    prev = nil_economy.book(dynasty, year - 1)
    out = set()
    for t in teams:
        was = (prev.get(t) or {}).get("hc")
        now = nil_economy._hc_id(dynasty, t)
        if was and now and was != now:
            out.add(t)
    return out


def _live(dynasty, cards: Dict[str, list]) -> Dict[str, list]:
    retired = set(getattr(dynasty, "retired_programs", []) or [])
    return {t: [c for c in cs if getattr(c, "year", "") != "Graduate"]
            for t, cs in cards.items() if t not in retired}


def _lifer_keep(dynasty, cards: Dict[str, list], year: int) -> Dict[str, float]:
    """A lifer head coach (engine/lifer.py) keeps a little more of her roster:
    her lift is added to the team's hold on every player when the player
    weighs leaving for a reason other than money."""
    from .lifer import lift
    staffs = getattr(dynasty, "_coaching_staffs", {}) or {}
    out = {}
    for team in cards:
        hc = (staffs.get(team) or {}).get("head_coach")
        v = lift(hc, "retention", year, team)
        if v:
            out[team] = v
    return out


def offseason_decisions(dynasty, cards: Dict[str, list], year: int, season=None, *,
                        team_records: Optional[Dict[str, tuple]] = None,
                        retention: Optional[Dict[str, float]] = None,
                        stay: Iterable[int] = ()):
    """The world the players look at and who leaves for a reason other than
    money. `cards` are the offseason player cards by team. `stay` holds the
    ids of cards that do not leave this year (a franchise player a booster
    just paid to keep). Returns (world, decisions) for populate_portal."""
    from . import nil_economy
    live = _live(dynasty, cards)
    world = World.build(dynasty, live, year, season)
    decisions = leave_decisions(
        live, world, year, nil_economy._seed(dynasty),
        quality=nil_economy.quality_map(live), team_records=team_records or {},
        new_coach=changed_coach(dynasty, live, year), retention=retention, skip=stay,
        lifer_keep=_lifer_keep(dynasty, live, year))
    return world, decisions


def portal_world(dynasty, cards: Dict[str, list], year: int, season=None) -> World:
    """The world for portal offers and choices: this offseason's rosters
    without the graduates."""
    return World.build(dynasty, _live(dynasty, cards), year, season)


# --- what the head coach can see before offering ---------------------------------

def _fit_words(score: float) -> str:
    return "good scheme fit" if score >= 62 else ("poor scheme fit" if score < 40 else "ordinary scheme fit")


def _miles_words(d: Optional[float]) -> str:
    if d is None:
        return "from abroad"
    if d <= 60:
        return "home state"
    return f"{int(round(d, -1)):,} miles from home"


def recruit_outlook(recruit, team: str, world: World) -> str:
    """How a program looks to a recruit, in a few words: distance from her
    home, scheme fit and when she would play."""
    pt = world.pt_recruit(recruit.true_overall, recruit.position, team)
    when = ("would start at once" if pt >= 100 else
            "would start by her third year" if pt >= 50 else "buried on the depth chart")
    return f"{_miles_words(world.miles(recruit, team))}, {_fit_words(world.scheme(recruit, team))}, {when}"


def portal_outlook(entry, team: str, world: World) -> str:
    """How a program looks to a portal player, in a few words."""
    card = entry.player_card
    starts = world.starts(entry.overall, entry.position, team)
    return (f"{_miles_words(world.miles(card, team))}, {_fit_words(world.scheme(card, team))}, "
            f"{'would start' if starts else 'would not start'}")
