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

