# After action record: power play and penalty kill coaching

Date: 2026-12-06

## What was asked

Ron found that the updated special teams playbooks weren't showing, and asked for the special teams coach to be built around Delta play: the power play and the penalty kill. He wanted ratings for it the way hockey teams are known for strong power plays and penalty kills. He asked who should pick the schemes and said the special teams coach should influence how they are run rather than decide them.

## Decision

The head coach picks each Delta unit's scheme. For each unit, her coordinator's choice wins at a rate set by how much she delegates. Ron's program can pick each unit itself. The coordinator's ratings decide how well the schemes are run.

## Changes

- `engine/coaching.py`: every coach has Power play and Penalty kill ratings from 25 to 95. Coaches without them get ratings read from instincts and rotations, with a stable lean toward one side; special teams coordinators run 8 points higher. The rating counts for a quarter of a special teams coordinator's overall.
- `engine/delta_schemes.py`: each scheme leans aggressive, balanced or cautious, and coaches prefer schemes that fit their risk tolerance and aggression. `choose_book` blends head coach and coordinator picks by delegation. `set_scheme` and `apply_program_choices` lock a program's own picks. The rating sets a new scheme's starting proficiency, how fast it is learned, how strongly and reliably its packages play, and an edge of up to 35 percent either way on each scheme's trade. A shadowing bug in `validate()` is fixed.
- `engine/game_engine.py`: on power play and penalty kill drives, the offense's edge minus the defense's moves run and lateral yards, kick pass completion and snap kick pressure. Defensive Delta calls tilt their run and kick effects by the edge. The weights are in `V2_ENGINE_CONFIG` (`delta_execution_run` 0.16, `delta_execution_kick` 0.08, `delta_execution_pressure` 0.5) and can be switched off with `delta_execution_enabled`.
- `engine/season.py` and `api/main.py`: season setup and the dynasty season start carry the program's Delta picks.
- Site:
  - The season setup page and the dynasty hub have a Delta units picker.
  - The Playbooks page lists every special teams scheme by unit.
  - The coach page shows Power play and Penalty kill.
  - The team page shows the coordinator's ratings and the units being run.
  - College and pro team stats add PP, PP%, PK, PK%, and the team's own penalty kill drives.
- The eyebrow labels on the style and playbook cards are gone.

## Results

A probe ran paired games with the home coordinator at 95 and then at 25, with the same seeds and opponents. Before lateral yards and snap kick pressure were added, over 600 games:

| Home coordinator | Power play scored | PP points per drive | Penalty kill held scoreless | Opponent points per PP drive |
|---|---|---|---|---|
| 95 | 44.0% | 2.66 | 59.5% | 2.30 |
| 25 | 38.4% | 2.37 | 58.8% | 2.46 |

The power play gap was clear. The penalty kill showed up in points allowed more than in drives held scoreless, because many power play drives score with laterals and snap kicks, which the ratings didn't reach yet. Lateral yards and snap kick pressure were added after that, and Ron asked to push before another probe ran, so the effect of that last change isn't measured.

## Checks

- `tests/test_delta_coaching.py` (new, 8 tests) and the updated Delta scheme and playbook tests.
- Ron asked for a smoke check and no full suite run.

## Open

- Measure the penalty kill again with laterals and snap kick pressure included.
- Ron hasn't played it yet. Tuning waits for his read.
