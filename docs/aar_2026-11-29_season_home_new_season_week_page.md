# AAR: season home, new season form and week results page (2026 redesign)

## What was asked
Port the Season, NewSeason and Week screens of the design canvas into the stats site.

## What was done
- `college/season.html`: hero banner from the site's banner pool, title over it with the run controls, a card per team you coach (stadium sprite, record, conference place, poll rank, last result, portal count) and a dark card for the next game, the portal table, the latest week summary with a link to the week page, a directory of every season page, the coach's conference and the top 10 of the latest poll, and the play by play switch.
- `college/new.html`: team cards that add and remove (all four show without script), labelled style and playbook selects, playoff size as a segment control, the format fields, computer playbooks and play by play switches, seed and conference alignment under More settings, a sticky bar with a summary and Create season. Field names are unchanged.
- New page `college/week.html` at `/stats/college/{id}/week/{week}`: headline sentence, your game, every other game with school color chips and notes (closest game, biggest margin, road wins), and notes from box scores (most snap kicks, won with fewer touchdowns, most yards).
- `stats_site/router.py`: helpers `_week_report`, `_week_games`, `_team_colors`, `_season_standfirst`, `_season_home_teams`, `_season_home_conference` and the `college_week` route.

## Left out
Pregame weather (the engine draws it when the game is played), a written game story, and a "watch it on the field" viewer (there is no field replay page). The week page uses the weather after the game and links the box score and play calls instead.

## Checks
`tests/test_ui_unslop.py`, `tests/test_root_opens_stats.py`, `tests/test_nicegui_frozen.py`, `tests/test_custom_playbooks.py` pass. Checked by screenshot at 1440 and 390 wide.
