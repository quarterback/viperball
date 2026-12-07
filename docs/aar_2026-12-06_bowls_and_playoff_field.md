# After action record: a playoff team never plays a bowl

Date: 2026-12-06

## What was asked

Boston College played the Fenway Bowl and then the playoff as the 17 seed. Ron said that should never be possible. If there aren't enough teams to fill the bowls once the playoff teams are set aside, the game should play fewer bowls and leave teams out.

## Cause

Bowls are played before the playoff. `simulate_bowls` set aside the top teams by standings, but the playoff picks its field differently, through `get_playoff_teams`: conference champions get automatic bids and the at-large spots go by the power index. So a team could sit below the top of the standings, play a bowl, and still be picked for the playoff. The field was also picked after the bowls, so a bowl win could move a team into it.

## Changes

- `engine/season.py`:
  - `simulate_bowls` now picks the playoff field with `get_playoff_teams` and keeps it as `_playoff_field`.
  - Bowls are filled only from teams outside that field. If too few teams are left, fewer bowls are played.
  - `simulate_playoff` uses the kept field. As a backstop, it drops any team that played a bowl and fills the spot with the next team by the power index.
- README, Bowls: states the rule.
- `tests/test_bowls_and_playoff_field.py` sets up a playoff field that differs from the top of the standings, then checks three things: no team plays both, only the teams left over fill bowls (so fewer are played), and the playoff uses exactly the kept field. The test fails without the change.
