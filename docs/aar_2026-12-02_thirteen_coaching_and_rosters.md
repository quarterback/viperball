# AAR: Coaching, roster and NIL logic for thirteen a side

Date: 2026-12-02

## What was asked

After the thirteen a side expansion, the owner asked to fix any game logic that the position changes and name changes leave behind, and to check roster rules, NIL and coaching logic.

## What was found and fixed

The expansion added five positions (Concierge, Wide Monitor, Rover, Upback, Split End, two deep each, a 46 player standard roster) and renamed the Keeper the Deep End in the rulebook. Recruiting, development, position fit and the dynasty roster targets already knew the new positions. These did not:

- **NIL market.** `POSITION_VALUE` had no entry for the new positions, so all five fell back to 1.0. Now Split End 1.1, Upback 1.0, Concierge 0.85, Rover 0.85, Wide Monitor 0.75.
- **Transfer portal.** Generated portal players never played the new positions, and program needs (`_PORTAL_DEPTH`) never asked for them. Both now include them.
- **Roster continuity.** `COLLEGE_DEPTH` and its 36 player target left the new positions out; the target is now the 46 player standard roster.
- **WVL commissioner.** The offseason cut trimmed rosters to 36, which would have cut the new positions; it now trims to the standard roster size.
- **FCS fill teams.** Schedule fill opponents now carry two of each new position.
- **Injuries.** Base injury rates and substitution groups now cover the new positions.
- **Coaching portal.** Area scoring for offensive and defensive coaches and the kicking coach now counts the new positions; the Wide Monitor counts for the kicking coach, as `position_staff.py` already taught her.
- **WAR.** Replacement levels for the new positions.
- **Engine fallback.** `_offense_all`, used when shift rotation is off, counted Rovers and Wide Monitors as offense.
- **Game management.** The recovery timeout request counted gassed players among the first eight roster entries; it now reads the 13 players on the field. The Upback or Split End call read only two objectives (consume clock and hurry-up); it now reads the full set (`OBJECTIVE_UPBACK` in `engine/thirteen.py`).
- **Deep End.** The rulebook record says saves and game screens keep "Keeper", so engine identifiers were not renamed. A roster or player card that says "Deep End" now reads as the Keeper (`thirteen.POSITION_ALIASES`, the team loader's migration table and player cards).

## Checked

`tests/test_thirteen_coaching_and_rosters.py` (8 new tests), with the game management and thirteen a side tests: all pass. `tests/test_sc_pay_and_hiring.py::test_pages_and_routes` fails on the branch before and after this work (a page money format); not touched. A 15 game smoke run: about 60 points a game, in line with the expansion record, every kneel ended its period.

## Open

- Position awards (`engine/awards.py`) still pick only the old positions; that is display and was left for the site.
- The engine's rotation profiles have no entries for the new positions, so the S&C coach's delegated line rotations apply to the Concierge only once the engine gives her a profile.
