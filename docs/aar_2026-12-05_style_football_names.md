# After action record: football names and scouting cards for team styles

Date: 2026-12-05

## What the owner asked for

The owner said the style menus did not tell a player how one choice differs from another, since names like Ironclad, Mousetrap or Block Party say little about how a team plays. He asked for either a scheme or formation view or football style names, for the first menus only and not the full playbooks. He asked to see it first. Two mockups were made: A kept the Viperball names and added the football read beside them, B led with the football names. He asked that the styles with no clean football match still get football style names (by scheme, formation or some variation) and chose A.

## What changed

**Football names.** `stats_site/style_scouting.py` gives every offense, defense and special teams style a football name. The three without a clean match were named by what they do: Six Shooter is Play Action Pro (run early in the set of downs to set up the kicking strike, from pro style sets), Chain Gang is Hook and Lateral, and Keeper Hunt is Max Kick Rush. Special teams units read as Standard Units, Coverage Team, Return Team, Block Team and Fake Team. The full table is in the README under Team Styles.

**The menus.** A new `style_pick` macro (`_style_pick.html`, `static/style_pick.js`) replaces the plain selects on the new season page and the dynasty hub's season start (through `style_selects` in `_controls.html`). Each menu is still a plain select with the same field name, and its options read "Ironclad (Power I)". With scripts on, the closed menu shows the Viperball name with the football name beside it in smaller type.

**Scouting card.** Under each menu, for the chosen style:

- Offense: a small field drawn with the Playbooks page's formation shapes, set in the style's most used formation; the two formations it uses most; and its play mix as run, kick pass, laterals and snap kick shares, plus tempo, all straight from the style's weights.
- Defense: the same field with the defense set in the style's base alignment from the engine's alignment map (stacked, walked up, deep or base shell), and pressure, takeaways, big play prevention and kick pass coverage, each placed between the lowest and highest defense on 10 to 100.
- Special teams: coverage, returns, kick blocks and fakes on the same relative scale.

The card colors follow the page: dark on the season setup panel, the site theme in the dynasty hub.

## Checks

`tests/test_style_football_names.py` checks that every style has a football name and a card with bars inside 0 to 100, that Ironclad lines up Heavy and Fortress stacks the box, and that the season menus read both names. The school grid, realignment, custom program, unslop, accessibility, frozen NiceGUI and root redirect tests pass. Checked in a browser on the season page at desktop and phone widths and in the dynasty hub, with no script errors. The full suite was not run.
