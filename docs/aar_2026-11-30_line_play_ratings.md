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

* Sack: rushers are ranked by 75 percent pass rush composite (the better rush style weighted 70 percent, plus power or quickness) and 25 percent the school's personnel blend. Rush skill is 60 percent the best rusher and 40 percent the group; protection is the pass block composite. Base chance 0.12 times (rush over protection over a par of 1.15) raised to the power 2.6. `sack_rate_scale` went from 0.75 to 1.1. The per snap caps were 0.23 and 0.25 before this work, 0.30 and 0.32 during the measurement run below, and were lowered to 0.25 and 0.27 after it (commit 9cba351); the code now has 0.25 and 0.27. The full formulas are under "The mechanics in numbers" below.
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

## The mechanics in numbers

Added in the evening audit of 30 November, read from the code as it stands. The consolidated record is [mechanics_record_2026-11-30.md](mechanics_record_2026-11-30.md).

### Deriving the five ratings (`derive_front_ratings` in `engine/front_ratings.py`)

For a player with no stored value, each rating is `base + position offset + archetype lean + technique + noise`, plus the lineman leans, rounded and held to 10 to 96.

| Rating | Base blend |
|---|---|
| `pass_rush_technique` | 0.45 speed + 0.35 agility + 0.20 awareness |
| `pass_rush_strength` | 0.70 power + 0.30 tackling |
| `run_stop` | 0.40 power + 0.35 tackling + 0.25 awareness |
| `pass_block` | 0.50 power + 0.30 awareness + 0.20 agility |
| `run_block` | 0.60 power + 0.25 agility + 0.15 awareness |

Position offsets (`_POSITION_OFFSETS`), in the order rush technique, rush strength, run stop, pass block, run block:

| Position | Offsets |
|---|---|
| Defensive Line | `+12`, 0, `+7`, `-16`, `-16` |
| Offensive Line | `-16`, `-16`, `-12`, `+7`, `+7` |
| Keeper | `-14`, `-14`, `-3`, `-12`, `-12` |
| Zeroback | `-16`, `-16`, `-12`, `-8`, `-12` |
| Viper | `-9`, `-9`, `-8`, `-5`, `-6` |
| Wingback, Slotback | `-9`, `-9`, `-7`, `-5`, `-6` |
| Halfback | `-9`, `-9`, `-7`, `-3`, `-4` |
| Seagull | `-6`, `-6`, `-5`, `-4`, `-4` |

Archetype leans (`_ARCHETYPE_OFFSETS`): power viper run block `+6` and pass block `+4`; power flanker `+5` and `+4`; reliable flanker pass block `+3`; tackle keeper run stop `+5` and rush strength `+2`; return keeper run stop `-2` and rush technique `+2`.

The rolls all come from one generator seeded with `crc32("front:" + name)`, so the same player always gets the same numbers:

* `technique`, standard deviation 8, added to all five ratings. This is what makes some players standouts.
* `lean`, standard deviation 7. Defensive line: added to both rush ratings and taken off run stop (rusher or run stuffer). Offensive line: added to pass block and taken off run block (pass protector or road grader).
* `style`, standard deviation 7. Defensive line only: added to rush technique and taken off rush strength.
* A separate noise roll per rating, standard deviation 4.

Line archetypes are read from the result with a 6 point gap: a defensive lineman whose better rush rating is 6 or more above her run stop is an Edge Rusher (technique higher or equal) or Power Rusher, 6 or more below is a Run Stuffer, otherwise Two Way. An offensive lineman with pass block 6 or more above run block is a Pass Protector, 6 or more below a Road Grader, otherwise Balanced.

### Composites the contests use (`engine/front_ratings.py`)

* Pass rush: `tech = 0.60 * pass_rush_technique + 0.25 * speed + 0.15 * agility`; `strength = 0.60 * pass_rush_strength + 0.40 * power`; composite `= 0.70 * max(tech, strength) + 0.30 * min(tech, strength)`.
* Run stop: `0.55 * run_stop + 0.20 * power + 0.15 * tackling + 0.10 * awareness`.
* Pass block: `0.60 * pass_block + 0.25 * power + 0.15 * awareness`.
* Run block: `0.60 * run_block + 0.25 * power + 0.15 * agility`.

### The sack contest (`_plan_kick_pass_rush`, `compute_sack_probability` and the kick pass rush check in `engine/game_engine.py`)

1. Each defender's rush score is `(0.75 * pass rush composite + 0.25 * school personnel blend) * fatigue`. The best scores rush, after the rusher variety swap from the pressure work.
2. `rush_skill = 0.6 * best rusher's score + 0.4 * mean score of the rushers`. `block_skill` is the mean pass block composite (times fatigue) of the blockers.
3. `sack_base = 0.12 * (rush_skill / max(20, block_skill) / front_rush_par) ** front_rush_exponent * (rushers / base_count) ** 0.65 * (5 / blockers) ** 0.30`, with `front_rush_par` 1.15, `front_rush_exponent` 2.6 and `base_count` 2. Held to 0.02 to `0.25 + 0.025` per rusher past four.
4. Multiplied by the kick type (quick kick 0.60, territory 1.00, bomb 1.40, kick lateral 0.70), by the formation (`FORMATION_PROTECTION`: tight 0.85, split 1.00, spread 1.15, heavy 0.80) and by up to 1.045 for a defensive coordinator with instincts above 0.7. Held to 0.02 to `0.27 + 0.035` per rusher past four.
5. One roll decides the snap (`rush_finish_thresholds` in `engine/defensive_losses.py`): `pressure = min(0.75, 2.5 * sack_base)`, `sack = min(pressure, sack_base * sack_rate_scale)` with `sack_rate_scale` 1.1. Under `sack` is a sack, under `pressure` is a hurry (the completion chance is multiplied by 0.85), anything else is a clean kick.
6. Credit for the sack or hurry goes to one rusher drawn with weights of her rush score squared, from a stream of its own.

### The run stop contest (`_front_run_skills` in `engine/game_engine.py`, `penetration_probability` in `engine/defensive_losses.py`)

* Offense: `0.6 * mean run block composite of the best five offensive linemen + 0.4 * runner`, where the runner is `0.4 * speed + 0.3 * power + 0.3 * agility`.
* Defense: `0.6 * mean run stop composite of the best five defensive linemen + 0.4 * run stop composite of the player who meets the runner`.
* Every part is multiplied by the player's fatigue, then rescaled to the engine's contest scale and multiplied by the side's form.
* The chance is the formula in the pressure record with `front_run_base` 0.110 and `front_run_edge` 0.50 (they were 0.075 and 0.18): `p = 0.110 + 0.50 * edge - 0.15 * tactical_delta - 0.12 * lane_advantage + family_offset`, held to 0.015 to 0.25, plus 0.055 for a correct read and the school's run fit, held to 0.015 to 0.30.
* Who makes the tackle: each candidate's weight is multiplied by `max(0.4, run stop composite / 40)`.

### Overall and growth

* `player_card.position_overall`: the weighted mean of the eleven base ratings and the line ratings. Line weights (`_FRONT_WEIGHTS`): Defensive Line rush technique 1.4, rush strength 1.4, run stop 2.4; Offensive Line pass block 2.6, run block 2.6; Keeper run stop 0.5; Halfback pass block 0.3 and run block 0.3; Viper, Wingback and Slotback run block 0.2.
* Growth (`_develop_front_ratings` in `engine/development.py`): each offseason each line rating gains a draw between the low end of the player's power gain range and the power ceiling (the full ceiling for her own position's ratings, half for the others), capped at 96. Staff teaching can add more: rush strength sits in the strength and conditioning category, rush technique and run stop in tackling and defense, the two blocks in blocking (`engine/dev_stock.py`).

### Team grades and letters

`front_grades`: pass rush is the mean composite of the best four defensive linemen; run stop, pass block and run block are the mean of the best five. `letter_grade` turns a grade into a letter by how many spreads it sits from the league mean: A+ at 1.5 or more, A at 1.0, B+ at 0.5, B at 0, C+ at `-0.5`, C at `-1.0`, D at `-1.5`, F below.

### Disruption score (`DISRUPTION_WEIGHTS`)

`3.0 * sacks + 2.0 * tackles for loss + 1.0 * stops for no gain + 0.75 * hurries + 4.0 * interceptions + 2.0 * fumble recoveries + 1.5 * passes defended + 0.25 * tackles`. A sack is not also a tackle for loss in the box score. Stops for no gain are `run_stuffs` less tackles for loss, so a stop behind the line is not counted twice.

### What could not be verified

* `front_rush_par` was 1.12 in the first work in progress commit (18:34) and 1.15 three minutes later (18:37). This record does not say which value the measurement run used.
* No measurement was recorded after the caps were lowered to 0.25 and 0.27.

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

Top front teams went from 1.5 times the sacks of the bottom to 1.8 times, and the stuff gap from 3.4 points to 6.5. Points fell 5.3 percent, inside the 10 percent limit. The two season numbers are from just before the caps were lowered from 0.30 and 0.32 to 0.25 and 0.27. The lower caps trim only extreme mismatches. League rates with the lower caps were not measured.

## Checks

* The owner asked partway through not to run tests. Before that: the defensive, pressure, rating scale and play text tests passed, a new `tests/test_front_ratings.py` (5 tests) passed, and a first full suite run stopped on `tests/test_college_feeder_identity.py` (card, recruit and high school overall disagreed), which the shared position overall fixes (that file then passed). The full suite was not rerun.
* Direct checks: modules import, games sim, and the game, week, players, team and player pages render on the dev server at 1440 and 390 wide with no sideways scroll.

## Left for later

* Single games can be extreme: the after run's best game had one rusher with 15 sacks against a very weak line. The lowered caps trim this; a per rusher limit or a credit spread across rushers would trim more.
* Recruits do not carry the ratings as their own scouted fields; they are derived when needed and on signing.
* Pro, WVL and international players get derived ratings but no line ratings on their own pages.

## Follow up: the sack contest judged blockers unfairly

The owner looked at the league sack rate (14.4 percent of kick pass attempts) and said offensive linemen do not have comparable skills to stop rushers. A check of 125 team files showed the ratings are comparable, but the contest did not use them the same way.

| Across 125 teams | Rushers | Blockers |
|---|---|---|
| Average lineman's composite | 41.1 (pass rush) | 41.4 (pass block) |
| Best player on the team | 66.8 | 70.8 |
| What the contest used | 64.3 | 51.9 |

The rush side was the two best rushers, with the best one weighted 60 percent. The protection side was the plain average of all five linemen. So the rush began every play about 29 percent ahead (ratio 1.293), whatever the quality of the offensive line, and a great blocker was pulled down by her weakest teammates. The old balance point `front_rush_par` of 1.15 absorbed only part of that.

The fix, in `game_engine._plan_kick_pass_rush`:

* Blockers are sorted best first. The best blockers take the rushers who come, one each: `facing` is the top N blockers, where N is the number of rushers.
* `protection_skill = 0.6 * best of facing + 0.4 * average of facing`, the same shape as `rush_skill`.
* Blockers left over still help through their number (`protection_factor = (5 / blockers) ** 0.30` in `compute_sack_probability`), not by lowering the average.
* `front_rush_par` goes from 1.15 to 0.95, because an even matchup now sits near 1.

The owner's ruling: a bigger defensive presence with a lot of sacks is welcome as a counterweight to high scoring, but only once blockers are judged fairly. The sack level is a separate dial (`front_rush_par`, `sack_rate_scale`) to set after seeing where a fair contest lands.

Measured results with the fix: one full season, 1,230 games, 205 programs, `scripts/pressure_report.py --seasons 1`, seed 2026.

| Per team per game | Before the fix (two seasons) | After the fix (one season) |
|---|---|---|
| Sacks | 3.48 | 2.84 |
| Sack rate on kick passes | 14.4% | 11.8% |
| Hurry rate | 18.0% | 14.8% |
| Tackles for loss, sacks included | 9.87 | 9.23 |
| Runs stopped for no gain or a loss | 24.7% | 24.9% |
| Completion | 56.0% | 57.8% |
| Yards per play | 4.45 | 4.64 |
| Points | 37.1 | 37.7 |

Defenses still separate by the quality of their rush: the top quarter by pass rush get 3.66 sacks a game (14.9 percent) and the bottom quarter 1.89 (8.2 percent). At the start of the day the league was at 2.30 sacks a game.

Whether a good offensive line now protects its passer better is measured separately: `pressure_report.py` gained a table of sacks allowed by quarter of teams ranked on pass block. The numbers follow.

Sacks allowed by the quality of the offensive line, same season:

| Teams ranked on pass block | Sacks allowed a game | Sack rate allowed |
|---|---|---|
| Bottom quarter | 3.78 | 15.5% |
| Middle half | 2.86 | 11.8% |
| Top quarter | 1.88 | 7.9% |

A top quarter line gives up half the sacks of a bottom quarter line. That is the same size of gap as between the best and worst pass rushes (3.66 against 1.89), so the two sides of the line now matter equally. No before figure exists for this table: it was added to the report after the fix.
