# AAR: matching window clock, Disconcerting Signals, defensive delay and Keepers (rulebook v2.2.1)

November 28, 2026

## What was asked

Ron followed up on rulebook v2.2 (`aar_2026-11-28_defensive_formation_rules.md`) with four
points:

1. Name the tradeoff the optional Keeper creates: Keepers field missed kicks, deep and
   pressured misses can be returned, so a front with no Keeper gives up the return to rush
   the kick and a three Keeper front is the prevent.
2. Say whether the five second matching window runs the game clock or is clock neutral.
3. Keep Disconcerting Signals narrow, to imitating the snap cadence only, because the
   defense may move freely.
4. Say what Delay of Game (Defense) is, since the offense's delay of game is driven by the
   play clock and the defense's was a flat random flag.

## How the session went

1. Read the running clock rules and the engine's between snaps timing. The fastest setup the
   engine allows is 8 seconds on a quick pace call and 12 in the trailing hurry up, so a five
   second window can bind only on a fast snap.
2. Ruled on each point (below) and built it (this record).

## Rulings

1. **Clock.** The window is ordinary dead ball time. The play clock keeps running, and the
   game clock runs or stays stopped as it would have without the report. A clock neutral
   window would hand a trailing offense a free five second stop with every report, and it
   could chain them. With the clock running, the team that reports pays for it in seconds,
   and only when it is hurrying.
2. **Disconcerting Signals** is only calling signals that imitate the offense's snap count or
   cadence. Defensive movement is never that foul. The v2.2 text also covered sudden
   movement near the line; that clause is gone.
3. **Delay of Game (Defense)** is keeping the ball from being made ready for play: touching,
   moving or kicking the ball after the whistle, or staying on the pile to hold up the spot.
   A defense that is not set when the offense snaps commits no foul; it plays the snap as it
   stands, and a twelfth defender still on the field is Too Many Men on Field. This keeps the
   foul about the ball and leaves the window with no defensive penalty of its own.
4. **Keepers.** The rules now say Keepers are optional and name the cost: the return of a
   missed snap kick that carries deep or is hurried by the rush.

## What changed

* RULES.md v2.2.1: section 12 (The defense: Disconcerting Signals narrowed, Delay of Game
  (Defense) defined, Keeper tradeoff), section 13 (the window is ordinary dead ball time) and
  section 20 (version history).
* README: The Defense and the Seagull matching window paragraph match.
* Engine: on a snap with a Seagull jersey report, the setup before the snap is at least 10 to
  13 seconds (the fastest setup plus the window). On a running game clock that time comes off
  the game clock, as the ruling says. Snaps without a report are unchanged.
* Delay of Game (Defense) and Disconcerting Signals stay flat random flags in the engine.
  Both are now defined as dead ball conduct the engine does not model, so a small flat rate
  is the honest stand in.

## Checks

`tests/test_rules_doc.py`, `tests/test_formations_motion_seagull.py` and
`tests/test_officiating.py` pass. The full suite was not run, at Ron's request.

## Left for later

1. The Keeper tradeoff only shows up once the engine can field a front with no Keeper or
   three. When personnel packages are built, missed kick returns must come from whoever is
   deep. A front with no Keeper should field fewer deep misses and return them from shallower
   spots, so the cost appears without a new rule.
2. The rest of the v2.2 list stands: personnel packages and the Fulcrum.
