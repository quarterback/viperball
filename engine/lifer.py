"""The lifer head coach.

A head coach who has spent ten or more seasons in a row at one program has
become part of it. The program gains a small, steady lift in what she does:
on game day, in how her players develop, and in keeping players from leaving.
It models the stability long tenured staffs have in the real game. Winning
has nothing to do with it; only the years count.

The size follows an annuity: it starts small at ten seasons and compounds
each season after, up to a ceiling. Each season every area draws its own
lift between 80 percent of that season's ceiling and the ceiling, so the lift moves a little
from year to year and area to area. The lift belongs to the program: it
resets when she leaves. Head coaches only.

Taken from the bond annuity in the owner's tennis game (a head coach past
ten seasons at one school earns extra credit there); here the lift does not
depend on success.
"""
from __future__ import annotations

import random
from typing import Optional

LIFER_YEARS = 10        # seasons in a row at one program before the lift starts
LIFER_FLOOR = 0.009     # the lift in her tenth season, and the bottom of every draw
LIFER_CAP = 0.055       # the most the lift can reach
LIFER_GROWTH = 1.20     # the ceiling compounds by this each season past ten
LIFER_JITTER = 0.80    # a season's draw runs from this share of the ceiling up to it
AREAS = ("game_day", "development", "retention")


def tenure(hc, team: Optional[str] = None, year: Optional[int] = None) -> int:
    """Seasons in a row she has been head coach at her current program,
    from her career record (one stint per program and role, kept up by the
    dynasty each season). When `year` is given, the years since she signed
    count too, for coaches whose record starts with the save."""
    if hc is None or getattr(hc, "role", "head_coach") != "head_coach":
        return 0
    team = team or getattr(hc, "team_name", "") or ""
    total, last_start = 0, None
    for stop in reversed(list(getattr(hc, "career_history", None) or [])):
        if getattr(stop, "team_name", "") != team or getattr(stop, "role", "") != "head_coach":
            break
        if last_start is not None and getattr(stop, "year_end", None) not in (last_start - 1, None):
            break
        start = int(getattr(stop, "year_start", 0) or 0)
        end = int(getattr(stop, "year_end", start) or start)
        total += max(1, end - start + 1)
        last_start = start
    signed = int(getattr(hc, "year_signed", 0) or 0)
    if year is not None and signed and getattr(hc, "team_name", "") == team:
        total = max(total, int(year) - signed)
    return total


def ceiling(years: int) -> float:
    """The most the lift can be this season, 0 before ten seasons."""
    if years < LIFER_YEARS:
        return 0.0
    return min(LIFER_CAP, LIFER_FLOOR * LIFER_GROWTH ** (years - LIFER_YEARS))


def lift(hc, area: str, year: int, team: Optional[str] = None) -> float:
    """This season's lift in one area, as a share (0.009 means 0.9 percent)."""
    years = tenure(hc, team, year)
    top = ceiling(years)
    if top <= 0.0:
        return 0.0
    key = f"lifer:{getattr(hc, 'coach_id', '')}:{team or getattr(hc, 'team_name', '')}:{year}:{area}"
    # A small jitter just under the annuity's value for the season.
    return random.Random(key).uniform(max(LIFER_FLOOR, LIFER_JITTER * top), top)


def season_of(hc) -> int:
    """The season she is coaching now, from her record: the season after the
    last one recorded (the dynasty records a season when it ends)."""
    hist = list(getattr(hc, "career_history", None) or [])
    if hist and getattr(hist[-1], "year_end", None) is not None:
        return int(hist[-1].year_end) + 1
    return 0


def factor(staff, area: str, year: int, team: Optional[str] = None) -> float:
    hc = (staff or {}).get("head_coach") if isinstance(staff, dict) else None
    return 1.0 + lift(hc, area, year, team)
