# After action record: elects as a league setting, coach traits and the coach's charts

Date: 2026-12-07

## What was asked

Ron signed off on elects (tied or trailing, punt from the own 20, no limit), tied to coach traits and situational football, and asked for a version of football's go for it chart for Viperball.

## What changed

**The rule.** Elects are a league setting, off by default: a checkbox on the season and dynasty setup pages, `Season.elects`, `Dynasty.elects` and the engine's `elects` argument. The README has the rule under Elects, including the 12 yard out of bounds provision.

**Coach traits.** `engine/decision_chart.py` holds the sums. A head coach elects when the punt's value beats her Delta spot by her margin: 2 yards for the average coach, down to 4 under for a gambler and up to 10 over for a careful one, from turnover caution, risk tolerance and aggression. Her read of the gain carries an error sized by her game management.

**The units on the field.** The returner's speed and agility and the other team's punter move the value by up to 5 yards. A kicking team now takes the infraction on purpose against a dangerous returner.

**Situational football.** In the last five minutes both teams decide on the chance to win, and a possession with little clock left is scaled down, so a return (which needs no time) gains on a drive. In the last minute of the first half they decide on points the same way. The kicking team concedes the 12 yards when the half is nearly out and field position is worth little.

**The coach's charts.** A new page under Tools, `/stats/charts`: a 6th down chart (ball position by yards to go: go, field goal or punt, with close calls marked) and an elect chart (deficit by clock: elect, coach's call or take the Delta spot). Both are built from the engine's own value functions for a typical kicker and punter in calm weather.

**Game pages.** An Elects section with each team's elects, punts returned and out of bounds infractions.

## Results

800 full games with the rule and 800 without (two seed sets of 400):

| | Without | With elects |
|---|---|---|
| Points per team per game | 31.4 | 33.1 |
| Games decided by 8 or fewer | 34.6% | 35.1% |
| Halftime leader loses | 21.9% | 20.1% |
| Leader after three quarters loses | 16.7% | 14.6% |
| Elects per game | none | 3.5 |

The comeback figures are within the noise of the sample (about 2.5 points on a difference at this size). The two seed sets disagreed on direction: one showed fewer comebacks with elects, the other the same or more.

Share of eligible restarts elected (first 400 games): tied 98 percent, down 0.5 to 5 93 percent, down 5.5 to 9 66 percent, down 9.5 to 15 30 percent, down more 3 percent. Before traits and units it was 97, 99, 55, 0 and 0.

Out of bounds infractions rose to about 0.9 a game, most of them deliberate: at the end of the first half and against strong returners.

## Not covered

- The test games had no coaching staffs, so every coach had the average margin; the spread by deficit above comes from the units and the read error. Season games have staffs and will spread further.

## Follow up: play by play and penalty totals

Ron asked for the two gaps to be closed, with no more test runs.

- The elect punt is now a play in the log. It opens the drive it set up, reads "ELECT:" in the play by play, and carries no down. A return for a discount opens the next drive of the team scored on.
- A punt out of bounds, on purpose or shanked, is logged as a play with an "Elect Punt Out of Bounds" penalty on the kicking team for the yards from the offered Delta spot. It counts in that team's penalties and penalty yards, and is charged to the punter.

Checked on four seeded games: every elect has its play, and the infractions match the penalty totals. No new tests were written or run.

## Follow up: the receiving team chooses the penalty

Another agent pointed out that the 12 yards had become a cheap way for a kicking team to keep the ball away from a dangerous returner, and Ron ruled that the penalty should be the receiving team's choice. After an elect punt goes out of bounds, on purpose or by accident, the receiving team takes its Delta spot plus the yards or a re-kick from the kicking team's own 10. A second out of bounds on the same restart doubles the yards; without that, a kicking team could put the re-kick out too and the re-kick option would do nothing. Each side picks its best branch, working back from the re-kick, in yards early, in points at the end of the first half and in chance to win in the last five minutes. Settings: `kickoff_punt_oob_penalty` (12), `kickoff_punt_rekick` (on), `kickoff_punt_rekick_spot` (10).

400 games per version, same seeds:

| | No elects | 12, no choice | 20, no choice | 12 + choice | 20 + choice | 25 + choice |
|---|---|---|---|---|---|---|
| Points per team per game | 32.0 | 33.4 | 33.5 | 33.4 | 33.6 | 33.8 |
| Games decided by 8 or fewer | 35% | 31% | 36% | 36% | 36% | 36% |
| Halftime leader loses | 21.7% | 16.5% | 20.4% | 21.9% | 20.3% | 21.9% |
| Leader after three quarters loses | 17.5% | 13.6% | 16.2% | 16.7% | 15.3% | 16.3% |
| Elects per game | none | 3.31 | 3.58 | 3.55 | 3.79 | 3.93 |
| Kicked in play per game, re-kicks included | none | 2.37 | 3.33 | 3.43 | 3.58 | 3.66 |
| Deliberate out of bounds per game | none | 0.82 | 0.09 | 0.18 | 0.17 | 0.21 |
| Accidental out of bounds per game | none | 0.12 | 0.17 | 0.16 | 0.17 | 0.19 |
| Re-kicks asked for per game | none | 0 | 0 | 0.22 | 0.14 | 0.13 |
| Share of elects ending out of bounds | none | 28% | 7% | 3% | 5% | 7% |
| Return discounts per game | none | 0.055 | 0.102 | 0.102 | 0.107 | 0.113 |

The choice keeps the 12 yards and cuts deliberate kicks out from 0.82 a game to 0.18, so returns are kicked to about three and a half times a game and return discounts double. Every comeback and close game figure for the choice versions is within the noise of the no elects column. Most deliberate kicks left come at the end of the first half or in the last five minutes, where field position is worth little and a kicking team will concede the yards twice rather than risk a discount.

## Tests

New `tests/test_elects_and_charts.py` (6 tests): only a tied or trailing team elects, team stats count elects, traits set the margin, the chart's shape, a short clock favors the return, and the charts page opens.
