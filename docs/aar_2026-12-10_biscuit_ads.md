# After action record: Biscuit and JellyCash ads

December 10, 2026

## What was asked

Ron wanted a more prominent, sports media way into Biscuit than its tab in the site nav. He asked for well placed ads for Biscuit and JellyCash, as separate products, the way gambling apps now sponsor everything in sports. He asked me to look at how real ones are done first. Partway through he added that the ads don't have to link to anything; they only need to be ads.

## What real ones do

- **Odds in coverage.** Sportsbooks put their odds inside the media itself. ESPN's betting partner said it was working to show odds in stories and box scores (CDC Gaming, August 6, 2025).
- **A headline offer over small print.** Sportsbook ads lead with a big bonus line and put the terms underneath. theScore Bet's listing offers new players up to $1,000 in bonus bets if their first bet loses, with "T&Cs apply" (App Store).
- **Pay in 4 sponsorships.** Pay later brands sponsor teams the same way. Klarna's multi year Chicago Bulls deal promotes its interest free Pay in 4 through practice jerseys, the arena scoreboard and LED boards (Boardroom; FF News, March 17, 2026).
- **Volume.** A University of Bristol study counted 3.5 gambling messages per broadcast minute in the 2025 NHL Finals (SiGMA).

## What was built

1. **`stats_site/templates/_ads.html`.**
   - Five Biscuit creatives: parlays, parlay insurance, boosts, cash out, status, and the Butter card.
   - Three JellyCash creatives: Pay in 4, advances, Monthly.
   - The odds strip, and the styles.
   - Every creative has a headline, a line saying what the product does, and small print saying what it costs, all from Biscuit's real rules.
   - Biscuit's banners are navy with the mascot and a gold Big Shoulders headline. JellyCash's are grape with a gold jelly mark.
   - Each carries an "Ad" tag and is an `aside` labeled as an advertisement for screen readers.
2. **`base.html`.** A banner under the page header and another before the footer, one for each brand. The page address picks the brand and the creative, so a page keeps its ads while the site shows a mix.
3. **`router.py`.**
   - `vb_ads` decides whether a page carries ads: never on Biscuit's pages or the editor, and never with persuasion patterns off.
   - `_game_odds_ad` gives a game on this week's board its spread, total and moneyline for the "Odds by Biscuit" strip.

## Writing

The ad copy is influence copy, so each line keeps to one job:

- The headline sells.
- The line under it says what the product does.
- The small print says the cost or the catch: the 4% Jelly fee, payments taken from payouts, bonus bets that don't return the stake, cash out's 6% cut.

Everything is in sentence case, with no dashes. The ads make no claim the products don't back up.

## Checks

- A new test confirms:
  - two ads on a stats page;
  - none on the Biscuit page;
  - the odds strip on a game this week;
  - no ads with persuasion patterns off.
- The Biscuit tests pass.
- Screenshots on desktop and phone. Fixes from them:
  - The JellyCash banner's tag had fallen into its grid and pushed the copy aside.
  - The Butter ad sat under the JellyCash brand; it moved to Biscuit, whose card it is.

## Sources

- [CDC Gaming: New ESPN Bet feature integrates fantasy sports with betting app](https://cdcgaming.com/brief/new-espn-bet-feature-integrates-fantasy-sports-with-betting-app/)
- [App Store: theScore Bet](https://apps.apple.com/us/app/-/id6463805689)
- [Boardroom: Klarna is ready to run with the Chicago Bulls](https://boardroom.tv/klarna-fintech-chicago-bulls-partnership/)
- [FF News: Klarna teams up with the Chicago Bulls](https://ffnews.com/newsarticle/klarna-teams-up-with-the-chicago-bulls-to-launch-multi-year-experiential-partnership)
- [SiGMA: NHL finals hit 4.70 gambling ads per minute](https://sigma.world/news/nhl-finals-gambling-ads-study/)
