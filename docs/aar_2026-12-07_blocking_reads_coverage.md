# After action record: blocking, option read defenders and return coverage in WAR

Date: 2026-12-07

## What was asked

Ron asked to add blocking, option read defenders and special teams coverage to WAR, the three gaps left after defensive WAR. He does not need games played before the change covered.

## What changed

The same counterfactual as defensive WAR: at each contest a player's ratings decide, the engine works out with the same roll what an average player at her position would have done, and credits the difference. Blockers are measured against `OFFENSE_AVERAGES` (ratings weighted by offensive snaps), defenders against the defensive averages.

| Contest | Who is measured | Value of a changed outcome |
|---|---|---|
| Run front (backfield stop contest) | Every lineman, Rover and the tackler on defense; every lineman, Concierge and Upback blocking | The run's yards plus a 1.5 yard loss |
| Pass protection | Each blocker facing a rusher | 13 yards (sack plus the kick pass it took away) |
| Kick protection on punts and drop kicks | The center, the Upback and every rusher | 62 yards, a turnover |
| Option read | The read defender | 0.84 yards, what a right read gains over a wrong one (3.60 against 2.76 a carry in 60 games) |
| Return coverage | The cover player who meets a punt or missed kick returner | The yards she takes off or gives up |

Return coverage is a change to play, not only to measurement. Before it, return length did not depend on who covered, so there was nothing to measure. Now each point of coverage skill (tackling, speed and awareness) above the average at the position takes 1.2 percent off the return, up to 35 percent either way, and an average player changes nothing. Coverage players who reach the ball are better than average, so punt returns run 9.8 yards instead of 10.2 (300 paired games); scoring is unchanged (32.3 against 32.4 a team). Missed kick returns now credit a coverage tackle too.

Blocking goes into oWAR as block yards above the position average, with a replacement credit per offensive snap for linemen and Concierges equal to the per snap defensive one. `bwar` shows the blocking part.

Measurement still never changes a game: with return coverage held level, the same seeded game plays out identically against an identical twin, and every player then saves and wins zero.

Pages: BLK YDS and BWAR lead the players page line table, the analytics portal lists block yards, and the digest no longer leaves Concierges out of best WAR by position.

## Results on 960 games

Per game, both teams together, the yards that moved:

| Source | Yards a game |
|---|---|
| Kick pass coverage, interceptions and the rush (defense) | 77 |
| Run contests and the run front (defense) | 52 |
| Pass protection (blocking) | 29 |
| Run front (blocking) | 13 |
| Return coverage | 3.4 |
| Tackles after contact | 2.8 |
| Kick protection (both sides) | 2.4 |
| Option reads | 0.9 |

- Block yards per 100 snaps track blocking ratings: 0.80 for Concierges, 0.65 for linemen, 0.54 for Upbacks.
- Best blocking WAR: lineman 0.88, Concierge 0.77, Upback 0.29.
- Team total WAR correlates 0.74 with wins (0.69 before blocking), at 1.06 wins per WAR. An average team's players add up to 2.15 oWAR (with blocking) and 1.16 dWAR.

The option read barely moves: the read defender's awareness shifts the chance of a right read by one point for every 1.2 rating points, and a wrong read costs the offense under a yard. That is the engine as built, not the measure.

## Tests

`tests/test_defensive_war.py` now has 6 tests, adding return coverage and blocking WAR, and its game test checks block yards. Box score, front rating, series, Delta, flags, digest, option read, punting, defensive losses, field width, kicking, 13 a side, snap participation, personnel and cross code tests pass.
