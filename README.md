# Viperball

Viperball grew out of a Reddit question about football before 1906. In this fictional sport, you can manage a women's college program for decades, follow professional and international competitions or study each play.

Suppose you lead by five. A snap kick adds five points and gives your opponent a starting spot at its own 30. A touchdown adds nine points and gives your opponent the 34. Those four extra points also buy the other team four yards on its next drive.

The [Delta Yards rule](docs/DELTA_YARDS.md) sets limits on that trade. When the rules allow it, the receiving team can give up that spot and ask for a punt. The [restart study](reports/elect_study/README.md) looks at when that gamble pays off.

## Start playing

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

Open [http://localhost:5000/stats/](http://localhost:5000/stats/). Use College or Dynasty to start a season or career. The stats site is the main interface for league play and management; the Python application also retains NiceGUI pages. No Node/React build or desktop GUI launcher is required.

- [Quick start](QUICKSTART.md) — installation, first season, saves and analytics.
- [Game modes and features](FEATURES.md) — the college, high-school, professional, WVL and international systems.
- [Full rulebook](RULES.md) and [CVL competition rules](COLLEGE_RULES.md) — the sport and league regulations.
- [Delta Yards mechanics](docs/DELTA_YARDS.md) — the current engine-derived restart rule, exceptions and edge cases.
- [Analytics](ANALYTICS.md) — the portal, formulas, scoring and model limitations.
- [Coaching](COACHING_SPEC.md) and [tactical schools](docs/OFFENSE_SCHEMAS.md) — game plans, staff and careers.
- [Engine](ENGINE_README.md), [application architecture](ARCHITECTURE_STATS_SITE_AND_RECRUITING.md) and [stats-site guide](docs/stats-site.md) — for developers.
- [Interface rules](docs/ui_guidelines.md): the accessibility and usability rules every stats site page follows.
- [Documentation index](docs/README.md) and [current development plan](docs/DEVELOPMENT_PLAN.md) — current references and unresolved validation.

## Playbook Cookbook

Choose **Playbooks** in the main menu to open `/stats/playbooks`. Choose an offensive or defensive school, add one to four compatible packages, and preview their formations and intended actions on an animated 2D field. Save your book or share it as JSON. Imported books open as drafts for review before saving.

Open **Practice and paired plays** to share a fixed amount of practice across eligible packages. A compact book builds familiarity faster. A broader book prepares more ways to respond. You can give one package extra practice or group two offensive packages that start in the same formation. The college team page shows how much practice each package received.

During a college game, a caller can use one play in a pair to observe the defensive front and follow with a different action from the same formation. If the defense crowds the formation and the other package fits, the caller may come back to that look. See **Drive plan** in the box score for the observed front, eligible packages and what took priority on a given snap.

Choose an offensive book, a defensive book, or both when setting up a standalone college season or a dynasty, or when starting each dynasty season. The list has your saved books and ready made books for every school. Each school has a base book and one book for each concept set it carries: Cape Cod, cross code concepts, the Free Motion, Phase Attack, Relay and Crossfire books, The Twist, the cross code answers, the new defensive schemes and the Hi-Top Fade on defense, clinic concepts and Delta. A concept book leads with that set and fills the rest with the school's own base packages. Between them the ready made books hold every package in the catalog. The coordinator considers package fit and game situation during the normal season simulation.

**Let computer teams use playbooks** is on by default. About half the computer programs in each school take a ready made or saved book that fits their roster, and each team takes the book its school has used least so far, so every book gets a program before any repeats. In a dynasty, the box is on the season start form too: computer programs without a book get one, and programs that already run a book keep it. The box score shows which packages the coordinator could call, selected, and ran.

Offensive packages include **Viper Trail**, which gives a receiver the option to lateral to a support runner after a short kick pass. **Far Side Coil** and **Third Strike** use earlier calls in the same drive to set up an attack to the other side. **Bonus Guard** favors inside runs and short outlets while an extra drive is pending. **Pindown Chase** can trade a low value sixth down scoring attempt for a directional punt when the score is tied or the team leads by at most five points. **Cape Cod** comes in two halves. On offense, a lateral chain goes toward one sideline; if the defense chases it, the next call hooks back inside with a counter run on the other side, and if the defense crowds the middle, the next call kicks across the field. On defense, the trap lets the chain reach the sideline, makes each later pitch riskier and clogs the cutback lane, at the cost of a thinner middle against straight inside runs and an early kick across.

The rest of the cross code books from the coaching clinic are built too. Each of these calls is made after the defense sets. The offense sees the front, how many defenders the defense put on each side and, sometimes, a blitz coming, and for some calls the read happens after the snap between the actual players: whether two defenders switch on a cross, whether a defender jumps the first carrier, whether the edge defender steps toward the Zeroback. The read decides who has the ball and where it goes; the normal contests decide the result. A defender who followed the wrong man or a decoy is taken out of his side's count and rarely makes the play.

* **Free Motion.** **Switchback** crosses the Wingback and Slotback; a missed switch gets the Slotback the vacated lane, a clean one a Zeroback keep or outlet kick. **Twin Trigger** snaps to the Halfback, who carries to a weak side half a man short or kicks over a loaded box; a snap to anyone but the Zeroback goes wrong more often. **False Lead** shows the Viper to one edge and counters the other way when the defense overplays her, or kicks to the Wingback's seam when it does not. **Anchor Release** laterals to a lineman who releases against a blitz, with his hands deciding how often it comes loose, and runs inside otherwise. **Mirror Flood** floods one side with three receivers and kicks to one; a defense that loads that side gets the Halfback alone on the other side, and the next flood mirrors.
* **Phase Attack.** **Pullback** shows a Halfback carry, pulls the ball back to the Slotback against a stacked box, kicks over a balanced one and keeps it in the Halfback's hands against pressure. **Short Side Strike** works only from a hash: when the short side has fewer defenders than its share, it pitches to the Viper or sweeps there; otherwise it hands the call back to the normal play caller.
* **Relay.** **Wall Return** pitches to the Halfback and takes it back with a second lateral when his defender jumps him. **Up Back Across** kicks to the Wingback, who laterals back to the Slotback unless he is about to be tackled, and the Slotback moves it on to the Halfback when his own lane closes. **Safe Outlet** answers pressure with whichever outlet carries less turnover risk, a quick kick or a pitch to a back, from the Zeroback's kicking and the back's hands.
* **Crossfire.** **Slip Cross** crosses the Viper and Slotback and kicks to the Slotback when his defender fails to switch. **Pivot Turn** attacks the edge with the Zeroback and pitches to the trailing Halfback when the edge defender takes the Zeroback. **Double Clear** sends two decoys opposite ways; a defender who follows one leaves a seam for the Viper. **Handoff Punish** looks back at switches earlier in the game and kicks to a receiver against the slower defender a switch put on him; with no such switch it hands the call back. **Same Look Reverse** shows the Pivot Turn look and runs the counter the other way on the next snap.

The defensive answers that ship with these books:

* **Exchange** (Lockdown, Chaos, Shadow) trades men on a cross and stays when there is none. Practice raises the chance of a clean switch, but it trades onto decoys too, so a fake leaves the real side a man short, and quick runs up the middle gain more.
* **Stagger** (Drift, Lockdown) keeps defenders at three depths. The second runner behind a catch or a first lateral is picked off more often; the box is light.
* **Edge Anchor** (Swarm, Fortress) moves one box defender to the weak edge and keeps him there. Counters and hooks back to that side run into him; the inside wall is a man thinner.
* **Slide and Replace** (Shadow, Rotation) sends a help defender at a run that beats the first man. If he makes the stop he gets the tackle in place of the beaten defender. Each slide tires him and leaves the far side thinner for long kicks.
* **Channel Press** (Blitz Pack, Keeper Hunt) sends more rushers and moves a box defender to the wide side to deny the near outlet. Interior runs and a kick across the field beat it.
* **Transition Net** (Rotation, Drift) is a standing assignment rather than a snap call. Interception returns against the team are shorter and its line changes during a live turnover are caught out less often; it blocks less on its own returns.
* **Cross Rush** (Blitz Pack, Chaos) twists two rushers. When the two blockers in front of them pass them off cleanly the rush is late; when they do not, one comes through free. The draw lane opens either way.
* **Set Breaker** (Fortress, Swarm, Chaos) watches what this offense ran after each kind of play earlier in the game and, on later downs, commits to the most likely next one. It never sees the call; when the offense breaks its pattern everything else gains a little more.

**Defensive personnel.** At each dead ball the defensive coordinator can change who is on the field, the way football's nickel and dime do. Every group includes a Wide Monitor and a Rover. The other slots are Base (5 linemen, 4 backs, 2 Deep Ends), Nickel (4, 5, 2), Dime (3, 6, 2), Goal line (6, 3, 2), 3 4 (3, 6, 2 with two edge backs who rush or drop at the snap), Single high (5, 5, 1) and Prevent (4, 4, 3). The situation picks the group (5th and long, a short late down, a late lead, an early down against a lateral offense), and an adaptable coordinator changes more often than a stubborn one. The extra back is the rest of the midfield line first, then a listed Seagull, then the best fit on the bench. A team changing on the fly after a live turnover keeps its base group. A personnel change gives the officials a substitution to watch, so Illegal Substitution and Too Many Men on Field are more likely on that snap.

What the change does on the field: the box holds fewer or more defenders, so an inside run gains more against a light box and less against a heavy one; extra backs make each side harder to attack and fewer make it easier; more cover players make a kick pass harder to complete, while the Wide Monitor takes the deep assignment. The offense's play caller sees the personnel and leans toward inside runs against a light box and over the top against a heavy one. The 3 4 shows the dime's numbers, so the play caller answers it like a dime, and when its edge backs rush the box is back to full strength.

Four defensive schemes ship with personnel:

* **Pack Line** (Drift, Fortress, Lockdown), from Tony Bennett's Virginia basketball teams. Between midfield and its own 30 the defense packs inside a depth line at the 30: a gain that runs into the pack loses part of what it gains past the line, and nobody rushes the kicker. It dares the offense to snap kick from 35 to 45 yards.
* **Monster** (Rotation, Swarm, Lockdown), the old college rover. One defender, a listed Seagull if there is one, plays the wide side of the field every snap and is the likely tackler and cover man there. The backside is a man shorter.
* **Triangle and Two** (Shadow, Lockdown, Chaos). The two best cover players mark the Viper and the Zeroback and everyone else plays zone. When a Seagull reports as the Viper, the coordinator has to make the new match at the dead ball, and a slow one leaves the new Viper unmarked for that snap.
* **Blanket** (Fortress, Drift, Swarm), from the Tyrone and Donegal Gaelic football teams, built with a heavy box: six or more in the box, the Deep Ends and one back deep, and longer returns on its own interceptions. The sides are thin.

**The Twist** is a run first offense built on the movement of Chubby Checker's dance: the feet stay planted while the hips turn. The Zeroback shows each play to one side of the field, usually the wide side, and the next Twist call shows the other side. The defender on the show side moves with it or holds his ground; a pressing front bites more often, a front standing off the line less, and a quick Zeroback sells it better against a defender who reads it slowly. A defender who bites is out of the play when the call goes the other way. Every Twist call keeps the ball secure: at most one lateral, never a chain. The play caller leans on these calls by who is on the field (a running Zeroback likes the dive and the offload, a kicking Zeroback the shot and the kick, a distributor the kick and the offload), by the yards a down still needed to reach 20, by where the ball is, by the score late in the game and by both teams' legs. A tired offense stops offloading, and a tired defense gets more cutbacks and offloads.

* **Twist Dive** (Ground Control, Ball Control, Mousetrap, Ironclad, Six Shooter, Balanced) runs a planted inside run. When the defense moves with the show, the Halfback cuts back the other way. A stacked box gets a power push on short yardage and a bounce to the weak side otherwise.
* **Twist Kick** (Slick 'n Slide, East Coast, Boot Raid, Mousetrap, Ghost, Balanced) turns the coverage with motion and kicks to the far side when it turns: a territory kick into open grass with the chain far away and the ball in its own half, a quick kick into the corridor otherwise. A blitz gets the quick outlet, and a coverage that does not turn sees an inside run instead.
* **Twist Shot** (Six Shooter, Boot Raid, Ball Control, Ground Control, Balanced) works inside snap kick range. On the setup downs it keeps the ball between the hashes with a planted run, cuts back when the rush chases the show, and pitches once away from a blitz. On 4th and 5th down a practiced Twist Shot with a kicking or dual threat Zeroback takes the snap kick a little sooner. On the kick itself the Zeroback shows a carry first, and rushers who stop to play it arrive late, which takes part of the pressure off the kick. It never changes how far a kicker can kick or how accurate the kick is off the boot. Computer coordinators at schools that go to kick mode readily, Six Shooter and Boot Raid above all, are the most likely to install it.
* **Twist Offload** (Ball Control, Ground Control, Stampede, Slick 'n Slide, Ironclad, Balanced) carries into the tackle. When the tackler commits to the Zeroback, one lateral goes to the fresher of the Halfback and the Viper; when he waits, or the offense is tired, the Zeroback keeps it.

**The Hi-Top Fade** is a layered defense with a high top and tight sides. The hi-top layer stands up off the line to contest the high ball. The fade layer holds its gaps and edges instead of chasing. Both calls send fewer rushers.

* **Hi-Top Fade** (Drift, Lockdown, Rotation, Shadow, Keeper Hunt) is the early down call against an offense that kicks a lot or kicks deep, or when the defense is tired. Territory kicks and bombs are completed less often and intercepted more, breakaways are rarer, and edge runs, counters and lateral chains are held. Its defenders bite on a Twist show less often, and its tacklers tire about a quarter more slowly at full practice.
* **Hi-Top Lid** (Lockdown, Drift, Keeper Hunt, Rotation) is the call for 3rd down and later inside snap kick range. The lid on the long kick passes is higher still.
* Either call, once practiced, is a standing assignment on snap kicks: the high layer contains the kick lane without a blitz, which adds pressure to the kick and holds the rushers in their lanes against a Twist Shot's show.
* The cost of both is the run game. Standing off the line gives straight inside runs more room, and more again on short yardage of 4 yards or fewer. The Lid gives up more than the Fade.

See the [quick start](QUICKSTART.md#build-a-custom-playbook) and [package catalog](docs/playbook_packages/INVENTORY.md).

## The simulation today

The engine resolves individual plays with actual participating players, six-down possession, legal kicks and returns, defensive commitments, line changes, injuries and officiating. Weather evolves by period and affects the field and kicking conditions. The engine tracks the ball across the width of the field as well as down it. Each play attacks a side, and the defense splits its players between the short side, the box and the wide side, so room and numbers on the attacked side shape the gain and decide who makes the tackle. A defense that sees an offense keep going to one side moves a player there, and the offense reads that. Kicks from a hash see a narrower target than kicks from the middle, and a punt caught near the sideline is harder to return. The college dynasty connects recruiting, high-school competition, transfers, development, contracts, coaching careers and installed playbooks. Professional, WVL and international games use the full engine; high-school games, title games included, use a fitted quicker model, so advancing to the offseason takes seconds, not minutes.

The college Analytics tab opens thirteen views including player and team leaderboards, all scoring channels, expected points, decision value, Delta and bonus context, DTW, play and drive finders, comparisons and a glossary. Group plays by school, down or field zone; inspect individual records and export CSV. State-value and decision estimates are experimental and use supported held-out observations. The existing published EPA and DTW remain separate.

To share a sim run with an AI agent or a notebook, use the season digest: one short page of league numbers, analytics and coaching decisions with links to every table. It is at the top of each season page and on the season's Export tab.

**Documentation status:** November 28, 2026. The [development plan](docs/DEVELOPMENT_PLAN.md) tracks deployment and national validation.

---

## Where This Started

It started with a Reddit thread.

Someone in r/CFB posted a hypothetical: *[What if the entire 1894 Yale team came back to life and played a modern college football team?](https://www.reddit.com/r/CFB/comments/1r4qgd3/what_if_the_entire_1894_yale_team_came_back_to/)* The discussion spiraled into something more interesting than the original question — if early football teams played under rules closer to their own era, no forward pass, heavier emphasis on kicking, no specialized roles, what would a *modern* version of that game actually look like?

That question is Viperball.

**Viperball** is a gridiron football code designed for speed, tactical kicking, and lateral ball movement. It is the primary sport of the **Collegiate Viperball League (CVL)**, a 344 team women's collegiate athletic conference system across the United States, in 30 conferences of 8 to 20 programs.

The sport evolved from early American football's pre-forward-pass era, retaining the centrality of kicking, two-way play, and lateral ball handling while developing its own modern strategic identity. Viperball uses a Canadian football (CFL-spec) ball, employs no forward passing of any kind, and features a distinctive multi-channel scoring system.

## Contents

1. [Overview](#overview)
2. [The Field](#the-field)
3. [Game Structure](#game-structure)
4. [Downs and Possession](#downs-and-possession)
5. [Movement of the Ball](#movement-of-the-ball)
6. [Scoring](#scoring)
7. [Positions](#positions)
8. [Kicking](#kicking)
9. [The Lateral Game](#the-lateral-game)
10. [Fumbles and Turnovers](#fumbles-and-turnovers)
11. [Out of Bounds](#out-of-bounds)
12. [Formations and Motion](#formations-and-motion)
13. [Tackling and Player Safety](#tackling-and-player-safety)
14. [Special Teams and Restarts](#special-teams-and-restarts)
15. [Penalties](#penalties)
16. [Officials](#officials)
17. [Overtime](#overtime)
18. [Weather](#weather)
19. [Game Day](#game-day)
20. [League Format](#league-format)
21. [Team Styles](#team-styles)
22. [Series Stats](#series-stats)
23. [Coaching Staffs and Team Installation](#coaching-staffs-and-team-installation)
24. [Roster and Substitution Rules](#roster-and-substitution-rules)
25. [Biscuit](#biscuit)
26. [Glossary](#glossary)

---

## Overview

Viperball is played between two teams of 13 players on a 100-yard field. The objective is to advance the ball into the opposing team's end zone or score through kicking. There is no forward pass. The ball is advanced by running, lateral passing (backward or sideways), and kick passing (a kicked ball to a teammate downfield). Kicking is both an offensive weapon and a scoring method — teams routinely score by drop-kicking the ball through the uprights during live play.

Points come from touchdowns, discounts, snap kicks, interception free kicks, field goals, safeties, pindowns, and bells. How much a game scores comes from the rules and the players. The sport rewards versatile athletes who can run, kick, catch, and tackle — most players contribute on both sides of the ball.

### Design Heritage

Viperball occupies a distinct place in the gridiron family. It shares field dimensions and down-based possession with American and Canadian football, but its prohibition of the forward pass and emphasis on live-ball kicking give it a rhythm closer to rugby union's kicking game or Australian rules football's contested ball. The sport was intentionally developed to reward technical proficiency, lateral coordination, and endurance — qualities common in elite women's athletics across soccer, rugby sevens, and track.

### The Ball

The official game ball is a **CFL-spec Canadian football**:

- **Circumference:** 12⅞ to 13⅛ inches (short axis); 27¾ to 28¼ inches (long axis)
- **Weight:** 14 to 15 ounces
- **Inflation:** 12.5 to 13.5 psi

The Canadian football's slightly rounder profile compared to an American football improves drop-kick accuracy and bounce predictability, both of which are central to Viperball strategy.

---

## The Field

The playing surface is a standard 100-yard gridiron:

- **Playing field:** 100 yards, goal line to goal line
- **End zones:** 10 yards deep at each end
- **Width:** 53⅓ yards
- **Yard lines** marked every 5 yards, numbered every 10 from each goal line to midfield
- **Hash marks** at standard NCAA spacing, 20 yards in from each sideline
- **Goal posts** on the end line at the back of each end zone, centered across the field. Viperball uses Gaelic football's H posts:
  - Uprights 6.5 meters (21 feet 4 inches) apart, inside to inside. College football posts are 18 feet 6 inches apart.
  - Crossbar 2.5 meters (8 feet 2 inches) above the ground. College football's is 10 feet.
  - Uprights at least 7 meters (23 feet) tall.
  - A kick scores when the whole ball passes between the uprights and over the crossbar. Above the top of the uprights, the posts count as running straight up. There is no net and nothing scores under the crossbar.
  - Wider uprights catch kicks that would slide past college posts, and the lower crossbar catches some that would come up short. The gain grows with distance, because long kicks spread wider and fall lower.

Apart from the goal posts, the field is identical to a standard American college football field. No additional markings are required.

Every snap is spotted on or between the hashes. A ball downed outside a hash is spotted on that hash. From a hash, the side of the field nearer the sideline is the short side (the boundary) and the other side is the wide side (the field side).

---

## Game Structure

### Quarters and Halftime

A regulation game consists of **four 10-minute quarters** (a 40-minute game) with a running game clock:

- **1st and 2nd quarters** make up the first half
- **Halftime** interval between the 2nd and 3rd quarters
- **3rd and 4th quarters** make up the second half

### The Clock

The game clock runs continuously with the following exceptions:

- **Scoring plays** — clock stops until the subsequent restart
- **Out of bounds** — clock stops (final 2 minutes of each half only)
- **Timeouts**: each team has 6 timeouts per game to use in either half. Each overtime period gives 1 fresh timeout, and timeouts left from regulation do not carry into overtime
- **3-minute warning** — the clock stops once in each half when it crosses three minutes remaining
- **Penalties** — clock stops during enforcement
- **Injuries** — clock stops; team charged a timeout if injury occurs in final 2 minutes of a half
- **Official reviews** — clock stops

The offense has 40 seconds to snap. Delay of game is a 5 yard penalty and the down is replayed.

### Replay Review

Replay review is used in college games. Professional games keep their own coach's challenge: each team has 3 a game for the spot of the ball, a turnover on downs, a fumble or interception ruling, a catch on a kick pass, or a short touchdown, never a penalty; a failed challenge costs a timeout, and inside the 3 minute warning the booth corrects a bad spot. High school games have no review, and their calls stand.

**The booth.** A replay official reviews every score, every turnover and every ejection foul. A wrong ruling on the field (a runner ruled down short of the goal line, a fumble ruled down by contact, a kick ruled no good) is reversed, so the result stands as it happened. Inside the 3 minute warning of each half, and of each overtime period, the booth also reviews every flag thrown during or after a play and every spot; coaches do not challenge there.

**The coach's challenge.** Elsewhere, each team has 3 challenges per game. A coach may challenge a flag thrown during or after a play, or the spot of the ball. A flag before the snap and a foul that was not called cannot be challenged. A team needs a timeout left to challenge, and a challenge that fails costs it that timeout.

**What replay can show.** A review reverses only a call the officials got wrong, and only when the video shows it. Fouls in plain view (procedure, illegal kicks and laterals) show almost every time; safety fouls usually; coverage contact and conduct often; holding and illegal blocks inside the line rarely, so a bad holding flag often stands. A wrong spot shows most of the time. A flag picked up on review comes off the board and the play stands as it ran.

**Who reads the replay.** The head coach decides whether to challenge, on the word of her strength and conditioning coach, who watches the sideline replay. The S&C coach's replay judgment rating sets how well she reads it. Every staff believes its own eye, so a poor one is sure of calls she has wrong and challenges too often, and a sharp one challenges less and wins more. How much the call matters (its yards, a first down, points taken off the board, a close score late) lowers the bar to challenge.

### Coin Toss

The visiting team calls the coin toss. The winner chooses to receive, kick, or defer to the second half. The loser selects which end of the field to defend. In the simulation the winner always defers, so the loser gets the ball first and the winner gets it to start the third quarter; the loser takes the end that puts the first quarter wind at her back.

---

## Downs and Possession

Viperball uses a **6-down, 20-yard** system.

When a team takes possession of the ball, it has **six downs (plays) to advance the ball 20 yards**. If the team gains 20 or more yards from its starting field position, it earns a new set of six downs. This continues until the team scores, turns the ball over, or punts.

### Key Differences from American Football

| | American Football | Viperball |
|---|---|---|
| Downs | 4 | 6 |
| Yards to gain | 10 | 20 |
| Forward pass | Yes | No |
| Aerial game | Forward pass | Kick pass |

The 6-down/20-yard structure gives offenses more plays to work with but demands more total yardage per series. This creates longer, more sustained drives where fatigue becomes a genuine tactical factor. Teams cannot rely on a single explosive play to move the chains — they must string together consistent gains or use the kicking game strategically.

### Turnover on Downs

If a team fails to gain 20 yards in six downs, the opposing team takes possession at the spot of the ball and starts a fresh series: 1st and 20.

### 7th Down Flags

An optional rule, set when a season or dynasty is created and off by default. Each team gets two flags a game. When a 6th down play comes up short, a team holding a flag can throw it and play the down again, a 7th down, from the new spot with the yards still to go. If that falls short too, it can throw its second flag for an 8th down. A team that throws no flag hands over the ball as usual. Flags are not used in overtime.

Every down bought with a flag is untimed: the clock freezes where it was when the 6th down play ended and restarts at the next snap, so a flag can never be used to run out the clock. A flag thrown on a play that runs out the clock at the end of a half buys one more snap at 0:00. A touchdown or a kick on that snap counts; a first down does not buy another snap, and a turnover ends the half or the game. If that 7th down fails, a team holding its second flag can throw it for an 8th down at 0:00.

Head coaches spend flags the way they coach. Each weighs what keeping the ball is worth now, measured as her chance to win, against what the flag could be worth later in the game; in a blowout the flag is worth nothing and stays in her pocket, and at 0:00 she throws it whenever one more snap could change the result. Her own traits set how high the bar is. An aggressive, risk taking coach goes for it on 6th down in the other team's territory whenever she holds a flag. A cautious coach keeps 6th down as it was and saves her flags to stop the other team getting the ball in her half or to hold a lead late. A coach who leans toward kicking points spends hers to get one more snap toward snap kick range. A strong clock manager saves hers for the fourth quarter. Every coach plays 6th down like 5th in the red zone late in a one score game if she holds a flag, and most would rather keep their second flag than spend it on an 8th down. The box score counts the flags each team threw.

### Elects

An optional rule, set when a season or dynasty is created and off by default. A team that is tied or trailing when it is due the ball at its Delta spot can elect to take a punt instead. There is no limit: it can elect every time it is due the ball and is not ahead. A team in the lead cannot elect. The opening possession, the start of the second half and overtime keep their fixed restarts.

The other team punts from its own 20. It is a free kick: no rush, no block and no fake, and the punter picks her own delivery (spiral, drop punt or rugby punt). The return, muffs, loose balls, bells, pindowns and returns for a discount all follow the normal punt rules. The clock starts when the receiving team first touches the ball.

A punt out of bounds is an infraction, and the receiving team chooses the penalty: its Delta spot plus 12 yards, or a re-kick from the kicking team's own 10. A second out of bounds on the same restart, on the re-kick, puts the receiving team at its Delta spot plus 24 yards. This is its own provision, apart from the 5 yard free kick out of bounds penalty. Kicking out of bounds stays legal, so a kicking team can still choose it, but the re-kick means it can no longer keep the ball away from a dangerous returner for 12 yards. A punt can also go out by accident, more often with a poor placement punter, in wind or in rain, and the same choice follows.

**How coaches use it.** A punt from the 20 is worth about a start at the receiving team's own 31 once lost muffs (about 1 in 28) and returns for a discount (about 1 in 37) are counted, against returns that average the own 33. Since the Delta spot moves up a yard for every point of deficit, an elect is worth about 11 yards to a tied team and nothing to a team down 11. Each head coach wants a different gain before she elects, from 4 yards under her Delta spot for a gambler to 10 yards over it for a careful coach who guards the ball, 2 for the average, read from her turnover caution, risk tolerance and aggression. Her returner, the other team's punter and her own game management move her read. In the last five minutes she decides on the chance to win, and in the last minute of the first half on points, counting that a drive with little clock left is worth less than a full one while a return needs no time. The kicking team answers the same way. A discount on the return is 6 points, so a return alone cannot save a team down 7 or more at the end.

In 800 games with the rule and 800 without, comebacks and close games stayed within the noise of the sample and scoring rose about 1.7 points a team, with about three and a half elects a game. Game pages show each team's elects, punts returned and out of bounds infractions. The elect punt is a play in the play by play, marked ELECT, and an out of bounds infraction counts in the kicking team's penalties and penalty yards. The coach's charts page under Tools shows when the numbers say to elect, and what to call on 6th down.

### When Teams Kick

A snap kick is legal on any down. It is a shot at goal from open play, in the spirit of Australian rules and Gaelic football. Because a missed snap kick on downs 1 through 5 keeps the ball (see [Missed Snap Kicks](#missed-snap-kicks)), coaches follow a simple logic:

- **Downs 1 through 3:** advance the ball and chase the 9-point touchdown. The exception is late in a half: in the last two minutes, a team in range takes the shot on any down when the points matter.
- **4th down:** snap kick only when the drive has stalled, the first down is far away, and the kicker is in range.
- **5th down:** the natural snap kicking down. A miss still leaves 6th down for a second try.
- **Field goals wait for 6th down.** Before 6th down a team keeps driving and saves the tee for the last down. The exception is late in a half: in the last three minutes before halftime, the last five minutes of the game and overtime, a stalled team in range can take the field goal on 4th or 5th down.
- **6th down:** the last chance. A miss here is a turnover, so a team kicks, punts, or goes for it. The coach weighs the snap kick and the field goal each on its own, by the points each is worth after the make chance and what the other team does with the ball next, against the punt and going for it. Most teams take the surer field goal over a snap kick. Late in a game the head coach also weighs each option by what it does to the chance to win, so a trailing team almost never punts once the clock is short (see Game day management).

A field goal is the answer when a drive stalls outside snap kick range. Off a tee the ball carries farther than a drop kick, so a team that cannot get close enough for its snap kicker still puts 3 points on the board on 6th down, or on 4th or 5th down late in a half.

**Stalled drives.** Defenses tighten as a series wears on. On 4th, 5th and 6th down the defense has a growing chance to stop a play short, and a better defense against a weaker offense stops more. A series that stalls ends on 6th down in a kick, a punt or a try that fails. On 6th down a coach goes by how often a try really converts: a little under half the time from 1 yard, about a third from 2 to 7 yards, about a quarter from 8 to 12 yards, under one in five from 13 to 19 yards and one in ten from farther. Inside its own 30, a team punts on 6th down far more often than it goes for it.

Near the goal line, teams keep driving for the touchdown. Late in a game, a team does not take a kick that cannot tie or win when no possession would be left for the rest of the points.

How soon a team kicks depends on its offense. Kick first offenses such as Boot Raid and Six Shooter take the shot earlier and from longer. Touchdown first offenses, Ground Control above all, keep driving on 4th down, need a longer 5th down before they kick, and go for it on 6th down with short yardage, more often inside the 25. Each offense also has its own appetite for going for it on 6th down instead of punting, and field position offenses such as Ironclad punt from farther up the field.

---

## Movement of the Ball

There are three legal methods of advancing the ball in Viperball:

### 1. Running

The ball carrier may run in any direction. Standard running plays include dives, power runs, sweeps, counters, draws, and option plays. The Zeroback (see [Positions](#positions)) is the primary ball handler, but any player may carry the ball.

Option plays are read live. On a dive option the Zeroback reads one defender: if that defender takes her, she gives to the diving back; if the defender takes the back, she keeps. On a speed or sweep option she keeps or pitches the same way. A Zeroback with more awareness than the defender reads it right more often, and some offenses train the read more than others. Kicking and distributing Zerobacks do not read; they hand off or pitch on the call.

### 2. Lateral Passing

A player may throw, toss, or hand the ball to a teammate who is **beside or behind** them. There is no limit to the number of lateral passes on a single play. A lateral that travels forward, even slightly, is an **Illegal Forward Lateral** (5 yards, loss of down).

Lateral passing is the primary method of distributing the ball to playmakers in space. Some offenses build their entire identity around lateral chains of 3, 4 or even 5 passes on a single play. Laterals are passed the way rugby union and league pass: one pass in good hands is safe, and the risk builds a little with each exchange in the chain.

A lateral that is dropped or not caught is a **live ball** — either team may recover it.

### 3. Kick Passing

A kick pass is a **kicked ball intended for a teammate downfield**. The kicker (typically the Zeroback) punts or drop-kicks the ball toward a receiver, who catches it and continues play. The ball is live until caught, meaning:

- If the intended receiver catches the ball, play continues — they may run, lateral, or kick again
- If a defender catches the ball, it is an **interception** — possession changes immediately and the defender may return the ball
- If the ball hits the ground without being caught, it is an **incomplete kick pass** — the ball is dead at the spot where it lands, and the offense retains possession but loses the down

Kick passing functions as Viperball's aerial game. It fills the strategic role that the forward pass occupies in American football, but with distinct characteristics: the ball takes longer to arrive, receivers have more time to find space, and the kicking team's coverage must react to a bouncing ball rather than a spiral.

**Yards after catch (YAC)** on kick passes tends to be high because receivers catch the ball in open space rather than in traffic.

---

## Scoring

Viperball awards points for the following:

| Score | Points | How |
|---|---|---|
| **Touchdown (TD)** | **9** | Carrying or kicking the ball into the opponent's end zone on offense (any return touchdown is a discount instead) |
| **Discount (DTD)** | **6** | Any return touchdown: an interception, a punt, a missed kick or a blocked kick returned all the way (see [Interceptions](#interceptions)) |
| **Snap Kick (DK)** | **5** | Drop-kicking the ball through the uprights during live play |
| **Interception free kick** | **5** | An unopposed snap kick after an interception mark (see [Interceptions](#interceptions)) |
| **Field Goal (PK)** | **3** | Place-kicking the ball through the uprights from scrimmage |
| **Safety** | **2** | Tackling the ball carrier in their own end zone, or the offense committing a foul in their own end zone |
| **Pindown** | **1** | A punt, missed snap kick, or missed field goal goes into the end zone and the receiving team does not return it out (see [Pindown](#pindown)) |
| **Bell** | **0.5** | Recovering a loose ball — fumble, muff, or bouncing kick (see [Bell](#bell)) |

There are **no extra point attempts or conversion plays** after touchdowns. The 9-point touchdown is a terminal score — after a TD, play restarts with the opposing team receiving.

### Why 9 Points for a Touchdown?

The 9-point touchdown is Viperball's most significant departure from other gridiron codes. By making a touchdown worth nearly twice a snap kick (5 points), the scoring system creates a natural risk/reward calculation: teams in scoring range must decide whether to take the guaranteed 5 points from a snap kick or push for the 9-point touchdown. This tension — kick or drive? — is the central strategic question in Viperball and is present on virtually every possession that crosses midfield.

### The Snap Kick

The snap kick (also called a **drop kick** or **DK**) is the signature scoring play of Viperball. The kicker drops the ball, lets it bounce once, and kicks it through the uprights — all during live play, without a holder or set piece. It can be attempted from anywhere on the field at any time during a possession.

In practice, a typical starting kicker makes about 42 percent from close in and about one in four from 35 yards, and elite kickers stay dangerous out to 45 yards. Long misses may be fielded and returned by the defense (see [Missed Snap Kicks](#missed-snap-kicks)).

Snap kicks are to Viperball what the three-pointer is to basketball — the premium scoring play that defines offensive philosophy. Teams with elite kickers build their entire offense around reaching snap kick range (roughly the opponent's 40-yard line), while teams without a kicking specialist may prefer to grind for touchdowns.

### The Field Goal

A field goal (also called a **place kick** or **PK**) is a standard set-piece kick from scrimmage using a holder. It is worth 3 points. Place kicks are accurate at longer range than snap kicks — teams have successfully converted place kicks from beyond 60 yards — but they require stopping play to set up the kick, which means they cannot be used opportunistically the way snap kicks can.

The maximum practical range for a place kick in the CVL is approximately **71 yards**, though attempts beyond 55 yards are low-percentage.

Teams typically attempt place kicks when:
- They are outside reliable snap kick range but within field goal distance
- They want the higher accuracy of a placed ball vs. a drop kick
- The situation calls for guaranteed points rather than the risk of a longer drive

### Pindown

A pindown is worth **1 point** and is awarded to the kicking team when a punt, a missed snap kick, or a missed field goal goes into the end zone and the receiving team cannot return it out. The receiving team then takes possession at its own 25-yard line. A receiving team that does return the ball out of its end zone starts where the return ends, and no point is scored. Pindowns come most often from punts aimed at the corner of the end zone.

The pindown is Viperball's equivalent of the **rouge** or **single** in Canadian football — a field-position score that rewards directional kicking. Teams that specialize in territorial offense (notably those running the **Rouge Hunt** scheme) actively hunt pindowns as a scoring strategy, treating punts as offensive weapons rather than concessions.

A team that earns 4–6 pindowns in a game has added 4–6 points to its total without ever crossing midfield on offense. In close games, pindowns are often the margin of victory.

### Bell

A bell is worth **0.5 points** and is awarded when a team recovers a loose ball. This includes:

- Fumble recoveries
- Muffed punt recoveries
- Recovery of a bouncing or blocked kick

Play continues after a bell is awarded — the recovering team maintains possession and may advance the ball. The bell is a **live-ball score**: the half-point is added to the scoreboard immediately upon recovery, and the play continues.

The bell rewards aggressive, opportunistic defense. A team that forces 6 fumble recoveries in a game earns 3 additional points from bells alone. Combined with the field position advantage of the recovery, bells create compounding value from turnovers.

### Scoring Context

The multi-channel system means games are rarely decided by a single type of play. A team can fall behind on touchdowns but stay competitive through relentless kicking and field position — or vice versa.

---

## Positions

Viperball uses **13 players per side** on ordinary snaps.

### Offensive Positions

**Concierge (CC)** is the center. She starts every ordinary snap with the ball and delivers it to the Zeroback or another legal recipient. She blocks inside, protects the kicker, and opens rushing lanes. She cannot receive a kick pass while playing Concierge. The S&C coach oversees her line work and rotation. Her archetypes are Anchor, Technician and Road Grader.

The other new offensive slot is chosen before the snap. The **Upback (UB)** lines up in the backfield and can share the field with a Halfback. She lead blocks, protects the Zeroback, runs inside and offers a short outlet. Her archetypes are Lead Blocker, Power Back, Receiving Back and Protector. The **Split End (SE)** lines up wide near the line, stretches the defense and is a downfield receiving threat. Her archetypes are Deep Threat, Possession Receiver, Route Specialist and Contested Catch Specialist. Both can run, take kick passes and join lateral chains.

| Offensive scheme | Upback | Split End |
|---|---:|---:|
| Ground Control | 85% | 15% |
| Stampede | 80% | 20% |
| Ball Control | 75% | 25% |
| Slick N Slide | 60% | 40% |
| Balanced | 50% | 50% |
| Chain Gang | 45% | 55% |
| Six Shooter | 40% | 60% |
| Mismatch | 35% | 65% |
| East Coast | 30% | 70% |
| Ghost | 25% | 75% |
| Boot Raid | 20% | 80% |
| Quick Strike | 15% | 85% |
| Shock and Awe | 10% | 90% |

These are starting preferences. Coordinators adjust for down and distance, field position, the opponent, the head coach's objective and the players available to take the snap.

**Zeroback (ZB)** — The most important player on the field. The Zeroback lines up behind the offensive line and receives the snap. They are simultaneously the primary ball carrier, the team's kicker (for snap kicks and kick passes), and the lateral chain initiator. The name "Zeroback" reflects their position at the zero point of the offense — everything flows through them.

Zerobacks are classified by playing style:
- **Kicking ZB** — Primary threat is the snap kick. Rarely carries the ball; instead, reaches kicking range and fires. An elite Kicking ZB may attempt 6–8 snap kicks per game.
- **Running ZB** — Primary ball carrier who forces defenses to commit to the run. Less accurate kicker. Generates touchdowns through sustained drives.
- **Dual-Threat ZB** — Balanced runner and kicker with no clear defensive answer. The most common type.
- **Distributor ZB** — Gets playmakers the ball in space through lateral chains rather than running themselves. Orchestrates rather than executes.

**Viper (VP)** — A versatile skill player who lines up in various positions and moves before the snap. The Viper is Viperball's answer to the slot receiver — a mismatch creator who can line up anywhere and exploit defensive confusion. The Viper position is unique to Viperball.

Viper archetypes:
- **Receiving Viper** — Chain target in space, creates mismatches against slower defenders
- **Power Viper** — Short-yardage specialist and lead blocker
- **Decoy Viper** — Draws coverage and creates space for others through pre-snap motion
- **Hybrid Viper** — Competent at everything, defensive nightmare to game-plan against

**Flankers (Halfback, Wingback, Slotback)** — The supporting skill players. Flankers line up on the edges and in the backfield, serving as lateral chain targets, perimeter runners, and kick return specialists. Flanker archetypes:
- **Speed Flanker** — Breakaway threat on perimeter plays
- **Power Flanker** — Yards after contact, inside running, chain extensions
- **Elusive Flanker** — Missed-tackle generator in the open field
- **Reliable Flanker** — Low fumble rate, clock-control specialist
- **Diving Wing** — Kick-block specialist who times the kicker's release (see [Blocked Kicks](#blocked-kicks))

**Offensive Line (OL)** — Five linemen who block for the ball carrier and protect the Zeroback during kick passes and snap kicks. Offensive linemen are credited with **blocks** on positive-yardage run plays and **pancake blocks** on explosive gains.

### Defensive Positions

The base defense is five linemen, four defensive backs, two Deep Ends, a Wide Monitor and a Rover. The coordinator can change the mix of linemen, backs and Deep Ends around the two mandatory assignments.

**Wide Monitor (WM)** starts at least 15 yards behind the line of scrimmage. When the goal line is closer, she starts at the goal line. After the snap she can close on the ball or help across the field. She covers deep kick passes, contests the Split End's deep release, pursues breakaways and can claim an interception mark. Her archetypes are Ball Hawk, Lockdown, Sweeper and Playmaker.

**Rover (RV)** has no fixed starting depth. She can contain a run, track supporting runners, cover the intermediate field, spy the carrier or join a pressure call. She lines up closer to the front against an Upback and helps in intermediate coverage against a Split End. Her archetypes are Run Stopper, Pursuit Specialist, Coverage Rover and Disruptor.

**Defensive Line (DL)** — The front line of the defense. DL players rush the Zeroback, stuff the run, and generate tackles for loss, sacks, and hurries.

Defensive line archetypes, read from the line play ratings below:
- **Edge Rusher**: A technique rusher who wins around the corner with hands and bend
- **Power Rusher**: Drives the blocker straight back into the kicker
- **Run Stuffer**: Holds the gap and meets runners in the backfield
- **Two Way Lineman**: Rushes and stops the run about equally well

Offensive line archetypes: **Pass Protector** (keeps rushers off the kicker), **Road Grader** (moves defenders off the ball on runs) and **Balanced Lineman**.

### Thirteen a Side Role Ratings

Each new role has core ratings, which always show, and secondary ratings, which shape her archetype. The role table uses football terms; each reads from ratings every player already has.

| Term | Ratings it reads |
|---|---|
| Strength, Trucking | power |
| Blocking | run block and pass block |
| Protection | pass block |
| Balance | power and agility |
| Technique, the Concierge's snap craft | hands and awareness |
| Snap Accuracy, Hands, Receiving, Jumping | hands |
| Carrying | hands (ball security) and power |
| Pursuit | speed and tackling |
| Coverage | awareness and agility |
| Block Shedding | run stop and pass rush strength |
| Acceleration | agility |
| Route Craft | awareness |
| Lateral Vision | lateral skill |
| Contested Catch | hands and power |
| Kicking | kicking and kick accuracy |

| Role | Core | Secondary |
|---|---|---|
| Concierge | Strength, Blocking, Awareness, Balance, Technique | Snap Accuracy, Stamina |
| Wide Monitor | Hands, Speed, Agility, Awareness | Kicking, Jumping, Pursuit |
| Rover | Tackling, Awareness, Pursuit, Agility, Coverage | Block Shedding, Strength, Speed, Stamina |
| Upback | Strength, Blocking, Balance, Awareness, Carrying | Hands, Protection, Trucking |
| Split End | Speed, Acceleration, Hands, Agility, Receiving | Contested Catch, Route Craft, Lateral Vision |

A role's overall is 80 percent its core ratings and 20 percent its secondary ratings, each term weighted equally. Position fit, scouting, recruiting and development read the same weights. Each archetype peaks in two or three of these terms: Anchor (Strength, Balance, Awareness), Technician (Technique, Awareness), Road Grader (Strength, Blocking); Ball Hawk (Hands, Awareness), Lockdown (Speed, Agility, Awareness), Sweeper (Awareness, Pursuit, Speed), Playmaker (Hands, Agility, Kicking); Run Stopper (Tackling, Awareness, Block Shedding), Pursuit Specialist (Pursuit, Speed, Agility), Coverage Rover (Coverage, Agility, Awareness), Disruptor (Agility, Pursuit, Tackling); Lead Blocker (Blocking, Awareness, Balance), Power Back (Carrying, Strength, Balance), Receiving Back (Hands, Awareness, Carrying), Protector (Blocking, Strength, Protection); Deep Threat (Speed, Acceleration, Hands), Possession Receiver (Hands, Awareness, Agility), Route Specialist (Agility, Acceleration, Awareness), Contested Catch Specialist (Hands, Balance, Receiving). A player gets the archetype whose peaks stand out most, compared on the average.

**Bad snaps.** On a snap kick, field goal or punt the snap can go wrong. The chance is about 1 percent for a Concierge with Technique 50, falling to 0.3 percent for the best and rising to 3 percent for the worst; fatigue counts against her, and a team with no Concierge on the field snaps as if she were 40. A bad snap is a fourth way for a snap kick to miss; it leaves a field goal less than half as likely; and it gives the rush an extra beat on a punt, so many more are blocked. The play by play notes it.

The Concierge and the Wide Monitor are never listed as Seagulls; the Rover and the Split End can be.

### Line Play Ratings

Every player has five line play ratings on the same scale as her other ratings (a typical player is about 35, a star 60 or more):

- **Pass rush technique** — beating a blocker with hands, moves and bend.
- **Pass rush strength** — driving a blocker back into the kicker. A rusher is as good as the better of her two rush ratings, with the other helping a little, so a pure technique rusher and a pure power rusher can both be elite.
- **Run stop** — holding a gap, shedding a block and getting into the backfield.
- **Pass block** — keeping a rusher off the kicker.
- **Run block** — moving a defender off the ball on a run.

Tackling still finishes a play and awareness still reads it. Defensive linemen are strongest at the first three and offensive linemen at the last two; backs have modest blocking and Deep Ends some run stop. Players who came from an older save or a team file get their line ratings worked out from their position, archetype and other ratings, the same way every time, with a personal touch so some players stand out. Line ratings grow in the offseason with the rest, fastest for the skills of a player's own position, and count in a lineman's overall.

**How they decide plays.** The sack contest sets the rushers' pass rush (the best rusher counts most) against the pass block of the line in front of them, and the gap is squared, so an elite rusher against a weak line gets home far more often than an even matchup. The backfield stop on a run sets the run stop of the front and of the player who meets the runner against the run block of the line and the runner, on top of the read and the school's run fit. A team with the players gets more sacks and more stops; a weak front gets run over.

**Disruption.** Each defender gets a disruption score for every game: 3 a sack, 2 a tackle for loss, 1 a run stopped for no gain, 0.75 a hurry, 4 an interception, 2 a fumble recovery, 1.5 a pass defended and 0.25 a tackle. The stats site names a Defensive player of the game from it, lists the week's defensive standouts and ranks season leaders.

**Deep End (DE)** covers deep space, makes open field tackles and can field or return missed kicks. The position was called Keeper. Saved rosters and game records can still show Keeper (KP).

Deep End archetypes:
- **Return Deep End** — Speed and open-field running; missed kicks become scoring chances
- **Sure-Hands Deep End** — Secures possession reliably, rarely muffs
- **Tackle Deep End** — Closing speed and last-ditch stops on breakaways
- **Ball Playing Deep End** — Covers, catches and kicks. Her kicking and kick accuracy average at least 45 and at least her tackling, and her awareness and hands average at least 35. When she intercepts, her mark and free kick are a real scoring chance. She gets no kicking bonus; her ratings do the work.

### Defensive Kicking

Since the interception mark, the player who intercepts can take a free kick herself, so kicking matters for the players who intercept. How much it matters, by position:

| Player | Kicking is |
|---|---|
| Zeroback | Her primary skill |
| Deep End | A significant secondary skill (the ball playing Deep End is the kicking Deep End) |
| Viper or flanker who plays defensive back | A valuable secondary skill |
| Viper | Depends on the archetype: most for a Hybrid Viper, least for a Power Viper |
| Flanker | Depends on the archetype: most for a Diving Wing, then a Reliable Flanker, least for Speed and Elusive Flankers |
| Lineman | An occasional specialty |

A Viper or flanker plays defensive back here when her defensive back skills (tackling, speed, awareness and agility) are at least her skills in her own group.

* **New players.** Every new player (opening rosters, recruits, high school players and portal players) may be a kicking specialist. The chance is 0.4 times how much kicking matters for her (from 0 to 1): about a quarter of Deep Ends, one defensive back in seven and one lineman in fifty. A specialist gains about 10 points on kicking and kick accuracy and 7 on kick power. Everyone else is rolled as before, so league kicking rises only for the specialists. Zerobacks are kickers already and get no specialty roll.
* **The overall rating.** A Deep End's overall weighs kicking more than before (kicking 0.8, kick accuracy 0.6, kick power 0.5).
* **Teaching.** The special teams coordinator teaches kicking to every Deep End, and to every defensive back with kicking of 40 or more, with a full coordinator's voice. Everyone else hears her a little, as before.
* **Recruiting.** Computer programs add up to 10 percent to a recruit's or portal player's score when her kicking stands above her other ratings, scaled by how much kicking matters for her position. Zerobacks are left to the overall, which already weighs kicking heavily.

### Two-Way Play

The Viper and the flankers play both ways as midfield lines: the line on the field plays offense, and its four best tacklers play defensive back when the other team has the ball (see [Rotations](#rotations)). Flankers also frequently serve as kick coverage specialists.

### Seagull

A Seagull (SG) is a player listed on the game sheet as able to play more than one position group. Seagulls are a college rule, the way the ATH label is a college recruiting idea: high school and professional teams do not list them. A college team may list up to two per game, or none: the Seagull is optional, and whether a team uses one depends on its players and its coaches. Any rostered player may be listed. Each is listed with two or three groups and plays at her full rating in them, and at the cover rate, 90% of her rating, anywhere else. A Seagull belongs to no midfield line: she enters and leaves as an individual substitute, and her coach decides how much she plays. She wears the Seagull jersey.

A Seagull listed at Viper may take the Viper jersey from the line's Viper. Before the snap she reports to the Side Judge, who signals the defense, and the line's Viper comes off. She keeps the jersey until she leaves the field, either team calls a timeout or possession changes; then it returns to the line's Viper unless she reports again. The jersey changes players only at a dead ball. A Seagull playing any other group does not report. A Seagull in the Viper jersey without reporting, an unlisted player taking the jersey, or the jersey changing during live play is **Illegal Viper Substitution** (5 yards).

After a report the defense gets a matching window: the Umpire stands over the ball until the defense's substitutes are set or five seconds pass. The window is ordinary dead ball time, so the play clock keeps running and the game clock runs or stays stopped as it would have. An offense hurrying while the clock runs pays for its report in seconds. A snap while the Umpire stands over the ball is an **Illegal Snap** (5 yards). No other substitution gets a matching window, so an offense that changes a line or any other player may snap as soon as it is legally set.

In the engine, coaches list Seagulls by position fit. Every group asks for its own mix of skills, and a player's fit in a group is the weighted average of the ratings that group uses. Each group also has bare minimums on the two skills it cannot do without, and the line groups need size (188 pounds or more) while the open field groups cannot carry too much of it (190 or 192 pounds at most). A player who meets them is a natural fit for the group. Adaptability, worked out from agility, awareness and how even a player's skills are, softens the cost of playing outside her own group. A coach can still play anyone anywhere; fit only decides who he trusts there.

A player is listed in another group when she is a natural fit and her fit is within 3% of the player she would replace: the second midfield line's Viper, weakest flanker or fourth best tackler, the weaker starting Deep End, or the weakest starting lineman. At least one of her groups must be in the open field (Viper, flanker, Deep End or defensive back); a lineman who can play both lines is a cover player. The coach ranks candidates by fit, by how many groups they cover and by adaptability.

How many he lists is his choice. Each coach has a Seagull preference drawn from his personality: adaptable, chaos seeking, risk tolerant coaches like them and stubborn ones do not, and spread and motion offenses lean toward them while run first and territory offenses lean away. The head coach decides with his coordinators' input. A reluctant staff lists none, a middling one lists one, and a keen one lists two when it has the players. Keen coaches also accept a candidate a little below the player she would replace, while reluctant ones want her to be better. On offense the coordinator's preference sets how often she plays on the line and how readily she takes the Viper jersey; on defense the coordinator's preference sets how readily she comes on. About three college teams in ten list no Seagull, four list one and three list two.

Coaches learn whether Seagulls work. At the end of each season the offensive coordinator compares his plays with a Seagull on the line or in the Viper jersey against plays without one, in matching situations (down, distance and field zone), and the defensive coordinator does the same for plays with a Seagull on at defensive back, Deep End or defensive line. The head coach weighs both. Coaches also learn from opponents: when other teams' Seagulls hurt them, their preference rises, counted half as much as their own evidence, so a staff that never lists a Seagull can still be won over by losing to them. A coach needs six games and twenty plays of each kind before anything changes, and how far he moves depends on how open he is (adaptability against stubbornness). One season moves a preference at most 0.03 and a career at most 0.08, enough to move a coach from none to one or one to two, never enough to turn a traditionalist around. A coach keeps what he learned when he changes jobs. The lesson can also outlast the player who taught it. The starting Zeroback and the top midfield line are not listed.

On defense a Seagull comes on at defensive back, Deep End or on the defensive line while she is fresh; on offense she takes the Viper jersey when she would play the Viper better than the line's Viper, or plays on the line in place of a lineman. A Seagull listed on the offensive line stays in to block; any other releases. Sometimes both Seagulls play on the line, and only one of them slides. Lateral and misdirection offenses put Seagulls on the line most, power offenses least. In the play by play a Seagull shows as SG, or as VP while she wears the Viper jersey. The box score lists each team's Seagulls, their groups and fit, their snaps by role, and every Viper jersey report, and says when a team's coaches chose not to list one.

---

## Kicking

Kicking is the most strategically distinctive element of Viperball. There are four types of kicks:

Kicks in live play, snap kicks and kick passes, come from a player on the field at the snap. When rotation takes the best kicker off, the zeroback on the field kicks. Field goals and punts are set pieces, so a specialist can come on for those.

### Snap Kick (Drop Kick)

The snap kick is a live-ball scoring kick worth 5 points. The kicker drops the ball from their hands, allows it to bounce once on the ground, and kicks it through the uprights. Unlike a field goal, a snap kick does not require a holder, set piece, or stoppage — it is attempted during the flow of live play.

Snap kicks can be attempted from anywhere on the field. A snap kick is Viperball's three pointer: about one in three attempts goes in. Inside 15 yards a typical starting kicker makes about 42 percent. Each 5 yards farther costs 3 points of accuracy at first and up to 7 points at long range:

| Distance | Typical starter | Elite kicker |
|---|---|---|
| 15 yards | 42% | 52% |
| 25 yards | 35% | 52% |
| 35 yards | 25% | 44% |
| 45 yards | 13% | 35% |
| 55 yards | 3% | 24% |

A kick can miss for three reasons, alone or together: the kicker's own strike, the weather (rain, snow, crosswind and headwind) and pressure from the rush. A kick from a hash sees a narrower opening than one from the middle of the field.

Because a miss on downs 1 through 5 costs a down rather than the ball, coaches take snap kicks most often on 4th and 5th down. On 6th down a miss is a turnover, so coaches usually take the surer field goal.

#### Missed Snap Kicks

On downs 1 through 5, a missed snap kick that stays in the field of play is treated as a **dead ball**: the kicking team retains possession and the down advances. This "retained possession on miss" rule (borrowed from Finnish baseball's foul ball mechanic) means a short snap kick costs a down, not the ball.

A kick hurried by the rush comes off low and short, so a pressured miss is much more likely to be fielded and returned by the defense, from any distance.

However, **long-range misses (beyond approximately 50 yards)** may be fielded and returned by the defense as a live ball. The longer the attempt, the more likely the ball travels deep enough for a defender to field it. A missed 65-yard snap kick is more likely than not to be returned. This creates a natural risk/reward curve: short snap kicks are nearly free, but bombing from long range can give the opponent a return opportunity, or even a discount.

On **6th down**, a missed snap kick of any distance is a turnover — the defense takes over at the spot of the kick.

### Place Kick (Field Goal)

The place kick is a set-piece scoring kick worth 3 points. The ball is held on the ground by a teammate while the kicker drives it through the uprights. Place kicks are more accurate at distance than snap kicks but require the offense to line up in a kicking formation, giving the defense time to set up a block attempt.

Field goal accuracy starts from college football rates by distance, then gets the lift of the wider Gaelic posts. Through college posts a typical starting kicker makes about 95 percent in the 20s, 87 percent in the 30s, 72 percent in the 40s, about half in the 50s and about a quarter in the 60s. Through Viperball posts the same kicker makes about 97, 92, 79, 58 and 32 percent. Better kickers play every kick as if it were a few yards shorter.

### Punt

A punt is a territorial kick used to surrender possession while pushing the opponent deep into their own territory. The punter drops the ball and kicks it before it hits the ground. Punts are the primary weapon for teams seeking **pindowns**: a punt into the end zone that the receiving team cannot return out scores 1 point, and the receiving team takes over at its own 25-yard line.

### Kick Pass

See [Movement of the Ball — Kick Passing](#3-kick-passing) for full details. The kick pass is an offensive play, not a special teams play.

### Blocked Kicks

Any kick — snap kick, place kick, or punt — may be blocked by a defender who gets a hand or body on the ball before it clears the line of scrimmage. A blocked kick produces a **loose ball** that either team may recover:

- If the defense recovers, they take possession and may return the ball. The recovering team earns a bell (0.5 points).
- If the kicking team recovers, the ball is dead and the down is consumed.
- A blocked kick returned for a touchdown is a discount: 6 points plus the bell.

Certain flanker specialists — the **Diving Wing** archetype — are trained to time the kicker's release point and dive at the ball, increasing their team's chances of blocking kicks.

---

## The Lateral Game

Lateral passing is legal at any time during live play. A player with the ball may toss, flip, or hand it to any teammate who is **beside or behind** them relative to the line of scrimmage. There is no limit on the number of laterals per play.

### Lateral Chains

A **lateral chain** is a sequence of two or more consecutive laterals on a single play. Chains are a defining feature of Viperball — they create the sport's most exciting and chaotic moments.

A typical chain works like this:

1. The Zeroback takes the snap and runs right
2. They lateral to the Wingback trailing behind them
3. The Wingback reverses field and laterals to the Viper cutting left
4. The Viper turns upfield and is tackled — or laterals again

**How chains are played (rugby passing model, December 2026).** Rugby teams pass the ball well over a hundred times a match and lose only a handful of those passes, so Viperball laterals work the same way.

* **Handling errors.** Each exchange has a small chance of going to ground, set by the passer's lateral skill and the catcher's hands. A chain's risk is the sum of its exchanges, so a 5 pass chain is riskier than a 2 pass chain but no single pass is a gamble. Errors climb in rain, snow and sleet and as the attacking side tires. When a chain is dropped, the catcher on the exchange that failed is charged with it.
* **Intercepts.** A defender has to read a flat pass and step into it, so intercepts are rare. The first pass off the snap is the hardest to read. Each later pass is wider and flatter and gives the defense longer to read it, so the last passes of a long chain are picked off most. A rush defense that comes up fast jumps more passes than a drift defense.
* **Line breaks.** Passing moves are how rugby attacks get outside the last defender. Each pass draws a tackler, and the overlap opens on the edge. A chain that keeps the ball can break the line for a big gain, more often with more passes, a quick final carrier and room on the wide side, and less often against good pursuit. A rush defense that comes up to jump the pass leaves the edge open when it misses, and a drift defense holds it.

With these settings, a lateral chain is lost about once in 13 tries (intercepts about once in 30), gains about as much as a run on average, and breaks the line about once in 15 tries for roughly a quarter of its yards. Teams that build their offense around lateral chains (the **Chain Gang** and **Lateral Spread** schemes) accept more turnovers than a running team in exchange for the bigger plays.

### Fumbles on Laterals

A dropped lateral is a **live ball**. Either team may recover it. The recovering team earns a bell (0.5 points). If the offense falls on it, the play is dead there and the down is used.

---

## Fumbles and Turnovers

### Fumbles

A fumble occurs when a ball carrier loses possession of the ball before being ruled down. A fumbled ball is **live** — either team may recover it. The team that recovers the fumble earns a **bell** (0.5 points) and possession.

Fumbles can result from:
- A ball carrier being stripped or losing grip during a tackle
- A dropped or bobbled lateral exchange
- A muffed kick or punt catch
- A blocked kick

If a fumble goes out of bounds, the team that last possessed the ball retains possession at the spot where the ball went out.

### Interceptions

A kick pass or lateral intercepted by a defender results in an immediate change of possession. The rules committee set the outcomes in the **Discount and Interception Mark Rule** (December 2026). The intercepting player chooses at once, with no sideline conference, between playing on and marking the ball.

| Outcome | Points | Next possession |
|---|---|---|
| Returned, short of goal | 0 | The intercepting team, at the end of the return |
| Returned for a touchdown: a **discount** (DTD) | 6 | The other team, at its Delta spot |
| Marked, free kick made | 5 | The intercepting team, at its Delta spot after the kick's points |
| Marked, free kick missed | 0 | The intercepting team, at its Delta spot |

**Playing on.** How far she gets depends on her speed and agility, the same way for an intercepted kick pass, an intercepted lateral, and a lateral intercepted after a kick pass catch. Players are not fast enough to outrun a covered field for long: the other team's fastest players chase her, and most open field runs are shut down, so discounts are rare (about one interception in 23).

**The mark and the free kick.** In the spirit of the Australian rules mark, she may instead stop play and take a free kick from the spot: an unopposed snap kick worth 5 points, taken by the player who marked, with the normal snap kick distance, angle, skill and weather and no rush or block. There is no place kick option and no substitute kicker. Made or missed, her team keeps the ball at its Delta spot (its own 20, back a yard for each point it leads by and forward a yard for each point it trails by, counted after the kick). A missed free kick is a dead ball: no return, no pindown and no further turnover. This makes kicking a valuable skill for Deep Ends and other defenders.

**The choice.** She weighs the points of marking (the chance her kick goes in times 5, plus the ball at the Delta spot) against playing on (what she sees of the return, plus the ball where it ends, or a discount if she sees a clear run to goal). Her kicking sets the make chance; her speed, the chasers around her and her awareness and her team's composure shape what she sees. On top of the points she weighs:

* **Being tackled at once.** Chasers faster than her raise the chance, her agility lowers it, and her read moves it toward what is in front of her: a return of 4 yards or less means contact now. The likelier the tackle, the more she marks.
* **Her own kicking.** A good kicker trusts the set shot more than the make chance alone says; a poor one trusts it less.
* **The score and the Delta restart.** A trailing team restarts up the field after the kick (a miss restarts there too), so the set shot costs it little and it marks more readily. A leading team restarts deep and is more inclined to keep the field position it intercepted.
* **Fatigue.** A tired player banks the kick rather than run.
* **The clock.** Late in a half a possession has little time to score, so the kick's points count for more.
* **The coaches.** A careful special teams coordinator banks points and one who wants aggressive returns has her players run. The head coach's risk tolerance leans her toward playing on, more so late in a game the team trails by more than 5, and a team leading late banks the points more readily.
* **A small flat lean toward the set shot** (1.5 points, down from 3), because by drive values alone a typical defender should almost always play on.

An interception deep in the opponent's half can be worth more as an ordinary possession than a long free kick followed by a restart in her own half. A free kick is never taken from farther than 60 yards. In measured games about one interception in five or six is marked, trailing teams mark about twice as often as leading teams, and about one free kick in four goes in.

#### Bonus Possession

Bonus possessions are an optional rule, off by default. Each new college season or dynasty has a box for it on its start page. With the rule off, an interception is a normal change of possession. The bonus possession setting does not govern marks: marks are always available, and a marked interception never earns a bonus possession, with the rule on or off.

With the rule on, an interception also earns the intercepting team a **bonus possession**, a borrowed idea from pesäpallo and the hockey power play. After the intercepting team finishes the drive that follows its interception, it gets the ball again for an extra drive starting from its own 20-yard line, before the opponent's next possession. Any fumble or interception while a bonus is pending cancels it, and an interception during a bonus drive does not earn another one. A pending bonus does not carry over past halftime or the end of the game.

### Turnover on Downs

If the offense fails to gain 20 yards in six downs, the defense takes over at the spot of the ball. See [Downs and Possession](#downs-and-possession).

---

## Out of Bounds

A ball carrier is ruled out of bounds when any part of their body touches the sideline or the area beyond it. The ball is placed at the yard line where the carrier went out.

During the **final two minutes of each half**, the clock stops when a ball carrier goes out of bounds. At all other times, the clock continues to run.

A lateral or kick pass that goes out of bounds is dead at the sideline. If a lateral goes out of bounds behind the line of scrimmage, the ball is placed at the spot where it crossed the sideline.

---

## Formations and Motion

### The Line

At the snap the offense must have a minimum number of players on the line: **three in high school and five in college and professional play**. Any players may fill the line. Line players must be set for one full second before the snap and must not move at the snap, except the Seagull (below). Fewer than the minimum on the line is **Illegal Formation** (5 yards).

Every other offensive player lines up at least one yard behind the line and is a backfield player.

### Motion

Viperball uses Canadian style motion:

- Any number of backfield players may be in motion at the snap, in any direction, including toward the line, as long as each is behind the line when the ball is snapped.
- The player taking the snap must be set for one full second.
- A player may move between the line and the backfield before the snap but must settle at least one full second before it.

**Illegal Motion** (5 yards): a line player other than the Seagull moves after she is set, two Seagulls on the line move on one snap, a moving player is on or past the line at the snap, or the player taking the snap is moving. **Illegal Shift** (5 yards): a player moves between the line and the backfield within one second of the snap.

A player in motion at the snap gets a running start. On runs she gains a little more ground when she carries, most on perimeter plays, and on kick passes she is a little easier to hit. A Viper in motion finishes on the side that suits the call, unless the defense bumps or rotates with her; coordinators with better instincts adjust more often. Motion fouls happen more often the more players move.

### The Viper Jersey

Exactly one offensive player wears the Viper jersey on each snap. It contrasts clearly with the rest of the team's uniforms, and whoever wears it is the Viper for that snap. The Viper may line up anywhere. In the backfield she may be in motion like any backfield player; on the line she counts as a line player and must be still. No Viper jersey on the field at the snap, or more than one, is **Missing Viper Jersey** (5 yards).

### The Seagull on the Line

One player per snap may move while she is on the line: a Seagull in the Seagull jersey (see [Seagull](#seagull)). She counts toward the minimum on the line, may slide parallel to it before and at the snap but never toward it, and may block or release into the play at the snap. If both of a team's Seagulls are on the line, only one may move, and the offense does not say which. A Seagull moving toward the line is a **False Start**.

When a Seagull takes a lineman's place, the offense has one fewer real blocker: kick passes are protected by four linemen, inside runs lose a little, and the defense cannot tell before the snap whether she will block or release.

### The High School Short Line

High school offenses may line up with three or four on the line. The Concierge and any Split End count toward the line. Bench midfielders replace linemen in the backfield. That gives a lateral chain more handlers and more speed, at the cost of protection and a little on every inside run for each lineman missing. Lateral offenses use the short line most, on about a third of their early down snaps, and power offenses rarely.

### The Defense

The defense lines up on its side of the neutral zone. The Wide Monitor must reach her required depth by the snap. The rest of the defense can choose its depth and move freely. There is no minimum on the line or required Deep End. The defense declares and reports nothing; a defensive Seagull's jersey is the only label it shows.

A defender who calls signals that imitate the offense's snap count or cadence commits **Disconcerting Signals** (5 yards). Movement is never that foul. A defense that touches or moves the ball after the whistle, or stays on the pile to hold up the spot, commits **Delay of Game (Defense)** (5 yards). A defense that is not set when the offense snaps commits no foul; it plays the snap as it stands.

Deep Ends are optional, and the choice has a cost. A missed snap kick that carries deep, or one hurried by the rush, can be fielded and returned by the defense, usually by a Deep End. A front without a Deep End can send more players at the kick. A front with three Deep Ends is the prevent. A defender in the neutral zone at the snap is **Offsides** (5 yards), and one who crosses it and contacts an offensive player before the snap commits **Encroachment** (5 yards).

### Kick Formation

The offense is in kick formation when no player is in position to take a hand snap and either a holder kneels at least 7 yards behind the snapper or a punter stands at least 10 yards behind her. Against a kick formation, a defender within one yard of the line must line up completely outside the snapper's body, no more than six defenders may be on the line on either side of her, and nobody may contact her for one second after the snap. Breaking the first two is **Illegal Defensive Formation** (5 yards); the third is **Illegal Contact Against Snapper** (15 yards, automatic first down).

A snap kick from open play gets none of this protection. The offense has not shown a kick, so the defense may line up over the snapper and rush as it likes.

### Positional Freedom After the Snap

Once the ball is snapped, all positional restrictions are lifted. Any player may carry, kick, lateral, or receive the ball. Offensive linemen may receive laterals and advance the ball. The Zeroback may move to any position on the field. This complete positional freedom after the snap is a fundamental principle of Viperball.

---

## Tackling and Player Safety

### Legal Tackles

A ball carrier is ruled **down** when any part of their body other than their hands or feet touches the ground while in the grasp of a defender, or when their forward progress is stopped by contact.

### Prohibited Contact

The following forms of contact are illegal and result in penalties:

- **Facemask** — Grasping or pulling an opponent's face mask (15 yards, automatic first down)
- **Horse Collar** — Tackling by grabbing the back or inside collar of the shoulder pads (15 yards, automatic first down)
- **Chop Block** — An illegal low block on a defender already engaged by another blocker (15 yards)
- **Clipping** — Blocking an opponent from behind below the waist (15 yards)
- **Late Hit** — Contacting a ball carrier after the play is dead (15 yards)
- **Unnecessary Roughness** — Excessive force beyond what is needed to make a tackle (15 yards)
- **Roughing the Kicker** — Contacting the kicker during or after a kick (15 yards, automatic first down)

### Concussion Protocol

A player who exhibits signs of a concussion is immediately removed from the game and may not return. This is not discretionary — officials and medical staff have the authority to remove a player regardless of the player's or coach's wishes.

---

## Special Teams and Restarts

### Restarts After Scoring

Viperball does not use traditional kickoffs. After touchdowns, successful scoring kicks and return touchdowns, the non-scoring team receives the ball under **Delta Yards**: the starting spot is its own 20-yard line, moved back one yard for every point it leads by and forward one yard for every point it trails by. A team down 14 starts at its own 34; a team up 10 or more starts at its own 10. A drive never starts behind the receiving team's own 10 or past the opponent's 20. The elimination of the kickoff removes the most dangerous collision play in gridiron sports while maintaining the flow of the game, and Delta Yards keeps trailing teams within reach.

Safeties and pindowns use fixed restarts instead of Delta Yards. Bells are live-ball scores and do not restart play. The opening possession and the start of the second half begin at the receiving team's own 20, and overtime possessions start at the 20. See [Delta Yards mechanics](docs/DELTA_YARDS.md) for the engine-accurate formula, half-point behavior and edge cases.

### Punt Returns

A player who catches a punt may return it upfield. Punt returns are among the most exciting plays in Viperball — a fast returner with open space can take a punt the distance for a discount (6 points). Muffed punts (drops) are live balls recoverable by either team, with the recovering team earning a bell.

### Kick Returns

Missed field goals and missed snap kicks that travel into the field of play may be fielded and returned by the defense. These returns follow the same rules as punt returns — the returner may advance the ball, lateral to teammates, or be tackled. A return touchdown is a discount, worth 6 points.

---

## Penalties

The full penalty table, with every foul the game can call, is in [RULES.md](RULES.md#15-penalties). It is built from the engine's penalty catalog. These are the fouls called most often:

| Penalty | Yards | On | Notes |
|---|---|---|---|
| Holding | 10 | Offense | |
| Defensive Holding | 5 | Defense | Automatic first down |
| Illegal Block in Back | 10 | Offense | |
| Facemask | 15 | Defense | Automatic first down |
| False Start | 5 | Offense | |
| Offsides | 5 | Defense | |
| Unnecessary Roughness | 15 | Either | |
| Too Many Men on Field | 5 | Either | |
| Running Into Kicker | 5 | Defense | |
| Illegal Defensive Formation | 5 | Defense | Punts and field goals only |
| Contact on Kickpass Receiver | 15 | Defense | Automatic first down |
| Illegal Forward Lateral | 5 | Offense | Loss of down |

Enforcement:

- Penalties are enforced from the spot of the foul unless noted; post play fouls from the succeeding spot.
- **Automatic first down** gives the offense a new set of downs whatever the distance.
- **Loss of down** applies to four fouls, all about the ball going forward illegally: Illegal Forward Lateral, Double Forward Lateral, Illegal Double Kickpass and Kickpass Out of Bounds.
- Live ball fouls may be accepted or declined by the team fouled against. An accepted live ball foul by the offense wipes out the play, including any score or change of possession on it.
- Fair Catch Interference and Kick Catch Interference are fouls by the kicking team on punts.

---

Targeting, fighting and throwing a punch require ejection. A second qualifying unsportsmanlike foul in the same game also requires ejection. The ejected player cannot return, even if the penalty yardage is declined; a legal substitute may play. See the full rulebook for qualifying conduct.

## Officials

A standard CVL officiating crew consists of:

- **Referee** — Final authority on all calls
- **Umpire** — Watches the line of scrimmage, including a Seagull moving along it, the snapper's protection in kick formation, and the matching window after a Seagull report
- **Head Linesman** — Manages the down markers and sideline
- **Line Judge** — Opposite sideline, watches for out-of-bounds
- **Back Judge** — Deep field, rules on kicks through the uprights and deep plays
- **Side Judge** — Watches the Viper jersey, takes Seagull reports and signals them to the defense, watches backfield motion at the snap, and watches contact on the Viper

The sixth official (Side Judge) is unique to Viperball and exists because the Viper's pre snap freedom and the Seagull need their own official. The Umpire judges whether a sliding Seagull moved parallel to the line or toward it, and like every official can miss what she does not see.

Officials do not flag every foul. A foul that happens can be called, let go because it did not affect the play (holding away from the ball, a word after the whistle instead of a flag), or missed. Fouls in plain view, such as false starts and forward laterals, are almost always flagged; holding and coverage contact are flagged mostly when they affect the play. Crews differ in how tightly they call a game, a crew that leans toward the home side misses a few more home fouls on close calls, and late in a close fourth quarter officials let more judgment calls go. Crews also throw the occasional flag for a foul that did not happen. College crews are less accurate on average than pro crews and spread much further apart, in accuracy, in how tightly they call a game and in home lean, because there are far more of them with less training and review; high school crews spread further still. The box score shows each game's flags, fouls let go, missed calls and bad flags.

**Scorecards and ratings.** Every college game gives its crew a scorecard, built the way Umpire Scorecards grades baseball umpires. Each call is graded against what happened: fouls seen and missed, flags for fouls that did not happen, spots, and rulings on scores and turnovers. A foul let go because it did not affect the play counts as right. Accuracy is the share of calls right; expected accuracy is what an average crew at the same level would have managed on the same calls, so a hard game does not count against a crew. Impact is the expected points that mistakes left standing moved, and favor is how much of that went toward the home side (negative means toward the visitors). Points saved is what an average crew would have cost on those calls minus what this crew cost; a call overturned on review still counts against the crew, at half its points. Each official's rating is points saved per game with four average games added to the record, so a short run does not decide it. The officials page ranks every official by rating. A regular season crew works one game a week. Postseason crews are built from the best rated officials, three at a time, and an official works one postseason game a season: a bowl or one playoff game, never more. The bowls count as one slate even though each carries its own week number. The best officials are held back for the later rounds, so the title game gets the best crew, the semifinals the next best, and the bowls and early rounds work down the list.

---

## Overtime

Regular season games that are tied at the end of regulation end in a tie. Postseason games (bowls and playoffs) that are tied go to overtime.

Overtime is played in **8-minute periods**. Possession alternates to start each period, with the visiting team receiving first, and each period starts from the receiving team's own 20-yard line. Each team gets 1 fresh timeout per period, regulation timeouts do not carry over, and the 3-minute warning applies. Periods continue until the tie is broken, up to five. All scoring rules remain in effect.

---

## Weather

Games are played in the weather at the home venue, or at the neutral site, for that place and time of year. Each quarter has its own conditions: the temperature, rain, snow or sleet and how hard it is falling, the wind's speed and direction, and the humidity. Conditions carry over from one quarter to the next, so rain can start, ease off or stop, the wind can pick up, and the temperature can fall as the game goes on.

**The field.** Rain soaks the field, and it stays wet after the rain stops. Grass turns to mud and holds water longer than turf, which drains. Snow builds up on the field and melts off when it warms above freezing. A wet field below 28°F freezes.

**Ends and the wind.** The coin toss loser picks the end to defend, taking the first quarter wind at her back when there is wind, and attacks that way in the first and third quarters and in odd overtime periods; the teams switch ends every quarter. A wind at the kicker's back adds range to snap kicks and field goals and length to punts. A headwind takes them away. A crosswind costs accuracy.

**What the conditions do.**

- **Rain, snow and sleet** make the ball harder to hold (fumbles, muffs, dropped laterals), cost kick accuracy and kick pass completions, and slow runners on a wet or snowy field. The harder it falls, the bigger the effect. Sleet is the worst of the three.
- **Cold** shortens kicks and makes the ball harder to hold below 35°F.
- **Heat and humidity** drain players faster and draw more fouls.
- **Altitude** carries kicks farther.
- **Domes** have no weather. A retractable roof closes for rain, snow, cold or extreme heat.

**Coaches.** Coaches see the conditions. They kick from longer with the wind and shorter into it, call fewer bombs into the wind or in the rain, and move to tighter formations as the ball and field get wetter. A weatherproof head coach's team loses less to the conditions, and a coach with a feel for the wind loses less kicking into it.

Weather affects Viperball more than most gridiron sports because kicking is so central to the offense. A rain game blunts a team's kicking advantage and turns the contest into a ground and lateral battle. Snow and sleet games are full of fumbles, and the bell becomes a bigger scoring channel. A strong wind makes the quarters going into it a grind.

---

## Game Day

Talent decides most games, but no team plays the same way every week.

### Form

Every team brings a form for the day, rolled once before kickoff, and a hot or cold spell in each half on top of it. Form lifts or drags everything a team does together: its runs, its kicks and its defense. Teams with a real star run hot more often than teams without one. A flat day can make a mismatch close, and a hot day can turn a close matchup into a rout.

### Work Rate and Fatigue

Every player on the field spends energy on every snap, the way players do in Australian rules, Gaelic football and rugby. Linemen work hardest, Deep Ends and Zerobacks least. A player on the sideline gets energy back, and halftime gives back the most. A short timeout or a change of possession gives back very little.

Two ratings decide how a player handles the load:

- **Stamina** sets how fast she tires and how fast she recovers on the sideline.
- **Work rate** sets how much tiredness costs her and how long a coach can leave her on. A high work rate player keeps playing well when tired and stays in longer; a low work rate player fades early.

Tiredness costs a player a little on every play, and the cost grows sharply below 40 energy. Part of how tired a player finishes a game carries into the next week, and players with more stamina recover more of it. A team that leans on the same starters every week starts later games tired.

### Rotations

Substitution is unlimited and allowed at any time, including during live play, so coaches change players the way lacrosse teams do:

- **Midfield lines.** The Viper and four flankers (a Halfback, a Wingback, a Slotback and the best remaining flanker) play together as one two way line, on offense and defense. Each team carries three lines and changes them as a unit. The top line takes the longest shifts, and the second and third lines take shorter ones. When the top line is rested it goes back out; otherwise the coach rolls to the next line in order.
- **Defense from the line.** On defense, the line's four best tacklers play defensive back. A defensive specialist, the best tackler on the other lines, can come on for one of them while she is fresh.
- **Anchors.** The Zeroback and the two Deep Ends stay on almost all game.
- **The offensive line** is a set five that rarely changes.
- **The defensive line** rotates heavily, one player at a time.
- **Seagulls.** A listed Seagull plays outside the lines: at defensive back or Deep End on defense while she is fresh, and in the Viper jersey or on the line on offense (see [Seagull](#seagull)).
- **Cover.** When a team runs out of fresh defensive linemen, a spare offensive lineman fills in; a bench midfielder can fill in at Deep End. A player covering another group plays at 90% of her rating.

A tired player or line comes off only if a fresh replacement would play about as well as the tired one can right now, so deep teams rotate more and thin teams ride their starters. Coaches ride starters longer in a close fourth quarter, and every mark depends on the players' work rate, so the whole team never changes at once.

The team roster and My Team pages show each midfielder's line (1, 2 or 3) for the next game, with a DS badge on the defensive specialist. The box score shows each team's line changes and how often it was caught changing, and the play by play marks each fast break.

**Changing on the fly.** Every down ends in a dead ball, so most changes happen between plays with no risk. The risk comes when the ball turns over during live play: a fumble, an intercepted lateral or kick pass, a muffed or blocked kick, or a returned missed snap kick. The team that lost the ball can rush its defensive specialist on, or change a tired line, while play is live. If it does, it can be caught short, and the other side gets a fast break on the next play. A coach can also wait one play and change safely at the next dead ball.

### Home Field and Travel

There is no automatic home field bonus. The home team's edge comes from the visitors' travel: an away team starts with less energy the farther it travelled, from nothing for a same-state trip to the most for a cross-country one. Officiating crews can also lean slightly toward the home side on close calls.

---

## League Format

**Quality wins.** The national poll counts one win for each victory over an opponent ranked in the top 100 in the last poll before the game week. Games before the first poll earn no quality wins. The Power Index awards 10 points for beating a team ranked 1 through 5, 5 for ranks 6 through 10, 3 for ranks 11 through 25, 2 for ranks 26 through 50 and 1 for ranks 51 through 100. These wins can add at most 20 points to the Power Index.

**Conferences.** Every conference has 8 to 20 programs. A single season or a new dynasty can be realigned on its setup page, on a board that shows every conference as a column: select schools in any column and move them into another conference, swap two schools, rename a conference or start a new one. A setup with a conference outside 8 to 20 is refused. In a dynasty the Conferences tab saves a new map that takes effect when the next season starts; the season in progress keeps its conferences.

**The calendar.** Every game has a date. Rivalry Week is the Saturday after Thanksgiving, and the last week of the regular season is played on it; each earlier week is the Saturday before, so a shorter season starts later. The bowls run from the third Saturday of December to New Year's Day, several on some days: the top bowls on January 1, the next on December 31 and the rest across the days before, smaller bowls first. The playoff's first round is that third Saturday of December; a 24 or 32 team bracket plays its opening round then and its second round the Saturday after. The quarterfinals are on New Year's Day, the semifinals on the Friday ten days before the title game, and the title game on the third Monday of January. The dates follow the season's year, so a dynasty started in 1985 plays Rivalry Week on November 30, 1985 and moves forward a year each season. A single season takes its year from the front of its name ("1995 CVL Season"), or 2026 if the name has none. Schedules, scores, game pages and officials' logs show the dates; underneath, each game keeps its week number.

**How the playoff field is picked.** Every team has a Power Index: winning (40 points at most), strength of schedule (15), quality wins (20), games won outside the conference (10), conference strength (5) and scoring margin (10, full marks at 20 points a game better than the opposition), less a penalty for bad losses. The playoff takes its automatic bids, then the best teams left by Power Index. A team with three or more losses to opponents outside the top 50 cannot take an at-large place. Every conference champion with a winning record gets an automatic bid when the field has room for every champion; when it does not (24 places and 30 conferences) nobody gets one, and the field is the best teams by Power Index. The Playoffs page has a view, How the field is picked, that shows every part of each team's score and lets a season change the six weights and set a number of automatic bids for the best ranked champions. A change is kept with the save and is refused once the field is announced.

**Bowls.** Bowl games are on or off. On means 16 bowls for teams that miss the playoff; off means none. The playoff field is picked before the bowls are played, the same way the playoff picks it, and kept, so a playoff team never plays a bowl and a bowl win can't move a team into the field. If too few teams are left to fill every bowl, fewer bowls are played.

---

## Team Styles

Every team picks an offense, a defense and a special teams unit. Each keeps its Viperball name, and the style menus show the football scheme, formation or unit it plays like beside it, with a scouting card drawn from the engine's own numbers. The football names are a reading aid; they change nothing about how a style plays.

| Offense | Plays like | Defense | Plays like | Special teams | Plays like |
|---|---|---|---|---|---|
| Ground Control | Pro Style Power | Swarm Defense | Tampa 2 Zone | Aces | Standard Units |
| Lateral Spread | Spread Option | Blitz Pack | Zero Blitz | Iron Curtain | Coverage Team |
| Boot Raid | Air Raid | Shadow Defense | Spy | Lightning Returns | Return Team |
| Ball Control | Clock Control | Fortress | 46 Bear | Block Party | Block Team |
| Ghost Formation | Jet Motion | Predator Defense | Ball Hawk | Chaos Unit | Fake Team |
| Stampede | Speed Option | Drift Defense | Bend Don't Break | | |
| Chain Gang | Hook and Lateral | Chaos Defense | Stunt Front | | |
| Slick 'n Slide | Zone Read | Lockdown | Press Man | | |
| Balanced | Multiple | Keeper Hunt | Max Kick Rush | | |
| East Coast | West Coast | Rotation Defense | Platoon | | |
| Shock & Awe | Four Verticals | | | | |
| Six Shooter | Play Action Pro | | | | |
| Quick Strike | Hurry Up | | | | |
| Mousetrap | Wing T Misdirection | | | | |
| Mismatch | Matchup Spread | | | | |
| Ironclad | Power I | | | | |

---

## Series Stats

Viperball's own stats come from its rules and count things that happened; none of them are estimates or split one play's value among players. WPA (labeled win probability added, but really a points estimate from a hand made table) was retired from every page and from awards in December 2026.

**Series.** A team gets six downs to gain 20 yards; each set of six downs is a series. *Series efficiency* is the series that gained the 20 yards or scored a touchdown, of all series. *Downs per conversion* is the average down a converted series was gained on; fewer means the offense moves faster. A game's box score prints counts the way box scores do, made first and then attempts with a hyphen and no percentage: series efficiency 6-15, 6th down efficiency 2-3, snap kicks (Made-Att) 1-3, comp/att 25/34. Season pages add the percentage.

**6th down.** What the offense did on the last down of a series: went for it (and how many made it), snap kicked or place kicked (and how many were good), or punted.

**Kicking and lateral chains.** *Snap kick points per try* is points scored per snap kick tried (a good snap kick is worth 5). *Yards per lateral chain* and *chains that lost the ball* measure the lateral game. *Field flip per punt* is the yards between the spot of the punt and where the other team started, counted for the punting team.

**Players.** A *conversion* is the touch that gains the 20 yards or scores a touchdown and ends the series; it goes to the player with the ball. A *stop* is the play that ends the other team's series with the ball changing hands: the tackle on a turnover on downs, or a takeaway; it goes to the defender who made it. *Series plays* are conversions plus stops; they break ties in award voting and measure production against pay on the Finances pages.

**Player leaders.** The season digest lists leaders by category. All purpose yards add rushing, receiving and return yards. Rushing already includes lateral yards. Kick passing has its own line with completions, attempts, yards, yards per attempt, touchdowns and passes intercepted. The [analytics guide](ANALYTICS.md#comparing-players) explains the totals and how to compare players at the same position.

---

## Coaching Staffs and Team Installation

Every coordinator has a lasting tactical signature, such as Vertical Attack, Territory Control or Run to Kick for an offensive coordinator, and she takes it with her when she changes jobs. The head coach decides how much room the coordinator gets. Signatures shift which legal plays get called (formation, play type, kick pass type and featured player) by at most 20% either way, and never make an illegal play possible.

A program also has its own installation: what its players have actually learned.

- **Familiarity.** A team executes its coordinator's signature only as well as it knows her system. A staff in place when tracking starts begins at 0.75. A new coordinator from outside starts at 0.30. Familiarity rises a little each game and 0.20 each season together, up to full.
- **Coaching trees.** A new coordinator who worked under the current head coach, or under the same head coach as the coordinator she replaces, starts 0.25 higher. One who reads the book the same way as her predecessor starts 0.20 higher, up to 0.85 in all. A coach promoted from the same staff keeps at least 0.70.
- **Old habits.** When a coordinator leaves, a trace of her tendencies stays with the program and fades over the next season or two.
- **Base book.** Switching offensive or defensive books resets the team's familiarity with the book to 0.35, which trims how much of the coordinator's signature shows until it is learned.
- **Opening scripts.** Many play callers write an ordered script of three to six opening calls before a game: an inside run, a perimeter run, a quick kick pass, Viper motion, a draw and a deep kick pass, using only calls the offense runs. The script plays out over the offense's first snaps of the first half. A call is held, not dropped, when short yardage, a late down, the red zone, a kick or the clock takes priority. The caller notes the front the defense showed on each scripted call. When the script is done, the call that gained the most against a front, at least five yards, becomes the first call of a later first half drive when the defense shows that front again. Some callers do not script.
- **System changes.** A head coach who has led a computer program for at least four seasons can change its system on the side she does not specialize in: a defensive coach changes the offense and an offensive coach the defense. She does it only after two straight seasons in the bottom 40 percent of the league on that side (points per drive on offense, points allowed per game on defense), only to a school at least three programs ran that clearly did better across the league the season before, and only if she is adaptable rather than stubborn. The team's installation carries the cost of learning the new school.
- **Play calling during a game.** At halftime a struggling offense, down nine or more or behind with fewer than fifteen points, can change callers. A head coach who delegated the offense can take it over if she is ready to call it and does not like to delegate; a head coach who kept the calls can hand them to her coordinator. A coordinator who has been a head coach keeps her calls. Between series, the coach who is not calling the offense suggests the play family that has gained the most this game when it stands out by a yard and a half, and an adaptable caller is more likely to take it. A taken suggestion is the first call of the next drive.
- **Packages.** Each coordinator installs up to two packages from the playbook catalog (`data/playbooks`) that fit her preferences, the team's book and its roster, up to four per side. A package nudges play calls toward its formations and plays only in its own situations, such as Heavy Push in short yardage, and only as much as the team knows it. Packages act in eligible situations; defensive commitments and offensive package calls now execute in the engine. Rare-package effectiveness and adoption remain research questions.
- **Defense.** Defensive installation controls eligible pre-snap commitments and roster-specific execution. Called rushers and actual rushers are tracked separately.

Each offseason, CPU programs review their staffs, fire and hire through the coaching portal, and every coach ages and develops. The human program controls senior staff decisions, with automatic retirement replacements and newly funded position assignments. Installations are saved with the dynasty, and the team page shows each team's familiarity, any fading habits and its installed packages.

**Career and teaching continuity.** Programs cover six position groups through dedicated coaches or coordinators: Zerobacks, Backs & Vipers, Offensive Line, Defensive Line, Deep Ends & Coverage, and Kicking & Returns. Prestige funds two, four or six dedicated assignments in addition to the four core staff jobs. Coaches can pursue lifelong specialization, move between disciplines when qualified, or advance through the market. Seasonal adaptation and mentorship are bounded; recruiting accounts for school fit and technical instruction. Retirement and delayed alumni entry allow staff turnover without requiring every coach to become a head coach. See [COACHING_SPEC.md](COACHING_SPEC.md) for current mechanisms and calibration limits.

**Scouting.** Every page shows real ratings by default, because they are easier to judge and the game plays them. Scouting estimates live inside the game. For players you do not coach (other college players, transfer portal players and recruits), the player, recruit and portal pages have a Show scout ratings toggle that swaps in what your staff and ViperScout see. Each player has a fixed fog of 4 to 16 rating points. Two reports blur the true ratings inside that fog: ViperScout, the service every program reads, and your own staff's report. Your staff reads more sharply when your head coach rates well at recruiting and the position coach for that group is strong, down to about a third of the fog for an elite staff. A full scouting visit on a recruit halves your staff's error and a basic visit cuts it by a fifth. Both reports are redrawn every offseason and stay the same if you reload. Potential shows as a range of stars, not the exact value. The game itself always plays the true ratings.

**Player development.** Each offseason a player first grows along their development trait (quick, normal, slow, late bloomer or bust), class and potential. Then the staff teaches. Every player has a fixed amount of development to spend over a career. Natural growth spends it first and coaching spends what is left. The head coach teaches everyone, a coordinator teaches their side of the ball fully and the other side half as much, the special teams coach teaches everyone a little (Deep Ends, and defensive backs who kick 40 or more, fully; see [Defensive Kicking](#defensive-kicking)), and a position coach teaches their own group. How much lands depends on the coach's ratings for that skill, the player's work ethic and coachability, how well player and coach suit each other, and how much the player played. Teaching does not always take. A rating can gain at most 5 coached points in one offseason, a player at most 24 coached points or 3 overall points in one offseason, and each rating has a lifetime coaching ceiling. The head coach's bond with a player scales the whole staff by 0.85 to 1.15. Winning adds nothing. Your own players' pages show what the staff taught last offseason and how much development is left.

**Strength and conditioning.** Every program has a strength and conditioning coach beside the head coach, coordinators and position coaches, rated for fitness, speed work and physio from 25 to 95. After the staff has taught, the S&C coach works with every player on the roster: fitness builds strength and conditioning (power and stamina) and speed work builds speed and agility. This work draws on the same development each player has for a career and the same lifetime ceilings, has its own limit of 8 rating points and 1 overall point a player each offseason, and never takes room from the coaches. It grows with seasons together: an S&C coach works at 70 percent in the first offseason with a program, 85 percent in the second and full effect from the third. A poor S&C coach adds little or nothing, and none ever makes a player worse. The physio rating lowers the program's injury rate by up to 18 percent and shortens time out by up to 20 percent. The S&C coach calls no plays. On game day she runs the line rotations (see Game day management).

**The S&C coach and the lines.** The strength and conditioning coach is in effect the line coach. She has a fourth rating, line play teaching, from 25 to 95. Each offseason she works with every offensive and defensive lineman on the ratings that decide the line: pass block and run block for offensive linemen; pass rush technique, pass rush strength and run stop for defensive linemen. Her work sets most of what a lineman gains there. The position coach, the coordinator and the head coach still teach a lineman those ratings, but as a small voice: they add one fifth of what they used to. In measured leagues an average S&C coach is the source of about four fifths of the coached line points and an elite one of more than nine tenths. A lineman under an elite S&C coach gains about five points a year on each of her line ratings, under an average one a little over two and a half, and under a poor one about one and three quarters, which is natural growth and the small voice of the staff. So a program with an elite S&C coach has a starting line about four points better on the pass block, run block, pass rush and run stop measures the games use after two to three years. Her line work has its own limits (5 points on one rating and 12 points a lineman each offseason), draws on the same career development as all other teaching, and builds over her seasons with the program like the rest of her work. An elite one can take a lineman up to 6 points past her own ceiling on a line rating; an average one almost none of that. A poor S&C coach (line play under about 39) adds nothing, and none ever makes a player worse. The league average of the line ratings is unchanged by this rule: the staff's share went down by as much as hers came in. The money page of each team shows her line play rating, a line such as "Lines: pass block up 3.1 and run stop up 1.4 a player last offseason", and her lines year by year.

**Power play and penalty kill.** Delta Yards makes two kinds of drive, in the hockey sense. A team that trails starts ahead of its 20 and is on the power play; a team that leads starts behind it and is on the penalty kill. Every program runs four Delta units, each with one scheme: power play offense, penalty kill offense, and a defense for each (the power play defense faces an opponent on the penalty kill, and the penalty kill defense faces an opponent on the power play). The head coach picks the schemes. For each unit her special teams coordinator's choice wins at a rate set by how much the head coach delegates, from a quarter of the time to most of it. In your program you can pick each unit yourself on the season setup page or the dynasty hub, and your pick stays until you change it. The coordinator does not decide the scheme; she decides how well it is run. Every coach is rated for power play and penalty kill from 25 to 95, read from her instincts and rotations with a lean toward one side, and special teams coordinators run highest. The coordinator's rating sets how well a unit knows a new scheme at the start and how fast it learns, how strongly and reliably its packages play, and her edge. A coordinator rated 70, about the league average, runs her schemes as written. Above 70 the unit gets more of what its scheme takes away and gives up less, up to 50 percent at 95; below 70 the reverse, down to 45. On a power play or penalty kill drive the offense's edge minus the defense's moves run and lateral yards, kick pass completion and the pressure on a snap kick. A unit with a 90 coordinator against an average one gains about 12 percent more yards on runs and laterals, completes about 6 points more of its kick passes and faces about a third less pressure on its snap kicks. The defense also adjusts during the drive: once the offense has run the same kind of play twice on a Delta drive, a defense in one of its Delta packages takes away part of it, 20 percent of the yards (or 8 points of kick pass completion) under a 90 coordinator, and gives as much up under a weak one. On the penalty kill the defense calls its Delta package more often, so the coordinator's rating counts on more snaps. The rating also counts for a quarter of a special teams coordinator's overall. Team stats show PP (power play drives), PP% (the share that scored), PK (opponent power play drives faced), PK% (the share held scoreless) and the team's own penalty kill drives and how often they scored. The Playbooks page lists every special teams scheme.

**The general manager.** Every program also has a general manager, a front office seat beside the head coach. The general manager runs all NIL and portal money: the budget, what every player is paid, and whether a player who wants more gets it. The head coach decides who the program wants; the general manager decides what gets funded. A GM is rated for judging ability, judging potential, negotiation, working with young players, budgeting and booster relations, and pays for stars, spreads the money or sits between. Judging sets how true the GM's price on a player is, negotiation how much less a signing costs once agreed, budgeting how close spending lands to the plan, and booster relations how much booster money arrives. In your dynasty you have no say over your GM's decisions. Your one lever is the Fire GM button, once a year; a new GM comes from the GM market at once. Computer head coaches fire their GMs for overspending, for repeated overspending, for two losing seasons well below what the program should win, when the boosters stop giving, or sometimes when a new head coach arrives. GMs build careers like coaches: records, reputation, firings, and moves through the GM market, where open seats and free GMs are matched each offseason.

**NIL money.** Money is counted in bucks (₳). A program's yearly NIL budget runs from ₳50,000 to ₳20,000,000. It is set by the program's place in the league's prestige order, its home market (from its state), last season's results and the boosters its GM brings in, and half of last year's budget carries into the next so budgets move gradually. An overspend comes off the next budget, up to a tenth of it. Every player has an NIL deal for the season. Players kept with a raise, transfers and recruits are paid what they agreed; the GM spreads the rest over the roster by how good each player is at her position, so stars make a lot and the end of the bench almost nothing. No player takes more than a fifth of a budget. Money never reaches the field: it changes no rating, no chemistry and nothing the game plays.

**Leaving for money.** After the season each player weighs her pay, her ratings, her honors and how much she played against what the portal market pays players like her. A player paid well short of that may decide to ask for more, and loyal players and seniors ask less often. The only way to keep her is the GM meeting the demand from the money set aside to keep players. There is no bargaining. If the GM does not, she enters the transfer portal asking that amount, and she weighs the money in each offer by how close it comes to it. GMs with portal money left go after such players when their head coach would start them and the GM thinks the price is fair. On signing day or in the portal you choose the players; your GM decides what each offer carries, and a player who left for money signs with you only if your GM pays her asking price. A player who has already transferred stays put. Portal players and recruits are paid by their new school's GM from its budget. Who left for money and what they asked, and who was kept with a raise, are on the Offseason moves page of Finances & NIL (below). Each team page has a pay table and front office cards.

**Finances & NIL pages.** Finances & NIL in the main menu is the money reference for a dynasty. Every page in it has the dynasty name, a season picker and a one line national strip: total NIL budget, total NIL spending, the net balance (with the unspent money and the deficits given apart, since money left at one program cannot cover another's deficit), the median program budget, the share of budgets used and how many programs are over budget. Tabs lead to Programs, Conferences, Player Earnings, General Managers and History, and the chosen season carries from tab to tab and into the transfer portal and the recruiting classes. Programs is the default: one sortable table of every program with rank, conference, market, budget, spending, balance, budget used, players paid, average and largest deal and the general manager, filters for name, conference, market and budget status kept in the address with the sort and the page (long tables in the section show 50 rows a page and sort the whole list before paging), and a Leaders and outliers view (deficits, money left, concentrated payrolls, spending per win, results against budget rank, the biggest budget changes). Conferences ranks the conferences by total budget with national share, average and median budget, spending, balance, budget used, the richest and poorest member and the gap between them, with a share chart and box plots of member budgets; each conference has its own page. Player Earnings ranks every paid player nationally with program NIL, booster money, total and share of her program's payroll, breakdowns by position and class, and pay against players of her position and overall and against her series plays (conversions plus stops). General Managers lists every GM with her ratings, reputation, program money and tenure, and each GM has a career page. History gives the nation, each conference and each program season by season with changes, and all time records. Each program has Finances, Payroll, Front Office and History pages. The rules for these numbers: NIL spending is only what a program pays from its budget; booster money and coach salaries are counted apart everywhere; budget used for a conference or the nation is total spending over total budget, never an average of percentages; ranks and over budget status use unrounded amounts; full pay sheets are kept for five seasons and older seasons keep their three biggest deals; conferences keep their members, so today's membership holds for every season. How NIL works sits behind a help link rather than on the main pages.

**What players care about.** Money is one of five things a player weighs. Every player has a motivation profile: five weights that add to one, for the money, playing time, a scheme that fits her skills, staying close to home, and winning at a big program. The profile starts on the recruit, built from the preferences recruits already had, goes onto her player card when she signs, and is used again in the portal and in her yearly decision to leave. A player from before this rule, or from an old save, gets her profile from her own id, the same every time. Most players want to stay near home, about a quarter do not mind where they play, and about one in twelve would rather get away. Players from abroad treat every school as far. Higher rated recruits care more about the size of the program and less about playing time; lower rated recruits the other way. Motivations move players and nothing else: they change no rating and nothing the game plays. The player page says what she cares about in plain words, and so do the recruiting board and the portal.

**Choosing a school.** A recruit or a portal player gives every school that offered five scores and weighs them by her profile. Money: the offer on a scale where the largest offer in the class is full marks; a player who left for money measures it against what she asked. Playing time: her place on that school's depth chart. A recruit who would start at once gets full marks, one who would start by her third year gets most of them, and one buried behind players her own age gets few. A transfer wants to start now. Scheme fit: how well her skills match what that school's playbook and coaches ask of her position. Home: full marks within about 100 miles, none past about 1,300, measured between states. Program size: its prestige, its place in the league by prestige and its place by budget. Coaches and facilities add a little, and so does chance. Playing time and scheme fit are close to table stakes: a school where she would never play, or whose scheme does not suit her, loses points whatever else she cares about. In your dynasty each recruit and portal row shows how your program looks to her: the distance, the scheme fit and whether she would play. So a five star usually signs with a big program, and now and then one signs a step lower because it is close to home or runs a scheme she wants.

**Players from abroad.** Overseas players are tracked from ninth grade until they graduate, like domestic high school players, and keep their names, hometowns and identities. They are added to each class, so the number of domestic players stays the same. By default, 40 percent of each class comes from overseas, from 36 places: the Caribbean, Ireland, England, Scotland, Wales, Northern Ireland, Malta, Australia, New Zealand, Papua New Guinea, the Solomon Islands, Vanuatu, Fiji, Samoa, Tonga, the Cook Islands, Niue, Canada, Quebec, South Africa, Kenya, Uganda, Ghana, Nigeria and Hong Kong. Most are in the Commonwealth or its associated states. The default shares follow where rugby league and rugby union are strongest, and the Caribbean has the largest share. A player's home country never raises her ratings or changes her pay. In FIV, Cook Islanders and Niueans play for New Zealand. The Solomon Islands, Vanuatu, Malta and Hong Kong have no FIV team.

**The nations editor.** Each nation has a share of every recruiting class. The United States row is the domestic share and can't go below 25 percent. If the shares don't total 100, saving scales them to 100. A nation set to 0 sends no players. The editor on the main menu sets the nations for your next new dynasty, which fills all four of its high school classes from them. In a dynasty in progress, the Commissioner editor tab changes that dynasty only: the next class to start ninth grade follows the change, and players already in the pipeline don't change. A single season has no recruiting, so the editor doesn't affect it.

**The recruiting market.** In a dynasty offseason, after the portal, Open recruiting market on the hub lets you recruit for any active school without changing your coach or taking over its games. Each school has a plan for the year. Scouting starts at 30 points: opening a new overseas territory costs 4, a territory the school already knows costs 1, a basic report on a player costs 1 and a full report 3 (2 to upgrade a basic one). A school must open a player's territory before it scouts or offers her; domestic recruits need no territory. Territories a school has opened stay open in later years and lean its staff toward recruiting there. An offer may carry NIL money, which is set aside from the school's recruiting money within the usual limit for one player and released if the offer is withdrawn or cut. Your offers are funded first, and the staff makes its usual offers with what is left unless you turn that off. Signing day then runs as before, with schools competing for the same players. Once she signs, an overseas player is paid, kept and valued like any other player. The older commissioner editor is still reachable for direct assignments, which are overrides and carry no NIL offer.

**How programs recruit.** Computer programs lean toward recruits who live near them, though the biggest programs recruit the whole country. They lean toward recruits whose skills fit what they run, value kicking in Deep Ends and defensive backs (see [Defensive Kicking](#defensive-kicking)), and they count need against the size of each position group. A program keeps its last places for five star recruits who still list it among their finalists; a lower rated recruit who wants that program waits until they have decided. In the portal a program only offers a player it has a use for: one who would start, or one at a position where it is short. The portal runs in four rounds, like the stages of free agency in a front office sim, and you play them one at a time. Each player picks the round she will decide in: the best go early, most of the rest later, with a little chance either way. Offers made before her round don't end her wait; when her round comes she weighs every offer she holds. A player still unsigned after her round decides in the first round she holds an offer, and in the last round everyone holding an offer decides. Each round your offers go in, then the other programs': in the first round every program goes after its targets, GMs chase players who left for money and boosters chase franchise players; in later rounds programs that missed look again, taking at most two more transfers and never joining a line of three offers for one player. Then the players whose round it is choose, and the page shows who signed where, who you signed and who you lost. Play the rest skips to the end. Each round plays behind a loading screen that lists what the step does and the time so far, and when you play the rest it says which round is playing. Then a results screen shows, in tables and in the words portal trackers use, your commitments, targets who committed elsewhere, uncommitted targets, the top commitments with previous and new school, and the button for the next round. You can hand the portal to your GM or your coaching staff with a brief: positions of need, a lowest overall, whether only players who would start, and how many offers each round. The coaching staff picks fit first (would she start, does she fit the scheme); the GM picks value first (rating and potential for the money). Staff never offer a player the GM won't pay and never more than your transfer spots allow, and you can still offer and sign anyone yourself. The portal list hides players who left for money and whose asking your GM won't pay, as a management sim gates players you can't afford; a switch shows them. It also filters by position, by a lowest value for any rating, by who would start for you, by who decides this round and by who you offered. Players nobody offered go into a draft after the last round. Programs pick in order of prestige, the lowest first, for two rounds. On its turn a program takes the best player left who would start for it, or passes. Her pay is the slot for that pick number: the first pick is paid what the market pays a player better than 70 percent of the league, sliding down to 20 percent for the last pick, and never more than an eighth of the drafting program's budget. There is no bargaining. A player nobody drafts goes back to her school.

**Leaving.** After the season each player makes one decision about the portal, and it can have several reasons. Money is the first: the general manager meets her demand or she goes, as above. Playing time: she is not a starter, she is good enough to start at many other programs or she arrived as a four or five star, and the players ahead of her are not about to leave. Scheme: the coaches coming in want other skills at her position, which happens most after a head coach changes. Home: she cares about home and plays a long way from it, most of all in her first two years. The program: she wants to win and it is losing. Each reason carries a yearly chance that grows with how much she cares about it. The chances combine, loyal players leave less often, one draw decides, and the reason that weighed most is named as the main one. The general manager can only answer the money: a raise settles her pay and nothing else. Three older cases remain: graduate transfers, a late bloomer at a small program moving up, and a highly rated recruit who has not developed starting over. A player transfers once. The Offseason moves page of Finances & NIL shows why every portal player left, how many found a new school and how many start there. Each team's money page lists players who may leave and why.

**Moves on the card.** Every time a player changes schools her card records the year, the school she left, the school she joined, why she left, how she arrived (an offer, a pick in the portal draft, or as a franchise player) and her pay. Her player page lists them.

**What a dynasty save keeps.** Box scores are kept only for the season being played. When a new season starts, the box scores of the last one are deleted. A finished season keeps each game's final score, team stats, weather and styles, so standings, schedules, records and history pages still work. Recruiting classes are kept by year: every recruit, her stars and rank, and the class rankings. The signing day log and walk on details are dropped once the season ends. Only the two newest graduating pools are kept. The high school tabs link to Recruiting classes. The Saves page shows how much room is free for new saves, counting space the database can reuse. A season you can play is saved once after each sim, as its live save. It no longer also writes a full archive copy of the league each week.

**Pay by position.** The market values positions differently. The middle of each range is Zeroback 1.5, Viper 1.3, Halfback, Wingback and Slotback 1.1, Defensive Line 1.0, Offensive Line 0.9 and Deep End 0.7; of the thirteen a side positions, Split End 1.1, Upback 1.0, Concierge and Rover 0.85 and Wide Monitor 0.75. Each year the whole market moves every position a little, from 12 percent down to 14 percent up, and that sets what players ask for. Each program then has its own view, and that sets what its general manager thinks a player is worth and how the pay sheet is shared. The view comes from need and from the head coach. A program whose starters at a position are weaker than the league's values it up to 35 percent more, and a program that is strong there up to 20 percent less. A position the scheme asks something special of is worth 9 percent more, 18 when both the school's system and the play caller ask. Each head coach also has her own taste by position, from 8 percent under to 12 percent over, and it goes with her when she changes jobs. So some programs overpay for a position in a year when others will not. Draft slots ignore position.

**Franchise players.** A program in the lower two thirds of the league, by prestige and by budget, may add one franchise player each offseason. A booster pays the gap between what the general manager can pay and what one player costs, so the program can keep or land a player it could not normally afford. The general manager and coach choose who: a star who asked for a raise the program had no money for, the best portal player who would be the best the program has at her position, or the best four or five star recruit on its board. She must fit the scheme, her price must be out of the general manager's reach, and she must be close to choosing the program anyway. A booster does not bid on a player who would not come. The booster's money is not NIL budget: it is tracked on its own, does not count against the budget and does not carry over. It lasts while she stays, so a program can hold several franchise players over the years. Eligibility is checked again every offseason: a program that rises above the line gets no new one and keeps the deals it has, and a program that falls under it becomes eligible. Bigger programs never get one. Pay tables and the NIL pages mark each one as a franchise player paid by a booster, and the Offseason moves page lists them all. Booster money never reaches the field. A program above that line gets no franchise player, but boosters pay the raises that keep its stars who asked for more, so the general manager's money stays for the others. How many depends on prestige: the top tenth of programs can keep three stars this way each offseason, the next tenth two, and the rest one.

**General managers moving up.** A general manager with a good reputation after at least two seasons at a smaller program can be hired away by a program well above it that has an opening. Her old program then hires from the market. Your own general manager is not hired away.

**The S&C coach and replay.** She has a fifth rating, replay judgment, from 25 to 95: her eye for the sideline replay in college games. It is her own, unrelated to her fitness or line work, and a coach from before the rating existed gets hers once, drawn from her record, so the same coach always has the same number. It decides how often her head coach challenges a call that will stand and how often she lets a wrong call go (see Replay Review). In measured games a staff with an average S&C coach wins about two in five challenges; a poor one about one in five, while challenging twice as often; an elite one about seven in ten. It counts in her overall like her other ratings, so it shows in her pay and on the market.

**S&C coaches moving.** A strength and conditioning coach builds a career record: her seasons, her programs, what her linemen gained from her work each year, and her programs' injuries against the league average. From these and her ratings comes her name in the profession, from 0 to 100. Two things can follow. First, a bigger program with an open S&C seat can hire her away, once she has two seasons at her program and a name of 62 or better, if the new program stands well above her own; her old program then hires from the S&C market, which also holds coaches whose contracts were not renewed. Second, she can leave for a coaching job. About two in five S&C coaches want one. With three seasons and a name of 66 she can become an offensive line or defensive line coach, with five seasons and 74 an offensive or defensive coordinator (offense if her offensive lines did better, defense if her defensive lines did), and with eight seasons and 82 a head coach. Each offseason, after the coaching carousel has filled its openings, she is put up against any newcomer the carousel hired for a seat she qualifies for, scored the same way every coach is scored, and she gets the job only if she scores higher. She then becomes a coach like any other: her teaching rating comes from her line play and fitness ratings, her handling of workloads from fitness and physio, and her calm partly from physio, while her instincts and recruiting start a little lower because she has not run a sideline. Her S&C career stays on her coach page. From there she rises through the carousel like any coach, to coordinator and head coach. Her old program hires a new S&C coach at once. At most one S&C coach for every 25 programs makes this move in a year. Your own S&C coach is not hired away, and the seats on your own staff are not taken this way. The Finances & NIL section lists every such move.

**Paying, firing and hiring the S&C coach.** The strength and conditioning coach is paid the way a line position coach is, with the same formula. Her salary starts from her five ratings (2,500 for each point of her overall plus 20,000), is multiplied by her record once she has three seasons (0.8 for the worst record up to 1.2 for the best, where her record is what her linemen gained from her work and her programs' injuries against the league), moves 0.4 percent for each point her name in the profession stands above or below 50, and is multiplied by the position coach's share for years in the job (0.45 for a new one, rising 0.0225 a year to 0.90). It then moves up to 8 percent either way and is capped by the program's prestige, as position coach pay is: the position seat's share of the coaching pool a program of that prestige starts with (below), about ₳183,000 at prestige 20 or less, ₳443,000 at 50 and ₳1,073,000 at 80 or more. Contracts run two to four years. The buyout is half her salary for each year left. When a contract runs out and she stays, she is signed again at her price at that moment, which is the raise assistants get. Her pay comes from the program's coaching payroll, the same place coach salaries come from, and never from the NIL budget the general manager runs. An AI program fires its S&C coach the way it fires a coordinator: after at least two offseasons with the program, if her linemen gained less than half the league's average from her work two offseasons running, or her program's injuries ran more than 15 percent above the league two seasons running, there is a one in four chance each offseason. AI programs also let her go when her contract runs out, lose her when a bigger program hires her away or a coaching job takes her, and fill the seat from the S&C market. You can fire your own S&C coach and hire a new one between seasons, from the end of the season until the next one starts, once a year. Firing her costs her buyout and leaves the seat open. You then pick from the S&C market: free agents let go by other programs, coaches new to the market, and working S&C coaches with a good name at a program well below yours; each shows her ratings, her record and her asking salary, and she signs for what she asks. Hiring one away from another program leaves a seat there that her program fills. While your seat is open your players get no work from an S&C coach, and if it is still open when the next season starts, the market fills it for you. The AI never fires your S&C coach, she is never hired away, and when her contract runs out she is signed again at her new price. Every S&C hiring and firing is listed on the Offseason moves page with the other front office moves.

**Coaching pools.** Every program has a coaching pool, in bucks (₳), that pays its head coach, its coordinators, its position coaches and its strength and conditioning coach. It is separate from the NIL budget. A program's starting pool is set the first season from its place in the league's prestige order and its home market: from ₳3.5 million for the lowest program in a small market to ₳32 million for the highest in a major market (a middle program in a middle market starts near ₳10 million). Each year after, the pool moves halfway toward what the program's place in the prestige order calls for, so it grows when the program climbs, and it never falls below where it started. Each seat is meant to take a share of the pool: the head coach 45 percent, each of the two coordinators 10 percent, the special teams coordinator 5 percent, each position coach 3.5 percent and the S&C coach 3 percent. A program will pay up to a quarter more than a seat's share for the coach it wants, as far as the room left in its pool allows, and pays anyone in a seat at least 60 percent of its share, so the same coach costs more at a bigger program. A signed contract stays as it is until it ends: prestige changes the pool and new deals, never a deal already signed. The team payroll page shows the starting pool, this year's pool, what is committed and the room left.

**What coaches ask for.** A coach's salary ask works like a player's NIL ask. Her standing comes from her visible ratings, her name in the profession, her record once she has three seasons and her honors (titles, conference titles, playoff trips), and for an assistant looking at a head coaching job, half her promotion appeal. Her standing places her among all the coaches in that kind of job in the league (head coaches, coordinators, special teams coordinators, position coaches), and she asks what the coach at that place is paid now, moved between 8 percent under and 12 percent over by her own greed. The market therefore moves with what programs actually pay. A program only goes after coaches it can pay. When a contract runs out and both sides want to go on, she asks the market again; if her program cannot pay it, she goes to the market (the Offseason moves page lists these as priced out).

**Automatic extensions.** After every season a head coach's contract grows by itself: one year for a conference title or a bowl win (one year at most from the two together), one more for a playoff appearance, and for the deepest playoff round reached, two for a semifinal, three for a final or five for a national title. A national champion who also won her conference earns seven years. No contract runs more than eight years ahead. The added years come with a raise: from then on she is paid her market ask or five percent more than she made, whichever is higher, never less than before. The pool pays up to the seat's limit and a booster can pay the rest; with no booster the raise stops at what the pool can pay. The payroll page shows the years each coach earned last season and why, and the coach page lists every extension.

**Booster gap fills for head coaches.** When a program cannot meet its head coach's ask from its pool, to keep her when her contract is up, to keep her when a bigger program comes for her, to pay her extension's raise or to hire the head coach it wants, a booster may pay the gap, outside the pool. Only programs in the upper half of the prestige order have such a booster: the booster adds up to the head coach seat's full limit again in the top tenth of the league, 60 percent of it in the next 15 percent and 35 percent in the rest of the upper half, times the general manager's booster rating (half again for the best, half for the worst). It happens once a season per program, and the booster pays for the whole contract. Every gap fill is listed on the Offseason moves page and the booster's money shows on the payroll and coach pages.

**The coaching ladder.** College coaching is a ladder. Each program stands on a rung set by its coaching pool, which is what it can pay: the smaller half of the league are proving grounds, the next third are launchpads, and the biggest 15 percent are destinations. Small programs are where coaches prove themselves, not where they stay. A program's expected wins each season come from its place in the league's prestige order before the season: the average record that season of the programs nearest it in that order (the nearest tenth of the league). A coach who wins more than that is overachieving.

**Head coaches hired away.** Every offseason, each open head coaching job at a computer program, biggest program first, looks down the ladder. Its candidates are the sitting head coaches at programs at least 15 places in a hundred below it on the pool order, with two seasons at their program, and, for launchpad and destination jobs, the offensive and defensive coordinators of destination programs who want a head job and have built appeal of 4 or more (or 9 or more if they are not looking). A sitting head coach is read by four things over her last three seasons at her program, newest counting most (1, 0.6, 0.3): 60 points for each 1.0 of win share above expectation, points for postseason breakthroughs (national title 10, title game 7, semifinal 5, playoff 4, conference title 4, bowl win 1.5), 15 points for each 1.0 of win share above .500 and a quarter point for each point of her name in the profession above 50. She is on the list at 2 points or more, and the program adds those points to its usual score for her. It goes after the best it can pay, up to three in turn, unless one of its own coordinators scores at least 4 points better, in which case she is promoted from inside. The offer is the most of her market ask, the program's least pay for the seat and a quarter more than she makes now, up to the program's limit for the seat plus its booster's reach. Her program can try to keep her by matching it (and paying at least her ask and 10 percent more). Even matched, she stays a little under half the time when the new program is on her own rung, about a quarter of the time when it is one rung up and almost never when it is two; ten seasons or more at her program, it being her own school, or ambition already met where she is each make her more likely to stay. Unmatched, only those ties can keep her. When she leaves, her old job opens and is searched the same way, so one hire can run down the ladder.

**The other ways up.** A coordinator at a destination program can go straight to a head job (above), or be promoted in place when her head coach leaves (the staff's first look, below). A coach who was a head coach before and is now a coordinator follows the hybrid climb when she gets a head job again. And a destination program with an open offensive or defensive coordinator seat looks down the ladder a quarter of the time at proving ground head coaches on that side of the ball, at least 40 places in a hundred below it, whom it can pay a tenth more than they make; the best is offered the job and takes it six times in ten. Every move is listed on the Offseason moves page with its track: stair step climb, coordinator to head coach, promoted in place, hybrid climb or lateral step down.

**Who stays and who is let go.** A destination is where coaches stay: when a destination head coach comes to the end of her deal, the program offers her four more years unless her recent record is more than 0.05 under its expectation. A launchpad or destination program whose head coach of three seasons or more is more than 0.05 under expectation, and that could pay a clearly better sitting head coach below it (10 points past the bar), lets its head coach go half the time to make the hire. Otherwise a head coach is fired only after three seasons at her program, when her three season win share is 0.12 under her program's expectation and her last season 0.05 under, or after four seasons when she is 0.05 under, three times in ten. This replaces the old rule that fired any head coach under .350 after three seasons, whatever the program.

**The coach page.** Each coach's page is a career profile: her age, school and role with the season she is in, her contract with its buyout and any booster money, her coaching tree, her head coaching record with the split by school and her honors; a table with one row for every season she has coached, grouped by school with a subtotal for each stint, showing her record, conference record, expected and actual wins, postseason, final poll rank and notes on every move (an assistant season shows her side of the ball's national rank in points scored or allowed instead of a record); and her career moves, one line for each stint and how it ended.

**The promotion annuity.** Assistants build appeal for head coaching jobs over the years they serve, like the lifer annuity. Each season served adds a deposit to a balance that grows by 10 percent a year: a coordinator's deposit is 1, the special teams coordinator's 0.75 and a position coach's 0.5, each times one plus how good the season was (0 to 1, from the record and the postseason), with half again for a conference title, half again for a playoff trip and one more for a national title. Her appeal is 0.8 points for each unit of balance, up to 10 points, and it is added to how programs score her for a head coaching job; at 6 points an assistant who wants to be a head coach goes on the lists. The balance stays with her when she changes programs. Coordinators at winning programs therefore become head coaches more often.

**The first look goes to the staff.** When a seat opens, the coaches already on that staff get the first look before anyone from outside: the coordinators for a head coaching job, the position coaches of that side for a coordinator job, the kicking coach for special teams. The best insider the program can pay is scored the way the program scores any candidate. She gets the job if she is within 4 points of the best outside candidate the program could pay, or better than three in four of those outside candidates, or if there is no outside candidate. When she is promoted, her old seat gets the same first look. Your own staff is yours to manage and is never promoted for you. Every internal promotion is listed on the Offseason moves page and in the coach's record.

**Lifer head coaches.** A head coach who has spent ten or more seasons in a row at one program gives it a small, steady lift: on game day (her instincts, leadership and composure), in how her players develop (her bond with each player), and in keeping players from leaving for reasons other than money. The lift starts at 0.9 percent in her tenth season and grows by a fifth each season after, like an annuity, until it reaches 5.5 percent in her twentieth. Each season every area draws its own lift between 80 percent of that season's value and the full value, so it moves a little. Winning does not matter; only the years do. It belongs to the program and ends when she leaves. Head coaches only.

**Two careers that never cross.** General managers are only ever general managers. No coach and no S&C coach ever becomes a general manager, and no general manager is ever a candidate for a coaching seat or an S&C seat. The GM market takes only general managers and the S&C market and the coaching carousel take none. Your only say over your general manager is firing her; you can fire and hire your S&C coach, but you never choose a general manager.

**Defensive schools.** Each of the ten defenses has a strength that shows up in specific outcomes and a weakness something else can beat.

| Defense | Strength | Weakness |
|---|---|---|
| Fortress | Stops inside runs and forces 5th and 6th downs | Kick passes and laterals get outside it |
| Lockdown | Shuts down kick passes | Power runs work against its light box |
| Swarm | Contains lateral chains and intercepts them | Kick passes find the seams |
| Predator | Hunts turnovers: more interceptions and forced fumbles | Gives up big plays when the gamble fails |
| Drift | Bends, then tightens in scoring range and forces kicks | Gives up steady yards |
| Blitz Pack | Pressure, forced fumbles and kick rush | Counters and draws |
| Chaos | Disguise, some interceptions and kick rush | Gets carved up once the offense adjusts |
| Shadow | Spies the Viper | Power runs |
| Keeper Hunt | Rushes every kick, with more blocks and rushed 6th down kicks | Ordinary everywhere else, and gives up short yardage conversions |
| Rotation | Stays fresh against tempo and long drives | A little softer every snap |

A missed snap kick on downs 1 to 5 keeps the ball, so pressuring a kick mostly hands the offense another down. Keeper Hunt does its real damage on 6th down and with blocks.

**Pass rush.** Before every kick pass the coordinator calls how many players rush, from one to six. Each school has its own habit. Lockdown and Drift usually rush one or two and drop the rest into coverage, Shadow and Rotation usually rush two, Swarm and Fortress rush two or three with the front, Keeper Hunt and Predator bring three or four more often, Chaos uses the whole range to disguise, and Blitz Pack most often brings three to five. Every extra rusher is a coverage player gone, so more rushers mean more sacks and hurries but more completions when the kick gets away. The situation moves the call within the school's range: late downs with five yards or fewer to go and a team chasing the game late bring more; long yardage (more than five and a half yards needed per remaining down) and a lead of nine or more in the second half bring fewer. A pressure package brings more, a coverage package fewer, and a tired front fewer.

**In game adjustments.** The coordinator watches the offense's last eight kick passes. When it keeps completing, she changes the rush: short, efficient completions push toward more rushers, completions that go deep push toward more coverage, and an aggressive coordinator leans toward pressure while a cautious one leans toward coverage. When the offense cools off, the call drifts back to the school's habit. She also watches the last six runs, and when they keep gaining she loads the box, calling the stacked and aggressive fronts more and the spread front less, and she reaches for her box packages (goal line and short yardage walls) more often. Runs of four yards or more count as gaining, and she reacts to them faster than to kick passes. She also tracks each receiver's targets and yards. When one receiver carries the kick pass game (at least four targets, 40 yards, 40 percent of the receiving yards and well ahead of the next receiver), she puts an extra defender on her: that receiver completes fewer kick passes and gains less after the catch, and the others get a little more room. Each change moves only part of the way after each play: an adaptable coordinator moves faster and a stubborn one slower, so the response lags the evidence. Big plays allowed still pull the call toward coverage. Each call records its reason, such as "pressure up after 5 of 6 completions", "box loaded after 6 runs for 41 yards" or "extra defender on WB12 after 7 targets for 96 yards". With the same number of rushers, who rushes also changes: some snaps one of the usual rushers stays home and the next player rushes instead, most often at Chaos, Rotation (which sends the fresher player) and Blitz Pack, and more often in a pressure package.

**Run stops.** A defense that reads the run correctly gets into the backfield more often, which means more stops at or behind the line. Each school's run fit also counts: Fortress and Blitz Pack fill the inside gaps, Swarm pursues to the edge, and Lockdown and Drift, with lighter boxes, give a little back. On a breakaway, the schools that keep players deep or pursue (Drift, Lockdown, Swarm, then Shadow, Rotation and Fortress) sometimes run the runner down before the ball goes the distance; the pressure schools leave nobody back.

**Weekly game plans.** Before every game, the defensive staff leans part of the way toward the scheme that best counters the opponent's offense: Fortress against the run offenses, Lockdown against the kick pass offenses, Predator against the lateral offenses, Shadow against Ghost and Mismatch, and Drift against East Coast. The defense keeps its own name and signature; only its numbers move. An adaptable head coach moves up to 60% of the way, a stubborn one barely moves, and a coach of average adaptability and stubbornness moves 35%.

**Coach fingerprints.** Two coaches with the same offense still call different games. Each head coach has six fingerprint traits:

- touchdown finish: chase the 9 rather than take the 5
- late down aggression
- run lean
- kick pass lean
- lateral lean
- turnover caution

They move the offense's kicking, go-for-it and turnover settings and its play mix. The coach page shows the fingerprint measured from the season's games: run, kick pass and lateral share, the share of points from touchdowns, how often the team goes for it on 5th and 6th down past midfield, how often it kicks when in range on 4th to 6th down, plays per game, and the defense its game plans lean toward.

**Game day management.** The head coach runs the game; the coordinators keep calling their own plays. Before every snap the head coach sets a live objective for her team from the score, the clock, the possessions left and who has the ball: the normal game plan, sustain possession, protect the ball, extend the lead, consume the clock, hurry up, go for the winning or tying score, a comeback of more than one score, territorial control, force a change of possession, contain big plays, close out the game, or limit the damage in a blowout. The objective tilts the plays her coordinators call, the defensive fronts, the special teams preferences and the pace between snaps. It never adds yards or changes a scoring chance. A coach with good instincts sees the change in a game sooner; an adaptable one leaves the game plan sooner and a stubborn one holds to it longer.

- **Who decides what.** The head coach owns the clock, timeouts, challenges, victory formation, the 6th down call and any disagreement between assistants. The offensive coordinator recommends whether to go for it and leans her calls away from what the defense is winning with: outside and over the top against a loaded box, quicker and on the ground when the rush is getting home. The defensive coordinator adjusts to plays that keep working and backs off a pressure call that is not getting home; her extra defender on a dominant receiver comes from her in game adjustments (below), and the offensive coordinator then looks to other receivers. The special teams coordinator recommends the kick. Each recommendation carries an error that shrinks with the coordinator's instincts and years calling that unit.
- **The S&C coach on game day.** The strength and conditioning coach runs the routine rotations of the offensive line, the defensive line and the two way players; a sharp one rests linemen before they fade. In college games she also watches the sideline replay and tells the head coach whether a flag or a spot will be overturned; her replay judgment rating sets how well. She asks for recovery timeouts when starters are gassed, sets how hard the Seagulls work on the line, and on a decisive possession late in a close game recommends keeping the best players on the field past their usual rest, which the head coach approves.
- **Victory formation.** Victory formation ends a game; it is not a way to run off minutes. A leading team may take a knee only once fewer than 25 seconds remain (or the game clock is under the play clock, whichever is lower), and only when its remaining downs, the other team's timeouts and the clock add up to running out the game. A kneel on a running clock runs off about 37 seconds; after a timeout or any other stoppage it runs off only the snap. At the end of the first half a team deep in its own end kneels out the last seconds the same way. A leading ball carrier about to score goes down at the 1 instead when the next snap is that final kneel.
- **Running out the clock.** Before that, a team protecting a lead still has to run its offense: deliberate pace near the play clock, secure carries, conservative calls and sustained possession. Six downs give it a large clock advantage, and the defense gets a real chance to break it up. A trailing defense that sees the clock being run out loads the box, attacks the inside gaps and spends its timeouts while the clock runs; a sharp coordinator and an instinctive head coach see it sooner. The offense answers a stacked box with counters, draws and edge runs rather than more carries straight ahead, and keeps the ball on the ground.
- **Bonus possessions and coaching.** When the optional bonus possession rule is on, coaches count a pending bonus as one more drive when they read the possessions left, a team protecting the ball is warier of kick passes, laterals and trick plays, since an interception hands over two drives, and a trailing defense hunting a turnover plays a little more aggressively. With the rule off, an interception is weighed as an ordinary change of possession.
- **Timeouts.** Every timeout the staff would like competes: a clock stop, a scheme reset after a sack or bad plays, a momentum stop after scores in a row, icing the kicker, a recovery timeout, regrouping a stalled drive. The head coach weighs what each would gain against keeping the timeout for later. A team has 6 timeouts for the whole game, so one spent before the half is one fewer for the finish; a coach keeps some for the 4th quarter, and the fewer she has left the more each one is worth. In the 4th quarter a timeout is worth less as the clock runs out. Each team reads this with its own clock management. A clock stop is only asked for when the clock is running. A timeout stops the clock until the next snap. A scheme reset buys an adjustment: for the next few snaps the offense moves off the play that has been failing, and after a sack it calls fewer kick passes. A momentum stop gives the defensive coordinator one more step of adjustment.
- **Late downs.** On 6th down going for it, the snap kick, the field goal and the punt are each weighed in the same value model. Late in a game the head coach also weighs each option's effect on the chance to win: the points needed to tie or win, the possessions left, and the other team's Delta restart after a score. On 4th or 5th down late in a half, a team kicks at once when the clock will run out before 6th down comes.
- **Awards.** Every position has a place on every All League team: a Zeroback, three Vipers, a Halfback, a Wingback, a Slotback, a Keeper, a kicker, a Split End, an Upback, a Concierge, a Rover, a Wide Monitor, a defensive lineman and an offensive lineman. Each is judged on that position's own production.
- **How an open award is weighed.** An open award is one any position or class can win: the Persephone Award and each outlet's players of the year. The awards are meant to disagree, so each weighs a season its own way. A yard gained with the ball counts 0.40 and a touchdown 18 everywhere. A yard thrown by kick pass counts 0.16 for the Persephone Award and TSN, 0.18 for UPI and 0.24 for the Associated Press, which still leans to the Zeroback; a kick-pass touchdown counts 8, 8, 12 and 13. Conversions and stops add to the score for every award but the AP's, most for the Persephone. A player with 25 tackles on offense, or 150 yards gained on defense, gets a two-way bonus from every voter but the AP. The Persephone Award and UPI score a season shorter than ten games as if it were ten; the AP and TSN do not, so a player who caught fire for nine games can still win theirs. Every voter cuts a freshman's score by an eighth and a sophomore's by a twentieth, so an underclassman has to be clearly better to win. An interception counts 32 toward the Minerva Award, against 12 for a sack, so a Wide Monitor whose work is coverage can win it. An offensive lineman and a Concierge are scored on blocks, pancakes and the yards their blocks moved the line. The numbers are in `engine/award_rules.py`.
- **Personnel.** The live objective also steers the Upback or Split End call: running out the clock or protecting the ball brings the extra blocker more often, and a hurry-up or a comeback brings the extra receiver. Against the clock burn the stacked front also brings the Rover up toward the line.
- **Coaching differences.** Game management sharpens the head coach's read of the possessions left and her 6th down judgment, clock management sets her timeouts and pace, composure steadies her calls in a close finish, and risk tolerance and late down aggression lean her toward going for it. Every call keeps some uncertainty, so coaches have tendencies without being predictable or perfect. None of this adds a rating, a grade or a box score line.

**Program count.** A dynasty season needs an even number of programs. If the count is odd when a season starts, Coast Guard is retired, or Merchant Marine if Coast Guard is the human's program. Retiring a different program beforehand keeps the count even and skips this.

## Roster and Substitution Rules

### Active Roster

Teams maintain a **36-player active game-day roster**. All active players are eligible to play on any down.

### Substitution

- Unlimited substitutions are permitted
- Substitutions may happen at any time, during dead balls or on the fly during live play
- Players change through their team's substitution zone at midfield on their own sideline
- A player exiting the field must fully leave the playing surface before her replacement enters
- Violation: **Illegal Substitution** (5 yards)

### Injury Protocol

- A player removed due to injury may not return for a minimum of one play
- If an injury occurs during the final two minutes of a half, the injured player's team is charged a timeout
- Players removed under concussion protocol may not return to the same game

---

## Biscuit

Biscuit is the league's betting, markets and fantasy app. It replaces DraftyQueenz, whose old contest stays on a classic page. Biscuit is for college seasons and has five modes: Sportsbook, Markets, Fantasy, Pick 'em and Activity. Open it from Biscuit in a season's menu; the old DraftyQueenz address leads there.

**Playing the next week.** Biscuit's top bar has a sim button for the season's next step: the next week, then the bowls and the playoffs. It plays them like the season page does and brings you back to Biscuit's results when the games are final, so you never leave Biscuit to advance the season. On phones the button sits in the row under the logo.

**The account.** You have one Biscuit account, kept across every season and dynasty you play. It is counted in bucks (₳), the same money as the NIL world, but nothing in it ever goes back into a team, a player or a program's budgets. It opens with ₳250,000. You can add ₳100,000 at a time whenever you like; the account counts what you added, so its net shows what you won against what you put in. The account page shows your balance, lifetime net, betting profit, record, return on stakes, a balance chart, your results by season and your recent bets.

**Net.** Net is your balance plus everything still in play (open stakes, open market positions at cost, and open fantasy, Pick 'em and pool fees), minus what you put in and minus what you owe on credit. Borrowed bucks raise your balance and your debt by the same amount, so borrowing alone never moves net. Buying a position or entering a contest moves bucks into play; it is not a loss until it settles.

**Toast Wallet.** Toast (₶) is the wallet coin that sits between your bucks and dollars. Ads call it Toast or the Toast Wallet. ₳1,350 moves in as ₶1 and ₶1 buys ₳1,350 back, with no fee. Toast aims to be worth ₯1.00 against the Bourse: it wobbles a little each week, and about one week in 25 the peg breaks (Toast drops to between ₯0.82 and ₯0.92) and climbs back over the next few weeks. The Bourse floats against a basket of currencies, a weekly version of the pro league's walk. The basket is the IMF's SDR (dollar, euro, yuan, yen and pound), and its price in dollars is read once a day from published rates and kept, so every line written that day uses the same dollar price. A day the rates can't be read carries the last price and tries again an hour later. Tests and study runs can fix it at $1.35 instead (TOAST_USD=fixed), so runs repeat. At launch a basket was $1.35, so ₳1,000 was $1.00; lines from before Toast count at that launch rate. The rates step once for each college week played, in any save, and each step is seeded by its number, so the same run of weeks gives the same rates. A Break the Peg control in Study Settings drops Toast to a value you choose for a study run.

Money moves to Toast only when you move it. Auto sweep, off at first, moves the profit on every win to Toast as it pays (the stake stays as bucks). With persuasion patterns off, the auto sweep switch sits in the Toast Wallet; with them on, it is only in Study Settings. JellyCash buys bucks now and pays for them in Toast in four parts: one today and one each week the rates step. A part the wallet can't cover waits and counts as late; the debt stays in Toast. Net counts Toast at ₳1,350 per ₶, less any JellyCash still owed, so moving money never changes it. Each persona has its own Toast Wallet. This JellyCash is the Toast kind (it shows as JellyCash Toast in the ledger); the JellyCash loans in bucks are under Credit.

With persuasion patterns on, the Toast Wallet carries its ads ("Keep your winnings warm", "Backed 1:1 by Pro League Bourse Reserves. Zero volatility. Pure Toast." and the JellyCash line), the move field is filled with your whole balance, and a win on a season page offers to move it to Toast in one tap. With them off, the wallet says what Toast is worth today and how low it has been, and how JellyCash parts and late parts work. The rate line under the wallet shows the true rates either way.

**Toast, JellyCash and Butter as partner apps.** The three open from tiles on the account page (under Wallets and Pay) and the credit page, and each works like a separate service connected to Biscuit: Toast like a PayPal or Cash App wallet with a price chart, JellyCash like Klarna, Butter like a card issuer's app. Each has a drawn mark, its own typeface, colors and voice, and a close button back to Biscuit. Toast is hot orange with a bread slice that carries the ₶ coin sign, set in Unbounded. JellyCash is grape and lime with four jelly cubes for its four payments, the paid one in lime, set in lowercase Baloo 2. Butter is cobalt and butter yellow with a B that melts at the bottom, set in Syne. The marks live in `_brand_marks.html` and the fonts are self hosted with their licenses. Every money move takes three steps, Amount, Review and Done: review lists what you send, the rate or fee and what you get, and nothing moves until you confirm. Buying bucks with Toast offers JellyCash as a way to pay, the way pay later shows up at checkout. JellyCash and Butter never ask you to type an amount: JellyCash shows the line it approved for you (the plan limit times 100%, 80%, 60%, 40% or 20% for an Excellent, Good, Fair, Poor or Very poor Biscuit Score, never under the plan minimum) and Butter shows what is available, and each offers a grid of preset amounts with the whole line last. With persuasion patterns on, the whole line is picked for you, JellyCash is picked for you there and Butter's minimum payment is picked for you; with them off, paying in full is picked and the cost comes first. Their copy follows the Microsoft Writing Style Guide for UI text, the 18F content guide and Ron's red pen editorial standard: sentence case, verb first buttons, errors that say what to enter, words instead of symbols in sentences, and no line that only repeats another. The style guide's Partner apps section has their rules.

**Show Dollars.** A $ button in Biscuit's top bar, and a switch in Study Settings, show a dollar value at today's rates beside the balance, on tickets, on the slip's total payout and on the account page's net and ledger. It is off at first, the way chips hide what they cost.

**In Dollars.** Every ledger line keeps the rates in force when it was written, so the account page can count in dollars: what you put in (each deposit at its own day's rates), what bucks, Toast and money in play are worth now, and net. Net splits into Betting (what bets, markets and contests did, each at its own day's rates) and Currency (what the peg and the Bourse did). Lines from before Toast count at the launch rate.

**Status.** Lifetime winnings, the profit on every bet, market position and fantasy entry you have won, set your status. Losses never take winnings back. Each level multiplies what the book lets you stake:

| Status | Lifetime winnings | Limits |
|---|---|---|
| Walk-on | from ₳0 | 1× |
| Scholarship | ₳1,000,000 | 1.5× |
| Starter | ₳5,000,000 | 2× |
| All Conference | ₳25,000,000 | 3× |
| All American | ₳100,000,000 | 5× |
| Hall of Fame | ₳500,000,000 | 10× |

**The board.** The book posts the next unplayed week's games, postseason included, once both teams are known. Each game has a moneyline, a spread, a total, a points total for each team, the first score of the game, any pindown, any discount, whether the final total ends in a half point, bells, touchdowns, snap kicks and free kicks made, flags thrown, whether a call is overturned on review and whether a coach throws a challenge. Spreads and totals sit on quarter points (4.25, 61.75), so they always win or lose. Count props sit on half points. Prices are shown in American odds. A week's prices are set once and kept until its games are played.

**How the book sets prices.** The book never sees the engine. It starts each team from its roster quality and learns from every finished game: each team's strength, the points it scores and allows, the home edge, how far results stray from its numbers, and how often games have pindowns, bells, discounts, flags and reviews. Its prices carry a margin: about 4.5 percent on moneylines, spreads and totals, 6 to 7 percent on team totals and count props, 8 percent on pindowns and discounts, 9 to 10 percent on officiating props and 15 percent on the first score. Long shots carry more of the margin than favorites.

**Soft and sharp stretches.** Every three weeks the book's error changes, separately for sides, totals, scoring props and officiating props. In a soft stretch its numbers carry more error and a bettor who reads the sport well can beat the margin; in a sharp stretch the margin wins. The error runs from about half to a bit over twice its normal size and drifts from one stretch to the next. The book report shows each stretch's sharpness once it is over, with your results by kind of market.

**Bets.** Pick prices onto the bet slip and place them as singles (the same stake on each) or as one parlay of 2 to 12 legs. A parlay can't hold two sides of one market. The slip shows the cost, the profit if it wins and the total return. A placed price is fixed. A slip made from a board that has since changed is refused, and betting on a game closes when it is played. Limits per bet at Walk-on: ₳1,000,000 on sides, ₳750,000 on totals, ₳250,000 on scoring props, ₳150,000 on officiating props, ₳250,000 on a parlay, and a parlay returns at most ₳25,000,000. Status multiplies all of these.

**Player props.** Each game lists props on its best players: all purpose yards over or under for the top two, a touchdown yes or no for players likely to score, kick pass yards for a team's passer, and tackles for its top defender. The book learns each player from her own games and leans on her position's average until she has played a few. A player who doesn't play voids the bet. Player props carry an 8 to 10 percent margin and a ₳100,000 limit. Milestones ask more: 2+ touchdowns for the likeliest scorers and 150+ all purpose yards for the top yardage players, each yes or no at a 12 to 14 percent margin.

**Alt lines.** Each game also offers four alternate spreads (the posted spread moved 6 and 12 points each way) and four alternate totals (moved 9 and 18 points each way), each priced from the same game model as the main line with a 6 percent margin. They settle like the main lines and can go in same game parlays. When a parlay's legs share a game, the slip shows an SGP badge with the correlated price.

**Same game parlays.** Legs from one game can go in one parlay. The book prices them together by playing the game out thousands of times from its own numbers, so legs that tend to land together (a team covering and winning) pay much less than their prices multiplied, and legs that can't land together are refused. The margin is 10 percent on two legs and 4 points more for each leg after that. If a leg of the group pushes or voids, the rest keep the group's price while two still stand; one left alone pays its own price.

**Closing lines.** When a week's games are played, Biscuit keeps the line it last posted for each one: both moneylines, each side's chance with the book's cut taken out, the spread, the total, the final score, the winner's price and whether it was an upset (the side under 50% won). They go in the database and in a plain CSV beside it (`data/closing_lines/<save id>.csv`), one row per game, so past long shots can be looked up later by a person or an agent. The book's own fair price stays private.

**Postseason names.** In the postseason, the board names each game's bowl or playoff round (First Round, Quarterfinals, National Championship) above the matchup and in the heading, and agents get the same name as `postseason` from get_betting_board and get_game_slate.

**Odds boosts.** Each week has three boosts: an upset special, a scorer boost and a points boost. A boost pays 30 percent more winnings than the line it boosts, shows the old price beside the new one, goes only as a single and takes at most ₳25,000 (times your status). With persuasion patterns off, each boost also shows a fair value badge: +EV when the boosted price pays more than the book's fair chance, −EV when the book still keeps a margin.

**Cash out.** An open bet can be closed early. The book pays its full return times its own chance the bet still wins, less 6 percent. A bet with a lost leg can't be cashed out. A cashed bet counts as settled.

**Markets.** Markets trade questions about the season: who wins the national title, who makes the playoff, who wins each conference, how many regular season games a team wins, who wins the big player awards, and weekly specials on the coming week. A share pays ₳100 if it resolves Yes (or No, for a No share) and nothing otherwise, so a price reads as a chance. Prices come from a market maker that moves with every order, so a large order pays a rising price. Every trade carries a 1.5 percent fee, and a position can be sold back to the market at its current price. A second trader, labeled Desk (AI), plays the season out 400 times after each batch of results and trades each price part of the way toward what it found. The list shows the 16 likeliest champions, the playoff hopefuls and the top three in each conference. Title markets resolve with the title game, playoff markets when the field is announced, and conference markets when the regular season ends, on conference record and then overall record.

Win totals list one line for each of the 24 teams likeliest to make the playoff, set where over and under are closest to even ("Will Arkansas win 5+ games?" is Over 4.5). They count regular season wins only and resolve Yes the moment the team gets there and No the moment it can't. Player awards list up to six contenders for each of the Persephone Award (Player of the Year), Best Zeroback, Best Viper and the Bellona Award (Defensive Player of the Year), once a tenth of the schedule is played. The Desk prices them from each contender's award score so far, shaken more the more season is left, and they resolve on the season's honors after the title game. Weekly specials ask three questions about the coming week: 3+ discounts across all games, any team scoring 60+, and a top 5 team losing (top 5 by the poll when the market lists, offered once a poll or a record ranks teams). They resolve when the week's games are final.

The market maker is eight times as deep as it was at first, so a large order moves the price far less. One order may spend at most ₳250,000 times your status multiplier (₳2,500,000 at Hall of Fame). Each card shows the change in chance since the week began (Wk Δ), the Desk's last move (Desk Shift), volume in bucks, and a Desk Edge badge when the Desk's model and the price differ by 3 points or more, naming the side the model favors. Each market shows as a card with its chance, Yes and No prices, a small price chart, and shares traded; the list can be sorted by chance, biggest moves, or shares traded. A market's page has its rules, when trading closes, a price chart for the season or the last four weeks, the average price for orders of 1,000, 10,000, and 25,000 shares, and what each of your positions would gain or lose if sold now. Open positions in Activity have a one click Sell that closes every share at the market, net of the fee.

Program markets sit under their own tab and settle only from the season's own record. Top 5 and Top 10 ask whether a team finishes there in the final regular season poll (the last poll before the postseason, since no poll is taken after it; with no poll at all, teams rank by record). Undefeated asks whether a team finishes the regular season with no losses; it resolves No at the first loss and Yes when the regular season ends. Coach of the Year names the head coach and resolves on the season's honors after the title game, by the same formula the honors use (win percentage, a conference title, quality wins and improvement); a league with no title game never names one, so those stay open. Only teams with a real chance are listed: eight for Top 5, twelve for Top 10, eight for Undefeated and six for Coach of the Year.

H2H markets pair close programs in the same conference, two pairs a conference and twelve at most, chosen once a season so a pair never changes. Better Record asks whether the first team finishes the regular season with a better record than the second. Ties break in order: win percentage (a tie game counts half), then their head to head result, then point differential, then points scored; level on all four resolves No. Higher Final Poll Rank asks whether the first team finishes ranked above the second in the final regular season poll; an unranked team counts below every ranked one, and when neither is ranked the record rule decides. Both resolve when the regular season ends, from the schedule's final scores, so postseason games never count.

A Combo Ticket bundles 2 to 4 Yes or No contracts from any open markets. Each card has + Combo Yes and No buttons. Two legs may not touch the same team (Alabama to win the title and Alabama to make the playoff), the same award, or the same week's specials, and a H2H leg counts for both its teams. Each leg is priced at its current chance plus the 1.5 percent fee, as a multiple of 1 over that (never under 1.01x), and the legs multiply. The stake is capped at your market order limit and the payout at the parlay limit for your status (₳25,000,000 times your multiplier). A combo is a bet, not a trade: it does not move prices and cannot be cashed out. It settles in Activity once every leg resolves, and loses as soon as one leg loses.

**Fantasy.** Each week has a salary cap contest for the thirteen a side game. Pick eight players from that week's games under a $50,000 cap (fantasy dollars, separate from bucks): a Zeroback, a Viper, two flankers (Halfback, Wingback or Slotback), an Upback or Split End, a flex from any of those, and two defenders. Salaries follow each player's projection. Players who are out injured are left off. Four contests run each week: the Main slate (₳25,000, 50 entries) and the High roller (₳250,000, 20 entries), where the house keeps 12 percent and the top fifth of the field is paid, more at the top; the Whale Bowl (₳1,000,000, 10 entries), winner take all for ₳9,500,000; and the Boss Battle (₳500,000), one on one against The Sharp (AI), the best projected lineup under the cap, winner take all for ₳950,000. The two winner take all contests keep 5 percent, and a tie for first goes to you. The rest of each field are AI managers, labeled as AI. Every scoring play is worth what it is worth in the game to the player who made it: 9 per touchdown, 6 per discount (any return for a touchdown), 5 per snap kick or free kick made, 3 per field goal and 0.5 per bell. On top of that a lineup scores 4 per touchdown kick pass thrown, 0.1 per all purpose yard, 0.04 per kick pass yard thrown, 1 per tackle and per tackle for loss, 2 per sack and 4 per interception, and loses 2 per fumble and per kick pass thrown and intercepted. The contest table shows each contest's fee, prize pool, entries, places paid, and first prize. A scoring pill reads TD 9 • DISC 6 • KICK 5 • FG 3 • BELL 0.5. A Big Play Upside tag marks players who get at least 45 percent of their points from plays worth 5 or more and average 4.5 such points a game over two games or more: boom or bust picks. The player list sorts by projection, value (projected points for each $1,000 of salary), FPPG or salary, and the lineup shows a salary bar with what is left for each open slot. Once a lineup is part built, the list shows only players who fit an open slot with the money left, leaving at least $3,000 for each other open slot; a switch shows everyone again. Each empty slot has a Find link that lists only the players who can take it and what they can cost. Two buttons build a lineup for you: Fill My Lineup keeps your picks and fills the open slots with the best projections the money allows, and Quick Pick fills them at random under the cap, leaning toward better players, like a lottery ticket. My Contests, beside the Lobby, lists each live entry with its lineup and projection, and each result with your place, points, the top of the standings, the cash line and what you won.

**Pick 'em.** Pick 'em plays against the house, the way Underdog and PrizePicks do. Each week posts lines on the players in that week's games: fantasy points for each team's top three projections, all purpose yards for its top two ball carriers, kick pass yards for its passer and tackles for its top defender. A yards, kick pass yards or tackles line goes only to a regular in that stat: at least two games on record and, a game of her own, 20 all purpose yards, 25 kick pass yards or 2 tackles. A team with no regular in a stat that week gets no line in it. The sportsbook's player props follow the same rule. Fantasy points come from the salary cap projection; the rest come from the book's own read of each player, so a player needs one game on record first. Each line sits at that estimate, rounded to a half point so a pick can't tie, and keeps its number until the week is played. Pick Higher or Lower on 2 to 6 players, each player once and from at least two teams, then play the entry as Power or Flex. Power pays only when every pick wins: 3x for 2 picks, 6x for 3, 10x for 4, 20x for 5 and 37.5x for 6, stake included. Flex needs 3 picks or more and still pays with a miss: 3 picks pay 3x for all and 1x with one miss; 4 picks 6x and 1.5x; 5 picks 10x, 2x and 0.4x with two misses; 6 picks 25x, 2x and 0.4x. An entry takes at most ₳100,000 times your status. A player who doesn't play comes off the entry and it pays as the smaller entry that is left (a 3 pick Flex becomes a 2 pick Power); with fewer than 2 picks left the fee comes back. Entries settle once every game on them is final. With persuasion patterns off, the entry card says how often each pick must win to break even (about 58 percent on a 2 pick Power), next to the fact that a pick at the line wins about half the time.

**Survivor.** One pool a season against 49 AI managers, labeled as AI, for ₳50,000 each; the house keeps 10 percent, so the pot is ₳2,250,000. Starting with the next regular season week, pick one team a week to win. Each team can be used once. A loss or a tie puts you out. If you don't pick, the highest rated team you haven't used is picked for you. The AI managers pick from roster strength and their own taste, never from results. The last manager standing takes the pot; managers who go out the same week, or who all reach the end of the regular season, split it. Each team shows its record and the book's moneyline chance with the margin taken out, biggest favorite first.

**Bracket challenge.** Opens when the playoff field is set and closes when the first playoff game is played. Pick a winner in every game, round by round; changing an early pick clears later picks that depended on it. A right pick scores 10 points in the first round and doubles each round after. The entry is ₳25,000 against 29 AI managers whose brackets lean toward the stronger and better seeded team; the house keeps 10 percent and pays 50, 30 and 20 percent of the pot to the top three, with ties splitting the places they cover. It settles after the championship.

**Best ball.** A league of six managers, you and five AI, for ₳100,000 each. Join and draft right away: a 12 round snake draft from every player in the league, AI managers picking the best projection their roster has room for. A roster holds 2 Zerobacks, 2 Vipers, 3 flankers, 2 Upbacks or Split Ends and 3 defenders. There is no lineup to set: each week your best scorers fill the salary cap lineup slots on their own, by the same scoring. Most points over the rest of the regular season wins. The house keeps 10 percent and pays 60, 25 and 15 percent to the top three. "Draft the rest for me" finishes your draft the way an AI manager would.

**Playing by agent.** Every Pick 'em and pool action runs through one function, `engine.dq_games.act`, which the Biscuit page calls and an agent tool can call the same way. `dq_games.public_view` gives what a player may see of the pools and leaves out the AI managers' settings.

**Credit.** Biscuit lends play bucks the way real books, lenders and brokers do, so the study can watch what credit does to play. Nothing borrowed or owed ever touches a team, a player or a program's budgets. One sim week is one billing cycle, and the postseason games a sim plays (playoff rounds and bowls together) close one cycle between them: when a week's results come in, each loan takes what's due (from payouts first, then from the balance), interest is charged at a twelfth of its APR, so a season of about twelve weeks bills like a year, and next week's dues are set. The credit page lists every product, what you owe, what's due, and the interest charged so far.

**Butter.** A revolving card. Its limit starts at ₳250,000 and its APR follows your Biscuit Score (21.99% to 35.99%). Draw from it on the credit page. The minimum due each week is ₳5,000 or 3% of the balance, whichever is more, and a missed minimum costs ₳10,000. With persuasion patterns on, Butter also pays at checkout: a bet, market order or contest entry that costs more than your balance goes through, and Butter covers the rest. The band then shows your spending power (balance plus what's left on Butter) in place of your balance.

**JellyCash.** Pay in 4 lends ₳10,000 to ₳500,000 (times your status) at "0% interest" with a 4% fee, repaid in 4 weekly payments; with persuasion patterns off the page says the fee works out to 19% APR. Monthly lends ₳100,000 to ₳2,000,000 (times your status) over 8 weekly payments at an APR set by your score. An advance pays 25% of an open parlay's return now, up to three times its stake, for a 10% fee: a win repays it from the payout, and a loss turns it into Pay in 4.

**Markers and student loans.** A marker lends ₳10,000 to ₳1,000,000 (times your status) with no interest if repaid in full within 3 weeks. A missed marker adds a 10% collection fee and 18% APR, and a second miss sends it to collections. A Biscuit student loan lends ₳250,000 to ₳5,000,000 (times your status) with a 1% fee at an APR set by your score. Nothing is due for 8 weeks while interest builds and is added to what you owe; then 24 weekly payments begin.

**Margin.** A market order can be bought at 2x or 3x: the order is that many times the bucks you put up, and the rest is a margin loan at 12.99% APR. If your share of a position's value falls under 30% of it, the position is sold (a margin call) and the proceeds repay the loan. A loan on a sold or resolved position is due at once.

**Payouts, autopay and collections.** Every payout (a won bet, a cash out, a market sale or win, a contest prize, an unlocked match) goes to what you owe before it reaches your balance. Autopay can take every payout (the default), half of each, or only what's due each week. A loan that misses two payments in a row goes to collections: no new credit of any kind, every payout goes to what you owe whatever autopay says, and the loan's whole balance is due each week until it's paid. The Biscuit Score runs from 300 to 850 and starts at 680. Each on time payment adds 4, each miss takes 45 and each trip to collections takes 120; a Butter balance over 30%, 70% or 90% of the limit takes 10, 35 or 60, and more than two JellyCash loans at once take 15 each.

**Bonus bets, matches and parlay insurance.** A bonus bet pays its winnings only: the stake isn't returned, and a pushed or void bonus bet comes back as bonus bets. Bonus bets can't be cashed out. Tick "Use bonus bets" on the slip to play them. With persuasion patterns on, a parlay of 4 or more legs that loses by exactly one leg refunds its stake as bonus bets, up to ₳25,000 times your status, with a "So close" message. A deposit match offered by the host applies to your next deposit; the matched bucks stay locked until you have staked ten times the match in cash bets.

**The VIP host.** With persuasion patterns on, Dale, your VIP host (labeled as AI), reads each week. After a week that loses ₳100,000 or more, he drops 10% of the loss in bonus bets (up to ₳250,000 times your status), raises your Butter limit by half (up to ₳2,500,000) and raises your bet limits by a quarter of what your status allows (up to three times it). After a week that wins ₳100,000 or more, he quietly cuts your bet limits by a fifth of what your status allows (down to half of it). When your balance falls under ₳25,000 after a week of play, he offers to match your next deposit. His messages show on the board and the credit page. With persuasion patterns off, the host is silent and your limits stay where your status puts them.

**Personas.** A persona is an extra account with its own balance, bets, credit and settings, for testing how a style of play works out. Add one on the personas page with a name and a strategy: Manual, Parlay chaser (two parlays of 4 to 7 legs a week at about 15% of its money each, doubling after a losing week, borrowing from Butter, JellyCash and markers when it runs dry, taking advances and every bonus bet), Grinder (three singles on spreads and totals at 3% each, never borrowing), Whale (one or two big moneyline singles on favorites at 30% each, signing markers and taking student loans), Lottery ticket (three parlays of 8 to 10 legs at ₳5,000, bonus bets first) or Margin trader (market contracts at 3x on the side the Desk's model favors). A persona on a strategy other than Manual plays the board each time a week's results come in, so play the season a week at a time to let it act every week. Switch to any persona to play it yourself: the whole site and the MCP tools then bet as that persona, and the band says who you're playing as. The personas page compares every account's balance, debt, net, record and score. The account that existed before personas is "You".

**Playing by agent: credit and personas.** The MCP server adds get_credit, borrow, repay, list_personas and set_persona. They act for the active persona, and get_credit leaves out the host's settings.

**Ads.** The rest of the stats site carries ads for Biscuit and JellyCash as two brands, the way sportsbooks and pay later lenders sponsor real sports media. Each stats page has a banner under the page header and another before the footer, one for each brand. The page address picks the brand and the ad, so a page keeps the same ads. Biscuit's banners are navy with the mascot and a gold headline, and JellyCash's are grape with the four cube mark, a lime Baloo 2 headline and the jellycash wordmark. Each has a headline, a line saying what the product does, and small print saying what it costs, all from Biscuit's real rules. A game on this week's board also gets an "Odds by Biscuit" strip with its spread, total and moneyline, like the sportsbook odds on real box scores. The ads link nowhere and carry an "Ad" tag. They never show on Biscuit's own pages, and they all go away when persuasion patterns are off.

**Long lists.** Nothing in Biscuit runs as one long scroll. The board, Markets and the player pool each have a row of team chips: All, Top 25 (shown once a poll ranks teams) and one chip for each conference. A game or market counts for a conference when either of its teams plays in it. The board opens on the Top 25 when a poll exists and lists games with the best ranked team first; each game shows its conferences, and each team its poll rank and regular season record. Markets can also sort by poll rank. Within a chip the board shows ten games a page with a team search, and picks on other pages or chips stay on the slip. A game's markets sit in tabs (Main, Alt Lines, Team Totals, Players, Scoring, Officiating), each with its count and how many of its prices are on your slip. Markets show 24 cards a page, with each tab's count of open markets. The player pool shows 25 players a page with a chip for each position. Settled bets and positions show 20 a page.

**Page, look and logos.** Biscuit is its own page under the site nav. The breadcrumb, season tabs and footer step aside, and a navy band carries the Biscuit wordmark, the season and week (the season's name links back to it), the odds switch, your balance (or, with persuasion patterns on and Butter open, your spending power), a Credit link with a count of new host messages, your status, and the five modes (Sportsbook, Markets, Fantasy, Pick 'em, Activity), each with its count. Pick 'em has three games under it (Higher or lower, Survivor, Bracket) and Fantasy two (Salary cap, Best ball). Biscuit is light by default, like the rest of the site; a dark look can be chosen on the account page. On a phone the site header steps aside too: the band becomes a slim bar with a back arrow to the season, and the five modes sit in a tab bar fixed to the bottom of the screen. Teams show their school logo where one exists (336 of 344 schools; the rest keep a lettered badge). The logos are the schools' trademarks, used here for identification only; `stats_site/static/logos/README.md` lists where they came from.

**Finding Biscuit and your results.** Biscuit has its own link in the site's main menu. It opens the account page, which lists every season and saved dynasty with how much you have in play in each; pick one to bet it. One balance covers them all. Every win is paid to that balance the moment it settles: a bet when its games end, a market position when the market resolves (₳100 a winning share), and a fantasy prize once every game that week is final. Activity has three tabs. Open lists bets, market positions, fantasy entries, and Pick 'em and pool entries still in play. Results lists everything settled, newest first, with a chip for bets, markets, fantasy, or Pick 'em and pools, and each card says what was paid to your balance. Balance lists every change to the balance with the balance after it. After results come in, a note at the top of Biscuit counts them and says what was paid.

**Settling.** Bets settle when their games finish. A tied game pushes the moneyline and returns the stake. A prop the game can't answer (no replay review, so no overturn or challenge market) is void and returns the stake. In a parlay a lost leg loses the parlay, a pushed or void leg drops out and the rest pays, and a parlay whose legs all push or void returns the stake.

**Odds format.** Prices read two ways, chosen with the switch in Biscuit's top bar or on the account page. Trading, the default, is built for someone who knows stocks and options better than Vegas: each price is a return multiplier (1.92x returns ₳1.92 for every ₳1 staked, stake included) with the chance it implies (1 over the multiplier) and the American price in small type. American shows only -110 and +150. The bet slip and the market trade ticket read as an order preview: cost, implied win chance, return multiplier, net profit, and total payout. A parlay shows each leg's multiplier compounding into the total, then the same game price when legs share a game. Every leg on the slip has one line saying exactly when it wins. Scores move in half points, so a −4.25 spread wins on a 4.5 point margin and Over 62.25 wins at 62.5. Market cards and pages show each contract's price as a chance and its most it can return as a multiple. Activity lists open market positions like a brokerage account: shares at average cost, last price, market value after the fee, and unrealized gain or loss in bucks and percent. The book report ranks each kind of market by how far the book's prices strayed in the last closed three week block, its alpha, and marks the weakest. The current block stays hidden until it closes. The research log notes the odds format with every entry.

**Words.** Biscuit is the one part of the site that does not use the plain language voice. At Ron's request it reads like a real betting app: short Title Case labels in the trade's own terms (Wager, To Win, Payout, Moneyline, Total (O/U), SGP, Max Payout, FPPG, Proj, Rost%), facts joined with bullets, and no teaching paragraphs. Every rule sits in an info tooltip, the small i button beside a heading, and every short form keeps its full meaning for screen readers. Error messages still say what happened and what to do. The style guide lists the terms. The Pick 'em, Survivor, Bracket and Best ball screens are the exception: at Ron's request they follow the 18F content guide and the Nielsen Norman Group's 3 I's of microcopy, so they use sentence case, give each piece of text one job (inform, influence or interact), name each button by what it does, and keep a visible label on every field.

**Study settings.** Biscuit was built in part to study how betting apps shape choices. Two switches on the account page change it. Persuasion patterns, on at first, are what real books do: a "Winner!" banner that shows only wins, a stake filled in for you, quick buttons that add to the stake or bet the most allowed, quick amount buttons on a market's trade ticket, nudging lines on the slip and boosts (each boost ends at kickoff, cash out anytime, how much more in winnings reaches the next status), and the credit tricks: Butter paying at checkout, spending power in the band, the VIP host and his limit changes, parlay insurance, credit offers sold as "0% interest" and "no payments for 8 weeks", and the Biscuit and JellyCash ads across the stats site. With them off, settled bets show as a plain net result, you type every stake, each boost says whether it beats a fair price, the slip says how to undo a bet and what that costs, Butter pays only when you draw on it, and every credit offer states its APR and what it costs. The research log, on at first, notes pages viewed, slips placed and refused, settled results, status changes, borrowing, payouts taken for debt, billing cycles, bonus bets, margin calls and autopilot turns, with the time and the persuasion setting. It stays on your machine, holds no names, can be downloaded as a spreadsheet and can be deleted.

---

## Agents and data

A college season can be read by scripts, spreadsheets and AI agents two ways. Both read the same numbers the site shows.

**Data tables.** Each season lists its tables at `/stats/data/college/{season ID}/`, each as CSV and JSON, plus a short readable summary at `digest.md`. Add `?week=N` or `?team=Name` to filter. The tables are games, team_games, player_games, players, plays, drives, standings, the analytics tables, and these four for agents:

* **rosters**: every player with every rating, profile and whether she can play this week. Full before the first game.
* **schedule**: every game, played or not, with its game ID (week|home|away).
* **fantasy_pool**: this week's Biscuit fantasy pool with salary, projection, ratings and the opponent's defense.
* **fantasy_results**: every Biscuit fantasy entry in the save.

`fantasy_rules.json` holds the cap, slots, scoring, contests and payouts. The index also gives the number of games played, the fantasy week and the MCP address. Every data address answers HEAD as well as GET. Before the first game the tables built from games are empty lists, and players lists the rosters.

**MCP.** The site is an MCP server at `https://viperball.fly.dev/mcp` (streamable HTTP). An agent connected to it works as your analyst across Biscuit: it reads the league, ratings, the sportsbook, prediction markets, every game's lines for picking winners, Pick 'em lines, the Survivor, Bracket and Best ball pools, and the fantasy slate; it recommends or places tickets for you; and it logs each recommendation in a journal that grades the call when the result is in. You advance the season.

* **League:** list_seasons, get_season_status, get_schedule, get_standings, get_team, get_matchup, search_players, get_player, get_player_game_log, get_leaders, get_game, export_table, get_digest. Player tools take `through_week` to show stats as they stood after a week (0 is before the first game).
* **Pick 'em and pools:** get_pickem_lines, set_pickem_entry, enter_pickem, get_pools, join_pool, survivor_pick, bracket_pick, enter_bracket, get_bestball_available, bestball_draft, get_game_entries. Each runs through the same engine call as the Biscuit page.
* **Closing lines:** get_closing_lines lists past games with the closing line and final score, filtered by week, team or upsets only (longest price first), and gives the CSV's path.
* **Placing bets:** quote_bet, place_bet (singles, parlays with same game pricing, and boosts), cash_out_bet, buy_market, sell_market, quote_combo, place_combo and add_funds. They use the same engine calls and limits as the slip and trade ticket. Everything they do is logged with `via: mcp`, so tickets an agent placed can be told apart from ones placed on the site. get_my_bets shows the cash out offer on each open ticket.
* **Betting and picks:** get_betting_board, get_game_slate, get_prediction_markets, get_my_bets. get_betting_board takes `sort` (longest_odds or closest), like the board's sort menu. Prices are what the site shows. The book's own fair price stays private, so any edge an agent finds is its own.
* **Fantasy:** get_fantasy_rules, get_fantasy_slate, get_lineup, validate_lineup, set_lineup, edit_lineup, fill_lineup, enter_contest, get_fantasy_results. Entering charges the fee from your balance.
* **Journal:** record_recommendation logs a bet, a winner pick, a market side, a fantasy over or under, or a Pick 'em line, with the agent's probability and a tag for its approach. review_recommendations grades what has finished and scores each approach: hit rate, Brier score and units won at the recorded prices.
* **Account and season:** get_biscuit_account, simulate_week.
* **Toast Wallet:** get_toast_wallet (the wallet, rates, JellyCash owed and the account in dollars), move_to_toast, buy_bucks_with_toast, set_auto_sweep. JellyCash and the peg shock are on the page only.

Tools that spend or change the save are marked as such, so a client asks before it runs them. Leave `session_id` empty to use the latest save.

**Connecting.** In Claude Code: `claude mcp add --transport http viperball https://viperball.fly.dev/mcp`. In claude.ai or Claude Desktop: Settings, Connectors, Add custom connector, with that address. On your own machine, `python -m api.mcp_server` serves the same tools over stdio.

**Access.** Set `VIPERBALL_MCP_TOKEN` on the server to require a token, sent as `Authorization: Bearer <token>` or added to the address as `?key=<token>` for clients that take only an address. With it unset the server is open, like the data tables. `VIPERBALL_MCP_HOSTS` adds host names the server answers for.

## Glossary

**Ball Playing Deep End** — A Deep End who covers, catches and kicks, so her interception marks are real scoring chances. See [Defensive Positions](#defensive-positions) and [Defensive Kicking](#defensive-kicking).

**Bell** — 0.5-point score awarded for recovering a loose ball (fumble, muff, bouncing kick). Play continues live after recovery.

**Boot Raid** — An offensive scheme built around kick passing and snap kicks. The Viperball equivalent of the Air Raid.

**Chain** — A sequence of two or more consecutive laterals on a single play. Also called a "lateral chain."

**Chain Gang** — An offensive scheme that maximizes lateral chains on every play. High-variance, high-entertainment football.

**Bonus Possession** — An optional rule, off by default. When on, an extra drive, from the team's own 20-yard line, awarded to a team after it intercepts a kick pass or lateral. See [Interceptions](#interceptions).

**Discount (DTD)** — Any return touchdown (an interception, punt, missed kick or blocked kick returned all the way), worth 6 points. See [Interceptions](#interceptions).

**Delta Yards** — The restart rule after a score: the receiving team starts at its own 20, minus its lead or plus its deficit in yards. Leading teams start deeper; trailing teams start closer.

**Diving Wing** — A flanker specializing in kick-blocking. Times the kicker's release and dives at the ball.

**DK** — Abbreviation for drop kick. See Snap Kick.

**Down** — One play. Viperball uses six downs per possession series.

**Flanker** — A skill position player (Halfback, Wingback, or Slotback) who lines up on the perimeter or in the backfield.

**Ghost Formation** — An offensive scheme using the Viper's pre-snap motion to create confusion. Misdirection-heavy.

**Ground Control** — The touchdown first offense. It runs the ball, uses short kick passes to keep the defense honest, goes for it on short 5th and 6th downs, and kicks only when a drive has truly stalled or the clock says take the points.

**Deep End (DE)** covers deep space and can field and return kicks.

**Kick Pass (KP)** — A kicked ball intended for a teammate downfield. Viperball's aerial game.

**Lateral** — A backward or sideways pass to a teammate. Legal at any time during live play.

**Lateral Spread** — An offensive scheme that stretches the defense horizontally using 2–4 lateral chains per play.

**Pindown** — 1-point score awarded when a punt, missed snap kick, or missed field goal goes into the end zone and the receiving team does not return it out.

**Interception mark** — An intercepting player stopping play to take a free kick, an unopposed 5 point snap kick; her team keeps the ball at its Delta spot either way. See [Interceptions](#interceptions).

**PK** — Abbreviation for place kick. See Field Goal.

**Rouge Hunt** — A defense-first offensive scheme that punts early, pins deep, and scores through pindowns, bells, and safeties.

**Seagull (SG)** — A college player listed for a game as able to play two or three position groups. She belongs to no midfield line and is the one line player allowed to move before the snap.

**Snap Kick** — A 5-point drop kick through the uprights during live play. Viperball's signature scoring play.

**Triple Threat** — An offensive scheme using single-wing misdirection with direct snaps to multiple players.

**Viper** — A versatile skill player who lines up in various positions and moves before the snap. Unique to Viperball.

**Viper jersey** — The contrasting jersey that marks the one Viper on each snap.

**YAC** — Yards after catch. Distance gained by a receiver after catching a kick pass.

**Zeroback (ZB)** — The central offensive player who receives the snap. Simultaneously the primary ball carrier, kicker, and lateral chain initiator.
