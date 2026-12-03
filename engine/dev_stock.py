"""Staff driven player development: the developmental stock model.

Ported from the owner's tennis game (app/jhsaa_develop.py and
app/coaches.py), adapted for Viperball. Front Office Football College Years
is the feel we want: your staff decides how your players develop.

How an offseason works
----------------------
1. NATURAL GROWTH. The existing development arcs in engine/development.py
   still run first: the dev trait (quick, normal, slow, late bloomer, bust),
   class year and potential set what a player becomes under ordinary
   coaching. This plays the part of the tennis natural target and of the
   baseball bloomer tiers. Only money (DraftyQueenz donations) still
   widens it; the staff no longer does, because the staff now teaches.
2. THE STOCK. Every player has a finite pool of developmental capacity in
   raw rating points, drawn once from the player id. Natural growth spends
   it first. Coaching spends what is left. It can run out, and it can be
   left over at graduation.
3. TEACHING OFFERS. Every coach on staff makes an offer in each category of
   their teaching portfolio, to the players they actually coach: the head
   coach to everyone, a coordinator to their side of the ball (and half as
   much to the other side), a position coach to their own group. The offer
   is governed by the coach's ratings in that category, the player's work
   ethic and coachability for the category, a stable player x coach x
   category fit, and how much the player played. A seeded check decides
   whether the teaching took. Several coaches teaching the same category
   add less and less (OVERLAP).
4. CAPS. Coached points land under a trainable ceiling per attribute, a per
   attribute and a per season limit, a per season overall limit and the
   stock that is left. The head coach's bond with the player scales the
   whole staff inside 0.85 to 1.15.
5. Winning never adds a point. Nothing here reads a result.

Everything is deterministic from the player id, the coach ids and the
season, on rng streams of its own: the season's main rng is not touched by
the coached step, so nothing else in the league moves.

What changed from the tennis model
----------------------------------
* Tennis has 51 attributes in nine categories; Viperball has eleven base
  ratings (plus front ratings when present) in seven categories.
* Tennis stores natural targets. Viperball's natural path is a random arc,
  so the trainable ceiling is headroom ABOVE the natural path: coached
  points on an attribute can never exceed it.
* Tennis replays every season from pinned history. Viperball carries a
  small ledger per player on the dynasty instead (stock spent, coached
  points, last offseason). A player with no ledger (an old save) is given
  the natural spend for the years already played, then carries on.
* The tennis research export (every attempt as a row) is reduced to the
  last offseason's summary, which the player page shows.

Every constant below is a FIRST PASS candidate. See
scripts/dev_stock_replay.py for the calibration harness.
"""
from __future__ import annotations

import math
import random
from typing import Dict, List, Optional, Tuple

from .coach_roles import POSITION_ROLES, position_role, stable_rng

VERSION = "vb-devstock-v1"

#: The stock model drives college development. False restores the old path
#: (head coach dev_boost and position allowances widening the natural arcs).
ENABLED = True

# --- categories -------------------------------------------------------------
# Front ratings (pass rush technique and strength, run stop, pass block, run block) join a
# category only for players who carry them.
CATEGORIES: Dict[str, Tuple[str, ...]] = {
    "movement":    ("speed", "agility"),
    "physical":    ("power", "stamina", "pass_rush_strength"),
    "ball_skills": ("hands", "lateral_skill"),
    "reading":     ("awareness",),
    "kicking":     ("kicking", "kick_power", "kick_accuracy"),
    "defense":     ("tackling", "pass_rush_technique", "run_stop"),
    "blocking":    ("pass_block", "run_block"),
}
CATEGORY_LABEL = {
    "movement": "speed and agility", "physical": "strength and conditioning",
    "ball_skills": "ball skills", "reading": "reading the game",
    "kicking": "kicking", "defense": "tackling and defense",
    "blocking": "blocking",
}
CATEGORY_OF = {a: k for k, attrs in CATEGORIES.items() for a in attrs}

OFFENSE = {"Zeroback", "Halfback", "Wingback", "Slotback", "Shiftback", "Viper",
           "Offensive Line", "Concierge", "Upback", "Split End"}
DEFENSE = {"Defensive Line", "Keeper", "Line Anchor", "Edge Defender", "Spotback",
           "Cornerback", "Lastback", "Wide Monitor", "Rover"}

#: Teaching portfolios, {category: intensity}. The head coach adds a lean
#: from their affinity (HC_LEAN).
PORTFOLIO: Dict[str, Dict[str, float]] = {
    "head_coach":   {"reading": 0.6, "physical": 0.4},
    "oc":           {"ball_skills": 1.0, "reading": 0.6, "movement": 0.4, "blocking": 0.8},
    "dc":           {"defense": 1.0, "reading": 0.6, "physical": 0.4},
    "stc":          {"kicking": 1.0, "movement": 0.3},
    "pos_zb":       {"reading": 1.0, "ball_skills": 0.6, "kicking": 0.6},
    "pos_backs":    {"ball_skills": 1.0, "movement": 0.6, "reading": 0.4},
    "pos_ol":       {"blocking": 1.0, "physical": 0.8, "defense": 0.4, "reading": 0.3},
    "pos_dl":       {"defense": 1.0, "physical": 0.8, "reading": 0.3},
    "pos_coverage": {"defense": 0.8, "reading": 0.8, "movement": 0.4},
    "pos_kicks":    {"kicking": 1.0, "ball_skills": 0.3},
}
HC_LEAN = {"offensive_mind": ("ball_skills", 0.4), "defensive_mind": ("defense", 0.4),
           "special_teams_guru": ("kicking", 0.4), "balanced": ("movement", 0.3)}

#: Which coach ratings govern teaching quality in each category.
GOVERNING: Dict[str, Dict[str, float]] = {
    "movement":    {"development": 0.7, "rotations": 0.3},
    "physical":    {"development": 0.6, "rotations": 0.4},
    "ball_skills": {"development": 0.8, "instincts": 0.2},
    "reading":     {"development": 0.5, "instincts": 0.5},
    "kicking":     {"development": 0.8, "composure": 0.2},
    "defense":     {"development": 0.8, "instincts": 0.2},
    "blocking":    {"development": 0.8, "instincts": 0.2},
}

# --- latent profile (first pass) -------------------------------------------
TRAIN_SPAN = 44.0          # trainable headroom above the natural path, points,
                           # at trainability 1 for a rating at the bottom
TRAIN_SKEW = 1.6           # trainability u**skew: most modest, a few very
TRAIN_JITTER = 1.0         # per attribute sd around the category headroom
ETHIC_DRAW_W = 0.55        # work ethic: own draw, the rest from coachability
STOCK_REALISE = (0.60, 1.00)
NATURAL_PER_YEAR = 15.0    # expected natural raw spend a year (all ratings),
                           # charged for years already played on old saves

# --- season spend (first pass) ----------------------------------------------
TEACH_RATE = 85.0          # raw points one elite coach at full fit can offer a
                           # category in a season
HEAD_W, COORD_W, POS_W = 1.0, 0.8, 0.8
OFF_SIDE = 0.5             # a coordinator teaching the other side of the ball
STC_REACH = 0.6            # special teams coach reach to every player
OVERLAP = (1.0, 0.25, 0.10, 0.05)
D_FLOOR, D_SPAN, D_CURVE = 0.20, 0.70, 1.3   # teaching quality from a 0..1 grade
PROGRAM_CHANGER_D = 0.75   # a program changer head coach teaches at least this
FIT_BAND = (0.6, 1.3)
ETHIC_FLOOR = 0.3
REPS_FLOOR = 0.25          # a player who never got on the field still practises
GAMES_FULL = 8             # games played that count as a full season of reps
SUCCESS = (0.35, 0.55)     # chance the teaching took
ATTR_RATE = 5.0            # most coached points on one rating in one season
SEASON_RAW_CAP = 24.0      # most coached raw points in one season
SEASON_OVR_CAP = 3.0       # most coached overall points in one season
BOND_BAND = (0.85, 1.15)

RATING_MAX = 99


def _unit(v, default=50.0) -> float:
    try:
        return max(0.0, min(1.0, (float(v) - 25.0) / 70.0))
    except (TypeError, ValueError):
        return max(0.0, min(1.0, (default - 25.0) / 70.0))


def d_of(q: float) -> float:
    t = (q - D_FLOOR) / D_SPAN
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    return t ** D_CURVE


def player_attrs(card) -> List[str]:
    """Ratings this player has that a staff can teach."""
    out = []
    for attrs in CATEGORIES.values():
        for a in attrs:
            v = getattr(card, a, None)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                out.append(a)
    return out


def _weights(card) -> Dict[str, float]:
    from .player_card import _get_position_weights
    from .thirteen import PROFILES
    position = getattr(card, "position", "")
    w = PROFILES[position] if position in PROFILES else _get_position_weights(position)
    total = sum(w.values())
    return {a: w.get(a, 0.0) / total for a in CATEGORY_OF}


# --- the latent profile -------------------------------------------------------

def latent_profile(player_id: str, coachability: float = 50.0) -> dict:
    """The player's development profile. Drawn once from the id.

    Coachability (the generated 25 to 95 rating, fixed for life) is evidence
    about the person and feeds work ethic, as tennis does with training
    drive. The current ratings never feed it.
    """
    r = stable_rng(f"{VERSION}:profile:{player_id}")
    ethic = ETHIC_DRAW_W * r.betavariate(2.2, 2.0) + (1 - ETHIC_DRAW_W) * _unit(coachability)
    train = {k: r.random() ** TRAIN_SKEW for k in CATEGORIES}
    coach = {k: 0.5 * ethic + 0.5 * r.betavariate(2.0, 2.0) for k in CATEGORIES}
    rho = r.uniform(*STOCK_REALISE)
    jitter = {a: r.gauss(0.0, TRAIN_JITTER) for a in CATEGORY_OF}
    return {"ethic": ethic, "train": train, "coach": coach, "rho": rho, "jitter": jitter}


def headroom(profile: dict, attr: str, natural_value: float) -> float:
    """Trainable headroom above the natural path for one rating."""
    k = CATEGORY_OF[attr]
    room = max(0.0, (RATING_MAX - natural_value) / (RATING_MAX - 10)) ** 0.5
    return max(0.0, profile["train"][k] * TRAIN_SPAN * room + profile["jitter"][attr])


def new_ledger(card, profile: dict, year_index: int) -> dict:
    """A player's ledger the first time the stock model sees them.

    The stock is the expected natural spend over a four year career plus
    `rho` of the trainable headroom. A player already part way through
    college (an old save, a transfer) is charged the natural spend for the
    years already played.
    """
    caps = {a: round(headroom(profile, a, getattr(card, a)), 2) for a in player_attrs(card)}
    extra = profile["rho"] * sum(caps.values())
    total = NATURAL_PER_YEAR * 4 + extra
    return {"v": 1, "stock_total": round(total, 2),
            "spent": round(min(total, NATURAL_PER_YEAR * max(0, year_index)), 2),
            "caps": caps, "coached": {}, "last": None}


def trainable_cap(entry: dict, profile: dict, card, attr: str) -> float:
    """Most coached points this rating can ever take, pinned on first sight.

    A rating the player did not have when the ledger began (front ratings
    added by a later update) is pinned the first time it is seen.
    """
    caps = entry.setdefault("caps", {})
    if attr not in caps:
        natural = float(getattr(card, attr)) - entry.get("coached", {}).get(attr, 0)
        caps[attr] = round(headroom(profile, attr, natural), 2)
    return caps[attr]


def stock_word(entry: Optional[dict]) -> str:
    """Plain word for the stock left: plenty, some, little or none."""
    if not entry:
        return "plenty"
    total = max(1e-6, float(entry.get("stock_total", 0)))
    left = max(0.0, total - float(entry.get("spent", 0))) / total
    if left >= 0.5:
        return "plenty"
    if left >= 0.2:
        return "some"
    if left > 0.02:
        return "little"
    return "none"


# --- the staff's offers -----------------------------------------------------------

def _governing_q(coach, category: str) -> float:
    w = GOVERNING[category]
    return sum(_unit(getattr(coach, g, 50)) * x for g, x in w.items()) / sum(w.values())


def portfolio(role: str, coach) -> Dict[str, float]:
    out = dict(PORTFOLIO.get(role, {}))
    if role == "head_coach":
        lean = HC_LEAN.get(getattr(coach, "hc_affinity", "balanced"))
        if lean:
            out[lean[0]] = out.get(lean[0], 0.0) + lean[1]
    return out


def reach(role: str, position: str, card=None) -> float:
    """How much of a coach's teaching reaches a player at this position.
    The special teams coordinator speaks to Keepers, and to defensive backs
    who show some kicking, with a full coordinator's voice
    (engine/kicking_specialists.py): she brings on the defenders who can
    turn an interception mark into points."""
    if role == "head_coach":
        return HEAD_W
    if role == "oc":
        return COORD_W * (1.0 if position in OFFENSE else OFF_SIDE)
    if role == "dc":
        return COORD_W * (1.0 if position in DEFENSE else OFF_SIDE)
    if role == "stc":
        if card is not None:
            from .kicking_specialists import stc_reach
            special = stc_reach(position, card)
            if special is not None:
                return COORD_W * special
        return COORD_W * STC_REACH
    if role == "pos_kicks":
        return POS_W if position in ("Zeroback", "Keeper") else 0.0
    if role in POSITION_ROLES:
        return POS_W if position_role(position) == role else 0.0
    return 0.0


def bond(card, staff: dict, hc_multiplier: float = 1.0) -> float:
    """The head coach's bond with this player, inside BOND_BAND."""
    hc = (staff or {}).get("head_coach")
    lo, hi = BOND_BAND
    if hc is None:
        return 1.0
    base = lo + (hi - lo) * _unit(getattr(hc, "leadership", 50))
    pid = getattr(card, "player_id", "")
    jit = stable_rng(f"{VERSION}:bond:{pid}:{getattr(hc, 'coach_id', '')}").uniform(-0.04, 0.04)
    return max(lo, min(hi, (base + jit) * hc_multiplier))


def reps_term(games) -> float:
    try:
        g = int(games)
    except (TypeError, ValueError):
        g = GAMES_FULL
    if g >= 99:          # unknown (no box scores for this player)
        g = GAMES_FULL
    share = min(1.0, max(0.0, g / GAMES_FULL))
    return REPS_FLOOR + (1.0 - REPS_FLOOR) * share


def season_offers(card, staff: dict, profile: dict, season: int,
                  hc_multiplier: float = 1.0) -> Dict[str, Tuple[float, list]]:
    """{category: (total offer, [(role, part)])} for one player, one season."""
    pid = getattr(card, "player_id", "")
    position = getattr(card, "position", "")
    have = set(player_attrs(card))
    ethic_term = ETHIC_FLOOR + (1 - ETHIC_FLOOR) * profile["ethic"]
    reps = reps_term(getattr(card, "season_games_played", GAMES_FULL))
    b = bond(card, staff, hc_multiplier)
    by_cat: Dict[str, list] = {}
    for role, coach in sorted((staff or {}).items()):
        if coach is None or not hasattr(coach, "development"):
            continue
        r = reach(role, position, card)
        if r <= 0:
            continue
        cid = getattr(coach, "coach_id", role)
        for k, intensity in portfolio(role, coach).items():
            if intensity <= 0 or not any(a in have for a in CATEGORIES[k]):
                continue
            d = d_of(_governing_q(coach, k))
            if role == "head_coach" and getattr(coach, "classification", "") == "program_changer":
                d = max(d, PROGRAM_CHANGER_D)
            if d <= 0:
                continue
            c_k = profile["coach"][k]
            p_took = SUCCESS[0] + SUCCESS[1] * c_k * ethic_term
            took = stable_rng(f"{VERSION}:took:{pid}:{cid}:{k}:{season}").random() < p_took
            if not took:
                continue
            fit = stable_rng(f"{VERSION}:fit:{pid}:{cid}:{k}").uniform(*FIT_BAND)
            offer = TEACH_RATE * r * d * intensity * fit * c_k * ethic_term * reps * b
            by_cat.setdefault(k, []).append((offer, role))
    out = {}
    for k, offers in by_cat.items():
        offers.sort(key=lambda t: (-t[0], t[1]))
        total, parts = 0.0, []
        for i, (o, role) in enumerate(offers):
            w = OVERLAP[i] if i < len(OVERLAP) else OVERLAP[-1]
            total += o * w
            parts.append((role, o * w))
        out[k] = (total, parts)
    return out


def allocate(card, profile: dict, entry: dict, offers: dict) -> Tuple[Dict[str, float], Dict[str, float]]:
    """Spend one season's offers. Returns (gains by rating, gains by role)."""
    have = player_attrs(card)
    w = _weights(card)
    coached = entry.get("coached", {})
    stock_left = max(0.0, entry["stock_total"] - entry["spent"])
    raw_budget = min(SEASON_RAW_CAP, stock_left)
    ovr_budget = SEASON_OVR_CAP
    gains = {a: 0.0 for a in have}
    by_role: Dict[str, float] = {}
    own_line = set(line_attrs(card))
    if raw_budget <= 0:
        return gains, by_role
    for k, (total, parts) in sorted(offers.items(), key=lambda kv: (-kv[1][0], kv[0])):
        attrs = [a for a in CATEGORIES[k] if a in gains]
        head = {}
        for a in attrs:
            cur = float(getattr(card, a))
            room_cap = trainable_cap(entry, profile, card, a) - coached.get(a, 0) - gains[a]
            head[a] = max(0.0, min(room_cap, RATING_MAX - cur - gains[a]))
        room = sum(head.values())
        if room <= 0 or total <= 0:
            continue
        want = min(total, room)
        got = 0.0
        for a in attrs:
            if head[a] <= 0:
                continue
            ask = want * head[a] / room
            if a in own_line:
                ask *= STAFF_LINE_SHARE      # the S&C coach is the main voice here
            g = min(ask, head[a], ATTR_RATE - gains[a], raw_budget)
            if w.get(a, 0) > 0:
                g = min(g, ovr_budget / w[a])
            if g <= 0:
                continue
            gains[a] += g
            got += g
            raw_budget -= g
            ovr_budget -= g * w.get(a, 0)
        for role, part in parts:
            by_role[role] = by_role.get(role, 0.0) + got * part / total
        if raw_budget <= 0 or ovr_budget <= 0:
            break
    return gains, by_role


def _year_index(year: str) -> int:
    return {"Freshman": 0, "Sophomore": 1, "Junior": 2, "Senior": 3,
            "Graduate": 4}.get(year, 1)


def coach_player(card, staff: dict, ledger: dict, season: int, *,
                 natural_raw: float, year_before: str, team: str = "",
                 hc_multiplier: float = 1.0) -> dict:
    """Apply one offseason of coaching to one card, after natural growth.

    `natural_raw` is the raw points natural growth added this offseason
    (charged to the stock first). Mutates the card and the ledger entry.
    Returns the ledger entry.
    """
    pid = getattr(card, "player_id", "") or card.full_name
    profile = latent_profile(pid, getattr(card, "coachability", 50))
    entry = ledger.get(pid)
    if not entry:
        entry = new_ledger(card, profile, _year_index(year_before))
        ledger[pid] = entry
    entry["spent"] = round(min(entry["stock_total"], entry["spent"] + max(0.0, natural_raw)), 3)
    offers = season_offers(card, staff, profile, season, hc_multiplier) if staff else {}
    gains, by_role = allocate(card, profile, entry, offers) if offers else ({}, {})
    rr = stable_rng(f"{VERSION}:round:{pid}:{season}")
    landed: Dict[str, int] = {}
    # Whole points only, never past the season limit or the stock left.
    budget = int(min(SEASON_RAW_CAP, max(0.0, entry["stock_total"] - entry["spent"])))
    for a, g in sorted(gains.items()):
        n = int(g) + (1 if rr.random() < g - int(g) else 0)
        room = int(math.floor(trainable_cap(entry, profile, card, a)
                              - entry.get("coached", {}).get(a, 0) + 1e-9))
        n = max(0, min(n, RATING_MAX - int(getattr(card, a)), int(math.ceil(ATTR_RATE)),
                       budget - sum(landed.values()), room))
        if n:
            setattr(card, a, int(getattr(card, a)) + n)
            landed[a] = n
    spent = float(sum(landed.values()))
    coached = entry.setdefault("coached", {})
    for a, n in landed.items():
        coached[a] = coached.get(a, 0) + n
    entry["spent"] = round(min(entry["stock_total"], entry["spent"] + spent), 3)
    taught: Dict[str, int] = {}
    for a, n in landed.items():
        k = CATEGORY_OF[a]
        taught[k] = taught.get(k, 0) + n
    entry["last"] = {"season": season, "team": team,
                     "taught": taught,
                     "by_role": {r: round(v, 2) for r, v in by_role.items() if v > 0},
                     "natural": int(round(natural_raw)),
                     "games": getattr(card, "season_games_played", None)}
    return entry


# --- strength and conditioning --------------------------------------------------
# The S&C coach (engine/front_office.py) teaches two categories to every
# player on the roster, in a pass of its own after the staff: fitness drives
# strength and conditioning, speed work drives speed and agility. It has its
# own small season limits, so it never takes room from the coaches, and it
# only ever adds. Its effect grows with seasons in the program.
#
# She is also the line coach (November 30 2026). For an offensive or
# defensive lineman, the ratings that decide the line (LINE_ATTRS) are
# taught mainly by her, in a line pass of its own driven by her line play
# rating. The rest of the staff (position coach, coordinator, head coach)
# still teaches a lineman those ratings, but as a smaller voice: what they
# would have added is scaled by STAFF_LINE_SHARE. The lifetime ceiling on
# each rating and the player's stock are unchanged, so a great S&C coach
# gets a lineman to her ceiling sooner and nearer to it; she cannot lift
# the ceiling. A poor one (line play under about 39) adds nothing.
SC_PORTFOLIO = {"physical": ("fitness", 1.0), "movement": ("speed", 0.6)}
SC_SEASON_RAW_CAP = 8.0
SC_SEASON_OVR_CAP = 1.0

SC_LINE_ENABLED = True       # False restores the path before she taught the lines
LINE_ATTRS: Dict[str, Tuple[str, ...]] = {
    "Offensive Line": ("pass_block", "run_block"),
    "Concierge": ("pass_block", "run_block"),
    "Defensive Line": ("pass_rush_technique", "pass_rush_strength", "run_stop"),
}
#: The profile category that says how well a lineman takes line coaching.
LINE_PROFILE = {"Offensive Line": "blocking", "Concierge": "blocking", "Defensive Line": "defense"}
STAFF_LINE_SHARE = 0.20      # the rest of the staff's voice on a lineman's line ratings
SC_LINE_INTENSITY = 1.0           # her line teaching, on the same scale as a coach's portfolio
SC_LINE_SEASON_RAW_CAP = 12.0# most line points she lands on one lineman in a season
SC_LINE_ATTR_RATE = 5.0      # most on one line rating in a season
SC_LINE_CURVE = 1.5          # her teaching quality is d ** this: the best stand well clear
SC_LINE_EXTRA_ROOM = 6.0     # line points past a lineman's own ceiling an elite one can reach


def sc_line_d(sc) -> float:
    """Her line teaching quality, 0 to 1. Zero for a poor one."""
    from .front_office import sc_line_play, unit
    return d_of(unit(sc_line_play(sc))) ** SC_LINE_CURVE


def line_attrs(card) -> Tuple[str, ...]:
    """The line ratings this player's S&C coach teaches (none for a
    player who is not a lineman)."""
    if not SC_LINE_ENABLED:
        return ()
    return LINE_ATTRS.get(getattr(card, "position", ""), ())


def sc_player(card, sc: dict, ledger: dict, season: int, tenure: float = 1.0) -> Dict[str, int]:
    """One offseason of S&C work on one card. Returns points landed by
    category. A poor S&C coach (rating near the bottom) teaches nothing."""
    from .front_office import unit
    pid = getattr(card, "player_id", "") or card.full_name
    entry = ledger.get(pid)
    if not entry or not sc:
        return {}
    profile = latent_profile(pid, getattr(card, "coachability", 50))
    have = set(player_attrs(card))
    ethic_term = ETHIC_FLOOR + (1 - ETHIC_FLOOR) * profile["ethic"]
    reps = reps_term(getattr(card, "season_games_played", GAMES_FULL))
    sid = sc.get("id", "sc")
    offers = {}
    for k, (rating, intensity) in SC_PORTFOLIO.items():
        if not any(a in have for a in CATEGORIES[k]):
            continue
        d = d_of(unit(sc.get(rating, 50)))
        if d <= 0:
            continue
        c_k = profile["coach"][k]
        p_took = SUCCESS[0] + SUCCESS[1] * c_k * ethic_term
        if stable_rng(f"{VERSION}:sc-took:{pid}:{sid}:{k}:{season}").random() >= p_took:
            continue
        fit = stable_rng(f"{VERSION}:sc-fit:{pid}:{sid}:{k}").uniform(*FIT_BAND)
        offers[k] = TEACH_RATE * d * intensity * fit * c_k * ethic_term * reps * tenure
    line = tuple(a for a in line_attrs(card) if a in have)
    line_offer = 0.0
    line_d = 0.0
    if line:
        d = sc_line_d(sc)
        c_k = profile["coach"][LINE_PROFILE[card.position]]
        # No lottery on whether it took: she has the linemen every day of
        # the year, so her work always lands, scaled by the same fit, work
        # ethic, coachability and playing time as any other teaching.
        if d > 0:
            line_d = d
            fit = stable_rng(f"{VERSION}:sc-fit:{pid}:{sid}:line").uniform(*FIT_BAND)
            # A defensive lineman has three line ratings to an offensive
            # lineman's two, so the offer is sized by the rating.
            line_offer = (TEACH_RATE * d * SC_LINE_INTENSITY * (len(line) / 2.0) * fit * c_k
                          * ethic_term * reps * tenure)
    if not offers and line_offer <= 0:
        return {}
    w = _weights(card)
    coached = entry.setdefault("coached", {})
    raw_left = min(SC_SEASON_RAW_CAP, max(0.0, entry["stock_total"] - entry["spent"]))
    ovr_left = SC_SEASON_OVR_CAP
    rr = stable_rng(f"{VERSION}:sc-round:{pid}:{season}")
    landed: Dict[str, int] = {}
    for k, total in sorted(offers.items(), key=lambda kv: (-kv[1], kv[0])):
        # A lineman's line ratings belong to the line pass below.
        attrs = [a for a in CATEGORIES[k] if a in have and a not in line]
        head = {}
        for a in attrs:
            room = trainable_cap(entry, profile, card, a) - coached.get(a, 0)
            head[a] = max(0.0, min(room, RATING_MAX - float(getattr(card, a))))
        room = sum(head.values())
        if room <= 0:
            continue
        want = min(total, room)
        for a in attrs:
            if head[a] <= 0 or raw_left < 1:
                continue
            g = min(want * head[a] / room, head[a], ATTR_RATE, raw_left)
            if w.get(a, 0) > 0:
                g = min(g, ovr_left / w[a])
            n = int(g) + (1 if rr.random() < g - int(g) else 0)
            n = max(0, min(n, int(math.floor(head[a] + 1e-9)), int(raw_left)))
            if n <= 0:
                continue
            setattr(card, a, int(getattr(card, a)) + n)
            coached[a] = coached.get(a, 0) + n
            raw_left -= n
            ovr_left -= n * w.get(a, 0)
            landed[k] = landed.get(k, 0) + n
    # The line pass: her own limits, the same lifetime ceilings and stock.
    line_landed: Dict[str, int] = {}
    if line_offer > 0:
        line_left = min(SC_LINE_SEASON_RAW_CAP,
                        max(0.0, entry["stock_total"] - entry["spent"] - sum(landed.values())))
        head = {}
        for a in line:
            # A fine line coach finds a little more in a lineman than her
            # own ceiling says; an ordinary one finds almost none of it.
            room = (trainable_cap(entry, profile, card, a) + SC_LINE_EXTRA_ROOM * line_d
                    - coached.get(a, 0))
            head[a] = max(0.0, min(room, RATING_MAX - float(getattr(card, a))))
        room = sum(head.values())
        want = min(line_offer, room)
        asks = {a: min(want * head[a] / room, head[a], SC_LINE_ATTR_RATE) if room > 0 else 0.0
                for a in line}
        over = sum(asks.values())
        if over > line_left > 0:        # share the season limit fairly
            asks = {a: v * line_left / over for a, v in asks.items()}
        rl = stable_rng(f"{VERSION}:sc-line-round:{pid}:{season}")
        for a in line:
            if room <= 0 or head[a] <= 0 or line_left < 1:
                continue
            g = min(asks[a], line_left)
            n = int(g) + (1 if rl.random() < g - int(g) else 0)
            n = max(0, min(n, int(math.floor(head[a] + 1e-9)), int(line_left)))
            if n <= 0:
                continue
            setattr(card, a, int(getattr(card, a)) + n)
            coached[a] = coached.get(a, 0) + n
            line_left -= n
            line_landed[a] = n
    spent = sum(landed.values()) + sum(line_landed.values())
    entry["spent"] = round(min(entry["stock_total"], entry["spent"] + spent), 3)
    last = entry.get("last") or {}
    if landed or line_landed:
        taught = last.setdefault("taught", {})
        for k, n in landed.items():
            taught[k] = taught.get(k, 0) + n
        for a, n in line_landed.items():
            taught[CATEGORY_OF[a]] = taught.get(CATEGORY_OF[a], 0) + n
        if landed:
            last["sc"] = dict(landed)
        if line_landed:
            last["sc_line"] = dict(line_landed)
            life = entry.setdefault("sc_line", {})
            for a, n in line_landed.items():
                life[a] = life.get(a, 0) + n
    entry["last"] = last
    if line_landed:
        landed = dict(landed, line=sum(line_landed.values()))
    return landed


def sc_line_summary(cards: list, ledger: dict, season: int) -> dict:
    """What the S&C coach's line pass landed on a roster this offseason:
    points a player on each line rating, offensive and defensive linemen
    apart. Booked on her career record (front_office.record_sc_lines)."""
    out = {"ol": {}, "dl": {}, "ol_n": 0, "dl_n": 0, "per_lineman": 0.0}
    total = 0
    for side, pos in (("ol", "Offensive Line"), ("dl", "Defensive Line")):
        roles = (pos, "Concierge") if side == "ol" else (pos,)
        group = [c for c in cards if getattr(c, "position", "") in roles
                 and getattr(c, "year", "") != "Graduate"]
        out[side + "_n"] = len(group)
        if not group:
            continue
        sums = {a: 0 for a in LINE_ATTRS[pos]}
        for c in group:
            entry = ledger.get(getattr(c, "player_id", "") or c.full_name) or {}
            last = entry.get("last") or {}
            if last.get("season") != season:
                continue
            for a, n in (last.get("sc_line") or {}).items():
                if a in sums:
                    sums[a] += n
        out[side] = {a: round(v / len(group), 2) for a, v in sums.items()}
        total += sum(sums.values())
    n = out["ol_n"] + out["dl_n"]
    out["per_lineman"] = round(total / n, 2) if n else 0.0
    return out


# --- the team offseason ---------------------------------------------------------

def develop_team(cards: list, staff: dict, *, season: int, ledger: dict,
                 rng: Optional[random.Random] = None, dq_boost: float = 0.0,
                 team: str = "", hc_multiplier: float = 1.0,
                 sc: Optional[dict] = None, sc_tenure: float = 1.0):
    """Natural growth then staff teaching for one program's offseason.

    Returns the natural path's DevelopmentReport, so callers keep the same
    breakout and decline events they had.
    """
    from .development import apply_team_development
    before = {id(c): ({a: getattr(c, a) for a in player_attrs(c)}, c.year) for c in cards}
    report = apply_team_development(cards, rng=rng, dev_boost=dq_boost)
    for c in cards:
        vals, year = before[id(c)]
        natural = sum(max(0, getattr(c, a) - v) for a, v in vals.items())
        coach_player(c, staff, ledger, season, natural_raw=natural, year_before=year,
                     team=team, hc_multiplier=hc_multiplier)
        if sc:
            sc_player(c, sc, ledger, season, sc_tenure)
    if sc:
        try:
            report.sc_lines = sc_line_summary(cards, ledger, season)
        except AttributeError:
            pass
    return report


def prune_ledger(ledger: dict, active_ids) -> None:
    """Drop entries for players who have left college."""
    keep = set(active_ids)
    for pid in [p for p in ledger if p not in keep]:
        del ledger[pid]


def development_line(entry: Optional[dict]) -> Optional[dict]:
    """The player page's short development line, in plain words."""
    if not entry:
        return None
    last = entry.get("last") or {}
    taught = sorted((last.get("taught") or {}).items(), key=lambda kv: -kv[1])
    parts = [f"{CATEGORY_LABEL.get(k, k)} (+{n})" for k, n in taught if n > 0]
    return {"season": last.get("season"),
            "taught": parts,
            "stock": stock_word(entry)}
