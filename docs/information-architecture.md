# Where things are, and how you get around

This is the map of the game's screens. Screen design starts from here.
Written December 31, 2026, after Ron reported that players get lost in the
desktop game and restart it to find their season again.

## Who plays, and what they come for

One person, playing a game they have loaded: a college season, a dynasty,
a pro league or a WVL career. Most visits are one of these.

1. Play the next week and see what happened.
2. Look at one team, then one player, then come back.
3. Check a table (standings, polls, stats) and go on to another.
4. Leave the game for something else (Biscuit, Search, Saves) and return.

## What was measured

A walk of every page reachable from the main menu and one fresh college
season, in a 1280 by 800 window, before any change.

| Measure | Before | After |
| --- | --- | --- |
| Pages with a Back button | 0 | every page |
| Season pages carrying the season's own menu | 19 of 72 kinds | all of them |
| Height of the fixed header inside a game | 123 px | 97 px |
| Height of the fixed header outside a game | 123 px | 55 px |
| Ways from a player page to Standings | none direct | one click |
| Ways from Pro, Biscuit or Search back to your game | none | one click |
| Dead links in the season menu | 1 (Alumni) | 0 |

The pages were well linked as a website. Three things made it fail as a
desktop game.

1. **No Back.** The desktop window has no browser buttons, so there was no
   way to return to the page you came from.
2. **The bar did not know your game.** Its thirteen entries are every mode
   the game has. College opened the list of all seasons, not yours. The only
   link to your game was Continue on the main menu.
3. **The season's menu came and went.** Team, player, game and coach pages
   did not draw it, so the deeper you went the fewer ways out you had.

## Screens and the question each one answers

| Screen | You come here to | Kind |
| --- | --- | --- |
| Main menu (`/stats/`) | Continue, start or load a game | Transaction |
| Game hub (season overview, dynasty hub) | Play the next step and see where things stand | Dashboard |
| Standings, Polls, Ratings, KenPom, Luck | Compare every team on one measure | Explorer |
| Schedule, a week, a game | Find a game and read what happened | Explorer |
| Players, Team stats, Analytics | Compare players or teams on numbers | Explorer |
| A team | Know one program: roster, staff, schedule, tactics | Explorer |
| A player, a coach | Know one person | Explorer |
| Playoffs, Bracketology, Awards | Follow the title race and the honors | Dashboard |
| Newspaper | Read the week | Publication |
| My Team (portal, retention, play the season) | Run the program you coach | Transaction |
| Finances and NIL | Run the money side of a dynasty | Explorer |
| Biscuit | Bet on the games | Transaction |
| Saves | Open, rename, delete or back up a game | Transaction |
| Search | Find a team or person by name | Explorer |
| Tools (quick game, playbooks, charts, compare, export, editor) | Work outside a game | Instrument |
| Archives | Look back at finished seasons | Explorer |
| Credits | See who made it | Publication |

## How you move

1. **Back and Forward are on every page**, at the left of the bar. Alt+Left
   and Alt+Right work too, and Cmd+[ and Cmd+] on a Mac. Back returns to the
   page you came from with its filters and its place on the page.
2. **Inside a game the game's menu is fixed under the bar**: the game's name
   (a link to its hub), then Overview, Standings, Schedule, Polls, Players,
   Team stats and Playoffs, then More for the rest. It is in the same place
   on every page of that game, including team, player, game and coach pages.
3. **The bar is short on every page**: Back, Forward, the football, Menu
   and your game. Ron chose this on December 31, 2026.
4. **Menu holds every part of the game, in four groups.** Play (College,
   Dynasty, Pro, WVL, High School, International), Your program (Finances
   and NIL, My Team), Betting (Biscuit) and Library (Archives, Search,
   Saves, Tools). The main menu lists the same modes.
5. **Outside a game the bar shows "Back to" and your game's name.** It is
   the game you were last in, whichever mode it was.
6. **My team is in the game's menu** of the season it works on, and its
   pages carry that menu.
7. The football and the word VIPERBALL open the main menu.

## What each state shows

| State | What you see |
| --- | --- |
| No game yet | Main menu with New and Load. No "Back to" link. |
| A game is loaded and you are in it | The game's menu under the bar. |
| A game is loaded and you are elsewhere | "Back to" and its name in the bar. |
| The remembered game was deleted | Its page says Nothing here and the link is forgotten. |
| A plain season | No Alumni entry. That page needs a dynasty. |

## A worked example

You are on Standings. You click Virginia, then a player. Back returns to
Virginia, Back again returns to Standings where you left it. You open More,
then Awards. You click Menu, then Biscuit, and place a bet. "Back to 2026
CVL Season" in the bar returns you to the season.

## Not done yet

- **Pro and WVL leagues** still draw their own menus. They get Back and the
  "Back to" link, but not the fixed game menu.
- **My Team picks the first season in memory**, not the one you are in.
  With two seasons loaded it can show the other one. The game menu only
  offers My team on the season it will open.
- **Pages reached by a button that posts** (a sim, a save) can ask to send
  the form again when you go Back to them.
- **Long pages.** Standings is about 48,000 px tall and a team page about
  10,000 px. Each holds several pages' worth and needs splitting.
