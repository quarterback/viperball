"""Programs a player adds to the league.

A program added here gets a full roster from its starting level (the program
archetypes in scripts/generate_rosters.py), a prestige that fits that level,
and a home state that drives recruiting: recruits weigh the miles from home,
and the first roster's names and hometowns come from the state's region.
Colors are kept with the program so the site can draw it.

Dynasties keep these specs in dynasty.custom_programs and build the teams at
the next season start. Single seasons keep them in season.custom_programs.
"""
import re
import sys
from pathlib import Path
from typing import Iterable, List, Optional

from engine.home_miles import STATE_LATLON

_root = str(Path(__file__).resolve().parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

STATES = sorted(STATE_LATLON)
_HEX = re.compile(r"^#[0-9a-f]{6}$")
DEFAULT_PRESTIGE = 45


def clean_state(value) -> str:
    """A two letter postal code the distance table knows, or ''."""
    state = (value or "").strip().upper()
    return state if state in STATE_LATLON else ""


def clean_colors(values: Iterable) -> List[str]:
    """Up to two #rrggbb colors, lower case. Anything else is dropped."""
    out = []
    for value in values or []:
        if isinstance(value, str) and _HEX.match(value.strip().lower()):
            out.append(value.strip().lower())
    return out[:2]


def prestige_for(archetype: Optional[str]) -> int:
    """The middle of a starting level's prestige range."""
    from scripts.generate_rosters import PROGRAM_ARCHETYPES
    level = PROGRAM_ARCHETYPES.get(archetype or "")
    if not level:
        return DEFAULT_PRESTIGE
    low, high = level["prestige_range"]
    return int(round((low + high) / 2))


def make_spec(team_name: str, conference: str, abbreviation: str = "", mascot: str = "",
              city: str = "", state: str = "", program_archetype: Optional[str] = None,
              prestige: Optional[int] = None, colors: Iterable = ()) -> dict:
    """Check a new program's fields and return the spec to store.

    Raises ValueError with a plain message when a field can't be used.
    """
    from scripts.generate_rosters import PROGRAM_ARCHETYPES
    name = (team_name or "").strip()
    if not name:
        raise ValueError("Give the program a name.")
    conf = (conference or "").strip()
    if not conf:
        raise ValueError("Choose a conference for the program.")
    home = clean_state(state)
    if not (state or "").strip():
        raise ValueError(f"Choose a home state for {name}. Recruiting measures miles from it.")
    if not home:
        raise ValueError(f"'{state}' isn't a state the game knows. Use a two letter code such as OH.")
    level = program_archetype or None
    if level and level not in PROGRAM_ARCHETYPES:
        raise ValueError(f"'{level}' isn't a starting level.")
    return {
        "team_name": name,
        "abbreviation": (abbreviation or "").strip().upper()[:5] or name[:4].upper(),
        "mascot": (mascot or "").strip() or "Team",
        "city": (city or "").strip(),
        "state": home,
        "program_archetype": level,
        "prestige": int(prestige) if prestige else prestige_for(level),
        "conference": conf,
        "colors": clean_colors(colors),
    }


def build_team(spec: dict):
    """Generate the program's Team: roster from its starting level, names and
    hometowns from its home state."""
    from engine.game_engine import generate_team_on_the_fly
    from scripts.generate_names import build_geo_pipeline
    name = spec["team_name"]
    home = clean_state(spec.get("state"))
    team = generate_team_on_the_fly(
        team_name=name,
        abbreviation=spec.get("abbreviation") or name[:4].upper(),
        mascot=spec.get("mascot") or "Team",
        recruiting_pipeline=build_geo_pipeline(home) if home else None,
        program_archetype=spec.get("program_archetype"),
    )
    team.city = spec.get("city", "")
    team.state = home
    team.prestige = int(spec.get("prestige") or prestige_for(spec.get("program_archetype")))
    return team


def colors_for(team_name: str, sessions: dict) -> List[str]:
    """A custom program's colors, from any open dynasty or season."""
    for session in (sessions or {}).values():
        for owner in (session.get("dynasty"), session.get("season")):
            for spec in getattr(owner, "custom_programs", None) or []:
                if isinstance(spec, dict) and spec.get("team_name") == team_name:
                    colors = clean_colors(spec.get("colors"))
                    if colors:
                        return colors
    return []
