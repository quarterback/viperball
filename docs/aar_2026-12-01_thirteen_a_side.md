# Thirteen players per side

December 1, 2026

The expansion branch starts from `9c798c42`, after the scoring and game day coaching changes merged. The rules take effect when this change merges. The field geometry is outside this change.

The existing lineup owns four additional assignments on ordinary snaps. The Concierge delivers the snap and protects the kicker. The coordinator chooses the Upback or Split End slot, and the defense keeps its Wide Monitor and Rover through personnel changes. The Wide Monitor starts 15 yards deep or at her goal line. The Rover's depth comes from the called front and opposing personnel. Injuries and fatigue use the normal depth chart, then an available crossover player whose ratings suit the assignment. Existing opening rosters get a stable expansion class. Existing career rosters can use crossover players while recruiting and offseason roster maintenance develop depth. High school title games use the full engine. Its regular season model projects production for the new positions.

The matched comparison ran Alabama against Auburn, Ohio State against Michigan, and Oregon against Washington, each at seeds 401 through 404. The six team schemes appear below. All four modes used the same fixtures and existing defense defaults. The heavy modes set a 90 percent preference for the named slot when both positions were available. The baseline came from an archive of the base commit. The study records the intended kick distance before the contest, including misses and excluding sacks from the completion denominator. Participation totals include punts, drop kicks and kneels newly charted by this change. Changes in the lineup and the number of charted snaps both affect participation.

## Results

| Measure | eleven | upback-heavy | split-end-heavy | adaptive |
| --- | --- | --- | --- | --- |
| Combined points per game | 77.67 | 64.71 | 70.71 | 69.75 |
| Drives per team game | 12.46 | 12.12 | 13.12 | 12.92 |
| Offensive points per drive | 2.96 | 2.52 | 2.49 | 2.52 |
| Yards per play | 4.79 | 4.36 | 4.29 | 4.25 |
| Rushing yards per carry | 4.44 | 4.11 | 3.84 | 3.97 |
| Negative yardage runs (%) | 16.39 | 16.62 | 16.37 | 17.05 |
| Zero or negative yardage runs (%) | 26.06 | 26.00 | 25.45 | 26.62 |
| Pressure including sacks (%) | 28.55 | 26.77 | 27.11 | 26.15 |
| Sacks per called kick pass (%) | 11.70 | 9.69 | 10.53 | 9.74 |
| Runs of 20+ yards per team game | 1.83 | 1.54 | 1.38 | 1.29 |
| Completions of 20+ yards per team game | 3.58 | 2.83 | 3.42 | 2.79 |
| Lateral chains per 100 plays | 4.42 | 4.66 | 4.41 | 4.79 |
| Lateral yards per chain | 2.76 | 2.18 | 2.54 | 2.37 |
| Recorded lateral transfers per 100 plays | 15.55 | 16.66 | 14.89 | 15.36 |
| Lateral plays without a turnover (%) | 60.47 | 59.78 | 61.80 | 59.38 |
| Kick pass INTs per team game | 0.79 | 0.79 | 0.96 | 0.92 |
| Lateral INTs per team game | 1.58 | 2.29 | 2.00 | 2.25 |
| Discounts per team game | 0.12 | 0.00 | 0.12 | 0.12 |
| Marks per team game | 0.42 | 0.71 | 0.62 | 0.42 |
| Free kicks made per team game | 0.08 | 0.21 | 0.21 | 0.17 |
| Participation snaps per team game | 1631.67 | 2028.00 | 2034.50 | 2032.33 |
| Mean final energy of players who took a snap | 84.26 | 85.11 | 85.95 | 85.37 |
| Fatigue shift exits per team game | 48.71 | 55.21 | 53.25 | 52.88 |
| New position shift exits per team game | 0.00 | 1.33 | 1.50 | 1.21 |
| Upback share of charted offensive snaps (%) | — | 88.34 | 12.36 | 52.79 |
| Completion from 2–8 yards | 244/370 | 240/347 | 253/371 | 245/344 |
| Completion from 9–15 yards | 96/138 | 96/143 | 91/137 | 82/137 |
| Completion from 16+ yards | 20/58 | 35/60 | 30/53 | 23/47 |

## Schemes

Each cell gives points per team game and, for the expansion engine, the share of charted offensive snaps with an Upback. Each scheme ran with one team and one opponent.

| Scheme | eleven | upback-heavy | split-end-heavy | adaptive |
| --- | --- | --- | --- | --- |
| balanced | 45.12 | 33.00 / 88.71% | 48.25 / 10.34% | 43.12 / 43.98% |
| boot_raid | 29.25 | 19.38 / 87.05% | 22.00 / 10.60% | 21.62 / 20.09% |
| chain_gang | 43.75 | 44.50 / 87.94% | 38.00 / 14.76% | 34.88 / 43.33% |
| ground_control | 34.50 | 32.62 / 89.02% | 27.38 / 14.33% | 33.12 / 78.61% |
| quick_strike | 36.25 | 24.88 / 89.51% | 31.38 / 10.62% | 32.62 / 20.08% |
| stampede | 44.12 | 39.75 / 87.53% | 45.12 / 12.95% | 43.88 / 82.84% |

## Positional production

Totals across 24 team games in each mode. The main comparison used existing defense defaults. The targeted pressure test also verifies that the Rover can rush on a called blitz while the Wide Monitor stays in coverage.

| Mode | Position | Off snaps | Def snaps | Rush yd | Rec yd | Laterals | Blocks | Tackles | Sacks | Hurries | INT | Marks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| upback-heavy | Concierge | 1872 | 0 | 0 | 0 | 0 | 193 | 0 | 0 | 0 | 0 | 0 |
| upback-heavy | Wide Monitor | 0 | 1872 | 0 | 0 | 0 | 0 | 56 | 0 | 0 | 9 | 2 |
| upback-heavy | Rover | 0 | 1872 | 0 | 0 | 0 | 0 | 185 | 0 | 0 | 4 | 1 |
| upback-heavy | Upback | 1654 | 0 | 328 | 326 | 14 | 159 | 0 | 0 | 0 | 0 | 0 |
| upback-heavy | Split End | 218 | 0 | 120 | 21 | 6 | 0 | 0 | 0 | 0 | 0 | 0 |
| split-end-heavy | Concierge | 1878 | 0 | 0 | 0 | 0 | 188 | 0 | 0 | 0 | 0 | 0 |
| split-end-heavy | Wide Monitor | 0 | 1878 | 0 | 0 | 0 | 0 | 62 | 0 | 0 | 6 | 0 |
| split-end-heavy | Rover | 0 | 1878 | 0 | 0 | 0 | 0 | 136 | 0 | 0 | 4 | 0 |
| split-end-heavy | Upback | 235 | 0 | 40 | 0 | 1 | 17 | 0 | 0 | 0 | 0 | 0 |
| split-end-heavy | Split End | 1643 | 0 | 405 | 589 | 18 | 0 | 0 | 0 | 0 | 0 | 0 |
| adaptive | Concierge | 1876 | 0 | 0 | 0 | 0 | 198 | 0 | 0 | 0 | 0 | 0 |
| adaptive | Wide Monitor | 0 | 1876 | 0 | 0 | 0 | 0 | 67 | 0 | 0 | 2 | 0 |
| adaptive | Rover | 0 | 1876 | 0 | 0 | 0 | 0 | 166 | 0 | 0 | 7 | 0 |
| adaptive | Upback | 990 | 0 | 154 | 211 | 8 | 110 | 0 | 0 | 0 | 0 | 0 |
| adaptive | Split End | 886 | 0 | 268 | 254 | 6 | 0 | 0 | 0 | 0 | 0 | 0 |

## What moved

Adaptive personnel used an Upback most often in Stampede and Ground Control, and least in Quick Strike and Boot Raid. All three expansion modes had fewer sacks per called kick pass and fewer explosive runs in these games. Short completion rates held up. The deep sample was small, with 47 to 60 throws per mode, and more completed in all three expansion modes than in the baseline. Lateral turnovers rose. The study is a mechanics check across 12 games per mode. Season and dynasty play can establish how well those differences hold up.

## Reproduce

Run `scripts/benchmark_thirteen.py capture MODE OUTPUT` with `PYTHONPATH=.` and `PYTHONHASHSEED=0` from the checkout for the selected mode. Use `eleven` from the base commit and run the script by absolute path from the current branch. Use `upback-heavy`, `split-end-heavy`, and `adaptive` from this branch. Pass the four output files to `scripts/benchmark_thirteen.py report`.
