# After action record: game day preview and live replay

Date: 2026-11-29

## What was asked

Port the Preview, Live and Halftime designs into the stats site for the human coach's next game, using only what the engine really records.

## What was done

- `stats_site/game_day.py` (new): finds games by week and index the same way the game page does, finds the human coach's next game, and splits each stored play into clock, situation, headline, a plain sentence with names, and detail chips. Formation codes, jersey tags and system tags go in the chips, never in the sentence.
- `stats_site/router.py`: `_next_human_game(season)`, the preview page (`/college/{sid}/preview/{week}/{game_idx}`, GET and POST) and the live page (`/college/{sid}/live/{week}/{game_idx}`).
- The preview choices start the same background sim job the season page starts (`api/sim_jobs.py`). The page follows the job, plays earlier weeks first when the game is later in the season, then sends the coach to the live replay, to halftime, or to the finished game page.
- `college/preview.html`, `college/live.html`, `stats_site/static/live.js` (new): the replay runs in the browser from JSON the route embeds. Next play, play and pause with three paces, skip to the next score, halftime or the final, a field strip with the line of scrimmage, line to gain and the drive so far, and half stats counted from the plays.
- `tests/test_game_day_pages.py` (new).

## What was left out and why

- Calling plays and halftime adjustments: the engine simulates a whole week at once and cannot pause a game or take calls. No controls are shown for them.
- Coin toss, weather and officials on the preview: these are set at kickoff, so the page says so instead of guessing.
- Team sprites in the scoreboard: there are no team images, so team abbreviations stand in.

## Checks

The new test file plus the UI, root and frozen app tests pass. Both pages were checked in a browser at 1440 and 390 wide with no console errors, and all three choices were driven end to end.
