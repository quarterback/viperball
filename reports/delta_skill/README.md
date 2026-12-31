# Delta skill baseline

This study measures how much a special teams coordinator's power play and penalty kill ratings change scoring on Delta drives. It also measures how many drives a team needs before its own power play or penalty kill numbers say more than the league average does. The numbers are in [baseline.json](baseline.json).

## How it was made

[scripts/benchmark_delta_skill.py](../../scripts/benchmark_delta_skill.py) played 5,000 games between random pairs of the shipped teams. Each game got freshly generated coaching staffs at prestige 50, so every matchup had different coordinators. That produced 102,993 drives. [scripts/analyze_delta_skill.py](../../scripts/analyze_delta_skill.py) read them and wrote the baseline.

Each drive's points were compared with the league average for drives that start at the same spot, in 5 yard bins. That removes the field position the Delta gives or takes away, so what is left is how well the drive went from where it started.

Ratings were turned into the edge the engine uses in [delta_schemes.py](../../engine/delta_schemes.py). A rating of 70 is even. A rating of 95 is the full plus edge, and 45 or lower is the full minus edge. "Worst to best" below means the full swing from one end to the other.

## The four units

Every team has four Delta units. Two run off the coordinator's power play rating and two run off the penalty kill rating.

| Unit | When it plays | Rating | Points per drive, worst to best | Drives in 12 games | K drives | Skill share of one season |
|---|---|---|---|---|---|---|
| Power play offense | You trail and start up the field | Power play | 0.55 | 36 | 549 | 6% |
| Power play defense | You trail and the leader starts pushed back | Power play | 0.78 | 17 | 257 | 6% |
| Penalty kill offense | You lead and start pushed back | Penalty kill | 0.46 | 17 | 725 | 2% |
| Penalty kill defense | You lead and the trailing team starts up the field | Penalty kill | 1.00 | 36 | 164 | 18% |

K is the number of drives at which a team's own reading and the league average count equally. The skill share is n / (n + K) for a 12 game season.

## What the ratings are worth over a season

| Rating | Points, worst to best coordinator | Points per standard deviation of coordinators | Skill share of one season, both units | Seasons of drives to reach half |
|---|---|---|---|---|
| Power play | 33 | 9 | 12% | 7.6 |
| Penalty kill | 44 | 12 | 19% | 4.1 |

The ratings matter. The best coordinator against the worst is worth about three to four touchdowns a season. One season of drives still can't show it, because a single drive's points spread about 3.3 points around what its start spot predicts. Most of that is whether the drive scores at all. Team strength outside special teams barely narrows it (3.40 to 3.36 on power play drives).

## Checks

The power play rating has no effect on neutral drives (minus 0.01 per edge, standard error 0.06). The effect lives only on Delta drives, where the engine applies it.

In the fourth quarter with the margin at 9 or less, the power play offense effect holds (0.60, standard error 0.29, 2,243 drives). The penalty kill offense effect was not detectable in those 1,576 drives.

Power play drives score 0.26 below what their start spot predicts. Neutral drives score 0.14 above and penalty kill drives 0.04 below. Trailing teams are more often the weaker teams, so a raw points per drive line for power plays mostly shows who trails, not who coaches the unit.

## How to estimate one team in one season

Work in points above the start spot, one unit at a time:

estimate = league + (team minus league) × n / (n + K)

A team with 36 power play offense drives at 0.60 above its spots, in a league at 0.26 below, reads 0.86 above the league. Its estimate is 0.86 × 36 / 585, or 0.05 above the league.

The game knows each coordinator's ratings, so the rating gives a better starting point than the league average: league + slope × edge. A season's drives then move that number by the same n / (n + K) share.

## Limits

Staffs were generated at prestige 50. Their ratings averaged 68 with a standard deviation of 13.7. A save with a wider spread of coordinators has more real difference between teams, and K falls with the square of that spread. The head coach's scheme choices were not varied apart from the coordinator. Run the two scripts again after any change to the Delta schemes or restart rules.

## On the site

[stats_site/delta_skill.py](../../stats_site/delta_skill.py) applies the formula with the league average as the starting point. It builds the start spot curve and the league figure for each unit from the season's own drives and takes only K from [baseline.json](baseline.json). Defense units are flipped so a positive number is good on both sides of the ball.

The estimates show up in three places:

1. The team stats Delta system tab, college and pro, as PP OFF EST, PP DEF EST, PK OFF EST and PK DEF EST. The college columns sort.
2. The college team page's Delta units card, which shows what the coordinator's rating predicts against an even coordinator, the season estimate and the unit's drive count.
3. The analytics portal's Delta view, as Season est and Unit drives on each team's power play and penalty kill rows. These use every completed game, whatever the filters.
