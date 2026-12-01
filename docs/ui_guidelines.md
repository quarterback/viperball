# Viperball stats site: interface rules

These are the accessibility and usability rules the stats site follows. They come from the
18F UX Guide, the U.S. Web Design System (USWDS), the GOV.UK Design System and the Web
Content Accessibility Guidelines (WCAG) 2.2 at level AA. Only the rules that apply to this
site are listed. Every page, every theme, and both desktop and phone widths must meet them.

The shared parts live in `stats_site/templates/base.html`. Fix a problem there once rather
than page by page. The last check of these rules is recorded in
[aar_2026-12-01_accessibility_pass.md](aar_2026-12-01_accessibility_pass.md).

Main sources:
[18F UX Guide](https://ux-guide.18f.gov/),
[18F accessibility guide](https://guides.18f.gov/accessibility/),
[USWDS accessibility](https://designsystem.digital.gov/documentation/accessibility/),
[GOV.UK Design System](https://design-system.service.gov.uk/),
[WCAG 2.2](https://www.w3.org/TR/WCAG22/).

## Structure and headings

1. Every page has one `main` landmark, a `header` for the top bar, a `nav` for each menu and a
   `footer`. The shared frame in `base.html` provides these; a page does not add its own
   `main`. Source: [WCAG 1.3.1](https://www.w3.org/WAI/WCAG22/Understanding/info-and-relationships.html),
   [USWDS landmarks](https://designsystem.digital.gov/documentation/accessibility/).
2. The first thing a keyboard user reaches is a "Skip to main content" link. Source:
   [WCAG 2.4.1](https://www.w3.org/WAI/WCAG22/Understanding/bypass-blocks.html),
   [GOV.UK skip link](https://design-system.service.gov.uk/components/skip-link/).
3. One `h1` per page, naming the page. Headings go down one level at a time (h2 under h1, h3
   under h2) and are never chosen for their size. Source:
   [WCAG 2.4.6](https://www.w3.org/WAI/WCAG22/Understanding/headings-and-labels.html),
   [GOV.UK typography](https://design-system.service.gov.uk/styles/headings/).
4. The breadcrumb sits in its own `nav` named "Breadcrumb". Source:
   [GOV.UK breadcrumbs](https://design-system.service.gov.uk/components/breadcrumbs/).
5. A section that is a landmark (a `section` with a heading) is named by that heading with
   `aria-labelledby`, so each landmark has a different name. Source:
   [WCAG 1.3.1](https://www.w3.org/WAI/WCAG22/Understanding/info-and-relationships.html).

## Links and buttons

1. A link goes somewhere; a button does something on the page. Do not make a `div` or a table
   cell act as a button. Source:
   [USWDS button](https://designsystem.digital.gov/components/button/),
   [GOV.UK button](https://design-system.service.gov.uk/components/button/).
2. Link text says where it goes. Never "here", "click here" or "more" on its own. Source:
   [WCAG 2.4.4](https://www.w3.org/WAI/WCAG22/Understanding/link-purpose-in-context.html),
   [18F content guide](https://content-guide.18f.gov/our-style/links/).
3. A control shown only as a symbol or an abbreviation (an arrow, a ×, a team crest with three
   letters) has a full name for screen readers, with `aria-label` or hidden text. Source:
   [WCAG 4.1.2](https://www.w3.org/WAI/WCAG22/Understanding/name-role-value.html).
4. Links inside running text are underlined, so they do not rely on color alone. Source:
   [WCAG 1.4.1](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html),
   [GOV.UK links](https://design-system.service.gov.uk/styles/links/).
5. Menus say where you are. The current item in a menu, tab strip or set of view buttons has
   `aria-current="page"`. A toggle that opens a menu has `aria-expanded`; a choice that stays
   on, such as the chosen theme, has `aria-pressed`. Source:
   [WCAG 4.1.2](https://www.w3.org/WAI/WCAG22/Understanding/name-role-value.html),
   [USWDS side navigation](https://designsystem.digital.gov/components/side-navigation/).

## Forms and filters

1. Every select, text box and checkbox has a visible label tied to it with `for` and `id` or by
   wrapping. A placeholder is not a label. Source:
   [WCAG 3.3.2](https://www.w3.org/WAI/WCAG22/Understanding/labels-or-instructions.html),
   [USWDS form guidance](https://designsystem.digital.gov/components/form/).
2. A select menu that changes the page when you pick an option must also work without
   scripts: put it in a `GET` form with a submit button inside `noscript`, or give it a route
   that takes the choice as a query. Source:
   [WCAG 3.2.2](https://www.w3.org/WAI/WCAG22/Understanding/on-input.html),
   [GOV.UK select](https://design-system.service.gov.uk/components/select/).
3. Filters keep their choices in the address, so a filtered page can be shared and the back
   button works. Source: [18F UX Guide](https://ux-guide.18f.gov/).
4. Group related options under a named group (`fieldset` and `legend`, or `role="group"` with
   a label). Source: [GOV.UK fieldset](https://design-system.service.gov.uk/components/fieldset/).

## Tables

1. Use a table only for data. Column headers are `th` cells in `thead`. In a two column table
   of labels and values, each label is a `th scope="row"`. Source:
   [WCAG 1.3.1](https://www.w3.org/WAI/WCAG22/Understanding/info-and-relationships.html),
   [USWDS table](https://designsystem.digital.gov/components/table/).
2. Every table has a name: a `caption`, or the heading just above it. The shared script in
   `base.html` ties a table without a caption to that heading. Source:
   [USWDS table](https://designsystem.digital.gov/components/table/).
3. A column that sorts has a real button inside its header cell, and the sorted column carries
   `aria-sort`. The shared script in `base.html` builds this for every table with a header row.
   Source: [USWDS sortable table](https://designsystem.digital.gov/components/table/).
4. A header cell is never empty. A column of buttons gets hidden text such as "Actions".
5. A wide table scrolls inside its own box, not the page. A box that scrolls sideways can take
   keyboard focus and has a name, so keyboard users can scroll it. Source:
   [WCAG 2.1.1](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html),
   [WCAG 1.4.10](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html).
6. A long list pages at 50 rows with the shared pager (`_paginate` in the router and
   `templates/_pager.html`), sorts the whole list on the server before the page is cut, and
   keeps its filters, such as the conference menu, in the address on every page.

## Color and contrast

1. Text reads at 4.5 to 1 or more against its background; text of 24 pixels, or 19 pixels in
   bold, at 3 to 1 or more. This holds in every theme, on the page color, the panel color and
   the hover color. Source:
   [WCAG 1.4.3](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html).
2. Themes set their colors once on the theme selector. The "contrast floor" block in
   `base.html` adjusts any theme color that falls short, keeping its hue. Add a new theme to
   that block. Source: [USWDS color](https://designsystem.digital.gov/design-tokens/color/overview/).
3. Text on a filled accent button uses `--on-accent`, which each theme sets to white or near
   black, whichever reads.
4. A losing score or a quiet note uses `--fg-dim`, never a fixed light gray.
5. Team colors are not under our control. Letters on a team crest use the team's second color
   only when it reads at 4.5 to 1 on the first; otherwise white or near black.
6. Color never carries meaning alone. A win, a loss or a status also shows in words or a symbol.
   Source: [WCAG 1.4.1](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html).
7. Borders of controls and focus rings read at 3 to 1 against what is next to them. Source:
   [WCAG 1.4.11](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html).

## Focus and keyboard

1. Everything that works with a mouse works with a keyboard, in reading order. Source:
   [WCAG 2.1.1](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html),
   [WCAG 2.4.3](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html).
2. Focus is always visible: a 2 pixel ring in the accent color. Never remove an outline
   without putting one back. Source:
   [WCAG 2.4.7](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html).
3. A focused item is never hidden under the sticky top bar. Source:
   [WCAG 2.4.11](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html).
4. A menu that opens closes with Escape and puts focus back on the button that opened it.
   Source: [GOV.UK](https://design-system.service.gov.uk/accessibility/).

## Touch targets and phone layout

1. At phone width (768 pixels and narrower), every button, menu link, tab, select and text box
   is at least 44 by 44 pixels. Source:
   [WCAG 2.5.5](https://www.w3.org/WAI/WCAG22/Understanding/target-size-enhanced.html),
   [USWDS button](https://designsystem.digital.gov/components/button/).
2. Links inside table cells and list rows, and sort buttons in table headers, are at least 24 by
   24 pixels or spaced so a 24 pixel circle around each does not touch the next. Source:
   [WCAG 2.5.8](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html).
3. At 390 pixels wide the page never scrolls sideways. Only a wide table or a tab strip
   scrolls, inside its own box. Source:
   [WCAG 1.4.10](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html).
4. Text can be zoomed to 200 percent without loss. Use relative layout, not fixed heights on
   text. Source: [WCAG 1.4.4](https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html).

## Images and icons

1. An image that carries meaning has `alt` text saying what it shows. A decorative image (a
   stadium backdrop, a face next to a name already written) has `alt=""`. Every `img` has an
   `alt`. Source: [WCAG 1.1.1](https://www.w3.org/WAI/WCAG22/Understanding/non-text-content.html),
   [18F accessibility: images](https://guides.18f.gov/accessibility/images/).
2. Pixel icons next to words are hidden from screen readers; an icon on its own has a name.
3. Star ratings and other symbol scales also give the number in hidden text, such as "4 of 5
   stars".

## Motion

1. Nothing moves, blinks or flashes for more than five seconds unless the person asked for it
   or can pause it. Source:
   [WCAG 2.2.2](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html).
2. When the device asks for reduced motion (`prefers-reduced-motion: reduce`), animations and
   transitions stop. `base.html` does this for the whole site; the title screen also shows a
   still picture in place of its 3D stadium. Source:
   [WCAG 2.3.3](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html).
3. Nothing flashes more than three times a second. Source:
   [WCAG 2.3.1](https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html).

## Page titles and language

1. Every page has a `title` that starts with what is on the page, then where it is: "Week 1 ·
   2026 CVL Season · Viperball Stats". Source:
   [WCAG 2.4.2](https://www.w3.org/WAI/WCAG22/Understanding/page-titled.html),
   [GOV.UK page titles](https://design-system.service.gov.uk/patterns/question-pages/).
2. The page language is set: `<html lang="en">`. Source:
   [WCAG 3.1.1](https://www.w3.org/WAI/WCAG22/Understanding/language-of-page.html).
3. Plain language: short sentences, everyday words, no dashes in prose. Players and coaches are
   women; write "she" and "her". Source:
   [18F content guide](https://content-guide.18f.gov/our-approach/plain-language/).

## Errors and empty states

1. An error message says what went wrong and how to fix it, sits next to the control or at the
   top of the page, and is announced (`role="alert"`). Source:
   [WCAG 3.3.1](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html),
   [GOV.UK error message](https://design-system.service.gov.uk/components/error-message/).
2. A success note uses `role="status"` so it is read without moving focus.
3. An empty list or table says so in a full sentence and, when there is one, gives the next
   step ("No games played yet. Simulate week 1 to see scores."). Source:
   [18F UX Guide](https://ux-guide.18f.gov/).
4. A page that cannot be found gives a plain 404 page with a way back home.

## How to check

Start the app on a scratch database (`VIPERBALL_DB_PATH`), create a dynasty, start a season
and play a week. Then, with Playwright in Chromium, load each page at 1440 and 390 pixels wide
in the Viperball and Bloomberg dark themes, run axe-core with the `wcag2a`, `wcag2aa`,
`wcag21aa`, `wcag22aa` and `best-practice` tags, tab through the first stops to see the focus
ring, and measure `scrollWidth` at 390 for sideways scroll. The scripts used for the last pass
are in `scripts/a11y/`: `serve.py` starts the app with a dynasty and a played week, `audit.js` runs axe-core and the scripted checks on each page, `func.js` checks keyboard and menu behavior, and `contrast.py` measures theme colors.
