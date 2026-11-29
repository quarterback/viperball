"""Team ratings on the game's 1 to 99 look.

Team averages sit low on the player scale (a median school is about 35), so a
raw 29 reads as awful next to player overalls in the 50s to 90s. For display,
each team rating is placed against every school in data/teams: the best school
in a category shows 99 and the weakest 40, the way sports games show team
ratings. Only the display changes; the engine keeps the raw averages.
"""
from __future__ import annotations

import glob
import os
from functools import lru_cache

CATEGORIES = (("Speed", "avg_speed"), ("Kicking", "kicking_strength"),
              ("Laterals", "lateral_proficiency"), ("Defense", "defensive_strength"),
              ("Stamina", "avg_stamina"))
FLOOR, TOP = 40, 99
_ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "teams")


@lru_cache(maxsize=1)
def ranges() -> dict:
    """{attr: (lowest, highest)} across every school file."""
    from engine.game_engine import load_team_from_json
    seen: dict = {}
    for path in sorted(glob.glob(os.path.join(_ROOT, "*.json"))):
        try:
            team = load_team_from_json(path)
        except Exception:
            continue
        for _, attr in CATEGORIES:
            v = getattr(team, attr, None)
            if v is None:
                continue
            lo, hi = seen.get(attr, (float(v), float(v)))
            seen[attr] = (min(lo, float(v)), max(hi, float(v)))
    return seen


def to_99(attr: str, raw) -> int:
    """A raw team average shown on the 40 to 99 game scale."""
    try:
        raw = float(raw)
    except (TypeError, ValueError):
        return FLOOR
    lo, hi = ranges().get(attr, (raw, raw))
    if hi <= lo:
        return 75
    return int(round(max(1, min(TOP, FLOOR + (TOP - FLOOR) * (raw - lo) / (hi - lo)))))


def card_ratings(team) -> list:
    """[[label, 40..99], ...] for a team object."""
    return [[label, to_99(attr, getattr(team, attr))] for label, attr in CATEGORIES
            if getattr(team, attr, None) is not None]
