"""Line play ratings: pass rush technique, pass rush strength, run stop,
pass block and run block.

Before November 30 2026 a player had no rating for winning at the line, so
the sack contest and the run backfield stop blended power, speed and
tackling and could not tell a great rusher from a strong, fast athlete.

Five ratings on the current rating scale (a median player is 35, stars
reach the 60s to 80s). Pass rush is split in two, as Front Office Football
does, so there are technique rushers and power rushers:

* pass_rush_technique: beating a blocker with hands, moves and bend
* pass_rush_strength: driving a blocker back into the kicker
* run_stop: holding a gap, shedding a block and getting into the backfield
* pass_block: keeping a rusher off the kicker
* run_block: moving a defender off the ball on a run

Tackling still finishes a play and awareness still reads it.

Players who have no stored value (old saves, team files, any generator that
does not set one) get one here, from position, archetype and the ratings
they already have, plus a personal technique roll seeded by the player's
name, so the same player always gets the same numbers and some players are
real standouts. Nothing here draws from the global random generator.

Composites are what the contests use: the rating itself carries most of
the weight, with power and quickness behind it (Football GM blends its raw
line ratings with strength and speed the same way).
"""
from __future__ import annotations

import random
import zlib

FRONT_ATTRS = ("pass_rush_technique", "pass_rush_strength", "run_stop",
               "pass_block", "run_block")

FRONT_LABELS = {
    "pass_rush_technique": "Pass rush technique",
    "pass_rush_strength": "Pass rush strength",
    "run_stop": "Run stop",
    "pass_block": "Pass block",
    "run_block": "Run block",
}

# Position offsets on the current scale, added to the base blend.
# "pass_rush" applies to both pass rush ratings.
_POSITION_OFFSETS = {
    "Defensive Line": {"pass_rush_technique": 12, "pass_rush_strength": 0, "run_stop": 7, "pass_block": -16, "run_block": -16},
    "Offensive Line": {"pass_rush": -16, "run_stop": -12, "pass_block": 7, "run_block": 7},
    "Keeper":         {"pass_rush": -14, "run_stop": -3, "pass_block": -12, "run_block": -12},
    "Zeroback":       {"pass_rush": -16, "run_stop": -12, "pass_block": -8, "run_block": -12},
    "Viper":          {"pass_rush": -9, "run_stop": -8, "pass_block": -5, "run_block": -6},
    "Halfback":       {"pass_rush": -9, "run_stop": -7, "pass_block": -3, "run_block": -4},
    "Wingback":       {"pass_rush": -9, "run_stop": -7, "pass_block": -5, "run_block": -6},
    "Slotback":       {"pass_rush": -9, "run_stop": -7, "pass_block": -5, "run_block": -6},
    "Seagull":        {"pass_rush": -6, "run_stop": -5, "pass_block": -4, "run_block": -4},
    "Concierge":      {"pass_rush": -16, "run_stop": -10, "pass_block": 12, "run_block": 10},
    "Upback":         {"pass_rush": -8, "run_stop": -4, "pass_block": 5, "run_block": 7},
    "Rover":          {"pass_rush_technique": 5, "run_stop": 6},
    "Wide Monitor":   {"pass_rush": -14, "pass_block": -9, "run_block": -10},
    "Split End":      {"pass_block": -11, "run_block": -9},
}

# Archetype leanings. The line archetypes are read from these ratings
# (assign_line_archetype), so they are not used to derive them.
_ARCHETYPE_OFFSETS = {
    "power_viper": {"run_block": 6, "pass_block": 4},
    "power_flanker": {"run_block": 5, "pass_block": 4},
    "reliable_flanker": {"pass_block": 3},
    "tackle_keeper": {"run_stop": 5, "pass_rush_strength": 2},
    "return_keeper": {"run_stop": -2, "pass_rush_technique": 2},
}

LINE_ARCHETYPES = {
    "edge_rusher": {"label": "Edge Rusher",
                    "description": "Technique rusher: wins around the corner with hands and bend"},
    "power_rusher": {"label": "Power Rusher",
                     "description": "Drives the blocker straight back into the kicker"},
    "run_stuffer": {"label": "Run Stuffer",
                    "description": "Holds the gap and meets runners in the backfield"},
    "two_way_dl": {"label": "Two-Way Lineman",
                   "description": "Rushes and stops the run about equally well"},
    "pass_protector": {"label": "Pass Protector",
                       "description": "Keeps rushers off the kicker"},
    "road_grader": {"label": "Road Grader",
                    "description": "Moves defenders off the ball on runs"},
    "balanced_ol": {"label": "Balanced Lineman",
                    "description": "Blocks for the run and the kick about equally well"},
}


def _clamp(v):
    return int(max(10, min(96, round(v))))


def _g(p, attr, default=35):
    v = getattr(p, attr, default)
    return default if v is None else v


def _name_of(p):
    name = getattr(p, "name", None)
    if not name:
        first = getattr(p, "first_name", "") or ""
        last = getattr(p, "last_name", "") or ""
        name = f"{first} {last}".strip()
    return name or str(getattr(p, "player_id", "")) or "player"


def derive_front_ratings(p) -> dict:
    """The five line ratings for a player-like object that has none stored.

    Deterministic per player (seeded by name). Built from the ratings the
    player already has, a position offset, an archetype lean, a personal
    technique roll (standard deviation 8) and, for linemen, leans between
    the skills of the side they play: rusher or run stuffer, technique or
    power rusher, pass protector or road grader.
    """
    power, speed, agility = _g(p, "power"), _g(p, "speed"), _g(p, "agility")
    tackling, awareness = _g(p, "tackling"), _g(p, "awareness")
    base = {
        "pass_rush_technique": 0.45 * speed + 0.35 * agility + 0.20 * awareness,
        "pass_rush_strength": 0.70 * power + 0.30 * tackling,
        "run_stop": 0.40 * power + 0.35 * tackling + 0.25 * awareness,
        "pass_block": 0.50 * power + 0.30 * awareness + 0.20 * agility,
        "run_block": 0.60 * power + 0.25 * agility + 0.15 * awareness,
    }
    pos = getattr(p, "position", "") or ""
    offs = dict(_POSITION_OFFSETS.get(pos, {}))
    if "pass_rush" in offs:
        offs.setdefault("pass_rush_technique", offs["pass_rush"])
        offs.setdefault("pass_rush_strength", offs["pass_rush"])
    arch = _ARCHETYPE_OFFSETS.get(getattr(p, "archetype", "") or "", {})
    rng = random.Random(zlib.crc32(("front:" + _name_of(p)).encode("utf-8")))
    technique = rng.gauss(0, 8)
    lean = rng.gauss(0, 7)       # rusher (+) or run stuffer (-); OL: pass (+) or run (-)
    style = rng.gauss(0, 7)      # technique rusher (+) or power rusher (-)
    out = {}
    for a in FRONT_ATTRS:
        v = base[a] + offs.get(a, 0) + arch.get(a, 0) + technique + rng.gauss(0, 4)
        if pos == "Defensive Line":
            if a.startswith("pass_rush"):
                v += lean + (style if a == "pass_rush_technique" else -style)
            elif a == "run_stop":
                v -= lean
        elif pos == "Offensive Line":
            v += lean if a == "pass_block" else -lean if a == "run_block" else 0
        out[a] = _clamp(v)
    return out


def ensure_front_ratings(p):
    """Fill any missing (zero or absent) line rating on p in place."""
    missing = [a for a in FRONT_ATTRS if not getattr(p, a, 0)]
    if not missing:
        return p
    derived = derive_front_ratings(p)
    for a in missing:
        try:
            setattr(p, a, derived[a])
        except (AttributeError, TypeError):
            pass
    return p


def rating(p, attr) -> int:
    """A line rating, derived on first use when the player has none."""
    v = getattr(p, attr, 0)
    if v:
        return v
    ensure_front_ratings(p)
    return getattr(p, attr, 0) or derive_front_ratings(p)[attr]


def front_kwargs(p) -> dict:
    """The line ratings of p as keyword arguments, for building a Player or
    PlayerCard from another player object."""
    return {a: rating(p, a) for a in FRONT_ATTRS}


# ── Composites the contests use (current scale) ──

def pass_rush_composite(p) -> float:
    """The better of the two rush styles carries most of the weight, so a
    pure technique rusher or a pure power rusher can both be elite."""
    tech = (0.60 * rating(p, "pass_rush_technique") + 0.25 * _g(p, "speed")
            + 0.15 * _g(p, "agility"))
    strength = 0.60 * rating(p, "pass_rush_strength") + 0.40 * _g(p, "power")
    return 0.70 * max(tech, strength) + 0.30 * min(tech, strength)


def run_stop_composite(p) -> float:
    return (0.55 * rating(p, "run_stop") + 0.20 * _g(p, "power")
            + 0.15 * _g(p, "tackling") + 0.10 * _g(p, "awareness"))


def pass_block_composite(p) -> float:
    return (0.60 * rating(p, "pass_block") + 0.25 * _g(p, "power")
            + 0.15 * _g(p, "awareness"))


def run_block_composite(p) -> float:
    return (0.60 * rating(p, "run_block") + 0.25 * _g(p, "power")
            + 0.15 * _g(p, "agility"))


def rush_style(p) -> str:
    """"technique" or "power", whichever of her two rush ratings is higher."""
    return ("technique" if rating(p, "pass_rush_technique") >= rating(p, "pass_rush_strength")
            else "power")


def assign_line_archetype(p) -> str:
    """Edge Rusher, Power Rusher, Run Stuffer or Two-Way for the defensive
    line; Pass Protector, Road Grader or Balanced for the offensive line."""
    pos = getattr(p, "position", "")
    if pos == "Defensive Line":
        tech, stren = rating(p, "pass_rush_technique"), rating(p, "pass_rush_strength")
        d = max(tech, stren) - rating(p, "run_stop")
        if d >= 6:
            return "edge_rusher" if tech >= stren else "power_rusher"
        return "run_stuffer" if d <= -6 else "two_way_dl"
    if pos == "Offensive Line":
        d = rating(p, "pass_block") - rating(p, "run_block")
        return "pass_protector" if d >= 6 else "road_grader" if d <= -6 else "balanced_ol"
    return "none"


# ── Team front grades ──

def front_grades(players) -> dict:
    """Pass rush, run stop, pass block and run block grades for a roster:
    the mean composite of the best four defensive linemen (rush), best five
    (run stop), best five offensive linemen (blocks). Current scale."""
    dl = [p for p in players if getattr(p, "position", "") == "Defensive Line"]
    ol = [p for p in players if getattr(p, "position", "") == "Offensive Line"]

    def top(group, fn, n):
        vals = sorted((fn(p) for p in group), reverse=True)[:n]
        return round(sum(vals) / len(vals), 1) if vals else 0.0
    return {
        "pass_rush": top(dl, pass_rush_composite, 4),
        "run_stop": top(dl, run_stop_composite, 5),
        "pass_block": top(ol, pass_block_composite, 5),
        "run_block": top(ol, run_block_composite, 5),
    }


def letter_grade(value, mean=35.0, sd=7.0) -> str:
    """A letter for a front grade against a league mean and spread."""
    z = (value - mean) / max(1.0, sd)
    for cut, g in ((1.5, "A+"), (1.0, "A"), (0.5, "B+"), (0.0, "B"),
                   (-0.5, "C+"), (-1.0, "C"), (-1.5, "D")):
        if z >= cut:
            return g
    return "F"


# ── Per game disruption ──

# Points per event. Interceptions are earned in coverage; a fumble
# recovery (a bell) partly falls to whoever is near the ball, so it counts
# half as much.
DISRUPTION_WEIGHTS = {
    "sacks": 3.0, "tfl": 2.0, "stuffs": 1.0, "hurries": 0.75,
    "interceptions": 4.0, "recoveries": 2.0, "passes_defended": 1.5, "tackles": 0.25,
}


def disruption_parts(s: dict) -> dict:
    """Counts behind the disruption score from one player's game line.

    In the box score sacks and tackles for loss are separate (a sack is not
    also a tackle for loss). Run stuffs count runs stopped for no gain or a
    loss, so the stuff part here is the stops for no gain only."""
    tfl = s.get("tfl", 0) or 0
    return {
        "sacks": s.get("sacks", 0) or 0,
        "tfl": tfl,
        "stuffs": max(0, (s.get("run_stuffs", 0) or 0) - tfl),
        "hurries": s.get("hurries", 0) or 0,
        "interceptions": s.get("def_ints", s.get("kick_pass_ints", 0)) or 0,
        "recoveries": s.get("keeper_bells", 0) or 0,
        "passes_defended": s.get("kick_deflections", 0) or 0,
        "tackles": s.get("tackles", 0) or 0,
    }


def disruption_score(s: dict) -> float:
    parts = disruption_parts(s)
    return round(sum(DISRUPTION_WEIGHTS[k] * v for k, v in parts.items()), 2)


def disruption_note(name: str, s: dict) -> str:
    """Plain words for a standout defensive line, e.g.
    "Kira Thompson had 3 sacks and 2 tackles for loss"."""
    parts = disruption_parts(s)
    bits = []

    def n(v, one, many):
        v = int(v) if float(v).is_integer() else v
        return f"{v} {one if v == 1 else many}"
    if parts["sacks"]:
        bits.append(n(parts["sacks"], "sack", "sacks"))
    if parts["tfl"]:
        bits.append(n(parts["tfl"], "tackle for loss", "tackles for loss"))
    if parts["interceptions"]:
        bits.append(n(parts["interceptions"], "interception", "interceptions"))
    if parts["recoveries"] and len(bits) < 3:
        bits.append(n(parts["recoveries"], "fumble recovery", "fumble recoveries"))
    if parts["stuffs"] >= 2:
        bits.append(n(parts["stuffs"], "run stopped for no gain", "runs stopped for no gain"))
    if parts["hurries"] >= 2 and len(bits) < 3:
        bits.append(n(parts["hurries"], "hurry", "hurries"))
    if parts["passes_defended"] and len(bits) < 3:
        bits.append(n(parts["passes_defended"], "pass defended", "passes defended"))
    if not bits:
        return ""
    text = bits[0] if len(bits) == 1 else ", ".join(bits[:-1]) + " and " + bits[-1]
    return f"{name} had {text}"
