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

## Follow up: the rule as Ron set it

Ron settled the rule and the coaching that goes with it:

- Two flags a game, usable any time. If the 7th down fails, the second flag buys an 8th.
- Flags are a strategic tool, so coaches should spend them with judgment and rarely go to an 8th down.
- No flags in overtime.
- Every flagged down is untimed: the clock freezes, so a flag can't run out the clock. A flag thrown on the play that ends a half buys one snap at 0:00.
- It becomes a league setting, off by default.

Another agent's analysis, which Ron passed along, suggested the coaching styles and the measures.

### Changes

- `engine/game_engine.py`:
  - `seventh_down_flags` is an engine argument as well as a config key. The modes `per_half` and `carryover` stay for tests; the league setting uses `stack`.
  - `_flag_style` reads each head coach's style from traits she already has: gambler from aggression, risk tolerance and late down aggression; protector from turnover caution and low risk tolerance; kicker from a lean toward points over touchdowns; clock from her clock management. Each score is set against the league's spread, so the four styles are about equally common.
  - `_flag_declare` weighs the chance to win from keeping the ball (go again, punt or kick) against handing it over at the spot, and compares the gain with what the flag is worth later in the game. The coach's style sets the bar. An 8th down needs three times the margin, or 1.3 times in the last five minutes. A blowout is never worth a flag. At 0:00 in the fourth quarter the coach throws a flag whenever one more snap could change the result.
  - `_flag_plan_ahead`: gamblers call 6th down like 5th in the other team's territory, kickers from midfield, clock managers in the fourth quarter when not ahead, and protectors never. Every coach does it in the red zone late in a one score game.
  - The drive loop freezes the clock on flagged downs. `_untimed_snap_ready` allows one snap at 0:00 after a flag that ended a half, and the end of half forced kick is skipped after one.
  - The box score counts flags.
- Setting:
  - `Season.seventh_down_flags`, `Dynasty.seventh_down_flags` and both API requests carry the setting.
  - Both setup pages have a "7th down flags" box, off by default.
  - The college box score shows flags thrown.
- `tests/test_seventh_down_flags.py`, 9 tests: off by default, two a game, none in overtime, the 0:00 decision, one untimed snap per flag, a frozen clock on flagged downs, and the setting's defaults and form boxes.

### Results

600 games, head coaches drawn fresh for each game, the same seeds with flags off and on.

| | Off | Two flags a game |
|---|---|---|
| Points per game | 63.7 | 64.5 |
| Average margin | 19.0 | 18.3 |
| Blowouts (27 or more) | 27.8% | 24.8% |
| Final within 9 | 27.2% | 27.2% |
| Trailing after 3 quarters and won | 12.4% | 10.1% |

The trial measures:

- **Use.** Teams threw 0.75 flags a game and finished with 1.25 unused.
  - By style: gamblers threw 388, kickers 236, protectors 177 and clock managers 104.
  - 84 of 821 flagged series (10 percent) went to an 8th down.
- **6th down aggression.** Teams went for it on 32 percent of 6th downs without a flag, and 46 percent while holding one.
- **What a flag bought.**
  - The 7th down converted 16.8 percent of the time; the 8th converted 6 of 84.
  - A flagged series ran 3.1 more snaps and 31 more seconds, with 0.17 more first downs.
  - It scored 2.04 points on average.
  - It ended in a score 36 percent of the time, a punt 11 percent and a turnover on downs 37 percent.
- **Possessions denied.** In 61 percent of flagged series the other team did not get the ball at the failed spot. When it got the ball, it started 13.7 yards farther back.
- **Win chance swing.** The win chance swing averaged 5.7 points per flagged series: the chance to win when the other team next got the ball, against handing it over at the failed spot.
  - In one score fourth quarters it averaged 11.2 points, over 82 flags.
  - 19 of those 82 swung 15 points or more.
- **Untimed snaps at 0:00.** None happened in 600 games: a failed 6th down almost never ends on the last tick. An end of game scenario shows what they do when it does. The away team trails 48-42 with 6th and goal at the 8 and four seconds left, run 400 times:
  - Without flags it won 60 times (15 percent).
  - With two flags it won 162 times (40.5 percent): 64 on the 7th down and 38 on the 8th.
