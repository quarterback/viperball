"""Which games keep their full play by play.

The engine produces every play to simulate a game, but most finished games
are never opened again. Keeping all of that costs about 850 KB per game, or
about a gigabyte of memory and disk for a college season. So a finished game
keeps its full play by play only when a human controlled team played in it,
or when the season's keep_play_by_play setting is on (off by default).

Every other game keeps its score, team stats, player box lines, drive
summary and coaching records, plus a short play log with only the fields
the game reads later:

- engine/coach_learning.py: play values, situation cells, Seagull motion,
  rush calls (coach learning in a dynasty offseason)
- engine/fingerprint.py: team identity
- the ratings and team stats pages: quarter by quarter scoring

That trims a game to about a quarter of its size.
"""

from __future__ import annotations

_PLAY_KEYS = ("snap_possession", "possession", "play_type", "play_family",
              "down", "yards_to_go", "field_position", "result", "yards",
              "quarter", "home_score", "away_score")
_MOTION_KEYS = ("seagull_line", "seagull_viper", "defense_seagull")
_CALL_KEYS = ("defending_side", "intended_rushers")


def trim(fr: dict) -> dict:
    """A game result with the short play log in place of the full one."""
    if not fr or fr.get("trimmed"):
        return fr
    out = {k: v for k, v in fr.items() if k != "play_by_play"}
    plays = []
    for p in fr.get("play_by_play") or ():
        q = {k: p[k] for k in _PLAY_KEYS if k in p}
        motion = p.get("motion")
        if motion:
            q["motion"] = {k: motion[k] for k in _MOTION_KEYS if k in motion} or {"present": True}
        penalty = p.get("penalty")
        if penalty:
            q["penalty"] = ({"nullified": bool(penalty.get("nullified"))}
                            if isinstance(penalty, dict) else penalty)
        call = p.get("defensive_call")
        if call:
            q["defensive_call"] = {k: call.get(k) for k in _CALL_KEYS}
        plays.append(q)
    out["play_by_play"] = plays
    out["trimmed"] = True
    return out


def keeps_full(season, game) -> bool:
    if getattr(season, "keep_play_by_play", False):
        return True
    human = getattr(season, "human_teams", None) or ()
    return game.home_team in human or game.away_team in human
