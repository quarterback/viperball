# NIL, the general manager and the strength and conditioning coach

30 November 2026. This run built the NIL economy, a general manager seat and a strength and conditioning coach for every program, on the owner's decisions after the design study ([design_nil_and_general_manager.md](design_nil_and_general_manager.md)). The study was input; the owner's decisions were the rules.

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
* GMs do not poach each other yet, and the head coach's satisfaction does not yet react to refused wants.
* The database save does not carry the development ledger (an older gap, left alone).
