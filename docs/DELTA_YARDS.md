# Delta Yards mechanics

**Status:** current engine-derived reference. Verified against `main` snapshot `51bb91d` on November 26, 2026, and updated for the second half restart, coin toss and bonus possession fixes on November 28, 2026. The implementation source is `engine/game_engine.py`; dated reports and older prose docs are historical when they disagree with this behavior.

## Core rule

Viperball does not use a traditional kickoff. After a qualifying score, the non-scoring team begins its next possession from a score-dependent field position.

Let:

- `s_i` be the receiving team's score immediately after the scoring play;
- `s_j` be its opponent's score;
- `m_i = s_i - s_j` be the receiving team's margin;
- the configured baseline be `20`.

The current engine implements:

```text
start = clamp(int(20 - margin), 10, 80)
```

A positive margin means the receiving team leads and starts farther back. A negative margin means it trails and starts closer to the opponent's goal.

Examples:

| Receiving team's margin | Starting spot |
|---:|---:|
| Tied | Own 20 |
| Down 14 | Own 34 |
| Up 10 or more | Own 10 |
| Down 60 or more | Opponent's 20 |

The lower bound is the receiving team's own 10-yard line (`delta_spot_floor`). The upper bound is field position `80`, the opponent's 20-yard line (`delta_spot_ceiling`). The floor was the 1 until December 2026; a leading team now loses at most 10 yards.

## Qualifying score restarts

Delta Yards applies to the engine's score-restart path, including:

- offensive touchdowns;
- successful snap kicks;
- successful place kicks;
- punt return touchdowns;
- interception return touchdowns;
- missed drop-kick return touchdowns;
- blocked kicks, blocked punts, or muffed punts returned for touchdowns.

The restart uses the score margin **after** the scoring play.

The opening possession uses the same restart path, but the score is tied, so the coin toss loser starts at the baseline 20.

## Fixed-restart exceptions

### Safety

A safety does not trigger Delta Yards on the immediate restart. The team that conceded the safety receives the ball at the configured baseline, currently its own 20, with first-and-20.

The two points still enter the score margin and therefore affect any later Delta restart.

### Pindown

A pindown does not trigger Delta Yards on the immediate restart. The kicking team scores 1 point, and the receiving team starts at its own 25 with first-and-20.

The point still enters the score margin and therefore affects any later Delta restart.

### Bell

A bell does not trigger a restart. It is a live-ball score worth 0.5 points, and play continues under the possession outcome of the recovery.

A bell affects Delta Yards only by changing the score margin used by a later qualifying score restart.

### Turnovers and ordinary kicks

Turnovers on downs, fumbles without return touchdowns, interceptions without return touchdowns, punts, missed kicks returned without a score, and other ordinary possession changes do not use Delta Yards. They use the field position produced by the play.

A bonus possession starts from the baseline 20, not from a Delta-adjusted spot. When a bonus comes due right after a score, it replaces the Delta restart the other team was owed. That restart is discarded: its yards come off the other team's Delta Yards totals and the bonus drive carries no Delta cost.

## Half-point implementation

Scores may be fractional because bells are worth 0.5. The engine stores scores as floats but stores field position as an integer. It applies Python's `int()` to the calculated yardline, truncating the resulting yardline toward zero.

That produces the current half-point behavior:

| Receiving team's margin | Raw calculation | Implemented spot | Practical effect |
|---:|---:|---:|---|
| +0.5 | 19.5 | 19 | Leading team loses 1 yard |
| -0.5 | 20.5 | 20 | Trailing team gains 0 yards |
| +1.5 | 18.5 | 18 | Leading team loses 2 yards |
| -1.5 | 21.5 | 21 | Trailing team gains 1 yard |

The implemented rule is therefore not perfectly symmetric around half-point margins. A trailing half-point is discarded; a leading half-point can cost a full yard.

For design writing, the clean rule is `20 - margin`. For engine-accurate analysis, use `int(20 - margin)` and the bounds above.

## Compound scores

In the blocked-kick touchdown path, the engine can award both:

- 0.5 for the bell;
- 9 for the return touchdown.

Both are added before the post-score restart. The Delta restart therefore uses the full 9.5-point scoreboard change, subject to the integer truncation behavior above.

## Halftime and quarter boundaries

The second half starts with a fresh possession. The coin toss winner, who deferred, receives at her own 20 with first and 20, and no Delta adjustment applies.

Whatever was happening when the second quarter ended stops there. A drive in progress ends with the half. A Delta restart calculated after a score on the last play of the half is discarded, and its yards come off the receiving team's Delta Yards totals.

The first and third quarter breaks do not create a new possession. A drive in progress at those breaks continues, and the drive log joins the two parts.

## Overtime

Overtime does not use Delta Yards.

Each overtime period:

- lasts 8 minutes;
- starts from the 20-yard line;
- alternates the starting team;
- starts with the away team in odd-numbered overtime periods;
- clears bonus-possession state.

The engine permits a maximum of five overtime periods.

## Analytics definitions

The engine's Delta tracking uses:

```text
delta_cost = baseline - start
```

Interpretation:

- positive `delta_cost`: the receiving team lost field position because it leads;
- zero: neutral restart;
- negative `delta_cost`: the receiving team gained field position because it trails.

For public analysis, it is usually clearer to report:

- **Delta advantage:** `start - baseline` for a trailing team;
- **Delta cost:** `baseline - start` for a leading team;
- **Power Play:** a drive begun with better field position because the team trails;
- **Penalty Kill:** a drive begun with worse field position because the team leads;
- **Neutral:** a drive begun at the baseline.

Actual points, expected points and conversion rates should be reported separately from Delta context. Delta Yards changes possession difficulty; it does not award points.

## Calibration switch

The engine configuration includes `delta_restarts_enabled`, defaulting to `True`. When disabled for paired calibration, qualifying restarts use the fixed baseline instead of the score-adjusted spot. This is a research and calibration switch, not a separate public rule.

## Design interpretation

Delta Yards is a transparent comeback mechanic. It does not award points or change player ability. It changes the geometry of the next possession:

- the trailing team receives easier field position;
- the leading team receives harder field position;
- the rule is visible, symmetric and bounded;
- the team still has to convert the possession.

In design terms, Delta Yards couples score and space. The score is not only the accumulated result; it becomes part of the state that defines the next drive.
