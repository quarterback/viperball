# Kickoff punt election: restart-level simulation report

Report from another agent, December 7, 2026. Kept as delivered. The full-game test in this repo is in [aar_2026-12-07_kickoff_punt_election.md](aar_2026-12-07_kickoff_punt_election.md).

The 12-yard penalty is important. It means the kicking team can still deny a dangerous return, but doing so gives away territory.

For the test, I'm treating the penalty as 12 yards added to the original Delta spot, not the location where the punt crosses the sideline. Either team can elect when it is due to receive possession.

The current Delta floor is the receiving team's own 10. That means a team protecting a large lead would receive the ball at its own 22 if its opponent kicked out of bounds.

## Simulation results

I tested 14 CVL roster profiles, producing 182 receiving-team and kicking-team combinations, with 10,000 sampled returns per matchup and punt type. The simulation uses the existing engine's punting, return, muff and expected drive-value formulas.

Both teams make decisions: the receiver chooses whether to elect, and the kicker chooses its least costly response, including conceding the 12-yard penalty.

### Where should the punt originate?

Percentage of matchups in which electing improves expected restart value by more than 0.05 points, for a team receiving at its own 10, own 20 and own 30, with the punt launched from the kicking team's own 20, 25, 30, 35 and 40. (The chart's values were not included with the report.)

The launching position determines whether this becomes a routine restart or an occasional tactical decision.

- **Own 20:** Electing becomes nearly automatic for teams receiving at the Delta floor.
- **Own 25:** A substantial alternative to the penalty kill.
- **Own 30:** A situational option dependent on personnel.
- **Own 35:** Rarely worth electing.

## The own-30 experiment

Assume the kicking team punts from its own 30.

| Receiving team's margin | Delta spot | Election rate |
| ----------------------- | ---------- | ------------- |
| Leading by 10+          | Own 10     | 37.9%         |
| Leading by 8            | Own 12     | 32.4%         |
| Leading by 5            | Own 15     | 23.1%         |
| Leading by 2            | Own 18     | 0%            |
| Tied                    | Own 20     | 0%            |
| Trailing by 10          | Own 30     | 0%            |

Among the matchups where electing at the floor was worthwhile:

- Average resulting drive start: **own 25.4**, 15.4 yards beyond the Delta spot
- Improved starting territory: **88.8%**
- Return discount: **2.6%**
- Lost possession on muff: **2.7%**

Despite the substantial territorial improvement, the expected restart value increases by only 0.108 points per election. The risk of losing possession offsets much of the benefit.

## The out-of-bounds penalty

The penalty produces an interesting choice for the kicking team when launching from its own 25.

### Outcomes when a floor possession is elected

| Outcome | Share |
|---|---|
| Ordinary return or recovery | 78.5% |
| Out-of-bounds penalty | 14.8% |
| Lost muff | 2.7% |
| Discount | 2.4% |
| Pindown | 1.6% |

In 10.3% of the elected matchups, the kicking team's preferred response was to concede the penalty deliberately. The remaining out-of-bounds kicks reflect the assumed 5% accidental rate.

Without the penalty, kicking out of bounds would effectively nullify the election rule.

## Proposed rule for further testing

I'd start with the kicking team's own 30. It creates another way to manage a penalty kill without making the Delta spot irrelevant.

The option would also give special teams greater significance in recruiting and roster construction. An exceptional return unit could become a legitimate part of a program's approach to protecting leads.

**Test limitations:** This was an executed restart-level simulation using stored roster profiles, rather than a complete game-engine trial. Accidental out-of-bounds frequency was assumed, and the free punt excludes rushing, blocking and clock effects. Full-game effects on competitive balance remain unmeasured. No gameplay rules have been changed.

The report linked a simulation script, summary data and all 40,950 matchup-condition results; those files were not supplied with it.
