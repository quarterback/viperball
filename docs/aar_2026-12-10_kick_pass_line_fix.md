# AAR: kick pass lines for players who never throw, December 10, 2026

## What happened

In week 15 of the live season, Pick 'em posted a 74.5 kick pass yards line on two players with no passing of their own: Sandra Mugisha of Oswego State, who mostly kicks and had thrown 0 yards in 11 games, and Mikaylah Solo of Green Bay, who had played once. Mugisha threw 0 again. Solo started and threw 156.

## Cause

The book estimates a player by blending her own games with her position's average (`Book.player_mean`, three games of prior). For kick pass yards the Zeroback average is set by starting passers. The book counts only games with offensive or defensive snaps, so a kicker or a rarely used backup has few games of her own, and the prior carries her to a starter's number. Pick 'em (`dq_games.pickem_lines`) and the sportsbook's kick pass prop (`Book.player_props`) each took the team's top player by that mean, so when the real passer was out or unknown, a non-passer got the line.

## Fix

* `Book.throws(pid)`: at least two games on record and 25 kick pass yards a game of her own (`PASSER_MIN_GAMES`, `PASSER_MIN_KPY`).
* Pick 'em and the sportsbook post a kick pass line only for a player who throws. A team with no such player gets none that week.
* Lines already posted for a week keep their numbers; the fix applies from the next posting.
* README, Pick 'em: the rule is recorded.

## Checks

* `tests/test_biscuit.py::test_no_kick_pass_line_for_a_player_who_has_never_thrown`: a never throws player whose prior mean is above the line threshold is refused, a starter is accepted.
* Biscuit and MCP tests pass.

## Not changed

Yards lines use the same blend. A backup with few touches could in principle get an inflated yards line too; it needs 20 yards of mean and is ranked against her own team's runners, so it has not shown up. Worth watching.

## Follow up, December 11: yards and tackles, and postseason names

* Yards and tackles lines now follow the same rule as kick pass yards: only a regular in the stat gets a line (two games, and 20 all purpose yards or 2 tackles a game of her own), in Pick 'em and in the sportsbook's player props.
* Tried and backed out: blending a regular toward other regulars instead of her whole position. A local season's backtest showed it puts lines at the true average (kick pass yards off by 0.1, tackles by 0.02, where the old way set lines 6 to 7 yards and 0.6 tackles low), but these stats are lopsided, so a line at the average goes over only 35 to 42 percent of the time. That swaps Higher's edge for Lower's. The right fix sets each line at the point she clears half the time; it needs a backtest on line players only, stopped for time. Known: the live season's Higher picks on regulars clear 54 to 63 percent.
* Postseason names: the board, its heading, the top bar and a game's page name each bowl or playoff round, and get_betting_board and get_game_slate return it as `postseason`.
* Ron noted the playoff is simulated in one shot by the game, so Biscuit can't take bets round by round without holding results back from the app. Left as is.
