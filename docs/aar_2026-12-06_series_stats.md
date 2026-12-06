# After action record: series stats replace WPA

Date: 2026-12-06

## What the owner asked for

The owner said WPA was still broken, that negative WPA made no sense to him, and that it might be time to work out Viperball's own stats instead of retrofitting old ones. After the investigation he said win probability means nothing to him and chose stats built from the sport's own rules.

## What was found

WPA had no win probability in it. For every play the game read an expected points value from a hand made table (field position and down only; no score, clock or Delta situation), took the change, gave 60% to the last player in the play and split the rest, and charged defenders against the game's average play. Its own scope note already listed what it left out. Over 40 simulated games: a made kick averaged −0.10, a touchdown +2.70, a kneel to close out a win −1.35, a lateral interception −0.02 and a kick pass interception −2.43. About half of Zerobacks and Wingbacks finished games negative, and 64% of Rovers. Three of 80 winners had negative team WPA.

## What changed

**Series stats** (`engine/native_stats.py`). Counted from the play by play, never estimated, never split:

- Team, per game: series (sets of six downs) and series converted (gained the 20 yards or scored), conversion rate, downs per conversion, what the offense did on 6th down (went for it and made it, snap kicked and made it, place kicked and made it, punted), snap kick points per try, yards per lateral chain and the share of chains that lost the ball, and field flip per punt.
- Player, per game: conversions (the touch that gained the 20 yards or scored and ended the set, for the player with the ball) and stops (the play that ended the other team's set with the ball changing hands: the tackle on a turnover on downs, or a takeaway, for the defender who made it). Credits are totalled by name, since a player's tag can change during a game. Player conversions always add up to the team's converted series.

Series are split carefully: a set starts on 1st down and runs to the next 1st down or until the other team snaps, and a penalty that leaves the offense on 1st down does not start a new set.

Across 40 simulated games: about 22 series a team a game, 46% converted, converted on the 3rd down on average; 6th down was punted 41% of the time, went for it 32% (24% of those made it), place kicked 15% and snap kicked 8%; snap kicks returned 2.2 points a try, lateral chains 2.3 yards with 27% losing the ball, and punts flipped the field 44 yards.

**WPA is gone from every page.** Game box scores (college, pro, women's league, international) show CNV in the offense table and STP in the defense table, and a new SERIES section in the team box (series converted, downs per conversion, 6th down, snap kick points, lateral chains, field flip). Player pages show conversions and stops in the game log, sparklines and a Series table. The team roster, players leaderboard (the Impact category), analytics, compare and analytics portal use conversions and stops. Team pages show the season's series converted and downs per conversion. The game analysis text shows series converted in place of WPA.

**Awards and other uses.** Award blurbs list conversions and stops. The award tiebreaker (within 5%) is series plays, conversions plus stops. Player of the week scoring uses conversions and stops where it used WPA. The World Cup MVP is the most series plays. On the Finances pages, production against pay is series plays and pay per series play.

The engine still computes the old WPA numbers so older saves and their code paths keep working, but nothing shows them.

**README.** A new Series Stats section defines every stat and records WPA's retirement.

## Checks

`tests/test_series_stats.py` checks series splitting (including a 1st down penalty), conversions, stops, 6th down choices, snap kick points and field flip on a hand built play by play; that real games count series and that player conversions add up to team conversions; and that a played game, the players leaderboard, a team page and the analytics page show the new stats and no WPA. The analytics, digest, box score, NIL, season data, game day, accessibility, unslop and frozen NiceGUI tests were run. The full suite was not run.
