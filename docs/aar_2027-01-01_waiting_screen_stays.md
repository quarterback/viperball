# AAR: the waiting screen stays while a sim runs

Date: 2027-01-01

## What Ron reported

Viperball has a waiting screen, but it lets you click around while you wait,
so the screen does not stay. The game should show that it is working for as
long as it is working.

## What was happening

A sim runs in the background. Pressing Simulate put the waiting screen up,
and then the season page loaded and the screen went away. The sim was still
running. A small note on the season page said so, and every other page said
nothing, so you could walk around a season that was still being played.

That was built on purpose for the website, where a phone might lock in the
middle of a sim. In a desktop game it reads as the game doing nothing.

## What changed

`_wait_overlay.html`: while a sim is running, the waiting screen is up on
every page from the first moment the page is drawn. It covers the window,
shows the stadium pictures in turn, says what is being simulated and how
far it has got, and asks the game every second and a half whether it is
done. When the sim ends it opens that sim's results. If the game stops
answering for a while, the screen comes down so the window is not held
for good.

The menu bar already knew whether a sim was running, so the screen reads
that and nothing new was added to the pages.

## How it was checked

In a browser, with a new season:

- Before any sim: no waiting screen.
- After pressing Simulate week 1: the screen was up, read "Simulating week
  1" and covered the window.
- Opening Standings by its address, and then Saves, which is outside the
  season: the screen was up on both.
- 93 seconds later the sim ended, the screen came down and the page was
  week 1's results.

## Not checked

- No test suite was run, as Ron asked.
- A sim that ends in an error.
- Pro and WVL, which are on ice and have their own sims.
- The desktop window itself.

## The bracket's names did not fit

Ron played a 24 team playoff and sent the bracket: "Va...", "Tex...",
"Flo...". The bracket was only ever seen with eight real teams, where the
boxes are wide. At 24 the boxes were 126 px and left about 33 px for a name.

What changed, in `router._playoff_tree`:

- **The championship sits above the two semifinals**, as in the picture Ron
  sent first, and no longer has a column of its own. A 24 or 32 team
  bracket is eight columns and not nine.
- **A color edge replaces the color dot**, which gives the name its width.
- **A big bracket uses the smaller text size.**
- **A name that will not fit is shortened the way a printed bracket does
  it**: Miss. St., W. Virginia, Cent. Mich., C. Carolina. If that is still
  too long the school's abbreviation is used (UNCG). The full name is in
  the tooltip and is what a screen reader says.
- The fit is worked out from letter widths measured in a browser, not
  guessed.

Checked by drawing brackets of 4, 12, 16, 24 and 32 teams from the schools
in Ron's field, in the real page: no name cut off, no heading cut off, no
boxes overlapping, no sideways scroll. The 24 and 32 team brackets end 841
px down a 900 px window. The games in those were made up. The real eight
team bracket was checked as well.

## A question Ron asked: why is every team "At large"?

It is a rule in the engine, not a fault in the table. Conference champions
get automatic bids only when the field has room for every champion. The
league has more conferences than a 24 team field has places, so nobody gets
one and the field is the top 24 by power index. The README does not state
this rule. It was left as it is and put to Ron.

