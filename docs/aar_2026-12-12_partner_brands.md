# After action record: Toast, JellyCash and Butter brands

December 12, 2026

## What was asked

Ron said the designs of Butter, JellyCash and Toast were mailed in. He named the logos in particular: JellyCash looked like Klarna, Toast looked like the Toast register app, and Butter was barely tried. He asked why they were so bad.

## Why they were bad

- **No marks.** Each logo was a word in a default font with some CSS behind it. Toast was "toast" in the system's rounded face beside a rounded rectangle. Butter was "Butter" in Georgia italic. JellyCash was bold system text in a pink box. Nothing was drawn, so nothing could serve as an app icon.
- **Copied trade dress.** JellyCash used Klarna's pink and Klarna's trailing period. Toast used a lowercase "toast" beside a bread slice, which is the register app's logo.
- **Colors from the food names.** Toast was cream and crust brown, a warm paper palette Ron has ruled out. Butter was Georgia on white with a yellow card.
- **My own versions were no better.** The JellyCash ad from December 10 was a Big Shoulders wordmark beside a CSS blob, and the Butter card was text on yellow.

Every agent, me included, built the screens and treated the brands as labels to fill in.

## How the directions were chosen

I drew two directions for each brand on a new Partner brands page of the Biscuit redesign canvas. Each was shown as an app icon at four sizes, a lockup on brand color and on white, the partner sheet header, the Biscuit tile and an ad, plus the card for Butter. Before publishing I rendered them locally and redrew three marks that failed at icon size: the first Toast slice read as a chef's hat, the first JellyCash J was a plain letter, and the first Butter B was blocks.

Ron picked:
- **JellyCash A:** four jelly cubes for four payments, the paid one in lime, grape ground, lowercase Baloo 2.
- **Toast A with B's mark:** A's hot orange and Unbounded, with B's bread slice that carries the ₶ coin sign.
- **Butter B:** a B that melts at the bottom, cobalt and butter yellow, wide Syne.

## What was built

1. **`stats_site/templates/_brand_marks.html` (new).** The three symbols drawn as inline SVG on a 100 by 100 grid, in four versions: tile (the app icon), light (white with a hairline), bare (for brand colored grounds) and ghost (the faint B behind Butter's card). Also a wordmark macro, a lockup macro and the font faces. Symbols are hidden from screen readers; the wordmark beside them carries the name.
2. **`stats_site/static/fonts/partners/` (new).** Unbounded Bold, Baloo 2 ExtraBold and Syne ExtraBold, latin subsets, with their SIL Open Font License files. Fontshare was out of reach from this session, so these come from Fontsource.
3. **`_partners.html`.**
   - New palettes for each sheet.
   - Toast's header is an orange bar with a white app icon and a white wordmark, its balance is set in Unbounded, and its buttons use the deeper ember orange (#c73a0a) because white text on the hot orange fails contrast at 3.1 to 1.
   - JellyCash is grape with lime for paid payments on the timeline.
   - Butter's card is cobalt with the ghost B behind a yellow Syne wordmark, and the limit meter is cobalt.
   - The tiles carry the new lockups and tints, and "Open Toast ›" and the others lost their arrow glyph.
4. **`book_toast.html`, `book_butter.html`.** The JellyCash option at Toast checkout uses the new lockup, and Butter's card draws the ghost B.
5. **`_ads.html`.** The JellyCash banner is grape with the four cube symbol, a lime Baloo 2 headline and the jellycash wordmark over "from Biscuit". On phones the wordmark and "from Biscuit" line up on the left.
6. **`_book_kit.html`.** The advance button on open parlays is grape to match. Styles for an older Butter card and JellyCash mark that no page used any more were removed.
7. **`book_style.html` and the README.** The style guide's partner table shows the lockups and the new looks, and wraps instead of running off the page. The version history and the README's partner and ads paragraphs describe the brands.

## Checks

- Contrast, by formula: white on grape 14.1, lime on grape 11.0, white on cobalt 6.7, yellow on cobalt 5.2, white on ember 5.2.
- Screenshots of each sheet, its header on desktop and phone, the tiles, the JellyCash ad on desktop and phone, and the style guide table.
- Biscuit, Toast, frozen NiceGUI and root redirect tests pass.

## Left as is

- Ron's Toast ad copy, including its dash, stays word for word, as the style guide's rule on studied persuasion copy says.
- The Butter ad still runs inside the Biscuit rotation under Biscuit's wordmark, as built on December 10.

## Follow up: the brand language in the style guide

Ron asked for the descriptions from my reply to go into the work. The style guide's Partner apps section now has a Marks part: all six icon versions, what each product is and the idea behind its mark, the four versions in `_brand_marks.html`, and a Don't list drawn from why the old logos failed (system font names, borrowed trade dress, colors from the food name, white on hot orange).
