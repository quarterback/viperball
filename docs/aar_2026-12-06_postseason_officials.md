# After action record: officials can't work every big game

Date: 2026-12-06

## What was asked

Ron shared two officials' game logs:
- One official worked 12 postseason games in one season.
- Another worked three games in week 2.

He asked for a cap on how many postseason games an official can work. He also noted that bowls each carry their own week number even though they're one set of games, and wanted the game to stop putting the same officials in two places at once.

## Causes

- **Postseason.** `RefereePool.assign_crew` built every postseason crew from the best rated officials not already working that week. Each bowl has its own week number (1001 and up), so every bowl, and then every playoff round, started again from the top of the list. The best officials worked nearly all of them.
- **Regular season.** Each game drew a standing crew at random, with nothing to stop the same crew being drawn for several games in one week.

## Changes

- `engine/referee_card.py`:
  - `RefereePool.slate()` treats the bowls as one slate of games played at the same time, so an official can't work two bowls.
  - Regular season crews are drawn only from crews without a game that week. If a week ever has more games than crews, the crews with the fewest games that week go again.
  - Postseason: each official works at most `POSTSEASON_CAP` (1) postseason game a season, bowls and playoff rounds together.
  - A new `reserve` argument holds back the best eligible officials for the games still to come.
  - If a pool is too small for the postseason, the officials with the fewest postseason games fill in.
- `engine/season.py`:
  - `_ref_reserve(week)` holds back three officials for every playoff game after this game's round.
  - Bowls are played before the playoff, so they hold back the whole bracket.
  - The title game holds back nobody, so it gets the best crew. The semifinals get the next best, and the bowls and early rounds work down the list.
- README, Officials: states the rule.
- Tests:
  - New `tests/test_postseason_officials.py`, 6 tests:
    - one postseason game per official
    - the title game gets the top three
    - semifinal crews rank above every bowl crew
    - a small pool still fills every game
    - one game a week for regular season crews
    - the bowls are one slate
  - `tests/test_replay_review.py` expected each postseason week to start again from the top, which was the bug. It now expects the next week to start with the best officials who haven't worked a postseason game yet.

## Check

A 24 school season ran 6 games a team, 6 bowls and an 8 team playoff through the API. Afterward, no official had two games in one week, and none worked more than one postseason game.

## Not changed

Bowls keep their own week numbers everywhere else: box score keys, game pages and schedules all use them. Moving bowls onto one week, or onto calendar dates, would touch all of those. For officials, the bowl slate does the same job without that change.
