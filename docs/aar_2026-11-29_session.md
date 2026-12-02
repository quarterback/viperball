# Session AAR, November 29, 2026

## Steps

1. **Second half restart, coin toss and Delta Yards bookkeeping.** Applied the uploaded
   patch as written. It fixes the missing second half restart, adds the coin toss, and stops
   bonus possessions from carrying the other team's Delta cost. Ran the full test suite file
   by file on the change and on main: 456 tests in 64 files pass on both. Record:
   [aar_2026-11-28_halftime_restart_coin_toss.md](aar_2026-11-28_halftime_restart_coin_toss.md).
2. **Scores link and faster reopening.** The slow season page came from reopening the save,
   which read every box score before the first page. Box scores now load per game when a
   page asks. Reopening a full season went from 4.0s to 0.68s, and the season page reads one
   box score instead of 1,224. Added a Scores link to the latest week. Full suite: 525 pass,
   1 fails, and that one fails on main too. Record:
   [aar_2026-11-30_scores_link_and_fast_reopen.md](aar_2026-11-30_scores_link_and_fast_reopen.md).
3. **Defensive pressure, in game adjustment and run stops.** Each school now has its own rush
   count habit, the situation and the offense's recent kick passes and runs move the rush and
   the front with a lag set by the coordinator's adaptability and stubbornness, who rushes
   varies, and each call records its reason. Correct run reads and school run fits produce
   more stops at or behind the line, and the deep schools cut breakaways short. Over two full
   seasons: run stuffs 19.4 to 22.3 percent, tackles for loss with sacks 7.3 to 8.2 a game,
   sacks 2.30 to 2.38, completion 55.1 to 55.9 percent, points 40.1 to 38.9. Full suite: 526
   pass. Record:
   [aar_2026-11-30_defensive_pressure_and_run_stops.md](aar_2026-11-30_defensive_pressure_and_run_stops.md).
4. **Line play ratings.** Players now have pass rush technique, pass rush strength, run stop,
   pass block and run block, derived for old saves and team files and grown in development,
   with line archetypes. The sack and run stop contests use them, so sacks and stops come
   from the teams with the players. Over two full seasons: sacks 2.38 to 3.74 a game, tackles
   for loss with sacks 8.2 to 10.1, stuffs 22.3 to 24.7 percent, points 38.9 to 36.8; top
   quartile pass rush teams 4.65 sacks a game against 2.56 for the bottom. The site shows a
   Defensive player of the game with a pass defense and pressure table, week standouts,
   season disruption leaders, team line grades and the new ratings. Full suite not rerun at
   the owner's request. Record:
   [aar_2026-11-30_line_play_ratings.md](aar_2026-11-30_line_play_ratings.md).
5. **Scouting fog and staff driven development.** Ported the baseball game's two report
   scouting fog and the tennis game's development stock. Players you do not coach, portal
   players and recruits now show your staff's and ViperScout's estimates, with potential as
   a star range; your own players are exact and show what the staff taught last offseason.
   Each offseason the natural arc runs, then every coach teaches from a finite stock under
   caps. Calibration over generated rosters: league average overall ends 0.6 to 1.5 below
   the old path after four or five offseasons, and the best staffs develop about 2 to 2.5
   overall more than the worst over a career. Record:
   [aar_2026-11-30_scouting_fog_and_dev_stock.md](aar_2026-11-30_scouting_fog_and_dev_stock.md).
6. **Merge, direct checks and an NIL study.** Joined the line ratings and the scouting and
   development port into one branch, renaming the port's guessed rating names. At the
   owner's request no tests were run; instead one offseason ran directly with and without
   staffs (with staffs, 178 of 180 players taught, overall 2.5 a player against 3.2 before)
   and the merged pages rendered on a fresh season. A design study for NIL with a general
   manager seat was written and not built. Record:
   [aar_2026-11-30_ratings_scouting_merge_and_nil_study.md](aar_2026-11-30_ratings_scouting_merge_and_nil_study.md).
7. **NIL, a general manager and a strength and conditioning coach.** Built on the owner's
   decisions after the NIL study. Every program has a GM who runs all NIL and portal money in
   bucks (₳) and an S&C coach. Budgets run from ₳50,000 to ₳20,000,000 by prestige order,
   home market (now read from the program's state), results and boosters. Every player has a
   pay deal set by the GM. After each season underpaid players ask for more; the GM meets the
   demand or the player enters the portal asking it (about 90 to 150 a season, none before).
   AI head coaches fire GMs and a GM market fills the seats; the user can only fire their GM.
   A good S&C coach adds about 0.4 overall a season in speed, agility, power and stamina and
   cuts injuries about 14 percent and time out about 18 percent; a poor one adds nothing.
   Modeled on Football Manager's director of football, physio and fitness staff. The site has
   an NIL page in the menu, pay and front office sections on team pages, and asking prices in
   the portal. No tests run, at the owner's request. Record:
   [aar_2026-11-30_nil_general_manager_and_sc.md](aar_2026-11-30_nil_general_manager_and_sc.md).
8. **Player motivations beyond money, and franchise players.** Every player now has a
   motivation profile of five weights (money, playing time, scheme fit, staying close to
   home, a big program), built from the preferences recruits already had and carried onto
   the player card, into the portal and into one yearly decision to leave that names its
   main reason. Recruits and portal players weigh each school's money, depth chart, scheme
   fit, distance from home and size; a school where she would never play or does not fit
   loses points whatever she cares about. Location did nothing before (every program was
   filed under one region): recruits now sign an average of about 840 miles from home
   against about 1,100, and 14 to 15 percent in their home state against 3. Five stars sign
   outside the top fifth of programs 19 to 27 percent of the time, mostly for home, against
   37 to 63 percent by accident of signing order before. The portal now lands players: about
   335 of 600 entries find a new school against about 45 of 700, and nearly every player who
   leaves for playing time and moves starts at her new school. Programs in the lower two
   thirds of the league may add one franchise player an offseason, paid by a booster outside
   the NIL budget (38 to 50 programs used it). General managers with a good name can be hired
   away by bigger programs. The site says what each player cares about, why each portal
   player left, who may leave and who is a franchise player. The test suite was not run, at
   the owner's request; one new fast test file was. Record:
   [aar_2026-11-30_player_motivations_and_franchise_players.md](aar_2026-11-30_player_motivations_and_franchise_players.md).
9. **Follow ups to the portal and pay, and a mechanics record.** After step 8 the owner
   changed four rules. A portal player nobody offered now goes into a draft: programs pick
   lowest prestige first for two rounds, each taking the best player left who would start
   for it, at pay slotted by pick number and capped at an eighth of the program's budget
   (the return rule, and a placement rule that briefly replaced it, are gone). Pay follows
   position: a base value per position, a swing for the whole market each year, and each
   program's own view from its depth chart need, its scheme and its head coach's taste.
   Boosters at programs above the franchise line keep three, two or one stars an offseason
   by prestige tier. Every move is written on the player's card with the year, both
   schools, why, how, the pick and the pay. One four game season and offseason through the
   app, 204 programs: 654 portal entries, 640 moved, 310 drafted and all start, 14 went
   back to school; slots from ₳16,880 for pick 1 (under pick 2's ₳22,500 because of the
   budget cap, which the owner accepted as like baseball) to ₳957 for pick 310; 13 top
   programs used booster keeps; middle pay of top quarter players from ₳91,250 for
   Zerobacks to ₳44,820 for Keepers; all 640 movers carry the move on their card. The owner
   accepted the portal volume as realistic. Then the five topic records were audited
   against the code and given their formulas, constants and stream keys, with superseded
   rules marked, and one consolidated record was written for every system built today:
   what it solves, where the idea came from, how it works step by step, what is
   deterministic, what the site shows, the measured results, the limits, how to reuse it in
   another game, a table of every constant and the open questions. No code changed and no
   tests were run. Record:
   [mechanics_record_2026-11-30.md](mechanics_record_2026-11-30.md).
10. **The S&C coach as the line coach, and S&C careers.** The owner wants a good offensive
   line to be a difference maker and said the strength and conditioning coaches are in
   effect the line coaches, and that they should be able to move into other coaching roles
   like any coach. The S&C coach now has a line play teaching rating and a line pass of
   her own each offseason for offensive and defensive linemen; the rest of the staff
   keeps one fifth of its old voice on those ratings. Measured over four offseasons on 40
   generated programs: a lineman gains about 5.2 points a year on each line rating under
   an elite S&C coach, 2.7 under an average one and 1.7 under a poor one; the starting
   line is about 4 points better on each of the four line measures; the league average
   is unchanged against the old path. She also has a career record and a name in the
   profession, can be hired away by a bigger program as S&C coach, and can take a line
   coach, coordinator or head coach job by beating a newcomer the carousel hired (12
   such moves and 33 moves up in 14 offseasons of a 60 program league). General managers
   and coaches stay separate careers, now checked in the markets. The game engine was
   not touched. Record:
   [aar_2026-11-30_sc_coach_lines_and_careers.md](aar_2026-11-30_sc_coach_lines_and_careers.md).
11. **S&C coaches paid, fired and hired.** Strength and conditioning coaches now use the coaches' salary and contract model, the human can fire and hire hers, and AI programs fire for poor line results. Stopped by the owner before its league measurement; 17 targeted tests pass. Record: the last section of [aar_2026-11-30_sc_coach_lines_and_careers.md](aar_2026-11-30_sc_coach_lines_and_careers.md).
12. **Lifer head coaches.** A head coach with ten or more seasons in a row at one program lifts game day, development and player retention by 0.9 percent, compounding by a fifth each season to 5.5 percent, with a small yearly jitter. Success does not matter. Record: [aar_2026-12-01_lifer_head_coaches.md](aar_2026-12-01_lifer_head_coaches.md).
13. **Coaching pools, extensions, booster gap fills and promotions.** Every program now has a coaching pool set from its place in the prestige order and its market (₳3.5 million to ₳32 million), which grows as the program climbs and never falls below its start; coaches ask a market price from their standing, as players do for NIL; head coaches earn automatic extensions with a raise (one year for a conference title or bowl win, one for a playoff trip, and two, three or five for the deepest round); a booster fills a head coach's gap at programs in the upper half; assistants build a compounding promotion annuity; and the staff get the first look when a seat opens. Over six measured offseasons of all 205 programs the middle head coach went from about ₳2.9 million in the bottom prestige quarter to ₳9.3 million in the top, the best paid near ₳17 million; 138 extensions, 89 booster gap fills, 212 internal promotions, and coordinators became head coaches about three times as often with the annuity as without. Record: [aar_2026-12-01_coaching_pool_extensions_promotions.md](aar_2026-12-01_coaching_pool_extensions_promotions.md).
14. **The coaching ladder: sitting head coaches hired away.** The owner wants bigger programs to hire away sitting head coaches as a normal part of every offseason, following the real ladder of proving grounds, launchpads and destinations. Every open head job at a computer program, biggest first, now goes after the sitting head coaches below it who win above what their program's place in the prestige order predicts (with postseason breakthroughs, record and name counting too), and the coordinators of the biggest programs; her program can match, but a much bigger offer usually wins, and her seat is then searched in turn. The lateral step down, the hybrid climb and promotion in place are tracked, destinations offer their coaches new deals, and firing now reads each program's expectation instead of the flat .350 rule, which was the source of the churn. Over six measured offseasons of 205 programs: sitting head coaches hired away went from none to about 11 a year, three in four of them up a rung; all head coach hires fell from about 150 a year to about 54; 11 lateral step downs and 22 hybrid climbs; the top quarter keeps its coaches longest. The coach page is now a career profile with a bio strip, a season by season table grouped by school (expected against actual wins, unit ranks for assistant seasons, notes on every move) and a moves feed; the NIL page lists every hire away with its track. Record: the last section of [aar_2026-12-01_coaching_pool_extensions_promotions.md](aar_2026-12-01_coaching_pool_extensions_promotions.md).
15. **Accessibility and usability pass on the stats site.** The owner asked for the site to follow the 18F UX Guide, the U.S. Web Design System, the GOV.UK Design System and WCAG 2.2 AA. The rules the site follows are now written down in plain language with their sources in [ui_guidelines.md](ui_guidelines.md), linked from the README. Twelve pages (site home, season home, week scores, game, team, player, coach, NIL, payroll, highest paid, portal tracker and dynasty hub) were checked with axe-core and scripted checks at 1440 and 390 wide in the light and dark themes. Every page lacked a main landmark and a skip link, dark theme links were near black on near black, losing scores were light gray at 2.9 to 1, sortable headers were not buttons, text boxes lost their focus ring, several phone controls were under 44 pixels, the player detail tables had no header cells, the week menu had no way to work without scripts, and portal crest letters could fall under 3 to 1. All were fixed in the shared page frame and the templates, with a contrast floor for every theme; the 48 page loads now show no axe violations. Left open: in table links and sort buttons are 24 pixels tall rather than 44, three game page tables are unnamed, and two pages outside the check still change on select without a no script path. Record: [aar_2026-12-01_accessibility_pass.md](aar_2026-12-01_accessibility_pass.md).
16. **The crash after creating a dynasty.** Dynasty saves of about 31 MB were each copied into save history and never trimmed, filling the live server's disk; the failed save then broke the page. Dynasty saves keep no history now, old copies are cleared at start, saves never raise, and every action saves after sending the player on. Record: [aar_2026-12-01_save_crash.md](aar_2026-12-01_save_crash.md).
17. **Finances & NIL.** The owner wrote a spec to turn the NIL pages into a compact money reference ([spec_finances_nil_2026-12-01.md](spec_finances_nil_2026-12-01.md)). The section is now Finances & NIL, with one header on every page (dynasty, season picker, a one line national strip that gives the net balance with unspent money and deficits apart) and tabs for Programs, Conferences, Player Earnings, General Managers and History. Programs is one dense table with ranks that follow the sort, filters, budget used bars and minus signs, plus a Leaders and outliers view. Conferences has rankings, a share chart and box plots, and a profile for each conference. Player Earnings has a national board, position and class breakdowns, and pay against peers and production. GMs have a directory and career pages. Program pages are split into Finances, Payroll, Front Office and History. History covers the nation, conferences and programs by season with changes and all time records. The portal tracker and recruiting classes carry the section's tabs and season. Long tables show 50 rows a page and sort the whole list on the server. NIL spending, booster money and coach salaries stay apart in every total; utilization comes from totals; over budget uses unrounded amounts. No engine change. Record: [aar_2026-12-01_finances_nil_redesign.md](aar_2026-12-01_finances_nil_redesign.md).
18. **Pages and conference menus on every long list.** The owner asked for pagination on every list across the site and conference menus where they make sense. One shared pager now serves the whole site: the router sorts the full list, cuts 50 rows, and the Previous and Next links keep every filter; long tables sort the whole list from their column headers on the server. It is used on college player stats, team stats, KenPom, luck, the schedule, referees, injuries, alumni and ratings, the high school rankings and seniors, WVL careers, world rankings, international team stats, saves, search and the archives. Conference menus (with Independents when a league has them) were added or moved to the server on those college lists and the awards page, a state menu on high school, a confederation menu on the international lists, and club, mode and division menus where they fit; the pro schedule, injuries and division menus now work without scripts. The Finances and NIL pages were left to the build redesigning them. Record: [aar_2026-12-01_pagination_and_conference_filters.md](aar_2026-12-01_pagination_and_conference_filters.md).
19. **Engine tuning batch.** The owner asked for eight provisional engine changes and then revised them after a source review. Bonus possessions are now an optional rule, off by default, with a box on the new season and new dynasty pages. An interception returned off a lateral after a kick pass catch now uses the ordinary talent based return instead of a flat 35 yard average, and all three return paths share one helper. The coordinator's existing in game monitor now puts an extra defender on a receiver who carries the kick pass game and reads repeated runs sooner and harder, with each move recorded as a call reason. The snap kick bar rose from 0.40 to 0.55 and the sixth down value model weighs the snap kick and the field goal separately; sack_rate_scale fell from 1.1 to 0.85; procedural fouls happen 0.85 as often. Kick pass passing and receiving yards are now separate counters, a fumbled catch kept by the offense now credits the receiver, and the reconciliation benchmark checks passing against receiving yards. In 150 coached games: return touchdowns per game 0.73 to 0.60, sacks per team game 2.86 to 2.54, procedural penalties per game 8.0 to 6.6, snap kicks 760 to 396 and place kicks 739 to 971, points about the same. Record: [aar_2026-12-01_engine_tuning_batch.md](aar_2026-12-01_engine_tuning_batch.md).
20. **The Discount and Interception Mark Rule.** The owner felt interceptions were returned for touchdowns far too often; players are slower, and the field is covered as in Australian rules, where a player who takes the ball marks it and has a shot. An interception returned for a touchdown is now a discount (DTD), worth 6 points instead of 9. Returns are shorter, with the other team's fastest players chasing and most open field runs shut down. The intercepting player may instead mark the ball and take a free kick, an unopposed snap kick worth 5 that she takes herself; made or missed, her team keeps the ball at its Delta spot. Marks are always on and never earn a bonus possession. She chooses at once by weighing the points of each choice, with her kicking, read and speed, the special teams coordinator's kicking preference and the head coach's risk tolerance. Every page says discount; box scores add DTD, marks and free kicks; the scoring reconciliation lists both as their own lines. In 100 games: discounts per interception 19 percent to 4 percent, about one interception in five marked, free kicks made 23 percent of the time, points per game 78.9 to 75.4, the interception rate unchanged. Record: [aar_2026-12-01_discounts_and_free_kicks.md](aar_2026-12-01_discounts_and_free_kicks.md).
21. **Defensive kicking and the mark decision.** Free kicks after an interception mark went in about 23 percent of the time because most interceptors kick modestly. The owner asked to keep that rate, not raise kicking accuracy, and instead make kicking matter for the players who intercept. One table now says how much kicking matters: the Zeroback's primary skill, a significant secondary skill for a Keeper, a valuable one for a Viper or flanker who plays defensive back, by archetype for other Vipers and flankers, and an occasional lineman specialty. New players (opening rosters, recruits, high school and portal players) may be kicking specialists, with a chance of 0.4 times that importance and about 10 more points on kicking and accuracy; nothing else about them changes. The new ball playing Keeper covers, catches and kicks, with no kicking bonus. A Keeper's overall weighs kicking more, the special teams coordinator teaches Keepers and kicking defensive backs with a full coordinator's voice, and computer programs add up to 10 percent to a recruit's score for kicking at those positions. The mark decision now weighs the chance of being tackled at once, her kicking, the score and the Delta restart, fatigue, the clock late in a half, the coordinator's caution or return aggression and the head coach's risk tolerance, and the flat lean toward marking fell from 3.0 to 1.5. In a fresh league Keepers kick 36.4 to 39.5 on average, Vipers and flankers 35.0 to 36.1, linemen 32.0 to 32.3, Zerobacks unchanged; ball playing Keepers are 16 percent of Keepers. In 30 games, marks per game 0.73 to 0.77, the mean make chance when a player marked 0.22 to 0.21, and trailing teams now mark 24 percent of their interceptions against 12 percent for leading teams (before, 14 and 20). Record: the last section of [aar_2026-12-01_discounts_and_free_kicks.md](aar_2026-12-01_discounts_and_free_kicks.md).
22. **Game day coaching overhaul.** The head coach now runs the game through a new module, `engine/game_management.py`: a live objective each snap that tilts existing play, front and special teams choices and sets the pace; victory formation from remaining downs, opponent timeouts and the clock instead of a fixed 50 seconds; timeouts as competing requests weighed against keeping one, with the defensive reserve now read from the defense's own clock management and timeouts now actually stopping the clock; scheme resets that change the next few calls; 6th down weighing go, snap kick, field goal and punt in one model with win chance late; coordinator adaptation, pressure back off and receiver shadowing (later folded into the coordinator monitor from step 19); and the S&C coach running line rotations on game day. No coaching bonuses to yards or scoring and no interface changes. Smoke run of 60 games: scoring 76 against 79 off, every kneel ran out its period. Record: [aar_2026-12-01_game_day_coaching_overhaul.md](aar_2026-12-01_game_day_coaching_overhaul.md).
23. **Victory formation as a terminal action.** Kneels now wait for the last 25 seconds (or the play clock no longer mattering) and still must finish the game; before that the leading team runs its offense, the trailing defense loads the box against the clock burn and the offense answers with counters and edge runs. Coaches also read the optional bonus possession rule from PR #445. Kneels fell from about 4.5 to 1.2 a game in a 30 game smoke run. Record: the follow up section of [aar_2026-12-01_game_day_coaching_overhaul.md](aar_2026-12-01_game_day_coaching_overhaul.md).
24. **Merging game management with the engine tuning batch.** PR #445 reached main first, so this branch was merged with it. The 6th down function keeps #445's single kick value formula and its better kick rule as the fallback with game management off, and routes the call through the head coach with it on. The coordinator monitor from step 19 is now the only dominant receiver coverage; the head coach's offensive coordinator reads it and looks to other receivers, and this branch's own shadow mark was removed. Box checks read #445's front threshold setting. Record: the merge section of [aar_2026-12-01_game_day_coaching_overhaul.md](aar_2026-12-01_game_day_coaching_overhaul.md).
25. **Field dimensions for 13 a side.** The field had never been spelled out beyond the American college field. Written into the 13 a side decision: length (100 yards), end zones (10 yards) and posts fixed on every ground; width varies by ground within bands, preferred 65 yards (pro 63 to 70, college 60 to 72, high school 55 to 65, neutral site postseason 63 to 70), registered before the season and fixed for it; hashes three eighths of the width from each sideline. At 63 yards, 13 a side has the same space per player as 11 a side on the old field. Canadian end zones considered and not adopted. No engine change. Record: [aar_2026-12-01_field_dimensions.md](aar_2026-12-01_field_dimensions.md).
26. **Thirteen players per side.** Added the Concierge, Wide Monitor and Rover as mandatory assignments, and the Upback and Split End as a shared offensive slot. The matched study compared three personnel modes with the previous engine over 48 games. Adaptive games averaged 69.75 combined points against 77.67 in the previous engine. Record in [aar_2026-12-01_thirteen_a_side.md](aar_2026-12-01_thirteen_a_side.md).
27. **Deep End and the rules patch.** Brought the field dimensions decision into the expansion branch and recorded Deep End as the new name for the return position. Record in [aar_2026-12-01_rules_integration.md](aar_2026-12-01_rules_integration.md).
28. **Rulebook version 3.0 patch.** Reconciled the supplied patch with the expansion branch, synced the README and recorded proposed mechanics that still need engine changes. Record in [aar_2026-12-01_rulebook_v3.md](aar_2026-12-01_rulebook_v3.md).
29. **Coaching, roster and NIL logic for thirteen a side.** The NIL market, transfer portal, roster continuity target, WVL roster cut, FCS fill teams, injuries, coaching portal and WAR now know the five new positions; the engine's offense fallback no longer counts Rovers and Wide Monitors as offense; game management reads the 13 players on the field and steers the Upback or Split End call by its full objective set; a roster that says Deep End reads as the Keeper. Record: [aar_2026-12-02_thirteen_coaching_and_rosters.md](aar_2026-12-02_thirteen_coaching_and_rosters.md).
30. **Awards, rotation settings, role ratings and bad snaps for thirteen a side.** All League teams have a slot for each new role; the new roles have their own rotation settings (correcting the earlier record, which said they had none); six coaching styles gained recruiting preferences for them; the Concierge and Wide Monitor are never Seagulls. The owner's role table is codified on existing ratings, with archetypes compared on their average peak, and a bad snap chance set by the Concierge's Technique now affects snap kicks, field goals and punts. Record: the follow up sections of [aar_2026-12-02_thirteen_coaching_and_rosters.md](aar_2026-12-02_thirteen_coaching_and_rosters.md).
