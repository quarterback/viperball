# After action record: landing the open pull requests, and the 1990 digest

Date: 2026-12-07

## What was asked

Ron shared the season digest from his 1990 dynasty save (344 schools, 2,103 games) and asked how its numbers would change with the open pull requests. He then asked for an analysis of the digest and for every open pull request to be landed.

## Landed

Pull requests #472 to #476 were merged in order:
- #472: saves keep box scores for the season in progress only
- #473: power play and penalty kill coaching, the Delta floor at the 10, 7th down flags as a setting, box score counts
- #474: officials limited to one game a week and one postseason game a season
- #475: a playoff team never plays a bowl
- #476: a date for every college game

Each later branch took main before merging. The only conflicts were in the README and this session record, and both sides were kept. Afterward:
- the README had one duplicated Bowls line, which was removed
- session steps 51 to 59 were put back in number order

53 tests across the landed work pass on the merged main.

## What the digest shows

- **Safeties.** 480 in 2,103 games, 0.23 a game. In 500 paired games, all five pull requests together cut safeties to 0.09 a game, so a 1990 rerun would have about 190. The Delta floor at the 10 does this. No other league number moved by more than chance, apart from penalty kill drives, which now lose about 4 fewer yards and score a little more often.
- **Delta drives.**

  | Drive type | Share of drives | Points per drive |
  |---|---|---|
  | Neutral | 60% | 3.0 |
  | Power play | 27% | 2.1 |
  | Penalty kill | 13% | 1.9 |

  Power play drives start about 15 yards further up yet score less than neutral drives. That's because the team on the power play is the one behind, usually the weaker side. The paired test shows the same order (3.24, 2.37, 2.16), so it's how the sport plays and not a bug.
- **6th down.** Head coaches went for it 3.17 times a game, and the league turned the ball over on downs 2.22 times a game, so roughly 7 in 10 sixth down tries failed. Snap kicks on 6th down were almost never called (0.02 a game). Nearly all 3.14 snap kick tries a game came on earlier downs, and only 38 percent were good, against 70 percent for field goals.
- **Bowls and the playoff.** Boston College finished 14-4, which is 18 games. It played the Fenway Bowl and the playoff, which #475 now prevents.
- **WAR.** Six of the top ten players by WAR are zerobacks with almost no rushing yards (Charli Hart: 50 yards, WAR 42.1). Their value comes from kick pass yards, which `calculate_war` scores against a replacement passer, but the digest's WAR table shows no passing column, so the lines read as empty. The passing side also outscores every other position: the best zeroback is at 42.1, while the best halfback is at 24.4. Not changed in this run.
