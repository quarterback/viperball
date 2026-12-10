# After action record: Biscuit light redesign

December 10, 2026

## What was asked

Ron said Biscuit, the betting, markets and fantasy app inside the college sim, still did not look well designed. It was too dark and not polished, though the goal had been to learn from real apps. He reviewed a set of mockups on a design canvas first, chose the direction, and then asked for it to be built.

The choices he made before the mockups:

- Biscuit gets its own page. The site nav stays; the breadcrumb, page title and season tabs step aside on every screen size.
- The "brand loud" direction: the logo's navy, gold and teal on white, with bolder headings.
- Light by default, like the rest of the stats site, with dark kept as an option.
- No outside design system. Biscuit's own colors with the stats site's Geist type.

## What was wrong before

Screenshots of the build that was merged on December 9 showed:

- Biscuit sat inside the season page as a black panel, starting about 320 pixels down, under the breadcrumb, the page title and two rows of season buttons.
- Almost every element had its own border: mode tabs, chips, figure cards, price buttons and boost cards. With everything boxed, nothing led.
- Each price button stacked three lines at about the same weight.
- The boosts glowed amber.
- Lines and Book Report were a small unstyled line under the tabs.

## What was built

1. **Own page and band** (`_book_kit.html`, `college/book.html`, `book_account.html`). Biscuit fills the width under the site nav. The breadcrumb, page header, season tabs and footer are hidden on Biscuit pages at every width, and the page background matches the app.
   - A logo navy band carries the wordmark and the season name, which links back to the season. It also holds the week, the odds switch, the balance in gold with a gold outline deposit button, and the account link with the mascot badge, status and progress.
   - The four modes are tabs along the bottom of the band with a gold underline, and Lines and Book Report sit at the right of the same row.
   - On phones the band becomes a sticky bar with a back arrow, and the modes become a white tab bar fixed to the bottom.
2. **Colors.** White cards on a cool gray page (`#edf1f6`), navy ink, and the logo's colors, each with one job:
   - Gold is the main button, the balance, boost prices and the current tab.
   - Navy marks a picked price, with a gold check.
   - Teal is Yes, money won and links.
   - Coral is No and money lost.
   - Gold text on white is for boost tags and prize pools.

   Every text color clears 4.5 to 1 on both the page and a card. The token names stay the same, with new values, plus `--bk-band`, `--bk-gold` and `--bk-selected`.
3. **Dark look.** A `look` setting (light or dark) in the account settings, a `POST /stats/biscuit/look` route like the odds switch, and a `bk_look()` template global. The account page has a Look choice. The dark look uses deep navy surfaces and gives picked prices a gold fill.
4. **Type.** Big Shoulders Display, a condensed athletic face that echoes the wordmark, is used for section titles, the balance, boost prices, big chances and payouts. It is served from `stats_site/static/fonts/big-shoulders/` with its OFL license, taken from the Fontsource package. Everything else is Geist, the stats site's own face. Column headings are sentence case.
5. **Sportsbook.**
   - Boosts are white cards: the boost's name in gold with a bolt, the pick, the matchup, and a navy price block with the old price struck and the new one in large gold type.
   - Games are white cards with logo, rank, name and record on one line. Prices sit on a soft gray, and the conference and the +N Markets link go in the card's last line.
   - The bet slip has a navy heading with a count. It shows the Singles or Parlay switch, the legs, the wager, the summary with Total Payout as the big figure, a gold Place Bet button, and a footer linking to open bets.
   - The phone slip bar is a navy bar showing the count, the parlay's price and what it pays.
6. **Markets.**
   - The kinds of market are underline tabs.
   - Markets read as rows: logo, question with its kind, volume and Desk badges, the chance in large type with a bar, the week's move, then the Yes and No buttons. A plus opens a small menu that adds Yes or No to the combo ticket.
   - The combo ticket now sits beside the list, with a dashed empty state.
   - A market's page leads with the chance in very large type, then Yes, No and Model on one ruled line. The trade ticket has a navy heading. On phones the Buy Yes and Buy No buttons are solid teal and coral.
7. **Fantasy.**
   - Contests are a table: entry, field, paid places, prize pool and first place. On phones each contest becomes a row.
   - In the player pool, each player carries a navy position chip.
   - The lineup card has a navy heading with the projection and a gold salary meter, slots with dashed "Add a Viper" style placeholders, and a line saying what to do next ("Fill 3 more slots, then enter a contest").
8. **Activity.** At Risk is the lead figure, with Open Bets, Season P&L and Cash Out Value beside it. Open and Settled are underline tabs, and tickets sit in one list with dividers. Each ticket's footer shows labeled Wager, To Win and Payout, with the cash out button at the right. The mascot and status sit beside the list.
9. **Style guide and README.** The color tables for light and dark, type styles, button, price and menu notes and the version history are updated. The README's phone section is now "Page, look and logos".

## Where the canvas and the build differ

- The copy keeps the betting app terms from the December 9 copy pass, such as Bet Slip, Place Bet, Unch and +39 Markets. The canvas used sentence case for a few labels. The column heading Wk Δ stays, with its full meaning in a tooltip.
- The canvas showed an enter button in the lineup card. The real flow enters each contest from its row, so the lineup card instead says what to do next.
- The canvas showed a trade ticket beside the market list. In the app, trading happens on a market's own page, so the list's side card is the combo ticket.
- A price you already hold keeps a gold outline. The canvas had no example of one.
- Phone contest rows leave out the first place amount, which repeats the prize pool on a narrow screen.

## Checks

- Smoke only, as Ron asked: `tests/test_biscuit.py`, the frozen NiceGUI check and the root redirect check, 27 passed.
- One new test covers the look: light by default, the band on the page, the dark switch, a bad value ignored, and the account form.
- The style guide's contrast test now checks light text tokens on white and on the page, and dark text tokens on the dark card.
- Screenshots of a 24 team season, three weeks in with three open bets, were looked at in the light look at desktop (1440) and phone (390) width: board, game page, Markets, a market's page, Fantasy, Activity and the account page. The dark board, the dark Fantasy pool and dark Markets on a phone were also checked. There were no script errors.

## Fixed on the way

- One template edit dropped a quote in the wager limits tooltip and broke the page. Caught on the first render.
- Tables picked up the site's monospaced number face. Biscuit tables now use Geist with tabular figures.
- Market tabs wrapped into three rows on phones. They now scroll sideways.
- The board's team search stayed white in the dark look.
- The pinned slip and lineup card slid under the site's sticky nav. They now pin below it.
- The contest table's copy button sat inside the table box. It moves into the Contests heading like the others.
