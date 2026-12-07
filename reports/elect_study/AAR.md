# AAR — Elects: elected return restarts

**Date:** December 7, 2026  
**Status:** experimental rule study. This report combines a reproducible restart-level experiment with a separate 400-game-per-version engine trial supplied by the owner. No rule is adopted here. The engine trial's implementation was reported to be uncommitted and disabled by default.

## 1. Question and owner decisions

Can the team entitled to a score-dependent Delta restart elect to receive a punt from the opposition instead? This gives the receiving side a choice between assigned territory and a live kicking contest. Either team may make that choice when entitled to receive.

The owner specified that punting out of bounds is an infraction with a 12-yard penalty. The local study interprets this as reinstating the offered Delta spot and enforcing 12 yards from there, capped at the opponent's one. A deliberate untouched sideline exit is possible, but no longer a cost-free veto. A returner running out of bounds is not this infraction.

The owner also specified that elect infractions belong in ordinary penalty totals and return touchdowns belong in ordinary Discounts. Do not create separate public penalty or scoring categories.

## 2. Rule under study

The current [Delta Yards reference](../../docs/DELTA_YARDS.md) and engine configuration use a baseline of 20, a floor of the receiving team's own 10 and a ceiling of the opponent's 20. From the receiving side's perspective:

```python
delta_spot = max(10, min(80, int(20 - score_margin)))
```

This uses the current ten-yard floor, not the historical one-yard rule. A lead of 10 or more gives the receiver its own 10; a tie gives its own 20; a deficit of 14 gives its own 34.

Candidate mechanic: on an eligible post-score restart, the receiver may accept the Delta spot or call for an elect. The opposition free-punts from a designated launch line (own 20, 25, 30, 35 or other experimental position), without a normal offensive snap, down, fake or rush. The receiver takes first-and-20 at the legal return or recovery spot. An untouched sideline exit gives the original Delta spot plus 12 ordinary penalty yards. Normal live-ball outcomes include recovery, a lost muff and bell, pindown, or six-point Discount. Preserve ordinary scoring and penalty rules.

Only qualifying score restarts are candidates; opening, halftime, safety, pindown, bonus, ordinary turnover and overtime restarts remain unchanged. Do not execute an election for a restart that is canceled or superseded. Free-kick formation, catch interference, end-line treatment, the clock, and whether a return Discount permits a further elect need explicit rules and tests. The local simulation treats the kick as free and tests no usage limit; these are study assumptions rather than adopted rules.

## 3. Local restart simulation

### Method

The [executed script](elect_return_study.py) freezes fourteen stored CVL roster profiles: Hawaii, Gonzaga, Portland, Michigan, Oregon, Washington, Stanford, Duke, Alabama, Notre Dame, Army, Navy, Fresno State and San Diego State. The best eligible static-roster punter supplies the punt profile. Weighted means of eligible returners supply the return inputs. All use the current rating scale. These profiles are neither live lineups nor a representative sample of the entire league.

The experiment covers all 182 ordered pairs of distinct teams; seven launch lines (own 20 through 50, in five-yard increments); fifteen offered Delta spots (10, 12, 15, 18, 20, 22, 25, 30, 35, 40, 45, 50, 60, 70, 80); and eight additional sensitivity variants at the own 35. There are 225 aggregate conditions and 40,950 pairing-condition rows. Each team pairing and launch uses 10,000 shared random draws per permitted punt type; continental profiles use spiral and Aussie profiles use spiral, drop or rugby. The seed is 20261207. This is not 40,950 full games, and rows sharing draws are not independent observations.

Formulas are adapted from [punting.py](../../engine/punting.py), [field_width.py](../../engine/field_width.py), and [game_engine.py](../../engine/game_engine.py). Default special teams modifiers are Aces. The experiment assumes a 5% accidental untouched OOB probability and a guaranteed deliberate OOB alternative. No such accidental OOB rate is calibrated for this new rule.

The kicker chooses the action minimizing expected value for the receiver. The receiver elects when this least-favorable expectation beats the offered Delta drive value by more than 0.05 points. Both decide from distributions, never realized draws. Strictly positive gains are also reported separately.

Restart value is the historical offensive drive-value curve at the resulting spot, or +6 for a Discount, or -0.5 minus the opponent's drive value for a lost muff, or the drive value at the 25 minus one for a pindown. The curve was fitted from 400 late-November engine games. This local proxy is not a calibrated win probability or full possession-exchange value. It does not price the opponent's subsequent possession for every outcome. The 0.05 cutoff is an explicit heuristic, not a calibrated coaching policy.

### Launch-line results

Share of pairings in which electing clears the 0.05-point threshold. Twelve-yard penalty, 5% accidental OOB, base coverage and returns.

| Kicking team's launch | Own 10 offered | Own 12 | Own 15 | Own 18 | Own 20 | Own 25 | Own 30 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Own 20 | 88.46% | 83.52% | 75.27% | 57.69% | 40.11% | 14.29% | 2.20% |
| Own 25 | 63.74% | 62.64% | 58.24% | 21.43% | 6.04% | 0% | 0% |
| Own 30 | 37.91% | 32.42% | 23.08% | 0% | 0% | 0% | 0% |
| Own 35 | 8.24% | 3.30% | 0% | 0% | 0% | 0% | 0% |
| Own 40 | 0.55% | 0% | 0% | 0% | 0% | 0% | 0% |
| Own 45 | 3.85% | 1.65% | 0% | 0% | 0% | 0% | 0% |
| Own 50 | 0% | 0% | 0% | 0% | 0% | 0% | 0% |

The original recommendation from this experiment alone was own 30 as a candidate for a full-engine trial: selective at the floor, rare at neutral or favorable Delta spots. It is not an empirically optimal launch line. Own 20 makes the option almost routine at the floor, and own 35 generally yields too little local benefit. The curve is not perfectly monotonic because punt type, bounces and end-zone outcomes matter.

### Own-30 floor possession

69 of 182 pairings (37.91%) clear the threshold; 108 (59.34%) have strictly positive gain. Across the 69 elected pairings:

| Measure | Result |
|---|---:|
| Mean resulting receiving drive start, conditional on a receiving drive | Own 25.35 |
| Mean improvement over the offered spot among receiving drives | 15.35 yd |
| Improved drive start, share of all elected outcomes | 88.84% |
| Worse drive start, share of all elected outcomes | 5.15% |
| Discount | 2.59% |
| Lost muff | 2.72% |
| Pindown | 2.92% |
| Untouched OOB | 5.00% |
| Deliberate OOB chosen | 0% of elected pairs |
| Mean expected gain per elected pairing | +0.10748 points |
| Mean expected gain if every pairing elects | +0.02112 points |
| Mean option value using strictly positive gains | +0.04593 points |

Mean start is an equal-weight mean of each pair's conditional start average. Better/worse shares use all outcomes; a Discount or lost muff has no receiving drive. Pindowns and OOB fallback can produce a receiving drive, so those outcomes overlap with the field-position indicators. Territory gained relative to the offer is not player return yardage. Losing possession offsets much of the substantial apparent territorial benefit.

At own 12 and own 15, 32.42% and 23.08% elect; elected pairings average +0.10227 and +0.09842 expected points. At own 18, 9.89% of pairs have positive gain but none clear 0.05. At own 20 and above none elect at the own-30 launch line.

### The 12-yard infraction

At the own 25, with an own-10 offer, 116 pairings elect. Among those pairs the kicker deliberately chooses OOB 10.34% of the time. The outcomes are 14.83% OOB including accidents, 2.41% Discounts, 2.65% lost muffs, 1.59% pindowns and approximately 78.51% ordinary returns or recoveries. At the floor, the infraction changes the receiving start from own 10 to own 22. It is not a kick return.

Sensitivity conditions at the own 35 and offered own 10:

| Condition | Election share | Option value, positive gains only (points) |
|---|---:|---:|
| Base: 12 yards, 5% accidental OOB | 8.24% | 0.01102 |
| No OOB penalty | 0% | 0 |
| 0% accidental OOB | 2.75% | 0.00687 |
| 15% accidental OOB | 19.78% | 0.02296 |
| Elite return unit | 16.48% | 0.01840 |
| Tight coverage | 0% | 0.00003 |
| Kick distance -10% | 40.11% | 0.04603 |
| Kick distance +10% | 1.65% | 0.00567 |
| Existing ordinary-punt recovered-muff sign | 13.19% | 0.01518 |

With no penalty, a rational kicker can guarantee the original Delta spot; the receiver has no positive local expected gain. The infraction makes denial costly. Shorter kicks and return/coverage personnel materially affect the decision.

The base model treats a recovered muff as a 5–15-yard loss from the receiving catch spot. The existing ordinary-punt engine's sign gives the opposite longitudinal effect, so the study tests both interpretations; it does not fix that engine code. The local model omits rush, blocks, live fatigue, coach tactics, clock costs, actual game states and downstream possessions. Assumed OOB probability is especially important.

## 4. Full-game engine trial (separate agent report)

The owner supplied the following completed 400-game-per-version results. The larger run was stopped without output. Four versions were completed (1,600 games as reported), with a 12-yard OOB infraction for each election-enabled version. The reference is the engine state used by that agent, not the older Delta calibration's baseline. The actual code, raw game logs, seeds, roster mix, matchup pairing, decision policy and full test harness were not supplied here. Preserve the aggregate results without inventing missing observations.

| Measure | Current control | Own-20 punt | Own-30 punt | Own-20, trailing receiver only |
|---|---:|---:|---:|---:|
| Points per team per game | 32.0 | 33.8 | 33.7 | 32.6 |
| Average winning margin | 14.5 | 15.8 | 15.6 | 15.2 |
| Games decided by 8 or fewer | 35% | 30% | 28% | 32% |
| Halftime leader loses | 21.7% | 20.1% | 19.0% | 17.3% |
| Leader after three quarters loses | 17.5% | 12.9% | 12.6% | 14.0% |
| Elections per game | None | 6.4 | 4.1 | 2.6 |
| Infractions per game | None | 3.0 | 1.9 | 0 |
| Kicked in play per game | None | 3.3 | 2.2 | 2.6 |
| Electors leading | None | 51% | 85% | 0% |

The accompanying report stated:

- Own 20: the kicker accepts the infraction approximately half the time and kicks in play the other half. Electing advances the receiver approximately 11 yards beyond its offered Delta spot.
- Own 30: 85% of electing teams lead at the time of the election; the option functions primarily as a way out of the penalty kill.
- Comebacks decline in every tested version. The final-quarter leader loses less often and fewer games finish within eight points; scoring increases.
- A live kickoff punt from own 20 produces a lost muff about once per eight games, and a Discount about once per thirteen games. The agent estimated the risk-adjusted value of electing as equivalent to starting at own 30.7. Exact estimator and denominator details were not supplied.
- The rule was behind an off switch in the agent's working engine, uncommitted, and normal games were unaffected according to the agent.

Per-game counts and percentages are rounded. The own-20 count of live kicks plus infractions differs slightly from elections per game because of rounding (3.3 + 3.0 = 6.3 versus 6.4); do not infer an additional outcome category from the difference. Research counts of infractions and return Discounts do not imply separate permanent public stats.

### Changes from the control

| Measure | Own 20 | Own 30 | Trailing only |
|---|---:|---:|---:|
| Points/team/game | +1.8 | +1.7 | +0.6 |
| Winning margin | +1.3 | +1.1 | +0.7 |
| Within eight | -5 pp | -7 pp | -3 pp |
| Halftime leader loses | -1.6 pp | -2.7 pp | -4.4 pp |
| Q3 leader loses | -4.6 pp | -4.9 pp | -3.5 pp |
| Relative change in Q3 comeback rate | -26.3% | -28.0% | -20.0% |

These are descriptive differences. At 400 independent observations, a proportion of 17.5% has a simple binomial standard error of about 1.9 percentage points (rough 95% margin of error 3.7 points). For two independent 400-game samples, the 17.5% versus 12.9% contrast has an approximate standard error of 2.5 points and a 95% interval of roughly -9.6 to +0.4 points. Conditional denominators may be smaller if tied states are excluded; matched-game covariance could materially change the interval. The agent's "about two points either way" is approximately one standard error, not a verified 95% interval. No formal significance conclusion is justified without raw logs and exact denominators. Directional consistency is grounds for caution, not proof of causation. The trailing-only result does not demonstrate that restricting elects to trailing teams restores comeback rates.

The full-game results and the local study answer different questions. The latter weighs the option at a fixed state; the former reports emergent use and outcomes under an engine decision policy. The local own-30 elected-pair OOB choice rate of zero does not contradict a reported 1.9 infractions per game in a different game-level model; personnel, game states, and the kicker's decision policy differ or are not known.

## 5. Statistical contract

Keep the box score and record book small. **Elects** count receiving-team declarations, including elections that produce an infraction. **Kick returns** and **kick return yards** credit actual fielded elect returns, separate from ordinary punt returns during possessions. Return yardage measures advancement after fielding, not the difference between the offered Delta spot and the eventual start. Use existing Discounts for all return touchdowns and existing penalty count/yards for the 12-yard infraction. No new elect-infraction counter or Discount subtype is required for the public box score. Research can count such events from the ordinary event ledger.

Retain the offered Delta spot separately from the actual result. A live elect declines the Delta assignment. Reverse any pending Delta debit or credit; never add kick distance, return distance, or comparative territory gain to Delta Yards. The elect is its own possession origin, not a neutral Delta restart. On untouched OOB, reinstate the original Delta assignment, and apply the 12 yards through ordinary penalty accounting. This preserves the original Delta debit/credit without attributing penalty yards to it.

| Example: receiver leading by 15 | Accept Delta | Live elect | OOB elect |
|---|---:|---:|---:|
| Offered start | 10 | 10 | 10 |
| Fielded at | — | 18 | — |
| Kick return yards | 0 | 14 | 0 |
| Actual drive start | 10 | 32 | 22 |
| Applied Delta cost | +10 | 0 | +10 |
| Penalty yards | 0 | 0 | 12 |
| Territory vs. offered spot (derived) | 0 | +22 | +12 |

A positive 22-yard comparison is an analytical measure, not a new public statistic or individual return credit. Store election decision, offered spot, kicking/receiving sides, kick distance/type, fielding spot, actual return yards, penalty event, resulting possession and spot. A Discount or lost muff does not create a fictitious receiving drive. Keep return Discounts out of offensive drive scoring. Use ordinary non-drive scoring reconciliation.

Power Play and Penalty Kill efficiency should compare ordinary accepted Delta restarts. Exclude elect outcomes, including OOB fallback, from their scoring-rate denominators and Mess Rate to avoid selection bias and penalty-driven changes to drive starts. This is a proposed analytical convention, not a change made to existing analytics. Retain offered/applied Delta values so other analyses can include or compare the elected population. Do not count a declined penalty kill as a successful kill.

## 6. Assessment and next experiment

Elects make special teams a meaningful part of the restart decision. They create value for return specialists, punter quality, ball security, coverage and weather management. The two studies establish that the decision can be real, not that unrestricted use improves the sport.

The 400-game trial changes the recommendation. Own 30 produces fewer elections than own 20 but is more heavily concentrated among leading teams. Both unrestricted versions reduce close games and fourth-quarter comebacks in the reported run. Even trailing-only does not clearly improve balance. Preserve elects as an off-by-default experimental option; do not recommend any tested configuration as the new default.

For a follow-up matched experiment, compare control, unrestricted own 20 and own 30, own 30 with one election per half, and a targeted late-game or trailing-only option. Consider an election limit before changing Delta territory or the 12-yard penalty. A limited allowance could preserve occasional return drama without giving the leader an automatic way around every penalty kill. Pre-register acceptable bounds on comeback, margin, and favorite-win changes. Record all offered and actual restarts, election decisions by score/quarter, OOB choices, scoring mix, live return risk and clock use. Report paired bootstrap intervals over matchups, not over individual returns. Evaluate the frequency and distribution of choices, not simply whether the mean gain is positive.

Engine invariants to test before adoption: no election for a canceled restart; no double possession or duplicate scoring; the offered Delta debit reversed exactly once for a live kick; OOB reinstates only the offered Delta cost and records the ordinary 12-yard penalty; actual return yards correctly credited; all return scores remain Discounts; lost muffs, bells, pindowns and consecutive score restarts preserve possession and scoring; no elects in fixed restart exceptions; clock behavior and end-of-half transitions; clean stats reconciliation. Off must reproduce current games with identical seeds. Nothing in this AAR changes engine defaults.

## 7. Reproduction and artifacts

See the [data README](README.md) for exact reproduction and validation, [local summary](elect_restart_summary.csv) for all 225 conditions, and [engine-trial aggregates](engine_trial_400_games.csv) for all supplied full-game metrics. The local script regenerates the complete 40,950-row pairing table. A second local execution reproduced both original CSVs byte for byte. The full-game report is archived as supplied aggregates, not represented as independently reproduced.
