# After action record: the 7th down flag test

Date: 2026-12-06

## What was asked

Ron proposed a rule for the rules committee: each team gets a 7th down flag twice a game, once a half, declared after 6th down. He was tempted to let teams stack them and asked what the numbers say.

## How it was tested

`V2_ENGINE_CONFIG["seventh_down_flags"]` switches the rule on for a test and is off by default, so the game is unchanged.

- When a 6th down play falls short, the offense declares its flag if it holds one, and the down goes back to 6 for one more snap. Every place in the engine that turns the ball over on downs checks for a flag first (`_seventh_down_flag`).
- A team holding a flag plays 6th down the way it plays 5th, since 6th down is no longer its last down (`select_kick_decision`).
- Modes: `per_half` (one flag a half, unused flags lost at halftime), `stack` (two flags, any time, both usable on one series) and `stack_late` (two flags, saved for the fourth quarter).

The test ran 400 games under each mode with the same seeds.

## Results

Per team per game unless noted.

| Mode | Points per game | Average margin | Blowouts (27 or more) | Trailing after 3 quarters and won | 6th down snaps | Went for it on 6th | Punts | Turnovers on downs | Flags used |
|---|---|---|---|---|---|---|---|---|---|
| No flag | 65.8 | 18.4 | 25.2% | 14.1% | 4.02 | 1.29 | 1.18 | 0.68 | 0 |
| One a half | 67.2 | 17.8 | 24.2% | 11.3% | 5.19 | 2.84 | 0.92 | 0.48 | 1.29 |
| Two, stacked | 68.4 | 18.7 | 27.8% | 10.6% | 5.46 | 3.19 | 0.84 | 0.43 | 1.53 |
| Two, saved for the fourth | 66.3 | 18.3 | 26.8% | 12.1% | 4.60 | 2.01 | 1.09 | 0.59 | 0.62 |

What happened on the flagged series:

| Mode | Average spot | Average yards to go | Converted on the extra snap | Series ended in a score | Ended in a punt | Ended in a turnover on downs |
|---|---|---|---|---|---|---|
| One a half | own 48 | 11.8 | 10% | 30% | 33% | 18% |
| Two, stacked | own 49 | 11.5 | 18% | 36% | 28% | 15% |
| Two, saved for the fourth | own 48 | 11.5 | 16% | 34% | 25% | 17% |

When the flags could be used any time, 51 percent were used in the first quarter (619 of 1,227) and 8 percent in the fourth.

## Findings

- The flag changes 6th down more than it adds a 7th. Holding a flag, teams went for it on 6th down more than twice as often, and the flag mostly bought a punt after a failed try: the extra snap converted only 10 to 18 percent of the time, because a team that misses on 6th is usually still about 12 yards short.
- Scoring rose 1.4 points a game with one flag a half and 2.6 with two stacked.
- Comebacks fell in every mode, from 14.1 percent to between 10.6 and 12.1. The team in front holds flags too, and uses them to keep the ball. The samples are about 400 games, so moves of about 2 points can come from chance alone.
- Stacking with no plan burned the flags early and made more blowouts (27.8 percent). Saving both for the fourth quarter used fewer than one flag a game, because many fourth quarters never bring a failed 6th down.

The computer coach's use of the flag is simple: hold it, play 6th down like 5th, declare on any miss. A coach who saved flags for scoring range or a deficit would change the stacked results most.
