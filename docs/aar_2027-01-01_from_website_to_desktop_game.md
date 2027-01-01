# AAR: from a website in a window to a desktop game

Written 2027-01-01. The work ran through December 31, 2026, in eight merges
(pull requests 524 to 531).

This is the story of one day's work on how you get around in Viperball. The
step by step log is `docs/aar_2026-12-31_getting_around.md`. The map of the
screens is `docs/information-architecture.md`. The choices Ron made are in
`docs/ui-decisions.md`.

## The report

Ron had just started playing Viperball as a desktop program. His report was
short. The game is built like a website. Played in its own window, you get
lost, and the only way back to where you were is to quit and start again.

That last part was the clue. Quitting worked because the main menu has a
Continue button, and Continue was the only link in the whole game that
pointed at your season.

## Counting first

Nothing was changed until the problem had numbers. A script opened every
page it could reach from the main menu and a fresh season, 104 kinds of
page, and wrote down what each one gave you for getting around. The common
paths were then played by hand: sim a week, open a game, a team, a player,
go back.

| What was counted | Result |
| --- | --- |
| Pages with a Back button | 0 |
| Kinds of season page that drew the season's own menu | 19 of 72 |
| Entries in the top bar | 13, every mode in the game |
| Entries in the top bar that led to your season | 0 |
| Tallest page | Standings, 48,626 px, about 53 screens |

The pages linked to each other well. As a website it was fine, because a
browser always has Back. The desktop window has no browser buttons. The bar
listed every mode and never named the game being played. Team, player, game
and coach pages dropped the season's menu, so the deeper you went the fewer
ways out you had.

## Two patches, and why they were wrong

The first fix kept the bar and added to it: Back and Forward, a second row
with the season's sections on every season page, and a link back to your
game from anywhere else. The count went to Back on every page and the menu
on 298 of 298 season pages. It worked, and it made the header two rows.

The second fix, which Ron picked from two choices, folded the thirteen
modes behind a Menu button.

Then Ron stopped it. The menus were still the old website bar with parts
bolted on, and he called it broken as it stood. He asked for the design to
start from how game menus are built, not from what was already there.

He was right, and the lesson is plain. Both patches answered "what is the
least that can be added to this bar". The right question was "what does a
game's bar look like".

## The model

Ron named the model himself: Tony La Russa Baseball. "We can improve a
model that worked." He said Out of the Park does not work for him, and that
Football Manager is cluttered but right to hide things.

The pictures and manuals were read again with that in mind.

| Game | What it does | What was taken |
| --- | --- | --- |
| Tony La Russa Baseball 2, 3, 4 | One bar of named menus that drop down: Main, League, Season, Manager, Utilities | The whole shape |
| Out of the Park | Menus, then a row of tabs, then a row of sub tabs, an icon rail, and a Continue button | Only the button that is always there |
| Football Manager | Top bars whose items drop down | Long lists live inside menus |
| High Heat 2004 | A season menu of four choices | Few top choices, named for what you do |

## What was built

One row, on every page.

- Back and Forward, written as words.
- The football, which opens the main menu.
- Six menus that drop down: Game, Season, Stats, My team, Biscuit, Tools. A
  dynasty adds one more.
- The name of the game you are in.
- The button that plays the next step, which reads Simulate week 7, or Play
  bowls, or Play playoffs.

The menus stay the same on pages outside the game. Open Biscuit or Search
and the Season menu still points at your season. The bar is 54 px tall. The
website bar was 123.

Ron's own design guide, Scrumptious UI, supplied two rules that shaped it:
no arrows and no three line menu sign, and a checker that was run against
the result at 19 window widths.

## The long pages

With the bar settled, the pages themselves were the next thing in the way.
Several held many pages' worth.

| Page | Before | After |
| --- | --- | --- |
| Standings | 48,626 px | 1,590 px, one conference at a time |
| A team | 13,432 px | 1,181 to 5,239 px across eight views |
| A player | 8,385 px | 2,247 px for the overview |
| Awards | 18,884 px | about 3,900 px, one week at a time |
| Ratings | 7,474 px | 1,334 to 3,172 px |
| Injuries | 11,978 px | 5,094 px |

The rule was to split by the question a page answers, not by its height.
Standings answered "how is my conference race going" and "how does every
team rank" on one page, so those became two views. A page that is one long
table was left whole, because it answers one question and cutting it would
break the comparison. Each view has its own address, so Back returns to the
view you were on.

## The bracket

Part way through, Ron sent a picture with no words: the playoff screen from
a football game, rounds on both sides meeting at the championship in the
middle, all in one window.

It was read as the form a bracket should take. The Playoffs page had the
data and listed it in columns under a banner and a heading. It now opens on
a bracket drawn that way, in Viperball's own look, with the champion named
above the final. It ends 661 px down a 900 px window.

One thing had to be learned from the engine first. Winners are not paired
in a fixed order: a top seed with a bye meets the lowest winner. So each
game's feeders are found by following its two teams back a round.

## The top of the page, and the type

Two more things stood between the player and the table.

The path line (Home / College / season) was doing a job the bar now did.
Ron chose to remove it. With the top ad moved to the foot and the title
made smaller, the first row of Standings went from 640 px down to 407, and
the rows on the first screen went from five to eleven.

Last was the text. The pages set type in 33 different pixel sizes, across
1,247 settings in 182 templates. Nine named sizes replaced them in one
pass. The same 54 pages were measured before and after: pages showing more
than eight sizes went from 50 to 3, and no page gained a sideways scroll.

## What went wrong

- **Two rounds of patching** before the design started from a model. That
  cost Ron two builds to look at and reject.
- **A worry reported without checking.** The list of risks said going Back
  could ask to send a form again. All 37 form routes were then read and
  none could. It should have been checked before it was written.
- **A script that wraps parts of a page** handled parts inside parts in the
  wrong order and broke the awards page. The first load caught it.
- **The first bracket code assumed a fixed pairing order.** Reading the
  engine corrected it before it was shown.
- **A full test run was started** near the end, and Ron stopped it. He
  wanted to play the game, not wait on it. After that only the tests for
  the pages touched were run, and for the last two changes none.
- **The top ad was moved to the foot without asking.** Ron asked for tables
  to start higher and the ad was in the way. It is recorded as a choice he
  can reverse.
- **Test runs left files behind** in the repository. They were removed and
  that folder is now ignored.
- **One page in 260 had no bar** in a walk of the site, and it was never
  identified.

## What was not checked

- The desktop window itself. Every check ran in a browser.
- A dynasty played in a browser.
- A bracket of 12, 16, 24 or 32 teams with real games. Those sizes were
  laid out with made up games: every game drawn, no cards overlapping.
- Most pages after the type change. All 54 were measured and five were
  looked at.
- Three tests fail with and without this work and were left alone.

## Still open

- Whether the smallest text goes from 12 to 14, as Scrumptious UI asks.
  Dense stat tables are the cost.
- The season overview is 3 px too wide on a phone. The cause was not found.
- Pro and WVL are on ice until Ron asks.

## What is worth passing on

1. **A website in a window is not a desktop game.** The faults were all
   things a browser hides: no Back, no sense of which game you are in.
2. **Count before changing.** "19 of 72" made the problem plain and gave
   something to count again afterward.
3. **When the owner names a model that worked, start from the model.** The
   third design was simpler than either patch.
4. **Take what works from each game, not the whole game.**
5. **Split a page by the question it answers.** Height is a sign, not the
   rule.
6. **A subject has its own form.** A bracket looks like a bracket.
7. **Measure the same pages before and after a wide change.** It is what
   made moving 1,057 text sizes in one pass safe to merge.
8. **Check a worry before reporting it.**
9. **Ask what the owner wants checked.** Ron tests by playing. A long test
   run was the wrong use of his time.
