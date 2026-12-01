"""Scouting fog for college players: what your staff thinks a player is.

Ported from the owner's baseball game (o27v2/college.py), adapted for
Viperball and for the Front Office Football College Years idea that the
ratings you see depend on your staff.

The model
---------
* Every player carries a FOG value, a whole number of rating points drawn
  once from the player id (FOG_RANGE). Some players are easy to read, some
  are not. Nothing is stored: the same id always gives the same fog, so
  old saves get it with no migration.
* Two reports exist for every player you do not own:
    - the ViperScout service, which every program reads, and
    - your own staff's report.
  Each one blurs the TRUE ratings by up to `fog x scale` points, where the
  scale comes from the quality of whoever wrote it. ViperScout is an
  average department (SERVICE_QUALITY). Your own scale comes from the head
  coach's recruiting rating and the position coach (or the coordinator who
  covers that group) for the player's position.
* Reports are redrawn every season and are deterministic per
  (season, source, player): reloading the page never changes a number.
* Potential is shown as a scouted range of stars, never the exact value.
* Players on your own roster are seen exactly. Your staff coaches them every
  day; the baseball game drops the fog once you own the player and so do we.
  This also keeps depth chart decisions honest: you set lineups on the
  numbers the engine plays.
* The fog is a VIEW layer only. The game engine always plays true ratings.

What changed from the baseball model
------------------------------------
* Baseball fog is uniform 7 to 31 on a 20 to 80 scale and the same for
  every team. Here fog is 4 to 16 on Viperball's 10 to 99 scale, and your
  staff's quality scales it: an elite staff reads a player to about a third
  of the fog, a poor one to all of it.
* Baseball reports blur potential grades only. Viperball shows current
  ratings with box score stats beside them, so we blur the current ratings
  and show potential as a star range.
* The baseball access lens (hidden gems who never show their grade in
  college) is not ported: in Viperball the engine plays true ratings and a
  lens would change play. The hidden gem idea survives as high fog.

Every constant below is a first pass, not tuned on a long save.
"""
from __future__ import annotations

import math
from typing import Dict, Iterable, Optional

from .coach_roles import stable_rng

# Ratings every college player carries.
BASE_ATTRS = ("speed", "stamina", "agility", "power", "awareness", "hands",
              "kicking", "kick_power", "kick_accuracy", "lateral_skill",
              "tackling")
# Front ratings, when the player has them (added by the front ratings work).
FRONT_ATTRS = ("pass_rush_technique", "pass_rush_strength", "run_stop", "pass_block", "run_block")
# Other ratings the site shows, when the player has them (zero means unset).
EXTRA_ATTRS = ("work_rate", "punting", "punt_distance", "punt_placement")

RATING_MIN, RATING_MAX = 10, 99

# First pass constants.
FOG_RANGE = (4, 16)        # per player fog, rating points
SERVICE_QUALITY = 0.45     # ViperScout reads like a slightly below middle staff
SCALE_BEST = 0.30          # an elite staff blurs by 30% of the fog
HEAD_WEIGHT = 0.6          # head coach recruiting share of staff quality
SCOUT_LEVEL_SCALE = {"none": 1.0, "basic": 0.8, "full": 0.5}  # recruit scouting trips
FOG_VERSION = "vb-fog-v1"

SERVICE_NAME = "ViperScout"
STAFF_NAME = "Your staff"


def _unit(rating) -> float:
    """A coach rating (25 to 95) as 0 to 1."""
    try:
        return max(0.0, min(1.0, (float(rating) - 25.0) / 70.0))
    except (TypeError, ValueError):
        return 0.5


def player_fog(player_id: str) -> int:
    """The player's fog in rating points. Fixed for life, from the id."""
    lo, hi = FOG_RANGE
    return stable_rng(f"{FOG_VERSION}:fog:{player_id}").randint(lo, hi)


def staff_quality(staff: Optional[dict], position: str) -> float:
    """How well a staff reads a player at this position, 0 to 1.

    Head coach recruiting carries most of it. The position coach for the
    group adds the rest: a dedicated position coach if the program has one,
    otherwise the coordinator who covers that group.
    """
    staff = staff or {}
    hc = staff.get("head_coach")
    head = _unit(getattr(hc, "recruiting", 50)) if hc is not None else 0.3
    from .coach_roles import position_role
    from .position_staff import assigned_coach
    role = position_role(position)
    pos_coach = assigned_coach(staff, role) if role else None
    if pos_coach is None:
        pos = 0.3
    else:
        pos = (_unit(getattr(pos_coach, "recruiting", 50))
               + _unit(getattr(pos_coach, "development", 50))) / 2.0
        if role not in staff:
            pos *= 0.8   # a coordinator covering the group sees less of it
    return HEAD_WEIGHT * head + (1.0 - HEAD_WEIGHT) * pos


def error_scale(quality: float) -> float:
    """Share of a player's fog that survives a department of this quality."""
    q = max(0.0, min(1.0, quality))
    return 1.0 - (1.0 - SCALE_BEST) * q


def attrs_of(subject) -> Iterable[str]:
    """The rated attributes this player has (base plus any front ratings)."""
    out = list(BASE_ATTRS)
    for a in FRONT_ATTRS + EXTRA_ATTRS:
        v = _raw(subject, a)
        if v is not None and v > 0:
            out.append(a)
    return out


def _raw(subject, attr):
    if isinstance(subject, dict):
        v = subject.get("true_" + attr, subject.get(attr))
    else:
        v = getattr(subject, "true_" + attr, None)
        if v is None:
            v = getattr(subject, attr, None)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _get(subject, name, default=None):
    if isinstance(subject, dict):
        return subject.get(name, default)
    return getattr(subject, name, default)


def true_ratings(subject) -> Dict[str, int]:
    """True ratings for a PlayerCard, engine Player, Recruit or dict."""
    return {a: int(_raw(subject, a)) for a in attrs_of(subject)}


def true_potential(subject) -> int:
    v = _get(subject, "true_potential") or _get(subject, "potential") or 3
    return max(1, min(5, int(v)))


def subject_id(subject) -> str:
    return str(_get(subject, "player_id") or _get(subject, "recruit_id")
               or _get(subject, "name") or "")


def overall_from(ratings: Dict[str, int], position: str) -> int:
    """The position weighted overall, same formula as PlayerCard.overall."""
    from .player_card import _get_position_weights, _FRONT_WEIGHTS
    from .thirteen import PROFILES

    profile = PROFILES.get(position)
    w = {a: weight for a, weight in profile.items() if a in ratings} if profile else dict(
        _get_position_weights(position))
    # The line play ratings count toward a lineman's overall, as on her card.
    for a, x in _FRONT_WEIGHTS.get(position, {}).items():
        if a in ratings:
            w[a] = x
    total = sum(w.values())
    raw = sum(ratings.get(a, 0) * w[a] for a in w) / total
    return min(99, max(10, int(raw)))


def _stars_range(center: float, half: float):
    lo = max(1, min(5, int(math.floor(center - half + 0.5))))
    hi = max(1, min(5, int(math.ceil(center + half - 0.5))))
    if hi < lo:
        lo, hi = hi, lo
    return lo, hi


def make_report(subject, *, source_key: str, label: str, season: int,
                scale: float, position: Optional[str] = None) -> dict:
    """One report on one player for one season.

    `source_key` is "service" or "team:<name>"; `scale` the share of the
    player's fog this department leaves in.
    """
    pid = subject_id(subject)
    position = position or _get(subject, "position", "") or ""
    fog = player_fog(pid)
    err = fog * max(0.0, scale)
    rng = stable_rng(f"{FOG_VERSION}:report:{season}:{source_key}:{pid}")
    # A department tends to over or under rate the whole player a little,
    # plus attribute by attribute noise. Both inside the same error band.
    lean = rng.uniform(-0.4, 0.4)
    ratings = {}
    for a, v in true_ratings(subject).items():
        u = max(-1.0, min(1.0, lean + rng.uniform(-0.6, 0.6)))
        ratings[a] = int(max(RATING_MIN, min(RATING_MAX, round(v + u * err))))
    # Potential: a centre that drifts with the error, and a width that grows
    # with it. A great read on an easy player shows one or two stars.
    pot = true_potential(subject)
    center = pot + rng.uniform(-1.0, 1.0) * err / 10.0
    half = 0.5 + err / 14.0
    lo, hi = _stars_range(center, half)
    return {"source": source_key, "label": label, "season": season,
            "error": int(round(err)), "ratings": ratings,
            "overall": overall_from(ratings, position),
            "potential_low": lo, "potential_high": hi}


def scouted_view(subject, *, viewer_team: Optional[str], owner_team: Optional[str],
                 staff: Optional[dict], season: int, scout_level: str = "none") -> dict:
    """What `viewer_team` sees of `subject`.

    Returns {"exact": True, ...true values} for your own players or when
    there is no viewer (a spectator league shows the truth). Otherwise
    {"exact": False, "service": report, "staff": report}.
    """
    position = _get(subject, "position", "") or ""
    if not viewer_team or (owner_team and owner_team == viewer_team):
        ratings = true_ratings(subject)
        return {"exact": True, "ratings": ratings,
                "overall": overall_from(ratings, position),
                "potential": true_potential(subject)}
    service = make_report(subject, source_key="service", label=SERVICE_NAME,
                          season=season, scale=error_scale(SERVICE_QUALITY),
                          position=position)
    own_scale = error_scale(staff_quality(staff, position))
    own_scale *= SCOUT_LEVEL_SCALE.get(scout_level or "none", 1.0)
    own = make_report(subject, source_key=f"team:{viewer_team}", label=STAFF_NAME,
                      season=season, scale=own_scale, position=position)
    return {"exact": False, "service": service, "staff": own}


def potential_text(lo: int, hi: int) -> str:
    """Plain words for a star range."""
    if lo == hi:
        return f"{lo} of 5"
    return f"{lo} to {hi} of 5"


def viewer_context(dynasty=None, season=None):
    """(viewer team, that team's staff, season year) for the site.

    The viewer is the human coach's program. No human team means a
    spectator view, which sees true ratings.
    """
    team = None
    coach = getattr(dynasty, "coach", None) if dynasty is not None else None
    if coach is not None and getattr(coach, "team_name", None):
        team = coach.team_name
    if not team and season is not None:
        humans = list(getattr(season, "human_teams", None) or [])
        team = humans[0] if humans else None
    staff = {}
    if team and dynasty is not None:
        staff = (getattr(dynasty, "_coaching_staffs", None) or {}).get(team, {}) or {}
    year = 0
    if dynasty is not None:
        year = int(getattr(dynasty, "current_year", 0) or 0)
    elif season is not None:
        year = int(getattr(season, "year", 0) or 0)
    return team, staff, year


LABELS = {
    "speed": "Speed", "agility": "Agility", "power": "Power", "stamina": "Stamina",
    "hands": "Hands", "lateral_skill": "Lateral skill", "awareness": "Awareness",
    "kicking": "Kicking", "kick_power": "Kick power", "kick_accuracy": "Kick accuracy",
    "punting": "Punting", "punt_distance": "Punt distance", "punt_placement": "Punt placement",
    "tackling": "Tackling", "work_rate": "Work rate",
    "pass_rush_technique": "Rush technique", "pass_rush_strength": "Rush strength", "run_stop": "Run stop",
    "pass_block": "Pass block", "run_block": "Run block",
}


def rows(view: dict) -> list:
    """Table rows for a fogged view: label, your staff, ViperScout."""
    if view.get("exact"):
        return []
    own, svc = view["staff"]["ratings"], view["service"]["ratings"]
    return [{"key": a, "label": LABELS.get(a, a.replace("_", " ").capitalize()),
             "staff": own[a], "service": svc.get(a)} for a in own]


def site_view(subject, *, dynasty=None, season=None, owner_team: Optional[str] = None,
              scout_level: str = "none") -> dict:
    """Everything a stats site page needs to show a player as you see them."""
    viewer, staff, year = viewer_context(dynasty, season)
    view = scouted_view(subject, viewer_team=viewer, owner_team=owner_team, staff=staff,
                        season=year, scout_level=scout_level)
    view["viewer"] = viewer
    view["own"] = bool(viewer and owner_team == viewer)
    if not view["exact"]:
        view["rows"] = rows(view)
        view["staff"]["potential_text"] = potential_text(
            view["staff"]["potential_low"], view["staff"]["potential_high"])
        view["service"]["potential_text"] = potential_text(
            view["service"]["potential_low"], view["service"]["potential_high"])
    if view["own"] and dynasty is not None and hasattr(dynasty, "dev_ledger"):
        from .dev_stock import development_line
        view["dev"] = development_line(dynasty.dev_ledger().get(subject_id(subject)))
    return view


def apply_estimates(row: dict, subject, *, dynasty=None, season=None,
                    owner_team: Optional[str] = None, scout_level: str = "none") -> dict:
    """Swap the true numbers in a serialized row for your staff's estimates.

    Used by list pages (portal, recruiting board). Leaves the row alone when
    the view is exact. Adds `estimated`, `service_overall` and
    `potential_text` so a template can say what the numbers are.
    """
    view = site_view(subject, dynasty=dynasty, season=season, owner_team=owner_team,
                     scout_level=scout_level)
    if view["exact"]:
        row["estimated"] = False
        return row
    own = view["staff"]
    for a, v in own["ratings"].items():
        if a in row:
            row[a] = v
        if "true_" + a in row:
            row["true_" + a] = v
    if "overall" in row:
        row["overall"] = own["overall"]
    if row.get("true_overall") is not None:
        row["true_overall"] = own["overall"]
    if isinstance(row.get("scouted"), dict):
        row["scouted"] = {a: own["ratings"].get(a, v) for a, v in row["scouted"].items()}
    for k in ("potential", "true_potential"):
        if k in row:
            row[k] = own["potential_text"]
    for k in ("development", "true_development"):
        row.pop(k, None)
    row["estimated"] = True
    row["service_overall"] = view["service"]["overall"]
    row["potential_text"] = own["potential_text"]
    return row
