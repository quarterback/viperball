# AAR: getting around in the desktop game

Date: 2026-12-31

## What Ron reported

The game is built like a website. Played as a desktop program, you get lost,
and the only way back to where you were is to quit and start it again.

## What was done first

A study, before any change. A script walked every page reachable from the
main menu and a fresh college season (104 kinds of page) and recorded what
each one gave you for getting around. The same paths were then played by
hand in a browser: sim a week, open a game, a team, a player, go back.

## What it found

- The desktop window has no browser buttons, and no page had a Back button.
- The bar listed all thirteen modes and none of them was your game. College
  opened the list of every season.
- The season's own menu was drawn on 19 of 72 kinds of season page. Team,
  player, game and coach pages had none.
- Alumni was offered in every season and only works in a dynasty.
- Standings carried its own hand typed copy of the season menu.

## What changed

1. Back and Forward on every page, with keyboard shortcuts.
2. A game bar fixed under the top bar on every page of a season or dynasty
   (`router._game_bar`, drawn by `base.html`). The old row of tabs is gone,
   so the menu exists once.
3. Inside a game the list of modes folds behind a Menu button. The fixed
   header went from 123 px to 97 px while gaining the game's menu.
4. Outside a game the bar shows "Back to" and the name of the game you were
   last in.
5. Alumni is offered only in a dynasty.
6. `docs/information-architecture.md` holds the map and the measures.
7. `tests/test_game_bar.py` holds the fix.

## How it was checked

- The walk was run again: 330 pages, Back on all of them, the game menu on
  all 298 season pages, no dead link from the menu.
- Played by hand at 1280, 1000 and 390 wide: Standings, a team, a player,
  Back, Alt+Left, Forward, More, Awards, Pro, "Back to", a game. No page
  scrolled sideways.
- Sixteen interface tests pass.

## Not checked

- A dynasty was not played through in a browser. The dynasty menu is covered
  by a test with a stand in dynasty.
- The desktop window itself. The checks ran in a browser.

## Left for later

Listed under "Not done yet" in `docs/information-architecture.md`, with one
question for Ron about the bar outside a game.

## The short bar everywhere

Ron answered the open question: the short bar goes on every page.

- The thirteen modes left the bar. They are behind Menu, in four groups, and
  on the main menu. Escape or a click elsewhere closes the menu.
- The fixed header outside a game went from 123 px to 55 px.
- My team joined the game's menu, and its pages now carry that menu.
- One accessibility test named the old header tag exactly and was updated to
  the new one.

Checked by hand at 1280, 1000 and 390 wide: the main menu, a season, My
team, Menu opened and closed, Menu to Biscuit, "Back to", Pro, Search, Saves,
Tools, Archives and Credits. No page scrolled sideways.

Found along the way and left alone: My Team opens the first season in
memory, which may not be the one you are playing when two are loaded.



## The menu bar, and the long pages

Ron's answer to the short bar: stop patching. Go back to how game menus are
designed. Tony La Russa Baseball is the model, Out of the Park is not, and
Football Manager is right to hide things. Split the long pages now. Pro and
WVL go on ice. Scrumptious UI may help, but not for everything and without
breaking things.

What was read first: the pictures of Tony La Russa Baseball 2, 3 and 4, High
Heat 2004 and Out of the Park kept from the earlier study, Out of the Park's
manual pages for its League, Team, Manager and Play menus, Football
Manager's own note on its navigation, and the Scrumptious UI guides for
navigation and layout. Baseball Mogul's help pages could not be reached.

What changed.

1. One menu bar on every page (`router._menu_bar`, drawn by `base.html`):
   Back, Forward, the football, the menus Game, Season, Stats, My team,
   Dynasty, Biscuit and Tools, the game's name, the play button and Theme.
   The second row is gone. The bar is 54 px tall everywhere.
2. The menus stay the same on pages outside the game. The page remembers the
   game you were last in.
3. The play button is on every page and names the next step.
4. Standings, team, player, awards and ratings pages show one section at a
   time (`college/_views.html`). Injuries shows eight teams a page.
5. `docs/information-architecture.md` is rewritten. `docs/ui-decisions.md`
   is new and records what Ron approved and rejected.
6. `tests/test_menu_bar.py` replaces the game bar test. Six older tests that
   read a section from a page's first view now ask for that section's view.

How it was checked.

- Every view of the five split pages was opened: 40 views, all loaded, none
  scrolled sideways.
- The bar was walked by hand in a browser: open a menu, move along the bar,
  Escape, the arrow keys, Stats then Players, a team, its Schedule, Back,
  Biscuit, Search, the game's name, My team, and the play button, which
  started week 12 and came back reading Simulate week 13.
- 260 pages were walked from the main menu: no errors, and the bar on all
  but one, which was not identified.
- The Scrumptious UI checker ran on four pages at 19 widths. The bar has no
  arrows, no low contrast text and no sideways scroll.
- Windows 1280, 1100, 1000 and 390 wide were looked at.

What the checker found in the pages themselves, left alone: faint edges on
two form fields, small link targets in the path at the top of a page, more
than eight text sizes, arrows in the season overview's text, and a 3 px
sideways scroll on the season overview on a phone.

Not checked: the desktop window itself, a dynasty played in a browser, and
the national awards views, which are empty until a season ends.

Three tests fail with and without this work and were left alone:
`test_sc_lines_and_careers` (two) and `test_sc_pay_and_hiring` (one).

## The playoff bracket

Ron sent a picture of a football game's playoff screen with no words. It was
read as the form the bracket should take: rounds on both edges, the
championship in the middle, the whole thing in one window.

- `router._playoff_tree` works out where each game and each line goes. The
  engine does not pair winners in a fixed order, so each game's feeders are
  found by following its two teams back a round.
- The Playoffs page has four views: Bracket, Field, Schedule and results,
  Bowl games. The champion is named above the final.
- Checked on a real eight team playoff played to the end, and on a made up
  twelve team one with byes. The bracket ends 661 px down a 900 px window.
  The final opens its box score and Back returns to the bracket. On a phone
  the bracket scrolls inside its own box.
- Not seen: a 16, 24 or 32 team bracket with real games.
- Ron asked for no more full test runs. Only the tests for the pages touched
  were run after that.

## The open items

Ron: fix what was still open, and run no more test suites.

- The path line is gone from every page. A team page keeps its conference,
  now a link to that conference's standings.
- One ad a page, at the foot. The page title is 40 px, down from 56.
- On Standings the first row of the table is 407 px down, from 640, and
  eleven rows show on the first screen, from five.
- My team opens the game you were last in, not the first one loaded.
- A team, player or coach page marks the Season menu.
- The edge of a form field is darker (3 to 1 against the page).
- The arrow beside a winner on the season overview is gone.
- The worry that going Back could ask to send a form again was checked and
  was wrong: all 37 form routes send the browser on to a page, none draws
  one itself.
- The bracket was laid out with made up fields of 4, 8, 12, 16, 24 and 32
  teams. Every game is drawn and no two cards overlap.

Checked by opening eleven pages in a browser and measuring them. No test
suite was run for this part, as Ron asked. The desktop build runs its own
start up check.

Left: the 3 px sideways slide on the season overview on a phone (cause not
found), and the number of text sizes.

## The text sizes

Ron asked for the last open item to be fixed: the site used more than eight
text sizes.

- Counted first: 182 templates held 1,247 size settings in 33 different
  pixel sizes, from 8 to 96.
- A scale of nine named sizes now sits at the top of `base.html`. A script
  moved 1,057 settings in 102 files onto the nearest name. Sizes are in rem,
  so text grows with the browser's setting, and the three largest shrink on
  a narrow window.
- The same 54 pages were measured before and after, at 1440 and 390 wide.
  Pages showing more than eight sizes went from 50 to 3. The most on one
  page went from 15 to 9, leaving Biscuit aside. No page gained a sideways
  scroll, and no page grew more than 2 percent taller.
- The three left over are the title screen, Biscuit, and the game page,
  where the one extra size is a sponsor's logo set in type.
- Text of 8 to 11 px is now 12. Text of 13 and 15 is now 14, and 17 is 16.
- Pictures of the game, season, players and standings pages were looked at.

No test suite was run, as Ron asked. Not looked at one by one: the other
fifty pages, which were measured but not viewed.

