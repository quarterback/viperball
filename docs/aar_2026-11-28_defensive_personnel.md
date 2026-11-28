# AAR: defensive personnel and four new schemes

November 28, 2026

## What was asked

Ron shared a write up on defensive formations: Viperball defenses had schemes and coverages
but no personnel packages, so every defense put the same eleven on the field. He chose to
build both the personnel groups and the four new schemes, with personnel as its own call at
the dead ball, the Blanket built with a heavy box, and a Seagull (or the best fit) as the
extra defender in the dime and as the Monster.

## What was built

New module `engine/defensive_personnel.py`, wired into `engine/game_engine.py`,
`engine/field_width.py`, `engine/presnap.py`, `engine/defensive_commitments.py`, the catalog
and the site.

**Personnel.** At each dead ball, before the before the snap fouls, the defensive
coordinator picks a group from the situation:

| Group | Line, backs, Keepers | When |
|---|---|---|
| Base | 5, 4, 2 | Everything else |
| Nickel | 4, 5, 2 | Early downs against lateral and kick pass offenses |
| Dime | 3, 6, 2 | 5th and long; Lateral Spread and Chain Gang |
| Goal line | 6, 3, 2 | Short 5th and 6th downs, inside its own 8, a kick rush on 5th down in range |
| 3 4 | 3, 6, 2 | The dime's spots for a coordinator who likes pressure; two edge backs rush or drop |
| Single high | 5, 5, 1 | An offense that does not kick deep and runs inside |
| Prevent | 4, 4, 3 | A late lead |

An adaptable coordinator changes when the situation calls for it more often than a stubborn
one. The lineup swaps real players: linemen and Keepers by depth chart, then cover players;
extra backs from the rest of the midfield line, then a listed Seagull, then the best fit
(`engine/position_fit.py`). A team changing on the fly after a live turnover keeps its base
group. A change makes Illegal Substitution and Too Many Men on Field 2.5 times as likely on
that snap. Personnel runs only when defensive coaching tactics are on, so the coaching ablation
checks are untouched.

**What personnel changes.** Most of it was already in the engine: the box size comes from
the number of linemen, rushers and coverage come from the players on the field, and Keepers
field the deep ball. Three effects are new, each zero for the base group:
* the field width split keeps the base group's fair share, so extra backs make each side harder
  to attack and fewer make it easier;
* an inside run gains 10 percent more per defender the box is short of the base front's box,
  and 10 percent less per extra one;
* a kick pass is 3.5 percent harder to complete per cover player above six, and the deep ball
  moves 6 percent per Keeper above or below two.
Snap kick pressure also rises a little with each lineman above five.

The 3 4's edge backs line up as backs, so the offense sees dime numbers. When they rush they
play in the box and join the rush; when they drop they cover.

**The offense reads it.** The play caller leans toward inside runs against a light box,
toward kicks and edges against goal line, and toward runs against prevent; a sharper caller
leans harder. The cross code look carries the personnel too.

**Schemes**, catalog packages called per snap:
* **Pack Line** (Drift, Fortress, Lockdown), between midfield and its own 30: a gain that runs
  past the depth line at the 30 loses 40 percent of what it gains past it at full practice, and
  nobody rushes the kicker.
* **Monster** (Rotation, Swarm, Lockdown): one back, a Seagull when one is on, is moved to the
  wide side and is twice as likely to make the tackle there; he takes half the kicks to his side.
* **Triangle and Two** (Shadow, Lockdown, Chaos): the best two cover players mark the Viper and
  the Zeroback. A touch by either makes his marker three times as likely to make the play and
  the kick defender. After a Seagull jersey report the coordinator has to rematch at the dead
  ball; a slow one (by instincts) leaves the new Viper unmarked.
* **Blanket** (Fortress, Drift, Swarm): six or more in the box, the Keepers and one back deep,
  and 25 percent longer returns on its own interceptions.

**Site and rules.** RULES.md section 11 gets a Defensive personnel table. The README describes
personnel and the schemes. The game page has a Defensive personnel table. The schemes have
their own group, ready made books and drawings on the Playbooks page.

## Study

`scripts/study_defensive_personnel.py --games 40`.

Personnel, paired games (same teams, staffs, weather and seeds). In the off arm the
coordinator still makes the call but keeps the base group on, so each group is compared with
the same situations.

| Figure | Base group only | Personnel on |
|---|---|---|
| Points per game | 89.6 | 81.6 |
| Yards per snap | 5.11 | 5.04 |
| Inside yards per carry | 4.43 | 4.21 |
| Edge yards per carry | 4.50 | 4.94 |
| Kick pass completion | 63.5% | 63.3% |
| Snap kicks per game | 5.67 | 6.08 |

| Group | Snaps | Yards per snap with the base group | With the group |
|---|---|---|---|
| Nickel | 650 | 4.78 | 4.21 |
| Single high | 163 | 5.72 | 5.28 |
| Goal line | 86 | 3.02 | 3.23 |
| 3 4 | 63 | 11.41 | 7.70 |
| Prevent | 85 | 6.56 | 4.95 |

Defenses changed personnel on about one snap in five. Scoring fell by 8 points a game, about
9 percent, on top of the kicking counterweight. Edge runs gained more, inside runs less.
Goal line did not help in this sample.

Schemes, paired games with the scheme installed at full practice or not, offense figures:

| Scheme | Points per game | Yards per snap | What moved |
|---|---|---|---|
| Pack Line | 40.1 to 37.7 | 4.72 to 4.46 | snap kicks 5.58 to 6.22 a game; completion 55.4% to 50.4% |
| Blanket | 43.8 to 44.2 | 5.10 to 5.43 | edge runs 5.13 to 5.79; inside 3.57 to 3.70 |
| Monster | 42.0 to 45.0 | 5.01 to 5.03 | edge runs 4.83 to 5.17 |
| Triangle and Two | 43.1 to 42.1 | 4.96 to 5.15 | 155 marked touches; 1 caught on a report, 8 rematched |

The Pack Line does what it is for: fewer yards and more snap kicks. The Blanket gives up the
edges, as the write up warned, and its heavy box did not hold the inside in this sample. The
Monster did not take the wide side away. Triangle and Two barely moved anything. Forty games per
arm leaves a few points of noise on points per game. Nothing was tuned.

## Checks

New `tests/test_defensive_personnel.py`: eleven on the field for every group and every snap,
the situation table, coordinator differences, the coverage and box effects (zero for base, and
base channels unchanged), the Pack Line cut, the substitution flags, the catalog, no calls
without defensive coordinators, and the schemes acting in full games. Cross code, house books,
Cape Cod, clinic, defensive tactics and ablation, Delta, field width, offensive concepts,
package execution, catalog, reproducibility, rules doc, installation, Seagull, box score
ledger, midgame calls and coaching pages tests pass. The Playbooks page renders the new group
and drawings in Chrome with no script errors. The full suite was not run locally, at Ron's
request.
