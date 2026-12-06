# AAR: Field goals wait for 6th down, and more drives stall

December 6, 2026

## What was asked

The owner wanted teams to almost never kick field goals before 6th down unless it is late in the game or the half. He also wanted more punts, from more drives stalling out.

## What was found

Measured over 150 games with the rugby lateral model in place (PR #469):

* Teams attempted 3.62 field goals per game. Only 0.60 came on 6th down. Another 2.35 came on 4th or 5th down with no clock reason at all.
* Those early kicks came from three rules in `select_kick_decision`: a stalled 4th down field goal at 14 or more yards to go, a stalled 5th down field goal at 8 or more, and 5th down kicks on bonus possessions and with a comfortable second half lead.
* Teams punted 0.99 times per game and went for it on 6th down 0.97 times.
* The 6th down value model priced every try from 4 to 19 yards at a 28% conversion rate. In the engine, tries from 13 to 19 yards converted about 18% of the time, so coaches went for it on long 6th downs more than the odds supported.

## What changed

1. **Field goals wait for 6th down.** `select_kick_decision` has a field goal window (`FG_EARLY_WINDOW_HALF`, 180 seconds, and `FG_EARLY_WINDOW_GAME`, 300 seconds). Outside the last three minutes of the first half, the last five minutes of the game and overtime, no place kick is taken on 4th or 5th down. A bonus possession can still take a snap kick early. Snap kick rules are unchanged, and so is the kick a team takes at once when the clock will run out before 6th down.
2. **More stalls.** The late down defensive clamp starts at 28% on 4th down (was 20%) and 43% on 5th down (was 35%), with caps of 50% and 65%. These are `LATE_DOWN_CLAMP_4TH` and `LATE_DOWN_CLAMP_5TH`. The 6th down clamp is unchanged.
3. **Honest 6th down odds.** `punting.sixth_down_conversion` now follows what tries convert in the engine with the new clamp: 45% at 1 yard, 35% at 2 or 3, 32% at 4 to 7, 26% at 8 to 12, 18% at 13 to 19 and 10% from farther. The old table used a flat 28% from 4 to 19 yards.

I refit the drive value table (`DRIVE_VALUE`) from 400 new games to check it. It came out close to the November 28 fit: a drive from a team's own 20 is still worth about 3 points. Field position stays cheap in this engine, so I left the table alone.

## Results

150 games, the same matchups and seeds, per team game.

| | Before | After |
|---|---|---|
| Field goal attempts | 3.62 | 1.80 |
| On 6th down | 0.60 | 1.05 |
| On 4th or 5th down, last 3 minutes of a half | 0.67 | 0.63 |
| On 4th or 5th down, any other time | 2.35 | 0.13 |
| Snap kick attempts | 1.46 | 1.77 |
| Punts | 0.99 | 1.23 |
| 6th down tries | 0.97 | 1.00 |
| Touchdowns | 2.24 | 2.52 |
| Drives | 11.01 | 10.04 |
| Points per game (both teams) | 66.2 | 63.1 |

The 0.13 early field goals left are inside the window: the last five minutes of the game, or overtime. The probe counted only the last three minutes as late.

The field goal change alone, before the clamp change, raised scoring to 68.5. Drives that used to take 3 points on 5th down kept going and scored more touchdowns. The clamp brought scoring back down and turned some of those drives into punts.

On 6th down inside its own 30, a team now punts 0.60 times per game and goes for it 0.09 times. Between its own 30 and midfield the two are close (punts 0.54, tries 0.42).

## Tests

I ran the game management, kick accuracy, offensive concepts, engine tuning, rules doc, defensive losses, play text and marks tests. 77 passed. `test_corner_chase_dispatches_through_the_sixth_down_decision` fails the same way without this change: the punt's special teams event has no `coverage_runner` key.

## Not done

* Coaches' punting philosophy is unchanged. Most head coaches already lean a little toward punting.
* More punts would need either a stiffer defense, which costs scoring, or more conservative coaches, which turns failed 6th down tries into punts without making more drives stall.

## Follow up: a stiffer 4th and 5th down defense

The owner chose the stiffer defense to get more punts. The clamp now starts at 36% on 4th down and 52% on 5th down, with caps of 60% and 72%. The 6th down clamp and the 6th down conversion table are unchanged; a 250 game check found 6th down tries still convert at about the table's rates.

150 games, the same matchups and seeds, per team game:

| | Before this PR | First step | Second step |
|---|---|---|---|
| Punts | 0.99 | 1.23 | 1.41 |
| Drives ending in a punt | 0.82 | 0.94 | 1.23 |
| Field goal attempts | 3.62 | 1.80 | 2.15 |
| Snap kick attempts | 1.46 | 1.77 | 1.83 |
| Touchdowns | 2.24 | 2.52 | 2.20 |
| Turnovers on downs | 0.64 | 0.64 | 0.66 |
| Points per game (both teams) | 66.2 | 63.1 | 59.6 |

On 6th down inside its own 30, a team now punts 0.77 times per game and goes for it 0.07 times. Between its own 30 and midfield it punts 0.60 times and goes for it 0.43 times.

The game management, kick accuracy, engine tuning, defensive losses, marks and rules doc tests pass (52).
