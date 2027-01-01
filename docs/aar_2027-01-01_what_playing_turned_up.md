# AAR: what playing the games turned up

Written 2027-01-01. Covers the work after the navigation rebuild, across all
three games: Play to Clinch (tennis), Superinnings (baseball) and Viperball.

The day before was spent building. This run started when Ron sat down and
played. Nearly everything in it is something he hit in the first hour, and
most of it could not have been found any other way.

Each piece has its own record: in this folder
`aar_2027-01-01_waiting_screen_stays.md`, `aar_2027-01-01_awards_weights.md`
and `aar_2027-01-01_how_the_field_is_picked.md`; in the baseball repository
`docs/aar-waiting-screen-gender-and-auction.md`; in the tennis repository an
addendum to `docs/AAR-title-screen-and-waiting-pictures.md`.

## What Ron hit, and what it turned out to be

**Tennis: "are the downloads up to date? The releases page doesn't show it."**
They were, built from the exact commit his new 5.00 release pointed at. The
page hid it three ways. The two entries holding the files showed the day
they were first made. Both were marked as pre-releases. And 5.00, the one
marked Latest, had no game in it. Now each build writes its date and commit
at the top of its entry, and a release he publishes gets the game built
from it and attached.

**Baseball: "the game just sits there."** Building a league took 41 seconds
with nothing on screen. The waiting screen built the day before only
covered the Sim buttons. Every form and every button that asks the server
for something now gets it.

**Baseball: "0 players sold across 0 lots."** The auction had run. The
message read a field the auction's report does not have, and had said 0 and
0 after every auction ever run at league creation.

**Baseball: "I asked for women and got men."** The Female choice was dropped
for every ready-made setup, which is every setup on the list. The form said
it applied to both kinds of league and only applied to one.

**Viperball: "the loading screen doesn't stay."** A sim runs in the
background, so the screen went away on the next page while the sim carried
on. That was built on purpose for a phone. In a desktop game it read as the
game doing nothing. It now stays up on every page until the sim ends.

**Viperball: the names don't fit in the bracket.** He played a 24 team
playoff and got "Va...", "Tex...", "Flo...". The bracket had only been seen
with eight real teams.

**Viperball: "every team is At large. Is that intentional?"** It was the
rule working. Champions get automatic bids only when every champion fits,
and his league has 30 conferences for 24 places. Nothing in the game said
so.

**Viperball: the awards all go to Zerobacks, and to freshmen.** True, and
by construction. A yard thrown by kick pass counted nearly the same as a
yard gained with the ball.

## The numbers

| What | Before | After |
| --- | --- | --- |
| Baseball, sign of life during a 41 second league build | none | a picture and a line saying what is happening |
| Baseball, message after an auction that sold 481 players | 0 sold across 0 lots | 481 sold across 1,350 lots |
| Baseball, first names in a league asked for as women's | all men's | women's |
| Viperball, room for a name in a 24 team bracket | about 33 px | about 82 px |
| Viperball, names cut off at 24 and 32 teams | most of them | none |
| Viperball, Zerobacks in the top 25 for player of the year | 23 | 5 |
| Viperball, freshmen and sophomores in that 25 | 11 | 4 |
| Viperball, outlets naming the same freshman Zeroback | all three | none |
| Viperball, rank of a Wide Monitor with 21 interceptions | 147th on defense | 7th |
| Viperball, positions with nobody on the All-CVL first team | three | none |

The Viperball figures come from one finished test season, worked out again
from the same games under the old weights and the new.

## How the awards were settled

An analyst agent read the season and sent three briefs. They were treated
as leads, and each claim was checked against the code and the season before
anything was changed.

- **Right:** kick-pass yards were inflating the Zeroback. The code had 0.35
  to 0.45 against 0.40.
- **Right:** a nine game season could lap a twelve game one.
- **Right:** the Wide Monitor could not win on defense.
- **Wrong:** defensive linemen were not sweeping the defensive awards.
  Rovers were level with them, and a Rover was first.
- **Already fine:** the Upback was credited for blocking, and the Split End
  had her own place and her own score.
- **Not wanted:** the brief gave every outlet the same correction. Ron
  wants the outlets to disagree, and said the analyst did not know that.
  Each voter now has its own weights. The Associated Press still leans to
  the Zeroback and can still reward nine hot games.

One question went back to Ron: should All-CVL teams have a place for a
lineman? His answer was wider than the question. Every position gets
someone, and the old idea of skill positions only was wrong. Each team is
now sixteen places.

## What went wrong

- **The bracket shipped having been seen at one size.** Eight real teams
  looked fine. The record of that work said the larger sizes had only been
  laid out with made up games, and that was the size Ron played first.
- **A test had been failing for a day.** An earlier change to the tennis
  Mac build broke its own test, and the test was not run because Ron had
  asked for no more test runs. One test that reads the file being changed
  should still be run.
- **The first awards fix gave three outlets one shared correction.** It
  made them agree more. Ron's design is that they disagree.
- **Two weights were wrong on the first try and caught by measuring.** The
  two-way bonus was set at twelve tackles, which three in ten offensive
  players reach. Blocking yards at full weight replaced eight of the top
  ten linemen. Both were counted on the season and changed before merging.
- **The waiting screen during a league build was never pictured.** The test
  browser will not take a picture while a form is being sent. The server's
  log and a picture of the auction stand in for it.

## Not checked

- Nothing was opened on a real Mac or Windows machine. Every check ran in a
  browser, in the engine, or in a build's own start up check.
- The Viperball awards were worked out again on one season.
- A Viperball playoff has not been played under changed selection rules.
- Baseball: the start screen's new Players choice was not played through,
  and youth players in a women's league were not looked at.
- Ron asked for no more full test runs. Only the tests that read the files
  being changed were run.

## Still open

- **The usual playoff rules were not changed.** The analyst's complaint
  stands: half of the Power Index is about who you played, and scoring
  margin stops counting at 20 points a game. Ron can now see that and
  change it in the game. Whether the usual rules should move is his call.
- **A season already finished keeps its awards and All-CVL teams.**
- **Ron's women's baseball league keeps its men's names.** It needs a new
  game.
- **Scoring a player by her share of her team's offense** was suggested and
  not done.
- **The smallest text in Viperball** is still 12, against the 14 his own
  guide asks for.

## What is worth passing on

1. **Playing finds what building cannot.** A bracket at 24 teams, a league
   asked for as women's, a 41 second wait: none of these are found by
   reading code.
2. **A message that says nothing happened may be the only thing broken.**
   The auction worked. The sentence about it was wrong.
3. **When the page hides the truth, fix the page.** The tennis files were
   current and the sim was running. Both looked stale or idle.
4. **A choice on a form has to reach every path the form can take.** The
   gender choice reached custom leagues and no ready-made one.
5. **Check an analyst's claims before acting on them.** Three were right,
   one was wrong, two were already handled, and one ran against what the
   owner wanted.
6. **Count before setting a number.** Twelve tackles sounded like a
   two-way player and described three in ten of them.
7. **A narrow question can get a wider answer.** Asking about linemen got
   "every position gets someone".
8. **Say what size a thing was seen at.** Then go and see the other sizes.
