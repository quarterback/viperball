# After action record: a date for every game

Date: 2026-12-06

## What was asked

Bowls each carried their own week number (1001 and up), so the system treated them as separate weeks even though they're one bowl season. Ron asked why those numbers couldn't be dates. He then supplied the calendar: Saturdays anchored on Rivalry Week, the Saturday after Thanksgiving, with the playoff quarterfinals on New Year's Day, the semifinals on a Friday and the title game on the third Monday of January.

He decided:
- The regular season ends on Rivalry Week.
- Bowls run from mid December to January 1.
- 24 and 32 team brackets play their opening rounds on weeks 16 and 17.
- Dates show on schedules and scores, game pages and officials' logs.

## Why the week numbers stay

The week number is each game's ID:
- the game page's address (`/game/{week}/{idx}`)
- the key its box score is stored under
- the way the code tells bowls from playoff rounds from the regular season

Replacing it would break links and saved box scores in existing dynasties. So each game keeps its number, and the calendar gives it a date.

## Changes

- `engine/season_calendar.py`:
  - `generate_viperball_season_calendar` holds Ron's calendar as written.
  - `game_date(season, week)` and `game_phase(season, week)` map the game's weeks onto it:
    - the last regular week on Rivalry Week, earlier weeks a Saturday apart
    - the first playoff round on the week 16 Saturday, and the second round of a 24 or 32 team bracket a week later
    - the quarterfinals on January 1, the semifinals on the Friday, the final on the Monday
    - bowls: top tier on January 1, second tier on December 31, the rest spread from the week 16 Saturday to December 30, smaller bowls first
- `engine/season.py`: `Season.calendar_year`, set from the dynasty year when the schedule is made. Older saves fall back to the dynasty's current year, then to 2026.
- Site:
  - **Schedule:** a Date column with the game's day and its slot (Week 12, Rivalry Week). Week choices carry their dates. All bowls are one choice, "Bowl games". Games run in calendar order, so the bowls come before the playoff's later rounds.
  - **Scores page:** the full date under the title, the run of days on the bowl page, and each bowl's day on its row.
  - **Game page:** the full date in the header, with the slot name for playoff rounds and Rivalry Week.
  - **Officials' logs:** a Date column in calendar order, with the PO tag beside postseason dates.
- README: "The calendar" paragraph under the season rules.
- `tests/test_season_calendar.py`, 6 tests: the 2026 anchors, the regular season, the playoff rounds for small and large brackets, bowl season, the date formats, and a full season with bowls and a playoff whose pages show the dates.

## Not changed

Pro, WVL and international schedules keep their week numbers. The date only labels each game; the officials' same week rule still uses week numbers, with the bowls grouped as one slate (pull request #474).
