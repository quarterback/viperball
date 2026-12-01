# Lifer head coaches

1 December 2026. The owner asked for one last addition to the run: a "lifer" head coach. Once a head coach has spent ten or more seasons with one program, the program gets a small bonus that stands for the stability long tenured staffs have in the real game. It shows up as a small lift across everything the coach does, between 0.9 and 5.5 percent, sized like the annuity in the owner's tennis game. Head coaches only. Success does not matter.

## Where it came from

The owner's tennis game (`tennis-team-manager`, `app/jhsaa_coaches.py`) has a bond annuity: a head coach over 40 with more than ten straight seasons at one school earns 25 percent extra credit on successful years, and it resets when she moves. Viperball keeps the ten seasons, the reset on moving and the compounding idea, and drops the age rule and the link to success, as the owner asked.

## How it works

`engine/lifer.py`:

* **Tenure.** `tenure(hc, team, year)` counts the seasons in a row she has been head coach at her current program, from her career record (the dynasty keeps one stint per program and role and extends it each season). If she signed with the program before the record began, the years since `year_signed` count too.
* **The annuity.** `ceiling(years)` is 0 before `LIFER_YEARS` (10). From then it is `LIFER_FLOOR * LIFER_GROWTH ** (years - 10)`, capped at `LIFER_CAP`: 0.9 percent at ten seasons, growing by a fifth (`LIFER_GROWTH` 1.20) each season, reaching the 5.5 percent cap in her twentieth.
* **The jitter.** `lift(hc, area, year, team)` draws each area's lift for the season between `LIFER_JITTER` (80 percent) of the ceiling and the ceiling, never under the floor. The draw is seeded on her id, the program, the season and the area, so it is the same every time.
* **Where it lands** (`AREAS`):
  * Game day: `coaching.compute_gameday_modifiers` multiplies the staff's instincts, leadership and composure by `1 + lift` before they become the game day factors.
  * Development: `Dynasty.advance_season` multiplies the head coach's bond with each player (`dev_stock` `hc_multiplier`, inside its 0.85 to 1.15 band) by `1 + lift`.
  * Retention: `motivation.offseason_decisions` adds the lift to the team's hold on each player when she weighs leaving for a reason other than money (`leave_decisions` `lifer_keep`). Leaving for money is unaffected; only the general manager answers that.
* Only a card whose role is head coach qualifies. It belongs to the program: a head coach who moves starts over at her new one.

## The lift by tenure

Ceiling for the season, then the drawn lift for game day, development and retention for one sample coach:

| Seasons at the program | Ceiling | Game day, development, retention |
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

## Checked

`tests/test_lifer.py`, 4 new tests: no lift before ten seasons; the lift starts at the floor and compounds to the cap, and every draw sits between them; the lift repeats exactly and ends when she moves; assistants never get it. They pass with `tests/test_motivation.py` and `tests/test_sc_lines_and_careers.py`, 25 tests in all. The modules import. Not measured: how many lifers a league has after a long save, and the lift's effect on results in games, development or portal entries. In a new save nobody qualifies until a head coach reaches ten seasons with her program.

## Also in this run: the player page header

The owner said the player page should read like a real college roster page or ESPN player page, that the sentences under the name were unnecessary and unrealistic, and that NIL pay was nowhere to be seen. The sentences (role and hometown as prose, what she cares about, the list of moves) are replaced by a compact bio strip in `college/player.html`: position with her role, class, height, weight, hometown with miles from campus, high school, previous school (with the year and draft pick when she was drafted), her NIL deal on the newest pay sheet with any booster top up and how she got it (`router._player_nil`), and "Franchise player" when it applies. What she cares about was left off the player page on the owner's ruling, following Football Manager and Front Office Football College Years, where a player's wants show on recruiting and transfer screens rather than the profile header; the recruiting and portal rows still show it. The pass rusher sentence in the ratings became "Rush style: Technique" or "Power". Checked by rendering a fresh season's player page through the app: the bio strip and the NIL deal in bucks show.

## Also in this run: team payroll and the highest paid list

The owner asked for a page per team that shows its whole NIL budget and every player's salary for the season, with a toggle to see coach salaries too, and a national list of the highest paid players. The references checked were Spotrac's team cap pages (a summary of the budget and what is committed, the roster table with each player's cap hit and share of the cap, and a breakdown by position group), On3's NIL 100 (a ranked national list by NIL value) and Football Manager's finances screens (player wages and staff wages kept apart).

* **Team payroll**, `/stats/nil/{session}/payroll/{team}`: a summary (NIL budget, paid to players with the program's rank in the nation, room left or over budget, booster money outside the budget, players paid); a sortable player table (player, position, class, overall, NIL, booster, total, share of the budget, deal type, franchise mark); a table by position (players, paid, average, share of payroll); a season switcher. The "Players and coaches" toggle adds a coach table: head coach, coordinators, position coaches and the S&C coach, with salary and years left, and a note that coach pay comes from the athletic department, not the NIL budget. General managers have no salary in the game, so none is shown.
* **Highest paid**, `/stats/nil/{session}/top-paid`: rank, player (linked to her page), school (linked to its payroll), position, class, overall, NIL, booster and deal, with Top 25, 50 and 100 buttons.
* **Links:** the team page's pay section, the NIL team page and the NIL page's programs table (the spending column) link to the payroll; the NIL page's biggest deals section links to the highest paid list.

Checked on a fresh season through the app: every page returns and fills (37 players on Rutgers' payroll, 9 coaches with the toggle, from a ₳428,443 head coach down to a ₳62,924 S&C coach; 25 and 100 rows on the highest paid list). Not checked at phone width.

## Also in this run: coach pay raised

The payroll page showed coach salaries far below the NIL money (a ₳428,443 head coach beside NIL budgets up to ₳20,000,000), and the owner asked for coach pay to go up. Every coach money amount is now multiplied by one constant, `coaching.COACH_PAY_SCALE` = 6: the coach pay formula (`salary_from_record`, which the S&C coach shares), the program coaching budgets (`COACHING_SALARY_TIERS` and their win and bonus steps), the minimum salary for an emergency fill, and the per position payroll allowance (`position_staff.salary_cap`). Because everything moves together, who can afford whom is unchanged.

A fresh league of 204 programs after the change:

| Role | Lowest | Middle | Highest |
|---|---|---|---|
| Head coach | ₳1,104,240 | ₳2,223,451 | ₳3,841,266 |
| Coordinator | ₳814,168 | ₳1,403,332 | ₳2,891,376 |
| Position coach | ₳357,196 | ₳763,390 | ₳1,050,000 |
| Strength and conditioning | ₳248,396 | ₳383,571 | ₳559,524 |

The middle NIL budget is ₳816,000. The 81 coach, staff and pay tests pass. Contracts already signed in an existing save keep their old amounts until they are renewed or replaced. Head coach pay does not depend on the size of the program beyond the cap on position coaches, so the best paid head coach is under ₳4,000,000.

## Also in this run: the transfer portal tracker

The owner shared 247Sports' transfer portal page and transferportl.com as references. The new page, `/stats/nil/{session}/portal`, follows 247's layout:

* Filters across the top for year, school, status and position (the status choices are Committed, Drafted, Returned and In portal), and Latest, Top and Position views.
* Each player on one row: her face with her position badge under it, her name linking to her player page, star rating, overall, class, her draft pick if she was drafted, why she left, and her old school's crest, an arrow and her new school's crest (or a mark for returned or undecided). Crests are the school's colors and abbreviation; tapping one filters the page to that school.
* Latest groups players by how the move happened, in the order the offseason runs: still in the portal, committed, the portal draft in pick order, returned. Top lists the best 100 by overall. Position groups them by position.
* Stars rate each player against the rest of that portal, the way recruiting sites rate transfers: five stars for the top 2 percent, four for the next 10, three for the next 40, two for the rest.

The NIL page links to it from its "Why players left" section.

The tracker shows 50 players a page (`PORTAL_PAGE`), with Previous and Next and a line such as "Players 51 to 100 of 120, page 2 of 3". Pages cut across the groups in order, and each group heading keeps its full count. Filters and the view carry across pages. Checked with a 120 player portal: three pages of 50, 50 and 20 in Latest and Position, two pages in Top.

## Also in this run: past portals and recruiting classes by year

The owner asked for the transfer portal and recruit lists to be kept by year, with past seasons in a year dropdown.

* **Portal.** The portal log used to keep only the last four years (`record_portal` deleted older ones). It now keeps every year, so the tracker's year dropdown reaches back to the first offseason.
* **Recruiting classes.** Each year's recruiting history now stores a compact record of every recruit in the pool (`recruiting.class_record`: national rank, name, position, stars, rating, potential, hometown, high school, where she signed, walk on), in both offseason paths (`api/main.py` signing day and `Dynasty.advance_season`). A new page, `/stats/nil/{session}/recruits`, shows it with a year dropdown, school, stars, position and status filters, and three views: Top recruits, Team classes (signed, average stars, five and four stars, top recruit) and Position, 50 a page. A year signed before this change shows the team class rankings it has on record and says the recruit list was not saved. The portal page and the recruits page link to each other for the same year.

Checked with a 1,500 recruit class: 30 pages in Top, 40 team classes, the 51 five stars on two pages, a school filter, and an older year showing its rankings only.

## Also in this run: team records on the box score

The owner pointed to real box scores (CBS Sports), which show each team's record next to its name, so a reader knows where both teams stood. The game page banner now shows each team's won and lost record after that game under its name (`router._records_through`: every completed game for the team up to and including this one; bowl and playoff weeks count in their place; a tie adds a third number). The week scores page already showed records as of that week. Checked on a fresh season after three weeks: week 1 shows 0-1 and 1-0, week 3 shows 0-3 and 2-1.
