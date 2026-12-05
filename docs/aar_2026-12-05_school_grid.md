# After action record: the school grid and the conference board

Date: 2026-12-05

## What the owner asked for

The owner shared a study of how other games handle team selection (College Football 27, Football Manager, OOTP, MyNBA, the FIFA World Cup picker, PES 6, Crusader Kings) and pointed at the MyNBA grid. Asked where it should go, he set the direction:

1. One reusable school grid for every screen that picks schools, with conference filtering, a national search, Random, and selection that stays visible across filters. The independent school pickers are retired.
2. Single season: one grid filling four slots. Dynasty: the grid plus a program preview. Quick game: one grid feeding a large away and home matchup.
3. Realignment gets its own league board of conference columns with compact school rows, not the tile grid.
4. Nothing underneath changes: the four single season slots stay, all 344 programs still play, and a conference filter only changes what is shown.
5. The dynasty preview shows the institution, not the roster. New games build fresh rosters, so pregame ratings are removed instead of estimated, and no roster is generated early.
6. Tiles are two color splits: primary over secondary with the name across the seam.

## What changed

**School grid** (`_school_grid.html`, `static/school_grid.js`). A screen passes its slots and each slot is a plain select in the form, so every route takes the same fields as before and the page still works without scripts. The script hides the selects and draws:

- a row of slots, with the active one outlined;
- conference tabs in tier order with a count of picks in each, a national search over name, abbreviation, mascot, city and state, and Random (within the shown schools);
- tiles of one size with the abbreviation on the primary color, the name on a dark band across the seam and the secondary color below. Picked tiles carry their slot number or letter.

Tapping a tile fills the active slot and moves to the next open one. Tapping a slot makes it active so its school can be replaced. A school sits in one slot only. Arrow keys move through the tiles. A pick from search lands on that school's conference tab. Required slots are checked on submit in the grid's own words, since the browser cannot point at a hidden select.

**Single season.** One grid with School 1 to School 4. Each school's offense, defense, special teams and playbook settings show below once its slot has a school, headed with the school's name. The Add another team and Remove buttons are gone.

**Dynasty.** One required slot, Your program, beside a preview panel that follows the tile under the pointer or keyboard focus and falls back to the chosen school. It shows the split crest, mascot, city and state; the conference with its talent tier and how many conferences share it; the starting level from the Program archetype choice; the home NIL market and the share of programs with a smaller one; the academic tier and its place in the conference; the recruiting home region; protected rivals; a strip of conference opponents (tap one to pick it); and a line that a new roster is built when the dynasty begins. Conference facts follow any realignment made on the same page.

These come from data that holds in every new game: the conference tier table, the market tier the NIL economy uses, the academic tier recruiting uses, the region table and the protected rivalries file. There is no fixed prestige number before generation, so the panel shows the starting level the player picks rather than inventing one. `_team_cards()` now carries these facts and their comparisons.

**Quick game.** The same grid with Away and Home as a large matchup: big split crests, school, mascot, conference and ratings. Ratings stay here because the quick game plays the team file rosters. The next tap goes to the other side, and Random matchup fills both.

**Conference board** (`_realign.html`, `static/realign.js`). Every conference is a column with its name (editable in place), tier and count, and a compact row per school with a two color chip and state. Select schools in any column. Every other column then offers Move N here. With one school selected in each of two conferences, a Swap button appears. A dock at the foot of the board says what is selected or what is out of range. Find a school marks and opens matches. A new conference takes any selected schools with it. Columns outside 8 to 20 turn orange and say how many they need. On a phone the columns fold to their heads and open on tap, when searched, or when they hold a selected school. The form fields, the 8 to 20 check and the dynasty hub tab work as before.

**Retired.** `_team_picker.html` and `team_picker.js` are deleted.

**Style fix.** The site's global `button:hover` color and form input rules were reaching into the dark panels. The grid and board now use their own color variable (`--sg-fg`) and more specific selectors.

## Checks

`tests/test_school_grid.py` checks that each screen has one grid with its slots and no old picker, that ratings appear only on the quick game, that the institutional facts are filled, and that a quick game still runs from the grid's fields. `tests/test_realign_and_bowls.py` now checks for the board. The custom program, bonus possession, unslop, accessibility, frozen NiceGUI and root redirect tests pass. In a browser at desktop and phone widths: picking and replacing season slots, search picks, the dynasty preview, Random matchup, selecting, moving and swapping on the board, and the hidden conference fields after a swap, with no script errors. The full suite was not run.

## Follow up: short conference names on the tabs

The owner pointed out that a tab strip like this lists conferences by short name. The tabs now read Big Ten, SEC, Yankee, ACC, Big 12, Big East, MWC, Pac-16, AAC, C-USA, Heritage, Ivy, Sun Belt, UAA, AmEast, Border, Galactic, Horizon, MAC, Midwest, Moonshine, Pac Rim, Patriot, SoSun, WCC, NESCAC, Shield, Plains, Prairie and SAA. The table is `CONFERENCE_SHORT` in the router. A conference without an entry keeps its full name when it is 10 characters or fewer and otherwise shows its initials, so a renamed or new conference still fits. The full name stays in the tab's tooltip and screen reader label and in the line under the search.
