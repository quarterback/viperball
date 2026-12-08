# After action record: kickoff punt election, full-game test

Date: 2026-12-07

## What was asked

Ron proposed that a team due a Delta restart could elect instead to receive a punt from the scoring team, with a punt out of bounds an infraction worth 12 yards. Another agent ran a restart-level study ([kickoff_punt_election_report.md](kickoff_punt_election_report.md)); this run tested the rule in full games.

## What changed

The rule is in the engine behind an off switch, `kickoff_punt_election` (default False). No game plays differently unless it is turned on.

- `kickoff_punt_spot`: the kicking team's own yard line (default 20).
- `kickoff_punt_oob_penalty`: 12. The receiving team starts at its Delta spot plus 12, capped at the Delta ceiling.
- `kickoff_punt_who`: "either", "trailing" or "trailing_or_tied" (the proposed rule).
- Any Delta restart can be elected (after a score or an interception mark), never the opening possession, the second half or overtime.
- The receiving team elects when the punt is worth at least 2 yards more than its Delta spot. The value counts muffs and return discounts: from the own 20, returns average the own 33 but the punt is worth the own 30.7; from the 25, 28.9 and 27.1; from the 30, 25.9 and 23.3 (750 forced kickoff punts).
- The kicking team takes the infraction when Delta plus 12 is worth less to the receiver than the punt, and otherwise punts in play: the engine's normal punt, with no rush, block, bad snap or fake. A return for a discount restarts play for the team scored on.
- A kick can go out of bounds by accident (`kickoff_punt_oob_accident`, 4.5 percent for an average punter in calm, dry weather, more with poor placement, wind over 8 mph and rain; it averaged 4.5 to 4.6 percent). An accident is the same 12 yard infraction. The punt is not a logged play: each restart's choice and result go in the game's `kickoff_punts` list.

## Results

400 games per version, same seeds and matchups.

| | Now | Punt from 20 | Punt from 30 | From 20, trailing team only |
|---|---|---|---|---|
| Points per team per game | 32.0 | 33.8 | 33.7 | 32.6 |
| Average winning margin | 14.5 | 15.8 | 15.6 | 15.2 |
| Games decided by 8 or fewer | 35% | 30% | 28% | 32% |
| Halftime leader loses | 21.7% | 20.1% | 19.0% | 17.3% |
| Leader after three quarters loses | 17.5% | 12.9% | 12.6% | 14.0% |
| Elections per game | none | 6.4 | 4.1 | 2.6 |
| Infractions taken per game | none | 3.0 | 1.9 | 0 |
| Kicked in play per game | none | 3.3 | 2.2 | 2.6 |
| Electors who were leading | none | 51% | 85% | 0% |

Electing teams started about 11 yards past their Delta spot. From the 20, kickoff punts were muffed and lost about once every eight games and returned for a discount about once every 13.

With 400 games, each comeback share is good to about 2 points either way. The fall in comebacks after three quarters is about twice that; the halftime figures and the trailing-only column could be noise. Points per drive on Delta restarts is not shown: drives are classed as power play or penalty kill by where they start, and electing moves leaders past their 20.

## Trailing or tied only

Ron asked about limiting the election to a team that trails or is tied. Same 400 games, punt from the own 20:

| | Now | Trailing only | Trailing or tied |
|---|---|---|---|
| Points per team per game | 32.0 | 32.6 | 32.8 |
| Games decided by 8 or fewer | 35% | 32% | 35% |
| Halftime leader loses | 21.7% | 17.3% | 19.1% |
| Leader after three quarters loses | 17.5% | 14.0% | 14.0% |
| Elections per game | none | 2.6 | 3.1 |
| Infractions taken per game | none | 0 | 0 |
| Yards past the Delta spot | none | 9.1 | 10.0 |
| Muffs lost per game | none | 0.09 | 0.13 |

The kicking team never takes the infraction: a team that trails or is tied starts at its own 20 or better, so its Delta spot plus 12 (the own 32 or better) is always worth more than the punt (the own 30.7). The penalty would have to be under about 11 yards, less the deficit, before kicking out became a choice. Comebacks did not rise.

## With accidental out of bounds

Ron pointed out that the first runs had no accidents: no shanked punts, no wind carrying a kick into touch, so the infraction could only come from a deliberate choice. Same 400 games:

| | Now | Trailing or tied, before | Trailing or tied, with accidents | Either team from the 30, before | Either team from the 30, with accidents |
|---|---|---|---|---|---|
| Points per team per game | 32.0 | 32.8 | 33.4 | 33.7 | 33.2 |
| Games decided by 8 or fewer | 35% | 35% | 38% | 28% | 33% |
| Halftime leader loses | 21.7% | 19.1% | 21.2% | 19.0% | 17.5% |
| Leader after three quarters loses | 17.5% | 14.0% | 16.2% | 12.6% | 13.6% |
| Elections per game | none | 3.1 | 3.1 | 4.1 | 4.0 |
| Deliberate infractions per game | none | 0 | 0 | 1.88 | 1.83 |
| Accidental infractions per game | none | 0 | 0.15 | 0 | 0.10 |

With accidents, trailing or tied comes out level with the current game on comebacks and close games, within the 2 point noise of 400 games, at about 1.4 more points a team. Either team from the 30 still loses comebacks.

## The other agent's proposal, in full games

Another agent proposed the rule in full ([kickoff_punt_elect_five_version_report.md](kickoff_punt_elect_five_version_report.md)). Ron's ruling: a team may elect whenever it is receiving and is tied or trailing, with no limit by half or number. Added for this run: the return runs the clock from the receiving team's first touch (3 seconds plus a second for every 7 yards returned; a pindown nobody touches runs none), a value for the own 15 (worth the own 35.5; returns average the own 37.7), and a late game decision. In the last five minutes the receiving team compares its chance to win at the Delta spot, after the infraction and with the punt in play, using the head coach's win chance model with the spread of returns, discounts and lost muffs, so a team that needs a big play can trust its return unit. The kicking team answers the same way.

400 games per version, same seeds and matchups:

| | Now | A: own 20, trailing | B: own 20, tied or trailing | C: own 15, tied or trailing |
|---|---|---|---|---|
| Points per team per game | 32.0 | 33.3 | 33.2 | 32.9 |
| Average margin | 14.5 | 14.2 | 14.2 | 15.4 |
| Games decided by 8 or fewer | 35% | 36% | 37% | 33% |
| Halftime leader loses | 21.7% | 22.4% | 22.1% | 17.9% |
| Leader after three quarters loses | 17.5% | 18.0% | 18.9% | 11.8% |
| Elects per game | none | 2.56 | 3.02 | 4.42 |
| Live kicks per game | none | 2.46 | 2.90 | 2.85 |
| Infractions per game, deliberate | none | 0 | 0 | 1.43 |
| Infractions per game, accidental | none | 0.10 | 0.12 | 0.15 |
| Yards past the Delta spot | none | +9.4 | +10.0 | +10.0 |
| Return discounts per game | none | 0.095 | 0.098 | 0.075 |
| Muffs lost per game | none | 0.045 | 0.075 | 0.107 |
| Elects decided on win chance, per game | none | 0.31 | 0.31 | 0.35 |

Share of eligible restarts elected:

| | Tied | Down 0.5 to 5 | Down 5.5 to 9 | Down 9.5 to 15 | Down 15.5 or more |
|---|---|---|---|---|---|
| B: own 20 | 97% | 99% | 55% | 0% | 0% |
| C: own 15 | 100% | 100% | 100% | 67% | 0% |

B holds the current game's balance (every comeback and close game figure within the 2 point noise of 400 games) and gives about three live kicks a game. C gives more elects but in full games the leader after three quarters lost 11.8 percent, 2.5 times the noise below the current game, and its kicking team concedes the infraction on purpose 1.4 times a game. Elects are close to all or nothing by deficit because coaches decide on value alone outside the last five minutes; coach traits could spread them.

## Next

No rule is adopted, and the README is unchanged. Turning the switch into a league setting waits on Ron's call.

## Tests

New `tests/test_kickoff_punt_election.py` (2 tests): off by default, and with it on, restarts record a choice and every election ends with the infraction or a punt.
