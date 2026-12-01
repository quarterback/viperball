# NIL, the general manager and the strength and conditioning coach

30 November 2026. This run built the NIL economy, a general manager seat and a strength and conditioning coach for every program, on the owner's decisions after the design study ([design_nil_and_general_manager.md](design_nil_and_general_manager.md)). The study was input; the owner's decisions were the rules.

**Changed later the same day.** Three things in this record were extended by later runs, recorded in [aar_2026-11-30_player_motivations_and_franchise_players.md](aar_2026-11-30_player_motivations_and_franchise_players.md): pay shares, asking prices and what a general manager thinks a player is worth are now multiplied by a position value; boosters can pay to keep or land a player outside the budget; and general managers can be hired away by bigger programs ("GMs do not poach each other yet" under Left open is superseded). The formulas and constants are under "The mechanics in numbers" below, and the consolidated record is [mechanics_record_2026-11-30.md](mechanics_record_2026-11-30.md).

## What was asked

* Money never reaches the field.
* Money in bucks (₳), with program budgets from ₳50,000 to ₳20,000,000 by prestige, market, success and boosters.
* A general manager beside the head coach who runs all NIL and portal money on their own. The user can only fire the GM. AI head coaches fire GMs; a GM market and GM careers.
* A strength and conditioning coach who lowers injuries and builds the physical categories over seasons, never making a player worse.
* No compliance side, no pro league, no DraftyQueenz.
* Every player paid; a transfer whisperer that sends underpaid players into the existing portal unless the GM meets the demand.
* Stats site: an NIL page in the main menu, a pay table on each team page, the user's GM with ratings and a Fire GM button, portal views of who left for money, the GM and S&C coach on staff views.
* Fix the two known bugs: market size always medium, and retention money ignored.
* Partway through, the owner asked to model the S&C coach on Football Manager's physio and fitness staff and the GM on its director of football.

## What was built

* `engine/front_office.py`: GM and S&C cards as plain dicts (so pickled live saves and the database both carry them), generation, careers, reputation, retirement, AI firing reasons, the S&C injury and recovery multipliers and the tenure curve.
* `engine/nil_economy.py`: the state on the dynasty (`nil_state`), budgets, pay sheets, the market curve, the whisperer, GM pricing for portal offers and recruits, booking of transfers and signings, the GM market (stable matching reused from `coaching_portal._gale_shapley`), Fire GM, and the views the site reads.
* Hooks in existing code, kept small:
  * `engine/transfer_portal.py`: `PortalEntry` carries `money_move`, `asking`, `previous_pay`; `populate_portal` takes `money_seekers` and `player_retention`; `resolve_all` scores a money mover's offers against what she asked; `auto_portal_offers` takes a GM `pricer`.
  * `engine/dev_stock.py`: `sc_player`, an S&C pass after the staff with its own limits; `develop_team` takes the S&C card.
  * `engine/injuries.py`: per team injury rate and recovery multipliers, never above 1.
  * `engine/dynasty.py`: the `nil_state` field, the S&C in development, and `run_offseason` now calls the front office instead of the old budget roll.
  * `api/main.py`: pay sheets and injury multipliers at season start, the front office before the portal, GM priced offers for the user's portal picks and recruits, a money mover signs only if your GM pays, and `POST /sessions/{id}/dynasty/front-office/fire-gm`.
  * `engine/db.py`: saves `nil_state` and the injury multipliers.
* Stats site: `/stats/nil/` in the main menu, a league page (budgets, spending, GMs, biggest deals, left for money, kept with a raise, front office moves), a team money page with the GM and S&C cards, the team page's Front office and Pay sections, the offseason hub showing the GM's plan and portal asking prices.
* `scripts/sc_coach_check.py`: the S&C check.

## Design choices

* **The GM decides, the coach chooses.** The head coach's targeting code is unchanged; the GM only sets the money on each offer, meets or refuses demands, and sets the pay sheet. The user's offers in the hub carry no money field; the GM prices them.
* **Pay sheets are set for each season.** When a season starts the GM pays the offseason commitments first (players kept with a raise, transfers and recruits at what they signed for, less the GM's negotiation discount), then spreads the rest of a planned payroll over the roster by quality (the share of players at the same position the player rates above), raised to a persona exponent. Stars make a lot; the end of the bench almost nothing. No player takes more than a fifth of a budget. A careless budgeter lands further from plan, up to 12 percent over.
* **Budgets** use the program's place in the league's prestige order, not raw prestige, because a new dynasty's prestige values sit close together. A score of prestige order 0.58, market 0.14, last season 0.14, boosters 0.08 and a fixed per program identity up to 0.06 maps onto the ₳50,000 to ₳20,000,000 range on a log scale. Half of last year's budget carries over; an overspend comes off next year, up to a tenth.
* **The whisperer** compares a player's pay with what the market pays players like her: the 75th percentile of league pay in her quality band, with her honors and playing time raising or lowering how good she thinks she is, and a little greed. Within 1.35 times her pay or ₳2,500 she is content. Otherwise the chance she asks grows with the log of the gap, capped at 35 percent, and falls with loyalty and for seniors. The GM meets a demand only for a player the coach wants (a starter or a player in the top 45 percent), whom the GM values at no less than 0.75 of the asking price, while the money held to keep players lasts. Refused players go into the portal through `populate_portal` with reason `nil_opportunity`.
* **GMs chase money movers.** The AI portal offers every program four offers, and nearly all of them go to the same few best players, so in a first run only 3 of 92 money movers got an offer. Now, after the coaches' offers, each GM with portal money left offers up to two money movers their asking price, if the coach would start the player (better than the program's last starter at her position), the GM thinks she is worth at least 0.75 of it, and the money is there. In a test offseason 69 of 172 money movers then signed elsewhere, from programs with a middle budget of ₳288,000 to programs with a middle budget of ₳1,000,000.
* **Retention money now works.** A kept player's raise is spent from the retention pool and her portal chance is cut through `populate_portal`'s retention input.
* **Market size fixed.** The home market comes from the program's state (live season, custom program or team file), so all four tiers now appear: 43 major, 63 large, 51 medium and 47 small in a fresh league.
* **Separate rng streams.** Every front office and money draw is keyed on the dynasty name, team, player and year. The old budget roll took two draws per program from the offseason rng; those draws are still taken so the portal, recruiting and everything after them are unchanged apart from the players who now move for money. A money mover who would also have entered the portal for another reason still consumes her three preference draws from the main stream.
* **Old saves.** Opening any page, starting a season or advancing builds the missing GMs, S&C coaches and pay sheets from the same stable streams. Removing the state and rebuilding gave identical budgets, GMs and pay.

### Taken from Football Manager

From general knowledge of the game's staff model, not its names, text or screens:

* The S&C coach works like a physio and fitness coach together: fitness builds strength and conditioning, speed work builds speed and agility, and physio both prevents injuries and shortens recovery.
* The GM works like a director of football: acts on their own within a budget, handles transfers and contracts, and is rated for judging ability, judging potential, negotiating and working with young players. Budgeting and booster relations were kept for the college money side. Judging potential sets how true the GM's price is on freshmen and sophomores, judging ability on everyone else, and working with young players raises what the GM will pay to keep or land them.
* As with a director of football, the manager does not run the money but can see what was done and why.

## The mechanics in numbers

Added in the evening audit of 30 November, read from the code as it stands. A rating of 25 to 95 becomes a unit of 0 to 1 by `(rating - 25) / 70` (`front_office.unit`).

### Budgets (`engine/nil_economy.py`)

* `score = W_PRESTIGE * rank + W_MARKET * market + W_SUCCESS * success + W_BOOSTERS * boosters * (0.5 + 0.5 * success) + identity`, held to 0 to 1, with weights 0.58, 0.14, 0.14 and 0.08.
  * `rank` is the program's place in the league's prestige order, 0 to 1.
  * `market` is `MARKET_SCORE`: small 0, medium 0.4, large 0.7, major 1.0.
  * `success` is `0.75 * win rate + 0.15 if it made the playoff + 0.10 if it won the title`. Before a first season it is `0.3 + 0.4 * (prestige - 10) / 85`.
  * `boosters` is the general manager's booster relations rating as a unit.
  * `identity` is fixed per program per world, inside plus or minus `IDENTITY` (0.06).
* `budget = BUDGET_MIN * (BUDGET_MAX / BUDGET_MIN) ** score`, which is `50,000 * 400 ** score`.
* With a budget last year, the new one is the geometric mean of last year's and the target (`SMOOTH` 0.5 on a log scale), less last year's overspend up to `OVERSPEND_CARRY` (a tenth of the target). Rounded to the nearest ₳1,000 and held inside ₳50,000 to ₳20,000,000.
* The general manager's persona splits money off for the offseason (`front_office.PERSONAS`): pays for stars 15 percent to keep players, 15 to the portal, 12 to recruiting; balanced 12, 12, 14; spreads the money 10, 10, 16.

### The pay sheet (`build_sheet`)

1. Planned payroll is `budget * rate`, where `rate = SPEND_PLAN + noise`, `SPEND_PLAN` is 0.95, the noise has standard deviation `0.015 + 0.07 * (1 - budgeting unit)`, and the result is held to 0.80 to 1.12.
2. Offseason commitments are paid first at their agreed amount.
3. Every other player gets a weight of `(PAY_FLOOR_W + quality ** k) * position value`. `quality` is the share of players at her position, league wide, she rates above. `PAY_FLOOR_W` is 0.003. `k` is the persona's exponent: 5.5 pays for stars, 4.5 balanced, 3.2 spreads the money. Position value was added later the same day.
4. The rest of the payroll is split by weight, with no player over `PLAYER_CAP` (0.20) of the budget. Money over the cap flows back to the others.
5. Booster money, when a player has any, is stored beside her pay and is not in the budget or the spending.

### What the market pays (`market_curve`, `market_value`, `standing`)

* Players are sorted into `MARKET_BINS` (40) bands of quality. The market for a band is the `MARKET_PCT` (0.75) point of league pay in that band and the two beside it. A better band is never worth less than a worse one.
* How good a player thinks she is: her quality, plus 0.05 for a national honor last season, 0.025 for an all conference honor or 0.03 for any other, plus 0.02 for 8 or more games played, less 0.05 for 2 or fewer.

### The whisperer (`offseason_open`)

1. `ask = market value at her standing * greed * position value for the year`, with greed drawn inside `GREED`, 0.95 to 1.20.
2. She is content if `ask <= CONTENT_RATIO * pay` (1.35) or `ask - pay < CONTENT_GAP` (₳2,500).
3. Otherwise the chance she asks is `min(SEEK_CAP, SEEK_BASE + SEEK_SLOPE * log2(ask / max(500, pay)))`, which is `min(0.35, 0.02 + 0.07 * log2(...))`, times `1 - LOYALTY_DAMP * loyalty` (0.8), times 0.7 for a senior and 0.8 for a freshman. A player who has already transferred never asks.
4. The general manager answers the best players first. She meets the demand when the coach wants the player (a starter, or quality 0.55 or better), the general manager's own price is at least `GM_ACCEPT` (0.75) of the ask, and the raise fits in what is left of the retention money. The retention money is the persona's share of the budget times `stretch`.
5. Everyone else enters the portal asking that amount, with one of three recorded reasons: not wanted, the general manager valued her less, or no money left.

### The general manager's judgment

* Price (`gm_price`): `market value * exp(error) * lift`. The error is a fixed draw per general manager and player with standard deviation `0.30 * (1 - judging unit)`, using judging potential for freshmen and sophomores and judging ability for everyone else. `lift = 1 + 0.12 * (youngsters unit - 0.5)` for freshmen and sophomores.
* `stretch = 1 + 0.25 * (1 - budgeting unit)`: how far past a pool a careless budgeter goes.
* `close_factor = 1 - 0.12 * negotiation unit`: the share of an agreed offer a transfer or recruit ends up costing.
* Portal offers (`portal_pricer`): if a player has an asking price the program can afford and the general manager's price is at least 0.75 of it, the offer is the ask. Otherwise it is the smallest of the coach's base share, 1.1 times the general manager's price, and the portal money left.
* Chasing money movers (`gm_money_offers`): up to 2 per program, only a player rated above the program's last starter at her position.
* Recruits (`gm_recruit_offers`): the best recruit on the coach's list is offered 30 percent of the recruiting pool, the next 15 percent, then 15 percent divided by her place in the list.

### General managers as people (`engine/front_office.py`)

* Six ratings, each drawn around `42 + 0.25 * prestige` with standard deviation 11, held to 25 to 95: judging ability, judging potential, negotiation, working with young players, budgeting, booster relations. Persona drawn 3 to 5 to 3 (stars, balanced, depth). Age 31 to 58. Starting reputation `40 + 0.2 * prestige`, plus or minus 6.
* Each season: `expected = 0.25 + 0.5 * (prestige - 10) / 85`; `target = 50 + 45 * (win rate - expected) + 20 * (win rate - 0.5) - 60 * overspend`; `reputation = 0.8 * old + 0.2 * target`. Each rating has a 30 percent chance to gain a point under age 50 and 15 percent after; from 62 each has a 30 percent chance to lose one.
* Retirement: none before 62, then `0.04 * (age - 61)` a year up to 0.6, certain at 78.
* An AI head coach fires on one seeded roll per program and year (`fire_reasons`): overspent by more than 8 percent (roll under 0.55); overspent by more than 3 percent in two of the last three years (0.60); two years in the seat or more, more than 0.18 short of the expected win rate this year and more than 0.12 short last year (0.40); budget down more than 30 percent and more than 0.10 short (0.25); a new head coach (0.08). A general manager whose contract is up and whose reputation is under 42 is let go 60 percent of the time.
* The market (`_fill_vacancies`): the free pool (under 70 years old) plus at least 6 newly generated candidates. A program scores a candidate `overall + 0.35 * reputation - 3 * times fired`, plus or minus 4. A candidate scores a job `(0.4 + ambition) * prestige + 6 * log10(budget)`, plus or minus 6. Each program lists its best 10 and the stable matching from the coaching market pairs them. A program does not rehire the one it just fired. The pool keeps its best 40 by reputation.
* The user can fire the general manager once a year.

### The strength and conditioning coach (`engine/front_office.py`, `sc_player` in `engine/dev_stock.py`, `engine/injuries.py`)

* Three ratings, each drawn around `42 + 0.25 * prestige` with standard deviation 15, held to 25 to 95: fitness, speed and physio. A new dynasty's coach has already been in place 0 to 3 years.
* Tenure: `sc_tenure_factor = min(1.0, 0.55 + 0.15 * full seasons with the program)`, so full effect comes in the fourth season.
* Injuries: `sc_injury_mult = 1 - SC_INJURY_CUT * physio unit ** 1.3 * (0.7 + 0.3 * tenure)`, with `SC_INJURY_CUT` 0.18, never under 0.82 and never over 1.
* Recovery: `sc_recovery_mult = 1 - SC_RECOVERY_CUT * physio unit ** 1.3`, with `SC_RECOVERY_CUT` 0.20. An injury of more than one week lasts `max(1, round(weeks * multiplier))`.
* Growth: a pass after the staff's teaching. Fitness teaches the strength and conditioning category (power, stamina, pass rush strength) at intensity 1.0; speed work teaches speed and agility at 0.6 (`SC_PORTFOLIO`). The offer is `85 * d * intensity * fit * coachability * ethic_term * reps * tenure`, with the same `d`, fit, success check and playing time terms as a coach. Because `d` is zero at a unit of 0.20 or less, a rating of 39 or lower teaches nothing.
* Its own limits: `SC_SEASON_RAW_CAP` 8 raw points and `SC_SEASON_OVR_CAP` 1.0 overall point a season, 5 on one rating, the pinned ceiling and the stock left. It only ever adds.
* Turnover: retirement on the same curve as a general manager. When a contract ends it is renewed 80 percent of the time if the coach's overall is 50 or more. A coach under 52 has a 25 percent chance a year to gain a point in each rating.

### Streams

Every draw is `sha256` seeded on `vb-frontoffice-v1` plus a purpose and its keys: `identity`, dynasty, team; `sheet`, dynasty, team, year; `whisper`, dynasty, team, player, year; `eval`, general manager, team, player, year; `fire`, team, general manager, year; `market`, dynasty, year; `retire`, card, year; `gm`, key and `sc`, key for new people. The S&C growth pass uses `vb-devstock-v1:sc-took`, `sc-fit` and `sc-round`.

## Checks (no test suite, at the owner's request)

* Modules import; the stats site pages render on a fresh dynasty: the NIL index and league pages, the team money page, the college team page for your program (Front office, Pay, Fire GM) and another program (no Fire GM), and the dynasty hub. Fire GM replaces the GM through `/stats/do`; a second firing the same year is refused.
* **Budget spread** on a fresh league of 204 programs: smallest ₳66,000, tenth percentile ₳186,000, middle ₳768,000, ninetieth percentile ₳3,800,000, largest ₳7,220,000 (Texas). The top of the range is reached by winning programs over seasons. Spending ran 80 to 112 percent of budget, middle 95 percent.
* **Pay spread**: tenth percentile ₳230, middle ₳6,300, ninetieth ₳108,000, ninety ninth ₳369,000, top ₳621,000. Texas pays its top three ₳579,000, ₳556,000 and ₳556,000 and its middle player ₳28,070; a small market program with a ₳66,000 budget pays its best ₳13,200 and its middle player ₳95.
* **Leaving for money** (one offseason on the fresh league with a faked season): 254 players asked for more, their GMs kept 108 with raises and 146 entered the portal for money. Before this change no player entered the dynasty portal for money (the reason existed but nothing chose it). The portal went from 850 to 969 players. Of the 146, 124 came from programs below the middle budget. Their middle asking price was ₳58,950 against ₳9,395 paid.
* **S&C coach** (`scripts/sc_coach_check.py`, 24 programs, 864 players): a poor S&C coach (ratings near 30) gave exactly the same development as none. A good one (about 90) added 4.3 points a player across speed, agility, power and stamina in the first offseason and 11.7 over three, about 0.4 overall a season, with the other ratings unchanged (the coaches lose nothing) and no rating ever lowered by the S&C pass. Injuries over a 12 week season of weekly and in game rolls: 21.3 a team with a poor S&C coach against 18.3 with a good one (14 percent fewer), and 3.75 against 3.08 weeks out per injury (18 percent shorter).
* **Two full seasons through the app** (run directly through the API and the pages, 204 programs, four game seasons to keep it short, a scratch database): start season, every week, playoffs, advance, the NIL step, the portal with three offers and a Sign now, signing day with five offers, finalize, and again. Every page in the flow rendered. Results:
  * First offseason: 200 players asked for more, 85 kept with raises, 115 entered the portal for money (portal 759 players). 44 of the 115 signed elsewhere, 38 at or above their asking price; the rest stayed home without a deal.
  * Second offseason: 172 asked, 63 kept, 109 left for money (portal 703); 44 signed elsewhere, 42 at or above asking.
  * The next pay sheets carried the commitments: 85 raises, 51 transfer deals and 29 recruit deals in the second season; 63, 55 and 44 in the third.
  * Your GM priced your three portal offers on their own (for example ₳27,340, ₳11,720 and ₳5,860, whatever amount was sent), and refused a Sign now on a player asking ₳293,100: "Your general manager will not pay the ₳293,100 Rin Shimizu is asking."
  * GMs fired by AI head coaches: 6 after the first season, 24 after the second (new head coaches wanting their own GM, overspending, contracts not renewed, boosters stopping after a bad year), 30 in all, every seat refilled from the market. 25 S&C coaches changed after the second season, mostly contracts ending.
  * Injuries in the real seasons, four games each: programs with a good S&C coach (injury rate 0.88 or lower) had 12.7 and 11.3 injuries against 15.6 and 14.8 for programs with a poor one (0.97 or higher), and 3.5 and 3.7 weeks out against 3.7 and 3.8.
  * Budgets in the third season ran ₳66,000 to ₳10,711,000, middle ₳717,000; spending 81 to 112 percent of budget.
  * A database save and load kept every GM and the pay sheets.
* **Old save.** Removing the state from a dynasty in season and pickling it, then opening the team page, rebuilt identical budgets, GMs and pay.

## Left open

* The site's My Team builder (one season mode) still lets the user set NIL amounts and lock players with retention money. It has no GM; it was left alone because another change is editing its portal page at the same time.
* A save loaded mid season gets its S&C injury multipliers at the next season start.
* Budgets were checked for one offseason. Whether money concentrates talent over many seasons (money buys players, players win, winning raises budgets) needs a long replay; prestige regression and the one fifth cap are the brakes today.
* GMs do not poach each other yet, and the head coach's satisfaction does not yet react to refused wants. (Superseded the same day: a general manager with a good name can now be hired away by a bigger program. The owner did not want coaches upset with general managers, so that part was not built.)
* The database save does not carry the development ledger (an older gap, left alone).
