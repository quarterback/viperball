# AAR: showing how the playoff field is picked, and letting it be changed

Date: 2027-01-01

## What Ron asked

Why does a 24 team field say every team is "At large"? And, from an analyst
who read the season: the field looked wrong, with two 11-1 teams left out
and a 12-0 team seeded tenth. Ron wanted to be able to see how the field is
made, or to change it, in the game.

## What the code does

Nothing about it was shown anywhere. A team's Power Index is winning (40
points at most), strength of schedule (15), quality wins (20), games won
outside the conference (10), conference strength (5) and scoring margin
(10), less a penalty for bad losses. Half of it is about who you played.
Scoring margin stops counting at 20 points a game, so a team 30 better than
its opponents gets no more than a team 20 better.

Automatic bids go to conference champions only when the field has room for
every champion. Ron's league has 30 conferences and 24 places, so nobody
gets one and the field is the top 24 by Power Index. That is why the table
said "At large" 24 times. It was the rule working, not a fault.

## What changed

- The six weights and the number of automatic bids are now a season's own
  settings (`Season.selection`, defaults in `engine/season.py`). With
  nothing changed they give exactly the numbers they gave before.
- The Playoffs page has a new view, **How the field is picked**. It says
  the rule in words, including why nobody has an automatic bid when that is
  so. It shows each part of the score for the teams in the field and the
  ten below it. It has a box for each weight and for automatic bids, a Save
  button, and a button to go back to the usual rules.
- A change is kept with the save. It is refused once the field has been
  announced.
- The README records the rule.

The usual rules were left as they were. Whether schedule should count for
less and margin for more is Ron's call, and he can now make it in the game
and see what it does.

## How it was checked

In a browser: the view on a finished season (18 teams listed, the 8 in the
field marked, boxes locked). On a season in progress: the rule read "No
champion gets an automatic bid this season. There are 30 conferences and 24
places". Margin was set to 25, schedule to 5, quality wins to 15 and
automatic bids to 8, and saved: the page said Saved, the numbers moved, and
the rule read "The 8 best ranked conference champions". The button put the
usual rules back.

## Not checked

- A playoff was not played under changed rules.
- No test suite was run.
