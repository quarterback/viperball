# AAR: the tape moves, and shows faces

## What was asked
Ron wants to watch any game afterwards as tape, with players and coaches shown as faces and with movement. He does not want in game adjustments or play calling yet.

## What changed
- **Movement.** Each play on the Field tab now animates from the snap to the result in about a second (faster at 2x and 4x). The ball follows its recorded path: the kick arc, then the run after the catch, or the carrier's run. The ball carrier or target runs to the end spot, the offense drifts upfield and the defense closes on the ball. Labels appear when the play settles. Anyone who has reduced motion turned on sees the finished frame with no animation.
- **Players are sprites.** Each player on the field is drawn with their own pixel sprite from the face pool, on a base in their team's color, facing the way they are playing. A player without a sprite still gets the numbered circle.
- **Faces with the call.** Above each play, the faces of the players named in it appear with their names. On a scoring play, the scoring team's head coach appears too.
- **Data.** `game_tape.build` takes `faces` and `coaches`. The router fills them from the season's face map and coaching staffs. The page only carries faces for players who took a snap or are named in a play.

## Found on the way
For all 59 Indiana kick passes in a test game (Indiana vs Alabama, seed 7), the kicker was not in the snap lineup. The engine picks kick passers and snap kickers from the whole roster, not from the players on the field. That is an engine fix, so it goes in its own pull request with before and after numbers.

## Checked
- `tests/test_game_tape_faces.py` is new. It and `tests/test_game_day_pages.py` pass. The full suite was not run.
- The tape script was run against a real game's tape data in Node: 22 sprites on a full lineup, the animation finished, and the faces row showed the receiver and the head coach on a touchdown.
