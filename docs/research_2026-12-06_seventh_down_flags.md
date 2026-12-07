# Rules committee research: seventh- and eighth-down flags

**Date:** December 6, 2026  
**Status:** exploratory research and proposed experimental rules; not adopted or implemented in the production engine.

## Proposal

Each team receives one extension flag at the start of each half. A coach may declare a flag after an unsuccessful sixth down, before possession transfers on downs. The flag authorizes one additional down at the resulting spot and distance. It cannot reverse an interception, lost fumble, or other completed change of possession. A first down earned on a flag snap restores the normal six-down series.

Two allocations are compared:

- **Expiring:** one flag per half, no carryover.
- **Stackable:** the unused first-half flag carries over; a team may spend the second flag after a failed seventh down to authorize an eighth down. No ninth down. Flags may also be spent on separate series.

### Revised clock rule (owner's December 6 decision)

**Every flag-authorized down is untimed, irrespective of the time remaining.** The game clock freezes at the time of declaration and does not run between declaration and completion of the flag snap. Normal game-clock rules resume for subsequent ordinary downs, if regulation time remains. An offense therefore cannot burn game-clock time merely by extending an unsuccessful series with a flag. A successful conversion can still earn ordinary timed possession; that is an athletic reward, not free clock consumption.

A flag may be declared following an otherwise eligible final down at 0:00. Each flag authorizes exactly one untimed snap, not an unlimited untimed drive. A second flag may authorize an eighth down if the seventh fails without an intervening live-ball turnover. At the end of regulation, a tying score can force overtime. All flags expire before overtime; none may be used or awarded in overtime. No time is restored to the clock.

The proposed wording treats all flag snaps alike, including at halftime; whether to permit first-half 0:00 extensions was not separately specified by the owner, and the model only permits 0:00 flags in the fourth quarter. Clarify the halftime case before implementing the full rule. The engine must explicitly handle clock restart, quarter transitions, defensive scores, penalties and the existing bonus-possession entitlement; this model is not a rules adjudicator.

## Design rationale

Delta Yards is score-dependent territory. The flag is a symmetric, coach-controlled resource that buys a play, not points or territory. It may rescue a trailing team's Power Play, enable a red-zone scoring attempt, preserve possession for a leading team, or reward an offense for taking a considered sixth-down risk. The revised clock rule removes the direct clock-runoff advantage of the flag itself while preserving the value of a successful first down.

Stacking makes unused resources valuable and eighth downs exceptional. Coaches should be reluctant to spend a second flag unless the situation is high leverage, usually late in a close game and near scoring range. A failed attempt is not necessarily wasted; judge the decision against its prospective value and the future value of keeping the flag.

Comparable mechanisms include cricket's Power Surge, mixed doubles curling's limited Power Play, and football's expiring timeouts. Unlike tactical fouling or timeout exchanges intended primarily to manipulate elapsed time, the proposed flag buys a competitive play. These are design analogies, not quantitative evidence.

## Calibration

The [December 6 sixth-down audit](../docs/aar_2026-12-06_sixth_down_kicks.md) provides the latest engine baseline after the stiffer fourth/fifth-down defense adjustment: 59.6 combined points, 1.32 turnovers on downs and about 20.08 drives per game (150 matched games). The earlier November 22 audit's 0.70 turnovers on downs per game is no longer the preferred baseline.

The December 6 sixth-down conversion table is used as a proxy for extension snaps:

| Yards to gain | Conversion probability |
|---|---:|
| 1 | 45% |
| 2–3 | 35% |
| 4–7 | 32% |
| 8–12 | 26% |
| 13–19 | 18% |
| Farther | 10% |

The engine has no measured seventh/eighth-down rates. Reusing sixth-down rates is an assumption.

## Experiment A: original timing proposal

30,000 matched synthetic games per condition, six conditions (180,000 simulated games). Random seed 20261206. Two 20-minute halves, synthetic strength and coach-threshold differences, alternating approximate possessions, a score-dependent restart spot, estimated late-down distance/field position, and the conversion table above. Adapted coaches generate extra eligible failed sixth downs while a flag is available. The expiring policy has a lower use threshold; the stackable policy reserves flags for more valuable opportunities. The eighth-down policy is restricted to late competitive situations near scoring range, with a special 0:00 eligibility check.

In experiment A, flag snaps consume clock time except when the clock is already at zero. Ordinary play continuation after conversion also consumes time.

| Metric | Control | Expiring, adapted | Stackable, adapted |
|---|---:|---:|---:|
| Combined regulation scoring | 59.76 | 60.44 | 60.28 |
| Average regulation margin | 15.02 | 14.91 | 14.93 |
| Games within 9 points | 38.49% | 38.78% | 38.68% |
| Q4 trailer wins (tie proxy) | 12.52% | 12.75% | 12.69% |
| Extra snaps/game, including continuation | 0 | 1.26 | 0.80 |
| Games with a flag used | 0% | 51.53% | 34.64% |
| Games with an eighth down | 0% | 0% | 1.69% |
| Unused flags/game | — | 3.34 | 3.57 |
| Share of activations in final five minutes | — | 22.6% | 37.6% |

The stackable adapted condition recorded 4,850 late activations: 2,697 trailing, 1,909 leading, 244 tied. The coach policy therefore produces substantial use by leaders, although its frequency is assumed rather than empirically measured.

| Clock already at 0:00 (30,000 games) | Expiring | Stackable |
|---|---:|---:|
| Seventh-down attempts | 34 | 39 |
| Eighth-down attempts | 0 | 25 |
| Scoring extensions | 13 | 23 |
| Scoring extensions with regulation win | 11 | 20 |
| Scoring extensions with regulation tie | 2 | 3 |
| Eighth-down regulation wins | 0 | 4 |

| Coaching sensitivity: points/game above control | Expiring | Stackable |
|---|---:|---:|
| Existing sixth-down behavior | +0.53 | +0.40 |
| Adapted sixth-down behavior | +0.68 | +0.52 |

A sixth exploratory condition (stackable, no adaptation, less reservation) is available in the reproduction script. The original result is an indication of what the assumed policies do, not evidence that real coaches will use flags at these rates.

## Experiment B: every flag snap untimed

The same 30,000 synthetic matchups were rerun for each of the two flag allocations, with adapted coaches and flag-snap clock consumption set to zero. Ordinary continuation after a conversion still consumes time. The original control is reused. This adds 60,000 game runs, bringing the total to 240,000 across eight conditions.

| Metric | Control | Expiring, frozen | Stackable, frozen |
|---|---:|---:|---:|
| Combined regulation scoring | 59.76 | 60.80 | 60.51 |
| Change vs control | — | +1.04 | +0.74 |
| Average regulation margin | 15.02 | 14.98 | 14.98 |
| Games within 9 points | 38.49% | 38.57% | 38.50% |
| Q4 trailer wins (tie proxy) | 12.52% | 12.77% | 12.76% |
| Extra snaps/game, including continuation | 0 | 1.28 | 0.82 |
| Games with a flag used | 0% | 51.53% | 34.64% |
| Games with an eighth down | 0% | 0% | 1.68% |
| Unused flags/game | — | 3.33 | 3.57 |
| Game-clock seconds consumed by flag snaps | 0 | 0 | 0 |
| Ordinary continuation seconds/game | 0 | 10.46 | 6.56 |

| Clock already at 0:00 (30,000 games) | Expiring, frozen | Stackable, frozen |
|---|---:|---:|
| Seventh-down attempts | 29 | 39 |
| Eighth-down attempts | 0 | 7 |
| Scoring extensions | 12 | 20 |
| Scoring extensions with regulation win | 10 | 18 |
| Scoring extensions with regulation tie | 2 | 2 |
| Eighth-down regulation wins | 0 | 2 |

The frozen stackable rule produces eighth downs in about one game in 60 and two eighth-down regulation winners in this sample. These rare-event counts are not reliable frequency forecasts. In particular, fewer eighth downs at 0:00 than under experiment A are mechanically consistent with the fact that a seventh-down flag no longer consumes the remaining time.

The scoring difference remains modest. Freezing the flag snaps eliminates their direct clock cost by construction, but successful conversions still create ordinary plays that can consume time. The model retains the same coaching thresholds in the freeze experiment; it does not reoptimize coaches for the changed clock rule.

## Reproduction and limitations

Run [study_seventh_down_flags.py](../scripts/study_seventh_down_flags.py) with Python 3 and NumPy from any directory. The script prints all eight conditions, with raw means and utilization rates. Its historical variable names 'untimed7' and 'untimed8' count only snaps for which the clock is already at zero, not all untimed snaps in experiment B. 'extra_snaps' includes estimated continuation snaps after a successful conversion.

- The full engine was not executed for this study. The synthetic model omits detailed play calling, defensive returns, full field-position carryover, bells, pindowns, bonus possessions, and actual overtime. Regulation ties use a shared random winner proxy for Q4 comeback statistics; points and margins are regulation-only.
- The sample uses synthetic strength and coaching variables, not actual roster matchups. Flag utilization, kicking choice and rare-event frequency depend on assumed thresholds, field position and timing distributions.
- The original control reproduces combined scoring and drive count approximately; the newer frozen rule does not have independent validation. No paired confidence intervals were calculated.
- Late flag use by leading teams is partly programmed into the coach policy. No causal win-probability leverage or clock-denial effect has been established.
- The scoring model treats a kick attempt as terminating flag eligibility. The full-engine implementation must resolve missed snap-kick treatment in accordance with the actual rules and the remaining flag resource.
- The model's 0:00 extensions are fourth-quarter only. First-half expiration, penalty interactions and live-ball defensive scores are not evaluated.
- The model uses a simplified alternating possession schedule. It cannot establish actual tactical balance or scheme-specific effects.

## Recommended full-engine committee trial

Keep the production rules unchanged. Add feature switches for expiring and stackable flags and frozen versus ordinary flag-snap timing, with the revised frozen rule as the primary candidate. Implement an explicit flag resource and down-extension state, coach evaluation before a turnover-on-downs transfer, normal reset on conversion, and a regulation-end gate that permits only authorized additional snaps. Verify that no time runs during flag administration or the snap, and that flags cannot be used in overtime.

Compare identical seeds, rosters, schemes and weather. Report scoring by channel, margins, upset rates, sixth-down choices, flag opportunities/usage by score/clock/distance/territory, red-zone yield, possession continuation, clock consumed on ordinary plays after conversions, unused flags and regulation-end outcomes. Log decision reasons and test coaching styles separately. Include targeted scenarios at 0:00, unsuccessful seventh downs, live-ball turnovers, scoring ties, conversions at expiration and ordinary timed continuation. Use paired confidence intervals and much larger samples for rare endings.

The committee should prioritize stackable, frozen flag downs as the experimental design, not change default gameplay based on this synthetic model alone.
