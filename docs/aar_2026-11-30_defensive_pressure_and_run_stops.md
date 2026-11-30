# Defensive pressure, in game adjustment and run stops

30 November 2026. Engine work from an owner audit of one game, where Bradley (Swarm) sent two rushers on all 18 kick passes while the opponent completed 83 percent, and runners were rarely stopped.

## What was wrong

* The rush count started from a fixed "normal" count (two, three on a blitz, four for Blitz Pack at weight 1.0) with small weights for anything else. Every school looked the same: 72 to 83 percent of calls were two rushers for every school except Blitz Pack, which split between two and four.
* The only in game feedback was the rate of big plays allowed, and it only lowered pressure. Completions, yards per attempt and running success never moved a call.
* Down, distance and score barely moved the count (2.25 to 2.31 rushers in every down and distance bucket).
* With the same count, the same two best linemen always rushed.
* The front did not answer a running game. When the last few runs were gaining, defenses were in the spread front more often than usual (42 percent against 39), because spread fronts are the ones that get run on.

## What changed

All in `engine/defensive_commitments.py`, `engine/defensive_losses.py` and small, separate additions in `engine/game_engine.py`.

1. **School rush habits.** `SCHEME_RUSH_PROFILE` gives each school its own weights for one to six rushers, from Drift (mostly one or two) to Blitz Pack (mostly three to five). The blitz roll now leans the call instead of setting it.
2. **Situation.** The call is tilted toward more or fewer rushers by a single lean. Long yardage is judged as yards needed per remaining down (more than five and a half), since first and 20 is normal in a six down game. Late downs with five or fewer to go, chasing late, and a short field lean toward pressure; long yardage, protecting a lead of nine or more late, a coverage package and a tired front lean toward coverage. Counts a school never uses stay unused.
3. **In game adjustment.** Each defending side keeps the offense's recent kick passes (completed, yards, sack) and runs. After every snap the coordinator moves part of the way toward a target: efficient passing over the last eight attempts pushes toward pressure when completions are short and toward coverage when they go deep, tilted by the coordinator's aggression and pressure bias. The step size grows with adaptability and shrinks with stubbornness, so the change lags. Runs that keep gaining (last six, the longest dropped) load the box: the stacked and aggressive fronts are called more and the spread front less, scaled by the coordinator's run support bias. The big play response is kept, scaled by adaptability and stubbornness.
4. **Who rushes.** With the same count, some snaps one usual rusher stays home and one of the next three ranked players rushes instead. Chance by school from 15 percent (Fortress, Lockdown, Drift) to 45 percent (Chaos), more in a pressure package; Rotation swaps in the fresher player. Uses the defending side's own commitment dice so other rolls are untouched. The rush and coverage contests are unchanged.
5. **Recorded reasons.** Each defensive call stores `pressure_reason` (for example "pressure up after 5 of 7 completions", "protecting a lead", "long yardage"), `pressure_lean`, and, when the front moved, `front_reason` (for example "box loaded after 6 runs for 41 yards"). The context also stores `pass_adjust`, `front_adjust` and the passing window.
6. **Run stops come from winning the play.** The run penetration chance now adds 5.5 points when the defense read the run correctly and a school run fit (Fortress and Blitz Pack inside, Swarm at the edge, Lockdown and Drift a little less). This is not a flat bump: a defense that misreads gets nothing extra.
7. **Deep help on breakaways.** Drift (40 percent), Lockdown and Swarm (30), Shadow (15), Rotation (10) and Fortress (5) sometimes run a breakaway down before it goes the distance. Pressure schools leave nobody back.

Also fixed an order dependent test: `tests/test_twist_hitop.py` drew fresh rosters from the global random generator before seeding it, so it passed alone and failed after other tests. It now seeds first. New tests: `tests/test_pressure_calls.py`.

## Measurement

`scripts/pressure_report.py` sims full CVL regular seasons through the app's own path and reads every play. Both runs: `PYTHONHASHSEED=0 python scripts/pressure_report.py --seasons 2`, 2,460 games each, the same seeds, before on an untouched copy of main (b4030cf).

### League, per team per game

| | Before | After |
|---|---|---|
| Points | 40.05 | 38.90 |
| Yards per play (runs, kick passes, laterals, trick plays) | 4.90 | 4.72 |
| Kick pass attempts | 24.02 | 24.40 |
| Completion percent (sacks left out) | 55.1 | 55.9 |
| Sacks | 2.30 | 2.38 |
| Sack rate per kick pass | 9.6 | 9.8 |
| Hurry rate | 22.6 | 22.3 |
| Yards per carry | 4.54 | 4.30 |
| Run stuffs (0 or less), percent of carries | 19.4 | 22.3 |
| Run tackles for loss | 3.80 | 4.62 |
| Tackles for loss with sacks | 7.33 | 8.24 |
| Median final margin | 19.5 | 18.5 |
| Decided by 30 or more | 23.9% | 21.1% |

Scoring fell 1.15 points per team per game (about 3 percent) and yards per play 0.18, almost all from runs. Completion, sack and hurry rates moved less than a point. Blowouts fell a little.

### Rush count by school (percent of calls, mean)

| School | Before 1/2/3/4/5/6 | Mean | After 1/2/3/4/5/6 | Mean |
|---|---|---|---|---|
| Blitz Pack | 4/49/7/40/1/0 | 2.86 | 4/26/31/23/13/4 | 3.27 |
| Chaos | 5/61/32/2/1/0 | 2.34 | 17/33/21/15/11/4 | 2.80 |
| Predator | 4/65/28/2/1/0 | 2.31 | 10/41/26/15/7/1 | 2.71 |
| Keeper Hunt | 5/66/26/2/1/0 | 2.28 | 7/47/28/12/5/1 | 2.64 |
| Fortress | 4/76/18/2/1/0 | 2.21 | 8/50/28/9/4/1 | 2.53 |
| Swarm | 5/80/13/2/1/0 | 2.15 | 12/55/24/7/2/0 | 2.33 |
| Rotation | 5/82/11/2/1/0 | 2.11 | 19/57/19/5/1/0 | 2.12 |
| Lockdown | 5/81/12/2/1/0 | 2.13 | 31/51/13/4/1/0 | 1.92 |
| Drift | 5/83/10/2/1/0 | 2.10 | 37/46/12/4/1/0 | 1.86 |

League mean went from about 2.25 to 2.44 rushers. Swarm now sends exactly two on 55 percent of calls, not 80.

### Rush count by situation (mean)

| | Before | After |
|---|---|---|
| Downs 1 to 3, 20 or more to go | 2.26 | 2.42 |
| Downs 1 to 3, 1 to 5 to go | 2.28 | 2.48 |
| Downs 4 to 6, 1 to 5 to go | 2.31 | 2.72 |
| Downs 4 to 6, 6 to 12 to go | 2.28 | 2.42 |
| Downs 4 to 6, 20 or more to go | 2.25 | 2.16 |
| Defense trailing by 9 or more | 2.33 | 2.59 |
| Within 8 | 2.28 | 2.43 |
| Defense leading by 9 or more | 2.21 | 2.29 |

### After the offense's recent kick passes

| | Before | After |
|---|---|---|
| Mean rushers when the last 4 to 6 were 35% or fewer complete | 2.24 | 2.30 |
| Mean rushers when 70% or more complete | 2.28 | 2.55 |
| Count changed from the previous call | 40% | 66% |

The most common recorded reasons after the change: school habit 36,245, protecting a lead 19,746, long yardage 14,251, pressure up after completions 13,250, coverage up after completions 11,955, chasing the game 7,991.

### Results by rusher count (after; before in brackets)

| Rushers | Calls | Sack % | Hurry % | Completion % |
|---|---|---|---|---|
| 1 | 20,370 (5,198) | 6.1 (6.8) | 14.8 (16.1) | 48.0 (47.6) |
| 2 | 55,245 (86,125) | 9.1 (8.9) | 20.5 (21.1) | 54.4 (54.2) |
| 3 | 26,533 (18,543) | 11.5 (11.8) | 26.7 (27.5) | 59.1 (58.3) |
| 4 | 11,559 (7,385) | 13.2 (12.5) | 28.5 (30.4) | 63.4 (60.6) |
| 5 | 5,185 (861) | 13.4 (14.2) | 31.8 (34.6) | 68.0 (68.9) |
| 6 | 1,177 (88) | 14.4 (9.1) | 36.6 (35.2) | 72.7 (72.5) |

The trade is real: more rushers, more sacks and hurries, more completions when the kick gets off.

### Runs, stops and big plays by school (before, then after)

| School | Stuff % | TFL % | Runs 15+ % | Runs 40+ % | Kick pass comp % | Kick passes 20+ % |
|---|---|---|---|---|---|---|
| Blitz Pack | 20.3, 24.4 | 9.8, 13.2 | 6.7, 6.4 | 2.20, 2.11 | 56.3, 57.8 | 10.2, 10.6 |
| Chaos | 18.8, 23.0 | 9.2, 11.9 | 6.2, 6.3 | 1.93, 2.13 | 55.6, 57.3 | 9.4, 10.2 |
| Drift | 18.9, 20.7 | 9.5, 10.5 | 6.3, 5.8 | 1.38, 0.80 | 51.6, 51.8 | 7.4, 6.5 |
| Fortress | 20.3, 24.5 | 9.9, 12.7 | 5.2, 5.2 | 1.52, 1.47 | 62.9, 63.5 | 10.0, 9.5 |
| Keeper Hunt | 18.9, 21.3 | 9.1, 11.1 | 6.3, 6.3 | 2.03, 1.97 | 55.4, 56.7 | 9.5, 9.6 |
| Lockdown | 18.7, 19.8 | 9.3, 10.3 | 7.3, 7.1 | 1.79, 1.49 | 45.3, 44.7 | 7.5, 7.0 |
| Predator | 18.6, 21.8 | 9.0, 11.1 | 6.8, 6.5 | 2.07, 2.09 | 50.0, 52.7 | 8.9, 9.5 |
| Rotation | 20.2, 22.9 | 10.0, 12.1 | 5.7, 5.3 | 1.60, 1.57 | 54.2, 55.2 | 9.1, 8.8 |
| Swarm | 19.3, 21.9 | 9.5, 11.8 | 5.6, 5.5 | 1.52, 1.04 | 60.4, 61.8 | 8.8, 8.6 |

Before, stuff rates ran 18.6 to 20.3 percent with no school identity. After, Fortress and Blitz Pack stop the most runs, Lockdown and Drift the fewest. Drift, Swarm and Lockdown now give up the fewest long runs; Drift and Lockdown give up the fewest long kick passes. Their costs stay where the schools' weaknesses are: Lockdown still gives up the most yards a carry, and Drift and Lockdown stop the fewest runs.

### Front on runs

| | Stacked | Aggressive | Spread |
|---|---|---|---|
| Before, after hot runs (5+ a carry over the last 4 to 6, longest dropped) | 17.9 | 28.7 | 42.4 |
| After, after hot runs | 28.1 | 29.8 | 32.3 |
| After, recorded front adjustment 0.4 or more | 34.2 | 32.4 | 23.7 |
| After, front adjustment under 0.08 | 21.8 | 27.3 | 38.8 |

## Against football reference points

College football runs about 5 to 7 tackles for loss per team per game including 2 to 3 sacks, sacks on about 6 to 7 percent of dropbacks, and stuffs on 15 to 20 percent of carries. Viperball teams run about 40 times and kick pass about 24 times a game, with six downs to gain twenty yards, so a run play is a smaller share of a drive and more of them come on downs where the defense can sell out.

* Sacks were already above the football rate (9.6 percent of kick passes, 2.3 a game), because the November 28 tuning set the sack share of pressure to 0.75. They were not raised further. The new variety moves sacks toward the schools and situations that bring more rushers rather than adding them across the board.
* Run stuffs rose from 19.4 to 22.3 percent and tackles for loss with sacks from 7.3 to 8.2 a game: at the top of the football range, which fits more carries in short yardage and on late downs.
* If the owner's sense that "runners almost never get stopped" still holds after this, the cause is more likely what the box score and play text show than the engine rate. Credited tackles for loss and sacks in player box lines match the play by play counts (checked on 30 games: 5.0 and 2.4 credited against 5.1 and 2.4 on the plays).

## Tests

* Full suite: `python -m pytest -q tests`: 526 passed before adding the new test file, then `tests/test_pressure_calls.py` (5 tests) passes.
* `tests/test_offensive_concepts.py::test_paired_drive_changes_calls_against_observed_fronts` failed on main because its fixed seed 14 game had no penalty during a paired sequence (0 penalties, against 2 to 6 in eleven other seeds). It is a seed draw, not an adaptation bug; with this change the same seed has 5 and the test passes. It may flip again if the dice change.
* `tests/test_twist_hitop.py::test_twist_runs_in_a_full_game_and_plays_what_it_designed` was order dependent (see above) and is fixed.
* Calibration workflows under `.github/workflows` run the benchmark scripts without pass or fail gates; their pytest files are in the full suite.

## Left for later

* The pressure adjustment uses a rolling eight attempt window, not the current drive.
* Scoring is down about 3 percent; if the owner wants it back, the base yards multiplier is the place, not the new stops.
* The stats site does not yet show `pressure_reason` or `front_reason`.
