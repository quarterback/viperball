# The S&C coach as the line coach, and S&C careers

30 November 2026. The owner's request, in her words: "mostly i want a good OL to be a difference maker in a game though. this is where strength and conditioning coaches are basically the OL/DL coaches meaning their work directly correlates to how much better these lines can be. it's also important to let S&C coaches be able to move into other coaching roles just like other coaches, even if they're the 4th chair on the staff". A later ruling the same day: general managers can only ever be general managers, and coaches, S&C coaches included, never become general managers.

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

## Follow up: pay, hiring and firing (December 1)

The owner asked that strength and conditioning coaches be paid like other coaches and be fireable and hireable. The build was stopped by the owner before it finished its own checks, so this section records what was in place at that point.

* **Pay.** `front_office.sc_salary` uses the coaches' own formula (`coaching.salary_from_record`, `position_salary_mult`, capped by `position_staff.salary_cap` for the program's prestige), the same as a line position coach. The inputs are her overall from her four ratings, her seasons, a record share and her name in the profession. Her record share is `0.5 + SC_PAY_LINE_W (0.12) * (line points a lineman from her work - SC_PAY_LINE_MID (2.0))`, plus `SC_PAY_INJURY_W (0.25)` times her injury edge, and it only counts once she has three seasons. Contracts run `SC_CONTRACT_YEARS` (2 to 4) years; the buyout is `SC_BUYOUT_SHARE` (0.5) times salary times years left. Old saves sign every S&C coach once, on first use, the same way every time (`ensure_sc_pay`).
* **The human.** Can fire the program's S&C coach and hire from the S&C market on a new hiring page (`stats_site/templates/nil/sc_hire.html`), and always renews when a contract is up.
* **AI programs.** Pay their S&C coach, fire for poor line results, and renew at her new price when a contract ends.
* **General managers and coaches** stay separate, as before.

Checked: the modules import, and 17 tests pass (`tests/test_sc_pay_and_hiring.py`, 6 new, and `tests/test_sc_lines_and_careers.py`): her pay is the position coach formula, contracts and old saves, every program pays its S&C coach and AI programs fire for poor lines, renewals, the human firing and hiring, and the pages and routes render. Not measured: the salary range across a league, and how many S&C coaches are fired and hired per offseason, because the run that would have measured them was stopped.
