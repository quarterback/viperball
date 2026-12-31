# Dec. 31, 2026: Delta skill baseline

## Why

The season digest's Delta table could not tell a good power play from an average one. Every save is different and seasons are simmed one at a time, so the baseline had to come from a benchmark run here, with a way to estimate one team from one season.

## What was done

1. Wrote [scripts/benchmark_delta_skill.py](../scripts/benchmark_delta_skill.py). It plays random matchups of the shipped teams with freshly generated coaching staffs and writes one line per drive with the start spot, Delta cost, points, margin and both coordinators' power play and penalty kill ratings.
2. Ran it twice with seeds 101 and 202 for 5,000 games and 102,993 drives.
3. Wrote [scripts/analyze_delta_skill.py](../scripts/analyze_delta_skill.py). It builds expected points by start spot, measures each unit's points above the spot against the coordinator's edge, and works out the noise per drive, the K drives for each unit and the season value of each rating.
4. Wrote the numbers to [reports/delta_skill/baseline.json](../reports/delta_skill/baseline.json) and the readout to [reports/delta_skill/README.md](../reports/delta_skill/README.md).
5. Pointed to the study from [ANALYTICS.md](../ANALYTICS.md).

## Findings

The best power play coordinator against the worst is worth about 33 points a season and the best penalty kill coordinator about 44. One 12 game season carries 12% skill for the power play units and 19% for the penalty kill units. K runs from 164 drives for penalty kill defense to 725 for penalty kill offense. The power play rating has no effect on neutral drives.

## What did not change

The engine, the digest, the stats site and the rules are unchanged. No tests were run.
