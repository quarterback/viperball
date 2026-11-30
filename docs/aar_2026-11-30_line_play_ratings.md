# Line play ratings, sacks and stops that come from the players

30 November 2026. The owner said tackles for loss and sacks on kick passers barely happen, and players have no skill for them. Player ratings had no pass rush, run stop or blocking rating, so the sack contest and the run backfield stop blended power, speed and tackling and could not tell a great rusher from a strong, fast athlete. This builds on the pressure work earlier today (aar_2026-11-30_defensive_pressure_and_run_stops.md).

## Ratings

`engine/front_ratings.py` adds five ratings on the current scale (a typical player about 35, stars 60 and up). Pass rush is split in two, as Front Office Football does, so there are technique rushers and power rushers:

* `pass_rush_technique`, `pass_rush_strength`, `run_stop`, `pass_block`, `run_block`. Tackling still finishes plays and awareness still reads them.
* Any player without them (old saves, team JSON files, recruits, high school players, generated players) gets them derived once: a blend of her power, speed, agility, tackling and awareness, a position offset (defensive linemen strong at rush and run stop, offensive linemen at blocking, backs modest blocking, Keepers some run stop, Zerobacks low rush), an archetype lean, a personal technique roll (sd 8) and, for linemen, leans between rusher and run stuffer, technique and power, pass protector and road grader. Seeded by name with its own generator, so it is the same every time and never moves the game's dice. In a generated league defensive linemen average 44 technique, 40 strength, 45 run stop (sd about 21), offensive linemen 44 in both blocks.
* `Player.__post_init__`, `PlayerCard.__post_init__` and the engine at kickoff fill missing values, so pickled saves and team files load unchanged. Cards save and load them; every card and player conversion copies them; dynasty development copies them back.
* Development: they grow each offseason with the power gain range, full rate for the player's own position's skills, half otherwise, kept out of the breakout total.
* Archetypes: Edge Rusher (technique), Power Rusher, Run Stuffer, Two Way Lineman; Pass Protector, Road Grader, Balanced Lineman. Linemen used to have none.
* Overall: one shared position overall (`player_card.position_overall`) for cards, recruits and high school players. Defensive line adds technique 1.4, strength 1.4, run stop 2.4 (power and tackling cut from 1.5 to 1.0); offensive line pass block 2.6 and run block 2.6 (tackling 1.6 to 0.6, power 1.6 to 1.1); small weights for Keepers and backs. The engine's generic `Player.overall` (fatigue tiers, prestige) is unchanged.

## Contests

* Sack: rushers are ranked by 75 percent pass rush composite (the better rush style weighted 70 percent, plus power or quickness) and 25 percent the school's personnel blend. Rush skill is 60 percent the best rusher and 40 percent the group; protection is the pass block composite. Base chance 0.12 times (rush over protection over a par of 1.15) squared to the power 2.6. `sack_rate_scale` 0.75 to 1.1. Per snap caps were raised from 0.23/0.25 to 0.25/0.27.
* Run: the backfield stop sets the run stop composite of the best five defensive linemen (60 percent) and the man at the ball (40) against the run block composite of the best five blockers (60) and the runner (40), with the read and scheme fit as before. Edge weight 0.18 to 0.50, base 0.075 to 0.110. Better run stoppers also make more of the run tackles.
* New counter `run_stuffs` (runs stopped for no gain or a loss) in the player box line.

## Standouts on the site

* Game page recap: "Pass defense and pressure", with the Defensive player of the game and a table of sacks, pressures (sacks plus hurries), hurries, passes defended, interceptions, tackles for loss, stuffs and tackles per defender (`stats_site/game_tape.py _defense`).
* Week scores page: a "Defensive standouts" note, for example "Sutton Petersen had 4 sacks, 4 tackles for loss and 3 hurries for Purdue against Alabama."
* Players page, Defense: season disruption score (DIS, the default sort), pressures and stuffs.
* Team page: "The lines" with pass rush, run stop, pass block and run block grades, letter, league rank and the player who leads each.
* Player page: line play ratings with the rusher's style, and blocking ratings for blockers and backs, shown on the same bars as every other rating.
* Play text names the defender on runs stopped for no gain or a loss ("Thompson drops her for a loss of four yards"; headline "Power stuffed by Thompson" at three yards or more). Sack text no longer switches to the tag form for the same defender, and a sack on 6th down reads as a turnover on downs.

Disruption score: sack 3, tackle for loss 2, stop for no gain 1, hurry 0.75, interception 4, fumble recovery 2, pass defended 1.5, tackle 0.25.

## Numbers

`PYTHONHASHSEED=0 python scripts/pressure_report.py --seasons 2`, 2,460 games each, same seeds; before on an untouched copy. The report now also splits defenses by front grade quartile.

| Per team per game | Before | After |
|---|---|---|
| Points | 38.90 | 36.82 |
| Yards per play | 4.72 | 4.44 |
| Sacks | 2.38 | 3.74 |
| Sack rate per kick pass | 9.8% | 15.5% |
| Hurry rate | 22.3% | 19.4% |
| Completion (sacks left out) | 55.9% | 56.0% |
| Run stuffs | 22.3% | 24.7% |
| Run tackles for loss | 4.62 | 5.11 |
| Tackles for loss with sacks | 8.24 | 10.10 |
| Yards per carry | 4.30 | 4.23 |
| Median margin | 18.5 | 19.5 |
| Decided by 30 or more | 21.1% | 21.9% |

By the defense's own front grade (102 team seasons a quartile):

| | Sacks a game, before | after | Stuff %, before | after |
|---|---|---|---|---|
| Pass rush bottom 25% | 1.87 | 2.56 | 20.3 | 21.4 |
| Pass rush top 25% | 2.73 | 4.65 | 23.7 | 27.6 |
| Run stop bottom 25% | 1.87 | 2.62 | 20.4 | 21.1 |
| Run stop top 25% | 2.83 | 4.64 | 24.1 | 27.9 |

Top front teams went from 1.5 times the sacks of the bottom to 1.8 times, and the stuff gap from 3.4 points to 6.5. Points fell 5.3 percent, inside the 10 percent limit. The cap change after the run trims only extreme mismatches; the two season numbers are from just before it.

## Checks

* The owner asked partway through not to run tests. Before that: the defensive, pressure, rating scale and play text tests passed, a new `tests/test_front_ratings.py` (5 tests) passed, and a first full suite run stopped on `tests/test_college_feeder_identity.py` (card, recruit and high school overall disagreed), which the shared position overall fixes (that file then passed). The full suite was not rerun.
* Direct checks: modules import, games sim, and the game, week, players, team and player pages render on the dev server at 1440 and 390 wide with no sideways scroll.

## Left for later

* Single games can be extreme: the after run's best game had one rusher with 15 sacks against a very weak line. The lowered caps trim this; a per rusher limit or a credit spread across rushers would trim more.
* Recruits do not carry the ratings as their own scouted fields; they are derived when needed and on signing.
* Pro, WVL and international players get derived ratings but no line ratings on their own pages.
