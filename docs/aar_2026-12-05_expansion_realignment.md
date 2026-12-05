# After action record: 344 programs and a new conference map

Date: 2026-12-05

## What the owner asked for

Reset the starting conferences, since some schools sat in the wrong region and sizes ran from 9 to 16. Add the 40 FBS programs the league was missing and the 55 schools left in the owner's non football Division I plan, plus the rest of the UAA and NESCAC, Mount Union, North Central, Mary Hardin-Baylor, Wisconsin-Whitewater, three D2 programs (Pittsburg State, Valdosta State, Minnesota State), Loras, Carroll (Montana) and Grand View. Keep the HBCUs together in the Heritage League, except for a donor backed counterfactual that moves seven into major conferences: South Carolina State and Alabama State to the ACC, Jackson State to the SEC, Alcorn State and Prairie View A&M to the Big 12, and Alabama A&M and Tennessee State to the American. Bring back the Big East, with Notre Dame. Keep the created leagues where they make sense, and add conferences as needed. The owner will make more swaps after seeing the map. After the first map the owner moved Notre Dame to the Big East and, since 329 is an odd count, asked about bringing up the Southern Athletic Association; its nine 2026 to 2027 members came up as their own league. The owner then kept only one Trinity, the Texas school in the SAA, which keeps the plain name; the NESCAC's Trinity in Connecticut is out. Hendrix, a founding SAA member that left in 2025, joined to keep the count even, and Colorado College replaced Maryville.

## What changed

**The league grew from 205 to 338 programs in 30 conferences, each with 8 to 20 programs.** New Mexico State was on both the FBS list and the non football plan, so the plan added 54, not 55. Besides the programs the owner named, the Heritage League gained North Carolina A&T, Morgan State, Norfolk State, Southern and Arkansas-Pine Bluff, from the list of missing HBCUs shared before the owner's answer. The count is even, so a dynasty no longer retires Coast Guard at the start; the rule still applies whenever retirements or additions make the count odd. The program count test now retires one program first to keep testing that rule. Millsaps leaves the real SAA after 2026 to 2027; it stays here.

`scripts/realign_2026_12.py` holds every new school's details and the whole map. It creates the 133 team files, sets every program's conference, rebuilds `data/conferences.json` and `data/cvl_conference_directory.txt`, and sets each protected rivalry's type to match. It can be rerun: existing files keep their rosters and staffs.

| Conference | Programs | Notes |
|---|---|---|
| ACC | 15 | adds Louisville and the two donor HBCUs |
| SEC | 15 | adds Jackson State |
| Big 12 | 13 | adds Kansas, Alcorn State, Prairie View A&M; UCF to the American, BYU to the Pac-16 |
| Big Ten | 13 | Kansas to the Big 12; Rutgers and Notre Dame to the Big East |
| Big East | 12 | the classic core: Boston College, Georgetown, Notre Dame, Pittsburgh, Providence, Rutgers, Seton Hall, St. John's, Syracuse, Temple, UConn, Villanova |
| Pac-16 | 16 | adds BYU, Boise State, Fresno State, San Diego State; Idaho, Nevada and Wyoming to the Mountain West, Alaska Anchorage to the Pacific Rim |
| American | 14 | new, real 2026 members plus the two donor HBCUs, without Army, Navy and Temple |
| Sun Belt | 14 | new |
| Conference USA | 8 | new |
| MAC | 13 | new; Buffalo, Toledo, UMass and Western Michigan join from other leagues |
| Mountain West | 10 | rebuilt as the real football league |
| Border Conference | 10 | Texas and the desert border: UTEP, New Mexico State, Grand Canyon and the Texas schools |
| Moonshine League | 10 | the Rocky Mountain small schools, with Carroll |
| West Coast Conference | 10 | the real Catholic WCC |
| Pacific Rim | 13 | new: the Big West schools plus the Northwest small schools and Alaska Anchorage |
| Heritage League | 15 | the HBCUs outside the donor placements |
| Ivy League | 10 | unchanged, with Army and Navy |
| Patriot League | 8 | new |
| Yankee Conference | 11 | rebuilt as the America East analog |
| Galactic League | 12 | the Atlantic 10 and MAAC analog |
| Southern Sun Conference | 9 | new, Carolinas and Florida |
| Gateway League | 8 | new: the Midwest Catholic schools from the old Big East and the plan |
| Great Lakes Union | 8 | new: Horizon schools plus Ferris State and Grand Valley State |
| Midwest States | 12 | rebuilt as the Missouri Valley analog |
| Plains Athletic Conference | 10 | new: the Dakotas, Omaha, St. Thomas and the plains D2 schools |
| Prairie Athletic Union | 12 | Midwest small colleges and the D3 powers |
| UAA | 8 | new, the real eight |
| NESCAC | 10 | new, the real NESCAC without Trinity |
| SAA | 10 | new: Berry, Centre, Colorado College, Hendrix, Millsaps, Oglethorpe, Rhodes, Sewanee, Southwestern, Trinity |
| Northern Shield | 9 | the Northeast small colleges and academies |

Most conferences now average under 400 miles between members, against up to 800 before. The two that do not are the Pacific Rim (Alaska Anchorage) and the Mountain West (Hawaii).

**Engine.** The schedule builder merged any conference under 9 programs so that every team played 8 conference games, which swallowed all five 8 program leagues. The minimum is now 8, the owner's floor; those teams play 7 conference games and 5 outside.

**Roster script.** `scripts/generate_rosters.py` crashed for any school because the 13 a side slots made the roster longer than the 36 class years it rolled. It now rolls enough class years, stores the roster's real size and writes work rate with the other ratings.

**Site.** Team colors now find a school's file by its name in the file, so Florida A&M, Saint Mary's and the new names with symbols get their colors. Abbreviations were added for the new conference names. The README gives the new size.

**Design canvas.** The Conferences artboard now holds the new map, opening on the Big East and the Heritage League; the offseason and phone artboards show the new counts.

## Second round (the owner's moves)

After seeing the map, the owner made these changes:

- **UAA (11):** Johns Hopkins, Rice and Tulane join.
- **SEC (17):** Florida A&M, Texas and Oklahoma join; LSU leaves.
- **Pac-16 (19):** LSU, Oklahoma State and Gonzaga join. The owner calls this league the Pac-12; the name is open until its membership settles.
- **Big Ten (14):** Kansas joins. Missouri was already there.
- **Big 12 (9):** loses Texas, Oklahoma, Oklahoma State and Kansas.
- **Patriot League (10):** Hofstra and Fairfield join from the Galactic League (10).
- **Conference USA (10):** Old Dominion and Marshall join from the Sun Belt (12).
- **Southern Sun Conference (10):** Belmont joins.
- **The Great Lakes Union is gone.** Detroit Mercy and Valparaiso join the Gateway League (10); Cleveland State, Green Bay, Milwaukee, Northern Kentucky and Wright State join Midwest States (15); Ferris State and Grand Valley State join the Plains Athletic Conference.
- **Mountain West (11):** North Dakota State joins from the Plains (11).
- **Northern Shield (10):** Johns Hopkins leaves; Union and St. Lawrence, RPI's Liberty League rivals, are added as new programs.
- **Gateway League** is now a major conference: it gets a talent floor of 25 in `scripts/generate_rosters.py`, the same as the SEC.

That makes 340 programs in 29 conferences of 9 to 19.

## Third round: even P4 leagues

- **SEC (18):** Grambling joins, taking LSU's place in Louisiana as another donor backed HBCU.
- **ACC (16):** Norfolk State joins as another donor backed HBCU.
- **Big Ten (18):** USC, UCLA, Oregon and Washington join.
- **Big 12 (12):** Arizona, Colorado and Utah join.
- **Mountain West (13):** Oregon State and Washington State join.
- **Pac (10):** Arizona State, BYU, Boise State, California, Fresno State, Gonzaga, LSU, Oklahoma State, San Diego State and Stanford. Its name (still Pac-16 in the files) is open.
- **Heritage League (12):** without Grambling and Norfolk State. The owner named Tuskegee as a replacement if needed; at 12 it was not, and adding it would make the count odd.

All four P4 leagues are now even.

## Fourth round: Big East, Yankee Conference, Pac

- **Big East (10):** its real 2026 form without UConn: Butler, Creighton, DePaul, Georgetown, Marquette, Providence, St. John's, Seton Hall, Villanova, Xavier.
- **Yankee Conference (10):** now a football league of the old Big East's football schools with UConn, plus Army and Navy from the Ivy League and William & Mary (a new program; it played in the real Yankee Conference): Army, Boston College, Navy, Notre Dame, Pittsburgh, Rutgers, Syracuse, Temple, UConn, William & Mary.
- **America East (11):** the former Yankee Conference schools keep their league under the real name of that group, since the name went to the football league.
- **The Gateway League is gone.** Its five Big East schools left; Dayton, Loyola Chicago and Saint Louis joined the Galactic League (13), as in the real Atlantic 10, and Detroit Mercy and Valparaiso joined Midwest States (17). Its talent floor of 25 is removed until floors are set.
- **Pac (11):** Colorado State joins from the Mountain West (12). Boise State was already in.
- **Heritage League (13):** Tuskegee joins, keeping the count even at 342 after William & Mary.
- **Ivy League (8):** the real eight, without Army and Navy.

Notre Dame and Navy now meet as a conference game.

## Fifth round: Midwest States split

Midwest States had grown to 17. The owner chose to split off a Horizon group, named the Horizon League (9): Cleveland State, Detroit Mercy, Green Bay, Milwaukee, Northern Kentucky, UIC and Wright State from Midwest States, with Ferris State and Grand Valley State from the Plains. Midwest States keeps the Missouri Valley schools (10) and the Plains drops to 9. The owner kept the name America East for the old Yankee group. That makes 30 conferences.

## Sixth round: the Pac, the Ivy and Merchant Marine

- **Pac (13):** North Carolina A&T and Texas Southern join from the Heritage League, for the geography.
- **Ivy League (10):** Howard joins from the Heritage League, with Spelman as a new program, since this is a women's sport.
- **Merchant Marine is sunset** to keep the count even at 342. The Northern Shield drops to 9 and the Heritage League to 10.
- Merchant Marine was the backup in the odd count rule. A Coast Guard dynasty with an odd count (only possible after retirements) now stops with the existing message to add or retire a program; the test says so.

## Seventh round: the Pac reaches 16

- **Pac-16 (16):** Memphis (from the American, now 11), Texas State (from the Border Conference) and Air Force (from the Mountain West) join, so the name now matches: Air Force, Arizona State, BYU, Boise State, California, Colorado State, Fresno State, Gonzaga, LSU, Memphis, North Carolina A&T, Oklahoma State, San Diego State, Stanford, Texas Southern, Texas State.
- **Border Conference (10):** Chicago State joins as a new program in place of Texas State.
- **Mountain West (13):** Tarleton State joins as a new program, and Colorado Mines moves in from the Moonshine League (now 9).

That makes 344 programs, still even.

## Conference strength: tiers and pinned HBCUs

The talent floors in `scripts/generate_rosters.py` had stopped doing anything: the roster code still accepted a floor but no longer read it, after per team jitter was removed. Every school rolled its talent level from one league wide mix, so a fresh league came out flat, with conference averages between 49 and 57 and the SEC level with the NESCAC.

Each conference now has a tier from the owner's ladder, and each tier has its own mix of talent levels. `_pick_ai_archetype` in `engine/season.py` rolls from the school's tier; a conference without a tier uses the old league mix. The floors stay in the file, marked as unused.

- **Tier 1:** SEC, Big Ten, Yankee Conference
- **Tier 2:** ACC, Pac-16, Big 12, Big East, Mountain West
- **Tier 3:** American, Sun Belt, Conference USA, Ivy League, Heritage League, UAA
- **Tier 4:** MAC, Galactic League, West Coast Conference, Midwest States, Horizon League, Border Conference, Patriot League, America East, Pacific Rim, Southern Sun Conference, Moonshine League
- **Tier 5:** NESCAC, SAA, Prairie Athletic Union, Plains Athletic Conference, Northern Shield

The twelve donor backed HBCUs in the major conferences (Florida A&M, Grambling and Jackson State in the SEC; Alabama State, Norfolk State and South Carolina State in the ACC; Alcorn State and Prairie View A&M in the Big 12; North Carolina A&T and Texas Southern in the Pac-16; Alabama A&M and Tennessee State in the American) are pinned at a set level in every new game (National Power, after the change below).

Across three fresh leagues, conference averages now run about 61 to 65 in tier 1, 58 to 61 in tier 2, 55 to 56 in tier 3 and 47 to 53 in tiers 4 and 5, which overlap. The pinned HBCUs average 56.5, below their conferences' averages.

Tulane and Rice moved from the UAA to the Mountain West (15), back to real football, and the owner raised the Mountain West to tier 2. The UAA (9) is now a tier 3 mid-major, with Carnegie Mellon and Johns Hopkins staying. The tier averages above were measured before the Mountain West moved up.

The owner found those gaps far too narrow, so each tier's mix now leans hard on its own talent levels: tier 1 is all Regional Power or better, mostly National Power and Blue Blood; tier 5 is mostly Doormat and Underdog. Measured across three fresh leagues, school prestige now averages 67.7 in tier 1, 60.5 in tier 2, 55.9 in tier 3, 49.9 in tier 4 and 43.9 in tier 5, a spread of about 24 points against about 14 before. The talent levels themselves average 42 (Doormat) to 74 (Blue Blood), so about 32 points is the most the tiers can spread without changing the talent levels. The pinned HBCUs averaged 57.3 at Regional Power, below every tier 1 and tier 2 conference, so the owner moved them to National Power: they are built as programs that are strong at this sport whatever their profile in other sports, the way a hockey or lacrosse school is.

## Why prestige was so narrow, and the fix

The owner asked for programs to range from the 20s to the 80s. They ran only about 42 to 74. Since the November rating rework, every program draws its players from one league wide talent ladder (2% transcendent down to 23% project players), and a program's talent level only shifts each player's roll by a fraction of its gap from the middle: `ARCHETYPE_SHIFT_SCALE` was 0.35, a shift of about minus 8 to plus 9 levels. Every roster kept the same mix of stars and projects, so a Blue Blood roster averaged about 46 overall and a Doormat about 31. The prestige formula was set in November for team averages of 18 to 59, which today's rosters never reach.

The shift is now 0.7 (about minus 16 to plus 18 levels). Starting prestige by talent level, measured over 30 programs each:

| Level | At 0.35 | At 0.7 |
|---|---|---|
| Doormat | 41 (35 to 51) | 32 (26 to 40) |
| Underdog | 45 (40 to 51) | 36 (31 to 42) |
| Punching Above Their Weight | 51 (40 to 66) | 50 (39 to 65) |
| Regional Power | 58 (46 to 72) | 61 (49 to 75) |
| National Power | 66 (55 to 78) | 75 (64 to 88) |
| Blue Blood | 74 (60 to 84) | 90 (77 to 99) |

With the tiers, a fresh league's tier averages went from 67, 62, 57, 50 and 44 to 78, 68, 59, 46 and 35. Every roster still mixes stars and weaker players; the whole mix moves up or down with the program. In the first week of a season (mostly non conference games), games won by 30 or more rose from 16% to 26% and the median margin from 17 to 18 points, since strong and weak programs are now further apart. The engine's rating gap dial (`rating_scale_slope`) is the lever if that runs too high. Notre Dame is still in the Big East (12). The Civil War, Apple Cup and Territorial Cup became non conference rivalries. Conference talent floors will be set after the owner settles the map; they predate this realignment. Four protected rivalries changed type with these moves: Southwest Classic and Bedlam are now non conference games; Sunflower Showdown is non conference; the Border War is a conference game again.

## Checks

A new season with all 344 programs builds 2,064 games, 12 for every program, with all 30 conferences intact and a staff for every program. One week of 145 games took 92 seconds with 329 programs, so a season runs about 21 to 22 minutes. Notre Dame plays all five of its protected rivals (USC, Navy, Stanford, Purdue, Michigan State) and 7 Big East games; Purdue and Michigan State are now non conference rivalries. Every program's colors are in the site's color list. The setup page and a new season's pages load. The program count, schedule, frozen NiceGUI and root redirect tests pass. The full suite was not run.

## Open for the owner

- Conference talent floors in `scripts/generate_rosters.py` still cover only the SEC, Big Ten, ACC, Big East, Pac-16 and the Yankee Conference. The Big 12 and the American have none, and the Yankee Conference keeps a floor of 28 (higher than the SEC's 25) though it is now the America East analog.
- Seven of the new schools (Xavier, St. John's, Seton Hall, Lipscomb, Valparaiso, Pepperdine, Saint Louis) and Emory were removed in an earlier realignment and are back by request.
- Hartford plays D3 in real life now; it sits in the Yankee Conference.
- New programs have no protected rivalries yet, such as the Bayou Classic (Southern and Grambling) or Temple and Villanova.
