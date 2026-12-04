# Viperball Official Rulebook (v3.1)

**Current documentation:** Version 3.1 gives each team 6 timeouts per game and adds college replay review and officiating scorecards. Version 3.0 describes thirteen players per side, the Concierge, the flex slot, the Wide Monitor and the Rover. Deep End is the new name for the Keeper return position. See the version history. [College competition rules](COLLEGE_RULES.md) cover league format; [analytics](ANALYTICS.md) covers stat attribution and models. A statistical correction is not a playing-rule change.

This is the full rulebook. The README carries the same rules in shorter form, and the two
must agree. When the engine and this book disagree, the disagreement is a bug in one of
them. `tests/test_rules_doc.py` checks the numbers in this book against the engine.

## Contents

1. [Fundamentals](#1-fundamentals)
2. [Field](#2-field)
3. [Game Length and Clock](#3-game-length-and-clock)
4. [Downs and Possession](#4-downs-and-possession)
5. [Moving the Ball](#5-moving-the-ball)
6. [Scoring](#6-scoring)
7. [Restarts and Delta Yards](#7-restarts-and-delta-yards)
8. [Kicking](#8-kicking)
9. [Loose Balls, Turnovers and Bonus Possession](#9-loose-balls-turnovers-and-bonus-possession)
10. [Out of Bounds](#10-out-of-bounds)
11. [Players and Positions](#11-players-and-positions)
12. [Formations, Snap and Motion](#12-formations-snap-and-motion)
13. [Substitution and Rotations](#13-substitution-and-rotations)
14. [Tackling and Player Safety](#14-tackling-and-player-safety)
15. [Penalties](#15-penalties)
16. [Officials, Enforcement and Review](#16-officials-enforcement-and-review)
17. [Overtime](#17-overtime)
18. [Weather](#18-weather)
19. [Glossary](#19-glossary)
20. [Version History](#20-version-history)

---

## 1. Fundamentals

Viperball began as a thought experiment from a Reddit discussion about whether the 1894
Yale team could compete in modern football
([original thread](https://www.reddit.com/r/CFB/comments/1r4qgd3/what_if_the_entire_1894_yale_team_came_back_to/)).
It imagines a timeline where the forward pass never took over, kicking stayed central,
players kept playing both ways, and the game grew around space, stamina and field
position.

- Two teams of 13 players.
- No forward pass of any kind.
- The ball moves by running, lateral passing and kick passing.
- Points come from touchdowns, Discounts, snap kicks, interception free kicks, field
  goals, safeties, pindowns and bells.
- The ball is a CFL spec Canadian football: 12⅞ to 13⅛ inches around the short axis,
  27¾ to 28¼ inches around the long axis, 14 to 15 ounces, inflated to 12.5 to 13.5 psi.

---

## 2. Field

- 100 yards goal line to goal line, with 10 yard end zones (120 yards in all).
- 53⅓ yards wide.
- Yard lines every 5 yards, numbered every 10 from each goal line to midfield.
- Hash marks at standard NCAA spacing. A ball downed outside the hashes is spotted on the
  nearest hash.
- Goal posts on the back line of each end zone, centered across the field. Viperball uses
  Gaelic football H posts:
  - Uprights 6.5 meters (21 feet 4 inches) apart, inside to inside.
  - Crossbar 2.5 meters (8 feet 2 inches) above the ground.
  - Uprights at least 7 meters (23 feet) tall.
  - A kick scores when the whole ball passes between the uprights and over the crossbar.
    Above the uprights, the posts count as running straight up. Nothing scores under the
    crossbar, and there is no net.
- No kickoff restraining lines; the game has no kickoff.

---

## 3. Game Length and Clock

### Quarters

- Four 10 minute quarters, a 40 minute game.
- Halftime between the 2nd and 3rd quarters.
- The team that did not have the opening possession receives to start the 3rd quarter, at its
  own 20. Whatever was happening when the half ended, including a drive in progress or a
  restart owed after a late score, ends with the half.

### Running clock

The game clock runs between plays except:

- After a score, until the restart.
- Out of bounds, in the final 2 minutes of each half only.
- Timeouts.
- The 3 minute warning: the clock stops once in each half when it crosses 3:00.
- Penalty enforcement.
- Injuries. An injury in the final 2 minutes of a half costs the injured player's team a
  timeout.
- Official reviews.

### Timeouts

Each team has 6 timeouts per game, to use in either half. Each overtime period gives each
team 1 fresh timeout; timeouts left from regulation do not carry into overtime.

### Play clock

The offense has 40 seconds to snap. A team that fails gets a delay of game: 5 yards and the
down is replayed. A clock management minded staff snaps in time more often.

### Final play

If time expires during a live play, the play continues until the ball is dead. A half can
end on a defensive foul that would give the offense an untimed down.

### Coin toss

The visiting team calls the toss. The winner chooses to receive, kick or defer to the
second half. The loser picks the end to defend. In the simulation the winner always defers,
so the loser receives the opening possession, and the loser takes the end that puts the
first quarter wind at her back.

---

## 4. Downs and Possession

- A team has **six downs to gain 20 yards**. Gaining 20 yards earns a new set of six downs.
- If a team fails to gain 20 yards in six downs, the other team takes over at the spot of
  the ball with 1st and 20.
- A team may kick (snap kick, field goal or punt) on any down.

### When teams kick

A missed snap kick on downs 1 through 5 keeps the ball (see [Missed snap kicks](#missed-snap-kicks)),
so coaches follow a simple logic:

- **Downs 1 to 3:** advance the ball and chase the touchdown. In the last two minutes of a
  half, a team in range takes the shot on any down when the points matter.
- **4th down:** kick only when the drive has stalled, the first down is far away and the
  kicker is in range.
- **5th down:** the natural kicking down. A miss still leaves 6th down for a second try.
- **6th down:** the last chance. A missed snap kick is a turnover, so a team kicks, punts
  or goes for it. Most teams take the surer field goal over a snap kick. A trailing team
  never punts on 6th down.

A field goal is the answer when a drive stalls outside snap kick range. Near the goal line,
teams keep driving for the touchdown. Late in a game, a team does not take a kick that
cannot tie or win.

---

## 5. Moving the Ball

### Running

The ball carrier may run in any direction. Any player may carry the ball.

### Lateral passing

A player may throw, toss or hand the ball to a teammate who is **beside or behind** her.
There is no limit on laterals in a play. A lateral that travels forward, even slightly, is
an Illegal Forward Lateral: 5 yards and loss of down. A dropped lateral is a live ball and
either team may recover it.

### Kick passing

A kick pass is a ball kicked to a teammate downfield. It is Viperball's aerial game.

- A catch by the intended receiver keeps the play alive: she may run, lateral or kick again.
- A catch by a defender is an interception. Possession changes and the defender may return
  it.
- A kick pass that hits the ground is incomplete. The ball is dead, the offense keeps it and
  the down is used.
- One kick pass per play. A second is Illegal Double Kickpass (10 yards and loss of down).
- A kick pass that goes out of bounds is a foul on the offense (5 yards and loss of down).

---

## 6. Scoring

| Score | Points | How |
|---|---|---|
| Offensive touchdown | 9 | Carrying the ball into, or catching it in, the opponent's end zone on offense |
| Discount (DTD) | 6 | Any return touchdown |
| Interception free kick | 5 | An unopposed snap kick taken by the defender who marked her interception |
| Snap kick | 5 | Drop kicking the ball through the uprights during live play |
| Field goal | 3 | Place kicking the ball through the uprights from scrimmage |
| Safety | 2 | The ball carrier downed in her own end zone, or an offensive foul there |
| Pindown | 1 | A punt, missed snap kick or missed field goal goes into the end zone and is not returned out |
| Bell | 0.5 | Recovering a loose ball: a fumble, a muff, or a blocked or bouncing kick |

There are no conversion attempts after a touchdown.

### Pindown

The kicking team scores 1 point when a punt, missed snap kick or missed field goal goes
into the end zone and the receiving team cannot return it out. The receiving team then
starts at its own 25. A team that returns the ball out of its end zone starts where the
return ends and no point is scored. This is the same score as the rouge in Canadian
football.

### Bell

A team scores half a point the moment it recovers a loose ball, and play continues. A
defense that recovers a blocked kick and returns it for a Discount scores 6.5.

---

## 7. Restarts and Delta Yards

There is no traditional kickoff. After a touchdown, successful scoring kick or return
touchdown, the team that did not score receives the ball under Delta Yards.

- **Delta Yards.** Let the receiving team's margin be its score minus its opponent's score
  immediately after the scoring play. The engine starts the receiving team at
  `clamp(int(20 - margin), 1, 80)`. A team down 14 starts at its own 34; a team up 10
  starts at its own 10. A drive never starts behind the 1 or past the opponent's 20.
- **Half-point margins.** Bells can make the margin fractional. The current engine converts
  the calculated yardline with integer truncation: a team up 0.5 starts at its own 19,
  while a team down 0.5 starts at its own 20.
- **After a safety,** the team that conceded it restarts from its own 20. The safety does
  not use Delta Yards on that restart, but the 2 points count toward later Delta margins.
- **After a pindown,** the receiving team starts at its own 25. The pindown does not use
  Delta Yards on that restart, but the point counts toward later Delta margins.
- **After a bell,** play continues. A bell does not restart play by itself; it affects only
  later Delta calculations.
- **Opening and second half possessions** start at the receiving team's own 20. The coin
  toss loser receives first and the winner receives the second half. A Delta restart owed
  after a score on the last play of the half is not played; the second half starts fresh.
- **Bonus possession.** When a bonus possession comes due right after a score, it replaces
  the Delta restart the other team was owed. That restart is not played and its yards do not
  count toward either team's Delta Yards.
- **Overtime.** Each overtime period starts at the receiving team's own 20; Delta Yards
  does not apply to the opening possession of an overtime period.

See [Delta Yards mechanics](docs/DELTA_YARDS.md) for the full engine-derived reference.

---

## 8. Kicking

### Snap kick

A drop kick during live play: the kicker drops the ball, lets it bounce once and kicks it.
No holder and no stoppage. It is legal on any down from anywhere.

A snap kick is Viperball's three pointer: about one in three attempts goes in. A typical
starting kicker makes about 42 percent from inside 15 yards, and each 5 yards farther costs
about 3 points of accuracy at first and up to 7 points at long range. Elite kickers lose
much less with distance.

| Distance | Typical starter | Elite kicker |
|---|---|---|
| 15 yards | 42% | 52% |
| 25 yards | 35% | 52% |
| 35 yards | 25% | 44% |
| 45 yards | 13% | 35% |
| 55 yards | 3% | 24% |

A snap kick can miss for three reasons, alone or together: the kicker's own strike, the
weather (rain, snow, crosswind and headwind) and pressure from the rush. A kick from a hash
sees a narrower opening than one from the middle of the field.

#### Missed snap kicks

- On downs 1 to 5, a miss that stays in the field of play is a dead ball. The kicking team
  keeps the ball and the down advances.
- Misses from beyond about 50 yards may be fielded and returned by the defense as a live
  ball. The longer the kick, the more likely the return.
- A kick hurried by the rush comes off low and short, so a pressured miss from any distance
  is much more likely to be fielded and returned.
- On 6th down, a miss from any distance is a turnover at the spot of the kick.
- A miss into the end zone that is not returned out is a pindown.

### Field goal

A place kick from scrimmage with a holder. It carries farther than a snap kick: its
comfortable range runs about 15 yards beyond the kicker's snap kick range, and attempts are
possible out to about 71 yards. A missed field goal can be fielded and returned like a
missed snap kick.

Field goal accuracy starts from college football rates by distance, then gains from the
wider uprights and lower crossbar. The gain grows with distance, because long kicks spread
wider and fall lower.

| Distance | Through college posts | Through Viperball posts |
|---|---|---|
| 25 yards | 95% | 97% |
| 35 yards | 87% | 92% |
| 45 yards | 72% | 79% |
| 55 yards | 49% | 58% |
| 65 yards | 24% | 32% |

These are for a typical starting kicker. Better kickers play every kick as if it were a few
yards shorter.

### Punt

A territorial kick that gives up the ball. The punter kicks it before it touches the ground.
There is no fair catch; the kick catch interference fouls protect the returner. A muffed
punt is a live ball and the team that recovers it scores a bell.

### Blocked kicks

Any kick may be blocked before it clears the line.

- A defensive recovery is a bell, and the defense may return the ball.
- A kicking team recovery is dead and the down is used.

---

## 9. Loose Balls, Turnovers and Bonus Possession

### Fumbles

A fumbled ball is live and either team may recover it. The recovering team scores a bell
and takes possession. A fumble that goes out of bounds stays with the team that last had
it, at the spot it went out.

### Interceptions

A kick pass or lateral caught by a defender changes possession at once, and she may return
it. A return touchdown is a Discount worth 6 points. The defender may instead mark the
catch and take an unopposed snap kick from that spot, worth 5 points. Whether the kick is
made or missed, her team keeps possession at its Delta spot, calculated after the kick.
A mark never earns a bonus possession.

### Bonus possession

Bonus possessions are off by default. With the rule enabled, a qualifying interception
earns the intercepting team a bonus possession. After the drive that follows its
interception, it gets the ball again from its own 20 before the opponent's next possession.

- Any fumble or interception while a bonus is pending cancels it.
- An interception during a bonus drive does not earn another one.
- A pending bonus does not carry past halftime or the end of the game.

### Turnover on downs

See [Downs and Possession](#4-downs-and-possession).

---

## 10. Out of Bounds

- A ball carrier is out when any part of her body touches the sideline or beyond. The ball
  is spotted where she went out.
- A lateral or kick pass that goes out of bounds is dead at the sideline. A lateral out of
  bounds behind the line is spotted where it crossed the sideline.
- The clock stops on out of bounds only in the final 2 minutes of each half.

---

## 11. Players and Positions

Teams play with 13 players per side at every level. A standard roster has 46 players.
Players can cover other assignments according to their skills. A roster may list both an
Upback and a Split End, but the offense uses only one in the extra slot per snap.

### Offense

| Position | Count | Role |
|---|---|---|
| Concierge (CC) | 1 | The center. Starts every ordinary offensive snap in possession of the ball and delivers it to the Zeroback or another legal direct-snap recipient. Interior blocking, pass protection, kicking protection. Ineligible to receive kick passes |
| Offensive Line | 5 | Blocks and protects the kicker; may receive laterals and advance |
| Zeroback | 1 | Primary runner, kicker and lateral chain starter |
| Viper | 1 | Free alignment mismatch player |
| Flankers | 4 | A Halfback, a Wingback, a Slotback and the best remaining flanker |
| Flex | 1 | An Upback or a Split End |

The flex slot is filled by one of two positions, and the offense may swap between them at
any dead ball, as an ordinary substitution:

- **Upback (UB):** the power back. Lead blocker and additional Zeroback protection, a
  designed ball carrier in short yardage, eligible for kick passes and laterals, and an
  outlet when the primary play breaks down. She may take a direct snap.
- **Split End (SE):** the perimeter receiving specialist. Aligns wide near the line,
  stretches the defense horizontally and vertically, and specializes in separation,
  contested catches and downfield kick-pass reception. Eligible to carry and to join
  lateral chains.

The Halfback and the Upback are distinct and may be on the field together: the Halfback is
the speed back, the Upback is the power back.

### Defense

The Wide Monitor and Rover are mandatory. The remaining 11 slots are assigned
by the defense. The table shows the base group.

| Position | Base count | Role |
|---|---|---|
| Defensive Line | 5 | Rushes the kicker and stops the run |
| Rover (RV) | 1 | Mobile intermediate defender: lateral containment, short and intermediate coverage, tracking supporting runners, stopping breakaways. No mandatory starting depth; may spy, rush, defend the run or cover |
| Wide Monitor (WM) | 1 | Dedicated deep defender, combining cornerback and safety duties: deep kick-pass coverage, interceptions, help coverage and preventing explosive plays. See the minimum depth rule in section 12 |
| Deep End (DE) | 2 | Covers deep space and can field or return missed kicks. Formerly the Keeper |
| Defensive backs | 4 | The four best tacklers of the midfield line on the field |

### Defensive personnel

The table above is the base group. Beyond the mandatory Wide Monitor and Rover, a defense
may field any mix, so between plays the defensive coordinator can change how many linemen,
defensive backs and Deep Ends are on the field. Substitution rules apply as usual (section
13); a team still changing on the fly after a live turnover plays its base group until the
next dead ball.

| Group | Line | Backs | Deep Ends | Rover | Monitor | Used for |
|---|---|---|---|---|---|---|
| Base | 5 | 4 | 2 | 1 | 1 | Every down |
| Nickel | 4 | 5 | 2 | 1 | 1 | Early downs against lateral and kick pass offenses |
| Dime | 3 | 6 | 2 | 1 | 1 | 5th and long, Lateral Spread and Chain Gang |
| Goal line | 6 | 3 | 2 | 1 | 1 | Short 5th and 6th downs, the defense's own goal line, a kick rush on 5th down |
| 3 4 | 3 | 6 | 2 | 1 | 1 | The dime's numbers, with two backs on the edges who rush or drop at the snap |
| Single high | 5 | 5 | 1 | 1 | 1 | Offenses that do not kick deep |
| Prevent | 4 | 4 | 3 | 1 | 1 | A late lead |

The sixth back in the dime and the 3 4 is a listed Seagull when the team has one, otherwise
the best fit from the bench. Saved rosters and game records can identify a Deep End as
Keeper (KP).

### Two way play

The Viper and the four flankers play as one two way midfield line. On defense, the line's
four best tacklers play defensive back. See [Substitution and Rotations](#13-substitution-and-rotations).

### Seagull

A Seagull (SG) is a player listed on the game sheet as able to play in more than one
position group. Seagulls are a college rule; high school and professional teams do not
list them. Any rostered player may be listed. There is no qualifying standard, and the
listing holds for that game only.

- A college team may list up to two Seagulls per game. Listing is optional; a team may
  list none.
- A listed Seagull can take the Viper jersey, fill an offensive line slot, or play on the
  defensive line, at Deep End or at defensive back. The offense still needs a Concierge
  and the defense still needs a Wide Monitor and Rover.
- She plays at her full rating in her listed groups and at the cover rate, 90% of her
  rating, in any other group.
- She belongs to no midfield line. She enters and leaves the field as an individual
  substitute.
- She wears the Seagull jersey, which contrasts with both the team's uniforms and the
  Viper jersey. When she takes the Viper jersey she wears it instead and plays under the
  Viper rules for that snap.

---

## 12. Formations, Snap and Motion

### The line

At the snap the offense must have at least the minimum number of players on the line for
its level. Any players may fill the line.

| Level | Minimum on the line |
|---|---|
| High school | 3 |
| College | 5 |
| Professional and international | 5 |

Players on the line must be set for one full second before the snap and must not move at
the snap. The Seagull on the line is the one exception. The Concierge counts toward the
minimum on the line. Fewer than the minimum on the line is Illegal Formation (5 yards).

### The Seagull on the line

One player per snap may move while on the line: a Seagull in the Seagull jersey.

- She counts toward the minimum on the line.
- Before and at the snap she may move parallel to the line, in either direction. She may
  never move toward it.
- At the snap she may block or release into the play.
- If both of a team's Seagulls are on the line, only one may move. The offense does not
  say which before the snap.

Moving toward the line is a False Start (5 yards).

### The backfield

Every other offensive player lines up at least one yard behind the line and is a backfield
player.

### Motion

- Any number of backfield players may be in motion at the snap, in any direction, including
  toward the line, as long as each is behind the line when the ball is snapped.
- The player taking the snap must be set for one full second before the snap.
- A player may move between the line and the backfield before the snap, but must settle on
  the line or in the backfield at least one full second before the snap.

Illegal Motion (5 yards): a line player other than the Seagull moves after she is set, two
Seagulls on the line move on the same snap, a player in motion is on or past the line at
the snap, or the player taking the snap is moving.

Illegal Shift (5 yards): a player moves between the line and the backfield within one
second of the snap.

### The Viper jersey

Exactly one offensive player wears the Viper jersey on each snap. The jersey must contrast
clearly with the rest of the team's uniforms. The player wearing it is the Viper for that
snap.

- The Viper may line up anywhere on the offensive side.
- In the backfield she may be in motion like any backfield player.
- On the line she counts as a line player and must be still.

Missing Viper Jersey (5 yards): no offensive player wears the Viper jersey at the snap, or
more than one does.

### The defense

- The defense may line up anywhere on its side of the neutral zone. It has no minimum on the
  line and no required Deep End. The Wide Monitor's alignment is the one required depth.
- The defense fields exactly one Wide Monitor. She must be at least 15 yards behind the
  line of scrimmage at the snap. When the goal line is closer, she starts at the goal line.
  She can move across the field before the snap and close on the ball after it.
- Defenders may move freely before the snap, including onto and off the line and across the
  field.
- The defense declares nothing. It does not report players, groups or roles. A defensive
  Seagull wears the Seagull jersey, and that is the only label the defense shows.
- No defender may call signals that imitate the offense's snap count or cadence. That is
  Disconcerting Signals (5 yards). Movement is never Disconcerting Signals.
- The defense may not keep the ball from being made ready for play: touching, moving or
  kicking the ball after the whistle, or staying on the pile to hold up the spot. That is
  Delay of Game (Defense) (5 yards). A defense that is not set when the offense snaps commits
  no foul; it plays the snap as it stands, and a fourteenth defender still on the field is
  Too Many Men on Field.
- Deep Ends are optional. They are among the defenders who can field and return a missed
  snap kick. The prevent group fields three Deep Ends.
- A defender in the neutral zone at the snap is Offsides (5 yards). A defender who crosses
  the neutral zone and contacts an offensive player before the snap is Encroachment (5
  yards).

### Kick formation

The offense is in kick formation when no player is in position to take a hand snap and
either a holder kneels at least 7 yards behind the snapper or a punter stands at least 10
yards behind her.

When the offense is in kick formation at the snap:

- A defender within one yard of the line must be lined up completely outside the snapper's
  body.
- No more than six defenders may be on the line on either side of the snapper.
- The snapper may not be contacted until one second after the snap.

A snap kick from open play gets none of this protection. The offense has not shown a kick, so
the defense may line up over the snapper and rush as it likes.

Illegal Defensive Formation (5 yards): against a kick formation, a defender within one yard
of the line is lined up over the snapper, or more than six defenders are on the line on one
side of her. Contact on the snapper within one second of the snap from a kick formation is
Illegal Contact Against Snapper (15 yards, automatic first down).

### The snap

- The Concierge starts every ordinary offensive snap in possession of the ball and
  delivers it to the Zeroback or another legal direct-snap recipient. Any legally
  positioned player may receive the snap. It is usually the Zeroback, and the Upback may
  take a direct snap.
- After the snap, a player may carry, kick or take part in a legal lateral. A player
  occupying the Concierge position is ineligible to receive a kick pass.

---

## 13. Substitution and Rotations

Substitution is unlimited and allowed at any time, including during live play, through the
team's substitution zone at midfield. A player leaving must be fully off the field before
her replacement enters, or it is Illegal Substitution (5 yards).

- **Midfield lines.** Teams organize their Vipers and flankers into three lines and usually
  change them as a unit. The top line takes the longest shifts. The lines are how teams
  substitute; the rules do not require them.
- **Defensive specialist.** The best tackler on the other lines may come on for one of the
  defensive backs while she is fresh.
- **Anchors.** The Zeroback and Concierge anchor the offense. The Wide Monitor anchors
  the deep defense.
- **The flex slot.** The Upback and Split End swap at any dead ball as an ordinary
  substitution, and coaches treat the slot as a second play call: power or width.
- **Offensive line.** The Concierge and a set five that rarely change.
- **Defensive line.** Rotates heavily, one player at a time.
- **Cover.** A spare offensive lineman can cover the defensive line and a bench midfielder
  can cover Deep End, at 90% of her rating.
- **Changing on the fly.** A team that loses the ball during live play may change while the
  ball is live. If it is caught changing, the other side gets a fast break on the next play.

### Seagull reporting

- A Seagull may take the Viper jersey only if Viper is one of her listed groups.
- Before the snap she reports to the Side Judge, who signals the defense. The stadium
  announcer then announces the change.
- The line's Viper gives up the jersey and plays as a flanker or leaves the field.
- The Seagull keeps the jersey until she leaves the field, either team calls a timeout,
  possession changes or a play is reviewed. The jersey then returns to the line's Viper
  unless the Seagull reports again.
- The jersey changes players only at a dead ball. A Seagull who enters during live play
  takes the role of the player she replaced.
- A Seagull playing any group other than Viper does not report, on offense or defense.
- **Matching window.** When the Side Judge signals a report, the Umpire stands over the ball.
  The defense may substitute. The Umpire steps away when the defense's substitutes are set or
  five seconds have passed, whichever comes first. The window is ordinary dead ball time: the
  play clock keeps running, and the game clock runs or stays stopped as it would have without
  the report. A snap while the Umpire stands over the ball is an Illegal Snap (5 yards).
- No other substitution gets a matching window. An offense that changes a line, a lineman or
  any other player may snap as soon as it is legally set.

Illegal Viper Substitution (5 yards): a Seagull wears the Viper jersey without reporting, a
player who is not a listed Seagull takes the jersey from the line's Viper, or the jersey
changes players during live play.

### Fatigue and work rate

Every player on the field spends energy each snap and recovers on the sideline, most at
halftime. Stamina sets how fast she tires and recovers. Work rate sets how much tiredness
costs her and how long a coach leaves her on. Part of a game's fatigue carries into the
next week.

### Injuries

- A player removed with an injury may not return for at least one play.
- A player removed under concussion protocol may not return to the same game.

---

## 14. Tackling and Player Safety

A ball carrier is down when any part of her body other than hands or feet touches the
ground while in a defender's grasp, or when her forward progress is stopped.

Tackling is rugby style wrap tackling. Targeting the head or neck, horse collar tackles,
clipping, chop blocks, late hits and wedge formations are fouls (see the penalty table).

A player who shows signs of a concussion is removed at once and may not return. Officials
and medical staff decide, regardless of the player's or coach's wishes.

Targeting, fighting and throwing a punch are 15-yard fouls with immediate ejection. A player is also ejected for a second qualifying unsportsmanlike foul in the same game (unsportsmanlike conduct, taunting, excessive celebration, provoking ill will or obscene language). Ejections stand even if yardage is declined. The player may not return, including in overtime; a legal substitute may enter. Serious misconduct is always material to officials; missed fouls are possible. No automatic multi-game suspension is prescribed.

---

## 15. Penalties

Penalties are enforced from the spot of the foul unless the table says otherwise.

- **Automatic first down** gives the offense a new set of downs whatever the distance.
- **Loss of down** uses the down as well as the yardage.
- Live ball fouls may be accepted or declined by the team fouled against.
- An accepted live ball foul by the offense wipes out the play, including any score and any
  change of possession on it.
- Post play fouls are enforced from the succeeding spot.
- Fair Catch Interference and Kick Catch Interference are fouls by the kicking team on
  punts.

The table below is the engine's full penalty catalog, grouped by the phase of play in which
each foul can be called. Some fouls appear in more than one phase.

<!-- PENALTY_TABLE -->

### Before the snap

| Foul | Yards | On | Notes |
|---|---|---|---|
| False Start | 5 | Offense |  |
| Offsides | 5 | Defense |  |
| Delay of Game | 5 | Offense |  |
| Delay of Game (Defense) | 5 | Defense |  |
| Illegal Formation | 5 | Offense |  |
| Encroachment | 5 | Defense |  |
| Too Many Men on Field | 5 | Either |  |
| Illegal Substitution | 5 | Either |  |
| Illegal Motion | 5 | Offense |  |
| Illegal Snap | 5 | Offense |  |
| Missing Viper Jersey | 5 | Offense |  |
| Illegal Shift | 5 | Offense |  |
| Disconcerting Signals | 5 | Defense |  |
| Player Out of Bounds at Snap | 5 | Either |  |
| Illegal Viper Substitution | 5 | Offense |  |

### During a run

| Foul | Yards | On | Notes |
|---|---|---|---|
| Holding | 10 | Offense |  |
| Illegal Block | 10 | Offense |  |
| Clipping | 15 | Offense |  |
| Chop Block | 15 | Offense |  |
| Defensive Holding | 5 | Defense | Automatic first down |
| Facemask | 15 | Defense | Automatic first down |
| Unnecessary Roughness | 15 | Either |  |
| Horse Collar | 15 | Defense | Automatic first down |
| Personal Foul | 15 | Either |  |
| Tripping | 10 | Either |  |
| Targeting | 15 | Either |  |
| Blindside Block | 15 | Offense |  |
| Illegal Use of Hands | 10 | Offense |  |
| Lowering the Helmet | 15 | Either |  |
| Illegal Block in Back | 10 | Offense |  |
| Blocking Below the Waist | 15 | Offense |  |
| Hurdling | 15 | Either |  |
| Hands to the Face | 15 | Either |  |
| Interlocked Interference | 5 | Offense |  |
| Fouling Out of Play | 15 | Either |  |
| Too Many Men on Field | 5 | Either |  |
| Striking | 15 | Either |  |
| Piling On | 15 | Defense |  |
| Assisting the Runner | 5 | Offense |  |
| Roughing the Zeroback | 15 | Defense | Automatic first down |
| Illegal Participation | 5 | Either |  |

### During a lateral play

| Foul | Yards | On | Notes |
|---|---|---|---|
| Holding | 10 | Offense |  |
| Illegal Forward Lateral | 5 | Offense | Loss of down |
| Illegal Block in Back | 10 | Offense |  |
| Lateral Interference | 10 | Defense | Automatic first down |
| Illegal Contact | 5 | Defense | Automatic first down |
| Defensive Holding | 5 | Defense | Automatic first down |
| Facemask | 15 | Defense | Automatic first down |
| Clipping | 15 | Offense |  |
| Illegal Screen | 10 | Offense |  |
| Illegal Viper Contact | 10 | Defense | Automatic first down |
| Unnecessary Roughness | 15 | Either |  |
| Personal Foul | 15 | Either |  |
| Wedge Formation | 15 | Offense |  |
| Double Forward Lateral | 10 | Offense | Loss of down |
| Blindside Block | 15 | Offense |  |
| Targeting | 15 | Either |  |
| Illegal Viper Handoff | 10 | Offense |  |
| Lowering the Helmet | 15 | Either |  |
| Illegal Lateral Beyond Scrimmage | 5 | Offense |  |
| Concealing the Ball | 15 | Offense |  |
| Illegal Use of Hands | 10 | Offense |  |
| Blocking Below the Waist | 15 | Offense |  |
| Hurdling | 15 | Either |  |
| Interlocked Interference | 5 | Offense |  |
| Hands to the Face | 15 | Either |  |
| Horse Collar | 15 | Defense | Automatic first down |
| Tripping | 10 | Either |  |
| Illegal Lateral Formation | 10 | Offense |  |
| Contact Before Lateral Arrives | 10 | Defense | Automatic first down |
| Excessive Contact on Lateral Receiver | 15 | Defense | Automatic first down |
| Too Many Men on Field | 5 | Either |  |
| Illegal Participation | 5 | Either |  |
| Piling On | 15 | Defense |  |
| Striking | 15 | Either |  |

### During a kick pass

| Foul | Yards | On | Notes |
|---|---|---|---|
| Contact on Kickpass Receiver | 15 | Defense | Automatic first down |
| Roughing the Kickpasser | 15 | Defense | Automatic first down |
| Hit on Defenseless Kickpass Receiver | 15 | Defense | Automatic first down |
| Kickpass Interference | 15 | Defense | Automatic first down |
| Offensive Kickpass Interference | 10 | Offense |  |
| Illegal Kickpass Formation | 5 | Offense |  |
| Illegal Double Kickpass | 10 | Offense | Loss of down |
| Kickpass Out of Bounds | 5 | Offense | Loss of down |
| Shielding the Kickpass | 10 | Offense |  |
| Illegal Kickpass Touch | 5 | Offense |  |
| Holding | 10 | Offense |  |
| Defensive Holding | 5 | Defense | Automatic first down |
| Facemask | 15 | Defense | Automatic first down |
| Illegal Block in Back | 10 | Offense |  |
| Illegal Use of Hands | 10 | Offense |  |
| Blindside Block | 15 | Offense |  |
| Targeting | 15 | Either |  |
| Lowering the Helmet | 15 | Either |  |
| Unnecessary Roughness | 15 | Either |  |
| Personal Foul | 15 | Either |  |
| Horse Collar | 15 | Defense | Automatic first down |
| Illegal Viper Contact | 10 | Defense | Automatic first down |
| Too Many Men on Field | 5 | Either |  |
| Illegal Bat | 10 | Either |  |

### During a punt, snap kick or field goal

| Foul | Yards | On | Notes |
|---|---|---|---|
| Roughing the Kicker | 15 | Defense | Automatic first down |
| Running Into Kicker | 5 | Defense |  |
| Fair Catch Interference | 15 | Offense | Punts only |
| Kick Catch Interference | 15 | Offense | Punts only |
| Illegal Kick | 10 | Offense |  |
| Holding | 10 | Offense |  |
| Illegal Block in Back | 10 | Either |  |
| Illegal Wedge Formation | 15 | Offense |  |
| Leverage | 15 | Defense |  |
| Illegal Bat | 10 | Either |  |
| Targeting | 15 | Either |  |
| Offside on Kick | 5 | Offense |  |
| Illegal Touch | 5 | Offense |  |
| Illegal Free Kick Formation | 5 | Offense |  |
| Player Out of Bounds During Kick | 5 | Offense |  |
| Kicker Simulating Being Roughed | 15 | Offense |  |
| Clipping | 15 | Either |  |
| Defensive Holding | 5 | Defense | Automatic first down |
| Facemask | 15 | Defense | Automatic first down |
| Blindside Block | 15 | Offense |  |
| Too Many Men on Field | 5 | Either |  |
| Unnecessary Roughness | 15 | Either |  |
| Blocking Below the Waist | 15 | Offense |  |
| Free Kick Out of Bounds | 5 | Offense |  |
| Illegal Defensive Formation | 5 | Defense | Punts and field goals only |
| Illegal Contact Against Snapper | 15 | Defense | Automatic first down, Punts and field goals only |

### After the play

| Foul | Yards | On | Notes |
|---|---|---|---|
| Taunting | 15 | Either |  |
| Unsportsmanlike Conduct | 15 | Either |  |
| Late Hit | 15 | Defense |  |
| Late Hit Out of Bounds | 15 | Defense |  |
| Excessive Celebration | 15 | Offense |  |
| Sideline Interference | 15 | Either |  |
| Throwing Punch | 15 | Either |  |
| Helmet-to-Helmet Contact | 15 | Either |  |
| Bench Area Violation | 15 | Either |  |
| Persons Illegally on Field | 15 | Either |  |
| Player Not Returning Ball | 15 | Either |  |
| Continued Play Without Helmet | 15 | Either |  |
| Provoking Ill Will | 15 | Either |  |
| Obscene Language | 15 | Either |  |
| Removal of Helmet | 15 | Either |  |
| Spiking the Ball | 15 | Either |  |
| Piling On | 15 | Defense |  |
| Fighting | 15 | Either |  |

<!-- /PENALTY_TABLE -->

---

## 16. Officials, Enforcement and Review

### Crew

| Official | Watches |
|---|---|
| Referee | Final authority on all calls |
| Umpire | The line of scrimmage, the Seagull moving along it, the snapper's protection in kick formation and the matching window after a report |
| Head Linesman | The down markers and one sideline |
| Line Judge | The opposite sideline |
| Back Judge | Deep plays and kicks through the uprights |
| Side Judge | The Viper jersey, Seagull reports, backfield motion at the snap and contact on the Viper |

The Side Judge is unique to Viperball because the Viper's pre snap freedom and the Seagull
need their own official. She confirms that one Viper jersey is on the field, takes Seagull
reports and signals them to the defense, and watches the backfield for illegal motion. The
Umpire judges whether a Seagull on the line moved parallel to it or toward it, holds the
ball for the matching window, and judges whether the defense is over the snapper or overloaded
on one side against a kick formation. Crews differ in accuracy and consistency, and some lean slightly toward the home
side on close calls.

### Calls, no calls and missed calls

Officials do not flag every foul. A foul that happens can be called, let go because it did not affect the play (holding away from the ball, a word after the whistle instead of a flag), or missed. Fouls in plain view, such as false starts and forward laterals, are almost always flagged; holding and coverage contact are flagged mostly when they affect the play. Crews differ in how tightly they call a game, a crew that leans toward the home side misses a few more home fouls on close calls, and late in a close fourth quarter officials let more judgment calls go. Crews also throw the occasional flag for a foul that did not happen. College crews are less accurate on average than pro crews and spread much further apart, in accuracy, in how tightly they call a game and in home lean, because there are far more of them with less training and review; high school crews spread further still. The box score shows each game's flags, fouls let go, missed calls and bad flags.

### Replay review

Replay review is used in college games. Professional games keep their own coach's challenge:
3 a game for the spot, a turnover on downs, a fumble or interception ruling, a kick pass
catch or a short touchdown, never a penalty; inside the 3 minute warning the booth corrects a
bad spot. High school games have no review.

- The booth reviews every score, every turnover and every ejection foul, and reverses a
  wrong ruling on the field.
- Inside the 3 minute warning of each half and of each overtime period, the booth also
  reviews every flag thrown during or after a play and every spot. Coaches do not
  challenge there.
- Elsewhere each team has 3 challenges per game. A coach may challenge a flag thrown during
  or after a play, or the spot of the ball. Flags before the snap and fouls that were not
  called cannot be challenged.
- A team must have a timeout to challenge. A failed challenge costs that timeout.
- A review reverses a call only when the officials got it wrong and the video shows it.
  Fouls in plain view almost always show; holding and illegal blocks in the line rarely do.
  A flag picked up on review comes off and the play stands as it ran.
- The S&C coach reads the sideline replay for the head coach; her replay judgment sets how
  well.

### Scorecards and postseason crews

Every college game gives its crew a scorecard. Each call is graded against what happened:
fouls seen and missed, flags for fouls that did not happen, spots, and rulings on scores
and turnovers. A foul let go because it did not affect the play counts as right.

- Accuracy is the share of calls right. Expected accuracy is what an average crew at the
  same level would have managed on the same calls.
- Impact is the expected points that mistakes left standing moved. Favor is how much of
  that went toward the home side; negative means toward the visitors.
- Points saved is what an average crew would have cost on those calls minus what this crew
  cost. A call overturned on review still counts against the crew, at half its points.
- An official's rating is points saved per game, with four average games added to every
  record. Postseason crews are built from the best rated officials who have not already
  worked a game that week.

---

## 17. Overtime

- Regular season games tied after regulation end in a tie.
- Postseason games (bowls and playoffs) go to overtime.
- Each overtime period is 8 minutes. The visiting team receives first and possession
  alternates each period. Each period starts from the receiving team's own 20.
- Each team gets 1 fresh timeout per period. Regulation timeouts do not carry over. The
  3 minute warning applies.
- Periods continue until the tie is broken, up to five.

---

## 18. Weather

Games are played outdoors in six weather categories:

| Weather | Effect |
|---|---|
| Clear | None |
| Rain | More fumbles and muffs; less kick accuracy |
| Snow | Much less kick accuracy; more fumbles; slower play |
| Sleet | Worst conditions; extreme fumble risk; kicking badly hurt |
| Extreme Heat | Faster fatigue; slightly more fumbles |
| Heavy Wind | Kick accuracy and punt distance hurt; unpredictable ball flight |

---

## 19. Glossary

**Base defense:** five linemen, one Rover, one Wide Monitor, four defensive backs and two
Deep Ends. Beyond the mandatory Rover and Wide Monitor, teams may field any other mix.

**Bell:** half point score for recovering a loose ball. Play continues.

**Bonus possession:** an extra drive from the team's own 20 after a qualifying
interception, when the optional rule is enabled.

**Concierge (CC):** the center. Starts every ordinary offensive snap with the ball,
delivers it to the Zeroback or another legal recipient, and protects the interior.
Ineligible to receive kick passes.

**Deep End (DE):** a deep defender and return option, formerly the Keeper.

**Discount (DTD):** a return touchdown worth 6 points.

**Delta Yards:** the restart rule after a score. The receiving team starts at its own 20,
minus its lead or plus its deficit in yards.

**Drop kick (DK):** see snap kick.

**Flanker:** a Halfback, Wingback or Slotback, the skill players of the midfield line.

**Flex slot:** the thirteenth offensive player, an Upback or a Split End, swappable at any
dead ball.

**Halfback:** the speed back of the midfield line. Distinct from the Upback.

**Kick pass (KP):** a ball kicked to a teammate downfield.

**Kick formation:** an offensive formation with no player in position for a hand snap and
either a holder at least 7 yards behind the snapper or a punter at least 10 yards behind her.

**Lateral:** a backward or sideways pass, legal at any time in live play.

**Lateral chain:** two or more laterals in a row on one play.

**Matching window:** the time after a Seagull report when the Umpire stands over the ball and
the defense may substitute, until its substitutes are set or five seconds pass.

**Midfield line:** the Viper and four flankers, who play offense and defense together.

**Neutral zone:** the space between the two ends of the ball, from sideline to sideline,
before the snap.

**Pindown:** one point for a kick into the end zone that is not returned out.

**Place kick (PK):** see field goal.

**Rover (RV):** the mobile intermediate defender between the front and the deep coverage:
containment, short and intermediate coverage, spying or rushing. Mandatory, with no set
starting depth.

**Seagull (SG):** a college player listed for a game as able to play two or three position groups. She
belongs to no midfield line, and she is the one line player allowed to move before the snap.

**Seagull jersey:** the contrasting jersey a Seagull wears, distinct from the Viper jersey.

**Snap kick:** a 5 point drop kick through the uprights during live play.

**Split End (SE):** the perimeter receiving specialist, one of the two flex slot options.

**Upback (UB):** the power back, one of the two flex slot options. Lead blocker, short
yardage carrier and outlet; may take a direct snap.

**Viper:** the free alignment skill player unique to Viperball.

**Viper jersey:** the contrasting jersey that marks the one Viper on each snap.

**Wide Monitor (WM):** the mandatory deep defender. Aligns at least 15 yards behind the
line of scrimmage, or at her goal line when it is closer, and covers deep kick passes.

**Zeroback (ZB):** the player who usually receives the snap; primary runner, kicker and
lateral chain starter.

---

## 20. Version History

### v3.1, December 4, 2026

- Timeouts: 6 per team for the whole game instead of 4 per half; 1 fresh timeout in each
  overtime period, with no carryover from regulation.
- Replay review in college; professional games keep their old challenge; high school has none: the booth reviews scores, turnovers and ejection fouls,
  and every flag and spot inside the 3 minute warning. Coaches may challenge a flag thrown
  during or after a play or the spot; fouls not called cannot be challenged. In college,
  challenges of catches, fumbles and touchdowns are gone (the booth reviews those).
- Officiating scorecards and ratings; postseason crews come from the best rated officials.

### v3.0

- The sport expands to thirteen players a side at every level, high school through
  professional.
- Offense adds the Concierge (CC), a mandatory center who starts every ordinary snap with
  the ball and delivers it, protects the interior and is ineligible to receive kick
  passes. She counts toward the minimum on the line.
- Offense adds the flex slot: an Upback or a Split End, swappable at any dead ball. The
  Halfback is the speed back and the Upback the power back; the Upback may take a direct
  snap.
- Defense adds the Wide Monitor (WM), mandatory, aligned at least 15 yards deep, and the
  Rover (RV), a mandatory mobile intermediate defender.
- Deep End (DE) is the new rulebook name for the Keeper return position.
- The scoring table records Discounts and interception free kicks. Bonus possessions
  remain optional and off by default.

### v2.2.2, November 28, 2026

- The coin toss decides the opening possession. The winner defers and receives the second
  half; the loser receives first and picks the end, taking the first quarter wind.
- The second half starts with a fresh possession at the receiving team's own 20. A drive
  or a Delta restart still pending when the half ends does not carry over.
- A bonus possession that comes due right after a score replaces the Delta restart the
  other team was owed, and that restart's yards no longer count.
- Restart exceptions (safety, pindown, bell, overtime) and half point margins written out.
  The full reference is docs/DELTA_YARDS.md.

### v2.2.1, November 28, 2026

- The matching window is ordinary dead ball time. The game clock runs or stays stopped as it
  would have without the report.
- Disconcerting Signals narrowed to imitating the offense's snap count or cadence. Defensive
  movement is never a foul.
- Delay of Game (Defense) defined: keeping the ball from being made ready for play. A defense
  not set at the snap commits no foul.
- Keepers are optional; the cost of playing without one is the return of a missed kick.

### v2.2, November 28, 2026

- The defense may field any 11 players in any mix of groups. The position table describes
  the base defense.
- The defense may line up anywhere on its side and move freely before the snap. It declares
  and reports nothing.
- Kick formation defined. Against it, no defender over the snapper within one yard of the
  line, no more than six on the line on either side of her, and no contact on her for one
  second. Snap kicks from open play get no kick formation protection.
- Illegal Defensive Formation and Illegal Contact Against Snapper apply only against punts and
  field goals. Disconcerting Signals, Offsides and Encroachment defined.
- A five second matching window after each Seagull report. No matching window for any other
  substitution.
- Midfield lines described as team practice. The rules allow any substitution at any time.

### v2.1, November 28, 2026

- Any players may fill the line. The minimum on the line is 3 in high school and 5 in
  college and professional play.
- Any number of backfield players may be in motion at the snap, in any direction, including
  toward the line. The player taking the snap must be set.
- One Viper jersey on each snap marks the Viper. She follows the ordinary motion rules.
- The Seagull (SG) added, in college only: optional, up to two per game, listed with two or
  three groups, outside the midfield lines.
- Seagull reporting to the Side Judge when she takes the Viper jersey.
- A Seagull on the line may move parallel to it before and at the snap, one per snap. She
  wears the Seagull jersey.
- Illegal Viper Alignment, Illegal Numbering and Illegal Formation (Numbering Exception)
  retired.

### v2.0, November 24, 2026

Rewritten to match the engine and the README after the 2026 rules changes.

- Six downs to gain 20 yards (v1.1 said five).
- Four 10 minute quarters (v1.1 said 12 to 15 minutes).
- No kickoff: Delta Yards restarts after every score. The kickoff, touchback and onside
  rules are removed.
- Pindown (1 point) and bell (half a point) added to scoring.
- Snap kick legal on any down, with the missed snap kick rule.
- Kick pass, interception and bonus possession rules added.
- 3 minute warning replaces the 2 minute warning.
- Positions match the game: five line, Zeroback, Viper and four flankers on offense; five
  line, two Keepers and four defensive backs on defense.
- Midfield lines, live substitution, fatigue and work rate added.
- Penalty table taken from the engine catalog.
- Six officials, three challenges per game and the current overtime format.

### v1.1, February 15, 2026

Full sections for field, clock, formations, snap, penalties, officials, safety and
overtime.

### v1.0

Original rulebook.
