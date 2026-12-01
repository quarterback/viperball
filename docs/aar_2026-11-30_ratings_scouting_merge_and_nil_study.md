# Line ratings, scouting and development merged, plus an NIL study

30 November 2026. This run took the owner's requests for pass rush and blocking ratings, for the scouting and player development models from the baseball and tennis games, and for a look at what NIL could become. It ran three agents and joined their work into one pull request.

## What was asked

* Make sacks and tackles for loss come from players who are rated for them, the way Front Office Football does.
* Bring in the scouting and development models from the owner's baseball and tennis games where Viperball lacks them.
* Partway through: stop running tests and check the work directly instead.
* Study what a fuller NIL system would look like, built around a general manager who runs NIL, the portal, the budget and contracts while coaches decide who fits their system. Design only.

## What happened

1. **Line play ratings.** One agent built five ratings, the contests that use them and the site views. Its record is [aar_2026-11-30_line_play_ratings.md](aar_2026-11-30_line_play_ratings.md).
2. **Scouting and development port.** The source models were read in the baseball repo (`hybrid-baseball`, `o27v2/college.py`, `scout.py`, `college_potential.py`) and the tennis repo (`tennis-team-manager`, `app/jhsaa_develop.py`, `app/coaches.py`, `app/scout_intel.py`). Viperball already had recruit scouting and a single coaching boost, so the port added what was missing. A second agent built it on a separate copy of the branch, because the ratings agent was editing the same files. Its record is [aar_2026-11-30_scouting_fog_and_dev_stock.md](aar_2026-11-30_scouting_fog_and_dev_stock.md).
3. **Join.** The port had guessed the names of the new line ratings. They were renamed to the real ones (`pass_rush_technique`, `pass_rush_strength`, `run_stop`, `pass_block`, `run_block`) before the merge. The only merge conflict was the session record, where both agents had written a step 3. Work in progress was committed and pushed while the agents ran.
4. **Direct checks instead of tests.** Once the owner asked for no tests, both agents were told to stop their runs. After the merge:
   * Modules import and games sim.
   * One full offseason ran through `Dynasty.advance_season` with player cards, on six Big East teams. Without staffs the old and new paths matched exactly, as they should, since staff teaching is the only difference. With generated staffs, 178 of 180 players were taught something, overall grew 2.5 a player against 3.2 on the old path, and the line ratings grew 1.2 to 1.7.
   * On a fresh season, another team's player page shows the scouted estimates and the line ratings. Your own player page shows exact ratings. The team page shows the line grades, and the players page loads.
5. **NIL and general manager study.** A third agent read Viperball's NIL code, the tennis portal and scholarship views, the baseball economy and the pro league's owner model. The note is [design_nil_and_general_manager.md](design_nil_and_general_manager.md). Nothing in it is built.

## What went well

* Running the port on its own copy of the branch kept the two agents from overwriting each other. The merge needed one rename and one small conflict fix.
* Checking one offseason directly with and without staffs showed the new development path is the only change, which is a quicker answer than the suite.

## What to fix next time

* A first read of the offseason check showed growth of up to 50 points. The cause was player ids repeating across teams in the check script, not the game. Key checks by the card, not the id.
* Saved seasons on this server came from another server and could not be opened, so a fresh season had to be built for the page checks.
* The pull request was already open from this branch, so the new work joined it instead of becoming a new one.

## Left open

* Team rosters, the players list, compare and the ratings tables still show true ratings for other teams.
* The season only "run it back" path develops players without staff teaching.
* The first offseason on a real save is the one to watch.
* The NIL note ends with eight questions for the owner. Its two bug fixes (market size always medium, retention money ignored) wait behind the same switch.

## Follow up: real ratings by default

The owner ruled that scouting estimates are internal to the game. Pages should show real ratings, because they are easier to judge and nobody can act on hidden numbers. The player, recruit profile and portal pages now show real ratings by default. A "Real ratings" and "Show scout ratings" toggle (`?ratings=scout`) swaps in the staff and ViperScout estimates for players you do not coach. Your own players have no toggle. The dynasty hub's portal and recruiting rows also show real ratings unless the toggle is set. Checked directly on a fresh season: the default page shows the real overall and no scouted table; the toggle shows the scouted table.

## Follow up: NIL, general manager and S&C merged

The build from the NIL study ran on its own copy of the branch and merged with no conflicts. Its record is [aar_2026-11-30_nil_general_manager_and_sc.md](aar_2026-11-30_nil_general_manager_and_sc.md). After the merge the NIL pages, the team page with pay and the Fire GM button, the player page with the scout toggle and the dynasty hub all rendered on a fresh season. The new player facing text and docs called players "he"; Viperball's players are women, so those lines now say "she" and "her".
