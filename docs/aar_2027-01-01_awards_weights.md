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
