# AAR: second half restart, coin toss and Delta Yards bookkeeping

November 28, 2026

## What was asked

Kimi's Delta Yards docs patch documented the engine as it ran: no restart at the start of
the second half, with game state carrying across halftime. That contradicted the rulebook,
which says the second half starts at the receiving team's own 20. Ron's call: it's a bug,
so fix the engine, not the rulebook. The patch's other corrections (safety, pindown, bell,
overtime and half point margins) went in as written.

## What was wrong

* **No second half restart.** At the start of the third quarter the engine reset timeouts,
  energy and coaching adjustments, but it never reset possession. A drive in progress at
  halftime just kept going, and a Delta restart calculated after a score on the last play
  of the half carried into the third quarter.
* **No coin toss.** The rulebook has a toss, but the away team always received first, and
  the home team always attacked the north end in the first quarter.
* **Bonus possessions carried the wrong team's Delta cost.** When a bonus possession came
  due right after a score, it replaced the restart the other team was owed. The bonus drive
  inherited that restart's Delta cost, which charged yards to the wrong team in the box
  score's Delta Yards and Adjusted Yards. In 60 games, 136 of 158 bonus drives carried a
  cost they never played.
* **The engine's raw Delta Yards counters did not match the drives.** The box score sums
  the drive log, so it was only wrong by the bonus problem above. But the engine's own
  counters (`home_delta_yards`, `delta_drives`, and kill rate, which is built on them)
  disagreed with the drive log in 1,058 of 1,200 team games on main.

## What changed

All in `engine/game_engine.py`.

* `_coin_toss()` runs before the opening possession, on its own seeded stream
  (`coin-toss:{seed}`) so it does not move any other roll. The visitors call it, the winner
  defers and receives the second half, and the loser receives first. The loser picks the
  end that puts the first quarter wind at her back; with no wind, the home team attacks
  north in the first quarter, as before. The result goes in the game summary as
  `coin_toss`.
* `_attack_sign()` reads the end the toss set instead of assuming home attacks north.
* `_second_half_restart()` runs at the start of the third quarter. The toss winner gets the
  ball at her own 20, first and 20, with drive origin `second_half` and no Delta cost.
* `_discard_pending_restart()` drops a Delta restart that was calculated but never snapped.
  It takes the yards back off the receiving team's counters and zeroes the cost. The second
  half restart and the bonus possession both call it. A `_restart_pending` flag, set by
  `kickoff()` and cleared when a drive snaps, tracks whether a restart is still owed. The
  drive origin alone missed restarts after blocked kick returns, which overwrite it.
* Overtime is unchanged: the visitors start the first period, as RULES.md says.

Docs: Kimi's patch applied (README.md, RULES.md, docs/README.md, new docs/DELTA_YARDS.md),
then its halftime sections rewritten to match the fixed engine. The coin toss and end
choice are described in RULES.md and README.md, and the rules history gets a v2.2.2 entry.

## Checks

The full test suite was run afterward, file by file, on this change and on main: 456 tests
in 64 files pass on both, with no failures. These scripted checks were also run:

| Check | Games | Result |
|---|---:|---:|
| Opening drive by the toss loser, from her own 20 | 600 | 600 |
| First third quarter drive by the toss winner, from her own 20, origin `second_half` | 600 | 600 |
| Toss loser receives first, home vs. away | 600 | 280 home, 320 away |
| Raw Delta counters match the drive log (one unplayed restart after a final score allowed) | 1,200 team games | 1,200 (main: 142) |
| Bonus drives carrying a Delta cost | 60 | 0 (main: 136 of 158) |
| Toss loser has the wind in quarters 1 and 3 and faces it in 2 and 4 (forced wind, both directions) | 80 tosses | 80 |

The stock team files have no wind, so the end choice only shows up in the forced wind check.

## Effect on the game

Five batches of 120 games, same matchups and seeds, main against this change:

| Per game | Main | This change |
|---|---:|---:|
| Points | 89.8 | 86.7 |
| Average margin | 20.4 | 22.3 |
| Home win % | 49.7 | 49.8 |

Points drop by about three a game. That's mostly the drive cut off at halftime: before,
the team with the ball at the end of the half kept it, at the same spot, to start the
third quarter. Margins grow by about two. The old carryover was also a second chance for a
trailing team that scored late to receive a Delta bonus spot, and that's gone too. Home
results don't move.

## Open

* The toss winner always defers. The rule allows receive or kick as well; no coach chooses
  differently yet.
