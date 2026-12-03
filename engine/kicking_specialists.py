"""Defensive kicking: who kicks, how players are made, taught and recruited.

The Discount and Interception Mark Rule (December 2026) lets the player who
intercepts mark the ball and take a free kick herself. Most interceptors are
defenders who kick modestly, so free kicks go in about one time in four.
Kicking accuracy itself is never raised here. Instead kicking matters more
for the positions that intercept, and a few of those players are kicking
specialists:

* Zeroback: kicking is her primary skill (the generation offsets already
  say so; nothing extra here).
* Keeper: a significant secondary skill. The **ball playing Keeper** is the
  archetype that combines coverage, ball skills and kicking
  (game_engine.assign_archetype).
* Defensive back: the Vipers and flankers who play defensive back
  (engine/position_fit.py) value kicking as a secondary skill.
* Viper and flanker: it depends on the archetype. A hybrid Viper or a diving
  wing kicks more than a speed flanker.
* Linemen: an occasional specialty.

Three places use the same table, `importance`:

1. Generation. A new player (opening rosters, recruits, high school players,
   portal players) may be a kicking specialist, with a chance of
   SPECIALTY_RATE times her importance. A specialist's kicking ratings are
   raised by SPECIALTY_BOOST. Everyone else is rolled as before, so league
   kicking rises only for the specialists.
2. Development (engine/dev_stock.py). The special teams coordinator teaches
   kicking to Keepers and defensive backs with her full coordinator voice,
   to the defensive backs once they show some kicking (STC_EYE).
3. Recruiting (engine/recruiting.py). CPU programs add a kicking fit to the
   score of a recruit whose kicking stands above her other ratings, scaled
   by her importance.
"""
from __future__ import annotations

import random
from types import SimpleNamespace
from typing import Dict, Optional

KICK_ATTRS = ("kicking", "kick_accuracy", "kick_power")
FLANKERS = ("Halfback", "Wingback", "Slotback")
BACKS = ("Viper",) + FLANKERS

# How much kicking matters, 0 to 1, by position.
POSITION_IMPORTANCE: Dict[str, float] = {
    "Wide Monitor": .75,
    "Rover": .25,
    "Zeroback": 1.0,
    "Keeper": 0.6,
    "Offensive Line": 0.05,
    "Defensive Line": 0.05,
}
# A Viper or flanker who plays defensive back.
DEFENSIVE_BACK = 0.35
# By archetype, for Vipers, flankers and Keepers.
ARCHETYPE_IMPORTANCE: Dict[str, float] = {
    "hybrid_viper": 0.3, "receiving_viper": 0.1, "decoy_viper": 0.1, "power_viper": 0.05,
    "diving_wing": 0.35, "reliable_flanker": 0.2, "power_flanker": 0.1,
    "speed_flanker": 0.05, "elusive_flanker": 0.05,
    "ball_playing_keeper": 1.0, "sure_hands_keeper": 0.6,
}

# Generation: the chance of a kicking specialist is SPECIALTY_RATE times her
# importance (a Keeper 24 percent, a defensive back 14, a lineman 2). A
# specialist gains about SPECIALTY_BOOST points (mean, sd) on each kicking
# rating. Zerobacks are kickers already and get no specialty roll.
SPECIALTY_RATE = 0.4
SPECIALTY_BOOST = {"kicking": (10.0, 3.0), "kick_accuracy": (10.0, 3.0), "kick_power": (7.0, 3.0)}

# Development: the special teams coordinator's reach (a share of the full
# coordinator voice) to Keepers, and to defensive backs whose kicking is at
# least STC_EYE. Everyone else hears her at dev_stock.STC_REACH.
STC_KEEPER_REACH = 1.0
STC_BACK_REACH = 1.0
STC_EYE = 40

# Recruiting: most a recruit's score can rise for her kicking, as a share.
# The fit is (kicking mean less her other ratings' mean) / 30, between 0 and
# 1, times her importance, times this.
RECRUIT_KICK_FIT = 0.10


def _get(p, attr, default=35.0):
    if isinstance(p, dict):
        return float(p.get(attr, default))
    v = getattr(p, attr, None)
    if v is None:
        v = getattr(p, "true_" + attr, default)
    return float(v)


def plays_defensive_back(p, position: Optional[str] = None) -> bool:
    """A Viper or flanker whose defensive back fit is at least her fit in her
    own group (engine/position_fit.py profiles)."""
    from engine.position_fit import PROFILES
    position = position or (p.get("position") if isinstance(p, dict) else getattr(p, "position", ""))
    if position not in BACKS:
        return False
    own = "Viper" if position == "Viper" else "flanker"
    score = lambda g: sum(_get(p, a) * w for a, w in PROFILES[g].items())
    return score("defensive back") >= score(own)


def archetype_of(p, position: str) -> str:
    """The engine's archetype for a set of ratings (game_engine.assign_archetype)."""
    from engine.game_engine import assign_archetype
    from engine.position_fit import CORE
    ns = SimpleNamespace(position=position, **{a: _get(p, a) for a in CORE})
    try:
        return assign_archetype(ns)
    except Exception:
        return "none"


def importance(position: str, archetype: str = "none", defensive_back: bool = False) -> float:
    """How much kicking matters for this player, 0 to 1."""
    if position == "Zeroback":
        return 1.0
    value = POSITION_IMPORTANCE.get(position, 0.0)
    value = max(value, ARCHETYPE_IMPORTANCE.get(archetype or "none", 0.0) if position in BACKS + ("Keeper",) else 0.0)
    if defensive_back and position in BACKS:
        value = max(value, DEFENSIVE_BACK)
    return value


def importance_of(p, position: Optional[str] = None) -> float:
    position = position or (p.get("position") if isinstance(p, dict) else getattr(p, "position", ""))
    if position == "Zeroback":
        return 1.0
    if position in ("Offensive Line", "Defensive Line"):
        return POSITION_IMPORTANCE[position]
    return importance(position, archetype_of(p, position), plays_defensive_back(p, position))


def _specialty_rng(stats: dict, position: str) -> random.Random:
    """The specialty draw comes from the player's own rolled ratings, not
    from the generator's random stream, so adding it moved no other roll:
    every league, class and test seed rolls the same players as before."""
    from engine.stable_hash import stable_hash
    key = (position,) + tuple(stats.get(a) for a in sorted(stats) if a in _RATING_KEYS)
    return random.Random(stable_hash(("kicking_specialty",) + key))


_RATING_KEYS = ("speed", "stamina", "kicking", "lateral_skill", "tackling", "agility",
                "power", "awareness", "hands", "kick_power", "kick_accuracy")


def apply_specialty(stats: dict, position: str, rng=None, ceiling: int = 96) -> bool:
    """Maybe make a freshly rolled player a kicking specialist. Mutates the
    stats dict (the eleven ratings). Returns True for a specialist. `rng` is
    accepted for the callers' symmetry but not drawn from (_specialty_rng)."""
    if position == "Zeroback":
        return False
    chance = SPECIALTY_RATE * importance_of(stats, position)
    rng = _specialty_rng(stats, position)
    if chance <= 0 or rng.random() >= chance:
        return False
    for attr, (mean, sd) in SPECIALTY_BOOST.items():
        if attr in stats:
            stats[attr] = max(10, min(ceiling, int(round(stats[attr] + rng.gauss(mean, sd)))))
    return True


def recruit_kicking_fit(recruit) -> float:
    """Share added to a CPU program's score for a recruit: kicking that
    stands above her other ratings, at a position where kicking matters.
    Zerobacks are left to the overall rating, which already weighs kicking
    heavily for them."""
    position = getattr(recruit, "position", "")
    if position == "Zeroback":
        return 0.0
    from engine.position_fit import CORE
    kick = sum(_get(recruit, a) for a in KICK_ATTRS) / len(KICK_ATTRS)
    others = [a for a in CORE if a not in KICK_ATTRS]
    base = sum(_get(recruit, a) for a in others) / len(others)
    edge = max(0.0, min(1.0, (kick - base) / 30.0))
    if edge <= 0:
        return 0.0
    return RECRUIT_KICK_FIT * importance_of(recruit, position) * edge


def stc_reach(position: str, card) -> Optional[float]:
    """The special teams coordinator's reach to this player, as a share of a
    coordinator's voice, or None for the ordinary reach."""
    if position == "Keeper":
        return STC_KEEPER_REACH
    if position in BACKS and _get(card, "kicking", 0) >= STC_EYE and plays_defensive_back(card, position):
        return STC_BACK_REACH
    return None
