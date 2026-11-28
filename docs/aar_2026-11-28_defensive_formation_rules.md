# AAR: defensive formation and the matching window (rulebook v2.2)

November 28, 2026

## What was asked

Ron asked what traditional and radical defensive formations would look like in Viperball
against football's nickel, dime, zone, 4 3 and 3 4, then asked what a coaching innovator
would see in the rules, then asked the rules bureau to codify defensive formation and
reporting. He then asked for the pull request to be opened and merged.

## How the session went

1. Read main through #419. Found that every defensive snap fields the same personnel (five
   linemen, four backs, two Keepers) and that the four alignments only move one player in or
   out of the box, so the game has schemes but no personnel packages.
2. Read the rules for undefined or lopsided rules. RULES.md named five defensive fouls
   (Illegal Defensive Formation, Disconcerting Signals, Offsides, Encroachment, Delay of Game
   by the defense) without defining any of them. The engine threw Illegal Defensive
   Formation and Disconcerting Signals as flat random flags. No rule said how long the
   defense gets to match after a Seagull report.
3. Drafted rulebook v2.2 in the project (`claude/rules_v2.2_draft_defensive_formation_and_reporting.md`).
   The kick formation limits follow the NFL's defensive formation rule for punts and field
   goals (no more than six on the line on either side of the snapper, nobody within a yard of
   the line over the snapper) and college football's scrimmage kick formation rule.
4. Built it (this record).
5. Follow up rulings on the window's clock, Disconcerting Signals, Delay of Game (Defense)
   and the Keeper tradeoff: `aar_2026-11-28_window_clock_and_defensive_fouls.md` (v2.2.1).

## What changed

### Rules

* RULES.md v2.2: section 11 (the position table is the base defense; any 11 in any mix is
  legal), section 12 (new The defense and Kick formation subsections), section 13 (midfield
  lines are team practice; matching window after a Seagull report), section 16 (Umpire
  duties), section 19 (base defense, kick formation, matching window, neutral zone) and
  section 20 (version history). Penalty table regenerated.
* README: base defense note under Defensive Positions, The Defense and Kick Formation under
  Formations and Motion, the matching window under Seagull, Umpire duties, and Illegal
  Defensive Formation in the penalty table.

### Engine

1. **Illegal Defensive Formation** left the before the snap catalog and joined the kick
   catalog with `kick_formation_only`. It is called only on punts and field goals, at 0.006
   per kick. It was 0.002 on every snap.
2. **Illegal Contact Against Snapper** moved from the run catalog to the kick catalog with
   `kick_formation_only`, at 0.004 per kick. It was 0.001 on every run.
3. `_check_penalties` drops `kick_formation_only` fouls on a snap kick (`drop_kick`), since a
   snap kick from open play has no kick formation.
4. `presnap_foul_scale`: Illegal Snap is twice as likely on a snap with a jersey report, for
   an offense snapping into the matching window.
5. `scripts/build_rules_penalty_table.py` notes `kick_formation_only` fouls as "Punts and
   field goals only".

## Effect

Over 40 games (seeds 900 to 939), Illegal Defensive Formation was called once, on a field
goal, and never on a run, kick pass, lateral or snap kick. Before, it fired at random on any
snap, about one every three games. Illegal Snap was called 6 times. No scoring change is
expected; these are rare fouls.

## Checks

`tests/test_rules_doc.py`, `tests/test_formations_motion_seagull.py` and
`tests/test_officiating.py` pass. The full suite was not run, at Ron's request.

## Left for later

1. The rules allow any 11, but the engine still fields the base defense on every snap.
   Personnel packages (four, three and six linemen; one and three Keepers) need the
   coordinator to choose personnel at a dead ball, the one at a time lineman rotation and
   line changes to stay legal, and the personnel to appear in the look the offense reads.
   `field_width._box_size` already follows the number of linemen.
2. The engine does not model the matching window as time. A jersey report only makes
   Illegal Snap likelier.
3. Disconcerting Signals, Offsides and Encroachment are still flat random flags. They now
   have definitions to model against.
4. The Fulcrum defense is still not built.
