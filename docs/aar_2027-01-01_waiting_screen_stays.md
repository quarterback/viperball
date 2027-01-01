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
