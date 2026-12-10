# After action record: Biscuit, the betting app that replaces DraftyQueenz

December 9, 2026

## What was asked

Ron speed runs seasons without taking over a team and wanted something to do in them. DraftyQueenz had not been touched since the sport moved to thirteen a side: its odds came from prestige, its totals sat near 26 when games now average about 60, and its look was a long form page. He asked for prop bets and prediction markets on the sport, built to look and work like a real betting app so he can see how those apps hook people, for data and for immersion. The money should stay apart from the game but be large, at NIL scale, and an account should keep his results across single seasons and dynasties. The book should move between beatable and harder from one stretch of the season to the next, without being made hard on purpose. Partway through he renamed the app Biscuit, sent three licensed webfonts for its wordmark, and said the money is bucks (₳), the NIL world's currency, with status levels like real apps as his winnings grow.

A design brief from another agent (PR 485, `docs/design_sports_markets_interface.md`) arrived during the build. It was taken as input. Its layout, honesty and research ideas were used. Two of its rules were not, because Ron's own words differ: it ruled out deposits and any accumulation, and it ruled out persuasion patterns. Biscuit keeps free deposits, lets winnings pile up in bucks and adds status levels, and it builds the persuasion patterns behind a switch so they can be studied on and off.

## What was built

1. **The account** (`engine/dq_account.py`): tables `dq_accounts`, `dq_ledger`, `dq_bets`, `dq_settings` and `dq_events` in the main database, outside any session, so the account outlives every save. It opens with ₳250,000; deposits add ₳100,000 and are counted, so net shows winnings against what was put in. Settlement follows book rules: a lost leg loses a parlay, a push or void leg drops out, all pushed or void returns the stake. `lifetime()` gives balance, net, betting profit, record, return on stakes, a per season table and the ledger for the balance chart.
2. **Status levels:** six levels from Walk-on to Hall of Fame on lifetime winnings (the profit on won bets, which losses never take back, as real loyalty points work). Each level multiplies the book's limits, from 1× to 10×. A level up shows on the board and goes in the research log.
3. **The book** (`engine/dq_book.py`): it starts teams from roster quality and learns from every finished game (strength, offense and defense, home edge, spread of results, league rates for every prop, first score shares). Lines sit on quarter points so a half point bell can't push them. Prices carry real book margins spread by the power method, so long shots carry more of the margin. Each market family has a hidden sharpness that drifts every three weeks, from about 0.45 to 2.2 times its normal error; the book report reveals each stretch once it ends.
4. **Markets:** moneyline, spread, total, team totals, first score (seven ways), any pindown, any discount, total ends in a half point, bells, touchdowns, snap kicks and free kicks, flags thrown, a call overturned on review, a coach challenge. Parlays up to 12 legs.
5. **Glue** (`engine/dq_service.py`): the book lives in the session, so it is saved with the season. Bets settle in `_persist_box_scores`, which every college sim path runs, and again when the page opens. A slip made from a changed board is refused (a quote version on the board), and a game already played can't be bet.
6. **The app** (`stats_site/router.py`, `templates/college/book.html`, `templates/book_account.html`, `templates/_book_kit.html`): a dark sportsbook panel with modes for Sportsbook, Markets, Fantasy and Activity. The board has paired team rows with spread, total and win columns, and the bet slip sits in a rail beside them. A game page lists every market by family. The slip shows cost, profit if it wins and total return as separate figures. Bet tickets show each leg with its final score. The account page lives at `/stats/biscuit`. Markets is honest that it is not built yet. Fantasy points to the classic DraftyQueenz page.
7. **Wordmark and type:** Heilo Champion for the wordmark only; Mid Century Sans for money and odds (Heilo's zero reads like an eight at small sizes); MIT Quailav for the rest. The fonts are under `stats_site/static/fonts/biscuit/` with their license CSS kept as sent. The repo is private.
8. **Study settings:** persuasion patterns (off at first) add a "Winner!" banner that shows only wins, a filled in stake and quick stake buttons. The research log (on at first) records page views, placed and refused slips, settlements, level ups and setting changes, each with the persuasion setting, and downloads as CSV.
9. **Rename:** the season menu, home page promo and other links say Biscuit; the old `/draftyqueenz` address redirects; the old fantasy page moved to `/draftyqueenz/classic`. No engine class or saved field was renamed, so old saves load.

## Unslop pass

Ron pointed to unslop (heydamir/unslop, CC BY 4.0), a checklist for interfaces that look machine made. Biscuit was checked against its signs and fixed:
- The gradient on the win note, the gold status pill and the green underline on the menu are gone.
- One ink neutral ramp with white hairlines replaces the slate panels, and floodlight green is the only accent.
- Weights are 500 and 600, not 700 and 800.
- Uppercase tracked labels are now sentence case; only the wordmark stays in capitals.
- Buttons, menus and tags are 8 to 10 pixel controls, not round pills.
- The primary button is off white with dark text.
- Spacing is on a 4 pixel grid.
- The account page leads with one large figure (net) and three smaller ones instead of eight equal cards; the rest moved into a line of text.
- Only color, background and border animate, on one easing curve.
- The "Winner!" banner stays, but only with persuasion patterns switched on, since showing it is the point of that switch.

## Checks

- `tests/test_biscuit.py`, 9 tests: quarter lines, margins, sharpness range and repeatability, every leg kind settling, first score reading, parlay push and void rules, stale slips and played games refused, status levels, and a full run through the app (board, singles, parlay, a simulated week settling every bet, activity, report, account, deposit, research log, the persuasion switch).
- A 40 team, 10 game season run through the book: moneylines were calibrated by bucket (book 0.49, result 0.50 in the middle bucket). Betting every price at random returned 0.83 to 0.96 per unit staked by market, 0.75 on first score. Betting only where the book's own unjittered number showed value returned 1.03 to 1.17, so the book can be beaten by someone who reads the sport, mostly in soft stretches and on props.
- After the unslop pass, a smoke run only, as Ron asked: the Biscuit tests, the frozen NiceGUI check and the root redirect check (11 passed), plus screenshots.
- Screenshots at desktop and phone width of the board, a game page, activity and the account.

## What went wrong and was fixed

- The first margin method added the same share to every price, so blind bets on props with long shots could make money. The power method fixed it.
- The defense prior had the wrong sign: a weak team was given a strong defense, so two weak teams drew a total near 32. Fixed; totals now sit near the league average.
- Heilo Champion's zero looked like an eight in odds. Odds and money moved to Mid Century Sans.

## Left for later (first build)

Player props, same game parlays, odds boosts, cash out, closing line value and a lens that labels each persuasion pattern with its true margin. The Markets mode (futures on champions, awards, firings and commits, with an honest order book). Fantasy rebuilt for thirteen a side. Live betting on game replays was ruled out by the brief's rule that a known result can't be bet; a replay mode would need to hide results first.

## Second build: every feature

Ron then asked for all of it: fantasy, the prediction market, player props, same game parlays, odds boosts, cash out, the Markets mode with futures and a thirteen a side fantasy contest.

1. **Player props** (`engine/dq_book.py`): the book now learns each player from her box scores, shrunk toward her position's average for her first three games. Each game lists all purpose yards for the top two players, a touchdown yes or no for players with at least an 8 percent chance, kick pass yards for a passer who throws for 40 or more, and tackles for the top defender. A player who doesn't play voids the leg. Margin 8 to 10 percent, limit ₳100,000.
2. **Same game parlays** (`engine/dq_sgp.py`): each game on the board carries the book's own model (margin and total with their spreads, rates for the count props, first score shares, player means). Legs from one game are priced together from 6,000 played out games seeded by the legs, so a quote is the same every time. Margin 10 percent plus 4 points a leg past two. Legs that land together less than once in 400 games are refused. A moneyline and spread on the same favorite came out at 1.85 against 2.85 multiplied. The slip quotes as you add legs. A group keeps its price while two of its legs still stand.
3. **Odds boosts:** three a week (an upset special, a scorer and a points total), 30 percent more winnings, singles only, ₳25,000 times status. With persuasion patterns off each card says whether the boost beats a fair price; with them on it doesn't.
4. **Cash out:** full return times the book's chance the bet still wins, less 6 percent. Same game groups use their joint chance. A ticket with a lost leg can't be cashed.
5. **Markets** (`engine/dq_market.py`): Yes and No shares paying ₳100 on national title, playoff and conference title questions, priced by a logarithmic market maker (liquidity 25,000, 18,000 and 12,000 shares), 1.5 percent fee each way, sell back at the market. The season model plays out the rest of the schedule 400 times from the book's ratings, picks conference champions and the playoff field the way the season does and plays the bracket. After each batch of results a trader labeled Desk (AI) moves each price 60 percent of the way to the model, and every trade, yours or the Desk's, is on the market's chart and trade list. Markets resolve from the season itself: the champion, the announced playoff field and the conference champions when the regular season ends. On a full 344 team, 2,064 game season the model takes about half a second and the Markets page opens in under a second.
6. **Fantasy** (`engine/dq_fantasy.py`): eight slots under a $50,000 cap (Zeroback, Viper, two flankers, Upback or Split End, flex, two defenders). Salaries from $3,000 to $11,000 follow projections. Injured players who are out that week are left off. Main slate ₳25,000 for 50 and High roller ₳250,000 for 20, filled by AI managers labeled as AI who build from the same pool with their own taste. 12 percent rake, top fifth paid. Every lineup is scored from the real box scores when the week is played, and standings show after.
7. **Account:** `dq_positions` and `dq_entries` tables. Status now counts profit from market positions and fantasy entries as well as bets. Activity lists open bets, market positions and fantasy entries.

### Checks (second build)

Smoke only, as Ron asked: `tests/test_biscuit.py` (now 13 tests, adding market buy, sell back and resolution, a fantasy lineup entered and settled with a 50 entry field, and same game parlays, boosts and cash out), the frozen NiceGUI check and the root redirect check: 15 passed. Screenshots of the market list, a market page after a buy, the fantasy pool and lineup, and activity, at desktop and phone width, with no script errors.

### Left for later

Markets on awards, coach firings and recruits. Closing line value. A lens that labels each persuasion pattern with its true margin. Live betting stays out, because a known result can't be bet.

## Microcopy pass

Ron sent three writing guides: Material Design's UX writing best practices, Microsoft's guide to describing interactions with UI, and Shopify's piece on microcopy that influences buyers. The Material page only renders with JavaScript, so it was read in a local browser. What changed:

- **Errors** follow Shopify's acknowledge, explain, instruct order. Every refusal now says what to do next: "This parlay would return more than ₳25,000,000, the most at your status. Lower the stake or remove a leg." "Your lineup is $1,400 over the cap. Swap a player for a cheaper one." "No open slot takes a Viper. Remove a player from a slot that fits her, then add her again." Over 30 messages were rewritten.
- **Consequences and undo**, from Material: beside every action that moves bucks the page says what happens to the balance and how to undo it, in neutral words. The bet slip, the market trade ticket and the fantasy contests each have that line, and the fantasy entry says a later lineup change doesn't change an entry.
- **Confirmations** say what happens next: "Parlay placed. It settles when its games are played." "Entered the Main slate for ₳25,000. Results come in when the week is played." Removing a player names her.
- **Verbs and abbreviations**, from Microsoft and Material: select a price, enter a stake, choose a contest; "Pick" is gone from instructions and "vs" became "against". Buttons say what they do: "Buy shares", "Clear lineup" (a new button; the route already existed).
- **Persuasion copy**, from Shopify's list of nudges: urgency ("Each boost ends at kickoff"), reassurance ("Cash out anytime before your last game is played") and goal progress ("₳X more in winnings reaches Scholarship, with higher limits"). They show only with persuasion patterns on, where the plain line instead says how to undo a bet and that cashing out pays less than fair value. Each nudge is true.
- **One confirmation, not two.** The site banner and Biscuit's own note both showed every confirmation and error. Biscuit pages now set `own_flash` and the site banner steps aside.
- The style guide's Words section gained Errors, Consequences and undo, and Persuasion copy, with live examples.

Checks: smoke only, the Biscuit tests (the season test now checks the plain and nudging lines swap with the switch and that a confirmation shows once), the frozen NiceGUI check and the root redirect check, 15 passed.

## Fantasy uses the game's own scoring

Ron asked for fantasy to use Viperball's scoring: a touchdown is 9 and a discount, a different kind of touchdown, is 6. Fantasy had used football numbers (6 a touchdown, 3 a snap kick, 2 a place kick) and only counted interception returns as discounts. Now every scoring play gives the player who made it what it is worth on the scoreboard: 9 per touchdown, 6 per discount (an interception, punt, kick or blocked kick returned for a touchdown, from the box score's `discounts`), 5 per snap kick, 5 per free kick after a mark, 3 per field goal and 0.5 per bell. Yards, tackles, sacks, interceptions and the kick pass thrower's credit stay as they were. Safeties and pindowns aren't credited to a player in the box score, so they don't score in fantasy. A scoring version in the fantasy state makes an existing season relearn every player's average under the new values, so projections and salaries follow. Checks: the Biscuit tests (a new one checks each play's value), the frozen NiceGUI check and the root redirect check, 16 passed.

## New logo, and persuasion patterns start on

Ron sent a logo: BISCUIT in beveled gold letters with a dark inline and a teal to green outline, on navy. It was cut out of its background (a flood fill from the corners over the dark navy, which the continuous teal outline keeps out of the letters, with a light feather on the edge), cropped tight and saved as WebP at 448 and 896 pixels wide under `stats_site/static/biscuit/`. The `wordmark` macro in `_book_kit.html` shows it 44 pixels tall (34 on phones) with the alt text "Biscuit" at the top of the app and the account page. It replaces the Heilo Champion type wordmark and its green dot; Heilo's stylesheet is no longer loaded, and the font files stay in the repo. The style guide's type table, signature and rules now describe the logo: its gold and teal stay in the logo, and the app keeps one green accent.

Ron also said persuasion patterns should start on. The default for that setting is now on; an account that already saved the setting keeps its saved choice. The season test now checks the nudges show at first and give way to the plain lines when switched off.

While checking the logo, the boost cards showed the struck old price in its own small box, because the price button style reached nested spans. The style now applies only to the button's own span.

Checks: smoke only, the Biscuit tests, the frozen NiceGUI check and the root redirect check, 16 passed, plus screenshots of the app top at desktop and phone width.

## Eyebrow labels removed, and a content pass

Ron asked for all eyebrow text to go, and for every word in Biscuit to be checked against the 18F content guide, with the federal plain language guidelines for microcopy and AP style as backup. The 18F guide now lives at guides.18f.org (the .gov address no longer resolves), and plainlanguage.gov now redirects to digital.gov. Both were read in this session.

**Eyebrows.** Small labels stacked above a value or a name are gone. Figure cards (Balance, Net, Yes, Model estimate) put the label and the number on one line. A fantasy lineup slot shows its name in a column beside the player. The line above the odds on a price button (-2.75 over -110) stays, because it is the bet itself.

**What the guides changed.**
- Active voice that names who acts: "Biscuit refuses the slip and shows you the new prices", "The book prices legs from one game together", "Biscuit scores every lineup from the real box scores".
- "You" and contractions throughout; positive wording where there was a choice.
- Numbers: one through nine spelled out in sentences, numerals in headings and labels ("Last contest, top 10").
- Percent spelled out in sentences ("a 37 percent chance", "after its 6 percent cut"), % kept in labels.
- Round amounts of a million or more read as a numeral and a word in sentences (₳2.5 million); exact balances stay in full. A `bucks` helper does this in the templates and in error messages.
- The serial comma.
- Words in place of symbols: middle dots became commas, × became "times", check marks on bet legs became "Won", "Lost", and "Tie".
- Abbreviations spelled out: O and U are "Over" and "Under" on the board, "Post" is "Postseason", "+10k" is "Add ₳10,000", "Max" is "Bet the maximum".
- Betting terms explained where they first show: "A parlay joins 2 to 12 picks, called legs", "Tie, stake back" and "Void, stake back" for a push and a void, "Moneyline and spread" for the family that was called "Sides", "At stake" for "Riding".
- A cash out now says it can't be undone.

**Where the guides and the repo differ.** 18F sets off phrases with em dashes; the repo's rule is no dashes in prose, so Biscuit has none. Scores and records keep their hyphens.

The style guide's Words section lists these rules. Checks: smoke only, 16 passed, and a screenshot of the board and slip with the longer labels.

## Patterns from real apps, role tokens, and the mascot

**Research.** Ron asked for research on the interface patterns real sportsbooks, prediction markets, and fantasy apps use, built into Biscuit. A research run read help pages, operator blogs, and store listings for DraftKings, FanDuel, bet365, BetMGM, Hard Rock Bet, Kalshi, Polymarket, Robinhood, PredictIt, Underdog, PrizePicks, and Sleeper, and marked each pattern as confirmed by a source or only widely known. Several sources would not load, so labels on some apps are unverified.

**Built**, because they fit a game simulated a week at a time:
- Market cards: the chance as a large figure, Yes and No price buttons that open the trade ticket on that side, a sparkline, and shares traded. Chips for the kind of market, and sorting by chance, biggest moves, or shares traded (Kalshi, Polymarket, Robinhood).
- On a market's page: a rules drawer with the source and when trading closes (Kalshi), a chart that fits its prices with season and four week ranges, gain or loss on each position, and price by order size. That table is the honest stand in for an order book, since a market maker sells every share here.
- Fantasy: a contest lobby table with fee, prize pool, entries, places paid, and first place (DraftKings), a salary bar with the average left for each open slot, and the share of AI managers who drafted each player.
- Activity: Open and Settled tabs (BetMGM), with closed market positions in Settled. Tickets show "To win" and "Total return" apart (Robinhood's profit and payout).
- Sportsbook: a slip bar fixed to the bottom of a phone screen with the pick count and what it wins, and chips on a game's page that jump to each kind of market.

**Not built**, with reasons: live and in play betting, price flashes, and early payouts need games that play in real time. Profit boost tokens, a flex parlay, editing a placed bet, more or less pick cards, and a news feed are each a new feature, not a pattern; they are open for later.

**Material 3.** Ron asked whether Biscuit should move to Material 3. The answer given was no for the look (real betting apps use their own dense, dark systems, the site has no build step, and the logo art is sports brand art) and yes for its structure. So every token was renamed to a Material style role (surface, surface container, on surface, primary, outline, error, inverse surface), and type sizes, corner sizes, and weights now come from named scales. Three sizes moved by one pixel to land on the scale (11 to 12, 16 to 15, 17 to 18). The style guide has a Token scales section with the states written down.

**Mascot.** Ron sent two mascot images. The round badge was cut from its background and sits beside the wordmark at the top of the app. The full mascot with its lettering sits on the account page beside the status ladder.

**Fixes found on the way.**
- Net on the account page fell when a market position was bought, as if the cost were lost. Net now counts open positions at cost and open fantasy fees as in play. A test covers it.
- Fantasy lineup rows did not line up; the slot name, player, and salary now sit in three columns.
- The player table was too wide for its space and cut off the Add button; position and team now share a column.
- A stray space sat before the comma in the status badge.

Checks: smoke only, 17 passed. Screenshots of the market list, a market page, fantasy, the account page, and the phone slip bar were looked at after the changes.

## Visual refresh

**Ask.** Ron asked for Biscuit to look like a modern consumer betting app, with every rule, route, word, and number kept. The order was the shared theme and top bar first, then Markets, Fantasy, and Sportsbook one at a time.

**Theme.** The surfaces are now layered slate (#0B0E14 page, #131822 cards, #1C2333 controls) with 8 percent white hairlines. Three accents each mean one thing: emerald (#10B981) for the main button, Yes, a chosen price, and money won; rose (#F43F5E) for No and losses; amber (#F59E0B) for boosts, prize pools, and status progress. Every number uses tabular figures. Column headings and small labels are muted capitals at 11 pixels.

**Top bar.** Logo, week pill, and a status pill with an amber progress bar on the left. On the right, the balance and the deposit button share one wallet pill beside Account. The four modes are one segmented bar, and Activity carries a count badge.

**Markets.** Each card has a team badge in the school's color, the chance in bold with a bar under it, and tinted Yes and No buttons that fill on hover. A market's chart has an emerald fill and a dashed line at ₳50 when the chart reaches it, or at the middle when it does not. The trade ticket has a tinted Yes and No switch, quick amounts, a payout callout, and a button that names the side. Table copy buttons are small icons at the end of each heading.

**Fantasy.** Contests are cards with a trophy, the prize pool in amber, and the entry button. The player list has a position pill, the matchup under the name, bold salary, and an Add button or an In lineup badge; its last column stays in view. The lineup card stays pinned, with a salary meter on top, dashed open slots, and a small remove button on filled ones.

**Sportsbook.** Boost cards have an amber border and glow, a boost tag, the old price struck through, and the new price in amber. Game cards show a team badge by each name. A chosen price turns emerald with a check mark. On phones the slip bar is a floating pill with a count badge.

**Where the spec was not followed, and why.**
- The spec wrote "Lvl 1/6", "Max", bullets between words, and "$" for bucks. The words on the site stayed as they were, since the ask also said to keep the copy and the repo's content rules spell words out. Fantasy salary already used "$".
- The deposit button still names its amount ("Deposit ₳100,000"), because a button that moves money should say how much.
- Quick amounts on the trade ticket show only when persuasion patterns are on, like the quick stakes on the bet slip. The README says so.
- Chosen prices use dark text on emerald. White on that emerald fails the contrast rule.
- The floating slip pill is for phones and narrow windows. On a wide screen the slip is already pinned beside the board.

Checks: smoke only. Screenshots of every view at desktop width and of the Sportsbook and Fantasy at phone width were looked at; no script errors, and the player table does not overflow its card.

## Copy pass to betting app terms

**Ask.** Ron asked for a copy audit: the text read like explanations, and he wanted the short terms real sportsbooks, fantasy apps, and prediction markets use, with no teaching paragraphs and the rules moved into info tooltips. This reverses the plain language voice of the earlier content pass, for Biscuit only. The README now records the exception.

**What changed.**
- A new info tooltip (a small i button) holds every rule that used to sit in body text: slip rules, wager limits, market rules, slippage, the desk, trading, fantasy salary, contest rules, the player pool columns, book sharpness, status, net, and both study settings. It opens on hover, focus, and tap.
- Sportsbook: Odds Boosts with "Max Wager ₳25,000 • Singles Only • Locks at Kickoff"; columns Matchup, Spread, Total (O/U), Moneyline (O/U and ML on phones); "+26 Markets ›" with a tag; O and U on totals; Bet Slip with Wager, To Win, Payout, quick amounts (+₳10K, Max), and Place Bet; the phone pill reads "Bet Slip (1) • Est. Return".
- Markets: "Season Futures • Contracts settle at ₳100"; "← All Markets"; "Implied Probability • 50% Midline"; Amount (₳), Max Payout, Buy Yes or Buy No, "Includes 1.5% fee • Dynamic AMM pricing"; AMM Slippage Tiers; Recent Activity; Vol, Unrealized, Settled.
- Fantasy: pills for roster size, cap, and scoring; Player Pool columns Player, Pos, Matchup (ARK @ BAMA, player's team in bold), FPPG, Proj, Salary, Rost%; short positions and slots; Remaining and Avg Rem / Player; Rank, FPTS, DNP in results.
- Tickets, Activity, the book report, and the account page use the same terms: Wager, Push, Cashed Out, At Risk, Season P&L, ROI, P&L by Market.
- Team badges now use each school's own abbreviation from its team file. Initials alone gave three schools the same "AS".

**Where the spec was changed to stay true.**
- "Lineups lock at kickoff" became "Lineup locks on entry". An entry keeps the lineup as it was when entered.
- "Live Box Scoring" became "Box Score Scoring". Lineups score when the week's games are played, not live.
- "Est. Return" on the slip pill is the full return, wager included. The old line showed profit only under a different name.
- The midline label says 50% only when the chart's range reaches 50. Otherwise it names the middle value.
- The boost terms show whether persuasion patterns are on or off, since they are facts. With patterns off, each boost still shows its edge.

**Not changed.** Error and confirmation messages from the engine keep full sentences, since an error must say what to do. Market names made by the engine (Total points, First score of the game) keep their case. The rest of the stats site keeps its plain language voice; this pass covered Biscuit only.

Checks: smoke only, 17 passed, with the tests' expected strings updated. Screenshots of the Sportsbook, a market, Fantasy, the account page, and the phone board were looked at; no script errors.

## Trading view

**Ask.** Ron asked for the Sportsbook and Markets to make sense at once to someone who knows stocks and options better than Vegas odds, with a switch between a Trading format (multiplier and percent, the default) and American odds.

**What was built.**
- An odds format setting (`odds`: `trade` or `us`) in the account settings, with a two button switch in the top bar and a radio pair on the account page. A new route, `POST /stats/biscuit/odds`, sets it and returns to the page. Anything else is ignored.
- Price buttons in Trading show the condition on top (+4.25, O 62.25, Win), the multiplier in bold, then the implied chance and the American price in small type. Boost buttons show the old multiplier struck through.
- `dq_book.explain()` writes one line for each selection saying exactly when it wins. It covers every market kind on the board: sides, totals, team totals, counts, yes or no props, first score, replay props, and player props, with "Void if she doesn't play" where that applies.
- The bet slip and the trade ticket read as an order preview: Cost, Implied Win Chance, Return Multiplier (Odds in American), Net Profit, Total Payout. A parlay shows the chain of leg multipliers and its product, then the same game price from the quote route, which now also returns the uncorrelated product as a multiplier.
- Market cards and pages show each side's price with its chance and its most it can return as a multiple.
- Activity marks open positions to market: shares at average cost, last price, market value (what selling now returns after the fee), unrealized gain or loss in bucks and percent, and a total line for the whole book of positions.
- The book report opens with an alpha ranking of the last closed block, weakest pricing first, and marks the highest cell in each block of the full table.
- The research log adds the odds format to every entry.

**Where the spec was changed to stay true.**
- The examples "wins by 5+ points" for −4.25 and "63+ points" for Over 62.25 would be wrong here. A bell is worth half a point, so margins and totals move in halves: −4.25 wins at 4.5 and Over 62.25 wins at 62.5. The +4.25 example ("loses by 4 or less") was already right.
- A moneyline line also says a tie returns the stake, since a tied game is a push.
- On the board, the condition reads +4.25, O 62.25, and Win, with the team name at the left of the row. Team names inside a 104 pixel button would not fit. A game's own page shows the full label (Arizona Win, Over 66.75).
- The implied chance for several singles is left off, since no one figure describes them; each leg shows its own. The multiplier row then reads "if all win".
- "Max Return" multiples on market cards leave out the fee; the trade ticket's Return Multiplier includes it.
- Alpha is the book's hidden error level for the last closed block. The block in play stays hidden, as before, so the report can't be used to read the current board.

Checks: smoke only, 19 passed, with two new tests: the win condition lines and the format switch (default, switching, the account form, and a bad value ignored). Screenshots of the board with a three leg same game parlay, a market's ticket, Activity with a position, the alpha ranking, the American board, and the phone board were looked at; no script errors.

## High stakes

**Ask.** Ron passed on a High-Stakes Expansion spec and a ready made prompt for it. It asked for more market variety, deeper liquidity, bigger stakes, Desk badges and one click selling in Markets; alt lines, milestones, a stronger SGP badge and a fair value badge in the Sportsbook; and two big fantasy contests with a scoring pill and Big Play tags.

**What was built.**
- Markets: three new kinds of contract. Win totals (`wins|Team|N`, "Will Team win N+ games?"): one line for each of the 24 likeliest playoff teams, set where over and under are closest to even, from a wins count added to the 400 run season model. They count regular season wins and resolve as soon as the answer is certain. Player awards (`award|Award|Team|Player`): the Persephone, Best Zeroback, Best Viper and Bellona awards, up to six contenders each, priced by `award_model()` from the award module's own scoring of the stats so far, with noise that shrinks as the season goes. They resolve from `finalize_season_awards()` once the season's honors are ready. Weekly specials (`special|Week|kind`): 3+ discounts in the week, any team scoring 60+, and a top 5 team losing, priced from the book's game models and resolved when the week is final. The top 5 is stored with the contract when it lists.
- The market maker's depth went up eight times. Stored contracts are rescaled once on load, with b and both share counts multiplied together so no price moves.
- One order may spend ₳250,000 times the status multiplier, up to ₳2,500,000 at Hall of Fame. The Max quick button stops at that limit.
- `card_stats()` gives each card its change since the week began (Wk Δ), the Desk's last move (Desk Shift), volume in bucks, and the Desk's edge (model against price). Cards and market pages show a Desk Edge badge at 3 points or more. Market settlement now runs before the Desk trades, so a contract the season has already answered is never traded first.
- Activity: every open position has a Sell button that closes it at the market and returns to Activity. The market route now honors a `_back` address inside the same Biscuit page.
- Sportsbook: four alt spreads (6 and 12 points each way) and four alt totals (9 and 18 points each way) on every game, priced from the same jittered game model as the main lines. Milestones: 2+ touchdowns for the likeliest scorers, and 150+ all purpose yards for the top yardage players. All of them settle, explain themselves on the slip, and price in same game parlays. The slip heading shows an SGP badge with the correlated price when a parlay shares a game. With persuasion patterns off, boosts show a +EV or −EV badge.
- Fantasy: the Whale Bowl (₳1,000,000, 10 entries, ₳9,500,000 to the winner) and the Boss Battle (₳500,000, one on one against The Sharp (AI), ₳950,000 to the winner). Both keep 5 percent. The Sharp is the best projected lineup under the cap, built by filling on projection and then improving one swap at a time. A scoring pill reads TD 9 • DISC 6 • KICK 5 • FG 3 • BELL 0.5, and a Big Play Upside tag marks players who get at least 45 percent of their points from plays worth 5 or more (about 1 in 20 of the pool four weeks in). Fantasy history now stores big play points, so player averages are learned once more.

**Where the spec was changed to stay true.**
- Sportsbook limits stay where they were. The prompt's Walk-on limits (₳50,000 straight, ₳10,000 parlay) were 20 times lower than the current ones (₳1,000,000 sides, ₳250,000 parlays, ₳25,000,000 parlay return), against the spec's own aim of bigger stakes.
- "Successful Challenge" already exists as the overturn prop. The box score counts calls reversed by a challenge or the booth together, so a challenge only market could not be settled honestly.
- Coach and program markets, head to head futures and market parlays were in the spec's notes but not its prompt, and were left for later.
- Persuasion on already had the winner banner, a filled in wager, quick buttons and cash out with the 6 percent cut. The market ticket's quick amounts moved up to ₳10K, ₳50K, ₳100K and Max.
- The 60+ special counts a team at 60 or more. Scores move in half points, so 59.5 is the highest score that misses.
- Big Play Upside started as the top eighth by big plays a game, but that only tagged the top projected players again. It now marks players whose points lean on big plays, which is what upside means.
- The top 5 special lists only once a poll or a record ranks teams; before week 1 there is no top 5.

Checks: smoke only (the Biscuit tests, the frozen NiceGUI check, and the root check), with one new test covering winner take all payouts, the depth rescale, the order cap, alt line and milestone settlement, SGP pricing of a milestone, the new market kinds, selling from Activity, the new contests, and The Sharp's lineup. A scratch run played six weeks and confirmed specials settle and award markets list. Screenshots of win totals, awards, a special's trade ticket, Activity with Sell, the board, a same game parlay with the SGP badge, the contest lobby, the player pool, market cards after a Desk trade, and boosts with persuasion off were looked at; no script errors.

## Paging and tabs

**Ask.** Ron asked whether the new markets came with pagination or tabs, since one long scroll would not work.

**What was built.**
- A shared pager (`bk.pager` in the kit, `_bk_page()` in the router) for Markets (24 cards a page), the player pool (25 players a page), and settled bets and positions together (20 a page). A page number past the end falls back to the last page, and a bad one to the first.
- Markets tabs show how many open markets each holds, and tabs with none are left out.
- A game's page groups its markets into tabs: Main, Alt Lines, Team Totals, Players, Scoring, Officiating. Each tab shows its count and how many of its prices are picked. The tabs switch on the page itself, so picks in other tabs stay on the slip; arrow keys move between tabs, and without script every group shows.
- The board shows ten games a page with a team search. Paging there is also on the page, so picks made on page 1 stay on the slip while you browse page 3.
- The fantasy position menu became a row of position chips.

Checks: smoke only, 21 passed, with a new test for the pager's edges, the market page sizes, the game tabs and the pool pager. On a 60 team league: 109 markets on 5 pages, 28 games on 3 board pages, a team search, game tabs with a pick held across tabs, and the pool pager were looked at; no script errors.

## Phase 2 markets

**Ask.** Ron asked for coach and program markets, head to head season futures, market combos, smoke tests for their settlement, and updates to the README and style guide.

**What was built.**
- Program markets under a Program tab: Top 5 and Top 10 in the final regular season poll, Undefeated in the regular season, and Coach of the Year by name. The Desk prices them by playing the rest of the regular season 400 times; Coach of the Year uses the honors' own score shape. Top 5 and Top 10 read the last poll taken in a regular season week. Regular season records are counted from the schedule's final scores, never from the standings, so a postseason game cannot change an answer.
- H2H markets under an H2H tab: close pairs by book rating within each conference (two a conference, twelve at most), frozen once listed. Better Record breaks ties by win percentage, head to head result, point differential and points scored. Higher Final Poll Rank falls back to the record rule when neither team is ranked. The tiebreakers are spelled out in the rules tooltip.
- Combo Tickets: 2 to 4 Yes or No legs added from any market card, kept on the session until placed or cleared. Legs that share a team, an award or a week's specials are refused. Each leg prices at 1 over its chance plus the 1.5 percent fee, and the legs multiply. Stake and payout are capped by status. A combo is placed as a bet in Activity, settles when every leg has resolved, and cannot be cashed out.

**Where the spec was changed to stay true.**
- The final poll is the last regular season poll. The league takes no poll after the postseason, so that is the last one there is.
- When neither team in a rank duel is ranked, the record rule decides instead of calling it a tie.
- Coach of the Year lists only where the season's honors name one, which needs a title game. The Desk cannot know the improvement part of the honors formula ahead of time, so its price leans on record and conference titles.
- A combo leg never prices under 1.01x, so a near certain leg cannot add risk free multiplier.
- Combos are bets, not market orders. They do not move prices, so a big combo cannot push the price a leg is quoted at.

Checks: smoke only, 24 passed, with new tests for program settlement (top 5 and top 10 from the last regular season poll, a poll after the regular season ignored, undefeated at the first loss), H2H tiebreakers (a tie game counting half, head to head, point differential, both unranked), Coach of the Year from the honors, and combos (same team blocked, the 2 to 4 rule, pricing, the stake cap, placing through the page and settling to a win). On a 60 team league the Program and H2H tabs, the Combo Ticket with two legs, and an H2H rules tooltip were looked at; no script errors.

## Phone pass

**Ask.** Ron sent a phone screenshot of the board: team names cut to "Arkan..." and "North ...", a typeface not made for phone screens, and one long paged list with no way to find a conference or the ranked games. He pointed out that the earlier study of real apps had not been applied to the phone layout.

**What the real apps do, and what was built from it.**
- Type: the big books and market apps use the device's own interface face or a close grotesque, with tabular figures. Biscuit now uses the system stack (SF Pro, Roboto, Segoe UI). The licensed faces stay in `stats_site/static/fonts/biscuit/` but are not loaded.
- Finding games: sportsbooks lead college football with a Top 25 or featured view and let you pick a conference from a row of chips that scrolls sideways. The board, Markets and the player pool now have that row: All, Top 25 and each conference. The board opens on the Top 25 when a poll exists and puts the best ranked games first. Markets can sort by poll rank.
- Game rows: the phone board gives the team the room. Each team shows its poll rank and record, each game its conferences, and on phones the badge, the American odds under the multiplier, the redundant "Win" label on moneylines and the tag chip are left off. Long names wrap instead of being cut.
- Player list: fantasy apps list players in short stacked rows on phones. The pool now shows the name, then position and matchup, then FPPG, Proj, Salary and Rost% with small labels, with Add on the right.
- Filters: chips scroll in one row on phones, and search and sort share a line; sort applies on change.

**A market's page and the top bar.** Ron then sent a market's page on a phone: the mode bar wrapped Activity onto a second row, the rules button sat under the question, the price boxes were uneven (Yes across the top, No and Model below with a gap), and a wrapped line started with a bullet. Now:
- The four modes stay in one row.
- The badge, question and rules button share a row, and the question wraps between them.
- Yes, No and Model are three even boxes, label over figure, with the chance and multiplier as short lines.
- Closes sits on its own line, so no line starts with a bullet.
- Buy Yes and Buy No stay pinned to the bottom of the screen until the trade ticket scrolls into view, as Kalshi and Robinhood do; tapping one picks that side and scrolls to the ticket.
- The top bar is one row on phones: the odds switch, the balance with a + ₳100K deposit button, and a round Account button. The labels drop off, and screen readers still hear "Deposit ₳100,000" and "Account".

**Fixed on the way.** Screen reader labels inside the chip rows sat outside the scrolling row and stretched Markets and Fantasy to more than three times the phone's width, which zoomed the whole page out on a phone. The chip rows now hold them.

Checks: smoke only, 25 passed, with a new test for team groups (conference and Top 25 membership, the board chips, Markets and the pool filtered by a conference, an unknown group falling back to all). Phone screenshots (iPhone 13 size) of the board on Top 25 and on a conference, Markets, Markets on Top 25 by poll rank, the player pool, a market's page with the pinned buttons and trade ticket, Activity and the account page, and a desktop board, were looked at; no page is wider than the screen and no script errors.

## App shell, density and logos

**Ask.** Ron asked whether the lack of a real design system was why Biscuit still looked bad, and said yes to an app shell on phones, a density pass and team logos, pointing to the logos in the tennis sim.

**Done.**
- App shell (phones only, 700 px and under): the site header, breadcrumb, season tabs, page header and footer are hidden on Biscuit pages. The top bar sticks and starts with a back arrow to the season. The four modes become a tab bar fixed to the bottom with an icon over each label and the count as a badge. The slip and the trade bar sit above it. Nothing outside Biscuit changes; `base.html` is untouched.
- Density: the type scale now matches the phone system scale (11, 12, 13, 15, 17, 22, 28) and every control and card uses one radius of 8. On phones game rows drop their boxes for dividers, odds buttons lose their borders, cards lose their outlines, and boosts become one row that scrolls sideways.
- Logos: `data/team_logos.json` maps 336 of the 344 schools to WebP art in `stats_site/static/logos/`, taken from the tennis sim's logo set. `bk.mark` shows the logo and falls back to the lettered badge for the rest (Grand View, Carroll (MT), Southern Oregon among them). The art stays the schools' trademarks; the folder README says so and lists the sources.

**Fixed on the way.** The logo map first loaded empty because a bare except hid a failed open; it now uses a full path and logs a warning. The season tabs still showed on phones because they sit in a tabs wrapper with a More menu; the shell now hides the wrapper too.

Checks: smoke only, 26 passed, with a new test for logos and the phone shell. Phone screenshots of the board, Markets, a market's page and the player pool, and a desktop board, were looked at; no page is wider than the screen, no script errors, and the desktop layout is unchanged apart from the logos and the tighter scale.

## Results, Activity and lineup tools

**Ask.** Ron said Biscuit was hard to reach and needed its own way in across saves; that Activity made it hard to tell what had settled; that there was no way to see weekly contest results or to know whether a fantasy prize or a market win reached the account; and that the player pool, now 200 pages and more, needed a quick pick like a lottery ticket and a way to fill the rest of a half built lineup with the money left.

**What was already true.** Prizes and payouts did reach the balance: a fantasy prize, a market payout and a won bet each post to the ledger when they settle. Nothing on screen said so, and settled fantasy entries did not appear in Activity at all.

**Done.**
- A Biscuit link in the site's main menu. It opens the account page, which now starts with a Play list of every season and saved dynasty, how much is in play in each, and a link to open another save. The season's own Biscuit pages light up the same menu link.
- Activity in three segmented tabs. Open groups bets, market positions and fantasy entries in play, each with what it pays and when. Results is one list of everything settled across all three, newest first, with chips for each kind, a line counting won and lost and what was paid, and each card ending "Paid to Your Balance" or "Lost". Balance lists every ledger entry with the balance after it. Bet tickets say the same.
- A New Results note at the top of Biscuit after anything settles: how many bets, markets and contests, what was paid and the net.
- Fantasy has a Lobby and My Contests. My Contests shows live entries with their lineups and projection, and each result with place, points, the top five, the cash line, the lineup's points and the prize. It still shows after the season ends.
- Lineup tools: Fill My Lineup (best projections for the money left, keeping your picks, then upgraded one swap at a time), Quick Pick (random, weighted toward better players), a Find link on each empty slot, a filter that starts on once a lineup is part built and shows only players who fit, and a sort menu (projection, value, FPPG, salary). The pool shows Value in place of Rost%, which moved to the value cell's tooltip. On phones the lineup and its buttons come first.
- Ledger notes now name the contest (Fantasy Main Slate entry, week 4).

Checks: smoke only, 27 passed, with a new test for Quick Pick, Fill, Find and slot placement, and the fantasy settlement test now checks My Contests, the Results chip and the Balance tab. Phone screenshots of the account page, Activity (Open, Results, Balance), the Fantasy lobby, Find for a defender, and My Contests, plus desktop shots of the lobby and the account page, were looked at; nothing is wider than the screen and there are no script errors.
