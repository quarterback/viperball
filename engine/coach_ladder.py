"""The coaching ladder: sitting head coaches hired away by bigger programs.

Real college coaching is a tiered ladder. Small programs are proving
grounds, mid tier programs and coordinator jobs at power programs are
launchpads, and top tier head coaching jobs are destinations, where coaches
tend to stay. A head coach who wins above her program's means at a small
program is hired away by a bigger one, often within a few seasons.

Four career tracks are modelled:

1. Stair step climb: a sitting head coach is hired away by a program a step
   or more up the ladder (`run_head_searches`).
2. Hybrid climb: a coach with head coaching behind her, now a coordinator,
   is hired as a head coach.
3. Coordinator to head coach: an elite coordinator at a top program goes
   straight to a big head job, or is promoted in place when her head coach
   leaves (the internal first look in engine/coaching_portal.py).
4. Lateral step down: a small program head coach takes a coordinator job at
   a much bigger program because it pays more (`run_step_downs`).

The same overachievement measure (wins against the wins a program's
resources predict) ranks candidates for head jobs, decides firings and is
shown on the coach page.

Each coach card keeps, under career_development (plain JSON, old cards load
without them):
  "seasons": one row per season coached (school, conference, role, record,
             conference record, postseason, final poll rank, unit rank for
             assistants, expected wins), recorded each offseason.
  "moves":   one row per move (hired, hired away, promoted, stepped down,
             fired, retired, contract ended, stayed against an offer) with
             the track and the salary at the move.
No draw here touches the carousel's random stream: every roll is a stable
stream keyed by the year, the program and the coach.
"""
from __future__ import annotations

import heapq
from typing import Dict, Iterable, List, Optional, Tuple

from .coach_roles import POSITION_ROLES, POSITION_DISCIPLINE, stable_rng

VERSION = "vb-coach-ladder-v1"
LADDER = True               # False restores the old pursuit and firing rules

# --- tiers, by place in the league by coaching pool (0 smallest, 1 biggest) ---
TIER_LAUNCHPAD = 0.50
TIER_DESTINATION = 0.85
TIER_NAMES = {1: "proving ground", 2: "launchpad", 3: "destination"}

# --- expected wins from resources ---
# A program's resources are its place in the league's prestige order before
# the season (the prestige its coaching pool for that year was set from).
EXPECT_LO = 0.25            # the fixed line, for a league with too few records: the smallest program
EXPECT_SPAN = 0.50          # added for the biggest (so 0.25 to 0.75)

# --- the ladder value of a sitting head coach ---
LOOKBACK = 3                # seasons at her program that count
OVER_SCALE = 60.0           # points for each 1.0 of win share above expectation
RECORD_SCALE = 15.0         # points for each 1.0 of win share above .500 (none taken off below)
REP_SCALE = 0.25            # points for each point of reputation above 50
BREAKTHROUGH = {"champion": 10.0, "finalist": 7.0, "final_four": 5.0, "playoff": 4.0,
                "conference_champion": 4.0, "bowl_win": 1.5}
RECENCY = (1.0, 0.6, 0.3)   # weight of the latest season, the one before, and the one before that
                            # (for breakthroughs and for overachievement in the ladder value)
HOT_BAR = 2.0               # ladder value a sitting head coach needs to be pursued
LADDER_WEIGHT = 1.0         # share of the ladder value added to a program's score for her

# --- head coach searches ---
POACH_SEASONS = 2           # seasons at her program before she can be hired away
POACH_PLACE_GAP = 0.15      # the hiring program stands at least this far above hers
POACH_TRIES = 3             # candidates a program goes after before it settles
POACH_RAISE = 1.25          # a bigger program offers at least this times her pay now
POWER_COORD_BONUS = 0.0     # a coordinator at a destination program
POWER_COORD_APPEAL = 4.0    # appeal (or a hot head coach meter) she needs to be pursued
POWER_COORD_STAR = 9.0      # appeal that gets her pursued even when she is not looking
INSIDE_MARGIN = -4.0        # an insider must beat the best target by this much (negative) to be promoted instead

# --- will she stay? ---
STAY_MATCHED = 0.55         # stays when her program matches, before the gap
STAY_TIER = 0.20            # less for each tier the new program stands above
STAY_PLACE = 0.40           # and less for the gap in place
STAY_LIFER = 0.30           # ten seasons or more at her program (the lifer bonus)
STAY_ALMA = 0.15            # her own school
STAY_CONTENT = 0.15         # her ambition is already met where she is
STAY_UNMATCHED = 0.5        # without a match, only this share of her ties holds her
STAY_MIN, STAY_MAX = 0.05, 0.90

# --- a program that decides to upgrade ---
UPGRADE_MIN_TIER = 2        # launchpad and destination programs only
UPGRADE_SEASONS = 3         # seasons its head coach has had there
UPGRADE_UNDER = -0.05       # her recent win share at least this far under expectation
UPGRADE_EXTRA = 10.0        # the target's ladder value clears HOT_BAR by this much
UPGRADE_CHANCE = 0.50       # chance the program acts when all of that holds

# --- the lateral step down ---
LATERAL_CHANCE = 0.25       # chance a destination program's open coordinator seat looks down
LATERAL_PLACE_GAP = 0.40    # the program stands at least this far above hers
LATERAL_PAY = 1.10          # the coordinator job pays at least this times her pay now
LATERAL_ACCEPT = 0.60       # chance she takes it when it is offered

# --- destination jobs ---
DEST_RENEW_YEARS = 4        # a destination head coach whose deal ends is offered this many years
DEST_RENEW_UNDER = -0.05    # unless her recent win share is further than this under expectation

# --- firing, against expectation ---
FIRE_SEASONS = 3            # seasons at the program before she can be fired
FIRE_GAP = 0.12             # three season win share this far under expectation
FIRE_LAST_GAP = 0.05        # and the last season this far under
FIRE_SLOW_SEASONS = 4       # a long serving coach a little under expectation
FIRE_SLOW_GAP = 0.05
FIRE_SLOW_CHANCE = 0.30

TRACKS = {
    "stair_step": "stair step climb",
    "hybrid": "hybrid climb",
    "coordinator": "coordinator to head coach",
    "in_place": "promoted in place",
    "lateral": "lateral step down",
}

ROLE_WORDS = {"head_coach": "head coach", "oc": "offensive coordinator",
              "dc": "defensive coordinator", "stc": "special teams coordinator"}
ROLE_SHORT = {"head_coach": "HC", "oc": "OC", "dc": "DC", "stc": "STC", "sc": "S&C"}


def _clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def tier_of(place: float) -> int:
    return 3 if place >= TIER_DESTINATION else 2 if place >= TIER_LAUNCHPAD else 1


def tier_name(t: Optional[int]) -> str:
    return TIER_NAMES.get(t or 0, "")


def role_word(role: str) -> str:
    if role in POSITION_ROLES:
        return "position coach"
    return ROLE_WORDS.get(role, role)


def role_short(role: str) -> str:
    if role in POSITION_ROLES:
        return "Position"
    return ROLE_SHORT.get(role, role)


PEER_SHARE = 0.10           # neighbours in the prestige order that set a program's expectation
PEER_MIN = 4                # at least this many of them
PEER_MIN_TEAMS = 8          # fewer programs with a record than this: use the fixed line


def expected_share(place: float) -> float:
    """The fixed line, for when a league has too few records: EXPECT_LO
    plus EXPECT_SPAN times the place."""
    return EXPECT_LO + EXPECT_SPAN * _clamp(place)


def expected_map(dynasty, season_year: int, teams: Iterable[str]) -> Dict[str, float]:
    """Each program's expected win share for a season: the average win
    share that season of the programs nearest it in the prestige order
    before the season (PEER_SHARE of the league, at least PEER_MIN, not
    counting itself). It follows how this league actually plays, however
    steep the gap between big and small programs is."""
    teams = list(teams)
    key = (id(dynasty), "expect", int(season_year), len(teams))
    hit = _PLACE_CACHE.get(key)
    if hit is not None and hit[0] == tuple(teams):
        return hit[1]
    places = resource_places(dynasty, season_year, teams)
    share = {}
    for t in teams:
        h = (getattr(dynasty, "team_histories", {}) or {}).get(t)
        sr = (getattr(h, "season_records", {}) or {}).get(season_year) if h else None
        if sr and (sr.get("wins", 0) + sr.get("losses", 0)) > 0:
            share[t] = sr["wins"] / (sr["wins"] + sr["losses"])
    out = {}
    if len(share) < PEER_MIN_TEAMS:
        out = {t: expected_share(places.get(t, 0.5)) for t in teams}
    else:
        order = sorted(share, key=lambda t: (places.get(t, 0.5), t))
        k = max(PEER_MIN, int(round(PEER_SHARE * len(order))))
        pos = {t: i for i, t in enumerate(order)}
        for t in teams:
            if t not in pos:
                out[t] = expected_share(places.get(t, 0.5))
                continue
            i = pos[t]
            lo = max(0, min(i - k // 2, len(order) - k - 1))
            peers = [order[j] for j in range(lo, min(len(order), lo + k + 1)) if j != i][:k]
            out[t] = sum(share[p] for p in peers) / len(peers)
    _PLACE_CACHE[key] = (tuple(teams), out)
    return out


# --- card records ---------------------------------------------------------------

def _cd(card) -> dict:
    cd = getattr(card, "career_development", None)
    if not isinstance(cd, dict):
        cd = {}
        try:
            card.career_development = cd
        except Exception:
            pass
    return cd


def seasons_of(card) -> List[dict]:
    return list((getattr(card, "career_development", None) or {}).get("seasons") or [])


def moves_of(card) -> List[dict]:
    return list((getattr(card, "career_development", None) or {}).get("moves") or [])


def note_move(card, **row) -> dict:
    cd = _cd(card)
    moves = cd.setdefault("moves", [])
    moves.append(row)
    cd["moves"] = moves[-60:]
    return row


# --- league context for one season ---------------------------------------------------

def resource_places(dynasty, year: int, teams: Iterable[str]) -> Dict[str, float]:
    """Each program's place in the league's prestige order before a season
    (the prestige its coaching pool was set from for that year; the pool
    itself where that is missing)."""
    from . import coach_money as cm
    teams = list(teams)
    key = (id(dynasty), int(year), len(teams))
    hit = _PLACE_CACHE.get(key)
    if hit is not None and hit[0] == tuple(teams):
        return hit[1]
    recs = cm.state(dynasty)["pools"]
    pres = {t: ((recs.get(t) or {}).get("prestige") or {}).get(str(year)) for t in teams}
    if all(v is not None for v in pres.values()):
        out = cm.places({t: float(v) for t, v in pres.items()}, teams)
    else:
        out = cm.places({t: float(cm.pool(dynasty, t, year)) for t in teams}, teams)
    if len(_PLACE_CACHE) > 64:
        _PLACE_CACHE.clear()
    _PLACE_CACHE[key] = (tuple(teams), out)
    return out


def ladder_places(dynasty, year: int, teams: Iterable[str]) -> Dict[str, float]:
    """Each program's rung on the ladder: its place in the league by
    coaching pool for the year (0 smallest, 1 biggest). The pool is what a
    program can pay, and it moves slowly, so a small program that wins is
    still a small program the next offseason."""
    from . import coach_money as cm
    teams = list(teams)
    return cm.places({t: float(cm.pool(dynasty, t, year)) for t in teams}, teams)


_PLACE_CACHE: Dict[tuple, tuple] = {}
STATS: Dict[str, int] = {}   # counts from the searches, for scripts/coach_money_check.py


def _count(key: str, n=1) -> None:
    STATS[key] = STATS.get(key, 0) + int(n)


def season_context(dynasty, season_year: int, season=None, teams: Optional[Iterable[str]] = None) -> dict:
    """What a season row needs, for every program: conference, conference
    record, final poll rank, scoring ranks for each side, resource place."""
    teams = list(teams if teams is not None else (getattr(dynasty, "team_histories", {}) or {}).keys())
    conf_of = {}
    for name, conf in (getattr(dynasty, "conferences", {}) or {}).items():
        for t in getattr(conf, "teams", []) or []:
            conf_of[t] = name
    standings = getattr(season, "standings", {}) or {} if season is not None else {}
    rank = {}
    poll = season.get_latest_poll() if season is not None and hasattr(season, "get_latest_poll") else None
    if poll is not None:
        rank = {r.team_name: r.rank for r in poll.rankings}
    pf, pa = {}, {}
    for t in teams:
        rec = standings.get(t)
        sr = ((getattr(dynasty, "team_histories", {}) or {}).get(t))
        sr = (getattr(sr, "season_records", {}) or {}).get(season_year) if sr else None
        g = None
        if rec is not None:
            g = max(1, rec.wins + rec.losses + getattr(rec, "ties", 0))
            pf[t], pa[t] = rec.points_for / g, rec.points_against / g
        elif sr and sr.get("points_for") is not None:
            g = max(1, sr.get("wins", 0) + sr.get("losses", 0))
            pf[t], pa[t] = sr["points_for"] / g, sr["points_against"] / g
    off_rank = {t: i + 1 for i, t in enumerate(sorted(pf, key=lambda t: -pf[t]))}
    def_rank = {t: i + 1 for i, t in enumerate(sorted(pa, key=lambda t: pa[t]))}
    places = resource_places(dynasty, season_year, teams)
    expect = expected_map(dynasty, season_year, teams)
    rungs = ladder_places(dynasty, season_year, teams)
    out = {}
    for t in teams:
        rec = standings.get(t)
        out[t] = {"conference": conf_of.get(t, getattr(rec, "conference", "") if rec else ""),
                  "conf_wins": getattr(rec, "conf_wins", None) if rec else None,
                  "conf_losses": getattr(rec, "conf_losses", None) if rec else None,
                  "rank": rank.get(t), "off_rank": off_rank.get(t), "def_rank": def_rank.get(t),
                  "place": round(places.get(t, 0.5), 4), "n": len(teams),
                  "rung": round(rungs.get(t, 0.5), 4),
                  "expected": round(expect.get(t, expected_share(places.get(t, 0.5))), 4)}
    return out


def postseason_words(sr: dict) -> str:
    if not sr:
        return ""
    if sr.get("champion"):
        return "Won national title"
    if sr.get("finalist"):
        return "Lost in title game"
    if sr.get("final_four"):
        return "Lost in semifinal"
    if sr.get("playoff"):
        return "Lost in playoff"
    if sr.get("bowl"):
        name = sr.get("bowl_name") or "bowl"
        return f"Won {name}" if sr.get("bowl_win") else f"Lost {name}"
    if sr.get("bowl_win"):
        return "Won bowl"
    return ""


def record_season_row(card, role: str, team: str, season_year: int, sr: dict, ctx: dict) -> Optional[dict]:
    """One season coached, on her card. Once per season."""
    cd = _cd(card)
    rows = cd.setdefault("seasons", [])
    if any(r.get("year") == season_year for r in rows):
        return None
    c = ctx.get(team) or {}
    w, l = int(sr.get("wins", 0) or 0), int(sr.get("losses", 0) or 0)
    place = float(c.get("place", 0.5))
    side = role if role in ("oc", "dc", "stc") else POSITION_DISCIPLINE.get(role)
    unit = c.get("off_rank") if side == "oc" else c.get("def_rank") if side == "dc" else None
    row = {"year": season_year, "team": team, "conference": c.get("conference", ""), "role": role,
           "wins": w, "losses": l, "conf_wins": c.get("conf_wins"), "conf_losses": c.get("conf_losses"),
           "postseason": postseason_words(sr), "rank": c.get("rank"),
           "unit_rank": unit, "unit": "points scored" if side == "oc" else "points allowed" if side == "dc" else None,
           "expected_wins": round((w + l) * float(c.get("expected", expected_share(place))), 1),
           "place": round(place, 3),
           "tier": tier_of(float(c.get("rung", place))),
           "flags": [k for k in ("champion", "finalist", "final_four", "playoff", "conference_champion", "bowl_win")
                     if sr.get(k)]}
    rows.append(row)
    cd["seasons"] = rows[-60:]
    return row


# --- her record at a program -------------------------------------------------------

def hc_rows(card, team: str) -> List[dict]:
    """Her latest unbroken run of head coaching seasons at this program."""
    out = []
    for r in reversed(seasons_of(card)):
        if r.get("team") != team or r.get("role") != "head_coach":
            break
        if out and r.get("year") != out[-1]["year"] - 1:
            break
        out.append(r)
    return out


def hc_tenure(card, team: str, year: int) -> int:
    from .lifer import tenure
    return max(len(hc_rows(card, team)), tenure(card, team, year))


def _fallback_rows(dynasty, card, team, year, places, before: int, n: int) -> List[dict]:
    """Seasons she coached here before her card kept season rows: the
    program's records, newest first, from the season before `before`."""
    hist = (getattr(dynasty, "team_histories", {}) or {}).get(team)
    out = []
    for y in range(before - 1, before - 1 - n, -1):
        sr = (getattr(hist, "season_records", {}) or {}).get(y) if hist else None
        if not sr:
            break
        w, l = int(sr.get("wins", 0)), int(sr.get("losses", 0))
        teams = list((getattr(dynasty, "_coaching_staffs", {}) or {}).keys()) or [team]
        share = expected_map(dynasty, y, teams).get(team, expected_share(places.get(team, 0.5)))
        out.append({"year": y, "wins": w, "losses": l, "expected_wins": (w + l) * share,
                    "flags": [k for k in BREAKTHROUGH if sr.get(k)]})
    return out


def recent(dynasty, card, team, year, places) -> List[dict]:
    rows = hc_rows(card, team)[:LOOKBACK]
    more = min(LOOKBACK, hc_tenure(card, team, year)) - len(rows)
    if more > 0:
        before = rows[-1]["year"] if rows else year
        rows = rows + _fallback_rows(dynasty, card, team, year, places, before, more)
    return rows


def overachievement(rows: List[dict], weights: Optional[Tuple[float, ...]] = None) -> Optional[float]:
    """Win share above what the program's resources predict, over the rows
    (newest first), each season weighted by `weights` when given."""
    w = [(weights[i] if weights and i < len(weights) else (0.0 if weights else 1.0)) for i in range(len(rows))]
    g = sum(wi * (r["wins"] + r["losses"]) for wi, r in zip(w, rows))
    if g <= 0:
        return None
    return sum(wi * (r["wins"] - r["expected_wins"]) for wi, r in zip(w, rows)) / g


def ladder_value(dynasty, card, team, year, places) -> Tuple[float, dict]:
    """How a bigger program reads a sitting head coach: overachievement,
    recent postseason breakthroughs, record and reputation."""
    from .coach_career import reputation
    rows = recent(dynasty, card, team, year, places)
    over = overachievement(rows, RECENCY) or 0.0
    g = sum(r["wins"] + r["losses"] for r in rows)
    wp = sum(r["wins"] for r in rows) / g if g else 0.5
    brk = 0.0
    for i, r in enumerate(rows[:len(RECENCY)]):
        brk += RECENCY[i] * sum(BREAKTHROUGH.get(f, 0) for f in r.get("flags") or [])
    v = OVER_SCALE * over + brk + RECORD_SCALE * max(0.0, wp - 0.5) + REP_SCALE * (reputation(card) - 50)
    return v, {"over": round(over, 3), "breakthrough": round(brk, 1), "win_pct": round(wp, 3),
               "seasons": len(rows)}


def renews_at_destination(money, card, team: str, year: int) -> bool:
    """A destination is where coaches stay: when a destination program's
    head coach comes to the end of her deal and she is not clearly under
    its expectation (DEST_RENEW_UNDER), it offers her DEST_RENEW_YEARS more
    instead of letting her test the market."""
    teams = list((getattr(money.d, "_coaching_staffs", {}) or {}).keys())
    places = ladder_places(money.d, money.year, teams)
    if tier_of(places.get(team, 0.0)) < 3:
        return False
    over = overachievement(recent(money.d, card, team, year, places))
    return over is None or over >= DEST_RENEW_UNDER


def fires(dynasty, card, team, year, places) -> bool:
    """Fire a head coach only against her program's expectation: after
    three seasons there, when her three season win share is FIRE_GAP under
    what its resources predict and her last season FIRE_LAST_GAP under; or
    after five, a little under, three times in ten."""
    rows = recent(dynasty, card, team, year, places)
    if hc_tenure(card, team, year) < FIRE_SEASONS or not rows:
        return False
    over = overachievement(rows) or 0.0
    last = overachievement(rows[:1]) or 0.0
    if over < -FIRE_GAP and last < -FIRE_LAST_GAP:
        return True
    if hc_tenure(card, team, year) >= FIRE_SLOW_SEASONS and over < -FIRE_SLOW_GAP:
        return stable_rng(f"{VERSION}:fire:{year}:{team}:{card.coach_id}").random() < FIRE_SLOW_CHANCE
    return False


# --- head coach searches -----------------------------------------------------------

def track_for_hc(card, prev_role: str, from_team: str, to_team: str, internal: bool = False) -> Optional[str]:
    """The track a head coaching hire follows (call before appoint)."""
    from .coach_career import ensure
    if prev_role == "head_coach" and from_team and from_team != to_team:
        return "stair_step"
    if prev_role in ("oc", "dc", "stc"):
        if ensure(card).get("ever_head_coach"):
            return "hybrid"
        return "in_place" if internal else "coordinator"
    return None


def stay_chance(card, home, to, places, prestige, matched: bool, year: int) -> float:
    from .coaching import compute_hc_ambition
    gap_t = tier_of(places.get(to, 0.5)) - tier_of(places.get(home, 0.5))
    gap_p = places.get(to, 0.5) - places.get(home, 0.5)
    ties = (STAY_LIFER * (hc_tenure(card, home, year) >= 10)
            + STAY_ALMA * (getattr(card, "alma_mater", "") == home)
            + STAY_CONTENT * (compute_hc_ambition(card) <= prestige.get(home, 50)))
    if matched:
        p = STAY_MATCHED - STAY_TIER * gap_t - STAY_PLACE * gap_p + ties
    else:
        p = STAY_UNMATCHED * ties
    return _clamp(p, STAY_MIN if matched else 0.0, STAY_MAX)


def offer(money, team: str, role: str, card) -> Optional[int]:
    """What a program offers a coach it is hiring away: her ask, its floor
    for the seat, or POACH_RAISE times her pay now, whichever is most, up
    to its cap plus (for a head coach) its booster's room. None if it
    cannot beat her pay now."""
    from . import coach_money as cm
    now = cm.total_pay(card)
    want = max(money.ask(card, role), money.floor(team, role), int(round(now * POACH_RAISE, -3)))
    top = money.cap(team, role) + (money.booster_room(team) if role == "head_coach" else 0)
    pay = min(want, top)
    return pay if pay > now else None


def _insider_best(staff, team, prestige, money, rng, taken, open_roles):
    from .coach_money import feeders, insider_ok
    from .coaching_portal import _team_score_coach
    best = None
    for seat in feeders("head_coach"):
        c = staff.get(seat)
        if c is None or seat in open_roles or c.coach_id in taken or not insider_ok(c, "head_coach"):
            continue
        if not money.afford(team, "head_coach", c):
            continue
        s = _team_score_coach(c, "head_coach", prestige, rng)
        best = s if best is None else max(best, s)
    return best


def _hire_row(card, team, role, from_team, prev_role, reason, track, places, pay, booster, years, extra=None):
    from .coach_career import reputation
    row = {"coach_name": card.full_name, "coach_id": card.coach_id, "from_team": from_team,
           "to_team": team, "role": role, "previous_role": prev_role, "reputation": reputation(card),
           "reason": reason, "track": track, "former_player_id": getattr(card, "former_player_id", None),
           "salary": pay, "booster": booster, "years": years,
           "from_tier": tier_of(places.get(from_team, 0.0)) if from_team else None,
           "to_tier": tier_of(places.get(team, 0.0)),
           "development": card.development, "overall": card.overall}
    if extra:
        row.update(extra)
    return row


def _take(portal, coaching_staffs, card, from_team, from_role, team, role, money, kind, track,
          places, years, pay, year, taken, moved):
    """Move her: her old seat opens, she signs at her new program."""
    from .coach_career import appoint
    from . import coach_money as cm
    home = coaching_staffs.get(from_team) or {}
    if home.get(from_role) is card:
        del home[from_role]
        portal.add_vacancy(from_team, from_role)
    staff = coaching_staffs.setdefault(team, {})
    staff[role] = card
    if role in portal.vacancies.get(team, []):
        portal.vacancies[team].remove(role)
    card.team_name = team
    appoint(card, role)
    row = money.sign(card, team, role, years, kind=kind, want=pay)
    for e in portal.entries:
        if e.coach_id == card.coach_id:
            e.matched_to, e.matched_role = team, role
    taken.add(card.coach_id)
    moved.add(card.coach_id)
    hire = _hire_row(card, team, role, from_team, from_role, kind, track, places,
                     row["salary"], row["booster"], years)
    portal.hires.append(hire)
    note_move(card, year=year, kind=kind, team=from_team, role=from_role, to_team=team, to_role=role,
              salary=row["salary"] + row["booster"], years=years, track=track,
              from_tier=hire["from_tier"], to_tier=hire["to_tier"])
    cm._log(money.d, year, kind=kind, team=team, from_team=from_team, coach=card.full_name,
            coach_id=card.coach_id, role=role, from_role=from_role, salary=row["salary"],
            booster=row["booster"], years=years, track=track,
            from_tier=hire["from_tier"], to_tier=hire["to_tier"])
    return hire


def run_upgrades(portal, coaching_staffs, team_prestige, year, money, human_team="",
                 taken=None) -> List[dict]:
    """A launchpad or destination program whose head coach of UPGRADE_SEASONS
    or more is under its expectation (UPGRADE_UNDER), and that can pay a
    sitting head coach below it whose ladder value clears HOT_BAR plus
    UPGRADE_EXTRA, lets its head coach go (UPGRADE_CHANCE of the time) and
    opens the job for the head coach searches."""
    from .coaching_portal import CoachingPortalEntry
    from .coaching import get_acceptable_roles
    from . import coach_money as cm
    taken = taken if taken is not None else set()
    teams = list(coaching_staffs)
    places = ladder_places(money.d, money.year, teams)
    hot = []
    for other in teams:
        hc = coaching_staffs[other].get("head_coach")
        if other == human_team or hc is None or any(e.coach_id == hc.coach_id for e in portal.entries):
            continue
        if hc_tenure(hc, other, year) < POACH_SEASONS:
            continue
        v, _ = ladder_value(money.d, hc, other, year, places)
        if v >= HOT_BAR + UPGRADE_EXTRA:
            hot.append((places.get(other, 0.5), hc))
    made = []
    if not hot:
        return made
    for team in sorted(teams):
        tp = places.get(team, 0.5)
        hc = coaching_staffs[team].get("head_coach")
        if (team == human_team or hc is None or tier_of(tp) < UPGRADE_MIN_TIER
                or "head_coach" in portal.vacancies.get(team, [])
                or any(e.coach_id == hc.coach_id for e in portal.entries)):
            continue
        if hc_tenure(hc, team, year) < UPGRADE_SEASONS:
            continue
        over = overachievement(recent(money.d, hc, team, year, places))
        if over is None or over > UPGRADE_UNDER:
            continue
        if not any(op <= tp - POACH_PLACE_GAP and offer(money, team, "head_coach", c) is not None
                   for op, c in hot):
            continue
        if stable_rng(f"{VERSION}:upgrade:{year}:{team}").random() >= UPGRADE_CHANCE:
            continue
        portal.add_entry(CoachingPortalEntry(coach=hc, origin_team=team, reason="fired",
                                             year_entered=year, seeking_roles=get_acceptable_roles(hc)))
        portal.add_vacancy(team, "head_coach")
        note_move(hc, year=year, kind="fired", team=team, role="head_coach", why="replaced")
        cm._log(money.d, year, kind="upgrade", team=team, coach=hc.full_name, coach_id=hc.coach_id,
                role="head_coach", over=round(over, 3))
        made.append({"team": team, "coach_id": hc.coach_id, "over": round(over, 3)})
    return made


def run_head_searches(portal, coaching_staffs, team_prestige, year, money, human_team="",
                      taken=None) -> List[dict]:
    """Every open head coaching job at a computer program, biggest program
    first, looks up the ladder's rungs below it: sitting head coaches at
    programs at least POACH_PLACE_GAP lower whose ladder value clears
    HOT_BAR, and coordinators at destination programs with appeal. It
    scores them as it scores any candidate plus LADDER_WEIGHT of the ladder
    value (POWER_COORD_BONUS for a destination coordinator) and goes after
    the best it can pay, up to POACH_TRIES, unless one of its own staff is
    within INSIDE_MARGIN (then the internal first look promotes her). A
    sitting head coach's program can counter by matching the offer; she
    may still stay for her ties. A seat she leaves is searched in turn."""
    from .coaching_portal import _team_score_coach
    from .coach_career import seeks_hc, ensure
    from . import coach_money as cm
    taken = taken if taken is not None else set()
    moved: set = set()
    teams = [t for t in coaching_staffs]
    places = ladder_places(money.d, money.year, teams)
    made = []
    heap = []
    for t, roles in portal.vacancies.items():
        if "head_coach" in roles and t != human_team and t in coaching_staffs:
            heapq.heappush(heap, (-places.get(t, 0.5), t))
    searched = set()
    while heap:
        _, team = heapq.heappop(heap)
        if team in searched or "head_coach" not in portal.vacancies.get(team, []):
            continue
        searched.add(team)
        _count('tier%d_open' % tier_of(places.get(team, 0.5)), 1)
        tp = places.get(team, 0.5)
        prestige = team_prestige.get(team, 50)
        rng = stable_rng(f"{VERSION}:search:{year}:{team}")
        cands = []
        for other in sorted(coaching_staffs):
            if other in (team, human_team):
                continue
            staff = coaching_staffs[other]
            op = places.get(other, 0.5)
            hc = staff.get("head_coach")
            if (hc is not None and hc.coach_id not in taken and hc.coach_id not in moved
                    and op <= tp - POACH_PLACE_GAP and hc_tenure(hc, other, year) >= POACH_SEASONS
                    and not any(e.coach_id == hc.coach_id and e.reason != "pursued" for e in portal.entries)):
                v, info = ladder_value(money.d, hc, other, year, places)
                _count('v_pos', (info['over'] > 0))
                _count('hc_seen')
                _count('hc_hot', v >= HOT_BAR)
                if v >= HOT_BAR:
                    pay = offer(money, team, "head_coach", hc)
                    _count('no_offer', (pay is None))
                    if pay is not None:
                        s = _team_score_coach(hc, "head_coach", prestige, rng) + LADDER_WEIGHT * v
                        cands.append((s, hc.coach_id, hc, other, "head_coach", pay, info))
            if tier_of(op) == 3 and tier_of(tp) >= 2:
                for role in ("oc", "dc"):
                    c = staff.get(role)
                    if c is None or c.coach_id in taken or c.coach_id in moved:
                        continue
                    if not seeks_hc(c) and cm.appeal(c) < POWER_COORD_STAR:
                        continue
                    if cm.appeal(c) < POWER_COORD_APPEAL and getattr(c, "hc_meter", 0) < 75:
                        continue
                    if not money.afford(team, "head_coach", c):
                        continue
                    s = _team_score_coach(c, "head_coach", prestige, rng) + POWER_COORD_BONUS
                    cands.append((s, c.coach_id, c, other, role, None, {"appeal": round(cm.appeal(c), 1)}))
        _count('tier%d_cands' % tier_of(tp), len(cands))
        if not cands:
            continue
        cands.sort(key=lambda t: (-t[0], t[1]))
        inside = _insider_best(coaching_staffs.get(team) or {}, team, prestige, money, rng, taken,
                               set(portal.vacancies.get(team, [])))
        _count('with_cands', 1)
        if inside is not None and inside + (POWER_COORD_BONUS if tier_of(tp) == 3 else 0) >= cands[0][0] - INSIDE_MARGIN:
            _count('insider', 1)
            continue
        for s, cid, card, home, role, pay, info in cands[:POACH_TRIES]:
            roll = stable_rng(f"{VERSION}:stay:{year}:{team}:{cid}").random()
            if role == "head_coach":
                need = max(int(round(money.ask(card, "head_coach") * cm.COUNTER_PREMIUM, -3)),
                           cm.total_pay(card), pay)
                can = (home != human_team and money.can_counter(home, card, need))
                p = stay_chance(card, home, team, places, team_prestige, can, year)
                _count('stay_' + ('matched' if can else 'free'), (roll < p))
                if roll < p:
                    if can:
                        money.counter(card, home, team, need=need)
                        portal.hires.append({"coach_name": card.full_name, "coach_id": cid,
                                             "from_team": home, "to_team": home, "role": "head_coach",
                                             "previous_role": "head_coach", "reason": "kept_by_counter",
                                             "pursuer": team, "salary": card.contract_salary,
                                             "years": card.contract_years_remaining})
                        note_move(card, year=year, kind="kept", team=home, role="head_coach",
                                  to_team=home, to_role="head_coach", pursuer=team,
                                  salary=cm.total_pay(card))
                    else:
                        note_move(card, year=year, kind="stayed", team=home, role="head_coach",
                                  to_team=home, to_role="head_coach", pursuer=team, offer=pay)
                        cm._log(money.d, year, kind="stayed", team=home, pursuer=team, coach=card.full_name,
                                coach_id=cid, role="head_coach", offer=pay)
                    continue
                years = 4 + int(rng.random() * 3)
                hire = _take(portal, coaching_staffs, card, home, "head_coach", team, "head_coach", money,
                             "poached", "stair_step", places, years, pay, year, taken, moved)
                hire.update(info)
                heapq.heappush(heap, (-places.get(home, 0.5), home))
                made.append(hire)
                break
            # A coordinator at a destination program.
            track = "hybrid" if ensure(card).get("ever_head_coach") else "coordinator"
            years = 3 + int(rng.random() * 3)
            hire = _take(portal, coaching_staffs, card, home, role, team, "head_coach", money,
                         "coord_hired", track, places, years, None, year, taken, moved)
            made.append(hire)
            break
    return made


def run_step_downs(portal, coaching_staffs, team_prestige, year, money, human_team="",
                   taken=None) -> List[dict]:
    """The lateral step down. An open offensive or defensive coordinator
    seat at a destination program looks down the ladder LATERAL_CHANCE of
    the time: at sitting head coaches of proving ground programs at least
    LATERAL_PLACE_GAP below, whose side of the ball it is and whom it can
    pay LATERAL_PAY times what they make now. The best is offered the job
    and takes it LATERAL_ACCEPT of the time. Her head job opens."""
    from .coaching_portal import _team_score_coach
    from .coach_career import active_management, management
    from . import coach_money as cm
    taken = taken if taken is not None else set()
    moved: set = set()
    teams = list(coaching_staffs)
    places = ladder_places(money.d, money.year, teams)
    made = []
    for team in sorted(portal.vacancies):
        if team == human_team or team not in coaching_staffs or tier_of(places.get(team, 0.5)) < 3:
            continue
        for role in [r for r in ("oc", "dc") if r in portal.vacancies.get(team, [])]:
            rng = stable_rng(f"{VERSION}:lateral:{year}:{team}:{role}")
            if rng.random() >= LATERAL_CHANCE:
                continue
            hc_here = coaching_staffs[team].get("head_coach")
            if "head_coach" not in portal.vacancies.get(team, []) and active_management(hc_here).get("retained_call") == role:
                continue
            cap = money.cap(team, role)
            cands = []
            for other in sorted(coaching_staffs):
                if other in (team, human_team):
                    continue
                hc = coaching_staffs[other].get("head_coach")
                if hc is None or hc.coach_id in taken or hc.coach_id in moved:
                    continue
                if any(e.coach_id == hc.coach_id for e in portal.entries):
                    continue
                op = places.get(other, 0.5)
                if tier_of(op) != 1 or op > places.get(team, 0.5) - LATERAL_PLACE_GAP:
                    continue
                if hc_tenure(hc, other, year) < POACH_SEASONS:
                    continue
                if management(hc).get("specialty") != role:
                    continue
                if cap < LATERAL_PAY * cm.total_pay(hc):
                    continue
                cands.append((_team_score_coach(hc, role, team_prestige.get(team, 50), rng), hc.coach_id, hc, other))
            if not cands:
                continue
            s, cid, card, home = max(cands, key=lambda t: (t[0], t[1]))
            if rng.random() >= LATERAL_ACCEPT:
                continue
            years = 2 + int(rng.random() * 3)
            want = max(money.ask(card, role), int(round(cm.total_pay(card) * LATERAL_PAY, -3)))
            hire = _take(portal, coaching_staffs, card, home, "head_coach", team, role, money,
                         "lateral", "lateral", places, years, min(cap, want), year, taken, moved)
            made.append(hire)
    return made


# --- the coach page's career profile ---------------------------------------------

def _ordinal(n: int) -> str:
    n = int(n)
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def _bucks(v) -> str:
    return f"₳{int(v or 0):,}"


def _move_note(m: dict) -> str:
    kind = m.get("kind")
    to, role = m.get("to_team", ""), m.get("to_role", "")
    pay = f" for {_bucks(m['salary'])} a year" if m.get("salary") else ""
    if kind == "poached":
        return f"Hired away by {to} as head coach{pay}"
    if kind == "coord_hired":
        return f"Hired by {to} as head coach{pay}"
    if kind == "lateral":
        return f"Left to be {role_word(role)} at {to}{pay}"
    if kind == "promotion":
        return f"Promoted inside to {role_word(role)}"
    if kind == "hired":
        return f"Left for {to} as {role_word(role)}"
    if kind == "fired":
        return "Let go for a bigger hire" if m.get("why") == "replaced" else "Fired"
    if kind == "retired":
        return "Retired"
    if kind == "kept":
        return f"Turned down {m.get('pursuer')} after a raise to {_bucks(m.get('salary'))}"
    if kind == "stayed":
        return f"Turned down {m.get('pursuer')}"
    return kind or ""


_ARRIVE = ("hired", "poached", "coord_hired", "lateral", "promotion")
_LEAVE = ("poached", "coord_hired", "lateral", "fired", "retired")


def career_profile(card, live: Optional[dict] = None, coy_teams: Optional[Dict[int, str]] = None) -> dict:
    """Everything the coach page's career profile shows, from her season
    rows, her moves, her contract log and her older career stops.

    live: the season in progress, if any ({year, team, role, wins, losses,
    conf_wins, conf_losses, rank}). coy_teams: season to the team of that
    season's coach of the year."""
    coy_teams = coy_teams or {}
    rows = [dict(r) for r in seasons_of(card)]
    seen = {r["year"] for r in rows}
    if live and live.get("year") not in seen:
        rows.append(dict(live, live=True, flags=[], postseason="", expected_wins=None))
    rows.sort(key=lambda r: r["year"])
    moves = moves_of(card)
    money_log = ((getattr(card, "career_development", None) or {}).get("money") or {}).get("log") or []
    for r in rows:
        notes = []
        for m in moves:
            if (m.get("year") == r["year"] and m.get("to_team") == r["team"]
                    and m.get("kind") in _ARRIVE and m.get("to_role") == r.get("role")):
                if m.get("kind") == "promotion":
                    notes.append(f"Promoted inside to {role_word(r['role'])}")
                else:
                    pay = f" for {_bucks(m['salary'])} a year" if m.get("salary") else ""
                    notes.append(f"Hired as {role_word(r['role'])}{pay}")
        flags = r.get("flags") or []
        if "champion" in flags:
            notes.append("National champion")
        if "conference_champion" in flags:
            notes.append("Conference champion")
        if r.get("role") == "head_coach" and coy_teams.get(r["year"]) == r["team"]:
            notes.append("Coach of the year")
        for e in money_log:
            if (e.get("kind") == "extension" and e.get("season") == r["year"]
                    and e.get("team") == r["team"] and e.get("years")):
                notes.append(f"Extended {e['years']} {'year' if e['years'] == 1 else 'years'}")
        for m in moves:
            if (m.get("year") == r["year"] + 1 and m.get("team") == r["team"]
                    and m.get("kind") in _LEAVE + ("kept", "stayed", "hired")
                    and not (m.get("kind") == "hired" and m.get("to_team") == r["team"])):
                notes.append(_move_note(m))
        if r.get("live"):
            notes.append("Season in progress")
        r["notes"] = notes
        r["role_short"] = role_short(r.get("role", ""))
        r["hc"] = r.get("role") == "head_coach"
        if not r["hc"] and r.get("unit_rank"):
            r["unit_words"] = f"{_ordinal(r['unit_rank'])} in {r.get('unit')}"
    # Stints: unbroken runs at one school.
    stints = []
    for r in rows:
        if stints and stints[-1]["team"] == r["team"] and stints[-1]["rows"][-1]["year"] == r["year"] - 1:
            stints[-1]["rows"].append(r)
        else:
            stints.append({"team": r["team"], "rows": [r]})
    for i, s in enumerate(stints):
        hc = [r for r in s["rows"] if r["hc"]]
        s["first"], s["last"] = s["rows"][0]["year"], s["rows"][-1]["year"]
        s["years"] = len(s["rows"])
        s["wins"], s["losses"] = sum(r["wins"] for r in hc), sum(r["losses"] for r in hc)
        s["hc_seasons"] = len(hc)
        s["pct"] = s["wins"] / (s["wins"] + s["losses"]) if (s["wins"] + s["losses"]) else None
        roles = []
        for r in s["rows"]:
            if role_word(r["role"]) not in roles:
                roles.append(role_word(r["role"]))
        s["roles"] = roles
        end = next((m for m in moves if m.get("team") == s["team"] and m.get("year") == s["last"] + 1
                    and m.get("kind") in _LEAVE), None)
        if end is None:
            end = next((m for m in moves if m.get("team") == s["team"] and m.get("year") == s["last"] + 1
                        and m.get("kind") == "hired" and m.get("to_team") != s["team"]), None)
        if end is not None:
            s["ended"] = _move_note(end)
        elif i == len(stints) - 1:
            s["ended"] = ""
        else:
            s["ended"] = f"Left for {stints[i + 1]['team']}"
    # Older stints, from before her card kept season rows.
    covered = {r["year"] for r in rows}
    earlier = []
    for stop in getattr(card, "career_history", None) or []:
        st = stop if isinstance(stop, dict) else stop.to_dict()
        ys = st.get("year_start")
        ye = st.get("year_end") or ys
        if ys is None or any(y in covered for y in range(int(ys), int(ye) + 1)):
            continue
        earlier.append({"team": st.get("team_name"), "first": ys, "last": ye, "role": st.get("role"),
                        "role_short": role_short(st.get("role", "")),
                        "roles": [role_word(st.get("role", ""))], "wins": st.get("wins", 0),
                        "losses": st.get("losses", 0), "years": int(ye) - int(ys) + 1})
    split: Dict[str, List[int]] = {}
    for s in earlier:
        if s["role"] == "head_coach":
            split.setdefault(s["team"], [0, 0])
            split[s["team"]][0] += s["wins"]
            split[s["team"]][1] += s["losses"]
    for r in rows:
        if r["hc"]:
            split.setdefault(r["team"], [0, 0])
            split[r["team"]][0] += r["wins"]
            split[r["team"]][1] += r["losses"]
    titles = sorted({r["year"] for r in rows if "champion" in (r.get("flags") or [])}
                    | {a.get("year") for a in (getattr(card, "career_awards", None) or [])
                       if a.get("award") == "National Championship" and a.get("year")})
    hc_rows_all = [r for r in rows if r["hc"]]
    return {
        "rows": rows, "stints": stints, "earlier": earlier,
        "split": [{"team": t, "wins": w, "losses": l} for t, (w, l) in split.items()],
        "titles": titles,
        "conf_titles": sum("conference_champion" in (r.get("flags") or []) for r in hc_rows_all),
        "playoffs": sum("playoff" in (r.get("flags") or []) for r in hc_rows_all),
        "bowls": sum(bool(r.get("postseason")) and "playoff" not in (r.get("flags") or [])
                     for r in hc_rows_all),
        "coy": sorted(r["year"] for r in hc_rows_all if coy_teams.get(r["year"]) == r["team"]),
        "has_rows": bool(seasons_of(card)),
    }


def tenure_words(card, team: str, role: str, live_year: Optional[int] = None) -> str:
    """'3rd season' in her role at her school."""
    n = 0
    for r in reversed(seasons_of(card)):
        if r.get("team") != team or r.get("role") != role:
            break
        n += 1
    if live_year is not None and not any(r.get("year") == live_year for r in seasons_of(card)):
        n += 1
    if n <= 1 and role == "head_coach":
        from .lifer import tenure
        n = max(n, tenure(card, team, live_year))
    return f"{_ordinal(max(1, n))} season"
