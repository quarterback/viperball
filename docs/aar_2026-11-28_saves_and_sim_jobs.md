# AAR: playable saves, background sims, trimmed play by play and live coach records

## What was reported

1. Simulating on a phone timed out a lot. The browser was left on a dead address, and getting back meant trimming the address to viperball.xyz, landing on the home page, and clicking through to the season. On the laptop a page called "You're offline" with Retry and Home buttons kept getting in the way.
2. A season simulated on the phone wouldn't load on the laptop. Save and open didn't work, so a save couldn't move from one machine to another.
3. In dynasty mode the coach's record stayed 0-0 while the season was simmed.
4. The laptop couldn't open viperball.xyz at all ("can't establish a secure connection") while viperball.fly.dev worked.

## What was wrong

**Sims held the request open.** The sim buttons posted a form and waited for the games to finish. One week of the full engine takes 35 to 40 seconds for 205 teams. "Simulate remaining games" takes many minutes. Phones drop requests that long, especially when the screen locks. The sim kept running on the server, which is why the season was there once he found his way back. The box score and autosave writes after each sim also ran on the server's main loop. A week writes about 70 MB of box scores, so the whole site stalled while that happened. Any page opened during the stall failed, and the service worker swapped in its offline page. That was the interstitial.

**Seasons lived only in memory.** A season was a Python object in the server process. The only thing written to disk was a read only stats archive. A restart, a deploy, the four hour idle cutoff, or the 50 session cap removed the playable season for good. The Saves page opened the archive, not the season. The old Download and Upload on the Data tab only worked in dynasties, and an upload only became a stats archive. Creating any new season also deleted the box scores of every season not in memory.

**Coach careers are only added up at season end.** Dynasty careers absorb a season's record when the season is advanced to the offseason. Every page in between showed the record from before the season, so a first year coach read 0-0 all year.

**The laptop problem was not the app.** The server and certificate answered normally over HTTPS from outside, and viperball.fly.dev worked on the laptop. The fault is the laptop's network or DNS for the viperball.xyz name.

## What changed

**Background sim jobs** (`api/sim_jobs.py`). The sim buttons start a job and the season page comes straight back, in about 0.03 seconds. The job runs in its own thread with its own event loop, so a dropped connection can't stop it and its database writes stay off the main loop. The season page shows what is running and checks every three seconds (and right away when a phone wakes) and reloads when the job ends. An error shows on the season page instead of a dead request. One job runs per season, so a double tap does nothing. "Simulate remaining games" runs week by week, shows "Week 7 of 15", and saves after each week. Opening the sim form's address directly now goes back to the season.

**Playable saves** (`engine/live_saves.py`). The whole session (season, dynasty, portal, injuries, DraftyQueenz) is written to the database when a season or dynasty season is created, after every sim job, and after every other change made through the site. The game results are left out of that save because they already sit in the box score rows; the save stores a marker for each one and reads it back when the season reopens. Any address for a season reopens it from its save when it isn't in memory. That covers a restart, an eviction, and another device. The home page, the College page and the Saves page list saved seasons. On the Saves page, Open goes to the playable season or dynasty, and the duplicate stats autosave is hidden. Rename, Fork and Delete work on playable saves, and Fork copies the box scores too. Evicting a session from memory no longer deletes its box scores, and the orphan sweep keeps box scores for any season with a save.

**Save files.** "Download save" sits on the season page header, the dynasty page header and the Data tab. "Open a save file" on the Saves page opens it as a new playable copy. The old dynasty JSON download, the college import card and the stats only upload were removed.

**Play by play only where it matters** (`engine/play_log.py`). The engine still plays out every snap to simulate a game, but a finished game now keeps its full play by play only when a human controlled team played in it. Every other game keeps its score, team stats, player box lines, drive summary and coaching records, plus a short play log with only the fields the game reads later: coach learning, team identity, and quarter by quarter scoring for ratings. A trimmed game is about 216 KB instead of about 850 KB. One week now adds about 98 MB to memory instead of about 155 MB, and box scores on disk shrink by the same share. Coach learning and team identity give results on trimmed games, and every season page, analytics view and data export loads. A trimmed game's box score page says its play by play wasn't kept. "Keep play by play for every game" is a checkbox on the new season form and the dynasty season start form, and a button on the season page that changes it for games simulated from then on. It is off by default.

**Save files hold only what the game needs.** A save file is the session with its game results inside and nothing else, like a sports management game's core league file. Because simmed games are trimmed, a file after one week is about 2.5 MB. Box score rows are not copied into the file.

**Signing.** Saves are pickled, and a pickle can run code when it is opened, so every save and save file is signed with a key that stays on the server. A file or row with a bad signature is refused before anything is opened. The key is `VIPERBALL_SAVE_SECRET` if set, otherwise a `.save_secret` file next to the database. It is kept out of the database because the database is exported to the hub. A file only opens on the server that made it unless both servers share the same `VIPERBALL_SAVE_SECRET`.

**History bloat.** Live saves and the per sim stats autosave no longer copy themselves into save history on every write.

**Live coach records.** Career records on the dynasty page, the team page staff table and the coach page now add the season in progress until that season is folded into the dynasty. The stored career totals are unchanged, so nothing is counted twice.

**Offline page.** It now retries on its own and reopens the page that was asked for as soon as the site answers. The service worker cache version moved to v2 so phones pick up the new page.

## Checks run

Focused scripts against the real engine, not the full test suite:

- A week sim returned the page in 0.03 s, showed the running notice with the buttons hidden, ignored a second tap, and finished in 42 s with 90 games.
- After clearing all sessions from memory, the season reopened in 1.8 s with all 90 results and full play by play, and its game page loaded.
- The home page, College page and Saves page listed it; the duplicate archive was hidden.
- A save file downloaded, opened as a new season with the same 90 games, simmed another week on its own (177 games), and left the original at 90. With trimmed play by play the file after one week is 2.5 MB.
- With one human team, its game kept full play by play and the other 89 were trimmed. With the toggle on, all 89 games in week two kept it.
- A save file with a forged signature was refused with a plain message.
- A dynasty coach went from 0-0 to 1-0 after one week. The dynasty reopened after clearing memory.
- `tests/test_stats_pwa.py`, `tests/test_root_opens_stats.py` and `tests/test_nicegui_frozen.py` pass.

## Open risks

- **Disk.** Trimmed games still store about 216 KB each, mostly player box lines, so a full season is about 270 MB of box scores (more with the toggle on). `fly.toml` creates the volume at 1 GB. Check it with `fly volumes list --app viperball` and grow it with `fly volumes extend <id> --size 10 --app viperball` if several seasons will be kept.
- **Memory.** A full season now holds about 1.5 GB on the 4 GB machine. Two finished seasons open at once is still close to the limit.
- **Lost detail for simmed games.** The analytics portal play views and the plays export only have the short play log fields for trimmed games. Turn the toggle on for a season where that detail matters.
- **Engine changes.** A save made before a deploy that renames or removes an engine class can fail to open. It fails with a plain message and nothing is half loaded.
- **Reopen time.** A finished season reads its box scores back when it reopens, a few seconds for a trimmed season.
- The first save after this deploy happens on the next sim. Seasons that were only in memory before the deploy are gone.

## Follow up: tests

The PR's interface check failed because `tests/test_ui_unslop.py` opened the first game of the week and expected play by play rows, and that game was a simmed game that no longer keeps them. The test now opens a game the human team played. `tests/test_field_width.py` checks detailed width data on a season with no human team, so its season now turns on Keep play by play for every game. `tests/test_ui_unslop.py`, `tests/test_data_export.py`, the field width site test and `tests/test_custom_playbooks.py` pass.
