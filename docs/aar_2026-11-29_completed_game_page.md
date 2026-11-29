# After action record: the completed game page

Date: 2026-11-29

## What was asked

Port the design canvas pages "Final and recap" and "Tape: watch any play" into the stats site game page (`college/game.html`), using only what the engine records.

## What was done

- `stats_site/game_tape.py` (new) builds the page parts from the finished game: line score by quarter, a recap headline and standfirst (from the score, yards, turnovers, return touchdowns and leaders), leaders, a short team stats table, the officials paragraph (crew, flags, fouls let go, challenges), the plays that decided it, and one entry per play for the field tape.
- Each play's engine string is split into clock, situation, headline, the play in plain words, detail chips and the score change. The sentence is built from recorded fields (play type, result, yards, players, defenders, penalty). Codes such as HEAVY, ZB and SB go in the chips, never in the sentence. A player gets a full name the first time they appear, then jersey tag and surname. The recap cards use full names.
- `college/game.html` now opens with the design's hero (score as the title, recap headline, standfirst, line score, Watch it on the field, Full box score) and tabs: Recap, Field, Box score, Play by play, Charts. Every older section is still on the page, moved under a tab. Headings are in sentence case.
- `_game_tape.html` (new) draws the field and the Every possession chart.
- `stats_site/static/tape.js` (new) runs the tabs, the copy button and the tape: field with both lineups, play card, Previous, Play drive, Next, speed, Jump to the next, This drive and Every possession.
- `router.py`: both callers of `college/game.html` pass `tape` from a new `_game_tape_parts` helper.

## Left out, and why

- Team sprites on the field: no team art exists. Players are drawn as numbered dots.
- Exact player spots and kick air distance: the engine does not record them. Spots use the design's fixed formation around the recorded line of scrimmage and hash, so the field is a sketch.
- Team colors: the data has color names only, not values.
- The field view needs full play by play, so games that keep the short play log show the recap and box score only.

## Checks

`tests/test_ui_unslop.py`, `test_root_opens_stats.py`, `test_nicegui_frozen.py`, `test_field_width.py`, `test_custom_playbooks.py` and `test_discipline_boxscore.py` pass. Clicked through the Field tab in Playwright at 1440 and 390 wide with no console errors and no sideways scroll.
