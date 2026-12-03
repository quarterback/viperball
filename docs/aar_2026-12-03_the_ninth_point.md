# AAR: The Ninth Point, an interactive championship film

Date: 2026-12-03

## What was asked

A cinematic experience with a beginning, middle and end, built around one important game in Viperball's fictional history. The visitor takes control at points (choose a play, examine a defensive formation, follow a player, change a coaching decision) and the story continues with the real consequences. The writing could cover the sport's origins, how it was developed and the fictional world. The owner's goal: to see the sport and its data visually.

## What was built

- **The game.** `scripts/build_story.py` plays a CVL national championship, Yale against Oregon at a neutral site, seed 23, from the stored rosters and each school's real coaching staff. As played, Oregon wins 36.5 to 35.5 on a field goal with one second left, after Yale took a snap kick to lead by two with 1:22 to go.
- **Real consequences.** At each choice the same game is replayed with that one decision forced (a play family on Yale's first third quarter snap; then Yale's last scoring decision), and the engine plays the rest of the game. The script checks every replay matches the original up to the forced snap. Four third quarter branches (power run, kick pass, lateral chain, the coordinator's real call) and two to four late options each: thirteen complete games. Yale wins 9 of them, by results such as 39.5 to 38.5 if it keeps driving instead of kicking at 1:22.
- **Decision points.** D1 shows Oregon's defense for that exact snap, every defender named with her role, the front, the box and side counts, and the Wide Monitor's and Rover's depths, then offers the play with Yale's real numbers so far. D2 follows one of three players (picked from the game's leaders by WPA and tackles). D3 is Yale's last scoring decision of a close fourth quarter: a 6th down the head coach weighed (with the game management model's own win chances per option) or an earlier down kick, where the alternative is to keep driving. A branch with no late decision uses Yale's last scoring decision of the second half.
- **The film.** `stats_site/static/story/` (index.html, story.js, story.json at 238 KB). Three.js r149 from jsdelivr: a night stadium with lights, stands and crowd, a field drawn in code with both end zones, and thirteen players a side placed from each snap's record (formation, roles, box and side counts, Wide Monitor and Rover depths, the ball's start and end across the field, carrier, receiver, tackler, laterals). Plays are staged by type: runs, kick passes in an arc, lateral chains, snap kicks and field goals at the posts, punts, penalties and kneels. Broadcast graphics: scoreboard, lower third captions in the site's play text, a win chance line with the choice points marked, sideline notes when a head coach changes objective. Web Audio, all synthesized: crowd bed, roars on big plays, whistle, kick thud, chords at turns of the story. A custom branching script (async beats), not Ink or Theatre.js, which would have added weight without changing what the visitor sees.
- **Writing.** A prologue on the fictional 1906 origin (women's colleges that kept the pre forward pass game), the real origin (the 1894 Yale question on a message board), and the rules shown on the field (six downs and twenty yards, nine, five and three points, no forward pass, thirteen a side); three acts; a final that compares the visitor's game with the one the coaches called and lists every game the engine played; a short account of how it was made. No AI tool is credited.
- **Win chance** before each snap comes from `engine.game_management.win_chance`, the head coaches' own model, using the score before the snap.
- **Site.** `/stats/story` opens the film; the main menu lists it. `tests/test_story_film.py` checks the data and the routes.

## Checked

Playwright with software WebGL at 1280 by 800 and 390 by 844, through all four first choices to the final: no console errors, no sideways scroll on the phone. Fixes made from the screenshots: labels at a constant screen size, the formation view framed above the caption, the phone panel stepping aside in the formation view, the tools moved under the scoreboard on phones, and a win chance error in the builder (it mixed the score after a play with the possession before it).

## Open

- Player positions between the snap and the whistle are staged from the record (roles, depths, endpoints), not tracked by the engine; the engine does not record full player tracking.
- Rebuilding the film after an engine change: `PYTHONHASHSEED=0 python scripts/build_story.py`. Seed 23 may stop being dramatic after engine changes; `--search` finds another.
