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

## Left for later

Player props, same game parlays, odds boosts, cash out, closing line value and a lens that labels each persuasion pattern with its true margin. The Markets mode (futures on champions, awards, firings and commits, with an honest order book). Fantasy rebuilt for thirteen a side. Live betting on game replays was ruled out by the brief's rule that a known result can't be bet; a replay mode would need to hide results first.
