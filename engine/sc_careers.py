"""Strength and conditioning coaches in the coaching carousel.

The S&C coach is the fourth chair on a staff, and like the other three she
can move. A successful one can be hired into a coaching job: a line
position coach first, a coordinator with a longer record, a head coach
with the longest and best. (Moving to a bigger program as its S&C coach
is the S&C market's business, engine/nil_economy.py, _fill_sc_vacancies.)

How it works each offseason, after the coaching portal has matched:

1. Seats. Every seat the portal just filled with a newcomer nobody knows
   (a generated coach or a free agent, never a coach who was hired for her
   record and never a seat at the human's program) is a seat an S&C coach
   may contest.
2. Candidates. A working S&C coach who wants to coach (a fixed trait drawn
   once from her id), has the seasons and the reputation the job asks
   for, and is not the human's own.
3. She becomes a coach card. Her ratings come from her S&C ratings
   (sc_to_coach) and the program scores her card exactly as the portal
   scores any coach. She gets the seat only if she outscores the newcomer.
4. Stable matching (the portal's own Gale and Shapley routine) settles
   contested seats. A league cap keeps it a few moves a year.
5. Her old S&C seat is refilled from the S&C market.

General managers are never part of this. Only cards of kind "sc" are
candidates, and they only ever become coaches, never general managers.

Every draw is on a stream of its own keyed by the dynasty seed, the year
and her id. The season's main rng is not touched, so nothing else in the
league moves. Old saves need nothing: every field is filled on first use.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from . import front_office as fo
from .coach_roles import POSITION_LABELS, stable_rng

VERSION = "vb-sc-careers-v1"

#: What each kind of job asks of her: reputation (front_office.sc_reputation)
#: and seasons worked as an S&C coach.
SC_COACH_BAR = {
    "position": {"reputation": 66.0, "seasons": 3},
    "coordinator": {"reputation": 74.0, "seasons": 5},
    "head_coach": {"reputation": 82.0, "seasons": 8},
}
SC_WANTS_COACHING = 0.40     # share of S&C coaches who want a coaching job at all
SC_COACH_MAX_AGE = 58
SC_SETTLED_SEASONS = 2       # seasons at her program before she looks
#: How far below her own program a job may be (prestige points).
SC_STEP_DOWN = {"position": 10, "coordinator": 25, "head_coach": 100}
SC_MOVES_PER_TEAMS = 25      # at most one move into coaching a year for this many programs
SC_OWN_PROGRAM_BONUS = 4.0   # a program knows its own S&C coach

ROLE_KIND = {"pos_ol": "position", "pos_dl": "position", "oc": "coordinator",
             "dc": "coordinator", "head_coach": "head_coach"}
ROLE_LABEL = dict(POSITION_LABELS, head_coach="head coach", oc="offensive coordinator",
                  dc="defensive coordinator", stc="special teams coordinator")
JOB_WORTH = {"position": 0.0, "coordinator": 25.0, "head_coach": 55.0}


def role_words(role: str) -> str:
    label = ROLE_LABEL.get(role, role)
    return f"{label.lower()} coach" if role in ("pos_ol", "pos_dl") else label


def wants_coaching(sc: dict) -> bool:
    """A fixed trait, drawn once from her id and kept on her card."""
    if "wants_coaching" not in sc:
        sc["wants_coaching"] = stable_rng(f"{VERSION}:wants:{sc.get('id')}").random() < SC_WANTS_COACHING
    return bool(sc["wants_coaching"])


def line_side(sc: dict) -> str:
    """'ol' or 'dl': the line she has done more for. Ties go to the id."""
    rows = sc.get("lines") or []
    ol = sum(sum((r.get("ol") or {}).values()) / max(1, len(r.get("ol") or {})) for r in rows)
    dl = sum(sum((r.get("dl") or {}).values()) / max(1, len(r.get("dl") or {})) for r in rows)
    if ol == dl:
        return "ol" if stable_rng(f"{VERSION}:side:{sc.get('id')}").random() < 0.5 else "dl"
    return "ol" if ol > dl else "dl"


def roles_open_to(sc: dict) -> List[str]:
    """Coaching roles her record has earned, best job first."""
    rep, seasons = fo.sc_reputation(sc), sc.get("seasons", 0)
    ok = lambda kind: rep >= SC_COACH_BAR[kind]["reputation"] and seasons >= SC_COACH_BAR[kind]["seasons"]
    side = line_side(sc)
    out = []
    if ok("head_coach"):
        out.append("head_coach")
    if ok("coordinator"):
        out.append("oc" if side == "ol" else "dc")
    if ok("position"):
        out += ["pos_ol", "pos_dl"] if side == "ol" else ["pos_dl", "pos_ol"]
    return out


def career_summary(sc: dict) -> dict:
    """Her S&C record, as it is kept on the coach card she becomes."""
    rows = sc.get("lines") or []
    return {"sc_id": sc.get("id"), "seasons": sc.get("seasons", 0),
            "reputation": fo.sc_reputation(sc),
            "ratings": {r: (fo.sc_replay(sc) if r == "replay" else sc.get(r, 50)) for r in fo.SC_RATINGS},
            "programs": [dict(h) for h in (sc.get("history") or [])],
            "line_points": round(fo.sc_line_results(sc, last=len(rows) or 1), 2),
            "injury_edge": round(fo.sc_injury_edge(sc, last=len(rows) or 1), 3),
            "lines": [dict(r) for r in rows[-6:]]}


def _c(v) -> int:
    return int(max(25, min(95, round(v))))


def sc_to_coach(sc: dict, role: str, year: int, prestige: int = 50):
    """The coach card an S&C coach becomes. Deterministic from her id.

    Her teaching (development) comes from her line play and fitness
    ratings, her handling of workloads (rotations) from fitness and physio,
    her calm (composure) partly from physio. Leadership, instincts and
    recruiting are drawn as for any new coach, then leadership is pulled
    toward her reputation and instincts and recruiting are marked down a
    little: she has run a weight room, not a sideline or a recruiting trip.
    She starts as a line position coach by trade (her origin role), so a
    first coordinator or head coach job carries the same unfamiliar role
    discount any promoted position coach gets.
    """
    if not fo.is_sc(sc):
        raise ValueError("Only a strength and conditioning coach can be turned into a coach card.")
    from .coaching import generate_coach_card
    from .coach_career import appoint, ensure
    from .coach_tactics import ensure_coach_tactical_profile
    origin = "pos_ol" if line_side(sc) == "ol" else "pos_dl"
    if role in ("pos_ol", "pos_dl"):
        origin = role
    rng = stable_rng(f"{VERSION}:card:{sc.get('id')}")
    gender = sc.get("gender") if sc.get("gender") in ("female", "male", "neutral") else "random"
    card = generate_coach_card(role=origin, team_name="", prestige=prestige, gender=gender,
                               year=year, rng=rng)
    rep = fo.sc_reputation(sc)
    card.coach_id = "coach_sc_" + str(sc.get("id", "")).lower().replace("sc-", "")
    card.first_name, card.last_name = sc.get("first", card.first_name), sc.get("last", card.last_name)
    card.age = int(sc.get("age", card.age))
    card.development = _c(0.65 * fo.sc_line_play(sc) + 0.35 * sc.get("fitness", 50))
    card.rotations = _c(0.5 * sc.get("fitness", 50) + 0.5 * sc.get("physio", 50))
    card.composure = _c(0.5 * card.composure + 0.5 * sc.get("physio", 50))
    card.leadership = _c(0.6 * card.leadership + 0.4 * (25 + 0.7 * rep))
    card.instincts = _c(card.instincts - 6)
    card.recruiting = _c(card.recruiting - 4)
    card.growth = card.development
    card.standard = card.leadership
    card.career_wins = card.career_losses = card.championships = 0
    card.seasons_coached = 0
    card.career_history = []
    card.hc_meter = 0
    card.background = "Former strength and conditioning coach"
    card.is_former_player, card.former_player_id = False, None
    card.contract_salary = card.contract_years_remaining = card.contract_buyout = 0
    # A new identity: tactics and career state are keyed on the coach id.
    card.tactical_profile = {}
    card.career_development = {}
    ensure_coach_tactical_profile(card)
    state = ensure(card)
    state["reputation"] = round(rep, 3)
    state["sc_career"] = career_summary(sc)
    if role != origin:
        appoint(card, role)
    return card


def candidates(dynasty, year: int, human: str = "") -> List[dict]:
    """Working S&C coaches a program could hire as a coach this offseason."""
    from . import nil_economy as ne
    st = ne.state(dynasty)
    out = []
    for team, sc in sorted(st["scs"].items()):
        if team == human or not fo.is_sc(sc) or sc.get("age", 45) > SC_COACH_MAX_AGE:
            continue
        if year - int(sc.get("since", year)) < SC_SETTLED_SEASONS or not wants_coaching(sc):
            continue
        roles = roles_open_to(sc)
        if roles:
            out.append({"team": team, "sc": sc, "roles": roles})
    return out


def run(dynasty, portal, staffs: Dict[str, dict], team_prestige: Dict[str, int], year: int,
        human: str = "") -> List[dict]:
    """Let qualified S&C coaches contest the seats the portal filled with
    newcomers. Mutates `staffs`, `portal.hires` and the front office state.
    Returns the moves made."""
    from . import nil_economy as ne
    from .coaching import calculate_coach_salary
    from .coaching_portal import _gale_shapley, _team_score_coach
    from .coach_roles import POSITION_ROLES
    from .position_staff import position_salary
    st = ne.state(dynasty)
    seed = ne._seed(dynasty)
    cands = candidates(dynasty, year, human)
    if not cands:
        return []
    # Seats a newcomer holds. Key results by the card object, not an id.
    seats = {}
    for i, h in enumerate(portal.hires):
        team, role = h.get("to_team"), h.get("role")
        if team == human or role not in ROLE_KIND:
            continue
        if h.get("reason") not in ("generated_fill", "free_agent"):
            continue
        holder = (staffs.get(team) or {}).get(role)
        if holder is None or holder.coach_id != h.get("coach_id"):
            continue
        seats[(team, role)] = (i, holder)
    if not seats:
        return []
    cards: Dict[tuple, object] = {}
    by_id = {c["sc"]["id"]: c for c in cands}
    team_prefs: Dict[tuple, List[str]] = {}
    sc_prefs: Dict[str, dict] = {c["sc"]["id"]: {} for c in cands}
    for (team, role), (_, holder) in sorted(seats.items()):
        p = team_prestige.get(team, 50)
        rng = stable_rng(f"{VERSION}:seat:{seed}:{year}:{team}:{role}")
        bar = _team_score_coach(holder, role, p, rng)
        scored = []
        for c in cands:
            sc = c["sc"]
            if role not in c["roles"]:
                continue
            kind = ROLE_KIND[role]
            if p < team_prestige.get(c["team"], 50) - SC_STEP_DOWN[kind]:
                continue
            card = sc_to_coach(sc, role, year, team_prestige.get(c["team"], 50))
            score = _team_score_coach(card, role, p, rng) + (SC_OWN_PROGRAM_BONUS if c["team"] == team else 0.0)
            if score <= bar:
                continue
            cards[(sc["id"], role)] = card
            scored.append((score, sc["id"]))
            sc_prefs[sc["id"]][(team, role)] = (JOB_WORTH[kind] + 0.5 * p
                                                + (SC_OWN_PROGRAM_BONUS if c["team"] == team else 0.0)
                                                + rng.uniform(-3, 3))
        scored.sort(key=lambda t: (-t[0], t[1]))
        if scored:
            team_prefs[(team, role)] = [sid for _, sid in scored[:5]]
    if not team_prefs:
        return []
    matches = _gale_shapley(team_prefs, sc_prefs)
    limit = max(1, len(st["scs"]) // SC_MOVES_PER_TEAMS)
    picked = sorted(matches.items(), key=lambda kv: (-sc_prefs[kv[1]].get(kv[0], 0.0), kv[0]))[:limit]
    moves, opened = [], []
    for (team, role), sid in sorted(picked):
        c = by_id[sid]
        sc, old = c["sc"], c["team"]
        idx, holder = seats[(team, role)]
        card = cards[(sid, role)]
        rng = stable_rng(f"{VERSION}:contract:{seed}:{year}:{sid}")
        p = team_prestige.get(team, 50)
        years = rng.randint(3, 5) if role == "head_coach" else rng.randint(2, 4)
        salary = (position_salary(card, p, rng, role) if role in POSITION_ROLES
                  else calculate_coach_salary(card, rng=rng, target_role=role))
        card.team_name = team
        card.contract_salary, card.contract_years_remaining = salary, years
        card.contract_buyout = int(salary * years * 0.5)
        card.year_signed = year
        staffs.setdefault(team, {})[role] = card
        from .coach_career import reputation
        portal.hires[idx] = {
            "coach_name": card.full_name, "coach_id": card.coach_id, "from_team": old,
            "to_team": team, "role": role, "previous_role": "sc",
            "reputation": reputation(card), "reason": "sc_move", "former_player_id": None,
            "salary": salary, "years": years, "development": card.development,
            "overall": card.overall, "replaced": holder.full_name,
        }
        # She leaves the S&C ranks for good.
        hist = sc.setdefault("history", [])
        left = f"became {role_words(role)} at {team}"
        if hist and hist[-1].get("to") is None:
            hist[-1]["to"] = year
            hist[-1]["left"] = left
        from .coach_career import ensure
        ensure(card)["sc_career"]["programs"] = [dict(h) for h in hist]
        sc["team"] = None
        del st["scs"][old]
        st.setdefault("sc_alumni", {})[card.coach_id] = {"sc_id": sid, "name": fo.sc_name(sc),
                                                         "year": year, "team": team, "role": role}
        opened.append(old)
        ne._event(st, year, kind="sc_coach", team=team, old=old, sc=fo.sc_name(sc), id=sid,
                  role=role, role_label=role_words(role), coach_id=card.coach_id)
        moves.append({"sc_id": sid, "coach_id": card.coach_id, "name": fo.sc_name(sc),
                      "from_team": old, "to_team": team, "role": role,
                      "reputation": fo.sc_reputation(sc), "seasons": sc.get("seasons", 0)})
    if opened:
        ne._fill_sc_vacancies(dynasty, opened, year, why="left for a coaching job")
    return moves
