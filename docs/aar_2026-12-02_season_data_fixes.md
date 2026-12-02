# AAR: Fixes found in an 11 a side season's data

Date: 2026-12-02

## What was asked

The owner shared the exports and award tables from the last 11 a side season (players, scoring and expected points CSVs, awards, Delta, EPA and efficiency tables) and noted some of the data was broken. Each suspect number was traced to the code.

## Findings

| What looked wrong | Cause | Status |
|---|---|---|
| Expected points only for Alabama State and its 12 opponents | Computer vs computer games dropped each play's analytics state when trimmed | Fixed earlier today (season digest work): trimmed logs keep it |
| Lateral touchdown points 0 for every team but Alabama State | The ledger tells a lateral touchdown by the play's lateral count, which trimmed logs dropped, so they were filed as rushing touchdowns | Fixed: trimmed logs keep `laterals` |
| Return touchdown points 0 everywhere | Not a defect: since the discount rule every return touchdown scores 6 and is counted as a discount | The obsolete "Ret TD pts" column is removed from the Analytics scoring view |
| Zeroback WAR median -7.4, best 3.3, while a Zeroback won the Persephone | Every kick pass counted as a touch with no yards, so WAR treated passers as very poor ball carriers. Predates #445 | Fixed: thrown kick passes are left out of carrying touches; passing value is yards per kick pass against a 5.0 replacement (league 6.3, 25th percentile 5.1) |
| Bellona Award (Defensive Player of the Year) to an offensive lineman rated 21 with 7 tackles | Offensive and defensive linemen shared one group, eligible for defensive awards, scored with blocks per offensive snap (a few snaps made a huge rate) | Fixed: offensive linemen are their own group, scored on blocks and pancakes per game and not eligible for defensive awards; defensive linemen are scored on tackles, sacks, TFL, hurries and run stuffs |
| Best Kicker stat line showed kick passes | The line followed the winner's position (Zeroback), not the award | Fixed: the Best Kicker line shows kicks made and tried |
| Diamond Gloves showed only games and WPA | The awards page's badges had no Keeper, kicker, blocking, interception, mark or new role fields | Fixed: one badge macro covers every award group |
| `&Delta;` printed literally in the college team stats headers | The sortable header helper escapes its label | Fixed: the header uses the Δ character |

Keepers' WPA ran negative (median about -15) because coverage completions counted against them, and the Best Lateral Specialist was judged on rushing production. The owner decided both (see the follow up below).

## Checked

New `tests/test_season_data_fixes.py` (7 tests). A 16 team, 6 game season's individual awards: Defensive Player of the Year a defensive lineman (70 tackles, 16 sacks), Best Kicker "25/44 kicks", Diamond Gloves with tackles, coverage snaps, KPR and ERA. Seasons already played keep their stored awards; the fixes show in new seasons, and the WAR, lateral and analytics fixes in any game played after the change.

## Follow up: Keeper WPA and the Best Lateral Specialist

- **Keepers carry no WPA**, the owner's choice, on the model of pitcher FIP. In the WPA attribution a Keeper is neither charged as a defender nor credited as a ball carrier or assist (`NO_WPA_POSITIONS` in `engine/game_engine.py`); a play's defensive share is split among the other credited defenders. The Keeper award slot and Diamond Gloves now rest on KPR and ERA alone (half each), so negative WPA no longer drags them. Keepers still count plays involved.
- **The Best Lateral Specialist award is retired.** Its scorer is removed; seasons already played keep it in their stored honours.
- ANALYTICS.md describes the Keeper rule and the WAR change. Tests: three more in `tests/test_season_data_fixes.py`; `tests/test_box_score_credit.py` passes.
- **Wide Monitors carry no WPA either**, at the owner's request: the other deep cover player follows the same rule. Her award slot already scores tackles, interceptions and marks, so nothing else changes.
- **Keeper ERA is now PAC, points allowed in coverage** (per 9 coverage snaps, lower is better), at the owner's request: ERA is a baseball name for a different thing. Renamed in the award stat lines, Diamond Gloves, the college and pro player pages, the awards badges and ANALYTICS.md. Season stats now carry `keeper_pac`; awards stored before the change still show, read from their old `keeper_era` field. `_compute_keeper_era` stays as an alias of `_compute_keeper_pac`.
