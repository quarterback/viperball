# AAR: Lateral chains on the rugby passing model

December 6, 2026

## What was asked

The owner read the 2026 CVL season digest and asked for lateral chains to play more like rugby union or league. The digest showed 3.39 chains and 0.91 lateral interceptions per team game, and only 61 lateral touchdowns all season.

## What was wrong

A chain lost the ball about one try in four, which no rugby side would accept and no coach should call:

* Every lateral in a chain carried a 5% intercept chance (clamped between 2.5% and 10%), so a 3 or 4 pass chain was picked off 15% to 20% of the time.
* On top of that, the chain had a flat fumble chance of 12% plus 5% for each lateral past two, clamped between 5% and 40%, before any player ratings applied.
* Laterals after a kick pass catch used the same 5% intercept rate on each pass.
* Chains that kept the ball averaged under 4 yards, and the 90th percentile gain was 6. In 150 games, 620 chains produced no touchdowns.

Rugby works the other way round. Test teams make well over a hundred passes a match and lose a handful of them to handling errors. An NRL side completes about three sets in four.

## What changed

All in `engine/game_engine.py`, with the constants at the top of the file (`LATERAL_*`).

1. **Handling errors on each exchange.** `_lateral_exchange_risk` gives each pass a 2.2% base risk, moved by the passer's lateral skill and the catcher's hands. The chain's risk compounds over its exchanges. Weather and fatigue (`_lateral_fatigue_mult`, rising below 80 stamina) apply after that, then the existing style, Cape Cod and designed chain modifiers. The chain total is clamped between 1% and 22%. The catcher on the exchange that failed is charged with the fumble, weighted toward the riskier exchanges. The flat 12% base and the clinic compound formula are no longer used for chains.
2. **Rare intercepts that grow along the chain.** The intercept base is 0.6% per pass, with the same awareness, passer skill, pursuit, signature and trap modifiers. `_lateral_pass_read` adds 35% for each later pass in the chain and scales with the defense's pressure factor, so a rush defense jumps more passes than a drift defense. Caps are 3.5%, or 6% against the chaos lateral trap. The same rates apply to laterals after a kick pass catch, and those exchanges now use the same handling risk too.
3. **Line breaks.** `_lateral_break_chance` gives a chain that keeps the ball and is not squeezed against the sideline a base 7% chance to beat the last defender, more with each pass past two, a quicker final carrier and more room on the wide side, less against good pursuit. A break gains about 15 yards before the breakaway check, and the late down clamp does not cut it short. Play by play tags it "line break" and the play's width record carries `line_break`.
4. **Edge room.** `_lateral_edge_room` gives a surviving chain up to 15% more yards against a rush defense and up to 10% fewer against a drift defense.

## Results

150 games, the same matchups and seeds before and after, measured from the play by play with a probe script outside the repo.

| | Before | After |
|---|---|---|
| Chains per team game | 4.13 | 3.99 |
| Chains intercepted | 18.3% | 3.1% |
| Chains fumbled to the defense | 6.9% | 4.5% |
| First downs on a chain | 1.9% | 4.2% |
| Touchdowns on a chain | 0 | 3 |
| Yards per chain, turnovers counted as 0 | 2.2 | 3.65 |
| Yards per carry on runs, same games | 3.66 | 3.75 |
| Laterals intercepted after a kick pass catch, with marks | 216 | 31 |
| Points per game | 64.8 | 66.2 |

In a separate 60 game run, 6.5% of chains broke the line, averaging 16.5 yards, and breaks supplied 28% of chain yards.

Interception marks fall with the lateral intercepts, because most marks came from them.

## Tests

Ran only the tests that touch laterals (Cape Cod, clinic playbook, cross code, discounts and marks, field width, box score credit, engine tuning batch, play text): 75 passed. `test_stats_site_shows_field_width` fails here before and after the change because the sandbox has no FastAPI installed.

`test_games_reconcile_and_marks_never_earn_a_bonus` needed at least one interception mark in six games. With rare lateral intercepts none turned up, so the test now builds 24 matchups and plays past six games until a mark appears. The first eight matchups are the same as before.

## Not done

* The README (The Lateral Game) is updated. The old 12% and 3% figures in `docs/VIPERBALL_PLAYBOOK_DEVELOPMENT_BASELINE.md` now point here.
* Play calling does not look at chain results, so lateral teams still call chains about as often as before. They now come out of them with the ball far more often, and Chain Gang and Lateral Spread teams should play better for it.
* The rates were set from 150 games. A full season export will show whether lateral teams now win too much.
