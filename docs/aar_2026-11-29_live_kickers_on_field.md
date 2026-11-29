# AAR: kick passes and snap kicks come from players on the field

## What was wrong
The new tape draws the lineup the engine records for each snap. In a test game (Indiana vs Alabama, seed 7) the Indiana kicker, ZB10 Madison Williams, kicked all 59 kick passes while the recorded lineup had another zeroback on the field. The engine picked kick passers and snap kickers from the whole roster (`_kicker_candidates`), while shift rotation decided who was actually on the field. Rotation and work rate never touched the best kicker.

## What changed
- `_live_kicker_candidates` picks from the players on the field: zerobacks first, then vipers, then slotbacks, then any skill player on the field. It is used for kick passes, snap kicks, the snap kick range check that gates kick play calls, and the end of game snap kick range check.
- Field goals and punts still use the whole roster, because they are set pieces where a specialist comes on. The kick decision in `select_kick_decision` still rates the best kicker on the roster; it decides between a field goal and a snap kick and was left alone.
- Switch: `live_kickers_on_field` in `V2_ENGINE_CONFIG`, on by default. It only acts when shift rotation is on.
- README, Kicking: one paragraph saying who kicks in live play.

## Numbers
149 games, the same random matchups and seeds both ways, per team per game.

| | Points | TDs | Snap kicks | Kick passes | Field goals | Median margin | Kicker on the field |
|---|---|---|---|---|---|---|---|
| Before | 44.1 | 3.13 | 0.87 of 2.37 (36%) | 14.5 of 23.9 (60%) | 1.86 of 2.46 | 20.5 | 78% |
| After | 44.0 | 3.10 | 0.95 of 2.43 (39%) | 14.3 of 24.1 (60%) | 1.82 of 2.40 | 20.5 | 100% |

Scoring barely moves. Every live play kick now comes from someone on the field.

## Checked
- New test `tests/test_live_kickers_on_field.py`, plus `test_kick_accuracy.py` and `test_snap_participation.py`. The full suite was not run.
