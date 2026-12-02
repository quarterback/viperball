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

Not changed: Keepers' WPA runs negative (median about -15) because coverage completions count against them; that is the WPA model's design, not a data fault. The Best Lateral Specialist is judged on rushing production; a lateral based measure would be a design change.

## Checked

New `tests/test_season_data_fixes.py` (7 tests). A 16 team, 6 game season's individual awards: Defensive Player of the Year a defensive lineman (70 tackles, 16 sacks), Best Kicker "25/44 kicks", Diamond Gloves with tackles, coverage snaps, KPR and ERA. Seasons already played keep their stored awards; the fixes show in new seasons, and the WAR, lateral and analytics fixes in any game played after the change.
