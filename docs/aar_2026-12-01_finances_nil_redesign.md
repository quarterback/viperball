# After action record: Finances & NIL redesign

Date: 2026-12-01. Spec: [spec_finances_nil_2026-12-01.md](spec_finances_nil_2026-12-01.md), written by the owner.

## What was asked

Turn the NIL pages into a compact money reference for a dynasty, in the manner of Football
Manager, Out of the Park Baseball, Spotrac and Sports Reference: a one line national strip in
place of six cards, tabs for Programs, Conferences, Player Earnings, General Managers and
History, a dense sortable programs table, conference rankings and profiles, a national pay
leaderboard, a GM directory with career pages, program pages split into Finances, Payroll,
Front Office and History, financial history, outlier boards and links into the rest of the
site. No new mechanics: everything comes from records the game already keeps.

## What was built

All interface work is in `stats_site/router.py`, `stats_site/templates/nil/` and two new
static files, `stats_site/static/finance.css` and `stats_site/static/finance.js`. Nothing in
`nicegui_app/` or `ui/` changed. No engine file changed.

### Phase 1: organization and cleanup

* The menu item is now Finances & NIL. Every page in the section shares one header
  (`nil/_head.html`): the title, the dynasty name, a season picker that works without scripts,
  links to the transfer portal, recruiting classes, offseason moves and the help page, a one line
  national strip and the five tabs. The season carries from tab to tab.
* The national strip gives total NIL budget, total NIL spending, net balance, median budget,
  budget used and programs over budget. Beside the net balance it gives the unspent money and the
  deficits apart, so a deficit at one school is never read as money another school has.
* Programs (`/stats/nil/{sid}/`, the default) is one table of every program: rank, program,
  conference, market, NIL budget, NIL spending, balance, budget used with a thin bar, players
  paid, average deal, largest deal and its player, GM and GM overall. It starts sorted by budget.
  The Rank column follows the sorted column and shows the national rank for that number. Filters
  for name, conference (with Independents), market and budget status live in the address, as do
  the sort, its direction and the page; returning from a program page brings back the filters, the sort and
  the scroll position of the page and the table box. Negative balances carry a minus sign and the
  theme's red. Short amounts show the exact figure on hover.
* Leaders and outliers (`/leaders`) is a second view under Programs: largest deficits, largest
  balances left, most concentrated payrolls (top five share), largest single deal as a share of
  payroll, most and least spending per win, results far above and below budget rank, and the
  biggest budget gains and cuts from the season before.
* Conferences (`/conferences`) ranks the conferences by total budget with members, national
  share, average and median budget, spending, balance, budget used from totals, largest and
  smallest member, disparity, over budget count and win percentage. Independents are listed apart
  and not ranked. Below the table: a bar chart of each conference's share of the national budget
  and box plots of member budgets on a log scale.
* Player Earnings (`/players`) is a national leaderboard with rank, player, program, conference,
  position, class, overall, program NIL, booster money, total, share of her program's payroll,
  pay against peers (her pay over the median for her position within two overall points) and win
  probability added for the season being played. Filters for conference, program, position and
  class, 50 players a page. Two more views: pay by position and by class (paid players, total,
  average, median, largest, share), and pay against ability (most above and below peers, most and
  least pay per win probability added). The old highest paid page (`/top-paid`) now redirects
  here.
* The bottom half of the old NIL page (franchise players, why players left, who left for money,
  who was kept, the coaching carousel and front office moves) moved to Offseason moves
  (`/moves`). The explanations moved to How NIL works (`/help`), with anchors the other pages link
  to.

### Phase 2: exploration

* Program pages are split into Finances (`/team/{team}`), Payroll (`/payroll/{team}`), Front
  Office (`/team/{team}/front-office`) and History (`/team/{team}/history`). Finances has budget,
  spending, available or deficit, budget used, national and conference ranks for budget and
  spending, players paid, average and median deal, largest deal, top five share, the GM, booster
  money and coach salaries kept apart under Outside NIL, payroll by position with bars, money
  against results (record, results rank, budget rank, the gap, spending per win) and the best paid
  players with their win probability added. Payroll keeps the full sortable table and adds share
  of payroll. Front Office keeps the GM and S&C cards with the fire and hire controls, players
  who may leave, the portal log, money moves, raises and franchise players. History has every
  season with changes in bucks and percent, ranks, record and spending per win, and two charts.
* General Managers (`/gms`) lists every GM in a seat, on the market or both, with overall,
  negotiation, talent evaluation (the average of judging ability and judging potential),
  budgeting, booster relations, reputation, program budget, spending, budget used, tenure and
  career record. Each GM has a career page (`/gm/{id}`): ratings, appointments with the budget
  before she arrived and at her last season, every program season she ran, and her front office
  moves. GM names link to this page across the section, on the college team page and on the
  dynasty hub.
* Each conference has a profile (`/conference/{name}`): members by budget and by spending,
  spread of budgets, money against results, best paid players, pay by position, GMs and history,
  with a link to its standings.
* Cross links: the college team page now gives its national and conference budget ranks and
  links to the program's finances, payroll, money history and conference finances, and shows coach
  and S&C pay in bucks; the player page gives her national pay rank and her share of her program's
  payroll; each conference on the standings page links to its finances.

### Phase 3: history

* History (`/history`): the nation season by season (budget, spending, each with its change in
  bucks and percent, net balance, median, budget used, over budget, booster money) with a line
  chart; the three largest budgets each season; conference rank and total budget by season; the
  largest deals in dynasty history; the highest paid players each season; the largest program
  budgets ever, as bars and a table; the most unequal conferences; the largest budget increases
  and decreases in bucks and in percent; and GM career records. A program or conference can be
  picked to show its path across the dynasty with a chart and a table.
* Line charts are drawn only when there are two or more seasons. In the first season the page
  says when they will appear.

### Pagination (owner rule sent mid run)

The owner asked that every list paginate and that Programs, Player Earnings and General Managers
have a conference filter (all three have one). Programs, Player Earnings and General Managers now
show 50 rows a page. Their headers are links that sort the whole list on the server before it is
cut into pages, with `aria-sort` on the sorted column, and the pager links keep the season, the
filters and the sort. The nation by season table on History and a program's season by season
table also page at 50. Tables that are bounded by nature have no pager: a conference's members
(at most 16), the conference rankings (17 rows) and the top 25 or 30 record boards. The pager
markup follows the portal tracker's (`tp-pager`) and can move to the shared `_pager.html` partial
when it reaches the branch. The old top 1000 option on Player Earnings is gone; `/top-paid` lands
on page one of the board.

### Merged from the coordinator during the run

The recruiting classes page (`/recruits`) and the full portal history arrived on the branch
mid run. Both pages now carry the section tabs plus their own items, the season picker passes
`?year=` into them, and a season with no portal or recruiting record falls back to the latest
one. Their URLs did not change.

## Routes

Kept with the same meaning: `/stats/nil/`, `/stats/nil/{sid}/`, `/team/{team}`,
`/payroll/{team}`, `/portal`, `/recruits`, `/team/{team}/sc-hire`. Redirected: `/top-paid` to
`/players` (301, keeping the season). New: `/leaders`, `/conferences`,
`/conference/{name}`, `/players`, `/gms`, `/gm/{id}`, `/team/{team}/front-office`,
`/team/{team}/history`, `/history`, `/moves`, `/help`.

## Data checks

* NIL spending is the pay sheet's `spent`, which is program money only. Booster money is summed
  from the `booster` field of each deal and shown apart. Coach salaries come from the coaching
  staff and the S&C card (`nil_economy.staff_payroll`) and appear only under Outside NIL and on
  the payroll page's coaches view. No total mixes them.
* Budget used for a conference and for the nation is total spending over total budget. A test
  checks this against a hand computed figure.
* Over budget is `spent > budget` on the stored amounts, before any rounding; a test uses 1000.4
  spent on 1000. All ranks use the unrounded amounts and share ties (1, 1, 3).
* A zero budget gives no budget used (shown as n/a) and no disparity. Seasons older than five
  have no full pay sheet, so players paid, averages and payroll shares show n/a there, and deal
  boards use the three biggest deals kept for those seasons.
* Conferences never change members in a dynasty, so today's membership is used for every season.
  Programs with no conference are grouped as Independents and not ranked.
* Results for a season come from the team histories once a season is booked and from the live
  standings for the season being played. Win probability added comes from the season's box
  scores and is shown only for the season being played, since older game logs are not kept.
* Rendered through FastAPI TestClient on a real dynasty (Gonzaga) after starting a season and
  after one played week, and with two or three synthetic earlier seasons injected into the NIL
  state in a scratch script only, for the history views: every page returned 200, each page has
  one `h1`, no repeated ids and no empty header cells.

## Tests

* New: `tests/test_nil_finances.py` builds a small made up dynasty and checks the aggregates
  (utilization from totals, unrounded over budget, unspent and deficits apart, booster money out of
  spending, independents apart, conference disparity), shared ranks and minus signs, and renders
  every view.
* Run: `tests/test_nil_finances.py`, `tests/test_ui_unslop.py`, `tests/test_stats_accessibility.py`,
  `tests/test_root_opens_stats.py`, `tests/test_nicegui_frozen.py`. All pass. The full suite was
  not run, as asked.

## What is left

* The pages were not run through axe-core and Playwright at 1440 and 390 pixels in every theme;
  the checks here were structural (one `h1`, unique ids, named tables, real sort buttons from the
  shared script, 44 pixel controls at phone width in the CSS).
* Sticky headers work inside each table's own scroll box, which is capped at the window height,
  so a long table scrolls inside its box. The rank and name columns stay put when a wide table
  scrolls sideways.
* Charts have hover titles but no keyboard tooltips; every chart has a table with the same
  numbers.
* Historical GM overall uses her current ratings, since past ratings are not kept.
* A real multi season dynasty (from `scripts/motivation_check.py`) was not played through; the
  history views were checked with synthetic seasons only.
