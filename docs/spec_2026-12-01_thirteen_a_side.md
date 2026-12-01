# Rules committee decision: Viperball expands to 13-a-side

**Decision date: December 1, 2026.**
**Status: personnel expansion implemented on the expansion branch.** The field dimensions and Deep End name are approved for the version 3.0 rules. See the [measured personnel results](aar_2026-12-01_thirteen_a_side.md).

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

**Deep End (DE)** is the new name for the Keeper, the defensive return position. It works with the returner and covers space behind the front. The Wide Monitor keeps her separate minimum depth requirement.

CC and WM are mandatory, as is RV. UB and SE compete for the additional offensive slot; do not field both in that slot. Preserve two-way and Seagull systems. CC backward-lateral eligibility and special-teams-specific alignment details should be made explicit in implementation; the proposed default is to permit legal backward laterals.

## Return unit proposal from the v3.0 patch

The Wide Monitor would field most deep missed kicks. Deep Ends would escort and block for her and take the safe catch under pressure. A front without a Deep End would keep the extra pressure player and leave the returner without that escort.

The patch also proposes Seagull listings at Upback, Split End and Rover, with Concierge and Wide Monitor excluded. It calls for a 36 player game day roster. The current expansion uses a standard roster of 46 and has no separate game day roster limit.

The return assignments, listing changes and game day roster selection need engine work before they can appear as active rules. The engine and active rulebook still place the Wide Monitor at the goal line when the line of scrimmage is within 15 yards. The field proposal below gives her room to use the end zone when that rule is implemented.

## Field

The field's dimensions were never spelled out beyond the American college field the game started on. With 26 players on the field they are now.

### Fixed on every ground

- 100 yards goal line to goal line, with 10 yard end zones (120 yards in all).
- Yard lines every 5 yards, numbered every 10 from each goal line to midfield.
- Gaelic H posts on the back line of each end zone, centered across the field: uprights 6.5 meters (21 feet 4 inches) apart, crossbar 2.5 meters (8 feet 2 inches) high, uprights at least 7 meters (23 feet) tall.

Length and end zone depth stay fixed because box score field position, the 20 yards a set of downs must gain, expected points and every kick distance (yards to the goal line plus 10, in at least five places in `engine/game_engine.py`) assume them. A deeper end zone would move the posts and reopen the kicking tuning.

### Width varies by ground

Width, sideline to sideline, may vary from ground to ground within a band for each level, the way soccer pitches do. The preferred width at every level is 65 yards.

| Level | Narrowest | Widest | Preferred |
|---|---:|---:|---:|
| Pro leagues (pro, WVL, international) | 63 yards | 70 yards | 65 yards |
| College | 60 yards | 72 yards | 65 yards |
| High school | 55 yards | 65 yards | 65 yards |
| Neutral site postseason games, all levels | 63 yards | 70 yards | 65 yards |

- Each home team registers its width with its league before the season. It may not change during the season.
- Between seasons a grass ground may move each sideline up to 1½ yards (3 yards of width in all). A turf ground changes width only when its surface is replaced. A ground under a fixed roof keeps the width it was built with.
- A ground that cannot reach its level's narrowest width because of how its stadium is built may play at its widest possible width with the league's permission. No ground may exceed its level's widest width.
- A home playoff game uses the host's width. A neutral site postseason game must fall within the neutral site band.
- The registered width is part of the official record of every game. The Referee confirms before the game that the field matches it; a field that does not is reported to the league and the game is played as marked.

### Hash marks

Hash marks sit three eighths of the width in from each sideline. On the old 53⅓ yard field that is 20 yards, the NCAA spacing the game uses now.

| Width | Hashes from sideline | Between hashes |
|---:|---:|---:|
| 55 yards | 20⅝ yards | 13¾ yards |
| 60 yards | 22½ yards | 15 yards |
| 63 yards | 23⅝ yards | 15¾ yards |
| 65 yards | 24⅜ yards | 16¼ yards |
| 70 yards | 26¼ yards | 17½ yards |
| 72 yards | 27 yards | 18 yards |

A ball downed outside the hashes is spotted on the nearest hash.

### Space per player

Square yards of field of play (goal line to goal line) per player on the field:

| Players a side | Width | Square yards per player |
|---:|---:|---:|
| 11 | 53⅓ | 242 |
| 13 | 53⅓ | 205 |
| 13 | 55 | 212 |
| 13 | 60 | 231 |
| 13 | 63 | 242 |
| 13 | 65 | 250 |
| 13 | 70 | 269 |
| 13 | 72 | 277 |

At 63 yards, 13 a side has the same space per player as 11 a side on the old field, which sets the pro minimum. The preferred 65 is slightly roomier. High school at 55 is the tightest ground in the sport. For comparison, rugby league plays 13 a side on a field 100 by 68 meters (about 313 square yards per player), and Canadian football's 2027 field of 100 by 65 yards for 12 a side gives about 271.

With 10 yard end zones, the Wide Monitor's 15 yard depth fits until the ball is inside the 5. Inside the 5 the end line is less than 15 yards behind the line of scrimmage, which is where the goal line exception above applies.

### What width does

Nothing is tuned to a scoring target. Width changes the room the engine already models.

- **Wide grounds** give edge runs, lateral chains, kick passes and returns more room. The Halfback's speed counts for more, the flex slot leans to the Split End and her matchup with the Wide Monitor grows. Longer returns make the Keepers' escort worth more, so a front without Keepers gives up more return yards.
- **Narrow grounds** pack the defense together and help the box and the Rover. The Upback's power counts for more and the flex slot leans to her. Returns are shorter, so a front without Keepers costs less.
- **Visitors adjust through the flex slot**, which swaps at any dead ball.
- **No home edge is added.** Any edge from a ground comes from a coach building a roster and game plan for its width.

### How widths are set

- **New universe or dynasty.** Each program's width comes from a hash of its name, as its roof and surface do now, drawn toward 65 with real tails. College: about 70 percent at 63 to 67 yards, 15 percent at 60 to 62, 15 percent at 68 to 72. Pro grounds mostly 64 to 66. High school leans narrow, since many grounds are shared: about 40 percent at 55 to 58, the rest up to 65.
- **Coach requests.** A head coach in at least his second season may ask to change the width before the season. Kick pass, lateral and open coaches ask to widen; run first, touchdown first and defense first coaches ask to narrow. A grass ground moves up to 3 yards toward the request within the band, a turf ground only in a season it is resurfaced (about one in eight), a fixed roof ground never. A new coach inherits the width, so a ground drifts toward its coach's style over several seasons.

### Field implementation

1. Add `width_yd` to `Venue` in `engine/weather.py`, drawn where the roof and surface are, and derive the hashes from it. A program's current width is save state, one number per program, since coach requests change it.
2. Replace the module constants in `engine/field_width.py` (`FIELD_WIDTH`, `HASH_FROM_SIDELINE`, `LEFT_HASH`, `RIGHT_HASH`, `MIDDLE`, used about 24 times there and 17 times in `engine/game_engine.py`) with a per game field object the engine holds and passes in. Every clamp, mirror, punt landing, return end and kick landing reads from it.
3. Make width count in yards. `room_mod` and `return_plan` divide room by the ground's own middle, so a 72 yard ground would play exactly like a 53⅓ yard one. Measure room against a fixed reference half width, the old 26⅔ yards, and keep `ROOM_EFFECT` and the return caps.
4. `assign_channels` already splits the perimeter by the share of room on each side and handles any width. `kick_angle_factor` makes kicks from a hash a little harder on wide grounds through geometry alone.
5. The offensive coordinator's choice between Upback and Split End reads the ground's width, leaning Split End as it widens and Upback as it narrows. The defensive coordinator's choice of a front without Keepers weighs return room.
6. Neutral site postseason venues draw from the neutral site band; home playoff games use the host's width.
7. Put the width in each game's record, box score header and exports.
8. Update the Field sections of RULES.md and README.md (both still say 53⅓ yards with NCAA hashes) in the same PR as the engine change.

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

Expected effects: CC improves protection and interior rushing; WM reduces deep completions and breakaways; RV improves intermediate and lateral containment; UB adds protection and run support; SE stretches coverage and adds receiving options. These are hypotheses, not calibrated effects. Earlier conversational numerical projections were not backed by verifiable executed simulation code or outputs and are excluded from the empirical record. The follow up [personnel report](aar_2026-12-01_thirteen_a_side.md) records the matched seed comparison on the original field.

## Implementation

Integrate player generation, position ratings, depth charts, roster construction, recruiting, scouting, development, coaching, formations, legal alignment, eligibility, blocking, rushing, kick passing, laterals, interception selection, marks, pursuit, special teams, substitutions, fatigue, snap participation, statistics and presentation. Cover college, pro, WVL, high school and international modes. Use player attributes and actual assignments rather than blanket probability multipliers. Update README/rules and all hard-coded player counts.

Preserve six downs for 20 yards, 100-yard field, no forward passes, legal kick passes and backward laterals, 9-point offensive touchdowns, 6-point Discounts for all return touchdowns, 5-point interception mark free kicks, Delta restarts, power play/penalty kill, and optional bonus possessions off by default. Preserve the reconciled game-day coaching behavior.

## Validation

Run a small matched-seed comparison of the reconciled 11-player engine and 13-player engine, including UB-heavy, SE-heavy and adaptive configurations. For the field, run the same teams at 60, 65 and 72 yards: wider grounds should show more edge yards, kick pass completions, return yards and Split End snaps, and narrower grounds should help inside runs, the box and Upback usage. The direction matters; the size floats. Report points, drives, possession efficiency, rushing and negative yards, pressure and sacks, completion by distance, explosive plays, lateral frequency and efficiency, interceptions, DTDs, marks, positional production, snap participation, fatigue, substitutions and scheme differences. Use targeted tests for legal formations, eligibility, roster construction, substitutions and statistical reconciliation. No full-suite or extensive calibration exercise. Tune through normal season and dynasty play.

Record implementation commit, effective date and measured results in a follow-up AAR.
