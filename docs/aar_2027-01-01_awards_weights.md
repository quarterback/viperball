# AAR: why Zerobacks won everything, and freshmen too

Date: 2027-01-01

## What Ron reported

An analyst looking at the 2026 season said the awards read like a
quarterback award. Ron's own words: the awards overwhelmingly choose the
Zeroback over any other position, and a freshman should not get heavy
consideration over upperclassmen unless she is clearly better. He also said
the outlets are meant to disagree with each other.

## What the code was doing

Every open award scored a yard thrown by kick pass at 0.35 to 0.45, against
0.40 for a yard gained with the ball. A Zeroback throws for 2,500 to 3,600
yards by being the one who distributes the ball, so nobody else could catch
her. The Associated Press added ten percent for being a Zeroback on top.

Measured on a finished test season: 24 of the top 25 candidates for the
Persephone Award were Zerobacks. The best back in the league, Amaka Ndlovu
(1,953 yards and 24 touchdowns in 11 games), trailed the top Zeroback by 26
points a game. The AP, UPI and TSN all gave their player of the year to the
same freshman Zeroback.

Conversions and stops only broke ties. Class year was not looked at.

## What changed

`engine/award_rules.py` is new and holds the weights, one set for each
voter, because the awards are meant to disagree.

| Voter | Kick-pass yard | Kick-pass TD | Series plays | Two-way bonus | Short season |
| --- | --- | --- | --- | --- | --- |
| Persephone Award | 0.16 | 8 | 1.5 each | 8 percent | scored as ten games |
| Associated Press | 0.24 | 13 | none | none | scored as played |
| UPI | 0.18 | 12 | 1.0 each | 4 percent | scored as ten games |
| TSN | 0.16 | 8 | 1.0 each | 6 percent | scored as played |

- A yard gained with the ball is still 0.40 and a touchdown 18.
- The AP keeps its lean to the Zeroback, and still rewards a player who
  caught fire for nine games. That is the traditional ballot.
- TSN now weighs a defender level with an offensive player.
- Every voter cuts a freshman's score by an eighth and a sophomore's by a
  twentieth.
- Awards for one position keep their own scores. The class cut applies to
  them too. Freshman-only awards are not changed by it.

The README records the rule.

## What it does to that test season

Worked out again from the same games:

| Award | Before | After |
| --- | --- | --- |
| Persephone Award | a sophomore Zeroback | Amaka Ndlovu, senior Halfback |
| AP player of the year | a freshman Zeroback | Renee Harris, senior Zeroback (2,458 thrown, 1,088 run) |
| UPI player of the year | the same freshman Zeroback | Amaka Ndlovu |
| TSN player of the year | the same freshman Zeroback | Amaka Ndlovu |
| Minerva Award (defense) | a freshman Rover | a senior defensive lineman |

The AP now disagrees with the others. UPI, TSN and the Persephone agree on
this season, because one player was that far ahead.

## Not checked

- One season was worked out again. Other seasons may fall differently.
- A season already finished keeps the awards it was given. The new weights
  apply to seasons that finish from now on.
- The six tests about awards pass. No other tests were run.

## Left

- Scoring a player by her share of her team's offense was suggested and not
  done.
- The conference awards use the Persephone weights.

## A look across the positions

Ron asked for the awards to be looked at position by position. An analyst's
brief suggested where to look. The outlets were left to disagree, as Ron
wants. Everything below is the same finished test season, worked out again.

**Overall (Persephone Award), top 25 candidates**

| | By position | Freshmen and sophomores | Top five |
| --- | --- | --- | --- |
| Before | 23 Zerobacks, 1 Halfback, 1 Slotback | 11 | five Zerobacks |
| After | 7 Slotbacks, 5 Zerobacks, 4 Halfbacks, 3 Rovers, 3 Wingbacks, 2 Vipers, 1 defensive lineman | 4 | Halfback, Zeroback, Slotback, Halfback, Rover |

**Defense (Minerva Award)**

The brief expected defensive linemen to be sweeping it. They were not: the
top 25 was 13 linemen and 10 Rovers, with a Rover first. What was wrong was
the Wide Monitor. The best one in the league had 21 interceptions and ranked
147th among defenders, because an interception counted 15, a little more
than a sack. It now counts 32 (28 for UPI; TSN is left to favor sacks). Her
rank went from 147th to 7th. The best Keeper went from 27th to 21st. Keepers
have their own award.

**Blockers**

Offensive linemen and Concierges were scored on blocks and pancakes only.
The yards a blocker moved the line were recorded in every game and never
used, so a blocker who threw many blocks and was driven back could outrank
one who dominated. Those yards now count 0.4 each. In this season they run
from 128 lost to 380 gained for a lineman.

**Checked and left alone**

- The Upback already gets credit for blocks and pancakes as well as yards.
- The Split End has her own place on each All-CVL team and her own score, so
  she is not crowded out by Slotbacks and Wingbacks.
- All-CVL teams are a Zeroback, three Vipers, three backs, a Keeper, a
  kicker and the five thirteen a side roles. Freshmen and sophomores hold 3
  of the 14 first team places.

## Every position gets a place on an All-CVL team

Two things were found in that look and put to Ron: no All-CVL team had a
place for a lineman, and each team had a Safety place nobody could fill.
His answer went further than the question: every position gets someone, and
the old idea of skill positions only was wrong.

Each All-CVL team is now sixteen places: a Zeroback, three Vipers, a
Halfback, a Wingback, a Slotback, a Keeper, a kicker, a Split End, an
Upback, a Concierge, a Rover, a Wide Monitor, a defensive lineman and an
offensive lineman. The Halfback, Wingback and Slotback used to share three
places, so a team could go without one of them; in the test season the
first team had two Halfbacks and no Wingback. The Safety place is gone.
Conference teams and the freshman team use the same sixteen.
Worked out again on the test season: the first, second and third teams, the
honorable mentions and the freshman team each have somebody at every one of
the thirteen positions. The conference teams use the same list and were not
looked at one by one. A test that read the old list's shape had been failing
and was fixed.

