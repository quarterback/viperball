# Rules committee decision: Viperball expands to 13-a-side

**Decision date: December 1, 2026.**
**Status: approved design, implemented on the expansion branch.** See the [measured results](aar_2026-12-01_thirteen_a_side.md).

## Historical record

The original 11-player game is being expanded to 13 players per side. This follows the December 1 engine tuning, Discount and Interception Mark Rule (#445), and game-day coaching overhaul (#446). Implement the expansion in a separate PR based on the reconciled engine. This date records the design decision, not the date the code became effective.

The first proposal added a Concierge on offense and a Wide Monitor on defense (12-a-side). The second added a Rover on defense and considered a Link on offense. The Link was rejected because it overlaps existing roles. The final decision is a flexible offensive slot occupied by an Upback or Split End. Teams recruit both and choose according to scheme and situation.

## Positions and rules

Every ordinary offensive snap has 13 players: the existing eleven, a mandatory Concierge, and either an Upback or Split End. Every ordinary defensive snap has the existing eleven plus a mandatory Wide Monitor and Rover.

- **Concierge (CC):** offensive center and dedicated Zeroback blocker. Starts with the ball and initiates the snap. Ineligible to receive kick passes while assigned to CC. Interior blocking, protection, rushing lanes. Strength, blocking, awareness, balance, technique. S&C/Line Coach oversees development and rotation.
- **Wide Monitor (WM):** deep cornerback/safety hybrid. Must align at least 15 yards behind the line of scrimmage at the snap; proposed goal-line exception is deepest legal alignment when less than 15 yards are available. Free to move after snap. Deep coverage, interceptions, help coverage, pursuit. Fast, receiver-quality hands, agility, awareness; kicking valuable for marks.
- **Rover (RV):** mobile intermediate defender. No fixed depth. Lateral containment, short/intermediate coverage, tracking supporting runners, run pursuit; may spy or rush. Tackling, awareness, pursuit, agility, coverage.
- **Upback (UB):** eligible backfield player, fullback-like lead blocker, protection, short-yardage carries, outlet receiving and lateral support. Can coexist with Halfback. Strength, blocking, balance, awareness, carrying.
- **Split End (SE):** eligible perimeter receiver aligned wide near the line. Separation, contested catches, downfield kick-pass reception, perimeter carries and lateral support. Speed, acceleration, hands, agility, receiving.

CC and WM are mandatory, as is RV. UB and SE compete for the additional offensive slot; do not field both in that slot. Preserve two-way and Seagull systems. CC backward-lateral eligibility and special-teams-specific alignment details should be made explicit in implementation; the proposed default is to permit legal backward laterals.

## Personnel selection

Initial proposed scheme preferences (UB/SE percentages, not hard constraints):

| Scheme | UB | SE |
|---|---:|---:|
| Ground Control | 85 | 15 |
| Stampede | 80 | 20 |
| Ball Control | 75 | 25 |
| Slick N Slide | 60 | 40 |
| Balanced | 50 | 50 |
| Chain Gang | 45 | 55 |
| Six Shooter | 40 | 60 |
| Mismatch | 35 | 65 |
| East Coast | 30 | 70 |
| Ghost | 25 | 75 |
| Boot Raid | 20 | 80 |
| Quick Strike | 15 | 85 |
| Shock and Awe | 10 | 90 |

OC adapts to roster quality, fatigue, opponent, down/distance and HC objectives. Map these preferences to actual scheme identifiers in the repository. Against UB, RV emphasizes run recognition and containment; against SE, RV emphasizes intermediate coverage and WM deep coverage. Reuse existing coordinator adjustment and marking systems; avoid duplicate penalties.

Proposed archetypes: CC Anchor/Technician/Road Grader; WM Ball Hawk/Lockdown/Sweeper/Playmaker; RV Run Stopper/Pursuit Specialist/Coverage Rover/Disruptor; UB Lead Blocker/Power Back/Receiving Back/Protector; SE Deep Threat/Possession Receiver/Route Specialist/Contested Catch Specialist.

## Baseline and expected effects

Existing repository reports, from separate 11-player runs:

| Measure | Reported value |
|---|---:|
| Combined points/game (discount smoke test) | 75.4 |
| Combined plays/game (coaching smoke test) | 161.7 |
| Combined drives/game (coaching smoke test) | 23.2 |
| Interceptions/game (discount smoke test) | 4.16 |
| Sacks/team/game (tuning smoke test) | 2.54 |
| Sack rate per kick pass (tuning smoke test) | 10.2% |
| Runs for zero or negative yards (tuning smoke test) | 25.1% |
| Marks/game (later mark tuning, owner-reported) | 0.74 |
| Free-kick make rate | 23% |
| Top receiver share of receiving yards (tuning smoke test) | 41.8% |
| Penalties/game (tuning smoke test) | 14.2 |

Sources: [engine tuning](https://github.com/quarterback/viperball/blob/82f82d973abff17f2ad5297b878751ac5a1f907b/docs/aar_2026-12-01_engine_tuning_batch.md), [discounts and marks](https://github.com/quarterback/viperball/blob/82f82d973abff17f2ad5297b878751ac5a1f907b/docs/aar_2026-12-01_discounts_and_free_kicks.md), [game-day coaching](https://github.com/quarterback/viperball/blob/f84a7bced9cb08b7be135490cba1371c134cbcd3/docs/aar_2026-12-01_game_day_coaching_overhaul.md).

Expected effects: CC improves protection and interior rushing; WM reduces deep completions and breakaways; RV improves intermediate and lateral containment; UB adds protection and run support; SE stretches coverage and adds receiving options. These are hypotheses, not calibrated effects. Earlier conversational numerical projections were not backed by verifiable executed simulation code or outputs and are excluded from the empirical record. No integrated 13-player engine run exists in this report.

## Implementation

Integrate player generation, position ratings, depth charts, roster construction, recruiting, scouting, development, coaching, formations, legal alignment, eligibility, blocking, rushing, kick passing, laterals, interception selection, marks, pursuit, special teams, substitutions, fatigue, snap participation, statistics and presentation. Cover college, pro, WVL, high school and international modes. Use player attributes and actual assignments rather than blanket probability multipliers. Update README/rules and all hard-coded player counts.

Preserve six downs for 20 yards, 100-yard field, no forward passes, legal kick passes and backward laterals, 9-point offensive touchdowns, 6-point Discounts for all return touchdowns, 5-point interception mark free kicks, Delta restarts, power play/penalty kill, and optional bonus possessions off by default. Preserve the reconciled game-day coaching behavior.

## Validation

Run a small matched-seed comparison of the reconciled 11-player engine and 13-player engine, including UB-heavy, SE-heavy and adaptive configurations. Report points, drives, possession efficiency, rushing and negative yards, pressure and sacks, completion by distance, explosive plays, lateral frequency and efficiency, interceptions, DTDs, marks, positional production, snap participation, fatigue, substitutions and scheme differences. Use targeted tests for legal formations, eligibility, roster construction, substitutions and statistical reconciliation. No full-suite or extensive calibration exercise. Tune through normal season and dynasty play.

Record implementation commit, effective date and measured results in a follow-up AAR.
