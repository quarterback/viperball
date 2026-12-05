# After action record: adding a program, in a dynasty and in a single season

Date: 2026-12-05

## What the owner asked for

Rearranging conferences and adding teams should be as easy as it is in NCAA Football or Football Manager, and it should be possible every offseason in a dynasty. When asked whether a new program would recruit from its city and state and get a staff and players, the answer showed five gaps, and the owner asked for them to be fixed:

1. A new program's colors had nowhere to be saved, so it showed in gray.
2. The state was typed by hand, so a typo broke the distance math that recruiting uses.
3. Prestige was typed apart from the program type, so the two could disagree.
4. A single season had no way to add a program at all.
5. The first roster's names and hometowns did not come from the home state.

## What changed

**One place for a new program's rules.** `engine/custom_programs.py` checks a new program's fields and builds its team. A program needs a name, a conference and a home state from the list the distance table knows; the error messages say what is missing in plain words. Prestige is the middle of the starting level's prestige range (Doormat 6, Underdogs 19, Punching Above Their Weight 36, Regional Power 56, National Power 75, Blue Blood 90) unless a caller sets it. Up to two colors are kept as `#rrggbb`. The team is built from its starting level with a recruiting pipeline from `build_geo_pipeline(state)`, so the first roster leans to the home region (a program in Ohio draws about half its players from the Midwest).

**Dynasty.** The add program endpoint uses the same checks and stores the colors with the program. The season start builds custom programs through the same function and records each one's state for recruiting distances.

**Single season.** `CreateSeasonRequest` takes `custom_programs`. Each one is checked, built, placed in its conference, given the default styles (or the player's, when coached) and a coaching staff at its prestige. The new season page has a New programs section under Options with up to four slots, each with a Coach this program box that counts as one of the player's four schools.

**The site.** Both forms share one set of fields (`program_fields` in `_controls.html`): a state list, two color pickers, and the starting level. On the new season page the starting level uses the same tiles as the program archetype on the new dynasty page; the dynasty hub keeps a menu. The site reads a custom program's colors from the open dynasty or season when the team has no file, and does not cache a miss, since a program can be added after the first lookup.

## The design canvas

The owner asked whether the canvas matched the game. It did not: it used the light stats page with white cards, while the setup screens sit on the black game panel with the pixel headline and its orange shadow, orange section heads, dark cards with 2 pixel borders and the large pixel button in a bar at the bottom. All four artboards (Conferences, Add a program, Dynasty offseason and the phone view) were redrawn in that style, with the starting level as tiles and a focus ring. The owner's earlier edit to the Conferences artboard (removing the size message from the bottom bar) was kept. The canvas was also checked with the hallmark linter the owner linked; its only findings that applied were the missing focus ring and a straight apostrophe, both fixed. The rest are rules for standalone pages that the canvas format does not use (inline colors, a stamp comment, a meta description).

## Checks

`tests/test_custom_programs.py` covers the state and prestige rules, a single season with a coached new program (state, city, prestige, roster, staff, conference and colors), a single season rejecting a program without a state, and a dynasty program keeping its state and colors through the season start. The frozen NiceGUI test and the root redirect test still pass. The full suite was not run.

## Left open

The full realignment screen, the offseason realignment step and the phone view exist only on the canvas. Conference size limits (8 to 20) are not enforced when a program is added; the realignment screen is where they belong.
