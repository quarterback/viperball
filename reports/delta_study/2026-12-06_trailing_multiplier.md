# Delta Yards: doubling the trailing-team restart advantage

**Date:** December 6, 2026  
**Status:** exploratory possession-model experiment; not a full-engine calibration or adopted rule.

## Proposal

Keep the existing 20-yard baseline, own-1 floor, opponent-20 ceiling and qualifying-restart exceptions. Preserve the leading team's one-yard-per-point Penalty Kill cost. Test a larger Power Play advantage for the trailing team: 1.5 or 2 yards per point of deficit.

For receiving-team margin m (receiving score minus opponent score), the proposed restart spot is:

```python
start = max(1, min(80, int(20 - (k * m if m < 0 else m))))
```

where k is the trailing multiplier. The current rule uses k=1. Safety, pindown, halftime, bonus-possession and overtime exceptions remain unchanged; ordinary turnovers do not acquire a Delta restart.

See [Delta Yards mechanics](../../docs/DELTA_YARDS.md).

## Established full-engine baseline

The [November matched on/off study](README.md) simulated 3,000 matchups twice (6,000 games) on engine commit 8f4c988. Its [published summary](summary.json) is the source of these figures:

| Metric | Delta off | Current Delta |
|---|---:|---:|
| Average final margin | 28.06 | 20.01 |
| Games within 9 points | 17.57% | 24.57% |
| Games within 5 points | 10.10% | 14.47% |
| Fourth-quarter trailer wins | 9.40% | 13.83% |
| Favorite win rate | 64.10% | 64.73% |
| Lead changes/game | 1.781 | 2.226 |
| Combined scoring | 98.29 | 101.37 |
| Winner previously trailed by 18+ | 9.37% | 11.67% |

The original study recorded 44,204 score restarts and estimated an observational relationship of 0.0343 offensive points per yard of starting position (95% CI 0.0327–0.0361). The relationship is not a causal estimate.

## December 6 exploratory experiment

8,000 synthetic matchups per variant, 32,000 simulated games in total. The same random draws, team-strength differences and latent game effects are used across variants. The model uses 36 alternating possessions, scores of 0, 3, 5 or 9, and a restart adjustment when the preceding possession scored. Field position affects expected possession scoring by the published 0.0343 points per yard. The leading team's penalty remains one yard per point whenever Delta is enabled.

The model was fitted to the historical **Delta-off** mean margin, total scoring and favorite win rate. It was not fitted to the desired two-yard outcome.

| Metric | No Delta | 1 yard | 1.5 yards | 2 yards |
|---|---:|---:|---:|---:|
| Average final margin | 28.05 | 21.68 | 19.98 | 18.71 |
| Games within 9 points | 21.69% | 27.63% | 30.25% | 32.78% |
| Games within 5 points | 12.35% | 16.39% | 17.95% | 19.49% |
| Fourth-quarter trailer wins | 9.43% | 12.06% | 13.05% | 13.89% |
| Favorite win rate | 64.10% | 63.88% | 63.66% | 63.39% |
| Lead changes/game | 1.777 | 2.022 | 2.136 | 2.263 |
| Combined scoring | 98.29 | 102.07 | 104.25 | 106.20 |
| Restart share at opponent's 20 | 0.00% | 0.56% | 3.07% | 6.58% |
| Winner previously trailed by 18+ | 3.74% | 4.64% | 5.06% | 5.36% |

Compared with its own 1-yard control, the 2-yard model reduces mean margin by 2.97 points, increases games within 9 by 5.15 percentage points, increases fourth-quarter comeback wins by 1.83 percentage points, and reduces favorite wins by 0.49 percentage points. Combined scoring increases by 4.14 points. The share of qualifying restarts at the ceiling increases by 6.02 percentage points.

These figures supersede the earlier conversational table, whose claimed 8,000-game run could not be independently verified. They are from an actual simplified-model execution, not the Viperball engine.

## Field position and strategy

| Deficit | Current | Proposed | Additional yards |
|---:|---|---|---:|
| 9 | Own 29 | Own 38 | 9 |
| 14 | Own 34 | Own 48 | 14 |
| 18 | Own 38 | Opponent 44 | 18 |
| 23 | Own 43 | Opponent 34 | 23 |
| 27 | Own 47 | Opponent 26 | 27 |
| 30 | Midfield | Opponent 20 | 30 |
| 45 | Opponent 35 | Opponent 20 | 15 |
| 60 | Opponent 20 | Opponent 20 | 0 |

The ceiling is reached at a 30-point deficit rather than 60. A 27-point deficit gains 27 additional yards, associated with approximately 0.93 additional offensive points per qualifying restart under the historical regression. A trailing half-point now yields exactly one yard, removing the current half-point truncation disparity at that margin.

The largest concern is how frequently a trailing offense can begin in immediate kicking range. The simplified model cannot distinguish changes in snap-kick versus place-kick selection or success rates.

## Reproduction

Python 3 with NumPy. The parameters below were fitted by Nelder–Mead to the Delta-off historical targets, using the same 8,000 draws; fixed values reproduce the reported run without repeating the fit.

```python
import numpy as np

N = 8000
rng = np.random.default_rng(20261206)
u = rng.random((36, N))
strength = rng.normal(size=N)
latent = rng.normal(size=N)
p = np.array([.51, .17, .16, .16])
mu = p @ np.array([0, 3, 5, 9])
intercept, sig, noise = 2.72840003, .44780224, .66035803

def run(mult, slope=.0343):
    advantage = sig*strength + noise*latent
    h = np.zeros(N); a = h.copy()
    min_h = h.copy(); min_a = h.copy()
    q4 = h.copy(); prev = h.copy()
    leader = h.copy(); changes = h.copy()
    total_restarts = caps = 0
    for i in range(36):
        side = 1 if i % 2 == 0 else -1
        margin = (h-a)*side
        restart = prev > 0
        pos = np.where(restart, np.clip(np.trunc(
            20 - np.where(margin < 0, mult*margin, margin)*(mult != 0)
        ), 1, 80), 20)
        if i == 27:
            q4 = h-a
        total_restarts += restart.sum()
        caps += ((pos == 80) & restart).sum()
        target = np.clip(intercept + side*advantage + slope*(pos-20),
                         .01, 8.99)
        w = np.where(target >= mu, (target-mu)/(9-mu), (mu-target)/mu)
        c0 = p[0]*(1-w) + (target < mu)*w
        c1 = c0 + p[1]*(1-w)
        c2 = c1 + p[2]*(1-w)
        s = np.select([u[i] < c0, u[i] < c1, u[i] < c2],
                      [0, 3, 5], default=9)
        if side == 1:
            h += s
        else:
            a += s
        d = h-a
        min_h = np.maximum(min_h, -d)
        min_a = np.maximum(min_a, d)
        new = np.sign(d)
        changes += (new != 0) & (leader != 0) & (leader != new)
        leader = np.where(new != 0, new, leader)
        prev = s
    diff = h-a
    margin = np.abs(diff)
    maxdef = np.where(diff > 0, min_h, min_a)
    return dict(
        margin=margin.mean(), within9=(margin <= 9).mean(),
        within5=(margin <= 5).mean(), q4=(q4*diff < 0).mean(),
        fav=(strength*diff > 0).mean(), lead=changes.mean(),
        points=(h+a).mean(), cap=caps/total_restarts,
        comeback18=((maxdef >= 18) & (diff != 0)).mean(),
        tie=(diff == 0).mean()
    )

for k in (0, 1, 1.5, 2):
    print(k, run(k))
```

## Limitations and next step

- The repository was accessible for reading, but the full engine could not be cloned or executed in the working environment. The original raw game logs are not committed.
- This is a fixed-possession approximation, not a play-by-play simulation. It omits bells, safeties, pindowns, bonus possessions, defensive scoring, field-position carryover, halftime reset, actual clock management and overtime. Regulation ties count as non-wins in the favorite metric; Q4 starts after possession 27.
- The synthetic strength proxy and latent game effect are not actual rosters. Compared with the full-engine current-rule baseline, the model overestimates close-game frequency and underestimates large comebacks. Compare variants within this model rather than treating the absolute rates as production forecasts.
- The fitted parameters use the same synthetic sample as the experiment. No independent validation set or paired confidence intervals were computed.
- The linear field-position coefficient is observational and extrapolated; tactical effects at the ceiling may be nonlinear.

The two-yard proposal warrants a matched full-engine trial. Extend [study_delta_yards.py](../../scripts/study_delta_yards.py) to compare 1.0, 1.5 and 2.0 trailing multipliers with the leading multiplier fixed at 1.0, using the original seed and matchup design. Report paired confidence intervals, favorite wins by rating gap, fourth-quarter and 18+ point comebacks, ceiling frequency, scoring mix, bonus-possession interactions and kick selection by restart position. Do not change the default rule until those results are reviewed.

No engine or gameplay changes are included in this report.
