# Sportsbook, markets and fantasy: interface research

December 8, 2026 | Design handoff for the agent implementing the DraftyQueenz replacement.

## Purpose

Make a convincing sports-market product inside the fictional Viperball universe. The owner wants firsthand experience of the interaction patterns of gambling, prediction markets and fantasy products, to understand their UX and study how people follow a simulated sport. Keep the experience immersive and analytically useful without optimizing for compulsive play. Use nonredeemable simulation credits only. No deposits, real-money stakes, cash withdrawals, rewards with outside value or referrals. This brief does not select the brand name, introduce casino games or authorize changes to the game engine.

## 1. Real interfaces to use as reference

These are documented product behaviors and publicly accessible interface images, checked December 8, 2026. They are not claims about a logged-in account or a full usability evaluation. Some older screenshots establish a recognizable pattern, not the current release's exact layout.

| Reference | What the actual product does | Application here |
|---|---|---|
| Betr | The home screen has a product picker and a preferred starting product. Its October 16, 2026 help article confirms sports contracts powered by Polymarket US inside Betr. | Persistent product navigation, shared event context; separate transaction semantics. |
| Fanatics Sports & Casino | September 2, 2026 release combined sportsbook, casino and markets into a single app and account. | Shared shell and account with separate product views; do not add casino or loyalty incentives. |
| DraftKings | The June 26, 2026 exchange announcement confirms Predictions inside its unified sportsbook app. Its sportsbook documentation describes selecting outcomes, a docked desktop slip/mobile slip, cost and return review, receipt, and My Bets. | Compact lines board, review rail, fixed-odds receipts and open/settled wagers. |
| DraftKings Fantasy Sports | Contest lobby filtered by slate, field size, entry fee and purse. Salary-cap lineup editor, position-specific slots, submission, contest standings and official result validation. | One real weekly contest rather than inventing a lobby full of unsupported contests. Pool and lineup visible together, explicit roster validation. |
| Kalshi Pro | Sortable market catalog, Yes/No quotes, chart, depth and volume; market detail with order book and order panel; portfolio separates positions, open orders, fills and closed positions. | A different market information hierarchy from the sportsbook. Only display order/volume fields supported by the simulated exchange. |

### Open these references before designing

**Integration**

- Betr: [product picker](https://help.betr.app/en/articles/9461961-how-to-switch-between-products), [Predictions within Betr](https://help.betr.app/en/articles/16701601-predictions-on-betr-what-is-a-prediction-market).
- Fanatics: [September 2026 unified app announcement](https://investor.fanatics.com/news/news-details/2026/Fanatics-Introduces-Fanatics-Sports--Casino-One-App-for-Fans-to-Bet-Trade-or-Play-2026-VUe73ivE2v/default.aspx).
- DraftKings: [June 2026 exchange integration](https://ir.aboutdraftkings.com/news/news-details/2026/DraftKings-Launches-Proprietary-Exchange-to-Bolster-Differentiated-Predictions-Experience/default.aspx).

**Sportsbook**

- DraftKings: [bet slip](https://support.draftkings.com/dk/en-us/what-is-a-bet-slip?id=kb_article_view&sysparm_article=KB0010510), [desktop and mobile workflow](https://support.draftkings.com/dk/en-us/how-do-i-place-a-bet-on-draftkings-sports-betting?id=kb_article_view&sysparm_article=KB0010423).
- [Actual desktop screenshot, 2024](https://www.scoresandstats.com/app/uploads/2024/05/The-Battle-of-Formats-2-Pick-Round-Robin-vs.-All-Combinations-1024x673.webp): inspect paired team rows, spread/total/moneyline columns, right-hand slip. Ignore promotional banners.

**Fantasy**

- DraftKings: [mobile and desktop contest entry documentation, including interface images](https://support.draftkings.com/dk/en-us/how-do-i-enter-a-fantasy-sports-contest?id=kb_article_view&sysparm_article=KB0010661), [rules and scoring](https://www.draftkings.com/help/rules/overview), [official mobile lineup image on fantasy soccer page](https://www.draftkings.com/fantasy-soccer).
- [Older desktop pool/lineup screenshot](https://cdn.mlbtraderumors.com/files/2015/07/07.31.2015-DK.png): inspect player filters, sortable salary and performance columns, selected roster rail. Use this for the basic spatial arrangement, not an exact contemporary skin.

**Prediction markets**

- Kalshi Pro: [product overview](https://kalshi.com/pro), [market catalog](https://kalshi.com/pro/help/markets-scanning-filtering-searching), [order panel](https://kalshi.com/pro/help/the-order-panel), [positions and orders](https://pro.kalshi.com/pro/help/managing-orders-and-positions).
- [Public sports market screenshot](https://sports.yahoo.com/article/robinhood-offer-kalshi-football-event-212638324.html): inspect outcome probability, history and Yes/No selections.
- [Public order book/ticket screenshot, 2025](https://images.actionnetwork.com/blog/2025/01/kalshi-orderbook-1024x589.png): examine ticket fields and depth. Do not reproduce the political subject matter.

## 2. Repository audit

Current main contains:

- `engine/draftyqueenz.py`: GameOdds, Pick, Parlay, Bankroll, WeeklyContest, FantasyRoster and DraftyQueenzManager. It is a fixed-odds wager and salary-cap fantasy system, not a true exchange. The existing fantasy contest is one human and nine AI managers. Initial bankroll 10,000 credits, fantasy entry 2,500, five slots (Viper, two ball carriers, Keeper, Flex), salary cap 15,000. These constants are not new design decisions. Read the backend for current values rather than duplicating them.
- `stats_site/templates/college/draftyqueenz.html`: a long combined page with a per-game dropdown, a single stake control, fantasy roster and pool, and results tables. The redesign should replace the dropdown with clear selections and separate the tasks without burying them in administrative navigation.
- `stats_site/router.py`: `_dq_board`, `dq_slip`, `college_draftyqueenz`. The board currently selects the earliest unfinished regular-season week, limits the pool to 80 displayed players and exposes explicit start/settle actions.
- `api/main.py`: `/sessions/{session_id}/dq/` endpoints for odds, picks, parlays, fantasy entry and slot changes, settlement, portfolio and history. Preserve existing save compatibility.
- The current odds generator is based on prestige and record; its total and kick-pass prop baselines are substantially below the recent 13-a-side league's observed totals (about 63 combined points and 51 combined kick-pass attempts per game). This is a pricing/calibration issue, not an interface styling issue. Do not imply those lines are calibrated probabilities. Compare archived seasons, fit using pre-event data and evaluate out of sample before replacing them.
- The existing weekly payout schedules and bonus arrangements are legacy engine rules, not recommendations for new reward loops. Do not promote cross-product jackpots. Check whether the active branch has superseded any of the above before implementing.

## 3. Proposed information architecture

One product brand (name TBD), with a restrained, editorial sports/finance identity, not a visual imitation of a particular operator. Use the current stats-site type and spacing system, a distinct accent and tabular numbers. A dedicated application view, not a dashboard of generic KPI cards.

Desktop layout:

```text
BRAND       Sportsbook | Markets | Fantasy | Activity       Credits | Account
CVL / 2026 / Week 15     [league] [week] [conference] [search]
---------------------------------------------------------------------------
Events / filters        Selected product content          Review / lineup
                        or event detail                   or contract ticket
---------------------------------------------------------------------------
Status / activity       Rules and data provenance        Open / settled
```

Mobile: product tabs, league/week context, scrollable content, explicit button to open a review sheet. Preserve the draft across navigation. Do not make the review sheet a sticky purchase prompt.

- Sportsbook: grouped game rows. Each matchup has a date, records/ranks and columns for spread, total and moneyline. Each outcome is a button with its own quoted price. Add selections to a review rail, display accepted line and price, individual or combined wager if supported, total cost, net profit and gross return as distinct values. Empty slip, invalid selection, stale quote, insufficient credits and accepted receipt must all be designed.
- Markets: separate searchable catalog for event contracts. Start with meaningful Viperball questions: national champion, conference champion, playoff qualification, season awards and single-game propositions with explicit settlement rules. Market detail has the question, outcome choices, historical prices (only when recorded), timestamp, closing event and resolution source. If a real simulated exchange exists, display the relevant order states and actual fills. If it does not, identify the number as a model estimate and leave trading unavailable; do not display a decorative order book, fabricated volume or fake traders.
- Fantasy: one weekly slate, visible field size and existing entry rules. Player pool and five lineup slots in the same view; show current salary, remaining cap, position eligibility, actual prior production, opponent and injury status when known. Show projections as estimates, not results. Separate fantasy salary cap from spendable credits. Explicit lineup review and entry confirmation. Pending and final standings show real simulation results and the breakdown of points by player.
- Activity: unified ledger with filters for wagers, contracts and fantasy entries. Preserve original prices, timestamps, fees if any, status, cost, gross payout, net gain/loss and settlement evidence. Market positions must not be counted as spendable balance; no double counting unsettled proceeds.

The most important cross-product link is the fixture or player. An event detail can link to its lines, related markets, fantasy-eligible athletes and the actual Viperball preview/box score. Keep those links available for inspection even when participation is closed.

## 4. Data and honest state

The simulation's clock and the app's display clock are different. The current simulator plays a week at once and can replay recorded plays afterward. A replay is not a live betting opportunity: prohibit new wagers or contracts on already known results. Mark replay as replay. Close inputs server-side before simulation starts. Opening the same week twice must not regenerate prices, create duplicate contests or overwrite positions. Settlement should be idempotent; incomplete/missing results must not silently lose a wager or finalize a contest.

Use stable event/player identifiers, session and season, market type, quote version, selection, timestamp, rules version, lifecycle state, and source game ID. Persist accepted terms independently of current odds. If an exchange is built, specify issuance, collateral, fills, cancel/reject behavior, contract resolution (including ties and canceled events), and how any AI participation is identified before exposing it. Prices and charts should come from actual model snapshots or fills in the simulation, labeled accordingly.

## 5. UX research and instrumentation

The research question is how different information architectures and transaction workflows change understanding and decisions in a sports simulation. Two relevant sources:

- [McGarrigle et al., 2026, Dark patterns in online gambling](https://pmc.ncbi.nlm.nih.gov/articles/PMC13132400/), scoping review of 16 studies: reports misleading defaults, difficult account management, urgency cues and inaccessible controls. The authors identify gaps in quantitative evidence.
- [Newall, 2025, Sludge, dark patterns and dark nudges](https://pmc.ncbi.nlm.nih.gov/articles/PMC12426356/): distinguishes harmful friction, deceptive interface design and exploitation of judgment biases.
- [Torrance et al., 2023, Structural characteristics of online sports betting](https://doi.org/10.1080/16066359.2023.2241350): framework for studying product features, including in-play betting.

For research, reproduce ordinary market discovery, review, settlement and fantasy comparison interactions faithfully. Study the effects of information density, transparent cost displays, access to historical data and clear settlement rules; do not design a reward or notification system to increase compulsive repeat play. The product's immersion comes from meaningful Viperball events and persistent records, not artificial urgency or manufactured engagement.

Proposed event log (opt-in for any other participant; no names, precise location, or external identity):

| Event | Key fields |
|---|---|
| screen_view / event_view | mode, screen, event_id, season/week, timestamp |
| compare / filter | filter type, context, number of results |
| quote_view / review_open | quote ID/version, probability/price, mode |
| review_change / abandon | cost shown, selection count, error reason or cancel |
| confirm / reject | accepted quote, credit cost, transaction ID, reason |
| settlement_view | outcome, actual result, net change |
| fantasy_lineup_validate | slot count, cap remaining, eligibility error |
| session_end | duration, exit path, user-initiated stop |

Metrics: task completion, comprehension of price versus probability, correct interpretation of gross versus net payout, quote/settlement errors, time spent researching a team, voluntary abandonment, ability to stop, and forecast calibration against outcomes (Brier score for binary probabilities). Record simulated losses as well as gains. Track engagement descriptively, not as a target for maximizing wagers. Use fixed-credit or resettable test sessions, no real-money conversion, no push prompts after losses, no near-miss celebrations and no default stake chosen to encourage larger risk. If involving other people, give clear consent and data-deletion controls; do not infer addiction from click logs. A controlled UX test is not a clinical study.

## 6. Acceptance criteria for the build agent

1. Review each linked interface before composing the application. The three product modes have distinct layouts and transaction labels. Switching modes preserves context.
2. Test at desktop and mobile widths. A full keyboard path exists for selecting, reviewing, editing, canceling and confirming. Focus and error states work without relying on color.
3. Use real Viperball records, schedules and player stats, not invented matchups or fabricated trading activity. The UI clearly distinguishes forecasts, scheduled games, replay and final results.
4. Complete one end-to-end flow for each implemented mode with a mock or simulated-credit account: inspect evidence, make a draft, review, confirm, verify receipt, settle and reconcile the ledger. If exchange functionality is still a proposal, test the read-only catalog instead and mark it unavailable.
5. Validate insufficient-credit, invalid lineup, stale price, closed market, missing results and repeated settlement cases. Confirm that no known result can be acted on as a new pregame wager.
6. Keep the historical save data and original routes usable. No visual brand rename requires changing serialized class paths.
7. Document screenshots of the implemented flows, sources of every displayed metric, and any gaps between the interface and backend behavior. No decorative market data, fabricated liquidity or invented contest entries.

This brief is research and design guidance only. It intentionally does not modify the other agent's active implementation branch.
