"""Season calendar: a real date for every game.

The engine keeps its week numbers as each game's ID (regular weeks 1 to N,
playoff rounds 996 to 1000, bowls 1001 and up); this module turns them into
dates. generate_viperball_season_calendar is Ron's calendar: Saturdays
anchored on Rivalry Week, the Saturday after Thanksgiving, with the playoff
quarterfinals on New Year's Day, the semifinals on a Friday and the title
game on the third Monday of January.

How the game's weeks sit on it (decided 2026-12-06):
- The last regular week is Rivalry Week; earlier weeks count back a
  Saturday at a time, so a shorter season starts later.
- Bowls run from the week 16 Saturday to New Year's Day, several on some
  days: the top bowls on January 1, the next on December 31, the rest
  spread across the days before, smaller bowls first.
- The first playoff round is the week 16 Saturday. A 24 or 32 team bracket
  plays its opening round there and its second round the next Saturday,
  then the quarterfinals on January 1.
"""
from datetime import date, timedelta
from typing import Optional


def generate_viperball_season_calendar(year: int) -> list[dict]:
    """Generates exact Saturday anchor dates for any Viperball season year."""
    # 1. Find Thanksgiving (4th Thursday of November)
    nov_1 = date(year, 11, 1)
    days_to_thu = (3 - nov_1.weekday()) % 7  # Thursday = 3
    thanksgiving = nov_1 + timedelta(days=days_to_thu + 21)

    # 2. Rivalry Week (Week 13) is the Saturday after Thanksgiving
    week_13 = thanksgiving + timedelta(days=2)
    week_0 = week_13 - timedelta(weeks=13)

    schedule_dates = []
    for wk in range(0, 17):
        sat = week_0 + timedelta(weeks=wk)
        phase = (
            "Kickoff Showcase" if wk == 0 else
            "Non-Conference" if wk <= 3 else
            "Conference Play" if wk <= 12 else
            "Rivalry Week" if wk == 13 else
            "Conference Championships" if wk == 14 else
            "Service Academy Finale" if wk == 15 else
            "Playoff First Round"
        )
        schedule_dates.append({
            "season": year,
            "week": wk,
            "date": sat.isoformat(),
            "phase": phase,
            "bye_eligible": 4 <= wk <= 11
        })

    # 3. Postseason New Year's & Championship anchors (Year + 1)
    nyd = date(year + 1, 1, 1)
    # National Championship Monday is ~10-11 days after Semis (3rd Monday of Jan)
    jan_1 = date(year + 1, 1, 1)
    days_to_mon = (0 - jan_1.weekday()) % 7
    natty_monday = jan_1 + timedelta(days=days_to_mon + 14)
    semi_friday = natty_monday - timedelta(days=10)

    schedule_dates.extend([
        {"season": year, "week": 17, "date": nyd.isoformat(), "phase": "Playoff Quarterfinals", "bye_eligible": False},
        {"season": year, "week": 18, "date": semi_friday.isoformat(), "phase": "Playoff Semifinals", "bye_eligible": False},
        {"season": year, "week": 19, "date": natty_monday.isoformat(), "phase": "National Championship", "bye_eligible": False},
    ])
    return schedule_dates


DEFAULT_YEAR = 2026
BOWL_WEEK = 1001


def _anchors(year: int) -> dict:
    cal = {row["week"]: row for row in generate_viperball_season_calendar(year)}
    d = lambda wk: date.fromisoformat(cal[wk]["date"])
    return {"week_0": d(0), "week_13": d(13), "week_16": d(16),
            "quarters": d(17), "semis": d(18), "final": d(19), "phases": cal}


def season_year(season, fallback: Optional[int] = None) -> int:
    """The year a season starts in: the dynasty's year when it has one, else
    a year at the front of the season's name ("1995 CVL Season"), else the
    fallback, else 2026."""
    year = getattr(season, "calendar_year", None)
    if year:
        return int(year)
    import re
    m = re.match(r"\s*(1[89]\d\d|20\d\d|21\d\d)\b", str(getattr(season, "name", "") or ""))
    if m:
        return int(m.group(1))
    return int(fallback or DEFAULT_YEAR)


def last_regular_week(season) -> int:
    weeks = [g.week for g in (getattr(season, "schedule", None) or []) if 0 < g.week < 900]
    return max(weeks) if weeks else 13


def _bowl_date(season, week: int, a: dict) -> Optional[date]:
    bowls = sorted((bg for bg in (getattr(season, "bowl_games", None) or []) if bg.game.week >= BOWL_WEEK),
                   key=lambda bg: bg.game.week)
    this = next((bg for bg in bowls if bg.game.week == week), None)
    if this is None:
        return None
    nyd = a["quarters"]
    tier = getattr(this, "tier", 3)
    if tier == 1:
        return nyd
    if tier == 2:
        return nyd - timedelta(days=1)
    rest = [bg for bg in bowls if getattr(bg, "tier", 3) not in (1, 2)]
    first, last = a["week_16"], nyd - timedelta(days=2)
    span = max(0, (last - first).days)
    # The best of these is played last, the smallest first.
    i = rest.index(this)
    n = len(rest)
    back = round(i * span / (n - 1)) if n > 1 else 0
    return last - timedelta(days=back)


def game_date(season, week: int, year: Optional[int] = None) -> Optional[date]:
    """The calendar date of a game in this season's week (its ID)."""
    if not week:
        return None
    a = _anchors(season_year(season, year))
    if week >= BOWL_WEEK:
        return _bowl_date(season, week, a)
    if week >= 1000:
        return a["final"]
    if week == 999:
        return a["semis"]
    if week == 998:
        return a["quarters"]
    if week == 997:
        opening = any(g.week == 996 for g in (getattr(season, "playoff_bracket", None) or []))
        return a["week_16"] + timedelta(weeks=1 if opening else 0)
    if week >= 900:
        return a["week_16"]
    offset = 13 - (last_regular_week(season) - week)
    return a["week_0"] + timedelta(weeks=offset)


def game_phase(season, week: int) -> Optional[str]:
    """The calendar's name for a game's slot, where it has one."""
    if not week:
        return None
    if week >= BOWL_WEEK:
        return "Bowl season"
    if week >= 1000:
        return "National Championship"
    if week == 999:
        return "Playoff Semifinals"
    if week == 998:
        return "Playoff Quarterfinals"
    if week == 997:
        opening = any(g.week == 996 for g in (getattr(season, "playoff_bracket", None) or []))
        return "Playoff Second Round" if opening else "Playoff First Round"
    if week >= 900:
        return "Playoff First Round"
    offset = 13 - (last_regular_week(season) - week)
    return {0: "Kickoff Showcase", 13: "Rivalry Week"}.get(offset)


def short_date(d: Optional[date]) -> str:
    """Sat, Nov 28"""
    return f"{d:%a}, {d:%b} {d.day}" if d else ""


def long_date(d: Optional[date]) -> str:
    """Saturday, November 28, 2026"""
    return f"{d:%A}, {d:%B} {d.day}, {d.year}" if d else ""
