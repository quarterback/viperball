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

## Follow up: awards, rotation settings, recruiting preferences, Seagulls

- **Awards.** `_pos_group` sent every new position, and the Slotback, to "other", so none could win a position slot. Each new role now has its own group, season score, stat line, volume gate and All League slot (Split End, Upback, Concierge, Rover, Wide Monitor); the Slotback joins the backs; "Deep End" reads as the Keeper group. Rover and Wide Monitor count as defenders for player of the year awards, and the defensive score now credits interceptions, run stuffs and marks. An 8 team, 3 game season named a player in every new slot.
- **Rotation settings.** The earlier record said the new roles had no rotation profiles. That was wrong: the expansion gave all five one generic profile. They now have role specific settings: the Concierge works hardest and is rested least readily (her backup must nearly match her snapping), the Upback and Rover work like blockers and box defenders, the Split End like a flanker, and the Wide Monitor like a Keeper.
- **Coach recruiting preferences.** Three offensive and three defensive coaching styles had no preference for the new roles; each now has one.
- **Seagulls.** The rulebook says the Concierge and the Wide Monitor are never Seagulls. Either could be listed before; both are now excluded (`thirteen.NEVER_SEAGULL`). The Rover and Split End stay eligible.
- `tests/test_seagull_learning.py::test_real_games_produce_evidence` fails on the branch before and after this change.

## Role ratings and bad snaps

The owner supplied a role table with core ratings, secondary ratings and archetype peaks in football terms, several of which the engine does not track (Balance, Technique, Pursuit, Coverage, Acceleration, Carrying and others). Asked first; the owner approved mapping each term onto existing ratings (`thirteen.RATING_MAP`) and chose to add bad snaps for the Concierge's Technique.

- `engine/thirteen.py` now holds the table: `CORE`, `SECONDARY`, `RATING_MAP`, `CORE_ATTRIBUTES` and `SECONDARY_ATTRIBUTES` for display, and `ARCHETYPE_TERMS`. `PROFILES` is derived from it: 80 percent core, 20 percent secondary, each term equal and split evenly over its ratings. Overall, position fit, scouting, recruiting and development already read `PROFILES`, so they all follow. `ARCHETYPES` keep their shape (key, label, ratings) with the owner's peaks.
- `archetype_for` compared archetypes on the sum of their peak ratings; with two and three rating archetypes that favored the three. It now compares the average.
- Bad snaps: `thirteen.bad_snap_chance` from Technique (hands and awareness, after fatigue): 1 percent at 50, 0.3 to 3 percent at the extremes. A bad snap is a miss cause on a snap kick, multiplies a field goal's chance by 0.45, and raises a punt's block chance (times three plus 0.08, capped at 0.6). Settings: `bad_snaps_enabled`, `bad_snap_place_kick_mult`, `bad_snap_punt_block_add`. The result's kicking summary adds `snap_kick_misses_snap`.
- Overall medians in a fresh league: Split End 43, Wide Monitor 41, Concierge 39, Rover 38, Upback 37, against about 28 to 34 for the older positions, whose overall uses a broad formula. The share of new role players under 25 is lower than for older positions. Not tuned.
- 20 game smoke run: 1 bad snap in 254 kicking snaps, about 61 points a game.
