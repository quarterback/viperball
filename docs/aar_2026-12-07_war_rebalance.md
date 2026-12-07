# After action record: WAR rebalance

Date: 2026-12-07

## What was asked

Ron asked whether WAR had been killed or whether that was WPA, and then asked for WAR to be rebalanced. WPA was the one removed (session step 46, replaced by series stats, conversions and stops). WAR was still on the players, analytics and portal pages and in the season digest, and in the 1990 digest a Zeroback with 50 yards showed a WAR of 42.1.

## What was wrong

Measured on three simulated college seasons (160 team seasons, 960 games, 12 games a team):

| Problem | Effect |
|---|---|
| 6 points per win | Every WAR was about seven times too big. The league's own scoring says a win costs about 44 points of season margin. |
| Log volume factor on top of counting every touch | A 400 touch player got about double credit, so high usage players ran away. |
| Passing yards to the passer in full and receiving yards to the receiver in full | Every completion counted twice. |
| Fixed replacement levels from an older game | Passing replacement was 5.0 yards a kick pass against a league average of 7.54 now. |
| No turnovers | Interceptions and fumbles cost nothing. Passers' thrown interceptions were not even added up in the season totals. |

The players on an average team added up to 36 WAR in a 12 game season, which is three times the games played.

## What changed

`engine/viperball_metrics.py`:
- Points per win is 4 times points per team game divided by 2.7. Across the 160 team seasons, win percentage rises 0.0225 for each point of margin a game, which is that formula at 30 points a game. The best Pythagorean fit to the same seasons is 2.95; the rankings' 2.37 was left alone.
- Points per yard is the league's points over its yards from scrimmage (0.093; a game by game fit gives 0.096).
- Each completed kick pass is split, half to the passer and half to the receiver.
- A replacement gets 80 percent of the league average at the position, and a replacement passer 80 percent of the league's yards per kick pass.
- Turnovers beyond the league rate cost two average drives (2 x 2.9 points). Thrown interceptions go to the passer in full; fumbles count at the league's lost rate (0.53). An older line with no interception count is neither credited nor charged for them.
- No volume factor. WAR grows in a straight line with touches.
- `war_league_context` measures these values from the season on the page; a single game or an old export uses the sample's values.

`stats_site/router.py` adds up passers' thrown interceptions, collects each team's points, yards and lost fumbles, and passes the league values to WAR. The analytics glossary, the portal description, the digest note and ANALYTICS.md describe the new method.

## Results on the same 960 games

| Position | Best, old | Best, new | Top 10 average, old | Top 10 average, new |
|---|---|---|---|---|
| Zeroback | 45.2 | 3.59 | 33.3 | 2.64 |
| Slotback | 25.8 | 1.74 | 13.6 | 1.02 |
| Wingback | 20.7 | 1.46 | 15.3 | 1.12 |
| Halfback | 20.7 | 1.33 | 14.4 | 1.00 |
| Viper | 20.2 | 1.35 | 11.9 | 0.88 |
| Split End | 16.5 | 1.00 | 14.0 | 0.67 |
| Upback | 16.2 | 0.77 | 10.4 | 0.52 |

An average team's players add up to 1.6 WAR. A team's total WAR correlates 0.60 with its wins, at 0.92 wins per WAR, so the scale holds.

The best Zeroback is still worth about twice the best runner. Her value comes in three roughly equal parts: running against a position whose average is only 2.0 yards a touch, her half of the passing, and throwing fewer interceptions than the league rate on 250 to 300 throws. One player holds all of a team's passing while carries spread over five or six backs, so the top of the position stands higher, as quarterbacks do in football.

## Not covered

WAR still sees only the ball. Blocking, coverage and tackling are outside it, so linemen, Concierges, Keepers, Rovers and Wide Monitors sit near zero. Seasons already played show the new WAR when the page is next built, since it is worked out from the box scores.

## Tests

New `tests/test_war_rebalance.py` (7 tests). `tests/test_season_data_fixes.py` takes the new scale. `test_event_attribution_and_boundaries` in `tests/test_advanced_analytics.py` fails on main before this change too.
