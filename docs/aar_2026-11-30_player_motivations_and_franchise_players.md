# Player motivations beyond money, and franchise players

30 November 2026. This run gave every player motivations besides money and carried them from recruiting through the portal, made the offseason decision to leave one decision with several reasons, added a booster paid franchise player for the smaller programs, and let general managers move up. It builds on the NIL economy from earlier the same day ([aar_2026-11-30_nil_general_manager_and_sc.md](aar_2026-11-30_nil_general_manager_and_sc.md)).

**Read the follow ups first.** Four rules in this record changed before the day ended, and the sections that describe the old rule are marked superseded where they stand: a portal player nobody offered now goes into a draft (the return rule and the placement rule that briefly followed it are gone); booster star keeps at top programs are tiered three, two, one by prestige; position value went from fixed, to a seeded roll, to the depth chart and the head coach; and every move is written on the player's card. The formulas and constants are under "The mechanics in numbers" below, and the consolidated record is [mechanics_record_2026-11-30.md](mechanics_record_2026-11-30.md).

## What was asked

1. Players must be moved by things other than money, and those things must keep mattering after signing.
2. Playing time: a player who cares about it, expected to play and does not, leaves through the portal.
3. Scheme fit: close to table stakes. A recruit should not go where she will never play or does not fit, in a way that can be seen and predicted. Programs recruit players who fit. Money comes after that.
4. Geography: some care about staying near home and some do not. Location should spread players around the country.
5. Not too predictable: now and then a five star signs a step below a top program, because of home or scheme, through the motivations and not a random override.
6. Not wanted: coaches getting upset with general managers.
7. If small: general managers who do well at a smaller program move up.
8. Added during the run: a franchise player. A program at or under a prestige cutoff may add one each offseason. A booster pays the gap between what the general manager can pay and what the player costs. It is not NIL budget. Eligibility is checked again every offseason, both ways; earlier deals stay.

## What was found first

Read before building, and measured on the starting code with four game seasons of 204 programs:

* Recruits already had preference weights (prestige, geography, NIL, coaching, facilities, playing time, program success). They stopped at signing: the player card kept only a loyalty number worked out from two of them.
* Location did nothing in the app. Every program's region came from a table of conference names from an older league, so all 204 programs were "midwest". Recruits signed an average of 1,077 and 1,114 miles from home, and 3.6 and 2.9 percent signed in their home state.
* Playing time was a head count at the position, not a depth chart, and scheme fit was not part of a recruit's choice at all.
* A program's class filled in the order recruits happened to decide. A five star who decided late found every school she wanted full: 63 and 37 percent of five stars signed outside the top fifth of programs by budget, 19 and 9 of them in the bottom half.
* Program boards judged need by fixed head counts that call every line group overstocked, so the biggest programs did not offer the best linemen.
* The portal was mostly a list. Of 726 and 686 entries only 47 and 43 got any offer; the rest stayed at their schools. All but a handful of the moves were the money moves from the NIL work. No player who entered for playing time moved in the first offseason, 3 in the second.
* The reason on a portal entry was a random label, apart from money.
* The general manager market filled open seats from free general managers only. Nobody was hired away.

## What was built

* `engine/motivation.py`. The motivation profile (five weights that add to one: money, playing time, scheme, home, prestige, with a mark for the few who would rather get away from home), the plain words for it, the world a player looks at (where each school is, what its coaches want at her position, its depth chart, how big it is), the recruit and portal scores, and the one decision to leave.
* `engine/home_miles.py`. Miles between two states.
* `engine/player_card.py` and `engine/recruiting.py`. The card has a `motivation` field, filled from the recruit when she signs and carried through every save and through season players. Recruits score schools with the full profile when the caller passes a world. Boards lean to nearby recruits and to scheme fits, count need by position group size, and hold places for five stars.
* `engine/transfer_portal.py`. Entries carry the main reason, the other reasons and whether a coaching change was behind a scheme reason. `populate_portal` takes the decisions; `resolve_all` uses the full profile and can be called round after round; programs only offer players they have a use for; `later_portal_rounds` runs the later rounds.
* `engine/nil_economy.py`. The franchise player, the portal log (why every player left and where she landed), general managers moving up, pay sheets that carry booster money beside the pay.
* `engine/dynasty.py` and `api/main.py`. Both offseason paths use all of it. Program regions now come from the program's state.
* Stats site (`stats_site/router.py` and templates only): the player page says what she cares about and how far from home she plays; portal rows and recruiting rows in the dynasty hub say what each player cares about, why she left, and how your program looks to her (distance, scheme fit, whether she would play); the NIL page has Why players left (counts by reason, how many found a school, how many start there, and the best players in the portal) and Franchise players; each team's money page has Players who may leave, the portal moves in and out with reasons, and its franchise players; pay tables mark a franchise player as paid by a booster.
* `scripts/motivation_check.py`, the measurement run used below, and `tests/test_motivation.py`, ten fast tests.

## Design choices

* **One profile, reused fields.** A recruit's weights for money, playing time, home and prestige come from the preference fields she already had, each read against the range it was drawn from. Scheme and the home mode (stay near, do not mind, get away) are new and come from a stream seeded on her id and name. A player with no stored profile gets all of it from that stream. No other draw moves.
* **Sharp enough to tell players apart.** Weights spread to about a third or three times the ordinary weight, so most players have one or two things they clearly care about. Five stars weigh program size a quarter more and playing time a fifth less; one stars the other way.
* **Table stakes.** Every recruit and transfer loses points for a school where she would never play or whose scheme does not suit her, whatever her weights are.
* **Scheme fit is the existing fit.** `coach_recruiting_fit.recruiting_fit` already compares a player's skills to what a school and its coaches want at her position. The player now reads the same number the coaches do. Boards weigh it two and a half times as heavily as before.
* **Playing time is the depth chart.** Starters are counted as the NIL side counts them. A recruit looks two years ahead; a transfer wants to start now.
* **Home is distance.** State to state, full marks within about 100 miles and none past 1,300. No preference for a named region was built: 8 percent prefer to get away and 27 percent do not mind, and that gives the spread without it.
* **Program size.** Prestige in the app follows last season's record closely, so program size is three parts prestige, three parts place by prestige and four parts place by budget, which moves slowly.
* **Holding places.** A program keeps its last places for five star recruits who still list it as a finalist; lower rated recruits who want that program wait and choose when the phase ends. Without this, where a five star signed was mostly an accident of signing order. Held only for five stars, so four stars still spread widely.
* **The decision to leave.** Money first (the whisperer, unchanged). Then playing time, scheme, home and a losing program each give a yearly chance that grows with how much she cares, lowered by loyalty and coaching retention. The chances combine, one draw from her own stream decides, and the largest is the named reason. A raise from the general manager no longer lowers the other reasons. The old yearly roll with random labels is gone; its draws are still taken so the offseason rng moves as it did. Graduate transfers, hidden gems moving up and busts starting over are kept as they were.
* **The portal lands players.** Programs offer only a player who would start or fills a short position, in four rounds, with limits (two more transfers after the first round, three offers a player a round). Entries stay near the old total; moves rise from about 45 to about 335 a year. This is the biggest change in behavior and can be turned down with `PORTAL_ROUNDS` and `PORTAL_INTAKE`.
* **Franchise players.** `FRANCHISE_CUTOFF` is two thirds. A program must be at or under it by prestige and also by budget, because prestige drops after one bad year and a rich program would otherwise slip under the line. One new franchise player an offseason, in the order the offseason runs: keep a star who asked for a raise the program had no money for, then the best portal player who would be the program's best at her position, then the best four or five star recruit on its board. She must fit the scheme, be out of the general manager's reach on price, and be within reach of choosing the program; a booster does not bid on a player who would not come. The booster pays the whole raise for a kept player, so the money held to keep other players is untouched. Booster money is stored beside the pay, never counted in budget or spending, and lasts while she stays. A kept franchise player does not leave that offseason for another reason.
* **General managers moving up.** A working general manager with reputation 58 or more and two seasons at her program is a candidate for an opening at a program at least 15 points higher in the prestige order. Her old seat is filled from the free market. The user's general manager is left alone.
* **Money never reaches the field, and neither do motivations.** Nothing here writes a rating or anything the game reads.

## The mechanics in numbers

Added in the evening audit of 30 November, read from the code as it stands. Values are in `engine/motivation.py` unless another file is named.

### The profile (`_build`, `profile_from_recruit`, `derive`)

1. For each of the five drivers she has an interest `u` from 0 to 1. A recruit's come from the preference fields she already had: money `(prefers_nil - 0.01) / 0.07`; playing time `prefers_playing_time / base - 0.5`, where the base is 0.05 for four and five stars, 0.15 for three stars and 0.25 below; home `(prefers_geography - 0.10) / 0.30`; program size the mean of `(prefers_prestige - 0.20) / 0.40` and `(prefers_program_success - 0.15) / 0.30`. Scheme interest is a new draw. A player with no stored profile draws all five from a stream seeded `motivation-u:{id}:{name}`.
2. `weight = BASE * e ** (SHARP * (u - 0.5))`, with `SHARP` 2.4, so a weight runs from 0.30 to 3.3 times its base. `BASE`: program size 0.30, home 0.21, playing time 0.20, scheme 0.17, money 0.12.
3. Home mode, from her own stream (`motivation:{id}:{name}`): `AWAY_SHARE` 0.08 would rather get away (home weight times 0.7, and distance scores the other way round); `INDIFFERENT_SHARE` 0.27 do not mind (home weight times 0.2); a player from abroad has home weight times 0.15.
4. Stars: playing time weight times `STAR_PT` (five stars 0.80, four 0.90, three 1.00, two 1.15, one 1.25); program size weight times `STAR_PRESTIGE` (1.25, 1.10, 1.00, 0.90, 0.80).
5. The five weights are divided by their sum so they add to one.

### What a school scores, 0 to 100 on each driver (`World`)

* **Home.** Miles are between the middles of the two states (`engine/home_miles.py`); the same state counts as 60. Score `100 * (1 - (miles - NEAR_FULL) / (NEAR_ZERO - NEAR_FULL))`, held to 0 to 100, with `NEAR_FULL` 100 and `NEAR_ZERO` 1,300. For a player who wants to get away, `100 * miles / AWAY_FULL` (900), capped at 100. A player from abroad scores every school `FAR_SCORE` (30).
* **Scheme.** `50 + 50 * fit / FIT_FULL`, held to 0 to 100, where `fit` is `coach_recruiting_fit.recruiting_fit` and `FIT_FULL` is 0.045. A school that asks nothing special of her position scores 50.
* **Playing time, recruit.** Starters at a position are half the position group, rounded (2 at most positions, 4 on each line). 100 if she would start now. If the players ahead of her are older and will be gone by her third year, `75 - 8` for each extra player ahead now (at most three). Otherwise `42 - 14` for each player of her own age in the way, never under 5.
* **Playing time, transfer.** 100 if she would start now; otherwise `50 - 18` for each better player beyond the starting places, never under 5.
* **Program size.** `0.30 * prestige + 0.30 * place by prestige + 0.40 * place by budget`, places on a 0 to 100 scale.
* **Money.** Log scale: `100 * (log10(offer) - 3) / (log10(largest offer) - 3)`, zero at ₳1,000 or less. A portal player who left for money scores an offer as `100 * offer / ask`, capped at 100.

### Table stakes (`_stakes`)

Points taken off whatever her weights are: `STAKES_PT * (30 - playing time score) / 30` when that score is under 30, plus `STAKES_SCHEME * (30 - scheme score) / 30` when that score is under 30. `STAKES_PT` is 14, `STAKES_SCHEME` is 10, `STAKES_BELOW` is 30.

### Choosing a school

* **Recruit** (`recruit_score`): `0.86 * core + 0.07 * coach score + 0.07 * facilities score - stakes + noise`, where `core` is the sum of weight times score over the five drivers and `CORE_SHARE` is 0.86.
* **Portal player** (`portal_score`): `core - stakes + noise`, with noise from `-6` to 6. Her weight on the reason she left is multiplied by `REASON_TILT` (2.0) and the weights are made to add to one again. The best players choose first, and each choice moves the depth charts the next player sees.
* **How programs build boards** (`engine/recruiting.py`): the lean to nearby recruits is times 1.5 within 150 miles, 1.3 within 500 and 1.1 within 900, shrinking for bigger programs; need is counted against the size of the position group (times 0.6 when full, 0.75 one short, 0.9 two short, 1.1 beyond); the scheme fit term is multiplied by `BOARD_FIT_PULL` (2.5); and a program holds its last places for recruits with `HOLD_FOR_STARS` (5) stars.

### The decision to leave (`pressures`, `leave_decisions`)

Each reason gives a yearly chance. `care` is her weight over the base weight.

| Reason | Chance |
|---|---|
| Playing time (only if she is not a starter) | `PT_RATE` 0.70 `* care ** 1.3 * expect * path * year * played` |
| Scheme | `SCHEME_RATE` 0.27 `* care ** 1.3 * misfit`, times `SCHEME_NEW_COACH` 1.8 after a coaching change |
| Home (not for a player who wants to be away) | `HOME_RATE` 0.16 `* care ** 1.3 * far * year` |
| The program | `PROGRAM_RATE` 0.10 `* care ** 1.3 * losing * (quality - 0.3) / 0.5`, only for quality 0.5 or better |

* `expect = (quality - 0.20) / 0.35`, held to 0 to 1, and at least 0.6 for a former four or five star. `path` is 1.0 when the starters ahead of her are staying and 0.55 when they are seniors. `played` is 1.2 when she appeared in under half the team's games. Playing time `year`: freshman 0.6, sophomore 0.85, junior 1.0, senior 0.8.
* `misfit = (45 - scheme score) / 35`, held to 0 to 1.
* `far = (miles - HOMESICK_FROM) / (HOMESICK_FULL - HOMESICK_FROM)`, held to 0 to 1, with 350 and 1,250 miles. Home `year`: freshman 1.3, sophomore 1.2, junior 0.7, senior 0.35.
* `losing = (loss rate - 0.5) / 0.4`, held to 0 to 1.
* A reason under 0.004 is dropped.

Then one decision: `damp = max(0.25, 1 - LOYALTY_DAMP * loyalty)` with `LOYALTY_DAMP` 0.6, times `max(0.3, 1 - coaching retention)`. Each reason's chance times `damp` is capped at `LEAVE_CAP` (0.60). `chance = 1 - product of (1 - each)`, capped at 0.60 again. One draw from a stream seeded `leave:{dynasty}:{year}:{team}:{id}:{name}` decides. The largest reason is the main one, and any reason at least half as large is listed with it. A player who has already transferred never leaves again. Money is decided first by the whisperer and is not in this draw.

### The portal rounds (`engine/transfer_portal.py`)

1. Round one: every computer program makes up to 4 offers. It only offers a player who would start for it or who plays a position where it is short of a full group. Targets are ranked by overall plus 20 if she would start (`PORTAL_START_BONUS`), plus `0.15 * (scheme score - 50)`, plus 5 if she lives within 400 miles, with the coach's own policy and a draw of plus or minus 5. Then general managers chase money movers, boosters make franchise bids, and the players choose.
2. Rounds two to four (`PORTAL_ROUNDS` 4): a program that has landed fewer than `PORTAL_INTAKE` (2) transfers offers again, up to that many, and never to a player already holding `PORTAL_CROWD` (3) offers. Programs act in a shuffled order from a stream seeded `portal-round:{year}:{round}`. The rounds stop early when every player left holds an offer.
3. The draft: see the follow up below.

### Franchise players (`engine/nil_economy.py`)

* Eligible: at or under `FRANCHISE_CUTOFF` (two thirds) in the prestige order and also in the order of budgets. One new franchise player an offseason.
* Keep: a wanted player of quality `FRANCHISE_MIN_Q` (0.80) or better who asked for a raise the retention money could not cover. The general manager keeps paying her current deal; the booster pays the whole raise.
* Portal: the best player in the portal with quality 0.80 or better, who would be the program's best at her position, with scheme score `FRANCHISE_MIN_FIT` (45) or better, whose price is more than the portal money left. The price is her ask, or `FRANCHISE_OVER` (1.10) times the best other offer if that is more. At most `FRANCHISE_CROWD` (2) boosters chase one player. No bid if her score for the program would still be more than `FRANCHISE_REACH` (4.0) points under her best rival's.
* Recruit: the best recruit on the program's own board with `FRANCHISE_MIN_STARS` (4) or more, the same fit and reach tests, at 1.10 times the best offer she holds elsewhere.
* The general manager's part goes on the pay sheet. The booster's part is stored beside it for as long as she stays and is never in the budget.

### General managers moving up (`_fill_vacancies` in `engine/nil_economy.py`)

A working general manager is a candidate for an opening when her reputation is `GM_MOVE_UP_REP` (58) or more, she has had `GM_MOVE_UP_SEASONS` (2) at her program, she is under 62, she does not work for the user, and the opening is at least `GM_MOVE_UP_GAP` (0.15) higher in the prestige order. Her old seat is then filled from the free market.

## Measurements

Four game seasons, 204 programs, through the app. "Before" is the starting code and "after" is this work, both run on the same first season; the second offseasons follow each version's own second season. Program tiers are by NIL budget: the top fifth (41 programs), the next 30 percent, and the bottom half.

| | Before, year 1 | After, year 1 | Before, year 2 | After, year 2 |
|---|---|---|---|---|
| Five stars signed outside the top fifth | 63% (36 of 57) | 27% (17 of 62) | 37% (22 of 59) | 19% (12 of 62) |
| Five stars in the bottom half | 19 | 4 | 9 | 2 |
| Four stars signed outside the top fifth | 72% | 73% | 67% | 67% |
| Average miles from home, all recruits | 1,077 | 839 | 1,114 | 844 |
| Middle recruit, miles from home | 913 | 659 | 939 | 625 |
| Signed in her home state | 3.6% | 14.3% | 2.9% | 15.1% |
| Five stars, average miles from home | 804 | 276 | 945 | 326 |
| Four stars, average miles from home | 1,082 | 541 | 1,036 | 498 |
| Programs signing a top 300 recruit | 137 | 137 | 126 | 131 |
| Top 300 recruits taken by the 20 biggest budgets | 19.1% | 22.7% | 23.7% | 23.2% |
| Most top 300 recruits at one program | 6 | 6 | 7 | 6 |

Of the 17 five stars who signed outside the top fifth in year 1, 9 gained most from being close to home, 2 from scheme fit, and 6 from the money, the coaches or chance. In year 2 it was 6 for home, 5 other and 1 with no offer from a top program.

Portal entries by main reason:

| | Before, year 1 | After, year 1 | Before, year 2 | After, year 2 |
|---|---|---|---|---|
| Playing time | 173 | 186 | 185 | 182 |
| Money | 100 | 76 | 88 | 77 |
| Scheme (before: "coaching change") | 14 | 67 | 18 | 44 |
| Closer to home | 53 | 43 | 40 | 72 |
| Stronger program | 141 | 71 | 99 | 50 |
| Fresh start | 144 | 86 | 144 | 72 |
| Graduate transfer | 101 | 101 | 112 | 98 |
| All entries | 726 | 630 | 686 | 595 |
| Found a new school | 47 | 334 | 43 | 338 |

Money entries fell because a booster kept 24 and 23 players who would have left for money.

Players who left for playing time: 186 entered in year 1, 73 found a new school and all 73 start there. In year 2, 182 entered, 100 moved and 99 start. Of all 334 and 338 transfers, 330 and 330 start at the new school. Players who left to be closer to home and moved: 18 of 21 and 25 of 27 are closer, from an average of 1,424 and 1,272 miles down to 349 and 337.

Franchise players:

| | Year 1 | Year 2 |
|---|---|---|
| Programs that could add one | 118 | 127 |
| Programs that did | 50 | 38 |
| Kept a player | 24 | 23 |
| Signed from the portal | 14 of 32 bids | 7 of 22 bids |
| Signed as a recruit | 12 of 27 bids | 8 of 37 bids |
| Middle booster payment | ₳110,600 | ₳105,600 |
| Franchise recruits: stars, overall | 4.25, 65.5 | 4.25, 66.4 |
| The same programs' next best recruit | 3.42, 57.2 | 3.88, 64.1 |
| Best recruit at eligible programs with no franchise recruit | 3.56, 57.3 | 3.47, 56.7 |
| Franchise transfers, overall | 67.1 | 70.7 |
| The same programs' next best transfer | 41.1 | 35 |
| All transfers into eligible programs, overall | 47.6 | 46.5 |
| Kept franchise players, overall | 67.8 | 66.9 |

The same offseasons run with franchise players switched off:

| | Year 1, off | Year 1, on | Year 2, off | Year 2, on |
|---|---|---|---|---|
| Top 300 recruits taken by the 20 biggest budgets | 24.7% | 22.7% | 20.8% | 23.2% |
| Best 100 portal players taken by the 20 biggest budgets | 23 | 17 | 24 | 23 |
| Five stars outside the top fifth | 18% | 27% | 16% | 19% |

The franchise player gives a smaller program one player well above its usual best. On the league wide shares its effect is small and inside the noise of a single run: it moved the top 300 share down in one year and up in the other.

## Checked directly (the test suite was not run, at the owner's request)

* Modules import. `tests/test_motivation.py` alone was run (ten tests, a tenth of a second): the profile survives recruit to card to save to season player and back with ratings unchanged; an old player and a card pickled before the field existed derive the same profile every time; the world scores distance and depth; the portal takes the motivated reason and the main rng stays in step with the old path; franchise eligibility; booster money sits beside the budget.
* Two offseasons through the app with the fastapi test client on a scratch database: start season, sim, playoffs, advance, the NIL step, a portal offer, close the portal, signing day, finalize, and again. Results above.
* Pages rendered through the site on that session: the dynasty hub in the portal step and the recruiting step (why she left, what she cares about, how your program looks to her), the NIL page with the portal open and after it closed, a team money page with a franchise player and one with players who may leave, the college team page pay table, and two player pages.
* The dynasty's own offseason (`Dynasty.run_offseason`, which the app does not call) ran from the same season: 343 transfers, franchise players by all three routes (25 kept, 13 from the portal, 9 recruits), a full recruiting class. That path still sends graduates into the portal, as it did before.
* A general manager moving up, on a made up opening: she left Vanderbilt for the bigger seat, Vanderbilt hired from the market, and her career shows "moved up".
* `nicegui_app/` and `ui/` are unchanged.

## Left open

* Coaches upset with general managers: not wanted, not built.
* The measured seasons are four games long. Prestige in the app follows the record closely, so a short season makes it noisy. A long replay with full seasons would show whether location and franchise players keep talent spread over many years.
* Head coaches change at 97 of 204 programs after a four game season, so scheme reasons are common. That churn is older than this work and was not touched.
* The bust rule in the portal (a four star under 65 overall at a program with prestige 60 or more) uses numbers from the old rating scale and catches many players at strong programs once prestige runs higher. Left as it was.
* A portal player nobody offers still returns to her school with her one transfer used. (Superseded: she now goes into the portal draft, and only a player nobody drafts returns. See the follow ups.)
* The recruit profile page under `/stats/recruiting/` now shows what a recruit cares about, but that whole tree redirects to the dynasty hub, so only the hub rows are seen.
* The one season My Team builder has no motivations in its portal.
* No named region preference, as the owner doubted it was worth it.
* The franchise player's effect on the league wide shares is small. If the owner wants more, the levers are `FRANCHISE_REACH` (how close a player must be to choosing the program) and `FRANCHISE_MIN_STARS`.
* The recruiting step of the dynasty hub is a very large page (about 28 MB for 2,460 recruits, almost all of it the edit form on every row, from before this work).

## Follow up: unoffered portal players and a booster keep for top programs

Two rules from the owner after the first build.

* **Unoffered portal players. Superseded by the portal draft in the next follow up; `place_unoffered` is no longer in the code.** A player nobody offers used to return to her school. Now she returns only if her school did not sign a transfer at her position. If it replaced her, she goes to the program where she would be the best player at her position, chosen by her own motivations, or failing that where she would start (`transfer_portal.place_unoffered`, called after the last round of offers in both offseason paths). No money changes hands and nothing random is drawn.
* **Booster keep at top programs. The "once a season" limit was replaced by the tiers at the end of this section.** A program above the franchise line cannot land a franchise player, but once a season a booster pays the raise that keeps its best star who asked for more (`nil_economy.STAR_KEEP`). The general manager goes on paying her current deal and keeps the retention money for others. The site labels her "Star kept by a booster".

Checked by playing one four game season and offseason through the app, 204 programs. Of 627 portal entries, 410 moved. Of the players left without an offer, 68 were placed where they are first choice and 217 went back to school. Boosters: 26 franchise keeps, 12 franchise transfers and 6 franchise recruits at the lower programs, and 15 stars kept at top programs. The test suite was not run.

The owner then tiered the booster keep by prestige: the top tenth of programs can keep three stars an offseason, the next tenth two, and the rest of the programs above the franchise line one (`nil_economy.STAR_KEEP_TIERS`). The owner also confirmed that a player returns to her school when it did not sign someone at her position. (That rule was then replaced by the portal draft below.)

How the booster keep works in the code (`offseason_open` in `engine/nil_economy.py`): when a player at a program above the franchise line asks for a raise, and the coach wants her (a starter, or quality 0.55 or better), and her quality is 0.80 or better (`FRANCHISE_MIN_Q`), and the program has a keep left, the booster pays the whole raise. This is checked before the general manager's own answer, so the first such stars at a top program are always kept by the booster and the general manager's retention money is left for the rest. `STAR_KEEP_TIERS` is `((0.90, 3), (0.80, 2), (0.0, 1))`: place in the prestige order of 0.90 or higher keeps three, 0.80 or higher keeps two, any other program above the line keeps one.

## Follow up: portal draft and pay by position

* **Portal draft.** The owner asked for unoffered portal players to be handed out like a draft, slotted like the MLB draft, in place of the return rule above. `transfer_portal.portal_draft` runs after the last round of offers: programs pick lowest prestige first for two rounds, each taking the best player left who would start for it. Pay is the slot for the pick number (`nil_economy.draft_slot`), capped at an eighth of the program's budget, paid from the NIL budget as a commitment. One four game season and offseason through the app: 655 portal entries, 297 drafted (194 in round one), all 297 start at their new program, 22 went back to school, 633 moved in all. Slots ran from ₳30,120 for pick one to ₳856 for the last. The players drafted first were rated 37 to 40, so the top slots are generous for who is left; `DRAFT_SLOT_TOP` and `DRAFT_ROUNDS` turn that down.
* **Pay by position.** Market value, asks and pay shares are multiplied by a position value that is a range: a base per position, moved each year for the whole market and again per program (`nil_economy.position_value`). It is a seeded roll, not yet tied to a program's depth chart. (The program part was replaced the same evening by the depth chart and the head coach; see the next follow up. The roll remains only as the fallback when a program has no stored view.)
* **Booster keep tiers** in the same run: 17 top programs used it, 16 once and one twice.

The draft and the position value in numbers (`engine/transfer_portal.py`, `engine/nil_economy.py`):

* Draft order: programs sorted by prestige, lowest first, the same order in each of `DRAFT_ROUNDS` (2) rounds. The user's program does not draft.
* The pick: among players still in the portal who would start for the program, the one with the highest `overall + 0.08 * (scheme score - 50)`. A program with no such player passes. Nothing random is drawn.
* The slot (`draft_slot`): `u = (pick - 1) / (picks - 1)`; the slot is what the market pays a player of quality `DRAFT_SLOT_TOP + (DRAFT_SLOT_LOW - DRAFT_SLOT_TOP) * u`, which slides from 0.70 for the first pick to 0.20 for the last; then capped at `DRAFT_SLOT_CAP` (0.125) of the drafting program's budget. It is booked as a commitment of kind "draft" on next season's pay sheet with no negotiation discount.
* `POSITION_VALUE`: Zeroback 1.5, Viper 1.3, Halfback 1.1, Wingback 1.1, Slotback 1.1, Defensive Line 1.0, Offensive Line 0.9, Keeper 0.7.
* `POSITION_YEAR`: each year every position is multiplied by a draw inside 0.88 to 1.14, the same for the whole market (stream `position-year`, year, position).
* `POSITION_PROGRAM`: 0.75 to 1.35, the per program roll (stream `position-program`, team, year, position), now only a fallback.

## Follow up: position value from need and coach, moves on cards

* **Program view of positions.** The owner asked for the program's view to come from the depth chart and the head coach, not a roll. `nil_economy.position_views` sets a factor per program and position each year: need (starters against the league's starters, 0.80 to 1.35), scheme (9 percent per source that asks something of the position) and the head coach's own taste (0.92 to 1.12, seeded on the coach so it travels with her). Kept in the NIL state so pay sheets, raises and portal prices agree.
* **Moves on cards.** The owner accepted the portal volume as realistic and asked that movement be tracked on cards. `PlayerCard.moves` records each transfer (year, from, to, why, how, pick, pay), saved and loaded with the card and carried to season players; the player page lists them.

Checked with one four game season and offseason through the app, then the next season's start. 654 portal entries, 640 moved, 310 drafted and all start, 14 went back to school. All 640 movers carry the move on the next season's roster and a sample player page shows it. Middle pay of top quarter players by position on the next pay sheets: Zeroback ₳91,250, Viper ₳76,375, Halfback ₳70,940, Slotback ₳61,170, Wingback ₳59,355, Offensive Line ₳50,855, Defensive Line ₳49,705, Keeper ₳44,820. Program views ran from about 0.75 to 1.77 at every position. Pick one's slot (₳16,880) was under pick two's (₳22,500) because of the budget cap on slots; the owner accepted that as like baseball. Pick 156 was slotted ₳8,600 and pick 310, the last, ₳957. Booster star keeps in this run: 13 top programs used them, 12 once and 1 twice. The test suite was not run.

The program view in numbers (`position_views` in `engine/nil_economy.py`):

* `need = 1 + NEED_SLOPE * (league average starter overall at the position - this program's)`, held inside `NEED_BAND`, with `NEED_SLOPE` 0.025 and the band 0.80 to 1.35. Starters are counted as everywhere else (2 at most positions, 4 on each line); an empty starting place counts as a 20.
* `coach = (1 + COACH_SCHEME * sources) * taste`. `COACH_SCHEME` is 0.09, `sources` is how many of the school and the play caller ask something special of the position (at most 2), and `taste` is a draw inside `COACH_TASTE`, 0.92 to 1.12, seeded on the head coach and the position (stream `coach-position`) so it goes with her when she moves.
* `view = need * coach`, which can run from about 0.74 to 1.78. It is stored in the NIL state by year so the pay sheet, the raises and the portal prices all read the same number.
* Who uses which value: a player's ask uses the base times the year's market swing. The general manager's price for her and her share of the pay sheet use the base times the year's swing times the program's view. Draft slots use the pick number alone.

A move on the card (`PlayerCard.moves`, written in `nil_economy.record_portal`) holds: `year`, `from`, `to`, `why` (the plain reason), `how` (`offer`, `draft` or `franchise`), `pick` (the draft pick number, or 0) and `pay` (the amount booked for her at the new program, or 0).
