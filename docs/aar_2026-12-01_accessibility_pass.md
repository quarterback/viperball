# After action record: accessibility and usability pass on the stats site

Date: December 1, 2026.

## What was asked

The owner asked for the stats site to follow the rules of the 18F UX Guide, the U.S. Web
Design System, the GOV.UK Design System and WCAG 2.2 level AA, so that it meets accessibility
and usability rules. The work had three steps: write the rules down, check the site against
them, and fix what was found without redesigning any page.

## The rules

[ui_guidelines.md](ui_guidelines.md) lists the rules this site follows, in plain language,
each with its source: structure and headings, links and buttons, forms and filters, tables,
color and contrast, focus and keyboard, touch targets and phone layout, images and icons,
motion, page titles and language, and errors and empty states. The README points to it.

## How it was checked

The app ran under uvicorn on a scratch database. A fresh session got a dynasty at Alabama, a
started season and one played week. Six synthetic rows were put into the 2026 portal log so
the transfer portal tracker had something to show (three commitments, one portal draft pick
and two returns). Twelve pages were loaded in Chromium with Playwright: the site home, the
season home, the week 1 scores, a game, the Alabama team page, a player page, the Alabama head
coach page, the NIL page, the Alabama payroll, the highest paid list, the portal tracker and
the dynasty hub. Each was loaded at 1440 and 390 pixels wide in the Viperball theme (light)
and the Bloomberg theme (dark), 48 page loads in all. On each load the check ran axe-core 4.10
with the `wcag2a`, `wcag2aa`, `wcag21aa`, `wcag22aa` and `best-practice` tags, pressed Tab 25
times and noted any focused item without a visible ring, measured sideways scroll at 390,
listed controls under 44 by 44 pixels, and looked for unlabelled controls, tables without
header cells or names, images without `alt`, endless animation, vague link text and select
menus that change the page. After the fixes, the season, week, NIL and portal pages were also
checked at 1440 in the other fourteen themes.

## What was found

Every page:
- No `main` landmark, no skip link, and the top bar and footer were plain `div`s, so nothing on
  the page was inside a landmark (axe: `landmark-one-main` and `region` on every page).
- The current item in the main menu was shown only by color and an underline, with no
  `aria-current`.
- The Theme button had no `aria-expanded`, used an inline click handler, and the chosen theme
  was shown only by color.
- Sortable column headers were header cells with `tabindex`, so screen readers did not know
  they were buttons, and every unsorted header said `aria-sort="none"`.
- Text boxes and selects removed their focus outline and only changed border color, so the
  scores page search box had no visible focus ring.
- In the Bloomberg dark theme every ordinary link was near black on near black (1.04 to 1),
  because the light theme's link color leaked into all themes. The filled orange buttons had
  white text at 2.9 to 1.
- Links inside paragraphs were the same near black as the text around them, with no
  underline (1.3 to 1 against the text).
- At 390 wide the logo link, menu button and Theme button were 33 to 38 pixels tall, the
  breadcrumb links 17 pixels tall, and the Copy buttons above tables 30 pixels tall.
- Tables had no names. At phone width tables that scroll sideways could not take focus.

By page:
- Site home: the saved data table had an empty header cell over its delete buttons, and the ×
  delete buttons were named only by a tooltip and were 21 pixels wide.
- Season home: the "All conferences" link was 24 pixels tall at phone width.
- Week scores: losing teams and scores were light gray (2.9 to 1), 182 failures on one page.
  The week menu jumped to another page when changed and had no way to work without scripts.
  Team names, Box score and Watch links were 22 to 36 pixels tall at phone width.
- Game: losing rows in the scoring summary were light gray (3.2 to 1).
- Team: the section jump links and the player stat sort links were under 44 pixels; the sort
  link group had a label on a plain `div`, which screen readers ignore.
- Player: the season detail tables (running, kicking and the rest) had no header cells at all.
- Coach: the link in the kicker line was near black on near black in the dark theme.
- NIL, payroll and highest paid: hundreds of dark theme link failures, and payroll and portal
  borders used a `--line` color that no theme defined.
- Portal tracker: crest letters in team colors fell to 2.9 to 1 on some teams, crests were 40
  pixels, the star rating and the from and to label sat in `aria-label`s on plain `span`s and
  `div`s that screen readers ignore, and the view buttons said `aria-current="true"`.
- Dynasty hub: the filled orange buttons failed in the dark theme.
- Other themes: in all fourteen other themes the dim text color, and in most the accent,
  green, red, yellow, blue or cyan, fell under 4.5 to 1 (for example the Light theme's dim text
  at 3.2 to 1 and Ocean's at 2.3 to 1), over 400 failures on the NIL page alone.

What was already right: every page had a title that starts with the page name, `lang="en"`,
one visible `h1`, no skipped heading levels, labels on every form control including the portal
filters and the team picker, `alt` on every image, no sideways page scroll at 390, and the
title screen animation already stopped for reduced motion.

## What was fixed

All in `stats_site/templates/`, `stats_site/router.py` and one new test file.

| Problem | Fix |
| --- | --- |
| No landmarks, no skip link | `base.html`: skip link first, `header` top bar, breadcrumb in a `nav` named Breadcrumb, `main id="main"`, `footer` |
| Main menu current item | `aria-current="page"` on the active link |
| Theme menu state | Real button with `aria-expanded` and `aria-controls`, Escape closes and returns focus, `aria-pressed` on the chosen theme, safe storage access |
| Menu button | `aria-controls`, name "Menu", 44 by 44 at phone width |
| Sort headers | A button inside each header cell, at least 24 by 24; `aria-sort` only on the sorted column |
| Focus ring missing on text boxes | Site wide 2 pixel accent ring on focused selects, inputs and text areas |
| Dark theme links invisible | Every theme but Viperball uses its brightest text color for links |
| Contrast in all other themes | A contrast floor block that lifts each short text color to 4.5 to 1 on the page, panel and hover colors, keeping its hue; `--on-accent` per theme for text on accent buttons |
| Links in running text | Underlined |
| Light gray loser text | `#8a9099` replaced with `--fg-dim` on the week, game, season, schedule, playoffs, bracketology, compare, head to head, pro playoffs and league style templates |
| Phone touch targets | Logo, menu, Theme, breadcrumb links, Copy buttons, summaries, tabs and form fields at least 44 pixels at phone width; week page team names, Box score and Watch at 44; week arrows 44 wide; team page jump and sort links 44; season "All conferences" 44; delete buttons 44 |
| Tables without names | Script ties each table without a caption to the heading above it |
| Scrolling regions | Script gives a box that scrolls sideways `tabindex="0"`, a region role and a unique name from its heading |
| Player detail tables | Labels are `th scope="row"`, styled as before |
| Empty header cell | Hidden "Actions" text |
| Delete buttons | Named "Delete" plus the save's name |
| Week menu | Has a `noscript` Go button and a new route `/stats/college/{id}/week?week=N` that opens that week |
| Portal crests | Letters use the second team color only when it reads at 4.5 to 1, else white or near black; 44 pixels; named "From" or "To" plus the school |
| Portal stars and status | Hidden text "4 of 5 stars", "Overall", "Undecided" or "Returned to her school" |
| Undefined `--line` | Defined as the theme border color |
| Keyboard help box | A dialog with a heading |
| Motion | Site wide reduced motion rule that stops animations and transitions |
| Focus under the sticky bar | `scroll-padding-top` on the page |

After the fixes, all 48 page loads in the two main themes showed no axe violations, no
unlabelled controls, no skipped headings, no missing focus rings and no sideways scroll, and
the four pages checked in the other fourteen themes showed none either. A quick Playwright run
confirmed the skip link moves focus to the main content, the Theme menu opens, closes with
Escape and records the choice, sorting works from the keyboard, and the week route redirects.

Tests run: `test_ui_unslop`, `test_root_opens_stats`, `test_nicegui_frozen`,
`test_game_day_pages` and the new `test_stats_accessibility` (landmarks and skip link, the week
route, crest letter contrast). All pass. The full suite was not run, at the owner's request.

## What is left

- Links inside table cells and list rows (player names, team names in standings, the portal
  player name) are about 24 to 27 pixels tall at phone width. They meet the WCAG 2.2 AA size of
  24 pixels but not 44; making them 44 would make every table row much taller.
- Sort buttons in table headers are 24 pixels tall, for the same reason.
- Three tables on the game page have no heading close above them, so they stay unnamed.
- The pro team stats page and the high school rankings page have select menus that change the
  page with no way to work without scripts. They were outside the pages checked.
- The portal tracker's filters still submit on change (with a `noscript` Apply button), as the
  other filter menus on the site do. GOV.UK advises a visible Apply button instead; that is a
  change of look the owner can choose.
- Only twelve pages were checked. Other templates share `base.html` and gain its fixes, but
  page specific problems on them are not known.
- The empty stars on the portal are a light border color; the hidden text and the overall
  rating carry the meaning, but the stars alone are faint.
