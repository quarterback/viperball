# Report: situational effectiveness, the 10flow tools and the Tecmo Bowl model

November 28, 2026. Basis: `main` at `17d9f4e`, 150 simulated games.

Ron shared two outside sources on football play selection: Scott Sawyer's 10flow play by play effectiveness tools, and the Eagles Rewind post "The Tecmo Bowl Model" that used them. This report sets out what each one does, how it differs from Viperball, and what the same kind of measure shows when it is run on Viperball games.

## The sources

### 10flow play by play effectiveness tools

The live site is labeled "NFL Play-by-Play Effectiveness," version 0.2. It filters NFL plays from 2002 through week 12 of 2013 by season, offense, defense, time of game, score margin, down and yards to go. For the plays that match, it shows how often runs and passes succeed, how far they go, and how drives end.

The repository holds three parts:

* **A parser** in Python 2 (`play-parser/`). The source data from AdvancedNFLStats.com is a text description of each play. The parser reads keywords in that text to decide whether a play was a run or a pass, how many yards it gained, and whether it ended in a turnover, a touchdown, a turnover on downs, a punt or a field goal. Each processor is a small class added to a list, so new columns can be added one at a time.
* **A success rule** (`process_success.py`). A run or pass succeeds when it scores or gets a first down, or when it gains at least 4 yards on 1st or 2nd down. A turnover, punt, missed field goal or loss is never a success.
* **A query page** in PHP and MySQL (`web/football.php`) with a jQuery, Foundation and jqPlot front end. It returns three things for the chosen filters: run and pass counts with success counts, a yardage histogram for each, and a count of drive endings.

The repository is under the MIT License. The live site states Creative Commons Attribution ShareAlike 3.0.

### The Tecmo Bowl model

The post takes its name from Tecmo Bowl's play screen, where each side picks one of four plays and the offense usually loses the play when the defense picks the same one. The author treats that as a simple model of football's guessing game: the defense tries to predict the call, and a correct guess favors the defense.

Using 10flow data for 3rd down with 1 to 5 yards to go, the post reports that runs succeeded 14% more often than passes while passes were called about 67% of the time, and that the 2002 to 2012 sample looked almost the same. It reads the gap as a mixed strategy effect: runs work better because defenses expect the pass. It argues the two sides would be in equilibrium when run and pass succeed at about the same rate, which need not mean an even split of calls.

A commenter split the same 2002 to 2012 data by distance:

| 3rd down, yards to go | Run calls | Run success | Pass success |
|---|---|---|---|
| 1 | about 75% | 71% | 55% |
| 2 | about 38% | 59% | 51% |
| 3 to 5 | about 17% | 48% | 46% |

## How Viperball differs

* **Structured play data.** Viperball's engine records each play's down, distance, play type, play family, result, yards and field position directly. The keyword parsing that makes up most of the 10flow code has no counterpart to build.
* **The guessing game is already modeled.** Defensive coordinators solve the play families an offense leans on as a game goes on, the Set Breaker call predicts the next play from the game so far, and defensive calls read the offense's recent kick and deep ball rates.
* **Downs and distance.** Viperball uses 6 downs to gain 20 yards, with snap kicks legal on any down and a missed snap kick on downs 1 to 5 keeping possession. The NFL's 3rd and short has no direct counterpart, and a play caller's choice on any down includes a snap kick.

## The same measure on Viperball games

### Method

150 games between random pairs of the 205 teams in `data/teams/`, each loaded fresh with its own styles, clear weather, seeds 1000 to 1149. Plays wiped out by penalties are left out. Runs include trick plays. A play converts when it gets the first down or scores a touchdown. On downs 1 to 3 a play also succeeds when it gains at least 40% of the yards to go, which is 10flow's 4 of 10 yards scaled to 20; on downs 4 to 6 success and conversion are the same. A fumble, interception, turnover on downs or safety is never a success. A snap kick's column is its make rate. Rows with fewer than 40 plays are left out, and rates on fewer than 15 plays of a type are left blank.

### Downs 1 to 3

| Down and distance | Plays | Run / lateral / kick pass / snap kick % | Run success | Kick pass success | Run converts | Kick pass converts |
|---|---|---|---|---|---|---|
| 1st and 11 to 15 | 128 | 59 / 8 / 32 / 2 | 9% | 37% | 4% | 22% |
| 1st and 16+ | 6297 | 53 / 6 / 40 / 1 | 5% | 43% | 4% | 14% |
| 2nd and 1 to 2 | 71 | 72 / 3 / 24 / 1 | 88% | 53% | 73% | 53% |
| 2nd and 3 to 5 | 144 | 63 / 3 / 33 / 1 | 82% | 48% | 43% | 48% |
| 2nd and 6 to 10 | 419 | 54 / 6 / 38 / 2 | 48% | 65% | 8% | 53% |
| 2nd and 11 to 15 | 967 | 56 / 6 / 37 / 1 | 17% | 57% | 4% | 28% |
| 2nd and 16+ | 3784 | 55 / 6 / 39 / 0 | 4% | 43% | 3% | 15% |
| 3rd and 1 to 2 | 135 | 84 / 1 / 13 / 1 | 90% | | 88% | |
| 3rd and 3 to 5 | 247 | 63 / 4 / 32 / 0 | 80% | 61% | 45% | 58% |
| 3rd and 6 to 10 | 672 | 59 / 6 / 34 / 1 | 47% | 55% | 7% | 39% |
| 3rd and 11 to 15 | 1314 | 64 / 5 / 31 / 1 | 12% | 49% | 3% | 26% |
| 3rd and 16+ | 1891 | 54 / 6 / 40 / 0 | 3% | 38% | 3% | 12% |

### Downs 4 to 6

| Down and distance | Plays | Run / lateral / kick pass / snap kick % | Run converts | Kick pass converts | Snap kick makes |
|---|---|---|---|---|---|
| 4th and 1 to 2 | 145 | 84 / 3 / 10 / 2 | 89% | | |
| 4th and 3 to 5 | 308 | 60 / 2 / 25 / 12 | 66% | 58% | 46% of 37 |
| 4th and 6 to 10 | 764 | 53 / 4 / 27 / 17 | 56% | 57% | 52% of 128 |
| 4th and 11 to 15 | 798 | 54 / 4 / 24 / 18 | 53% | 39% | 36% of 146 |
| 4th and 16+ | 927 | 42 / 6 / 35 / 17 | 45% | 25% | 41% of 155 |
| 5th and 1 to 2 | 183 | 70 / 2 / 7 / 21 | 69% | | 45% of 38 |
| 5th and 3 to 5 | 205 | 58 / 2 / 19 / 20 | 42% | 41% | 48% of 42 |
| 5th and 6 to 10 | 277 | 45 / 4 / 30 / 21 | 44% | 49% | 42% of 59 |
| 5th and 11 to 15 | 215 | 37 / 7 / 37 / 19 | 34% | 50% | 38% of 40 |
| 5th and 16+ | 285 | 39 / 4 / 43 / 14 | 39% | 17% | 30% of 40 |
| 6th and 1 to 2 | 60 | 70 / 2 / 8 / 20 | 50% | | |
| 6th and 3 to 5 | 66 | 53 / 0 / 21 / 26 | 37% | | |
| 6th and 6 to 10 | 54 | 44 / 7 / 24 / 24 | 25% | | |
| 6th and 11 to 15 | 45 | 51 / 0 / 29 / 20 | | | |
| 6th and 16+ | 46 | 30 / 4 / 43 / 22 | | | |

### Findings

1. **On downs 1 to 3, the kick pass succeeds far more often than the run once the distance is past 5 yards, and it is called 31% to 40% of the time.** On 1st and 16+, runs succeed 5% of the time and kick passes 43%. First down runs average 2.7 yards (3,484 runs).
2. **With 1 to 5 yards to go, the run succeeds at least as often as the kick pass in every row with enough plays of both,** and play callers run 53% to 84% of the time there.
3. **From 4th down on, distance matters much less to the run.** A run on 1st and 16+ converts 4% of the time; a run on 4th and 16+ converts 45%. The run's conversion rate on 4th down falls from 89% at 1 to 2 yards to 45% at 16+. The cause is in `engine/game_engine.py`: on downs 4 to 6, `_contest_run_yards` resets the center of the run's yardage roll to the yards to go plus a talent buffer, and `_contest_kick_pass_prob` adds 0.40 to 0.55 to a kick pass's completion chance. Both date from the February 2026 4th down movement work (`AAR_4TH_DOWN_MOVEMENT.md`).
4. **On 4th down the run converts as often as the kick pass or more at every distance, and on 5th down the kick pass converts more at 6 to 15 yards.** From 4th down on, past 2 yards to go, kick passes are called 19% to 43% of the time.
5. **Lateral chains rarely convert on any down.** Of 1,107 lateral chain plays, 191 were intercepted, 89 were intercepted and returned for touchdowns, and 120 were fumbled. 20 ended in a first down or touchdown.
6. **From 4th down on, past 2 yards to go, snap kicks are 12% to 26% of plays and make 30% to 52%.** Of 865 snap kicks, 359 were made, 433 were missed with the kicking team keeping the ball, and 30 were blocked.

## Sources

* Brent, "The Tecmo Bowl Model; Inefficiency in 3rd down play selection," *Eagles Rewind*, July 17, 2013. https://eaglesrewind.com/2013/07/17/the-tecmo-bowl-model-inefficiency-in-3rd-down-play-selection/ (The site gives the author's first name only. The comment table above is from the post's comment thread.)
* Scott Sawyer, *Play-By-Play Effectiveness Tools* (repository `10flow/playbyplay`), GitHub, last commit January 2, 2014, MIT License. https://github.com/10flow/playbyplay
* Scott Sawyer, *NFL Play-by-Play Effectiveness*, version 0.2, 10flow. https://football.10flow.com/
