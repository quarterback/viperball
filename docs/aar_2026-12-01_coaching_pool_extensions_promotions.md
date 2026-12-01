# Coaching pools, extensions, booster gap fills and promotions

1 December 2026. The owner asked for coach money to work like the rest of the economy: program prestige should inflate coach pay much more (the best paid head coach was under ₳4,000,000, where real top programs pay $10 million or more), each program should have a coaching pool that grows with prestige and never drops below its start, coaches should ask a market price the way players do for NIL, head coaches should earn automatic extensions after good seasons, a booster should fill the gap when a program cannot meet its head coach's ask, assistants should build a promotion annuity, and the staff already in the building should get the first look when a seat opens. The general manager and coach careers stay apart, the lifer bonus stays, and the S&C coach is still paid by the coach formula.

All money is in bucks (₳).

## Research

How real college football coaching pay works, and what was taken from it:

* **Head coach pay against program size.** USA Today's 2025 database has Georgia's Kirby Smart at about $13 million, with nine coaches at $10 million or more, most of them in the SEC; the SEC averages about $8.1 million and the Big Ten $6.8 million, while Group of Five head coaches are mostly paid $1 million to $2 million. Taken: a pool that runs about tenfold from the smallest program to the largest, with the head coach seat taking close to half.
* **The assistant pool.** Ohio State's and Georgia's assistant pools were over $10 million in 2024, Iowa's about $7.9 million and Wisconsin's $5.3 million; Minnesota raised its pool by more than $1 million in 2025. The best paid coordinator (LSU's Blake Baker) made $2.5 million. Taken: the assistants together take a bit under half the pool, coordinators near ₳1 million in the middle and ₳3 million at the top.
* **Extensions after good seasons.** More than 25 coaches have automatic extensions written into their contracts. Penn State's Matt Campbell gets a year and at least $500,000 more for each playoff trip and two years for a national title; Kentucky adds a year for each playoff season up to five; Memphis and Georgia Tech add a year for eight or nine wins and two for ten, with a raise. Taken: automatic years by achievement, and a raise with them.
* **Buyouts and boosters.** Contracted buyouts reached a record $228 million in 2025, and donors often pay them (one donor reportedly covered most of LSU's buyout of Brian Kelly; Texas A&M paid Jimbo Fisher's partly through its 12th Man Foundation). Taken: booster money outside the pool, only at programs big enough to have such boosters. Buyouts stay at half the salary for each year left, as before.
* **Internal promotions.** Michigan promoted Sherrone Moore after Jim Harbaugh left, Ole Miss promoted Pete Golding after Lane Kiffin went to LSU, and Tulane promoted Will Hall; Iowa State went outside instead of promoting Taylor Mouser. Taken: the staff get a real first look, but an outsider who is clearly better still gets the job.

Sources:

* [USA Today 2025 list of highest paid college football coaches (FootballScoop)](https://footballscoop.com/2025/10/08/highest-paid-college-football-coaches-2025)
* [CBS Sports: coaching salaries, the SEC leads the $10 million club](https://www.cbssports.com/college-football/news/college-football-coaching-salaries-sec-leads-10-million-club-dan-lanning-matt-campbell-among-undervalued)
* [On3: 2025 college football coaching salaries](https://www.on3.com/db/coach/salaries/football/2025)
* [On3: top 25 highest paid assistants](https://www.on3.com/news/top-25-highest-paid-assistants-in-college-football)
* [Sports Illustrated: Minnesota's assistant pool reaches a new high](https://www.si.com/college/minnesota/gophers-football/report-money-for-gophers-assistant-football-coaches-reaches-new-high-in-2025-01jh8qyje8n4)
* [Fox Rothschild: Matt Campbell's Penn State contract](https://payorplay.foxrothschild.com/2025/12/articles/sports/b1g-time-coaching-a-look-into-matt-campbells-contract-with-penn-state/)
* [Kentucky head coach contract, playoff extension clause](https://legal.uky.edu/sites/default/files/2026-02/stein-fy2526.pdf)
* [Memphis: Ryan Silverfield's automatic extension](https://www.aol.com/news/ryan-silverfield-gets-1-contract-045101453.html)
* [Atlanta Journal Constitution: Brent Key's Georgia Tech contract](https://www.ajc.com/sports/2026/09/brent-keys-georgia-tech-football-contract-goes-well-beyond-a-salary-increase/)
* [College football buyouts reach a record $228 million](https://www.kold.com/2026/01/12/college-football-buyouts-reach-record-228-million-2025-fans-demand-reform/)
* [Front Office Sports: the coach buyout bonanza](https://frontofficesports.com/college-footballs-coach-buyout-bonanza-all-your-questions-answered/)
* [Yahoo: when Michigan last promoted an assistant](https://sports.yahoo.com/michigan-hires-sherrone-moore-last-000517939.html)
* [ESPN: the 2025 coaching carousel by the numbers](https://africa.espn.com/college-football/story/_/id/47600215/college-football-coaching-carousel-numbers)

## Readings of the rules

* **Rule 1, prestige and signed deals.** Prestige sets the pool, and the pool sets the price of every new deal, renewal and extension. A contract already signed is never repriced. The one exception is the very first season of a dynasty: the opening staffs are generated and priced in the same moment, so they are priced from the new pools once (`open_books`).
* **Rule 2, the pool.** A program's starting pool comes from its place in the league's prestige order (0 lowest, 1 highest) and its home market. Each year it moves halfway, on a log scale, toward what its current place calls for, so it rises when the program climbs and eases back when it falls, but never below where it started. The place in the order is used, not raw prestige, because the game's prestige scale changes after the first season (opening prestige is estimated from the roster, later prestige from the record), and a raw scale would freeze every pool at its start.
* **Rule 3, asks.** As for NIL: a coach's standing places her among the coaches in her kind of job, and she asks what the coach at that place is paid now, with her own greed. The market is rebuilt every offseason from every contract in the league, so it moves with what programs pay.
* **Rule 4, extensions.** The owner confirmed the stacking: one year for a conference title or a bowl win (one at most from the two), one for a playoff appearance, and the deepest round counted once on top (semifinal 2, final 3, title 5). A champion who won her conference earns 1 + 1 + 5 = 7. The owner confirmed extensions come with a raise and left the method to me: from then on she is paid her market ask or 5 percent more than she made, whichever is higher, never less. The pool pays up to the seat's limit (or what she already makes, if more) and a booster can pay the rest; without a booster the raise stops at what the pool can pay. No contract runs more than eight years ahead, so a big season can add fewer years than it earned; the payroll page shows the years actually added.
* **Rule 5, booster gap fill.** Gated like the star keep, by the place in the prestige order: upper half only, with a larger reach higher up, times the GM's booster rating, once a season per program. It covers a hire, a renewal, a counter to a bigger program, an extension raise and an internal promotion. The money stays on the deal until her next contract. The game had no way for a bigger program to come for a sitting head coach, so one was added (pursuit, below).
* **Rule 6, the promotion annuity.** A balance that compounds each season served, with a deposit by kind of job (coordinator 1, special teams 0.75, position coach 0.5) that grows with the season's success. It is her appeal for head coaching jobs. It goes with her when she moves (it is her record, unlike the lifer lift, which belongs to the program).
* **Rule 7, the internal first look.** The bar: an insider gets the seat if the program can pay her and she is within 4 points of the best outside candidate it could pay, or better than three in four of those outside candidates, or there is no outside candidate. Her old seat gets the same look, down the chain. It runs for computer programs; the human's staff is the human's.
* **Rule 8.** Unchanged: GMs are only GMs, the lifer lift is untouched, and the S&C coach's pay is still the coach formula capped like a position coach's (the cap now comes from the pool, below).

## How it works

New module `engine/coach_money.py`. State lives in the dynasty's NIL state under `coach_money` (`pools`, `log`, `boosted`, `opened`) and on each coach card under `career_development["money"]` (`booster`, `signed_year`, `last_extension`, `annuity`, `log`). Both are plain JSON, and saves without them start empty. No draw touches the carousel's random stream: asks use `stable_rng("vb-coach-money-v1:ask:<dynasty>:<coach>:<role>:<year>")` and the internal look `stable_rng("vb-internal-v1:<year>:<team>:<role>")`.

**Pools.** `pool_from_place(place, market, ident)`:

    score = clamp(0.80 * place + 0.20 * MARKET_SCORE[market] + 0.5 * identity)
    pool  = 3,500,000 * (32,000,000 / 3,500,000) ** score

`MARKET_SCORE` and the program's money identity (plus or minus 0.06) are the NIL economy's. Each later year:

    pool_y = max(start, exp(0.5 * ln(pool_{y-1}) + 0.5 * ln(target_y)))

Starting pools by place and market (millions of bucks):

| Place | Small | Medium | Large | Major |
|---|---|---|---|---|
| Lowest | 3.50 | 4.18 | 4.77 | 5.45 |
| Quarter | 5.45 | 6.50 | 7.43 | 8.48 |
| Middle | 8.48 | 10.12 | 11.56 | 13.20 |
| Three quarters | 13.20 | 15.76 | 18.00 | 20.56 |
| Highest | 20.56 | 24.54 | 28.02 | 32.00 |

**Seats.** Share of the pool: head coach 0.45, OC 0.10, DC 0.10, special teams 0.05, each position coach 0.035, S&C 0.03. Cap for a seat: `min(pool * share * 1.25, max(pool * share * 0.80, room))`, where room is the pool less every other salary on the staff and the S&C coach's. Floor: `pool * share * 0.60`, never over the cap. `position_staff.salary_cap(prestige)` is now `pool_target(prestige) * 0.035 * 1.25`, with raw prestige read between 20 and 80 in a middle market (₳183,000 at 20, ₳443,000 at 50, ₳1,073,000 at 80); the S&C coach and position coaches use it as before.

**Standing and asks.**

    standing = 0.40 * visible_score + 0.35 * reputation + 0.15 * 100 * win_pct (0.5 under three seasons)
               + min(10, 2 * titles + 0.6 * conference_titles + 0.3 * playoff_trips)
               + 0.5 * appeal (an assistant asked about a head coaching job)

The market groups are head coaches, coordinators (OC and DC), special teams coordinators and position coaches. A coach's place in her group's standings picks the pay at the same place in the group's pay curve (salary plus booster money, sorted, interpolated), times a greed draw between 0.92 and 1.12, rounded to the thousand. With fewer than 8 contracts in a group the price comes from a middle pool instead.

**Signing.** `Market.sign`: salary = `max(ask, floor)` when the ask fits the cap; otherwise the cap, and for a head coach a booster pays `ask - cap` if it can. `Market.renew` is the same for a contract that ran out, except that an ask over the cap with no booster sends her to the market (logged as priced out). `Market.counter` keeps a pursued head coach if her program can pay `max(1.10 * ask, current pay)` from cap plus booster, on at least four years. `settle_new` prices every contract the carousel signed that the money has not yet priced (portal hires, generated fills, alumni, newly funded position seats, S&C coaches moving into coaching). Buyout stays at half the pay times the years.

**Extensions.** `extension_years(rec)` reads last season's record from the team history (`conference_champion`, `bowl_win`, `playoff`, `final_four`, `finalist`, `champion`). `apply_extensions` runs at the start of the carousel, before contracts tick down, once per season per coach:

    want = max(round(1.05 * (salary + booster)), ask)
    new_salary = min(max(salary, want - booster), max(salary, cap))
    gap = want - booster - new_salary   (paid by a booster when the program has one)
    years = min(8, years_left + earned)

**Boosters.** `booster_room(team) = pool * 0.45 * 1.25 * tier * (0.5 + gm_boosters / 100)`, with tier 1.00 for the top tenth of the prestige order, 0.60 from 75 to 90 percent and 0.35 from 50 to 75 percent, 0 below. Once a season per program.

**Pursuit.** A sitting head coach with reputation 62 or more, two seasons at her program, years left and ambition above her program's prestige enters the portal as pursued, without opening her seat. Only programs at least 8 prestige points bigger with an open head coaching job that can pay her consider her. If matched, her program may counter.

**The promotion annuity.** `annuity_season` after each season served as an assistant:

    deposit = rate * (1 + success + 0.5 * conference_title + 0.5 * playoff + 1.0 * national_title)
    balance = balance * 1.10 + deposit
    appeal  = min(10, 0.8 * balance)

`rate` is 1 for OC and DC, 0.75 for special teams and 0.5 for position coaches; `success` is the NIL economy's `season_success` (0.75 of the win share, 0.15 for a playoff trip, 0.10 for a title). Appeal is added to the program's score for her in a head coaching search (`_team_score_coach`), half of it to her standing for a head coaching ask, and at 6 or more it puts an assistant who wants a head coaching job on the lists. A coordinator at an average program reaches about 4 points after three seasons and 7 after five; at a winning program she reaches the cap of 10 in about five. `PROMOTION_ANNUITY = False` turns the appeal off (used for the before and after measurement).

**The internal first look.** `coaching_portal._internal_first_look` runs on every open seat before the match, and again on any seat a departure opens during the match. Feeders: OC, DC and special teams for head coach; the position coaches of that side for a coordinator; the kicking coach for special teams. An insider must have a season on the staff and, for a coordinator seat, qualify or have three seasons teaching that side. Only insiders the program can pay are scored. The promoted coach signs a new deal (head coach three to five years, others two to four) and her old seat is looked at next.

**Where it is called.** `Dynasty.run_coaching_offseason` opens the books the first time, sets this year's pools, builds the market, applies extensions, records each assistant's annuity season, passes the market to `populate_coaching_portal` and `run_coaching_match`, and settles new deals after the position seats are filled. The app's start of season calls `coach_money.season_open` after the NIL books, so a new dynasty's opening staffs are priced from their pools before the first game. `coaching_history[year]["money"]` keeps the pools, extensions and internal promotions.

**On the site.** The team payroll page (Players and coaches) shows the starting pool, this year's pool, what is committed and the room left, and for each coach the salary, booster money, years left and the extension her last season earned with the reason; coach names link to their pages. The coach page has a Contract section: pay now, booster money, years left, last season's extension and, for an assistant, her appeal, then every new deal, extension, internal promotion and booster payment. The NIL page has a Coach contracts section for the latest offseason listing extensions, booster gap fills, internal promotions, head coaches kept against a bigger offer and coaches priced out. The front office moves list on the NIL page now shows S&C pay in bucks rather than with a dollar sign.

## Measured

A league of all 205 programs over six offseasons. The carousel, the pools, the market and the extensions ran for real; only the games were replaced by a record drawn from prestige (12 games, each conference's best record its champion, an eight team playoff and eight bowls), because a real season takes minutes. Prestige was then recomputed from the record as the app does. Script: `measure.py` in the run's scratch folder (not kept in the repository).

**Head coach pay (salary plus booster) by prestige quarter, millions of bucks, low, middle, high:**

| Year | Bottom quarter | Second | Third | Top quarter |
|---|---|---|---|---|
| 2026 (opening) | 1.15, 1.99, 3.37 | 1.89, 3.08, 5.40 | 2.48, 4.81, 9.44 | 4.60, 8.40, 13.54 |
| 2029 | 1.63, 2.88, 11.41 | 1.85, 3.91, 14.24 | 2.68, 5.46, 14.44 | 1.72, 6.99, 14.65 |
| 2032 | 1.60, 2.92, 14.12 | 1.77, 4.32, 10.20 | 2.26, 5.24, 13.61 | 3.32, 9.25, 16.96 |

Before this change the best paid head coach in the league made under ₳4,000,000. The middles now climb steadily with prestige. The highs in the lower quarters are head coaches who signed while their program stood higher; prestige in this game swings by up to 20 points a year with the record, and signed deals do not move.

**Assistants, millions of bucks, low, middle, high:**

| Year | Coordinators | Special teams | Position coaches |
|---|---|---|---|
| 2026 | 0.23, 0.94, 3.16 | 0.11, 0.42, 1.71 | 0.16, 0.32, 0.67 |
| 2032 | 0.33, 1.20, 3.29 | 0.19, 0.56, 1.53 | 0.14, 0.42, 0.87 |

**Pools, millions of bucks:**

| Year | Low | Middle | High | Average against start | Programs above start |
|---|---|---|---|---|---|
| 2026 | 3.7 | 10.7 | 32.0 | 1.00 | 0 |
| 2028 | 4.0 | 11.8 | 32.0 | 1.07 | 109 |
| 2030 | 4.2 | 13.6 | 32.0 | 1.15 | 103 |
| 2032 | 3.9 | 13.4 | 32.0 | 1.17 | 110 |

No program's committed salaries ever ran over its pool.

**Extensions, six offseasons (138 in all, 21 to 25 a year):**

| Years earned | Head coaches |
|---|---|
| 1 | 96 |
| 2 | 18 |
| 3 | 2 |
| 4 | 11 |
| 5 | 5 |
| 7 | 6 |

By reason: conference title 102, bowl win 27, playoff 48, semifinal 12, final 6, national title 6.

**Booster gap fills, six offseasons:** 89 in all, 70 for hires, 18 for extension raises and 1 for an internal promotion; the middle fill was about ₳0.8 million to ₳1.6 million a year and the largest ₳6.75 million. 143 coaches were priced out of renewals, 60 in the first offseason falling to 9 by the sixth as the market settled. Counters to a bigger program were rare (one in the comparison run): few sitting head coaches meet the pursuit bar and a bigger program with an open seat that can pay them.

**Seats filled inside and outside, six offseasons:** 212 internal promotions (139 head coaches, 51 coordinators, 22 special teams) against 2,499 seats filled from outside. Outside seats include every position coach seat, generated fills and the churn of fired head coaches, which is high in this game (about 150 head coach hires a year among 205 programs, from the existing firing rule).

**Coordinators who became head coaches, six offseasons:**

| | With the promotion annuity | Without it |
|---|---|---|
| Coordinators to head coach | 148 | 52 |
| of them promoted inside | 139 | 50 |
| Position coaches to head coach | 7 | 8 |
| Head coach hires in all | 893 | 932 |

The two runs are separate leagues (the opening rosters, and so prestige, differ a little), so read the difference as about threefold rather than exact. Coordinator appeal rose from a middle of 1.1 points after one season to 6.4 after six, with the best at the cap of 10 from the fourth season.

## Checks

* Tests whose names include coach, salary, staff, sc_ or lifer: `test_coach_career`, `test_coach_learning`, `test_coach_tactics`, `test_coach_tactics_defense`, `test_coach_tactics_gameplay`, `test_coaching_career_continuity`, `test_coaching_identity`, `test_coaching_pages`, `test_lifer`, `test_sc_lines_and_careers`, `test_sc_pay_and_hiring`, with the new file below: 93 passed. The full suite was not run, as the owner asked.
* New `tests/test_coach_money.py`, 8 tests: the extension rule, pools scaling with prestige and never under the start, signed deals not repriced, booster gating and once a season, extensions adding years without cutting pay, the annuity compounding faster for coordinators and capping, the internal first look promoting and opening her seat, old cards and old NIL state loading without the new fields, and a full carousel pricing every new deal.
* The app, through FastAPI's TestClient on a fresh session with a scratch database (`VIPERBALL_DB_PATH`), the full 205 program league with 8 games each: create a dynasty for Gonzaga, start the season (Gonzaga's starting pool ₳15,747,000, ₳11,348,722 committed; opening head coach pay from ₳1.10 million to ₳15.31 million, middle ₳3.90 million), the payroll page with coaches and the head coach's page both rendered; simulate the season, bowls and playoffs, advance (19 extensions, 12 internal promotions, 38 booster gap fills, 89 coaches priced out in that first offseason), resolve the portal and recruiting, complete the offseason and start the second season. The NIL page showed the coach contracts section, an extended head coach's payroll row and coach page showed the extension, and a promoted coach's page showed the promotion. About eight minutes in all, most of it the season. A save round trip (`serialize_dynasty` and `deserialize_dynasty`) kept the pools, the log and each coach's extension.

## Left open

* Head coach churn is high in this game (the firing rule fires any head coach under .350 with three seasons), which keeps many seats turning over; it was not changed here.
* The pool is a soft limit for the carousel's own decisions: a seat's cap reads the room left, and committed salaries never ran over a pool in the measured league, but the human's hires on the old season hire endpoint are priced by the old position salary rule and do not check the pool.
* Pursuit of sitting head coaches is rare. Lowering `PURSUIT_REP` or `PURSUIT_GAP` would make it more common.
* The human's own staff gets extensions but no internal first look and no counter offers; those are the human's decisions and there is no page for them yet.
