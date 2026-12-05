# After action record: picking a team, realigning conferences and the bowls switch

Date: 2026-12-05

## What the owner asked for

After the league grew to 344 programs, picking a school meant typing into a search box, which the owner called hard to use and nothing like a normal game. He asked for a conference selector and a random pick next to the search, the way sports games let you browse a league. He also saw that a single season had no realignment screen, asked for bowls to be set to 16 automatically or simply switched on and off, and noted that the dynasty setup on his phone still showed the old conference list.

The realignment screen had only existed on the design canvas. The setup pages used an old editor with one menu per school, 344 menus deep, and the dynasty hub had no way to realign at all.

## What changed

**Team picker.** The picker on the new season, new dynasty and game sim pages now has a Conference menu (conferences in tier order, from the Big Ten and SEC down to the small college leagues) and a Random button. Choosing a conference lists its schools under the team card as buttons with their colors; the arrows step through that conference; Random picks within it, or across the whole league when no conference is chosen. Search still works, and picking a school through search switches the menu to its conference. On a phone the school list runs two to a row.

**Realignment screen.** A new shared piece (`_realign.html` and `static/realign.js`) replaces the per school menus. Pick two conferences, tick schools on either side, then move them one way, the other way or swap them. Each side shows its count and says when it is short of 8 or over 20. Either conference can be renamed in place, a new conference can be started and filled, and an All conferences list shows every count and jumps to any conference. The status line says what to fix, and the form will not submit while a conference is outside 8 to 20. The hidden `conf__<school>` fields are still the form values, so the routes did not change shape. Without scripts the page keeps the starting map.

It sits in its own Conferences section on both setup pages, collapsed under Realign conferences.

**Dynasty hub.** A new Conferences tab shows the dynasty's current map (or a waiting one) in the same screen. Saving sends it to a new API call, `POST /sessions/{id}/dynasty/conferences`, which checks for duplicates, unknown or retired programs, missing programs and sizes, then stores it as pending. The pending map takes effect when the next season starts, so the season in progress keeps its conferences. Programs added after the save are kept in their conferences and retired ones dropped. A Keep the current conferences button throws the pending map away. The pending map is saved with the dynasty in both save formats.

**Size check on the server.** The new season and new dynasty routes refuse a map with a conference outside 8 to 20 and say which one, in case a browser skips the script.

**Bowls.** The Bowl games number box is now a checkbox, on by default. On means 16 bowls; off means none. A form that still sends `bowl_count` keeps working. A dynasty keeps the bowl setting it was created with.

**Fresh scripts after a deploy.** The picker and realignment scripts now load with a version tag taken from their contents, so a phone that kept an older copy fetches the new one. The old per school conference menu macro was removed.

**README.** A new League Format section records the 8 to 20 conference rule, when dynasty realignment takes effect and the bowls switch.

## Checks

`tests/test_realign_and_bowls.py` covers the new screen and switch on both setup pages, the size refusal and both bowl settings on the season route, and in a dynasty: 16 bowls, the Conferences tab, a swap saved as pending, the pending map surviving a save round trip, a too small conference refused by the API, and the swap taking effect at the season start. The custom program, bonus possession, unslop, accessibility, frozen NiceGUI and root redirect tests pass. The pages were checked in a browser at desktop and phone widths: ticking and moving schools, the over limit warning, the conference school grid, Random and picking from the grid, with no script errors. The full suite was not run.

## Left open

Dynasties created before this change keep their old bowl count. The realignment screen does not yet check that each conference can fill its schedule beyond the size rule.
