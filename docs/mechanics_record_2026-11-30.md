# Mechanics record, 30 November 2026

This is the single record of the systems built on 30 November 2026, written so each one can be explained and reused outside Viperball. Every formula and constant was read from the code on the evening of 30 November. Every measured result is copied from the after action record that recorded it, with the conditions of the run. Where nothing was measured, it says so.

The records behind this one:

* [aar_2026-11-30_defensive_pressure_and_run_stops.md](aar_2026-11-30_defensive_pressure_and_run_stops.md)
* [aar_2026-11-30_line_play_ratings.md](aar_2026-11-30_line_play_ratings.md)
* [aar_2026-11-30_scouting_fog_and_dev_stock.md](aar_2026-11-30_scouting_fog_and_dev_stock.md)
* [aar_2026-11-30_nil_general_manager_and_sc.md](aar_2026-11-30_nil_general_manager_and_sc.md)
* [aar_2026-11-30_player_motivations_and_franchise_players.md](aar_2026-11-30_player_motivations_and_franchise_players.md)
* [aar_2026-11-30_ratings_scouting_merge_and_nil_study.md](aar_2026-11-30_ratings_scouting_merge_and_nil_study.md) and [design_nil_and_general_manager.md](design_nil_and_general_manager.md)

## How to read this

* **Scales.** Player ratings run 10 to 99; a typical player is about 35 and stars are 60 and up. Coach, general manager and S&C ratings run 25 to 95. A staff rating becomes a "unit" of 0 to 1 by `(rating - 25) / 70`.
* **Quality.** A player's quality is the share of players at her position, league wide, that she rates above. 0.80 means better than 80 percent.
* **Place in the prestige order.** 0 is the lowest program in the league, 1 the highest.
* **Money.** Bucks, written ₳. Money never reaches the field: nothing in the money or motivation systems writes a rating or anything the game sim reads.
* **Viperball.** Six downs to gain twenty yards. The kick pass is the forward pass and the kicker is the passer. Players are women.
* **Measurement runs.** There were three kinds. (1) Two full regular seasons of the college league, 2,460 games, same seeds before and after, read play by play (`scripts/pressure_report.py`). (2) Generated rosters run through four or five offseasons (`scripts/dev_stock_replay.py`, `scripts/sc_coach_check.py`). (3) The whole app played through the API with 204 programs and four game seasons to keep the runs short. Four game seasons make prestige noisy, so the offseason numbers are a first look, not a long run result.

## The pattern these systems share

The owner's baseball and tennis sims and this day's work use the same few ideas.

1. **Hidden facts drawn once from the id.** A player's fog, her development profile and her motivations are never stored. They are drawn from a seeded stream keyed on her id, so the same player always gets the same values and an old save needs no migration.
2. **A stream per decision.** Every new draw comes from its own stream keyed on what it decides (season, source and player; team, player and year). Adding a system never moves the dice of the systems that were already there.
3. **A view layer over true values.** Scouting changes what is shown, never what is played.
4. **Finite stocks with caps.** Development is a budget that natural growth and coaching spend, under limits per rating, per season and per career.
5. **People with ratings in seats.** A coordinator, a general manager or an S&C coach is a small card of ratings, and each rating has one job in one formula.
6. **A contest is a ratio or an edge, then a clamp.** Skill against skill sets a chance, and a cap keeps extreme mismatches inside what the sport can bear.
7. **Reasons are recorded.** Each call, each departure and each move stores why it happened, in plain words, so the site can say so.

---

## 1. Defensive pressure calls and coordinator adjustment

**Problem.** In one audited game a Swarm defense sent two rushers on all 18 kick passes while the opponent completed 83 percent. Every school sent two rushers on 72 to 83 percent of calls, the situation barely moved the count (2.25 to 2.31 rushers in every down and distance bucket), and nothing the offense did during the game changed a call except big plays, which only lowered pressure.

**Where the idea came from.** The owner's audit of that game. No outside game was named for this one.

**Files.** `engine/defensive_commitments.py`, with small additions in `engine/game_engine.py`.

**How it works.**

1. **School habit.** Each defensive school has weights for one to six rushers (`SCHEME_RUSH_PROFILE`).

| School | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| Lockdown | 0.28 | 0.52 | 0.15 | 0.04 | 0.01 | 0 |
| Drift | 0.34 | 0.48 | 0.13 | 0.04 | 0.01 | 0 |
| Shadow | 0.20 | 0.53 | 0.20 | 0.06 | 0.01 | 0 |
| Rotation | 0.16 | 0.56 | 0.21 | 0.06 | 0.01 | 0 |
| Swarm | 0.10 | 0.54 | 0.26 | 0.08 | 0.02 | 0 |
| Fortress | 0.07 | 0.50 | 0.29 | 0.10 | 0.035 | 0.005 |
| Keeper Hunt | 0.06 | 0.47 | 0.30 | 0.12 | 0.04 | 0.01 |
| Predator | 0.08 | 0.40 | 0.28 | 0.16 | 0.07 | 0.01 |
| Chaos | 0.16 | 0.34 | 0.22 | 0.15 | 0.10 | 0.03 |
| Blitz Pack | 0.03 | 0.26 | 0.32 | 0.24 | 0.12 | 0.03 |

2. **One lean.** `lean = 1.2 * pressure_bias + 0.5 * (aggression - 0.5)`, plus 0.20 when the blitz roll came up, plus each part that applies:

| Part | Condition | Added |
|---|---|---|
| Long yardage | down 5 or earlier and `need >= 5.5`, with `need = yards_to_go / (7 - down)` | `-0.35 - 0.06 * min(6, need - 5.5)` |
| Late down, short yardage | down 4 or later, 5 or fewer to go | `+0.45`, `+0.20` more on 6th down |
| Short yardage | otherwise, down 3 or later, 3 or fewer to go | `+0.20` |
| Short field | field position 85 or deeper | `+0.15` |
| Protecting a lead | third quarter or later, ahead by 9 or more | `-0.40`, `-0.20` more in the fourth |
| Chasing the game | third quarter or later, behind by 9 or more | `+0.45`, `+0.20` more in the fourth |
| Spread formation | offense in spread | `-0.07` |
| Pressure package | called package is a pressure package | `+0.55 * strength` |
| Coverage package | called package is a coverage package | `-0.60 * strength` |
| Run wall package | called package is a wall package | `-0.10 * strength` |
| Big plays allowed | `exposure = recent_explosive_rate * adaptability * (1 - 0.65 * stubbornness)` above 0.02 | `-1.6 * exposure` |
| Passing adjustment | smoothed `pass_adjust` of 0.08 or more either way | `pass_adjust` |
| Tired front | `readiness = (energy - 40) / 40` held to 0.1 to 1.0, under 0.6 | `-0.6 * (0.6 - readiness)` |

   Long yardage is yards needed per remaining down because first and 20 is normal in a six down game: it needs about 3.3 a down.

3. **Authority.** `lean *= 0.6 + 0.4 * authority`, then the lean is held inside `-1.6` to `1.6`.
4. **Tilt and draw.** The weight for n rushers is multiplied by `exp(0.7 * lean * (n - 2.5))`. One draw picks the count. A count the school never uses has weight zero and stays unused.
5. **Reason.** The call stores `pressure_reason` (the largest part of size 0.08 or more, or "school habit"), `pressure_lean`, and `front_reason` when the front moved.

**The adjustment during the game.** After every snap the defending coordinator moves part of the way toward a target.

* Memory: the last 16 kick passes (completed, yards, sack) and the last 16 runs. The coordinator reads the last 8 kick passes and the last 6 runs.
* Step: `rate = (0.10 + 0.35 * adaptability) * (1 - 0.65 * stubbornness)`, held to 0.04 to 0.45. `adjust += rate * (target - adjust)`. An adaptable coordinator moves fast, a stubborn one slowly, and everyone lags the evidence.
* Passing target (3 attempts needed): `hot = (completion_rate - 0.55) / 0.25 + max(0, yards_per_attempt - 7) / 10`, held to `-1` to 1. Zero or less means no adjustment. Otherwise `temperament = 2.2 * (aggression - 0.5) + 2.5 * pressure_bias`; `shape` is `+0.45` when completions average 9 yards or fewer and `-0.45` when they average 16 or more; `direction = temperament + shape`, held to `-1` to 1 and never smaller than 0.15 either way; `target = hot * direction`. Short completions bring pressure, deep ones bring coverage, and the coordinator's own temper tilts both.
* Run target (3 runs needed): drop the longest carry when there are 5 or more; `heat = max(0, (ypc - 4) / 4) + 0.5 * max(0, (success - 0.5) / 0.5)`, where `success` is the share of carries of 4 yards or more; `target = heat * (1 + 0.8 * run_support_bias)`, held to 0 to 1.
* The front: with `front_adjust` of 0.08 or more, the stacked front's weight is times `1 + 2.5 * front_adjust`, the aggressive front's times `1 + front_adjust`, the spread front's times `1 - 1.2 * front_adjust` (never under 0.25). With `pass_adjust` of `-0.08` or lower the spread front is times `1 + 1.2 * |pass_adjust|`.

**Who rushes.** With the same count, some snaps one usual rusher stays home and one of the next three ranked players goes (`RUSHER_VARIETY`): Chaos 0.45, Rotation 0.40, Blitz Pack 0.35, Predator 0.30, Keeper Hunt 0.25, Swarm 0.25, Shadow 0.20, Fortress, Lockdown and Drift 0.15, plus 0.10 in a pressure package. Rotation swaps the most tired rusher for the freshest of the three.

**The cost of rushing.** Added to the completion chance by players actually rushing (`COVERAGE_DELTA`, already in the engine): one `-0.045`, two 0, three `+0.035`, four `+0.08`, five `+0.135`, six `+0.20`.

**Run stops and deep help in the same run.** The chance of a stop in the backfield gained `READ_PENETRATION` (0.055) when the defense read the run and a school run fit (`SCHEME_RUN_FIT` in `engine/defensive_losses.py`: Fortress inside `+0.030`, Blitz Pack inside `+0.020` and edge `+0.015`, Swarm edge `+0.030`, Predator `+0.010` both, Chaos `+0.010` and `+0.005`, Rotation `+0.005` both, Shadow `-0.005` and `+0.015`, Lockdown `-0.015` and `-0.005`, Drift `-0.010` and `-0.005`, Keeper Hunt 0). `SCHEME_DEEP_HELP` in `engine/game_engine.py` gives Drift 0.40, Lockdown and Swarm 0.30, Shadow 0.15, Rotation 0.10 and Fortress 0.05 a chance to run a breakaway down; on a hit the extra yards are multiplied by a draw from 0.10 to 0.40. The full run stop formula is in section 2.

**Deterministic.** The rush call and the rusher swap draw from one stream per defending side, seeded `defensive-commitment:{game seed}:{side}`. The run stop and deep help rolls use the game's main generator.

**On the site.** The reasons are stored on every call. The stats site does not show `pressure_reason` or `front_reason` yet.

**Measured.** Two full regular seasons, 2,460 games each, the same seeds, before on an untouched copy of main. This run includes the school habits, situation, adjustment, rusher variety, run read, run fit and deep help together.

| Per team per game | Before | After |
|---|---|---|
| Points | 40.05 | 38.90 |
| Yards per play | 4.90 | 4.72 |
| Kick pass attempts | 24.02 | 24.40 |
| Completion percent (sacks left out) | 55.1 | 55.9 |
| Sacks | 2.30 | 2.38 |
| Sack rate per kick pass | 9.6 | 9.8 |
| Hurry rate | 22.6 | 22.3 |
| Yards per carry | 4.54 | 4.30 |
| Run stuffs, percent of carries | 19.4 | 22.3 |
| Run tackles for loss | 3.80 | 4.62 |
| Tackles for loss with sacks | 7.33 | 8.24 |
| Median final margin | 19.5 | 18.5 |
| Decided by 30 or more | 23.9% | 21.1% |

Rush count by school, percent of calls for 1/2/3/4/5/6 rushers:

| School | Before | Mean | After | Mean |
|---|---|---|---|---|
| Blitz Pack | 4/49/7/40/1/0 | 2.86 | 4/26/31/23/13/4 | 3.27 |
| Chaos | 5/61/32/2/1/0 | 2.34 | 17/33/21/15/11/4 | 2.80 |
| Predator | 4/65/28/2/1/0 | 2.31 | 10/41/26/15/7/1 | 2.71 |
| Keeper Hunt | 5/66/26/2/1/0 | 2.28 | 7/47/28/12/5/1 | 2.64 |
| Fortress | 4/76/18/2/1/0 | 2.21 | 8/50/28/9/4/1 | 2.53 |
| Swarm | 5/80/13/2/1/0 | 2.15 | 12/55/24/7/2/0 | 2.33 |
| Rotation | 5/82/11/2/1/0 | 2.11 | 19/57/19/5/1/0 | 2.12 |
| Lockdown | 5/81/12/2/1/0 | 2.13 | 31/51/13/4/1/0 | 1.92 |
| Drift | 5/83/10/2/1/0 | 2.10 | 37/46/12/4/1/0 | 1.86 |

Rush count by situation (mean rushers):

| | Before | After |
|---|---|---|
| Downs 1 to 3, 20 or more to go | 2.26 | 2.42 |
| Downs 1 to 3, 1 to 5 to go | 2.28 | 2.48 |
| Downs 4 to 6, 1 to 5 to go | 2.31 | 2.72 |
| Downs 4 to 6, 6 to 12 to go | 2.28 | 2.42 |
| Downs 4 to 6, 20 or more to go | 2.25 | 2.16 |
| Defense trailing by 9 or more | 2.33 | 2.59 |
| Within 8 | 2.28 | 2.43 |
| Defense leading by 9 or more | 2.21 | 2.29 |

After the offense's recent kick passes:

| | Before | After |
|---|---|---|
| Mean rushers when the last 4 to 6 were 35% or fewer complete | 2.24 | 2.30 |
| Mean rushers when 70% or more complete | 2.28 | 2.55 |
| Count changed from the previous call | 40% | 66% |

What the rusher count buys (after, before in brackets):

| Rushers | Calls | Sack % | Hurry % | Completion % |
|---|---|---|---|---|
| 1 | 20,370 (5,198) | 6.1 (6.8) | 14.8 (16.1) | 48.0 (47.6) |
| 2 | 55,245 (86,125) | 9.1 (8.9) | 20.5 (21.1) | 54.4 (54.2) |
| 3 | 26,533 (18,543) | 11.5 (11.8) | 26.7 (27.5) | 59.1 (58.3) |
| 4 | 11,559 (7,385) | 13.2 (12.5) | 28.5 (30.4) | 63.4 (60.6) |
| 5 | 5,185 (861) | 13.4 (14.2) | 31.8 (34.6) | 68.0 (68.9) |
| 6 | 1,177 (88) | 14.4 (9.1) | 36.6 (35.2) | 72.7 (72.5) |

The front on runs (percent of calls):

| | Stacked | Aggressive | Spread |
|---|---|---|---|
| Before, after hot runs (5 or more a carry over the last 4 to 6, longest dropped) | 17.9 | 28.7 | 42.4 |
| After, after hot runs | 28.1 | 29.8 | 32.3 |
| After, recorded front adjustment 0.4 or more | 34.2 | 32.4 | 23.7 |
| After, front adjustment under 0.08 | 21.8 | 27.3 | 38.8 |

Most common recorded reasons after: school habit 36,245, protecting a lead 19,746, long yardage 14,251, pressure up after completions 13,250, coverage up after completions 11,955, chasing the game 7,991. League mean went from about 2.25 to 2.44 rushers.

**Limits and not measured.** No run isolated one part. The by school table has no Shadow row. The adjustment uses a rolling window of attempts, not the current drive. Scoring fell about 3 percent.

**How to reuse this in another game.** You need: a weight table per team style over the choices (here, how many to send); a handful of situation flags with a signed size each; two or three coordinator traits (an aggression bias, how fast she adapts, how stubborn she is); and a short log of what the opponent just did. Sum the parts into one lean, tilt the table with `exp(k * lean * (choice - middle))`, draw from a stream of the caller's own, and store the largest part as the reason. For the in game reaction, compute a target from the log and move a fraction of the way each play. In baseball the same shape fits infield depth or how often to pitch around a hitter; in tennis, how often to come to the net.

---

## 2. Line play ratings and the sack and run stop contests

**Problem.** Players had no rating for winning at the line. The sack contest and the backfield run stop blended power, speed and tackling, so they could not tell a great rusher from a strong, fast athlete, and sacks and stops did not follow the teams that had the players.

**Where the idea came from.** Front Office Football and its College Years edition, which rate pass rush as two skills (technique and strength) beside run defense and the two kinds of blocking. A note in the code also points to Football GM, which blends its raw line ratings with strength and speed in the same way.

**Files.** `engine/front_ratings.py`, the contests in `engine/game_engine.py` and `engine/defensive_losses.py`, the overall in `engine/player_card.py`, growth in `engine/development.py`.

**The five ratings.** `pass_rush_technique`, `pass_rush_strength`, `run_stop`, `pass_block`, `run_block`. Tackling still finishes plays and awareness still reads them.

**Deriving them for a player who has none** (`derive_front_ratings`). `rating = base + position offset + archetype lean + technique + noise`, plus the lineman leans, held to 10 to 96.

| Rating | Base blend |
|---|---|
| Pass rush technique | 0.45 speed + 0.35 agility + 0.20 awareness |
| Pass rush strength | 0.70 power + 0.30 tackling |
| Run stop | 0.40 power + 0.35 tackling + 0.25 awareness |
| Pass block | 0.50 power + 0.30 awareness + 0.20 agility |
| Run block | 0.60 power + 0.25 agility + 0.15 awareness |

Position offsets, in the order rush technique, rush strength, run stop, pass block, run block: Defensive Line `+12`, 0, `+7`, `-16`, `-16`; Offensive Line `-16`, `-16`, `-12`, `+7`, `+7`; Keeper `-14`, `-14`, `-3`, `-12`, `-12`; Zeroback `-16`, `-16`, `-12`, `-8`, `-12`; Viper `-9`, `-9`, `-8`, `-5`, `-6`; Halfback `-9`, `-9`, `-7`, `-3`, `-4`; Wingback and Slotback `-9`, `-9`, `-7`, `-5`, `-6`; Seagull `-6`, `-6`, `-5`, `-4`, `-4`.

The rolls, all from one generator seeded `crc32("front:" + name)`:

* `technique`, standard deviation 8, added to all five. This makes the standouts.
* `lean`, standard deviation 7. Defensive line: rusher or run stuffer. Offensive line: pass protector or road grader.
* `style`, standard deviation 7. Defensive line only: technique rusher or power rusher.
* A noise roll per rating, standard deviation 4.

In a generated league defensive linemen average 44 technique, 40 strength and 45 run stop with a standard deviation of about 21, and offensive linemen average 44 in both blocks.

**Archetypes** are read from the ratings with a 6 point gap: Edge Rusher, Power Rusher, Run Stuffer, Two Way Lineman; Pass Protector, Road Grader, Balanced Lineman.

**Composites the contests use.**

* Pass rush: `tech = 0.60 * technique + 0.25 * speed + 0.15 * agility`; `strength = 0.60 * rush strength + 0.40 * power`; `composite = 0.70 * max(tech, strength) + 0.30 * min(tech, strength)`. A pure technique rusher and a pure power rusher can both be elite.
* Run stop: `0.55 * run_stop + 0.20 * power + 0.15 * tackling + 0.10 * awareness`.
* Pass block: `0.60 * pass_block + 0.25 * power + 0.15 * awareness`.
* Run block: `0.60 * run_block + 0.25 * power + 0.15 * agility`.

**The sack contest, step by step.**

1. Rush score per defender: `(0.75 * pass rush composite + 0.25 * the school's personnel blend) * fatigue`. The best scores rush (after the variety swap in section 1).
2. `rush_skill = 0.6 * best rusher + 0.4 * mean of the rushers`. One great rusher wins her matchup even when the others are ordinary. `block_skill` is the mean pass block composite of the blockers, times fatigue.
3. `sack_base = 0.12 * (rush_skill / max(20, block_skill) / front_rush_par) ** front_rush_exponent * (rushers / 2) ** 0.65 * (5 / blockers) ** 0.30`, with `front_rush_par` 1.15 and `front_rush_exponent` 2.6. The par is the ratio of an even matchup; it is above 1 because the rush side leans on its best player.
4. First cap: 0.02 to `0.25 + 0.025` per rusher past four.
5. Times the kick type (quick kick 0.60, territory 1.00, bomb 1.40, kick lateral 0.70), the formation (tight 0.85, split 1.00, spread 1.15, heavy 0.80), and up to 1.045 for a coordinator with instincts above 0.7.
6. Second cap: 0.02 to `0.27 + 0.035` per rusher past four.
7. One roll for the snap: `pressure = min(0.75, 2.5 * sack_base)`; `sack = min(pressure, sack_base * sack_rate_scale)` with `sack_rate_scale` 1.1. Under `sack` is a sack; under `pressure` is a hurry, which multiplies the completion chance by 0.85; otherwise a clean kick.
8. Credit goes to one rusher drawn with weights of rush score squared.

**The run stop contest, step by step.**

1. Offense: `0.6 * mean run block composite of the best five offensive linemen + 0.4 * runner`, the runner being `0.4 * speed + 0.3 * power + 0.3 * agility`.
2. Defense: `0.6 * mean run stop composite of the best five defensive linemen + 0.4 * run stop composite of the player who meets the runner`.
3. Each part times fatigue, rescaled to the engine's contest scale, times the side's form.
4. `edge = (defense - offense) / max(30, average of the two)`.
5. `p = front_run_base + front_run_edge * edge - 0.15 * tactical_delta - 0.12 * lane_advantage + family_offset`, with `front_run_base` 0.110 and `front_run_edge` 0.50, held to 0.015 to 0.25. Family offsets: power `-0.015`, dive option `-0.01`, draw `+0.015`, counter `+0.025`, sweep option and speed option `+0.035`, viper jet `+0.045`.
6. Add 0.055 for a correct read and the school's run fit; hold to 0.015 to 0.30.
7. On a stop the play loses 0 to `min(5, 2 + int(4 * edge))` yards.
8. The tackler: each candidate's weight is times `max(0.4, run stop composite / 40)`, so better run stoppers make more of the tackles.

**Overall and growth.** The position overall is the weighted mean of the eleven base ratings and the line ratings. Line weights: Defensive Line rush technique 1.4, rush strength 1.4, run stop 2.4; Offensive Line pass block 2.6, run block 2.6; Keeper run stop 0.5; Halfback pass block 0.3 and run block 0.3; Viper, Wingback and Slotback run block 0.2. Each offseason a line rating gains a draw between the low end of the power gain range and the power ceiling (half the ceiling for ratings that are not her position's own), capped at 96.

**Deterministic.** The derived ratings are, from the name. The contests roll on the game's main generator; sack credit has a stream of its own.

**On the site.** Team page: "The lines", with pass rush (mean composite of the best four defensive linemen), run stop, pass block and run block (best five) as grades, letters, league rank and the leading player. Letters by spreads from the league mean: A+ 1.5, A 1.0, B+ 0.5, B 0, C+ `-0.5`, C `-1.0`, D `-1.5`, F below. Player page: the line ratings on the same bars as every other rating, with the rusher's style. Play text names the defender on a run stopped for no gain or a loss.

**Measured.** Two full regular seasons, 2,460 games each, same seeds. "Before" here is the "after" of section 1.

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

| | Sacks a game, before | After | Stuff %, before | After |
|---|---|---|---|---|
| Pass rush bottom 25% | 1.87 | 2.56 | 20.3 | 21.4 |
| Pass rush top 25% | 2.73 | 4.65 | 23.7 | 27.6 |
| Run stop bottom 25% | 1.87 | 2.62 | 20.4 | 21.1 |
| Run stop top 25% | 2.83 | 4.64 | 24.1 | 27.9 |

Top front teams went from 1.5 times the sacks of the bottom to 1.8 times, and the stuff gap from 3.4 points to 6.5. Points fell 5.3 percent. For comparison, college football runs about 5 to 7 tackles for loss a team a game including 2 to 3 sacks, sacks on about 6 to 7 percent of dropbacks, and stuffs on 15 to 20 percent of carries; Viperball is above all three.

**Limits and not measured.** The measurement run had sack caps of 0.30 and 0.32. They were lowered to 0.25 and 0.27 afterward and no league run was recorded with the lower caps. `front_rush_par` moved from 1.12 to 1.15 during the work and the record does not say which the run used. The run's best single game had one rusher with 15 sacks against a very weak line. Recruits do not carry the ratings as scouted fields of their own.

**How to reuse this in another game.** You need: one or two specialist ratings per side of a contest; a composite that blends each with the athletic ratings behind it; a rule for combining a group (best player 60, group mean 40); a par ratio for an even matchup; an exponent; and a cap. For players who predate the ratings, derive them from existing ratings plus a seeded personal roll so old saves load and some players are standouts. In baseball this is a pitcher's two ways to get outs; in tennis, serve and return as separate ratings behind a hold percentage.

---

## 3. Defensive standouts (disruption score)

**Problem.** A defender's game was a row of counts with no single number, so the site could not name a defensive player of the game or a season leader.

**Where the idea came from.** Built with the line ratings as their box score face. No outside game was named.

**File.** `engine/front_ratings.py` (`DISRUPTION_WEIGHTS`, `disruption_parts`, `disruption_score`, `disruption_note`).

**How it works.** `DIS = 3.0 * sacks + 2.0 * tackles for loss + 1.0 * stops for no gain + 0.75 * hurries + 4.0 * interceptions + 2.0 * fumble recoveries + 1.5 * passes defended + 0.25 * tackles`.

* A sack is not also a tackle for loss in the box score.
* `run_stuffs` counts runs stopped for no gain or a loss. Stops for no gain here are `run_stuffs` less tackles for loss, so a stop behind the line counts once, as a tackle for loss.
* A fumble recovery counts half an interception, because it partly falls to whoever is near the ball.

Worked example from the week page: 4 sacks, 4 tackles for loss and 3 hurries is `12 + 8 + 2.25 = 22.25` before tackles.

The note in plain words lists sacks, tackles for loss and interceptions first, then recoveries, two or more stops for no gain, two or more hurries, and passes defended, to at most about three items: "Sutton Petersen had 4 sacks, 4 tackles for loss and 3 hurries for Purdue against Alabama."

**Deterministic.** It is arithmetic on the box score. No draw.

**On the site.** Game page: "Pass defense and pressure" with the Defensive player of the game and a table per defender. Week scores page: a "Defensive standouts" note. Players page, Defense: season DIS (the default sort), pressures (sacks plus hurries) and stuffs.

**Measured.** Not measured. No distribution of the score across a season was recorded. One check was recorded before it existed: credited tackles for loss and sacks in player box lines matched the play by play counts on 30 games (5.0 and 2.4 credited against 5.1 and 2.4 on the plays).

**How to reuse this in another game.** You need per player event counts and one weight per event, with care that no event is counted under two names. Weigh the rare, drive ending events highest. It gives a default sort, a player of the game and a one line note for free.

---

## 4. Scouting fog

**Problem.** Every player, recruit and portal player showed true ratings and exact potential to everyone, so a staff's eye for talent meant nothing.

**Where the idea came from.** The two report fog is from the owner's baseball sim (`o27v2/college.py`): a fixed fog per player, a shared scouting service and your own staff's report, redrawn each season, potential as a blur, and no fog on players you own. The idea that what you see depends on your staff is Front Office Football College Years.

**File.** `engine/scouting.py`.

**How it works.**

1. **Fog.** A whole number from 4 to 16 rating points (`FOG_RANGE`), drawn once per player. Some players are easy to read and some are not. (Baseball uses 7 to 31 on a 20 to 80 scale, the same for every team.)
2. **Staff quality.** `quality = 0.6 * unit(head coach recruiting) + 0.4 * pos` (`HEAD_WEIGHT` 0.6). `pos` is the mean of the position coach's recruiting and development units, times 0.8 when a coordinator covers the group. A missing coach counts as 0.3.
3. **Scale.** `scale = 1 - 0.70 * quality` (`SCALE_BEST` 0.30). An elite staff leaves 30 percent of the fog; a poor one all of it. ViperScout, the service every program reads, is a fixed quality of 0.45 (`SERVICE_QUALITY`), a scale of 0.685.
4. **Scouting trips.** For a recruit your staff's scale is times 1.0 with no visit, 0.8 after a basic one, 0.5 after a full one (`SCOUT_LEVEL_SCALE`).
5. **The report.** `err = fog * scale`. One lean for the whole player is drawn from `-0.4` to `0.4`, then a draw from `-0.6` to `0.6` per rating. `shown = true + clamp(lean + draw, -1, 1) * err`, rounded, held to 10 to 99. A department tends to over or under rate the whole player a little, and no rating is ever shown further from the truth than `err`.
6. **Potential.** `center = true stars + draw(-1, 1) * err / 10`; `half = 0.5 + err / 14`; shown as the range `floor(center - half + 0.5)` to `ceil(center + half - 0.5)`, held to 1 to 5. A good read on an easy player shows one or two stars' width.
7. **Overall** on a report is the normal position overall of the blurred ratings.
8. **Exact.** Your own roster is exact, and a league with no human program sees the truth.

Sizes: your own staff's worst case is 16 points. An elite staff on that player is 4.8, or 2.4 after a full visit. ViperScout on her is about 11.

**What was dropped from baseball.** The access lens (hidden gems who never show their grade in college). In Viperball the engine plays true ratings and a lens would change play. The hidden gem survives as a high fog player.

**Deterministic.** Fog: `sha256` stream keyed `vb-fog-v1:fog:{player id}`. Report: `vb-fog-v1:report:{season}:{source}:{player id}`, the source being `service` or `team:{program}`. Nothing is stored. Reloading a page never changes a number, and every program reads the same ViperScout report.

**On the site.** Changed during the day. At first the player, recruit and portal pages showed the estimates. The owner then ruled that estimates are internal: pages show real ratings by default, and a "Real ratings" and "Show scout ratings" toggle (`?ratings=scout`) swaps in your staff's and ViperScout's numbers side by side, with potential as a star range, for players you do not coach. Your own players have no toggle.

**Measured.** Not measured on a league. Tests check that reports are deterministic, redrawn each season, shared for ViperScout, tighter for a better staff, and exact for your own roster.

**Limits.** With real ratings as the default the fog does not constrain the user's decisions. It is a second opinion, and it is ready for computer programs to act on, which they do not yet do: AI boards and portal offers still read true ratings.

**How to reuse this in another game.** You need: a stable player id, true ratings, a season number, and one quality number per viewing staff. Draw the fog from the id, the report from (season, source, id), and keep it all in the view layer so the sim never sees it. Two sources (one shared, one yours) give the player something to compare.

---

## 5. Development stock and staff teaching

**Problem.** Development was a random arc per player, widened a little by one head coach rating. The staff did not decide how players developed, and nothing was finite.

**Where the idea came from.** The owner's tennis sim (`app/jhsaa_develop.py`, `app/coaches.py`): a hidden profile per player, a finite stock that natural growth spends first and coaching spends after, teaching offers from every coach in her portfolio, diminishing overlap, a stable player by coach by category fit, a seeded success check, caps, a head coach bond, playing time, and no winning bonus. The feel wanted was Front Office Football College Years.

**File.** `engine/dev_stock.py`. `ENABLED = False` restores the old path exactly.

**An offseason, step by step.**

1. **Natural growth** runs first, as before (the development traits: quick, normal, slow, late bloomer, bust). The raw points it adds are charged to the stock.
2. **The profile**, drawn once from the id:
   * work ethic `= 0.55 * Beta(2.2, 2.0) + 0.45 * unit(coachability)`
   * trainability per category `= uniform ** 1.6`
   * coachability per category `= 0.5 * ethic + 0.5 * Beta(2, 2)`
   * `rho`, uniform 0.60 to 1.00
   * a jitter per rating, standard deviation 1.0
3. **Ceilings.** Headroom on a rating `= trainability * 44 * sqrt((99 - natural value) / 89) + jitter`, never under zero, pinned the first time she is seen. Coached points on that rating can never pass it.
4. **The stock.** `total = 15 * 4 + rho * sum of headrooms` (`NATURAL_PER_YEAR` 15). A player first seen part way through college starts with `15 * years played` already spent.
5. **Offers.** For each coach who reaches her, for each category in that coach's portfolio:
   `offer = 85 * reach * d * intensity * fit * coachability * ethic_term * reps * bond`
   * `reach`: head coach 1.0; coordinator 0.8 on her side, 0.4 on the other; special teams coach 0.48; position coach 0.8 for her group; kicking coach 0.8 for Zerobacks and Keepers.
   * `d = ((q - 0.20) / 0.70) ** 1.3`, held to 0 to 1, where `q` is the coach's governing ratings for the category as a weighted unit. A program changer head coach has `d` of at least 0.75.
   * `intensity`: the portfolio weight, 0.3 to 1.0.
   * `fit`: fixed per player, coach and category, 0.6 to 1.3.
   * `ethic_term = 0.3 + 0.7 * ethic`.
   * `reps = 0.25 + 0.75 * min(1, games / 8)`. A player who never got on the field still practises.
   * `bond = 0.85 + 0.30 * unit(head coach leadership)`, plus or minus 0.04 per player and coach, held to 0.85 to 1.15.
   * The offer exists only if the teaching took: chance `0.35 + 0.55 * coachability * ethic_term`.
6. **Overlap.** Offers in one category are sorted largest first and weighted 1.0, 0.25, 0.10, 0.05.
7. **Spending.** Largest category first; inside a category, shared by the room each rating has. Caps: 5 points on one rating a season, 24 raw points a season, 3.0 overall points a season, the pinned ceiling, the stock left, and 99. Fractions round by a seeded draw.
8. **Winning never adds a point.** Nothing reads a result.

Categories (`CATEGORIES`): speed and agility; strength and conditioning (power, stamina, pass rush strength); ball skills (hands, lateral skill); reading the game (awareness); kicking (kicking, kick power, kick accuracy); tackling and defense (tackling, pass rush technique, run stop); blocking (pass block, run block).

Portfolios (`PORTFOLIO`):

| Coach | Teaches (intensity) |
|---|---|
| Head coach | reading 0.6, strength and conditioning 0.4, plus 0.4 in ball skills, defense or kicking by her affinity, or 0.3 in movement when balanced |
| Offensive coordinator | ball skills 1.0, blocking 0.8, reading 0.6, movement 0.4 |
| Defensive coordinator | defense 1.0, reading 0.6, strength and conditioning 0.4 |
| Special teams coach | kicking 1.0, movement 0.3 |
| Zeroback coach | reading 1.0, ball skills 0.6, kicking 0.6 |
| Backs coach | ball skills 1.0, movement 0.6, reading 0.4 |
| Offensive line coach | blocking 1.0, strength and conditioning 0.8, defense 0.4, reading 0.3 |
| Defensive line coach | defense 1.0, strength and conditioning 0.8, reading 0.3 |
| Coverage coach | defense 0.8, reading 0.8, movement 0.4 |
| Kicking coach | kicking 1.0, ball skills 0.3 |

Governing ratings (`GOVERNING`): development carries 0.5 to 0.8 of every category; rotations the rest of movement (0.3) and strength (0.4); instincts the rest of reading (0.5), ball skills, defense and blocking (0.2 each); composure the rest of kicking (0.2).

**Deterministic.** Streams on `vb-devstock-v1`: `profile:{player}`, `took:{player}:{coach}:{category}:{season}`, `fit:{player}:{coach}:{category}`, `bond:{player}:{head coach}`, `round:{player}:{season}`. The coached step never touches the offseason's main generator. A small ledger per player on the dynasty holds the stock total, the amount spent, the pinned ceilings, coached points and last offseason's summary.

**On the site.** Your own player's page: "Last offseason your staff taught reading the game (+2), ball skills (+1). Development stock left: some." The word is plenty with half or more left, some with a fifth or more, little above 2 percent, none below.

**Measured.** Generated rosters (all freshmen) and staffs with position coaches; old and new paths from the same start with the same natural draws; starters play 10 games, backups 0 to 10.

| Run | Start overall | Old overall after | New overall after | Old spread | New spread |
|---|---|---|---|---|---|
| 40 teams, 4 seasons, seed 7 | 33.70 | 45.13 | 43.90 | 2.89 | 2.46 |
| 60 teams, 4 seasons, seed 11 | 33.12 | 44.33 | 43.58 | 2.65 | 2.26 |
| 60 teams, 5 seasons, seed 23 | 32.48 | 46.54 | 45.07 | 3.37 | 1.91 |

Spread is the career overall gain of the top quarter of staffs less the bottom quarter. The league average does not inflate: it ends 0.6 to 1.5 overall under the old path. Players at 80 or more overall: 3.0 percent against 4.5 percent after four seasons (seed 7). After four years about 38 percent of the average stock is left and about 10 percent of players have spent it all. One real offseason on six teams with generated staffs: 178 of 180 players were taught something, overall grew 2.5 a player against 3.2 on the old path, and the line ratings grew 1.2 to 1.7. Without staffs the old and new paths matched exactly.

**Limits and not measured.** Every constant is a first pass. The calibration has no roster turnover. No long save has been measured. The "run it back" single season path has no staff and uses natural growth only. The database save does not carry the ledger.

**How to reuse this in another game.** You need: a stable player id; ratings grouped into a few categories; a natural growth step you already have; coaches with one or two ratings and a list of categories each teaches; and games played. Give each player a hidden profile and a finite stock, let natural growth spend first, and let each coach make a seeded offer under caps. The stock is what makes a great staff matter without making every player great.

---

## 6. The S&C coach: injuries, recovery, physical growth

**Problem.** No staff seat affected injuries or built bodies, and the owner wanted one that could only ever help.

**Where the idea came from.** Football Manager's fitness coach and physio, taken together as one seat: fitness work builds strength and conditioning, speed work builds speed and agility, and physio both prevents injuries and shortens recovery. Taken from general knowledge of that game's staff model, not its names, text or screens.

**Files.** `engine/front_office.py` (the person and the multipliers), `sc_player` in `engine/dev_stock.py` (growth), `engine/injuries.py` (where the multipliers apply).

**How it works.**

* **Ratings.** Fitness, speed, physio. Each is drawn around `42 + 0.25 * prestige` with standard deviation 15 (wider than a general manager's 11, so some programs have a poor one), held to 25 to 95.
* **Tenure.** `tenure = min(1.0, 0.55 + 0.15 * full seasons with the program)`. A program's strength work builds over seasons with the same coach; full effect in the fourth. A new dynasty's coach has already been there 0 to 3 years.
* **Injuries.** `injury multiplier = 1 - 0.18 * unit(physio) ** 1.3 * (0.7 + 0.3 * tenure)` (`SC_INJURY_CUT` 0.18). Between 0.82 and 1.0, never above 1.
* **Recovery.** `recovery multiplier = 1 - 0.20 * unit(physio) ** 1.3` (`SC_RECOVERY_CUT` 0.20). An injury of more than a week lasts `max(1, round(weeks * multiplier))`.
* **Growth.** A pass of its own after the staff's teaching (section 5). Fitness teaches strength and conditioning at intensity 1.0; speed work teaches speed and agility at 0.6 (`SC_PORTFOLIO`). `offer = 85 * d * intensity * fit * coachability * ethic_term * reps * tenure`, with the same `d` curve, so a rating of 39 or lower teaches nothing at all. Limits of its own: 8 raw points and 1.0 overall point a season (`SC_SEASON_RAW_CAP`, `SC_SEASON_OVR_CAP`), 5 on one rating, the pinned ceiling and the stock left. Because the limits are separate, the S&C coach never takes room from the other coaches.
* **Never worse.** Both multipliers are capped at 1 and the growth pass only adds.
* **Turnover.** Retirement from 62 (`0.04 * (age - 61)` a year, up to 0.6, certain at 78). When a contract ends it is renewed 80 percent of the time if her overall is 50 or more. Under 52 she has a 25 percent chance a year to gain a point in each rating.

**Deterministic.** The person: a stream on `vb-frontoffice-v1` keyed `sc`, then the dynasty, team and year. Growth: `vb-devstock-v1:sc-took`, `sc-fit`, `sc-round`, keyed on player, coach, category and season. Injury rolls themselves stay on the injury system's own generator; the multipliers only scale them.

**On the site.** The S&C card on the team money page and staff views: three ratings, the injury cut and recovery cut as percentages, and tenure as a percentage.

**Measured.** `scripts/sc_coach_check.py`, 24 programs, 864 players:

| | Poor S&C coach (ratings near 30) | Good one (about 90) |
|---|---|---|
| Growth against no S&C coach | exactly the same | 4.3 points a player across speed, agility, power and stamina in the first offseason, 11.7 over three, about 0.4 overall a season |
| Injuries a team, 12 week season | 21.3 | 18.3 (14 percent fewer) |
| Weeks out per injury | 3.75 | 3.08 (18 percent shorter) |

Other ratings were unchanged and no rating was ever lowered. In the app, two four game seasons, 204 programs: programs with an injury multiplier of 0.88 or lower had 12.7 and 11.3 injuries against 15.6 and 14.8 for programs at 0.97 or higher, and 3.5 and 3.7 weeks out against 3.7 and 3.8. 25 S&C coaches changed after the second season, mostly contracts ending.

**Limits and not measured.** A save loaded in the middle of a season gets its multipliers at the next season start. The effect on wins was not measured.

**How to reuse this in another game.** You need: an injury system with a rate and a length you can multiply per team; a physical rating category; and a staff card with three ratings and a hire year. Cap every effect at "no worse than none" so a bad hire is a missed benefit and never a penalty, and let tenure build the effect.

---

## 7. NIL budgets in bucks

**Problem.** The old yearly budget was a roll, every program's market tier was "medium" by a bug, and budgets had no memory.

**Where the idea came from.** The owner's rules after the design study: bucks, ₳50,000 to ₳20,000,000, set by prestige, market, success and boosters. The study took a stable per program money identity from the tennis sim and tuning knobs from the baseball sim's economy.

**File.** `engine/nil_economy.py`.

**How it works.**

1. `score = 0.58 * rank + 0.14 * market + 0.14 * success + 0.08 * boosters * (0.5 + 0.5 * success) + identity`, held to 0 to 1.
   * `rank`: place in the prestige order. Place is used, not raw prestige, because a new dynasty's prestige values sit close together.
   * `market`: small 0, medium 0.4, large 0.7, major 1.0, from the program's home state.
   * `success`: `0.75 * win rate + 0.15 for the playoff + 0.10 for the title`. Before a first season, `0.3 + 0.4 * (prestige - 10) / 85`.
   * `boosters`: the general manager's booster relations as a unit. It counts for more after a good year.
   * `identity`: fixed per program per world, plus or minus 0.06.
2. `budget = 50,000 * 400 ** score`. A log scale: each 0.1 of score multiplies the budget by about 1.8.
3. Memory: the geometric mean of last year's budget and the target (`SMOOTH` 0.5).
4. Overspending comes off next year, up to a tenth of the target (`OVERSPEND_CARRY`).
5. Rounded to ₳1,000, held inside the range.
6. The general manager's persona sets aside shares for the offseason: retention, portal, recruiting of 15, 15, 12 percent (pays for stars), 12, 12, 14 (balanced) or 10, 10, 16 (spreads the money).

**Deterministic.** `identity` from stream `identity`, dynasty, team. Everything else is arithmetic on the season's results. Removing the state from a save and rebuilding gave identical budgets.

**On the site.** `/stats/nil/` in the main menu: every program's budget, spending, market and general manager; a team money page with history.

**Measured.** Fresh league of 204 programs:

| | Budget |
|---|---|
| Smallest | ₳66,000 |
| Tenth percentile | ₳186,000 |
| Middle | ₳768,000 |
| Ninetieth percentile | ₳3,800,000 |
| Largest (Texas) | ₳7,220,000 |

Market tiers in that league: 43 major, 63 large, 51 medium, 47 small (all were medium before the fix). Spending ran 80 to 112 percent of budget, middle 95. In the third season of the two season app run budgets ran ₳66,000 to ₳10,711,000, middle ₳717,000, spending 81 to 112 percent.

**Limits and not measured.** The top of the range (₳20,000,000) was not reached in any run; it needs winning over seasons. Whether money concentrates talent over many seasons was not measured.

**How to reuse this in another game.** You need: a rank for each club, a market size, last season's result, and one front office rating. Blend them into a 0 to 1 score and map it to money on a log scale, then smooth year to year. The log scale is what gives a believable gap between the richest and poorest.

---

## 8. Pay sheets and pay by position

**Problem.** Players had no pay of their own, so nobody could be underpaid, and all positions were worth the same.

**Where the idea came from.** The owner's rules: every player paid, the general manager sets it. Pay by position came from the owner late in the day in three steps: a fixed value per position, then a range that moves by year and by program, then the program's part taken from its depth chart and its head coach.

**File.** `engine/nil_economy.py` (`build_sheet`, `position_value`, `position_views`).

**The pay sheet, step by step.**

1. `payroll = budget * rate`, `rate = 0.95 + noise` (`SPEND_PLAN`), noise standard deviation `0.015 + 0.07 * (1 - unit(budgeting))`, held to 0.80 to 1.12. A careless budgeter lands further from plan.
2. Offseason commitments are paid first at their agreed amounts: players kept with a raise, transfers and recruits at what they signed for (less the negotiation discount), draft picks at their slot.
3. Everyone else: `weight = (0.003 + quality ** k) * position value`. `k` is the persona's exponent: 5.5 (pays for stars), 4.5 (balanced), 3.2 (spreads the money). With `k` of 4.5 a player at quality 0.9 has about 20 times the weight of one at 0.45.
4. The remaining payroll is split by weight with no player over 20 percent of the budget (`PLAYER_CAP`); the excess flows back to the others.
5. Booster money sits beside the pay and is not in the budget or the spending.

**Position value, three layers.**

1. **Base** (`POSITION_VALUE`): Zeroback 1.5, Viper 1.3, Halfback 1.1, Wingback 1.1, Slotback 1.1, Defensive Line 1.0, Offensive Line 0.9, Keeper 0.7.
2. **The market's swing for the year** (`POSITION_YEAR`): every position is multiplied by a draw inside 0.88 to 1.14, the same for all programs. One year the whole market is high on linemen.
3. **The program's view** (`position_views`): `view = need * coach`.
   * `need = 1 + 0.025 * (league average starter overall at the position - this program's)`, held to 0.80 to 1.35 (`NEED_SLOPE`, `NEED_BAND`). A program whose starters sit 10 points under the league's values the position 25 percent more. An empty starting place counts as a 20.
   * `coach = (1 + 0.09 * sources) * taste`. `sources` is how many of the school and the play caller ask something special of the position, at most 2 (`COACH_SCHEME`). `taste` is a draw inside 0.92 to 1.12 (`COACH_TASTE`) seeded on the head coach and the position, so it goes with her when she changes jobs.
   * The view can run from about 0.74 to 1.78.

Who uses what: a player's ask uses base times the year's swing. The general manager's price for her and her share of the pay sheet use base times swing times the program's view. Draft slots use the pick number alone.

**Deterministic.** Pay noise: stream `sheet`, dynasty, team, year. Year swing: `position-year`, year, position. Coach taste: `coach-position`, head coach, position. The views are stored in the NIL state by year so the pay sheet, the raises and the portal prices agree.

**On the site.** A Pay section on each team page (every player, amount, kind of deal, booster money marked), the team money page, and the league's biggest deals.

**Measured.** Fresh league, 204 programs, before pay by position:

| | Pay |
|---|---|
| Tenth percentile | ₳230 |
| Middle | ₳6,300 |
| Ninetieth percentile | ₳108,000 |
| Ninety ninth percentile | ₳369,000 |
| Top | ₳621,000 |

Texas paid its top three ₳579,000, ₳556,000 and ₳556,000 and its middle player ₳28,070. A small market program with a ₳66,000 budget paid its best ₳13,200 and its middle player ₳95.

With pay by position from need and coach (one four game season plus offseason through the app, 204 programs, then the next season's pay sheets), middle pay of top quarter players:

| Position | Base value | Middle pay, top quarter |
|---|---|---|
| Zeroback | 1.5 | ₳91,250 |
| Viper | 1.3 | ₳76,375 |
| Halfback | 1.1 | ₳70,940 |
| Slotback | 1.1 | ₳61,170 |
| Wingback | 1.1 | ₳59,355 |
| Offensive Line | 0.9 | ₳50,855 |
| Defensive Line | 1.0 | ₳49,705 |
| Keeper | 0.7 | ₳44,820 |

Program views ran from about 0.75 to 1.77 at every position.

**Limits and not measured.** The same table before pay by position was not recorded, so there is no before and after by position. Offensive line finished above defensive line although its base is lower; the record does not say why (the year's swing and the program views both move it). The base values are a first pass.

**How to reuse this in another game.** You need: a budget, a quality percentile per player within her position, a general manager persona exponent, and a cap per player. For position value you need a base table, one seeded swing per position per year, and each club's starters against the league's. The power curve on quality is the whole trick: one exponent turns "pays for stars" into "spreads the money".

---

## 9. The whisperer and leaving for money

**Problem.** A reason called "left for money" existed in the portal and nothing ever chose it. Retention money was recorded and never read.

**Where the idea came from.** The owner's rule: a transfer whisperer that sends underpaid players into the existing portal unless the general manager meets the demand.

**File.** `engine/nil_economy.py` (`market_curve`, `standing`, `offseason_open`, `gm_price`).

**How it works, step by step.**

1. **The market.** Players are sorted into 40 bands of quality (`MARKET_BINS`). The market for a band is the 75th percentile (`MARKET_PCT`) of league pay in it and its two neighbours, and a better band is never worth less than a worse one. The 75th percentile, not the middle, because the whisperer tells her what the better paid players like her make.
2. **Her standing.** Her quality, plus 0.05 for a national honor last season (0.025 all conference, 0.03 any other), plus 0.02 for 8 or more games, less 0.05 for 2 or fewer.
3. **Her ask.** `ask = market(standing) * greed * position value for the year`, greed drawn inside 0.95 to 1.20 (`GREED`).
4. **Content?** Yes if `ask <= 1.35 * pay` (`CONTENT_RATIO`) or `ask - pay < 2,500` (`CONTENT_GAP`).
5. **Does she ask?** `p = min(0.35, 0.02 + 0.07 * log2(ask / max(500, pay)))` (`SEEK_BASE`, `SEEK_SLOPE`, `SEEK_CAP`), times `1 - 0.8 * loyalty`, times 0.7 for a senior and 0.8 for a freshman. Each doubling of the gap adds 7 points. A player who has already transferred never asks.
6. **The general manager answers**, best players first. She pays when all three hold:
   * the coach wants the player: a starter, or quality 0.55 or better;
   * her own price is at least 0.75 of the ask (`GM_ACCEPT`), where `price = market(quality) * exp(error) * lift * position value for this program`, the error has standard deviation `0.30 * (1 - unit(judging))` (judging potential for freshmen and sophomores, judging ability for the rest), and `lift = 1 + 0.12 * (unit(youngsters) - 0.5)` for freshmen and sophomores;
   * the raise fits in the retention money left, which is the persona's share of the budget times `stretch = 1 + 0.25 * (1 - unit(budgeting))`.
7. **Otherwise she enters the portal** asking that amount, with the recorded cause: not wanted, the general manager valued her less, or no money left.
8. **In the portal** a money mover scores each offer as `100 * offer / ask`, capped at 100, not against other offers. After the coaches' offers, each general manager with portal money left offers up to two money movers their full ask, if the player is better than the program's last starter at her position, the price test passes and the money is there.
9. **Signing** costs `1 - 0.12 * unit(negotiation)` of the agreed amount (`close_factor`), booked as a commitment on next season's pay sheet.

**Deterministic.** Stream `whisper`, dynasty, team, player, year (greed and the ask roll). Stream `eval`, general manager, team, player, year (her judgment error; the same GM always misjudges the same player the same way that year).

**On the site.** The NIL league page lists who left for money and who was kept with a raise; portal rows show the asking price; an instant signing can be refused: "Your general manager will not pay the ₳293,100 Rin Shimizu is asking."

**Measured.**

| Run | Asked | Kept with a raise | Left for money | Portal size | Signed elsewhere |
|---|---|---|---|---|---|
| Fresh league, one offseason, faked season, 204 programs | 254 | 108 | 146 | 969 (850 before) | not recorded |
| App run, first offseason, four game season | 200 | 85 | 115 | 759 | 44, of whom 38 at or above the ask |
| App run, second offseason | 172 | 63 | 109 | 703 | 44, of whom 42 at or above the ask |

Before this, no player entered the dynasty portal for money. In the fresh league run 124 of the 146 came from programs below the middle budget, and their middle ask was ₳58,950 against ₳9,395 paid. Before general managers chased money movers only 3 of 92 got an offer; in a test offseason after, 69 of 172 signed elsewhere, from programs with a middle budget of ₳288,000 to programs with a middle budget of ₳1,000,000. After motivations and booster keeps were added, money entries were 76 and 77 a year (section 12).

**Limits and not measured.** A money mover who gets no deal went home in these runs; since the portal draft she is drafted instead if a program would start her. A raise no longer lowers her other reasons to leave.

**How to reuse this in another game.** You need: pay for every player, a quality percentile, a loyalty value, and one front office person with a judgment rating and a pool of money. Build the market from what better paid peers make, turn the gap into a chance on a log scale, and give exactly one actor the power to answer. The three recorded causes of a refusal make every departure explainable.

---

## 10. Player motivation profiles

**Problem.** Recruits had preference weights that stopped mattering the day they signed. After that, money was the only thing that moved a player.

**Where the idea came from.** The owner's requirements: players moved by things other than money, which keep mattering after signing; playing time, scheme fit and geography named in particular; and "not too predictable" through the motivations, not a random override.

**File.** `engine/motivation.py`.

**How it works.** Five weights that add to one: money, playing time, scheme, home, program size.

1. For each driver she has an interest `u` from 0 to 1. A recruit's come from the fields she already had, each read against the range it was drawn from: money `(prefers_nil - 0.01) / 0.07`; playing time `prefers_playing_time / base - 0.5` (base 0.05 for four and five stars, 0.15 for three, 0.25 below); home `(prefers_geography - 0.10) / 0.30`; program size the mean of `(prefers_prestige - 0.20) / 0.40` and `(prefers_program_success - 0.15) / 0.30`. Scheme is a new draw.
2. `weight = BASE * e ** (2.4 * (u - 0.5))` (`SHARP` 2.4). `BASE`: program size 0.30, home 0.21, playing time 0.20, scheme 0.17, money 0.12. A weight runs from 0.30 to 3.3 times its base, so most players have one or two things they clearly care about.
3. Home mode: 8 percent would rather get away (`AWAY_SHARE`; home weight times 0.7, and distance scores the other way round); 27 percent do not mind (`INDIFFERENT_SHARE`; home weight times 0.2); a player from abroad has home weight times 0.15.
4. Stars: playing time times 0.80, 0.90, 1.00, 1.15, 1.25 for five stars down to one (`STAR_PT`); program size times 1.25, 1.10, 1.00, 0.90, 0.80 (`STAR_PRESTIGE`).
5. Divide by the sum.

The profile goes onto the player card when she signs and is carried through every save. A player from before this existed derives hers from her own stream.

**Deterministic.** Streams `motivation:{id}:{name}` (home mode and scheme) and `motivation-u:{id}:{name}` (a player with no stored fields). No other draw moves.

**On the site.** The player page says what she cares about in plain words ("Cares most about playing time and staying close to home. Money matters little to her."), with the five weights as a small table and how far from home she plays. A driver is named when its weight is the highest against the base, and a second when it is at least 1.15 times the base and 0.6 of the first. A "matters little" line appears when the lowest is 0.45 of the base or less.

**Measured.** The distribution of profiles was not measured. Its effects are in sections 11 and 12.

**How to reuse this in another game.** You need: a stable id and four or five things a player could want. Give each a base weight and an exponential spread, normalise, and store it on the player forever. Then use the same profile in every decision she makes (signing, moving, leaving), which is what makes her feel like one person.

---

## 11. Choosing a school (recruits and the portal)

**Problem.** Location did nothing (every program was filed under one region, and recruits signed 1,077 miles from home on average). Scheme fit was not part of a recruit's choice. Playing time was a head count. Where a five star signed was mostly an accident of the order recruits decided in: 63 and 37 percent signed outside the top fifth of programs.

**Where the idea came from.** The owner's requirements in section 10.

**Files.** `engine/motivation.py` (`World`, `recruit_score`, `portal_score`), `engine/home_miles.py`, board building in `engine/recruiting.py`.

**What a school scores, 0 to 100 on each driver.**

* **Home.** Miles between the middles of the two states (great circle; the same state counts as 60 miles). `100 * (1 - (miles - 100) / 1,200)`, held to 0 to 100: full marks within 100 miles (`NEAR_FULL`), none past 1,300 (`NEAR_ZERO`). A player who wants to get away scores `100 * miles / 900` (`AWAY_FULL`). A player from abroad scores every school 30 (`FAR_SCORE`).
* **Scheme.** `50 + 50 * fit / 0.045` (`FIT_FULL`), held to 0 to 100. `fit` is the same number the coaches use to judge whether her skills match what the school and its coaches want at her position.
* **Playing time, recruit.** Starters are half the position group (2 at most positions, 4 on each line). 100 if she would start at once. If the players ahead are older and gone by her third year, 75 less 8 for each extra player ahead now (up to three). Otherwise 42 less 14 for each player of her own age in the way, never under 5.
* **Playing time, transfer.** She wants to play now: 100 if she would start, otherwise 50 less 18 for each better player beyond the starting places, never under 5.
* **Program size.** `0.30 * prestige + 0.30 * place by prestige + 0.40 * place by budget`. Budget is in because prestige follows last season's record closely and budget moves slowly.
* **Money.** `100 * (log10(offer) - 3) / (log10(largest offer) - 3)`; ₳1,000 or less is nothing.

**Table stakes.** Whatever she cares about, a school loses `14 * (30 - playing time) / 30` points when the playing time score is under 30, and `10 * (30 - scheme) / 30` when the scheme score is under 30 (`STAKES_PT`, `STAKES_SCHEME`, `STAKES_BELOW`).

**The scores.**

* Recruit: `0.86 * core + 0.07 * coach score + 0.07 * facilities score - stakes + noise` (`CORE_SHARE` 0.86), `core` being the sum of weight times score.
* Portal player: `core - stakes + noise`, noise from `-6` to 6. Her weight on the reason she left is doubled first (`REASON_TILT` 2.0). The best players choose first and the depth charts move with each choice, so the next player sees the new chart.

**How programs choose whom to offer.**

* Boards lean to nearby recruits: times 1.5 within 150 miles, 1.3 within 500, 1.1 within 900, shrinking for bigger programs, which recruit the whole country.
* Need is counted against the size of the position group: times 0.6 when full, 0.75 one short, 0.9 two short, 1.1 beyond.
* The scheme fit term is multiplied by 2.5 (`BOARD_FIT_PULL`).
* A program holds its last places for five star recruits who still list it as a finalist (`HOLD_FOR_STARS` 5); lower rated recruits who want that program wait.
* In the portal a program only offers a player who would start or who plays a position where it is short.

**Deterministic.** The world is built from the rosters, staffs, states and budgets. The noise terms come from the recruiting and portal generators that were already there.

**On the site.** Portal and recruiting rows in the dynasty hub say what each player cares about and how your program looks to her in a few words: distance ("home state", "640 miles from home", "from abroad"), scheme fit (good at 62 or more, poor under 40), and whether she would start (for a recruit: at once, by her third year, or buried).

**Measured.** Four game seasons, 204 programs, through the app. Both versions ran the same first season; second years follow each version's own second season. The top fifth is 41 programs by NIL budget.

| | Before, year 1 | After, year 1 | Before, year 2 | After, year 2 |
|---|---|---|---|---|
| Five stars signed outside the top fifth | 63% (36 of 57) | 27% (17 of 62) | 37% (22 of 59) | 19% (12 of 62) |
| Five stars in the bottom half | 19 | 4 | 9 | 2 |
| Four stars signed outside the top fifth | 72% | 73% | 67% | 67% |
| Average miles from home, all recruits | 1,077 | 839 | 1,114 | 844 |
| Middle recruit, miles from home | 913 | 659 | 939 | 625 |
| Signed in her home state | 3.6% | 14.3% | 2.9% | 15.1% |
| Five stars, average miles from home | 804 | 276 | 945 | 326 |
| Four stars, average miles from home | 1,082 | 541 | 1,036 | 498 |
| Programs signing a top 300 recruit | 137 | 137 | 126 | 131 |
| Top 300 recruits taken by the 20 biggest budgets | 19.1% | 22.7% | 23.7% | 23.2% |
| Most top 300 recruits at one program | 6 | 6 | 7 | 6 |

Of the 17 five stars who signed outside the top fifth in year 1, 9 gained most from being close to home, 2 from scheme fit, and 6 from the money, the coaches or chance. In year 2: 6 for home, 5 other, 1 with no offer from a top program. That is the "not too predictable" the owner asked for, and each case has a reason.

**Limits and not measured.** The seasons are four games long, so prestige is noisy. Distance is state to state, so two schools in one large state are the same 60 miles. No named region preference was built. How often scheme fit alone decided a signing was recorded only for five stars.

**How to reuse this in another game.** You need: the profile from section 10; a home location for each player and each club; a depth chart; a fit number between a player and a system; and a size rank per club. Score each driver 0 to 100, take the weighted sum, and subtract table stakes that apply to everyone. Update the depth chart after every choice so the order of choices matters for a reason.

---

## 12. The leave decision, with reasons

**Problem.** The yearly chance of entering the portal was one roll, and the reason on the entry was a random label.

**Where the idea came from.** The owner: a player who cares about playing time, expected to play and did not, leaves through the portal; and the same for scheme and home.

**File.** `engine/motivation.py` (`pressures`, `leave_decisions`).

**How it works.**

1. Money first: the whisperer (section 9). A player kept by a booster does not leave that offseason for another reason.
2. Each other reason gives a yearly chance. `care` is her weight over the base weight.

| Reason | Chance |
|---|---|
| Playing time, if she is not a starter | `0.70 * care ** 1.3 * expect * path * year * played` |
| Scheme | `0.27 * care ** 1.3 * misfit`, times 1.8 after a coaching change |
| Home, unless she wants to be away | `0.16 * care ** 1.3 * far * year` |
| The program, quality 0.5 or better | `0.10 * care ** 1.3 * losing * (quality - 0.3) / 0.5` |

   * `expect = (quality - 0.20) / 0.35`, held to 0 to 1, at least 0.6 for a former four or five star. A backup who would start at many programs expects to play; one near the bottom of the league knows her place.
   * `path`: 1.0 when enough players ahead of her are staying to fill the starting places, 0.55 when seniors are leaving a place open.
   * `played`: 1.2 if she appeared in under half the team's games.
   * Playing time `year`: freshman 0.6, sophomore 0.85, junior 1.0, senior 0.8.
   * `misfit = (45 - scheme score) / 35`, held to 0 to 1.
   * `far = (miles - 350) / 900`, held to 0 to 1 (`HOMESICK_FROM` 350, `HOMESICK_FULL` 1,250). Home `year`: freshman 1.3, sophomore 1.2, junior 0.7, senior 0.35.
   * `losing = (loss rate - 0.5) / 0.4`, held to 0 to 1.
3. Damping: `damp = max(0.25, 1 - 0.6 * loyalty) * max(0.3, 1 - coaching retention)`.
4. Combine: each `chance * damp` is capped at 0.60 (`LEAVE_CAP`); `leave = 1 - product of (1 - each)`, capped at 0.60.
5. One draw decides. The largest reason is named as the main one; any reason at least half as large is listed with it.
6. A player transfers once: one who has already moved never leaves again.
7. Kept as they were: graduate transfers, hidden gems moving up and busts starting over.

**Deterministic.** One stream per player per year: `leave:{dynasty}:{year}:{team}:{id}:{name}`. The old yearly roll's draws are still taken from the offseason generator and thrown away, so everything after it in the offseason moves exactly as it did.

**On the site.** Each team's money page has "Players who may leave" (anyone at 8 percent or more, marked High at 22 percent or more, with the reason in words). The NIL page has "Why players left": counts by reason, how many found a school, how many start there. Portal rows say why she left.

**Measured.** Same runs as section 11. Portal entries by main reason:

| | Before, year 1 | After, year 1 | Before, year 2 | After, year 2 |
|---|---|---|---|---|
| Playing time | 173 | 186 | 185 | 182 |
| Money | 100 | 76 | 88 | 77 |
| Scheme (before: "coaching change") | 14 | 67 | 18 | 44 |
| Closer to home | 53 | 43 | 40 | 72 |
| Stronger program | 141 | 71 | 99 | 50 |
| Fresh start | 144 | 86 | 144 | 72 |
| Graduate transfer | 101 | 101 | 112 | 98 |
| All entries | 726 | 630 | 686 | 595 |

Money entries fell because a booster kept 24 and 23 players who would have left for money. The reasons now match what happens next: of players who left for playing time, 73 of 186 moved in year 1 and all 73 start; 100 of 182 in year 2 and 99 start. Of players who left to be closer to home and moved, 18 of 21 and 25 of 27 are closer, from an average of 1,424 and 1,272 miles down to 349 and 337.

**Limits and not measured.** Head coaches changed at 97 of 204 programs after a four game season, so scheme reasons are common; that churn is older than this work. The bust rule uses numbers from the old rating scale and catches many players at strong programs. The rates were first tuned by hand; the homesick rate was lowered once during the run so it holds as rosters fill with home grown players.

**How to reuse this in another game.** You need: the profile; for each reason, a measure of how bad things are (0 to 1) and a base yearly rate; a loyalty value. Multiply rate by care by badness per reason, combine the chances as independent, make one draw from the player's own stream, and name the largest. One decision with several reasons reads far better than several rolls with one label.

---

## 13. The portal rounds

**Problem.** The portal was mostly a list. Of 726 and 686 entries only 47 and 43 got any offer; nearly all offers went to the same few best players, and no player who left for playing time moved in the first offseason.

**Where the idea came from.** The measurements above. The owner later accepted the higher volume of movement as realistic.

**File.** `engine/transfer_portal.py` (`auto_portal_offers`, `later_portal_rounds`, `resolve_all`).

**How it works.**

1. **Round one.** Every computer program makes up to 4 offers. It skips any player who would not start for it unless she plays a position where it is short of a full group. Ranking: overall, plus a match bonus by program level, plus 20 if she would start (`PORTAL_START_BONUS`), plus `0.15 * (scheme score - 50)`, plus 5 if she lives within 400 miles, plus the coach's own policy, plus or minus 5 at random. The first target is offered 35 percent of the portal money and later ones `15 / place` percent, unless the general manager's pricer overrides (section 9).
2. General managers chase money movers; boosters make franchise bids (section 15).
3. **Players choose**, best first, by the portal score in section 11. A player with no offer stays in the portal.
4. **Rounds two to four** (`PORTAL_ROUNDS` 4). Programs in a shuffled order. A program that has landed fewer than 2 transfers (`PORTAL_INTAKE`) offers again up to that number, never to a player already holding 3 offers (`PORTAL_CROWD`). Players choose again. The rounds stop early when every player left holds an offer.
5. **The draft** takes whoever is left (section 14).

**Deterministic.** Round one uses the portal generator that was already there. Each later round has its own stream, `portal-round:{year}:{round}`.

**On the site.** The portal step of the dynasty hub, the NIL page's portal log (why every player left and where she landed, whether she starts, miles before and after), and each team's moves in and out.

**Measured.** Four game seasons, 204 programs, through the app:

| | Before, year 1 | After, year 1 | Before, year 2 | After, year 2 |
|---|---|---|---|---|
| All entries | 726 | 630 | 686 | 595 |
| Found a new school | 47 | 334 | 43 | 338 |
| Of those, start at the new school | not recorded | 330 | not recorded | 330 |

**Limits and not measured.** The user's own program is not automated in the rounds. Which round each transfer landed in was not recorded. `PORTAL_ROUNDS` and `PORTAL_INTAKE` turn the volume down if wanted.

**How to reuse this in another game.** You need: a pool of available players, clubs with a depth chart, and a choice score. Run offers in rounds, let players choose between rounds, and add two limits: a cap on a club's intake after the first round and a cap on offers one player may hold. Those two limits are what spread the offers past the top few players.

---

## 14. The portal draft, with slots

**Problem.** A player nobody offered went back to her school with her one transfer used. The owner first tried a placement rule (she returns only if her school did not replace her; otherwise she goes where she would be best at her position), then replaced it the same evening with a draft.

**Where the idea came from.** The MLB draft: a fixed order, worst first, and a slot value for every pick number so there is nothing to bargain over.

**Files.** `portal_draft` in `engine/transfer_portal.py`, `draft_slot` in `engine/nil_economy.py`.

**How it works.**

1. Runs after the last round of offers, on the players still in the portal.
2. **Order.** Computer programs sorted by prestige, lowest first, the same order in each of 2 rounds (`DRAFT_ROUNDS`). The user's program does not draft.
3. **The pick.** Among players who would start for the program, the one with the highest `overall + 0.08 * (scheme score - 50)`. A program with no such player passes.
4. Each pick gets a number in order. The depth charts move with each pick.
5. **The slot.** `u = (pick - 1) / (picks - 1)`. The slot is what the market (section 9) pays a player of quality `0.70 + (0.20 - 0.70) * u`: the first pick is paid like a player better than 70 percent of the league (`DRAFT_SLOT_TOP`), sliding to 20 percent for the last (`DRAFT_SLOT_LOW`).
6. **The cap.** No slot is more than an eighth of the drafting program's budget (`DRAFT_SLOT_CAP` 0.125).
7. The slot is booked as a commitment of kind "draft" on next season's pay sheet, with no negotiation discount.
8. A player nobody drafts goes back to her school.

**Deterministic.** Fully. No draw at all: order, pick and slot all follow from prestige, rosters and the market curve.

**On the site.** The portal log marks the pick number and the slot, and the move on the player's card says "draft" with the pick and the pay (section 18).

**Measured.** One four game season plus offseason through the app, 204 programs, three versions of the rule:

| Rule | Entries | Moved | Drafted or placed | Start at new program | Went back to school |
|---|---|---|---|---|---|
| Placement rule (superseded) | 627 | 410 | 68 placed | not recorded | 217 |
| Draft, first run | 655 | 633 | 297 drafted (194 in round one) | all 297 drafted | 22 |
| Draft, latest run (with pay by position from need and coach) | 654 | 640 | 310 drafted | all 310 drafted | 14 |

Slots:

| Pick | First draft run | Latest run |
|---|---|---|
| 1 | ₳30,120 | ₳16,880 |
| 2 | not recorded | ₳22,500 |
| 156 | not recorded | ₳8,600 |
| Last | ₳856 (pick 297) | ₳957 (pick 310) |

In the latest run pick 1 was paid less than pick 2 because the weakest program's budget cap bit. The owner accepted that as like baseball, where a team's pool can hold a top pick under slot. In the first run the players drafted first were rated 37 to 40, so the top slots are generous for who is left.

**Limits and not measured.** The owner accepted the high portal volume (640 of 654 moving) as realistic. What that volume does to roster continuity over many seasons was not measured. `DRAFT_SLOT_TOP` and `DRAFT_ROUNDS` turn it down.

**How to reuse this in another game.** You need: a pool of unclaimed players, an order (worst club first), a rule for a legal pick (she would start), and a market curve to read slot values from. Slot by pick number, cap by the club's budget, and skip negotiation. It clears a pool in a way players can predict and it sends the leftover talent to the clubs that need it.

---

## 15. Franchise players

**Problem.** With budgets on a log scale, a smaller program could never hold or land a player well above its usual best.

**Where the idea came from.** The owner, during the run: a program at or under a prestige cutoff may add one each offseason, a booster pays the gap between what the general manager can pay and what the player costs, and it is not NIL budget.

**File.** `engine/nil_economy.py` (`franchise_programs`, `offseason_open`, `franchise_portal_offers`, `franchise_recruit_offers`).

**How it works.**

* **Eligible.** At or under two thirds (`FRANCHISE_CUTOFF`) in the prestige order and also in the order of budgets. Both, because prestige drops after one bad year and a rich program would otherwise slip under the line. Checked again every offseason, both ways. Earlier deals stay.
* **One a year**, by the first route that lands, in the order the offseason runs:
  1. **Keep.** A wanted player of quality 0.80 or better (`FRANCHISE_MIN_Q`) asked for a raise the retention money cannot cover. The general manager keeps paying her current deal and the booster pays the whole raise.
  2. **Portal.** The best portal player of quality 0.80 or better who would be the program's best at her position, with a scheme score of 45 or more (`FRANCHISE_MIN_FIT`), whose price is more than the portal money left. Price: her ask, or 1.10 times the best other offer if that is more (`FRANCHISE_OVER`). The general manager pays what the portal money allows; the booster pays the rest.
  3. **Recruit.** The best recruit on the program's own board with four stars or more (`FRANCHISE_MIN_STARS`) who fits the scheme and whose best offer elsewhere beats the general manager's. The booster raises the offer to 1.10 times that.
* **A booster does not bid on a player who would not come.** No bid if her score for the program would still be more than 4.0 points under her best rival's (`FRANCHISE_REACH`).
* At most 2 boosters chase one player (`FRANCHISE_CROWD`). Programs act in a seeded shuffled order.
* **The money.** The booster's part is stored beside her pay for as long as she stays. It is never in the budget or the spending and never carries over.

**Deterministic.** Order of programs: streams `franchise-portal` and `franchise-recruit`, dynasty, year. Everything else follows from the offers on the table.

**On the site.** The NIL page lists franchise players; each team's money page lists its own; pay tables mark "paid by a booster".

**Measured.** Four game seasons, 204 programs, through the app:

| | Year 1 | Year 2 |
|---|---|---|
| Programs that could add one | 118 | 127 |
| Programs that did | 50 | 38 |
| Kept a player | 24 | 23 |
| Signed from the portal | 14 of 32 bids | 7 of 22 bids |
| Signed as a recruit | 12 of 27 bids | 8 of 37 bids |
| Middle booster payment | ₳110,600 | ₳105,600 |
| Franchise recruits: stars, overall | 4.25, 65.5 | 4.25, 66.4 |
| The same programs' next best recruit | 3.42, 57.2 | 3.88, 64.1 |
| Franchise transfers, overall | 67.1 | 70.7 |
| The same programs' next best transfer | 41.1 | 35 |
| Kept franchise players, overall | 67.8 | 66.9 |

The same offseasons with franchise players switched off:

| | Year 1, off | Year 1, on | Year 2, off | Year 2, on |
|---|---|---|---|---|
| Top 300 recruits taken by the 20 biggest budgets | 24.7% | 22.7% | 20.8% | 23.2% |
| Best 100 portal players taken by the 20 biggest budgets | 23 | 17 | 24 | 23 |
| Five stars outside the top fifth | 18% | 27% | 16% | 19% |

A later single run recorded 26 franchise keeps, 12 franchise transfers and 6 franchise recruits.

**Limits.** The franchise player gives a smaller program one player well above its usual best. On league wide shares its effect is small and inside the noise of a single run: it moved the top 300 share down in one year and up in the other.

**How to reuse this in another game.** You need: an eligibility line that a club can cross in both directions, an outside payer whose money is tracked apart from the budget, a limit of one a year, and a test that the player would plausibly come. It is a designated player rule: a bounded way for small clubs to break their own pay scale once.

---

## 16. Booster star keeps, by prestige tier

**Problem.** Programs above the franchise line had no booster help at all, so their best players who asked for more could only be kept from the general manager's retention money.

**Where the idea came from.** The owner, after the first build: once a season a booster pays the raise that keeps a top program's star. Then tiered by prestige the same evening.

**File.** `engine/nil_economy.py` (`STAR_KEEP`, `STAR_KEEP_TIERS`, `star_keeps`, `offseason_open`).

**How it works.**

* Only for programs above the franchise line.
* Keeps per offseason by place in the prestige order: 0.90 or higher keeps three, 0.80 or higher keeps two, any other program above the line keeps one.
* It fires when a player asks for a raise, the coach wants her (a starter, or quality 0.55 or better) and her quality is 0.80 or better. It is checked before the general manager's own answer, so a top program's first such stars are always kept by the booster and the retention money is left for everyone else.
* The general manager goes on paying her current deal. The booster pays the whole raise, outside the budget.
* She does not leave that offseason for another reason.

**Deterministic.** No draw of its own. It follows the whisperer's order: programs in name order, players best first.

**On the site.** She is labeled "Star kept by a booster".

**Measured.** One four game season plus offseason through the app, 204 programs, one run per rule:

| Rule | Top programs that used it | How |
|---|---|---|
| One keep a program | 15 stars kept | one each |
| Tiered three, two, one (first run) | 17 | 16 once, 1 twice |
| Tiered (latest run) | 13 | 12 once, 1 twice |

**Limits and not measured.** No program used three keeps in either tiered run. How many programs sat in each tier, and how many stars asked at them, was not recorded, so the runs do not show whether the top tier ever needs its third keep.

**How to reuse this in another game.** You need: the same outside payer as section 15, a count per club from a tier table, and a quality bar. It is the big club mirror of the franchise player: retention only, never acquisition.

---

## 17. General managers: ratings, independence, firing, market, moving up

**Problem.** The user set NIL amounts by hand and computer programs split money by fixed shares. Nobody ran the money, so there was nobody to be good or bad at it.

**Where the idea came from.** Football Manager's director of football: a person who acts on her own within a budget, handles transfers and contracts, and is rated for judging ability, judging potential, negotiating and working with young players. Budgeting and booster relations were added for the college money side. As with a director of football, the manager does not run the money but can see what was done and why. The design study also drew on the baseball sim's front office personas.

**Files.** `engine/front_office.py` (the people), `engine/nil_economy.py` (what they do).

**Ratings, and the one job each has.**

| Rating | Where it acts |
|---|---|
| Judging ability | error on her price for everyone past her sophomore year: standard deviation `0.30 * (1 - unit)` |
| Judging potential | the same for freshmen and sophomores |
| Negotiation | a signing costs `1 - 0.12 * unit` of the agreed amount |
| Working with young players | her price on freshmen and sophomores is times `1 + 0.12 * (unit - 0.5)` |
| Budgeting | spending noise `0.015 + 0.07 * (1 - unit)`; `stretch = 1 + 0.25 * (1 - unit)` past a pool |
| Booster relations | 0.08 of the budget score, more after a good year |

Each is drawn around `42 + 0.25 * prestige` with standard deviation 11, held to 25 to 95. A persona (pays for stars, balanced, spreads the money, drawn 3 to 5 to 3) sets the pay exponent and the pool split. A hidden ambition (Beta(2, 2)) sets how much she cares about the size of a job.

**Independence.** The head coach's targeting is unchanged; the general manager only sets the money on each offer, meets or refuses demands, and sets the pay sheet. The user's offers carry no money field. The user's only lever is Fire GM, once a year.

**A season in the books.** `expected = 0.25 + 0.5 * (prestige - 10) / 85`. `target = 50 + 45 * (win rate - expected) + 20 * (win rate - 0.5) - 60 * overspend`. `reputation = 0.8 * old + 0.2 * target`. Ratings: 30 percent chance of a point each under age 50, 15 percent after; from 62, a 30 percent chance to lose one. Starting reputation `40 + 0.2 * prestige`, plus or minus 6.

**Firing by an AI head coach.** One seeded roll per program and year, checked in this order:

| Reason | Condition | Roll under |
|---|---|---|
| Overspent the budget | overspend above 8 percent | 0.55 |
| Kept overspending | above 3 percent, and two such years in the last three | 0.60 |
| Losing seasons | two years in the seat, more than 0.18 short of expected this year and 0.12 last year | 0.40 |
| Boosters stopped giving | budget down more than 30 percent, more than 0.10 short, a year in the seat | 0.25 |
| The new head coach wanted her own GM | a new head coach | 0.08 |

A general manager whose contract ends with a reputation under 42 is let go 60 percent of the time; otherwise she gets 2 to 4 more years. Retirement: none before 62, `0.04 * (age - 61)` a year up to 0.6, certain at 78.

**The market.** Free general managers under 70 plus at least 6 newly generated candidates. A program scores a candidate `overall + 0.35 * reputation - 3 * times fired`, plus or minus 4. A candidate scores a job `(0.4 + ambition) * prestige + 6 * log10(budget)`, plus or minus 6. Each program lists its best 10 and a stable matching (the one the coaching market already used) pairs them. A program never rehires the one it just fired. The free pool keeps its best 40 by reputation.

**Moving up.** A working general manager is a candidate for an opening when her reputation is 58 or more (`GM_MOVE_UP_REP`), she has had 2 seasons at her program (`GM_MOVE_UP_SEASONS`), she is under 62, she does not work for the user, and the opening is at least 0.15 higher in the prestige order (`GM_MOVE_UP_GAP`). Her old seat is filled from the free market in a second pass, and her career shows "moved up".

**Deterministic.** Streams on `vb-frontoffice-v1`: `gm`, key (the person); `gm-grow`, id, year; `fire`, team, id, year; `retire`, id, year; `market`, dynasty, year; `gm-contract`, id, team, year. Creating, firing or replacing a general manager never moves the season's dice. Removing the state from a save and rebuilding gave identical people.

**On the site.** Your general manager's card with ratings, persona, background, record and career, and a Fire GM button on your team page only; the general manager's plan in the offseason hub; front office moves on the NIL page.

**Measured.** Two four game seasons through the app, 204 programs: 6 general managers fired by AI head coaches after the first season and 24 after the second (new head coaches wanting their own, overspending, contracts not renewed, boosters stopping after a bad year), 30 in all, every seat refilled from the market. Your general manager priced three portal offers on her own (₳27,340, ₳11,720 and ₳5,860, whatever amount was sent). Moving up was checked on one made up opening: she left Vanderbilt for the bigger seat, Vanderbilt hired from the market.

**Limits and not measured.** How often general managers move up in a normal run was not measured. Whether a better general manager wins more was not measured. The owner did not want coaches upset with general managers, so that was not built. The one season My Team builder has no general manager.

**How to reuse this in another game.** You need: a small card with five or six ratings, each wired to exactly one number in one formula; a budget for her to work in; a results record; and a stable matching for hiring. Give the user one lever (fire) and a full view of what she did and why. Autonomy plus visibility is what makes her a character and not a settings screen.

---

## 18. Moves recorded on cards

**Problem.** With 640 players changing schools in an offseason, a player's page did not say where she had been.

**Where the idea came from.** The owner accepted the portal volume as realistic and asked that movement be tracked on cards.

**Files.** `PlayerCard.moves` in `engine/player_card.py`, written by `record_portal` in `engine/nil_economy.py`.

**How it works.** Each transfer appends one entry to her card:

| Field | Meaning |
|---|---|
| `year` | the offseason |
| `from`, `to` | the two programs |
| `why` | the reason in plain words ("Wanted more playing time") |
| `how` | `offer`, `draft` or `franchise` |
| `pick` | the draft pick number, or 0 |
| `pay` | the amount booked for her at the new program, or 0 |

The same year and destination is never written twice. The list is saved and loaded with the card and copied onto season players.

**Deterministic.** It is a record. No draw.

**On the site.** The player page lists her moves.

**Measured.** One four game season plus offseason through the app, 204 programs, then the next season's start: all 640 movers carry the move on the next season's roster, and a sample player page shows it.

**How to reuse this in another game.** You need: an append only list on the player and one place in the code where every move is booked. Store why and how, not just where, and the page writes itself.

---

## Every tunable constant

Values read from the code on 30 November 2026.

### Pressure, rush and run stops

| Name | Value | File | What it does |
|---|---|---|---|
| `SCHEME_RUSH_PROFILE` | table in section 1 | `engine/defensive_commitments.py` | each school's weights for 1 to 6 rushers |
| `DEFAULT_RUSH_PROFILE` | 0.10, 0.48, 0.27, 0.11, 0.03, 0.01 | same | weights for a school not in the table |
| lean: pressure bias, aggression, blitz | 1.2, 0.5, 0.20 | same, `rush_call` | the coordinator's own lean |
| lean: situation parts | table in section 1 | same | signed size of each situation |
| authority scale | `0.6 + 0.4 * authority` | same | how fully the staff executes the lean |
| lean limit | 1.6 either way | same | holds the lean |
| tilt steepness, middle | 0.7, 2.5 | same | `exp(0.7 * lean * (n - 2.5))` |
| reason floor | 0.08 | same | smallest part that can be the named reason |
| passing window, run window | 8, 6 | same | plays the coordinator reads |
| log length | 16 | `engine/game_engine.py` | plays remembered per side |
| `adjustment_rate` | `(0.10 + 0.35 * adapt) * (1 - 0.65 * stubborn)`, 0.04 to 0.45 | `engine/defensive_commitments.py` | step toward the target per play |
| hot passing | centre 0.55, width 0.25, 7 yards, divisor 10 | same, `pressure_target` | when passing counts as efficient |
| temperament | 2.2, 2.5 | same | aggression and pressure bias into direction |
| shape | 0.45 at 9 yards or fewer, the opposite at 16 or more | same | short balls bring pressure, deep ones coverage |
| smallest direction | 0.15 | same | a hot offense always moves the call a little |
| run heat | 4 yards, divisor 4, success from 0.5, weight 0.5 | same, `front_target` | when the run counts as working |
| run support | 0.8 | same | coordinator's run support bias |
| front multipliers | 2.5, 1.0, 1.2, floor 0.25, trigger 0.08 | `engine/game_engine.py` | stacked, aggressive, spread fronts after runs |
| `RUSHER_VARIETY` | 0.15 to 0.45 by school, plus 0.10 in a pressure package | `engine/defensive_commitments.py` | chance a different player rushes |
| `COVERAGE_DELTA` | `-0.045`, 0, 0.035, 0.08, 0.135, 0.20 for 1 to 6 | same | completion cost of each rusher count |
| `READ_PENETRATION` | 0.055 | `engine/defensive_losses.py` | added stop chance on a correct run read |
| `SCHEME_RUN_FIT` | `-0.015` to `+0.030` by school and run type | same | school run fit |
| family offsets | `-0.015` to `+0.045` | same | stop chance by run type |
| tactical and lane weights | 0.15, 0.12 | same | front call and lane in the stop chance |
| stop chance limits | 0.015 to 0.25, then 0.015 to 0.30 | same | holds the chance |
| stop depth | 0 to `min(5, 2 + int(4 * edge))` | same | yards lost on a stop |
| `SCHEME_DEEP_HELP` | Drift 0.40, Lockdown 0.30, Swarm 0.30, Shadow 0.15, Rotation 0.10, Fortress 0.05 | `engine/game_engine.py` | chance to run a breakaway down |
| deep help cut | times 0.10 to 0.40 | same | what is left of the extra yards |

### Line play

| Name | Value | File | What it does |
|---|---|---|---|
| base blends | table in section 2 | `engine/front_ratings.py` | derive each rating from existing ones |
| `_POSITION_OFFSETS` | `-16` to `+12` | same | position lean on each rating |
| `_ARCHETYPE_OFFSETS` | `-2` to `+6` | same | archetype lean |
| technique roll | sd 8 | same | personal standout roll |
| lean, style rolls | sd 7 each | same | lineman type |
| per rating noise | sd 4 | same | spread between her ratings |
| rating limits | 10 to 96 | same | holds a derived or grown rating |
| archetype gap | 6 | same | points that make a specialist |
| composite weights | section 2 | same | rating against athletic ratings |
| better style share | 0.70 and 0.30 | same | pass rush composite |
| rush score blend | 0.75 composite, 0.25 school blend | `engine/game_engine.py` | who rushes |
| rush skill blend | 0.6 best, 0.4 group | same | group into one number |
| sack base | 0.12 | same | chance at an even matchup with two rushers |
| `front_rush_par` | 1.15 | same, `V2_ENGINE_CONFIG` | ratio of an even matchup |
| `front_rush_exponent` | 2.6 | same | how steeply a mismatch pays |
| numbers exponents | 0.65 rushers, 0.30 blockers | same | diminishing returns on bodies |
| sack caps | `0.25 + 0.025` and `0.27 + 0.035` per rusher past four; floor 0.02 | same | per snap limits |
| kick type multipliers | 0.60, 1.00, 1.40, 0.70 | same | quick kick, territory, bomb, kick lateral |
| `FORMATION_PROTECTION` | tight 0.85, split 1.00, spread 1.15, heavy 0.80 | same | formation on the sack chance |
| `sack_rate_scale` | 1.1 | same, `V2_ENGINE_CONFIG` | share of the base that is a sack |
| pressure band | `min(0.75, 2.5 * base)` | `engine/defensive_losses.py` | sack plus hurry |
| hurry effect | completion times 0.85 | `engine/game_engine.py` | cost of a hurry |
| run group blend | 0.6 best five, 0.4 the runner or the tackler | same | run contest sides |
| `front_run_base` | 0.110 | same, `V2_ENGINE_CONFIG` | stop chance at an even matchup |
| `front_run_edge` | 0.50 | same | how much a run stop edge moves it |
| tackler weight | `max(0.4, composite / 40)` | same | who makes the tackle |
| `_FRONT_WEIGHTS` | DL 1.4, 1.4, 2.4; OL 2.6, 2.6; small for others | `engine/player_card.py` | line ratings in the overall |
| growth rate | full for own position, half otherwise, cap 96 | `engine/development.py` | yearly gain on line ratings |
| grade group sizes | 4 for pass rush, 5 for the rest | `engine/front_ratings.py` | team line grades |
| `DISRUPTION_WEIGHTS` | sack 3.0, TFL 2.0, stuff 1.0, hurry 0.75, interception 4.0, recovery 2.0, pass defended 1.5, tackle 0.25 | same | disruption score |

### Scouting

| Name | Value | File | What it does |
|---|---|---|---|
| `FOG_RANGE` | 4 to 16 | `engine/scouting.py` | fog per player, rating points |
| `SERVICE_QUALITY` | 0.45 | same | ViperScout's quality |
| `SCALE_BEST` | 0.30 | same | share of fog an elite staff leaves |
| `HEAD_WEIGHT` | 0.6 | same | head coach's share of staff quality |
| coordinator cover | 0.8 | same | position read when no position coach |
| missing coach | 0.3 | same | quality counted for an empty seat |
| `SCOUT_LEVEL_SCALE` | none 1.0, basic 0.8, full 0.5 | same | scouting trips on a recruit |
| report lean, noise | 0.4, 0.6 either way | same | shape of the error |
| potential centre, width | `err / 10`, `0.5 + err / 14` | same | star range |
| `FOG_VERSION` | `vb-fog-v1` | same | stream prefix |

### Development and S&C

| Name | Value | File | What it does |
|---|---|---|---|
| `ENABLED` | True | `engine/dev_stock.py` | False restores the old path |
| `TRAIN_SPAN` | 44 | same | most headroom above the natural path |
| `TRAIN_SKEW` | 1.6 | same | most players modest, a few very trainable |
| `TRAIN_JITTER` | 1.0 | same | per rating spread |
| `ETHIC_DRAW_W` | 0.55 | same | own draw against coachability in work ethic |
| `STOCK_REALISE` | 0.60 to 1.00 | same | share of headroom the stock funds |
| `NATURAL_PER_YEAR` | 15 | same | natural spend expected a year |
| `TEACH_RATE` | 85 | same | size of an elite coach's offer |
| `HEAD_W`, `COORD_W`, `POS_W` | 1.0, 0.8, 0.8 | same | reach by role |
| `OFF_SIDE` | 0.5 | same | coordinator on the other side of the ball |
| `STC_REACH` | 0.6 | same | special teams coach, of a coordinator's reach |
| `OVERLAP` | 1.0, 0.25, 0.10, 0.05 | same | second, third and later teacher of a category |
| `D_FLOOR`, `D_SPAN`, `D_CURVE` | 0.20, 0.70, 1.3 | same | coach grade into teaching quality |
| `PROGRAM_CHANGER_D` | 0.75 | same | least teaching quality for that head coach |
| `FIT_BAND` | 0.6 to 1.3 | same | player by coach by category fit |
| `ETHIC_FLOOR` | 0.3 | same | least work ethic term |
| `REPS_FLOOR`, `GAMES_FULL` | 0.25, 8 | same | playing time term |
| `SUCCESS` | 0.35 base, 0.55 slope | same | chance the teaching took |
| `ATTR_RATE` | 5 | same | coached points on one rating a season |
| `SEASON_RAW_CAP` | 24 | same | coached raw points a season |
| `SEASON_OVR_CAP` | 3.0 | same | coached overall points a season |
| `BOND_BAND` | 0.85 to 1.15 | same | head coach bond |
| `PORTFOLIO`, `HC_LEAN`, `GOVERNING` | tables in section 5 | same | who teaches what, governed by which rating |
| `SC_PORTFOLIO` | strength from fitness 1.0, movement from speed 0.6 | same | what the S&C coach teaches |
| `SC_SEASON_RAW_CAP` | 8 | same | S&C raw points a season |
| `SC_SEASON_OVR_CAP` | 1.0 | same | S&C overall points a season |
| `SC_INJURY_CUT` | 0.18 | `engine/front_office.py` | best case cut in injuries |
| `SC_RECOVERY_CUT` | 0.20 | same | best case cut in weeks out |
| physio curve | power 1.3 | same | rating into effect |
| tenure | `0.55 + 0.15` a season, up to 1.0 | same | effect builds with the same coach |
| S&C rating spread | sd 15 around `42 + 0.25 * prestige` | same | some programs have a poor one |

### Money, general managers and the whisperer

| Name | Value | File | What it does |
|---|---|---|---|
| `BUDGET_MIN`, `BUDGET_MAX` | ₳50,000, ₳20,000,000 | `engine/nil_economy.py` | budget range |
| `W_PRESTIGE`, `W_MARKET`, `W_SUCCESS`, `W_BOOSTERS` | 0.58, 0.14, 0.14, 0.08 | same | budget score weights |
| `MARKET_SCORE` | small 0, medium 0.4, large 0.7, major 1.0 | same | home market |
| `IDENTITY` | 0.06 either way | same | fixed money identity per program |
| `SMOOTH` | 0.5 | same | share of last year's budget kept, log scale |
| `OVERSPEND_CARRY` | 0.10 | same | most an overspend takes off next year |
| `SPEND_PLAN` | 0.95 | same | planned share of budget spent |
| spend rate limits | 0.80 to 1.12 | same | holds the spend rate |
| `PLAYER_CAP` | 0.20 | same | most of a budget one player takes |
| `PAY_FLOOR_W` | 0.003 | same | weight of the weakest player |
| `PERSONAS` k | 5.5, 4.5, 3.2 | `engine/front_office.py` | pay exponent on quality |
| `PERSONAS` split | retention, portal, recruiting: 15/15/12, 12/12/14, 10/10/16 percent | same | offseason pools |
| `MARKET_BINS`, `MARKET_PCT` | 40, 0.75 | `engine/nil_economy.py` | the market a player sees |
| honors and games bumps | 0.05, 0.03, 0.025; 0.02, `-0.05` | same, `standing` | how good she thinks she is |
| `GREED` | 0.95 to 1.20 | same | her ask over the market |
| `CONTENT_RATIO`, `CONTENT_GAP` | 1.35, ₳2,500 | same | when she is content |
| `SEEK_BASE`, `SEEK_SLOPE`, `SEEK_CAP` | 0.02, 0.07, 0.35 | same | chance she asks |
| `LOYALTY_DAMP` (money) | 0.8 | same | loyalty against asking |
| class year on asking | senior 0.7, freshman 0.8 | same | who asks less |
| wanted bar | starter or quality 0.55 | same | whom the coach wants kept |
| `GM_ACCEPT` | 0.75 | same | least GM price, as a share of the ask |
| `KEPT_RETENTION` | 0.6 | same | retention bonus for a kept player |
| GM judgment error | sd `0.30 * (1 - unit)` | same, `gm_price` | how far her price wanders |
| youngsters lift | 0.12 | same | value on freshmen and sophomores |
| `stretch` | up to 1.25 | same | how far past a pool she goes |
| `close_factor` | down to 0.88 | same | negotiation discount on signings |
| money mover offers | 2 a program | same, `gm_money_offers` | GMs chasing money movers |
| recruit offer shares | 0.30, then `0.15 / place` | same | GM's recruiting pool |
| GM rating spread | sd 11 around `42 + 0.25 * prestige` | `engine/front_office.py` | new general managers |
| persona weights | 3, 5, 3 | same | stars, balanced, depth |
| reputation update | 0.8 old, 0.2 target; 45, 20, 60 | same | a season in the books |
| fire thresholds | table in section 17 | same | AI head coach firing |
| renewal | reputation under 42, 0.6 | `engine/nil_economy.py` | contract not renewed |
| retirement | from 62, 0.04 a year, cap 0.6, certain at 78 | `engine/front_office.py` | when people leave the game |
| market scores | `overall + 0.35 * rep - 3 * fired`; `(0.4 + ambition) * prestige + 6 * log10(budget)` | same | hiring preferences |
| market sizes | lists of 10, pool of 40, at least 6 new | `engine/nil_economy.py` | the GM market |
| `GM_MOVE_UP_REP` | 58 | same | reputation to be noticed |
| `GM_MOVE_UP_SEASONS` | 2 | same | seasons before she is noticed |
| `GM_MOVE_UP_GAP` | 0.15 | same | how much higher the new program must be |

### Position value, draft, franchise players and booster keeps

| Name | Value | File | What it does |
|---|---|---|---|
| `POSITION_VALUE` | Zeroback 1.5, Viper 1.3, Halfback, Wingback, Slotback 1.1, Defensive Line 1.0, Offensive Line 0.9, Keeper 0.7 | `engine/nil_economy.py` | base value of a position |
| `POSITION_YEAR` | 0.88 to 1.14 | same | the market's swing for the year |
| `POSITION_PROGRAM` | 0.75 to 1.35 | same | fallback roll when a program has no view |
| `NEED_SLOPE`, `NEED_BAND` | 0.025, 0.80 to 1.35 | same | need from the depth chart |
| empty starting place | 20 overall | same | how a hole in the lineup counts |
| `COACH_SCHEME` | 0.09 a source, at most 2 | same | scheme asks something of the position |
| `COACH_TASTE` | 0.92 to 1.12 | same | the head coach's own taste |
| `DRAFT_ROUNDS` | 2 | `engine/transfer_portal.py` | rounds in the portal draft |
| draft scheme lean | 0.08 a point of scheme score | same | pick ranking |
| `DRAFT_SLOT_TOP`, `DRAFT_SLOT_LOW` | 0.70, 0.20 | `engine/nil_economy.py` | quality the first and last slots are paid as |
| `DRAFT_SLOT_CAP` | 0.125 | same | most of a budget one slot takes |
| `FRANCHISE_CUTOFF` | two thirds | same | programs at or under it may add one |
| `FRANCHISE_MIN_Q` | 0.80 | same | quality bar for a keep, a transfer or a star keep |
| `FRANCHISE_MIN_STARS` | 4 | same | stars for a franchise recruit |
| `FRANCHISE_MIN_FIT` | 45 | same | scheme score she must reach |
| `FRANCHISE_OVER` | 1.10 | same | booster's offer over the best other |
| `FRANCHISE_CROWD` | 2 | same | most boosters chasing one player |
| `FRANCHISE_REACH` | 4.0 | same | how close she must be to choosing the program |
| `STAR_KEEP` | True | same | booster keeps at top programs |
| `STAR_KEEP_TIERS` | 0.90: 3, 0.80: 2, else 1 | same | keeps by place in the prestige order |

### Motivations and the portal

| Name | Value | File | What it does |
|---|---|---|---|
| `BASE` | program size 0.30, home 0.21, playing time 0.20, scheme 0.17, money 0.12 | `engine/motivation.py` | an ordinary player's weights |
| `SHARP` | 2.4 | same | how far one player's weights spread |
| `AWAY_SHARE`, `INDIFFERENT_SHARE` | 0.08, 0.27 | same | home modes |
| home factors | away 0.7, indifferent 0.2, abroad 0.15 | same | home weight by mode |
| `STAR_PT` | 0.80 to 1.25 | same | playing time weight by stars |
| `STAR_PRESTIGE` | 1.25 to 0.80 | same | program size weight by stars |
| `NEAR_FULL`, `NEAR_ZERO` | 100, 1,300 miles | same | home score |
| `AWAY_FULL` | 900 miles | same | when "away" is satisfied |
| `FAR_SCORE` | 30 | same | every school, for a player from abroad |
| `SAME_STATE_MILES` | 60 | `engine/home_miles.py` | distance inside one state |
| `FIT_FULL` | 0.045 | `engine/motivation.py` | fit at which scheme scores 0 or 100 |
| playing time scores | 100; 75 less 8; 42 less 14; 50 less 18; floor 5 | same | depth chart into a score |
| program size blend | 0.30, 0.30, 0.40 | same | prestige, place by prestige, place by budget |
| `STAKES_PT`, `STAKES_SCHEME`, `STAKES_BELOW` | 14, 10, 30 | same | table stakes |
| `CORE_SHARE` | 0.86 | same | the profile's share of a recruit's score |
| `REASON_TILT` | 2.0 | same | weight on what a portal player left over |
| `PT_RATE` | 0.70 | same | yearly chance, playing time |
| `SCHEME_RATE`, `SCHEME_NEW_COACH` | 0.27, 1.8 | same | yearly chance, scheme |
| `HOME_RATE` | 0.16 | same | yearly chance, home |
| `PROGRAM_RATE` | 0.10 | same | yearly chance, a losing program |
| `CARE_POWER` | 1.3 | same | how steeply caring raises a chance |
| `LEAVE_CAP` | 0.60 | same | most any chance can be |
| `LOYALTY_DAMP` (leaving) | 0.6 | same | loyalty against leaving |
| `HOMESICK_FROM`, `HOMESICK_FULL` | 350, 1,250 miles | same | when distance starts to pull |
| class year tables | playing time 0.6, 0.85, 1.0, 0.8; home 1.3, 1.2, 0.7, 0.35 | same | who leaves when |
| at risk floor, high | 0.08, 0.22 | same | "Players who may leave" |
| board distance lean | 1.5, 1.3, 1.1 at 150, 500, 900 miles | `engine/recruiting.py` | programs work the ground near them |
| board need | 0.6, 0.75, 0.9, 1.1 | same | need against the group size |
| `BOARD_FIT_PULL` | 2.5 | same | lean to recruits who fit |
| `HOLD_FOR_STARS` | 5 | same | places held for these recruits |
| first round offers | 4 a program | `api/main.py`, `engine/dynasty.py` | portal round one |
| `PORTAL_ROUNDS` | 4 | `engine/transfer_portal.py` | rounds of offers |
| `PORTAL_INTAKE` | 2 | same | transfers a program goes after past round one |
| `PORTAL_CROWD` | 3 | same | offers a player may already hold |
| `PORTAL_START_BONUS` | 20 | same | lean to a player who would start |
| portal scheme and distance lean | 0.15 a point; 5 within 400 miles | same | target ranking |
| portal offer shares | 0.35, then `0.15 / place` | same | coach's base share of the portal money |

## Open questions

1. **Sack rate.** Sacks are at 15.5 percent of kick passes in the last league run, against 6 to 7 percent of dropbacks in college football, and that run was before the caps were lowered. Is that the rate wanted? A league run with the current caps (0.25 and 0.27) has not been made.
2. **One rusher, 15 sacks.** Should there be a limit per rusher, or should credit spread across the rushers?
3. **Scoring.** Points are down from 40.05 to 36.82 a team a game across the two defensive runs (about 8 percent). Bring it back through the base yards multiplier, or leave it?
4. **Scouting's job.** With real ratings as the default, should computer programs act on their own staff's estimates when they build boards and make portal offers? That would make staff quality matter on the field of play without hiding anything from the user.
5. **Development constants.** Every constant is a first pass and no long save has been measured. The first real dynasty offseason is the one to watch.
6. **Money and talent over time.** Money buys players, players win, winning raises budgets. Prestige regression, the one fifth cap and the franchise player are the brakes. No long replay has been run.
7. **Portal volume.** 640 of 654 portal players moved in the latest run, and the owner accepted that. What does it do to roster continuity and to the one transfer rule over five or ten seasons?
8. **Pick 1 under pick 2.** Accepted as like baseball. Should the weakest programs get a floor on their slot cap so the first pick is never the cheapest of the top few?
9. **Top draft slots.** The first picks were rated 37 to 40 in the first draft run and are paid like players better than 70 percent of the league. Lower `DRAFT_SLOT_TOP`?
10. **Position bases.** Offensive line finished above defensive line in pay with a lower base. Are the base values right, and is the need band (0.80 to 1.35) too wide next to them?
11. **Three star keeps.** No program used three in either tiered run. Is the top tier doing anything?
12. **Franchise player size.** Its effect on league wide shares is inside the noise. If more is wanted the levers are `FRANCHISE_REACH` and `FRANCHISE_MIN_STARS`.
13. **Short seasons.** Every offseason number here is from four game seasons, where prestige is noisy and 97 of 204 head coaches changed. Full seasons are needed before tuning any rate.
14. **The bust rule** in the portal still uses numbers from the old rating scale.
15. **The reasons are stored and not shown.** `pressure_reason` and `front_reason` are on every defensive call and the site does not show them yet.
16. **General managers moving up** was checked on one made up opening. How often does it happen in a normal run?

## About this record (the audit of 30 November)

This record came from an audit of the five topic records against the code, asked for by the owner so the records hold the data and details of each mechanic. No code was changed and no tests or sims were run. Measured results were copied as recorded and nothing was measured again.

**What was added to each record.** A section called "The mechanics in numbers" with the formulas, the constants by name and the stream keys: the pressure and run stop record, the line play record, the scouting and development record, the NIL, general manager and S&C record, and the motivations and franchise players record.

**Where a record and the code disagreed, and what was done.**

* Line play: the record said the per snap sack caps "were raised from 0.23/0.25 to 0.25/0.27". The history is 0.23 and 0.25 before the work, 0.30 and 0.32 during the measurement run, then lowered to 0.25 and 0.27. The record now says so, and says the league rates with the lower caps were not measured. It also said the ratio was "squared to the power 2.6"; it is raised to the power 2.6.
* Pressure and run stops: the run stop base and edge weight it was measured with (0.075 and 0.18) and the sack share (0.75) were changed later the same day (0.110, 0.50 and 1.1). The record now points to the later values.
* Scouting and development: the record said pages show the estimates; real ratings are now the default behind a "Show scout ratings" toggle. It named the line ratings by guessed names and said they did not exist yet; they do, under their real names. It gave the special teams coach a reach of 0.6; the code gives 0.6 of a coordinator's 0.8, which is 0.48.
* NIL, general manager and S&C: "GMs do not poach each other yet" is superseded by moving up. Pay shares, asks and prices now carry a position value the record did not have.
* Motivations: the rule that an unoffered portal player returns to her school, and the placement rule that replaced it (`place_unoffered`, no longer in the code), are marked superseded by the portal draft. "Once a season" for the booster star keep is marked superseded by the tiers. The per program position roll is marked as the fallback behind the depth chart and head coach view. The latest run's slots at picks 156 and 310 and its booster keep counts were added.

**Could not be verified.**

* Which value of `front_rush_par` (1.12 or 1.15) the line play measurement run used.
* Any league rate with the current sack caps.
* The comment above `STAR_KEEP` in `engine/nil_economy.py` still says "once a season"; the tiers below it are what the code does. The comment was left alone because no code was to be changed.
* The site's letter grades for team lines were read from `letter_grade` only; the page that calls it was not opened.

## Added after the record: league rates with the current sack caps

Measured after the record above was written, with the code as it stands (per snap sack caps 0.25 and 0.27). `scripts/pressure_report.py --seasons 2`, seed 2026, 2,460 games, 204 programs, full regular seasons.

| Per team per game | Start of the day | With the higher caps | Now |
|---|---|---|---|
| Sacks | 2.30 | 3.74 | 3.48 |
| Tackles for loss, sacks included | 7.3 | 10.1 | 9.87 |
| Runs stopped for no gain or a loss | 19.4% | 24.7% | 24.7% |
| Points | 40.1 | 36.8 | 37.1 |
| Sack rate on kick passes | not recorded here | 15.5% | 14.4% |

Other rates now: yards per play 4.45, completion 56.0 percent, hurry rate 18.0 percent, yards per carry 4.17, run tackles for loss 5.15 a team game, middle margin 20 points, games decided by 30 or more 21.8 percent.

Teams by the quality of their front, now: the top quarter by pass rush get 4.39 sacks a game and the bottom quarter 2.35. The top quarter by run stop stop 27.6 percent of runs and the bottom quarter 21.7 percent.

The biggest single games still reach 10 to 12 sacks for one player.

A test also found that the scouting view worked out a lineman's overall without her line play ratings, so it read lower than her card. `scouting.overall_from` now uses the same weights as the card.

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

Measured results with the fix: one full season is being simulated; the numbers will be added here.

## Added after the record: the S&C coach as the line coach, and S&C careers

This section was added after the audit above. It follows the same layout as the topic records. The full after action record is [aar_2026-11-30_sc_coach_lines_and_careers.md](aar_2026-11-30_sc_coach_lines_and_careers.md).

### What it solves

Line play ratings (pass block, run block, run stop, pass rush technique, pass rush strength) decide sacks and run stops, but nothing in a program was responsible for making a line better. The S&C coach taught every player the two physical categories and nothing else, and she had no career: she was hired, renewed or replaced, and never moved. Now her work sets most of what the linemen gain, and she can be hired by a bigger program or into a coaching job.

### Where the files are

* `engine/front_office.py`: the line play rating, her career record and her name in the profession.
* `engine/dev_stock.py`: the line pass in `sc_player`, the staff's smaller voice in `allocate`, `sc_line_summary`.
* `engine/sc_careers.py` (new): S&C coaches in the coaching carousel.
* `engine/nil_economy.py`: the S&C market (`_fill_sc_vacancies`, `_sc_turnover`), guards on the GM market.
* `engine/dynasty.py`: books her line work and her program's injuries after development, and runs `sc_careers.run` after the coaching portal has matched.
* `stats_site/router.py`, `stats_site/templates/nil/team.html`, `nil/league.html`, `college/team.html`, `college/coach.html`: the site.
* `scripts/sc_line_check.py`, `scripts/sc_career_check.py`: the measurements below.
* `tests/test_sc_lines_and_careers.py`: 11 tests.
* `engine/game_engine.py` was not touched. The contests read the same ratings as before.

### The line play rating

`SC_RATINGS` is now fitness, speed, physio and `line_play`, each 25 to 95. A coach from before the rating existed gets hers the first time it is read (`front_office.sc_line_play`), stored on her card:

`line_play = clamp(0.55 * fitness + 0.45 * gauss(52, 16))`, drawn on the stream `vb-frontoffice-v1:sc-line:<her id>`.

So the same coach always has the same number, a strong fitness coach tends to be a good line teacher, and the two can still differ. New S&C coaches are given theirs the same way after their other draws, so no existing draw moves. In a league of 40 generated S&C coaches the rating ran from 29 to 78 with a mean of 52.5. It grows with the other three ratings (a 25 percent chance of a point a season under age 52). Her overall is now the mean of four ratings.

### The line pass (how she teaches the lines)

Each offseason, after natural growth and the staff's teaching, `sc_player` runs her existing physical pass for every player and then a line pass for linemen only:

* Offensive Line: `pass_block`, `run_block`. Defensive Line: `pass_rush_technique`, `pass_rush_strength`, `run_stop` (`LINE_ATTRS`). She does not teach an offensive lineman to rush or a defensive lineman to block; that would spend the player's finite development on ratings she never uses.
* Her quality: `d = d_of(unit(line_play)) ** SC_LINE_CURVE`, with `SC_LINE_CURVE = 1.5`. `d_of` is the staff's own curve, so a line play rating under about 39 gives zero. Rating 55 gives about 0.11, and rating 88 or better gives the full 1.0. The extra curve makes the best stand well clear of the ordinary.
* Her offer to one lineman: `TEACH_RATE (85) * d * SC_LINE_INTENSITY (1.0) * (number of line ratings / 2) * fit * coachability * work ethic term * playing time term * tenure`. Fit is a stable draw in 0.6 to 1.3 per player and coach (stream `vb-devstock-v1:sc-fit:<player>:<coach>:line`). Coachability is the player's profile value for blocking (offensive line) or defense (defensive line). Tenure is the existing `sc_tenure_factor` (0.70, 0.85, then 1.0 from the third offseason).
* There is no lottery on whether her teaching took, unlike the staff's categories. She has the linemen every day, so her work always lands, scaled by the terms above.
* Limits: at most `SC_LINE_ATTR_RATE = 5` points on one line rating and `SC_LINE_SEASON_RAW_CAP = 12` line points a lineman in one offseason, shared fairly between the ratings when the limit binds; never more than the player's development stock has left; never past 99.
* Ceilings: each rating keeps its lifetime trainable ceiling from the stock model. An elite S&C coach can go up to `SC_LINE_EXTRA_ROOM = 6` points past it, scaled by `d`, so an average one finds about 0.7 of a point there and a poor one none.
* Whole points land by a seeded round (stream `vb-devstock-v1:sc-line-round:<player>:<season>`). The points are recorded on the player's ledger (`last.sc_line` for the offseason, `sc_line` for her career) and in the category totals the player page already shows.
* For a lineman, pass rush strength no longer rides in her physical pass. It belongs to the line pass.

A poor S&C coach adds nothing. No part of this ever lowers a rating.

### How this sits with the position coaches (the choice, and why)

The owner's intent is that the S&C coach is the main driver for the lines. The choice made: keep the offensive line coach, the defensive line coach, the coordinators and the head coach as teachers of a lineman's own line ratings, but as a small voice. In `allocate`, what the staff would have put on a lineman's own line ratings is multiplied by `STAFF_LINE_SHARE = 0.20`. Everything else those coaches teach a lineman (tackling, awareness, power, hands) is unchanged, and so is everything they do for other positions.

Why not remove their line teaching entirely: a program with a poor S&C coach would then have no way at all to develop a line beyond natural growth, and the position coach's portfolio in the model would have a hole in it. Why not leave it whole: then the S&C coach would be added on top, the league's line ratings would rise every year, and the position coach would still be the larger voice. One fifth was the value at which the league average came out level with the old path (see the league check).

One consequence to know: a program with a poor S&C coach now builds its lines more slowly than it did before this change, because the staff's voice is smaller and she adds nothing. No player gets worse, but the cost of a poor S&C coach is real.

`dev_stock.SC_LINE_ENABLED = False` restores the old path exactly (used by the league check).

### Measured: line growth and the starting line

`python scripts/sc_line_check.py 40 4 7`: 40 generated programs, 1,440 players, four offseasons. Seniors graduate and freshmen arrive each year, so by the fourth offseason every player was raised by the same staff. The three runs start from the same rosters and coaching staffs and differ only in the S&C coach (all four ratings poor, near 31; average, 55; elite, near 90).

Points a lineman gains a year on each of her own line ratings, mean of the four offseasons. Each cell is total (from the S&C coach / from the rest of the staff / natural growth).

| Rating | Poor S&C | Average S&C | Elite S&C |
|---|---|---|---|
| OL pass block | 1.70 (0.00 / 0.30 / 1.40) | 2.61 (0.94 / 0.28 / 1.40) | 5.50 (3.89 / 0.24 / 1.36) |
| OL run block | 1.69 (0.00 / 0.27 / 1.42) | 2.63 (0.95 / 0.26 / 1.42) | 5.51 (3.90 / 0.23 / 1.39) |
| DL pass rush technique | 1.66 (0.00 / 0.31 / 1.36) | 2.60 (0.96 / 0.28 / 1.35) | 5.04 (3.48 / 0.25 / 1.31) |
| DL pass rush strength | 1.73 (0.00 / 0.25 / 1.48) | 2.81 (1.11 / 0.23 / 1.48) | 5.03 (3.39 / 0.19 / 1.46) |
| DL run stop | 1.72 (0.00 / 0.33 / 1.40) | 2.66 (0.97 / 0.30 / 1.39) | 5.07 (3.46 / 0.26 / 1.35) |

The other two ratings on each side (an offensive lineman's pass rush and run stop, a defensive lineman's blocking) are not hers and grew the same in all three runs, about 1.2 to 1.3 a year, except that an offensive lineman's pass rush strength still rides in her physical pass as it did before (1.54 poor, 2.10 average, 2.13 elite).

Share of the coached line points (natural growth left out):

| | Poor S&C | Average S&C | Elite S&C |
|---|---|---|---|
| Offensive line: S&C / rest of the staff | 0 / 100 percent | 78 / 22 percent | 94 / 6 percent |
| Defensive line: S&C / rest of the staff | 0 / 100 percent | 79 / 21 percent | 94 / 6 percent |

The starting line, mean over the 40 programs: the pass block and run block composites of the best five offensive linemen and the pass rush and run stop composites of the best four defensive linemen (`front_ratings.pass_block_composite` and the others). At the start: pass block 48.8, run block 48.5, pass rush 52.0, run stop 52.7.

| After offseason | S&C | Pass block | Run block | Pass rush | Run stop |
|---|---|---|---|---|---|
| 1 | Poor | 50.9 | 50.5 | 53.4 | 54.3 |
| 1 | Average | 51.4 | 51.1 | 54.3 | 54.9 |
| 1 | Elite | 53.4 | 53.2 | 55.9 | 56.4 |
| 2 | Poor | 51.6 | 51.2 | 54.5 | 55.7 |
| 2 | Average | 52.5 | 52.2 | 55.8 | 56.7 |
| 2 | Elite | 55.7 | 55.2 | 58.1 | 58.9 |
| 3 | Poor | 51.4 | 50.7 | 53.4 | 55.7 |
| 3 | Average | 52.5 | 52.0 | 54.8 | 56.8 |
| 3 | Elite | 56.1 | 55.5 | 57.7 | 59.4 |
| 4 | Poor | 51.5 | 51.0 | 53.5 | 55.5 |
| 4 | Average | 52.6 | 52.3 | 54.8 | 56.5 |
| 4 | Elite | 55.8 | 55.8 | 57.5 | 58.7 |

So after the second offseason an elite S&C coach's starting line is 3.2 to 4.1 points better than a poor one's on every measure, and 2.2 to 3.2 better than an average one's, and it stays there. A second seed (`40 4 11`) gave the same gaps after four offseasons: 4.1, 4.4, 3.8 and 3.4 over a poor one. For scale, the spread between programs' starting lines from recruiting alone is about 9 points (one standard deviation), so an elite S&C coach is worth a little under half of that spread. Recruiting still matters more than coaching; she is the largest single coaching effect on a line.

### Measured: the league average does not inflate

The same script runs the league with every program's own generated S&C coach, under the old path and the new one, for six offseasons. Mean rating of all linemen, and the mean starting line:

| After 6 offseasons | OL pass block | OL run block | DL technique | DL strength | DL run stop | Starters: pass block, run block, pass rush, run stop |
|---|---|---|---|---|---|---|
| Old path | 43.72 | 44.82 | 44.20 | 40.15 | 45.24 | 51.4, 51.6, 53.9, 54.8 |
| New path | 43.77 | 44.92 | 44.07 | 40.20 | 45.24 | 51.4, 51.6, 54.0, 54.8 |

The largest difference is 0.13 of a point. The second seed gave differences of 0.22 or less. The spread between programs was unchanged (8.8, 9.7, 8.8, 8.4 against 8.8, 9.5, 8.8, 8.4). The rule moves line development from the staff to the S&C coach and from programs with poor S&C coaches to programs with good ones; it does not add any to the league.

### Her career record and her name

`dynasty.advance_season` books one row a year on her card after development (`front_office.record_sc_lines`): the year, the program, the points a player her line pass landed on each line rating for offensive and defensive linemen, the points a lineman in all, and the program's injury count beside the league mean when a tracker is present. Twelve rows are kept.

Her name in the profession (`front_office.sc_reputation`), 0 to 100, with nothing random in it:

`0.60 * q + 8.0 * min(3.5, line points a lineman, mean of her last three years) + 1.5 * min(6, seasons) + 4.0 * injury edge`

where `q = (2 * line_play + fitness + speed + physio) / 5` and the injury edge is how far her programs' injuries ran under the league mean over her last three years, as a share, from minus 1 to 1. In the 60 program run below, working S&C coaches ended between 36 and 84 with a middle of 67.

### Moving up as an S&C coach

The S&C seat now has a market of its own (`nil_economy._fill_sc_vacancies`), built like the GM market. When a seat opens (retirement, or a contract not renewed), the candidates are free S&C coaches (those not renewed stay in `sc_pool`, up to 30), newly generated ones, and working S&C coaches with a name of at least `SC_MOVE_UP_REP = 62` and `SC_MOVE_UP_SEASONS = 2` seasons at their program, for seats at programs at least `SC_MOVE_UP_GAP = 0.15` higher in the prestige order. Programs rank candidates by overall plus 0.35 times name plus a draw of 4 either way; candidates rank programs by prestige plus a draw of 6 either way; the portal's stable matching settles it. The seat she leaves is filled in a second pass from free coaches. A program does not rehire the one it just let go. The human's S&C coach is not hired away. Draws are on `vb-frontoffice-v1:sc-market:<seed>:<year>:<pass>`. Moving resets her tenure with the new program, so a program that hires a proven S&C coach still waits two offseasons for her full effect.

### Moving into coaching

`engine/sc_careers.py`, run by `dynasty.run_coaching_offseason` right after the coaching portal has matched and before the staffs are stored:

1. Seats: every seat the portal just filled with a newcomer (a generated coach or a free agent), not at the human's program, in a role she can take.
2. Candidates: working S&C coaches, not the human's, aged 58 or under, with two seasons at their program, who want a coaching job (`SC_WANTS_COACHING = 0.40`, drawn once from her id) and meet the bar:

| Job | Name needed | Seasons as S&C needed | How far below her own program the job may be |
|---|---|---|---|
| Offensive or defensive line coach | 66 | 3 | 10 prestige points |
| Offensive or defensive coordinator | 74 | 5 | 25 |
| Head coach | 82 | 8 | any |

   She is offered the coordinator job on the side of the line she did more for (offense for offensive lines, defense for defensive lines).
3. She becomes a coach card (`sc_to_coach`), deterministic from her id: development `0.65 * line_play + 0.35 * fitness`; rotations `0.5 * fitness + 0.5 * physio`; composure half a normal draw and half physio; leadership `0.6 * a normal draw + 0.4 * (25 + 0.7 * name)`; instincts a normal draw less 6; recruiting a normal draw less 4. Her record as a coach starts at zero seasons, her market reputation as a coach starts at her S&C name, and her S&C career is stored on the card (`career_development["sc_career"]`), so it saves and loads with her. Her trade is line position coach, so a first coordinator job carries the same unfamiliar role discount any promoted position coach gets.
4. The program scores her with the portal's own `_team_score_coach`, plus 4 if she is its own S&C coach. She is a candidate for the seat only if she outscores the newcomer who holds it. Stable matching settles contested seats. At most one move for every 25 programs a year (`SC_MOVES_PER_TEAMS`).
5. She takes the seat with a normal contract. The newcomer is dropped (she was never announced). The hire is recorded in `portal_hires` with reason `sc_move` and previous role `sc`, and in the year's `sc_moves`. Her old seat is refilled at once from the S&C market, and the new S&C coach is not booked for the season she did not work.

After that she is a coach like any other, and the existing carousel can make her a coordinator and a head coach.

`python scripts/sc_career_check.py 60 14 7`: a 60 program dynasty, 14 offseasons, no games played (records drawn from prestige).

| | Count | A year |
|---|---|---|
| S&C coaches hired into coaching jobs | 12 | 0.9 |
| of which defensive line coach | 5 | |
| of which offensive line coach | 2 | |
| of which offensive coordinator | 4 | |
| of which defensive coordinator | 1 | |
| of which head coach, straight from S&C | 0 | |
| S&C coaches hired away by a bigger program | 33 | 2.4 |

Examples from the run: an S&C coach with 4 seasons and a name of 83 at a prestige 88 program became defensive line coach at a prestige 92 program; one with 5 seasons and a name of 83 became offensive coordinator at a prestige 75 program; one moved up from a prestige 59 program to a prestige 86 program as S&C coach. The same seed gave the same moves twice. Every program had exactly one S&C coach and one general manager after every offseason.

### General managers and coaches never cross (what was found)

The existing code already kept the two apart, by construction and not by a check. The GM market (`_fill_vacancies`) drew only from `gm_pool`, from working GMs and from `new_gm`. The coaching portal took only coach cards from staffs, generated coaches and graduating players. The S&C seat was filled only by `new_sc`. Nothing put a coach or an S&C coach into a GM pool or a GM into a staff. There was no bug to fix.

Because S&C coaches now do cross into coaching, the rule is now enforced: `front_office.is_gm` and `is_sc` check a card's kind and id; the GM market drops anything that is not a GM card; the S&C market and `sc_careers.candidates` take only S&C cards; `sc_to_coach` refuses anything else. A test puts an S&C card in the GM pool and a GM card in the S&C pool and confirms neither is ever hired. There is no path from any coach to a GM seat.

### Deterministic, and old saves

* Nothing here draws from the season's main rng. `sc_careers.run` and the S&C market use `stable_rng` and `srng` streams keyed on the dynasty name, year, program and her id. A test confirms the caller's rng state is unchanged by a move.
* Old saves load unchanged. An S&C card with no line play rating, no record and no `wants_coaching` gets each on first use, the same every time. `nil_state` gains `sc_pool` and `sc_alumni` on first use. Old "sc" events still read on the NIL page.
* A dynasty continued from an old save will not match what the old code would have done next for its S&C seats: replacements now come from the market, and overall (used for renewal) now counts line play.

### What the site shows

* Team money page (`/stats/nil/<session>/team/<team>`): her line play rating with the other three; a paragraph saying she is the line coach in all but name with her last line, for example "Lines: pass block up 3.1 and run stop up 1.4 a player last offseason"; her seasons and her name out of 100; "Her lines, year by year" (each rating, both lines, injuries beside the league); and her career by program with how she arrived and left.
* Team page, front office: the same one line under her name.
* NIL page, front office moves: "X, strength and conditioning coach at A, became offensive line coach at B."; "X moved up from A to be strength and conditioning coach at B."; who left a seat and why; who was hired.
* Coach page: a coach who was an S&C coach has "Before coaching: strength and conditioning" with her seasons, her programs, what her linemen gained and her lines by year, and her background reads "Former strength and conditioning coach".

### Constants

| Constant | Value | Where | Meaning |
|---|---|---|---|
| `SC_LINE_FITNESS_W` | 0.55 | front_office | weight of fitness in a derived line play rating |
| `SC_LINE_DRAW` | 52, 16 | front_office | mean and spread of the personal draw |
| `STAFF_LINE_SHARE` | 0.20 | dev_stock | the rest of the staff's voice on a lineman's own line ratings |
| `SC_LINE_INTENSITY` | 1.0 | dev_stock | her line teaching intensity |
| `SC_LINE_CURVE` | 1.5 | dev_stock | power on her teaching quality |
| `SC_LINE_ATTR_RATE` | 5 | dev_stock | most points on one line rating in an offseason |
| `SC_LINE_SEASON_RAW_CAP` | 12 | dev_stock | most line points a lineman in an offseason |
| `SC_LINE_EXTRA_ROOM` | 6 | dev_stock | points past a lineman's ceiling an elite one can reach |
| `SC_REP_RATING_W`, `SC_REP_LINE_W`, `SC_REP_LINE_MAX`, `SC_REP_SEASON_W`, `SC_REP_SEASON_MAX`, `SC_REP_INJURY_W` | 0.60, 8.0, 3.5, 1.5, 6, 4.0 | front_office | her name in the profession |
| `SC_MOVE_UP_REP`, `SC_MOVE_UP_SEASONS`, `SC_MOVE_UP_GAP`, `SC_POOL_KEEP` | 62, 2, 0.15, 30 | nil_economy | the S&C market |
| `SC_COACH_BAR` | 66 and 3; 74 and 5; 82 and 8 | sc_careers | name and seasons for line coach, coordinator, head coach |
| `SC_WANTS_COACHING`, `SC_COACH_MAX_AGE`, `SC_SETTLED_SEASONS` | 0.40, 58, 2 | sc_careers | who is a candidate |
| `SC_STEP_DOWN` | 10, 25, any | sc_careers | how far below her program a job may be |
| `SC_MOVES_PER_TEAMS`, `SC_OWN_PROGRAM_BONUS` | 25, 4.0 | sc_careers | league cap, and a program knowing its own |

### What was checked

* `tests/test_sc_lines_and_careers.py` (11 tests), `tests/test_scouting_dev_stock.py`, `tests/test_front_ratings.py`, `tests/test_motivation.py`: 38 passed. The full suite was not run, as instructed.
* `scripts/sc_line_check.py` on two seeds, `scripts/sc_career_check.py`, and the existing `scripts/sc_coach_check.py` (her physical work and injury effect read as before).
* The pages were rendered in a test: team money page, team page, NIL page and coach page.

### Limits and open questions

* The size of the effect in a game was not measured. The sack contest in `engine/game_engine.py` was being changed by someone else, so no season was simulated. What is measured is the ratings and composites the contests read: about four composite points for the starting line. Whether that is enough to make a good offensive line a difference maker on the field depends on how steeply the contests reward a composite point, which is that other work.
* An elite S&C coach is worth a little under half of the recruiting spread between programs. If the owner wants her to matter more, the dials are `SC_LINE_EXTRA_ROOM` and `SC_LINE_ATTR_RATE` (with `STAFF_LINE_SHARE` lowered to keep the league level).
* No S&C coach went straight to head coach in the measured run; the bar (8 seasons, name of 82) is high on purpose. She reaches head coach through the carousel after coaching.
* The check script draws win and loss records from prestige and has no injury tracker, so the injury part of her name was only exercised in tests.
* The human player has no control over her own S&C coach yet (no hire or fire button), and her S&C coach is never hired away. That is unchanged.
* S&C coaches have no pay. If the staff budget should include her, that is a separate piece of work.
* The carousel has no page of its own on the stats site; coaching moves by S&C coaches are listed with the front office moves on the NIL page.

## Lifer head coaches

Added 1 December. See [aar_2026-12-01_lifer_head_coaches.md](aar_2026-12-01_lifer_head_coaches.md) for the full mechanic. In short: ten or more seasons in a row as head coach at one program gives a lift of 0.9 percent, growing by a fifth each season to a 5.5 percent cap at twenty seasons (`engine/lifer.py`: `LIFER_YEARS` 10, `LIFER_FLOOR` 0.009, `LIFER_GROWTH` 1.20, `LIFER_CAP` 0.055, `LIFER_JITTER` 0.80). It multiplies game day instincts, leadership and composure, the development bond, and adds to player retention for reasons other than money. Seeded on coach, program, season and area. Success does not matter. Taken from the bond annuity in the owner's tennis game, without its age rule or its link to success.

| Seasons | Ceiling | Game day, development, retention |
|---|---|---|
| 10 | 0.90% | 0.90%, 0.90%, 0.90% |
| 11 | 1.08% | 0.90%, 1.01%, 0.95% |
| 12 | 1.30% | 1.21%, 1.06%, 1.14% |
| 13 | 1.56% | 1.43%, 1.39%, 1.33% |
| 14 | 1.87% | 1.66%, 1.74%, 1.61% |
| 15 | 2.24% | 2.12%, 1.82%, 2.18% |
| 16 | 2.69% | 2.56%, 2.39%, 2.51% |
| 17 | 3.22% | 2.71%, 2.86%, 3.08% |
| 18 | 3.87% | 3.43%, 3.30%, 3.83% |
| 19 | 4.64% | 3.83%, 4.63%, 3.86% |
| 20 | 5.50% | 4.64%, 4.45%, 4.58% |

## Coaching pools, extensions, booster gap fills and promotions

Added 1 December. Full mechanic, sources and measurements: [aar_2026-12-01_coaching_pool_extensions_promotions.md](aar_2026-12-01_coaching_pool_extensions_promotions.md). Code: `engine/coach_money.py`, with hooks in `engine/coaching_portal.py` (renewals, pursuit, the internal first look, the pay filter on the match), `engine/dynasty.py` (`run_coaching_offseason`), `engine/position_staff.py` (`salary_cap`) and `api/main.py` (start of season). State: `nil_state["coach_money"]` and `career_development["money"]` on each coach card, plain JSON; saves without them start empty.

**What it solves.** Coach pay did not follow program size (the best head coach made under ₳4,000,000) and contracts had no link to success. Now pay follows a pool set by prestige, asks follow a market, and success extends contracts and builds assistants' appeal.

**How it works, in order each offseason.** (1) The first time only, every program's starting pool is set and the opening staffs are priced from it. (2) This year's pools: halfway on a log scale toward what the program's place in the prestige order calls for, never below the start. (3) The market is built from every contract. (4) Head coaches' extensions for last season are applied, with the raise. (5) Contracts tick down; each assistant's annuity takes the season. (6) Renewals are priced at the market ask; head coaches can be kept by a booster, others go to the market if their program cannot pay. Sitting head coaches can be pursued. (7) Every open seat gets the internal first look, then the portal match runs with programs only ranking coaches they can pay; a pursued head coach's program may counter; seats opened by departures get the first look too. (8) Every new deal the carousel signed is priced.

**Deterministic.** Asks: `stable_rng("vb-coach-money-v1:ask:<dynasty>:<coach>:<role>:<year>")`. Internal scores: `stable_rng("vb-internal-v1:<year>:<team>:<role>")`. Nothing draws from the carousel's stream.

**Constants.**

| Constant | Value | Meaning |
|---|---|---|
| `POOL_MIN`, `POOL_MAX` | ₳3,500,000, ₳32,000,000 | pool at score 0 and 1 |
| `POOL_W_PRESTIGE`, `POOL_W_MARKET` | 0.80, 0.20 | weights of the place in the prestige order and the market |
| `POOL_IDENTITY` | 0.5 | share of the NIL money identity used |
| `POOL_SMOOTH` | 0.5 | share of last year's pool kept (log scale) |
| `PRESTIGE_LO`, `PRESTIGE_HI` | 20, 80 | raw prestige read as 0 to 1 for caps that know only prestige |
| `ROLE_SHARE` | HC 0.45, OC 0.10, DC 0.10, ST 0.05, position 0.035, S&C 0.03 | share of the pool per seat |
| `ROLE_STRETCH` | 1.25 | most over a seat's share a program pays |
| `ROOM_FLOOR` | 0.80 | a seat's cap never falls under this share of its share |
| `PAY_FLOOR` | 0.60 | least a program pays anyone in a seat, as a share of its share |
| `OPEN_Q` | 0.60 to 1.10 | opening contracts, share of the seat's share by standing |
| `GREED` | 0.92 to 1.12 | ask around the market price |
| `MARKET_MIN_N` | 8 | contracts needed in a group for a market curve |
| `EXT_CONF_OR_BOWL`, `EXT_PLAYOFF` | 1, 1 | extension years |
| `EXT_DEEP` | semifinal 2, final 3, title 5 | deepest round, counted once |
| `EXT_MAX_LEFT` | 8 | most years left after extensions |
| `EXT_RAISE` | 0.05 | least raise with an extension |
| `BOOSTER_TIERS` | top tenth 1.00, 75 to 90 percent 0.60, 50 to 75 percent 0.35 | booster reach as a share of the head coach seat's limit |
| `COUNTER_PREMIUM` | 1.10 | price to keep a pursued head coach |
| `PURSUIT_REP`, `PURSUIT_SEASONS`, `PURSUIT_GAP` | 62, 2, 8 | who can be pursued, and by whom |
| `ANNUITY_RATE` | OC and DC 1.0, ST 0.75, position 0.5 | deposit by kind of job |
| `ANNUITY_GROWTH` | 0.10 | balance growth a season |
| `ANNUITY_SUCCESS`, `ANNUITY_BONUS` | 1.0; conference 0.5, playoff 0.5, title 1.0 | deposit additions |
| `APPEAL_SCALE`, `APPEAL_CAP`, `APPEAL_HOT` | 0.8, 10, 6 | appeal points |
| `INTERNAL_MARGIN`, `INTERNAL_PCT`, `INTERNAL_MIN_YEARS` | 4, 0.75, 1 | the internal first look bar |

**Measured (205 programs, six offseasons, records drawn from prestige).** Middle head coach pay from ₳2.9 million in the bottom prestige quarter to ₳9.3 million in the top in the sixth year, the best paid ₳17.0 million; coordinators ₳0.33 million to ₳3.29 million (middle ₳1.20 million); pools 1.17 times their start on average; 138 extensions (96 of one year, 6 of seven); 89 booster gap fills; 212 internal promotions against 2,499 outside hires; 148 coordinators became head coaches with the annuity against 52 without.

**Reusing it.** The pool and market pieces need only a prestige order, a market score and a list of contracts with a standing for each holder. The extension rule reads a season record with conference, bowl and playoff flags. The annuity needs a season success score from 0 to 1.

**Open.** Head coach churn from the existing firing rule is high; pursuit of sitting head coaches is rare; the old season hire endpoint does not check the pool.


## The coaching ladder

Added 1 December. Full mechanic, formulas and measurements: the last section of [aar_2026-12-01_coaching_pool_extensions_promotions.md](aar_2026-12-01_coaching_pool_extensions_promotions.md). Code: `engine/coach_ladder.py`, called from `run_coaching_match` in `engine/coaching_portal.py` and from `Dynasty.run_coaching_offseason`; the coach page in `stats_site/templates/college/coach.html` with `_coach_profile` in `stats_site/router.py`.

**What it solves.** Sitting head coaches were almost never hired away, and head coach churn came from a flat firing rule (under .350 after three seasons, at any program). Now the carousel is a ladder: small programs develop coaches and lose them upward, destinations keep theirs.

**Where the idea came from.** The owner's description of the real carousel: a tiered ladder of proving grounds (position coach, small program head coach), launchpads (mid tier head coach, power coordinator) and destinations (top tier head coach), with four tracks (stair step, hybrid climb, power coordinator to head coach, lateral step down).

**How it works, in order each offseason.** (1) Every coach's card gets a row for the season just played, with expected wins: the average win share that season of the programs nearest hers in the prestige order before the season. (2) Head coaches are fired only against that expectation, after three seasons at the program. (3) Programs on the upper rungs that are under expectation may let their head coach go to upgrade. (4) Destination coordinator seats may look down at small program head coaches (the lateral step down). (5) Every open head job, biggest rung first (rung = place by coaching pool), pursues the best sitting head coach below it by its usual score plus her ladder value (overachievement, breakthroughs, record, name) or a destination coordinator on her appeal; her program may match; she may stay for her ties; her seat is searched in turn. (6) The staff's first look and the portal fill what is left, as before. Destinations renew their head coaches when deals end.

**Deterministic.** Stable streams keyed `vb-coach-ladder-v1:<step>:<year>:<team>[:<coach or role>]`; nothing draws from the carousel's stream.

**Constants.** `TIER_LAUNCHPAD` 0.50 and `TIER_DESTINATION` 0.85 (rungs); `PEER_SHARE` 0.10 (neighbours for expectation); `OVER_SCALE` 60, `RECORD_SCALE` 15, `REP_SCALE` 0.25, `BREAKTHROUGH` title 10, final 7, semifinal 5, playoff 4, conference 4, bowl 1.5, `RECENCY` 1, 0.6, 0.3 (ladder value); `HOT_BAR` 2; `POACH_SEASONS` 2, `POACH_PLACE_GAP` 0.15, `POACH_TRIES` 3, `POACH_RAISE` 1.25; `POWER_COORD_APPEAL` 4, `POWER_COORD_STAR` 9; `INSIDE_MARGIN` -4; `STAY_MATCHED` 0.55, `STAY_TIER` 0.20, `STAY_PLACE` 0.40, ties 0.30 (lifer), 0.15 (own school), 0.15 (content); `LATERAL_CHANCE` 0.25, `LATERAL_PLACE_GAP` 0.40, `LATERAL_PAY` 1.10, `LATERAL_ACCEPT` 0.60; `UPGRADE_UNDER` -0.05, `UPGRADE_EXTRA` 10, `UPGRADE_CHANCE` 0.5; `DEST_RENEW_YEARS` 4; `FIRE_GAP` 0.12, `FIRE_LAST_GAP` 0.05, slow firing after 4 seasons at 0.05 under, three times in ten.

**Measured (205 programs, six offseasons, records drawn from prestige).** Sitting head coaches hired away: none before, 56 after (about 11 a year from the second offseason), 43 of them up a rung. Head coach hires: 914 before, 322 after. Fired: 865 before, 22 after plus 7 upgrades. Lateral step downs 11, hybrid climbs 22, coordinators from destination programs straight to head jobs 22. Tenure in the sixth offseason by prestige quarter: before 0.18, 0.04, 0.02, 1.96; after 1.82, 1.78, 1.53, 2.92.

**What the site shows.** The NIL page lists every hire away ("X left Y for Z") with its track and rungs. The coach page is a career profile: bio strip, season by season table grouped by school with subtotals, expected against actual wins, unit ranks for assistant seasons, notes on each move, and a moves feed.

**Reusing it.** The ladder needs a resource order (the pool), a prestige order before each season, season records with postseason flags and a scoring function for candidates. The neighbour expectation works in any league with enough teams.

**Open.** Power coordinators take a growing share of head jobs as appeal compounds; the human's head coach is never pursued and there is no page to answer an offer; small overruns of a pool are possible when a seat's cap floor exceeds the room left.


## The Discount and Interception Mark Rule

Added 1 December. Full rule, settings and measurements: [aar_2026-12-01_discounts_and_free_kicks.md](aar_2026-12-01_discounts_and_free_kicks.md). Code: `_interception_return_yards`, `_interception_pursuit`, `_interception_mark_choice`, `_free_kick_chance`, `_interception_mark_play` and `_delta_spot` in `engine/game_engine.py`; methods `discount` and `free_kick` in `engine/box_score_ledger.py`.

**What it solves.** About one interception in five was returned for a 9 point touchdown, which made the game chaotic in the wrong way. The owner wants slower players, a covered field and the Australian rules mark.

**Where the idea came from.** The rules committee: the Australian rules mark and set shot, and the football free kick after a fair catch, a rule that exists and is almost never used.

**How it works, in order.** (1) An interception happens as before; its frequency is unchanged. (2) The return is rolled: base yards plus the interceptor's speed and agility, less the chase by the other team's three fastest players, with yards past the open field mark mostly cut off. (3) Within 60 yards of kick distance she chooses between marking and playing on by expected points (make chance times 5 plus the Delta spot possession, against the return she sees and the possession where it ends, or a discount on a clear run), with the coordinator's kicking preference, the head coach's risk tolerance, the score and the clock. (4) A mark: an unopposed snap kick by her, then her team's ball at the Delta spot after the kick's points. (5) Playing on: a discount if she reaches the goal (6 points, the other team receives at its Delta spot), otherwise her team's ball at the end of the return. A mark never earns a bonus possession.

**Deterministic.** Uses the game's random stream like every other play; no new stream.

**Constants.** Returns (base, per unit of talent, spread): kick pass (11, 9, 13), lateral and kick lateral (12, 10, 14); chase 15 percent at even speed plus 1.2 percent a point of speed edge, capped at 35 percent; open field 18 yards, kept at 70 percent past it; discount 6; mark range 60 yards; coordinator lean 3.0 plus 1.0 per unit of field position bias, full to 40 yards and gone at 60; risk 1.5 points per unit of risk tolerance above 1, doubled late when trailing by more than 5; leading late 0.5; read noise 1.0 point.

**Measured (100 games, no staffs, bonus possessions off).** Discounts per interception 0.192 to 0.043; marks per interception 0.19; free kicks made 23 percent from an average 41.5 yards; points per game 78.9 to 75.4; interceptions per kick pass 0.0434 to 0.0416 (noise).

**What the site shows.** Play by play ("marks the interception and takes a free kick", made or missed, and where her team keeps the ball), DTD, MK and FK columns, discounts and interception free kicks as scoring reconciliation and scoring profile lines, leaders sorts and the player page.

**Reusing it.** Needs a possession value table by field position, a restart rule and a kick accuracy model. The coordinator lean is the honest knob: without it the value table alone almost never chooses the kick.

**Open.** The mark share depends on the lean; free kicks are mostly taken by weak kickers; player generation does not yet value kicking for defenders; a mark does not show in the marker's own play list.



## Defensive kicking and the refined mark decision

Added 1 December. Full mechanic, settings and measurements: the last section of [aar_2026-12-01_discounts_and_free_kicks.md](aar_2026-12-01_discounts_and_free_kicks.md). Code: `engine/kicking_specialists.py`; `assign_archetype` and `_interception_mark_choice` in `engine/game_engine.py`; `reach` in `engine/dev_stock.py`; `auto_recruit_team` in `engine/recruiting.py`; `portal_preference` in `engine/program_policy.py`; `roll_stats` in `engine/talent.py`; `generate_player_attributes` in `scripts/generate_rosters.py`.

**What it solves.** Free kicks after a mark went in about one time in four because the players who intercept kick modestly, and the mark decision leaned on a flat 3 point preference.

**How it works, in order.** (1) One table gives kicking's importance from 0 to 1 by position and archetype (Zeroback 1, Keeper 0.6, ball playing Keeper 1, a Viper or flanker who plays defensive back 0.35, other Vipers and flankers by archetype, linemen 0.05). (2) A new player is a kicking specialist with chance 0.4 times importance (not Zerobacks) and gains about 10 on kicking and accuracy and 7 on power. (3) A Keeper whose kicking and accuracy average at least 45 and at least her tackling, with awareness and hands averaging at least 35, is a ball playing Keeper. (4) Keepers weigh kicking more in the overall. (5) The special teams coordinator reaches Keepers, and defensive backs who kick 40 or more, with a full coordinator's voice. (6) CPU recruiting and the portal add up to 10 percent for kicking above a player's other ratings, times importance. (7) The mark decision adds the chance of being tackled at once, her kicking, the Delta restart from the score, fatigue, a clock scale on drive values late in a half, and the coordinator's field position bias and return aggression to the drive value comparison; the flat lean is 1.5.

**Deterministic.** The specialty draw is seeded from the player's own rolled ratings (stable hash), so it moves no other roll; the mark decision uses the game's random stream as before.

**Constants.** Specialty rate 0.4; boosts 10, 10, 7 (sd 3); ball playing cutoffs old scale 77.5 and 70; Keeper overall weights kicking 0.8, accuracy 0.6, power 0.5; coordinator reach 1.0 to Keepers and kicking backs (eye 40), 0.6 otherwise; recruiting fit 0.10. Mark: flat 1.5; coordinator 2.0 per unit of field position bias, less 1.5 per unit of return aggression; risk 2.0; tackle weight 1.5 (base 0.30, 0.02 per point of chaser speed edge, less 0.01 per point of agility over 35, 4 yard contact read); kicking 3.0 times (make chance less 0.22); Delta 1.5 times the drive value difference from the 20; fatigue 2.0; clock from 240 seconds left in a half, floor 0.3.

**Measured (fresh league seed 2026; 30 games, no staffs).** Keeper kicking 36.4 to 39.5, Vipers and flankers 35.0 to 36.1, linemen 32.0 to 32.3, Zerobacks unchanged; ball playing Keepers 16 percent of Keepers. Marks per game 0.73 to 0.77; mean make chance when marking 0.22 to 0.21; trailing teams mark 24 percent of their interceptions, leading teams 12 (before 14 and 20). A 100 game check: free kicks made 23 percent.

**Reusing it.** Any game where a defender can take a shot: one importance table drives generation, teaching and recruiting together, so the specialists appear without raising the whole league.

**Open.** Long dynasty drift of defensive kicking (and so of the make rate) is not measured; pro, WVL and international generators have no specialty roll.
