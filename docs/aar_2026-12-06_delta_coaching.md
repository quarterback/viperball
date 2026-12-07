# After action record: power play and penalty kill coaching

Date: 2026-12-06

## What was asked

Ron found that the updated special teams playbooks weren't showing, and asked for the special teams coach to be built around Delta play: the power play and the penalty kill. He wanted ratings for it the way hockey teams are known for strong power plays and penalty kills. He asked who should pick the schemes and said the special teams coach should influence how they are run rather than decide them.

## Decision

The head coach picks each Delta unit's scheme. For each unit, her coordinator's choice wins at a rate set by how much she delegates. Ron's program can pick each unit itself. The coordinator's ratings decide how well the schemes are run.

## Changes

- `engine/coaching.py`: every coach has Power play and Penalty kill ratings from 25 to 95. Coaches without them get ratings read from instincts and rotations, with a stable lean toward one side; special teams coordinators run 8 points higher. The rating counts for a quarter of a special teams coordinator's overall.
- `engine/delta_schemes.py`: each scheme leans aggressive, balanced or cautious, and coaches prefer schemes that fit their risk tolerance and aggression. `choose_book` blends head coach and coordinator picks by delegation. `set_scheme` and `apply_program_choices` lock a program's own picks. The rating sets a new scheme's starting proficiency, how fast it is learned, how strongly and reliably its packages play, and an edge of up to 35 percent either way on each scheme's trade. A shadowing bug in `validate()` is fixed.
- `engine/game_engine.py`: on power play and penalty kill drives, the offense's edge minus the defense's moves run and lateral yards, kick pass completion and snap kick pressure. Defensive Delta calls tilt their run and kick effects by the edge. The weights are in `V2_ENGINE_CONFIG` (`delta_execution_run` 0.16, `delta_execution_kick` 0.08, `delta_execution_pressure` 0.5) and can be switched off with `delta_execution_enabled`.
- `engine/season.py` and `api/main.py`: season setup and the dynasty season start carry the program's Delta picks.
- Site:
  - The season setup page and the dynasty hub have a Delta units picker.
  - The Playbooks page lists every special teams scheme by unit.
  - The coach page shows Power play and Penalty kill.
  - The team page shows the coordinator's ratings and the units being run.
  - College and pro team stats add PP, PP%, PK, PK%, and the team's own penalty kill drives.
- The eyebrow labels on the style and playbook cards are gone.

## Results

A probe ran paired games with the home coordinator at 95 and then at 25, with the same seeds and opponents. Before lateral yards and snap kick pressure were added, over 600 games:

| Home coordinator | Power play scored | PP points per drive | Penalty kill held scoreless | Opponent points per PP drive |
|---|---|---|---|---|
| 95 | 44.0% | 2.66 | 59.5% | 2.30 |
| 25 | 38.4% | 2.37 | 58.8% | 2.46 |

The power play gap was clear. The penalty kill showed up in points allowed more than in drives held scoreless, because many power play drives score with laterals and snap kicks, which the ratings didn't reach yet. Lateral yards and snap kick pressure were added after that, and Ron asked to push before another probe ran, so the effect of that last change isn't measured.

## Follow up: the penalty kill

Ron picked two fixes for the weaker penalty kill.

- **The defense adjusts during the drive.** `_delta_defense_read` in `engine/game_engine.py`: once the offense has run the same kind of play (run, lateral or kick pass) twice on a Delta drive, a defense in one of its Delta packages leans on it by its coordinator's edge. At the edge cap that takes away 8.75 percent of run and lateral yards and 3.5 points of kick pass completion, or gives up as much under a weak coordinator. The offense already had a matching read.
- **More Delta calls on the penalty kill.** When the opponent is on the power play, the defense's chance of calling a Delta package is multiplied by 1.6, up to 95 percent. Over 20 games the share of those snaps with a Delta package rose from 38 to 59 percent.

The weights are `delta_defense_read` 0.25, `delta_defense_read_kick` 0.10 and `delta_pk_call_boost` 1.6.

The same paired probe, 600 games, with everything in:

| Home coordinator | Power play scored | PP points per drive | Penalty kill held scoreless | Opponent points per PP drive |
|---|---|---|---|---|
| 95 | 40.6% | 2.54 | 60.1% | 2.24 |
| 25 | 38.7% | 2.26 | 57.7% | 2.49 |

The penalty kill gap grew from 0.7 to 2.4 points of drives held scoreless, and from 0.16 to 0.25 points allowed per drive. The power play gap in points per drive held at about 0.28. Its gap in drives scored came in smaller this run (1.9 points), within the swing seen between earlier runs.

## Follow up: real separation

Ron wanted a good power play and penalty kill team to clearly separate from average and poor ones, above all in close games, given how much Delta Yards shapes the sport.

- The edge is now even at 70, about the league's average coordinator (ratings run about 50 to 90 for most coordinators), and reaches its cap at 45 and 95. The cap rose from 0.35 to 0.5. Before, an average coordinator already had a small edge and the gap between good and poor ones was narrow.
- Weights rose: `delta_execution_run` 0.30, `delta_execution_kick` 0.15, `delta_execution_pressure` 0.8, `delta_defense_read` 0.5, `delta_defense_read_kick` 0.2.

300 paired games, home coordinator at 90, 70 or 50, away coordinator at 70. Close means within 9 points entering the fourth quarter.

| Home coordinator | Win rate | Margin per game | Close games won | PP points per drive | Opponent PP points per drive | PK held scoreless |
|---|---|---|---|---|---|---|
| 90 | 67.5% | +8.3 | 63% of 85 | 2.88 | 2.02 | 63.1% |
| 70 | 61.7% | +5.2 | 61% of 90 | 2.70 | 2.25 | 60.9% |
| 50 | 58.5% | +4.2 | 51% of 97 | 2.27 | 2.45 | 58.6% |

The home side wins about 62 percent of these pairings with even coordinators. A good coordinator adds about 6 points of win rate and 3 points of margin a game over an average one; a poor one costs about 3 points of win rate. The close game counts are small, so their rates move by about 5 points from chance.

## Separate test: a floor on the leader's restart

Ron asked what would happen if a leading team's Delta restart couldn't go behind its own 15 or 20, since today it can reach the 1 while a trailing team stops at the opponent's 20. Nothing was changed in the game. The test ran 300 games three times with the same seeds and patched only the restart spot.

| Leader's floor | Points per game | Average margin | Final within 9 | Blowouts (27 or more) | Trailing after 3 quarters and won | Trailing at half and won | Lead changes per game | Penalty kill drives per game | Avg PK start | PK points per drive | Drives starting inside own 10 per game |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 (today) | 65.2 | 18.3 | 30% | 27% | 11.1% | 16.0% | 1.15 | 3.2 | own 9 | 2.32 | 2.2 |
| 15 | 65.2 | 18.4 | 28% | 24% | 12.1% | 16.2% | 1.09 | 3.4 | own 15 | 2.44 | 0.55 |
| 20 | 65.4 | 19.1 | 26% | 27% | 10.0% | 14.4% | 1.06 | 0 | none | none | 0.57 |

A floor at 15 changes little beyond removing most starts inside the 10. A floor at 20 removes the penalty kill entirely, since a leader then always starts at the baseline, which leaves the penalty kill units and ratings with nothing to do. Neither made comebacks or close games more common in this sample; the differences are within chance.

## Decision: the leader's floor is the 10

Ron set the leading team's floor at its own 10. `delta_spot_floor` (10) and `delta_spot_ceiling` (80) are now settings, and `_delta_spot` is the one place the spot is worked out: the 6th down kick value and the head coach's win chance model, which had their own copies of the old rule, now call it.

## Test: capping the trailing team

Ron expected that capping how far forward a trailing team can restart would change the sport for the worse, and asked for the numbers. 400 games, three times with the same seeds, all with the floor at the 10. The ceiling is the farthest a trailing team can restart.

| Trailing team's ceiling | Points per game | Average margin | Final within 9 | Blowouts (27 or more) | Trailing after 3 quarters and won | Down 15 or more and won | Power play points per drive | Power play drives scored | Average power play head start |
|---|---|---|---|---|---|---|---|---|---|
| Opponent's 20 (today) | 65.8 | 18.4 | 29.0% | 25.2% | 14.1% | 8.4% | 2.61 | 42.5% | 15.1 yards |
| Own 40 (20 yards at most) | 65.3 | 19.6 | 27.0% | 29.0% | 13.1% | 8.1% | 2.51 | 40.4% | 12.8 yards |
| Own 30 (10 yards at most) | 63.2 | 20.9 | 26.0% | 33.2% | 11.8% | 7.4% | 2.38 | 37.2% | 8.4 yards |

Every measure moves the same way as the cap tightens: wider margins, more blowouts, fewer comebacks and close finishes, and a weaker power play. A first test with ceilings at midfield and the opponent's 35 showed no change, because a team has to trail by 30 or more to reach midfield. No ceiling was set; the trailing team keeps the opponent's 20.

## Test: letting the trailing team get closer

Ron asked what happens if a trailing team could restart as close as the opponent's 15 or 10. Moving the limit there changed nothing in 400 games: a team must trail by 60 to reach the opponent's 20, so no restart reached the limit. The yards per point decide how close a trailing team gets. A second test kept the leader's rule (a yard back per point, floor at the 10) and gave the trailing team 1.5 or 2 yards forward per point, up to the opponent's 10. Nothing was changed in the game.

| Trailing team's yards per point | Points per game | Average margin | Final within 9 | Within 9 entering the 4th | Blowouts (27 or more) | Lead changes per game | Trailing after 3 quarters and won | Down 15 or more and won | Power play points per drive | Average power play head start |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 (today) | 65.8 | 18.4 | 29.0% | 26.8% | 25.2% | 1.16 | 14.1% | 8.4% | 2.61 | 15.1 yards |
| 1.5 | 66.7 | 16.8 | 33.0% | 32.0% | 21.2% | 1.33 | 11.1% | 5.3% | 2.96 | 21.1 yards |
| 2 | 70.5 | 15.4 | 31.5% | 34.2% | 13.2% | 1.50 | 12.2% | 5.7% | 3.21 | 27.0 yards |

A steeper slope keeps games closer, with fewer blowouts and more lead changes, but fewer trailing teams finish ahead: the leader also gets the ball back near midfield after the trailing team scores, so the lead trades back and forth instead of flipping for good. At 2 yards a point scoring rises about 5 points a game.

## Checks

- `tests/test_delta_coaching.py` (new, 8 tests) and the updated Delta scheme and playbook tests.
- Ron asked for a smoke check and no full suite run.

## Open

- Ron hasn't played it yet. Tuning waits for his read.
