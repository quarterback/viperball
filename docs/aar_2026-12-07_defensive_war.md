# After action record: defensive WAR from yards saved

Date: 2026-12-07

## What was asked

Ron asked whether defensive WAR could learn from other sports, soccer's work rate or another rating, and then whether to build both an Outs Above Average style measure and a defensive WAR. They are one thing in two steps, as in baseball: the engine measures plays made beyond an average defender, and WAR turns those yards into wins. The team split method (Win Shares) was not built, since saves keep box scores only for the season in progress.

## What the data said first

On 160 simulated team seasons:
- Points allowed vary nearly as much as points scored (standard deviation 4.9 against 5.7 a game), so defense is 42 percent of the variance. Before this, defenders had almost no WAR.
- Teams that tackle more allow more points (correlation +0.74). A bad defense is on the field longer.
- Stops, sacks, tackles for loss and interceptions explain 42 percent of points allowed between teams. The rest never reaches the box score.
- The play by play does not record which defenders were on the field.

## What changed

`engine/defense_credit.py` (new) holds each position's average ratings among players who played defense, weighted by defensive snaps, and `average_twin`, a copy of a player with those ratings and everything else hers (energy, role).

`engine/game_engine.py` credits `game_def_yards_saved` at every contest a defender's ratings decide:

| Contest | Counterfactual | Credit |
|---|---|---|
| Run contest | The run is resolved again from the same random state with her average twin | Yards the twin would have allowed, less yards she allowed |
| Tackle after contact (trick plays, laterals, kick pass catches) | Same draw, twin's tackling | Yards taken off, against the twin's |
| Kick pass coverage | Same roll, completion chance with the twin | 12.5 yards for a completion she stopped that the twin would have allowed, or the reverse |
| Interception | Same roll, chance with the twin | 62 yards (two drives of points) for a pick the twin would not have made, or the reverse |
| Pass rush | Same roll, each rusher swapped for her twin in turn | 13 yards (a 5.5 yard sack plus the 7.5 yard average kick pass it took away) for a sack the twin would not have got, or the reverse |

The counterfactual run puts back the random state and the defense's read counts and film study, which the run contest writes to. Twenty seeded games play out identically with and without the measurement, and against an identical twin every defender saves zero.

`engine/viperball_metrics.py` `apply_war` sets oWAR (the ball-in-hand WAR from the rebalance), dWAR and WAR (their sum). Yards saved are measured against the league's yards saved per snap at the position, so they sum to zero: the ball finds good defenders, since the engine picks better run stoppers to make tackles, and without this the league total ran 286 yards a team above zero. Each defensive snap carries an equal replacement credit sized so defense holds 42 percent of the league's wins above replacement.

`stats_site/router.py` adds up yards saved and defensive snaps and calls `apply_war`. The players page shows SAVED in the defense table and WAR, oWAR and dWAR in the impact table; the analytics portal lists oWAR, dWAR and yards saved; the digest includes Wide Monitors in its best WAR by position. ANALYTICS.md describes the method.

## Results on 960 games

- Yards saved per 100 defensive snaps track defensive ratings: correlation 0.80 to 0.89 for defensive linemen, Keepers, Rovers and Wide Monitors, and 0.52 to 0.60 for two way backs. Tackles per snap track them at 0.73 and stops at 0.56.
- Team dWAR correlates -0.53 with points allowed. Team total WAR correlates 0.69 with wins (0.60 with oWAR alone), at 0.99 wins per WAR.
- An average team's players add up to 1.62 oWAR and 1.17 dWAR.

| Position | Best dWAR | Top 10 average dWAR | Best yards saved |
|---|---|---|---|
| Wide Monitor | 0.96 | 0.68 | 424 |
| Keeper | 0.90 | 0.55 | 381 |
| Defensive Line | 0.88 | 0.74 | 379 |
| Rover | 0.56 | 0.51 | 223 |
| Wingback | 0.49 | 0.28 | 215 |

The best Zeroback (3.6) and the best runners (1.3 to 1.9 total) still lead total WAR. Defense is 42 percent of the wins, but it is spread across more players on the field.

## Not covered

Blocking is still outside WAR, so Concierges and linemen on offense earn nothing for it. Option read defenders and special teams coverage are not measured yet. Games played before this change have no yards saved, so a season in progress shows dWAR from replacement credit alone for those weeks.

## Tests

New `tests/test_defensive_war.py` (4 tests): measuring never changes the game, the twin changes skill only, yards saved sum to zero at each position and defense holds its share, and old lines still get WAR. The box score, front rating, series, Delta, 7th down flag, digest and frozen app tests pass.
