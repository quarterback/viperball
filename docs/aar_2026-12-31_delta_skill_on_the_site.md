# Dec. 31, 2026: Delta skill estimates on the site

## Why

Raw power play and penalty kill numbers for one team in one season are mostly noise. The [Delta skill baseline](../reports/delta_skill/README.md) gives the K drives for each unit, so the site can show an estimate that is pulled toward the league by n / (n + K).

## What was done

1. Added [stats_site/delta_skill.py](../stats_site/delta_skill.py). It reads K and the rating slopes from the baseline file, with a fallback copy in the module. For each season it builds what each start spot usually scores from that season's drives, credits every Delta drive to the offense's unit and the defense's unit, subtracts the league figure for the unit and applies n / (n + K). Defense values are flipped so positive is good. It uses each drive's reconciled offensive points.
2. Added PP OFF EST, PP DEF EST, PK OFF EST and PK DEF EST to the college and pro team stats Delta system tabs. The college columns sort.
3. Added Rating predicts, Season and Drives columns to the college team page's Delta units card. Rating predicts is the benchmark slope times the coordinator's edge, against an even coordinator rated 70.
4. Added Season est and Unit drives to the analytics portal's Delta view and the glossary. The estimate uses every completed game in the season whatever the filters. build_report now takes any iterable of games.
5. Added an On the site section to the baseline readout.

## Checks

Smoke checks only. A six team season with three simmed weeks rendered the team stats Delta tab with the new columns, sorted by PK DEF EST, the team page card and the portal Delta view. A two week NVL season rendered the pro Delta tab with the new columns. Estimates round to two places with no minus zero. No tests were run.

## What did not change

The engine, the digest and the rules are unchanged. The NiceGUI app was not touched.
