# Player stats by category

December 29, 2026

## What changed

The old player table ranked a Zeroback by kick passing but displayed her yards with the ball. It also gave players at different positions a common score that hid the plays they made.

The college stats site, digest, exports, game reports and MCP now show production by category. We retired WAR, its offensive, defensive and blocking components, yards above replacement, Zeroback rating and Viper rating. The game still tracks player skills, team efficiency, awards and fantasy points as before.

A kick passer gets a line with completions, attempts, yards, touchdowns and passes intercepted. Her receiver gets a separate line. All purpose yards count rushing, receiving and returns. Series plays show conversions and stops. Defensive tables include lateral interceptions, and the kick passing table now reads the passer's interception count.

The season digest lists up to five players per category. The analytics table accepts a minimum number of games, so defenders and blockers can appear without an offensive touch. Player compare shows each stat against others at the same position. The [analytics guide](../ANALYTICS.md#comparing-players) explains the rate requirements. Estimated yards saved and block yards still use the league average per snap at each position.

## Checks

We compared a simulated week's leaders across the site, export and MCP. A separate test uses Summer Hart's 302 kick pass yards and Elsa Kerr's four sacks to check that both performances appear in the digest. Other tests cover two way play, rates across weeks, defensive credit, awards and the scoring ledger.

An analytics test and the scoring reference still treated a blocked kick return as a nine point touchdown. Both now follow the six point discount rule. The recovery bell adds half a point. The simulation rules did not change.

58 focused tests passed. Four more tests passed with a 12 team league for the season digest, data exports and MCP fantasy workflow. We also generated a game report for NYU and Wisconsin.
