# Elects: proposed rules and five-version possession test

Report from another agent, December 7, 2026. Kept as delivered, with its charts noted where their values were not included. Ron's ruling after it: a team may elect whenever it is receiving and is tied or trailing; there is no limit by half or by number. The full-game test is in [aar_2026-12-07_kickoff_punt_election.md](aar_2026-12-07_kickoff_punt_election.md).

## Proposed elect rules

| Provision            | Rule                                                       |
| -------------------- | ---------------------------------------------------------- |
| Eligibility          | Receiving team is tied or trailing after the scoring play. |
| Kick origin          | Kicking team's own 20.                                     |
| Kick type            | Free punt. Spiral, drop punt and rugby punt permitted.     |
| Out of bounds        | 12-yard penalty from the offered Delta spot.               |
| Clock                | Starts when the receiving team touches the ball legally.   |
| Possession           | Ordinary return and loose-ball recovery rules.             |
| Scoring              | Existing Discounts, bells and pindowns.                    |
| Usage limit          | None initially.                                            |
| Opening and halftime | Existing fixed restarts remain.                            |

**1. The elect as a late-game weapon.** Starting the clock on legal receipt makes the elect interesting in the final minutes. A team trailing by six with 15 seconds remaining might trust its return unit over its ability to manufacture a touchdown from its own 26. That creates a meaningful decision based on time remaining rather than expected field position alone. The AI needs to recognize that distinction.

**2. Let punters choose their delivery.** Keep the existing distinctions between spiral, drop and rugby punts. A long spiral might pin the receiver deep, while a low, bouncing rugby punt might produce a difficult catch and a potential bell. The kicking team should have something to gain from executing an elect well.

**3. Test a slightly deeper launch position.** The own-30 version makes little sense once leading teams become ineligible. Compare the own 15 and own 20.

One implementation issue: the existing rulebook lists free kicks out of bounds as a five-yard penalty. Elects would require a specific 12-yard enforcement provision, although both would remain ordinary penalties statistically.

## Five-version test

12,000 matched simulations per version, 60,000 total. A timed possession-level simulation using the existing roster-based return formulas, not a full-engine trial. Versions: Control (no elects); A (trailing only, own 20); B (tied or trailing, own 20); C (tied or trailing, own 15); D (tied or trailing, own 20, once per half).

| Metric                | Control | A      | B      | C      | D      |
| --------------------- | ------- | ------ | ------ | ------ | ------ |
| Points/team           | 31.89   | 32.10  | 32.15  | 32.60  | 32.07  |
| Average margin        | 14.93   | 14.93  | 14.96  | 14.97  | 14.95  |
| Within 8 points       | 35.33%  | 35.19% | 35.07% | 35.12% | 35.17% |
| Halftime leader loses | 19.31%  | 19.43% | 19.44% | 19.35% | 19.36% |
| Q3 leader loses       | 12.88%  | 12.75% | 12.70% | 12.87% | 12.77% |
| Favorite wins         | 63.92%  | 63.94% | 64.07% | 64.01% | 63.93% |

| Metric                           | A     | B     | C     | D     |
| -------------------------------- | ----- | ----- | ----- | ----- |
| Elects/game                      | 0.80  | 0.98  | 2.71  | 0.67  |
| Live kicks/game                  | 0.66  | 0.79  | 1.64  | 0.54  |
| OOB share                        | 17.9% | 19.2% | 39.4% | 20.4% |
| Territory gained relative to Delta | +12.0 | +12.4 | +11.6 | +12.5 |

Elects were most attractive in competitive games and fell off as deficits grew (chart values not included). Under C: 1.64 live elects a game, a return discount 1 game in 20, a lost muff 1 game in 18. Gonzaga's roster profile elected on 39.9% of eligible opportunities, Alabama's on 29.1%.

Recommendation: advance C (own 15, tied or trailing) to full-engine testing alongside B. The model's control underestimates the full-engine fourth-quarter comeback rate, and its clock, weather and accidental out of bounds assumptions are uncalibrated.

The report linked its study, code, data and confidence intervals; those files were not supplied with it.
