# AAR: one play sentence builder and a compact tape for every game

## What was asked

1. The finished game page and the live replay wrote each play differently. A field goal read "makes a 52 yard field goal" on one and "puts the 52 yard field goal through" on the other. Make one builder that both pages and the player page use.
2. Only games a human team played kept their full play by play, so only those could be watched on the field. Give every game a compact tape so any game can be watched, without undoing the memory and save size savings from `aar_2026-11-28_saves_and_sim_jobs.md`.

## What changed

**One builder** (`stats_site/play_text.py`). `lines(plays, names, abbr)` returns, for each play: clock, quarter, side, field position, down and distance, situation, short spot, headline, the sentence, detail chips, scores and the score change, field view kind, feed tone, result, yards and the players. `one(play, names)` reads a single play on its own for the player page. `plays_of(fr)` returns the full play by play when the game kept it, otherwise the plays from the compact tape.

- `game_tape.py` keeps the recap, key plays, drives, leaders, line score and the field tape's lineups and ball paths. Its play wording, chips and name helpers are gone.
- `game_day.py` keeps finding games, the preview and the halftime numbers. Its own sentence, headline, chip and name code is gone. `live_payload` maps the shared lines onto the same JSON shape `live.js` already reads, so no JavaScript changed.
- The player page's play list reads from the same builder and now covers every game, not only games that kept full play by play. A player is matched by her name on the play (ball carrier, kicker, receiver, defender or flag), not by searching the engine string. "See the play" opens that play on the Field tab.

Wording picked per play type, following `docs/writing-guide.md`:

- Field goals and snap kicks: "puts the 52 yard field goal through". Misses: "misses the 34 yard snap kick, but Indiana keeps the ball", with the live ball, return, pindown and return touchdown cases.
- Runs: the play's own verb (takes the dive, sweeps, takes the pitch, runs power, takes the jet sweep). Trick plays name the second player ("runs a flea flicker through WB54 O'Brien").
- Kick passes: "chips a quick kick to", "kicks to space for", "sends it deep for", "kicks a lateral to".
- Lateral chains: "starts a lateral chain that goes through four hands for six yards".
- Interceptions name the player who picked it off from the engine's own record, then the return. Pick sixes say how far.
- Flags: "Flag on Alabama, holding by OL45 Sanchez, 10 yards." A flag that wipes out a play reads "Called back".
- Turnovers on downs say who takes over. Fumbles say who recovers.
- Every headline exists on both pages now (the live feed used to leave most plays without one).
- Names: full name the first time a player appears in a game, then position tag and surname. Numbers: one through nine in words, 10 and up as numerals. Engine codes (HEAVY, a bare ZB13, TOUCHDOWN) stay out of the sentence; formation, reads, sides, timeouts and challenges are chips.

**Compact tape** (`engine/play_log.py`). Every finished game now stores `fr["tape"]`: for each play the quarter, clock, down, distance, field position, possession, play type and family, result, yards, scores, the engine line, players, defenders, penalty, formation, kick type, laterals, width spot, option read and both lineups. It is stored as columns, with player labels and lineups kept once in a table, then zlib and base64. `tape_plays` turns it back into play dicts with the same keys as the full play by play, so the builder reads both the same way. `keep(season, game, result)` replaces the old one liner in `engine/season.py`; trimmed games and full games both carry a tape.

Measured on a 16 team league with one human team, 20 real games:

| | Per game |
|---|---|
| Tape, compressed | about 8.6 KB (largest 10.8 KB) |
| Tape as stored (base64 string), and in memory | about 11.5 KB |
| Box score row (JSON) | 224 KB without, 236 KB with, about 5% more |
| Downloaded save file | about 10.3 KB more |

For a full college season of about 1,300 games that is about 15 MB of memory and disk, against about 270 MB of trimmed box scores.

**Pages.**

- The game page shows the Field tab for any game with full play by play or a tape.
- The live replay opens for any finished game. Only a game with neither (an older save) still goes to the game page.
- The week page offers "Watch it on the field" for every game, in the "Your game" panel and for every other result.
- The game page no longer says no play by play was kept. A game from an older save says it has no plays to show on the field.
- "Keep play by play for every game" stays. Its copy on the new season form, the season page and the dynasty season form now says what it adds: the full play by play table. Saves still get much larger with it.

## What still reads the full play by play

The tape covers the play text and both field views. These still need the full log, which is why the setting stays:

- The Play by play table on the game page (engine line, expected points per play, drive plan notes).
- The analytics portal's play views and the plays export (`stats_site/analytics_portal.py`, `stats_site/data_export.py`).
- The play calls page, width report and custom playbook report on the game page.

Coach learning (`engine/coach_learning.py`) and team identity (`engine/fingerprint.py`) read the short play log, which is unchanged.

## Older seasons and saves

A game stored before this change has no tape. `plays_of` returns nothing for it, the game page leaves out the Field tab and says why, and the live route sends it to the game page. Seasons and saves load as before. A tape that cannot be read is treated the same way.

## Checks

- `tests/test_play_text.py` (new): for a run, kick pass, lateral chain, field goal, snap kick, punt, penalty, interception, pick six, fumble and turnover on downs, the game page and the live replay give the same headline, sentence and chips, and the player page gives the same headline. The tape gives exactly the same game page and live replay as the full log. Sentences carry no codes, arrows or dashes, and spell out one through nine. The tape stays under 12 KB. A result without a tape falls back cleanly.
- `tests/test_game_day_pages.py`: a game no human team played now opens the live replay and the Field tab; a game with its tape removed still goes to the game page.
- In the dev server (16 teams, Indiana human), Playwright drove the Field tab and the live replay of Northwestern at Michigan (no human team): next, play drive, jump to score, next play, next score, halftime, resume, play, final. No console errors.
- Full suite: see the PR.

## Left open

- The full play by play table could also be drawn from the tape for simmed games, minus expected points. Not done; the setting still covers it.
- Lineups in the tape are what the field view draws. Substitution detail beyond that is not kept.
