# After action record: the nations editor and more nations

Date: 2026-12-06

## What was asked

Ron asked for a way to set where overseas players come from, modeled on Football Manager. He wanted it in the commissioner editor during a dynasty, changing future classes, and on the main menu before a dynasty starts. He then asked for:

- flags, including Quebec's own flag
- one row per nation, as in Out of the Park Baseball's Select Nations screen
- more nations from the Commonwealth and its associated countries, chosen using the International Rugby League and World Rugby rankings

## Design

Football Manager groups nations by continent, and it has one editor for before a save starts and another for during play. Out of the Park Baseball gives each nation a row with a checkbox, a flag and a percent, with the home nation in the same list. The editor uses Football Manager's groups and Out of the Park Baseball's rows. The United States row is the domestic share, so there is no separate overseas slider.

## Changes

- `engine/nationality_mix.py` stores each nation's percent of a class. Saving scales the percents to 100 and keeps the United States at 25 percent or more. The module also saves the mix for the next new dynasty.
- `engine/international_recruiting.py` draws overseas players country by country from the mix. Each player's town comes from her country.
- A dynasty saves its mix (`Dynasty.nationality_mix`). A new dynasty starts with the mix saved on the main menu.
- API: `/editor/nationality-mix` for the main menu editor and `/sessions/{id}/dynasty/nationality-mix` for a dynasty.
- Site: Editor on the main menu, a Commissioner editor tab on the dynasty hub, and a line on the dynasty setup page naming the mix. The editor shows live totals and players a class, with Round to 100 and Reset to defaults buttons.
- Flags come from OpenMoji, in `stats_site/static/flags` with their license. Northern Ireland has no flag emoji, so it shows the Union Flag.

## New nations

The game had none of these, though each plays rugby league or rugby union at a level worth including:

- Papua New Guinea, the Solomon Islands and Vanuatu
- the Cook Islands and Niue
- Kenya, Uganda, Ghana and Nigeria
- Malta and Hong Kong

Papua New Guinea and the Cook Islands rank 6th and 8th in the International Rugby League world rankings. Ghana is a full member; Kenya, Nigeria and Malta are affiliates. Hong Kong China ranks about 16th in World Rugby's women's rankings.

Each new nation has its own first names, surnames and towns. Default shares are set by country in `COUNTRY_WEIGHTS` in `scripts/feeder_markets.py`. The Caribbean drops from 25 to 16.5 percent of overseas players and stays the largest. Ireland drops from 17 to 11.5. In FIV, Cook Islanders and Niueans play for New Zealand. The Solomon Islands, Vanuatu, Malta and Hong Kong have no FIV team. The recruiting market lists the new territories by name.

## Checks

- `tests/test_nationality_mix.py` has 7 tests. They cover the defaults, flags and names for every nation, the save rules, exact country counts in a drawn class, and the path from the main menu to a new dynasty to the commissioner editor.
- A 16 school dynasty ran for a season. A mix saved before it started filled all four classes. A mix changed in the commissioner editor changed only the next ninth grade class.
- Both editors were checked at desktop and phone widths with no script errors.
- The full test suite has no new failures. Three playbook tests fail on main too.

## Also fixed

An earlier merge of main into this branch dropped main's session steps 45 to 48. They are restored, and this branch's steps are 49 and 50.
