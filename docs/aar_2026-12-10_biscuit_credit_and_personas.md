# After action record: Biscuit credit and personas

December 10, 2026

## What was asked

Ron wanted Biscuit's simulation of real betting apps to go further. It wasn't manipulative enough about getting a player to spend more, stay overleveraged and keep going. He has been playing wild parlays for big paydays because safe play is slow, and he can add money any time. He asked for ways to borrow and get credit, like Wall Street Raider had, and for the tricks real platforms use to keep the cycle going. He asked me to research the real products first and confirm the plan with him.

His choices:

- Borrowing: a weekly credit line, markers, Biscuit student loans, and parlay advances with margin on markets.
- Tricks: a VIP host, bonus bets with a deposit match, and parlay insurance with a near miss message.
- Default: collections.
- The existing persuasion switch governs all of it. Credit is always offered; with the switch off, the tricks stop and every loan shows its true cost.
- His own idea, added after: a credit card or Affirm style product where winnings pay back what you borrowed, so you stay in the cycle. He named them Butter and JellyCash.
- Personas: extra accounts that play set ways, to test behaviors.

## What the research found

- Bookies give players a weekly credit limit and settle each week once a player passes their "figure" (Gambling911).
- Casino markers are interest free credit treated as checks. They turn into fees, interest and, in Nevada, a felony when unpaid (Shouse Law; Las Vegas Advisor).
- Kalshi asked the CFTC in September 2026 to allow margin on event contracts, and in October 2026 began lending against bitcoin for perpetual futures margin (CDC Gaming; Crypto Briefing).
- The UK banned credit card gambling in 2020 (UK Gambling Commission). DraftKings, FanDuel and BetMGM stopped taking credit cards in the US.
- VIP hosts reward losing players. Regulators found that winners' limits get cut while losers' limits are raised (CBS News).
- Bonus bets don't return the stake, and deposit matches sit behind playthrough requirements.
- Parlay insurance pushes bettors to longer parlays through the near miss.
- New Jersey threatened fines over offers to reverse withdrawals (Legal Sports Report).

## What was built

1. **`engine/dq_credit.py`.** All the credit:
   - Butter, a revolving card. With persuasion on, it pays the rest of any stake at checkout.
   - JellyCash: Pay in 4 at "0% interest" with a 4% fee, Monthly with interest, and parlay advances.
   - Markers, student loans with deferral, and margin loans.
   - The Biscuit Score and the payout sweep (payouts repay loans first).
   - The weekly billing cycle: dues, autopay, interest, late fees and collections after two misses.
   - Bonus bets, the deposit match with 10x playthrough, parlay insurance, and the VIP host.
2. **`engine/dq_account.py`.** Personas are accounts. The account that was "default" becomes "you" once, and "default" now means the active persona. Every public function reads it that way, so the site and the MCP tools play as whoever is active.
   - `_post` asks Butter to cover a stake, trade or entry the balance can't.
   - `place` takes bonus bets, and `settle` pays a bonus bet its winnings only and runs parlay insurance.
   - Net subtracts what you owe. Status multiplies limits by the host's factor.
3. **`engine/dq_personas.py`.** Five autopilot strategies (parlay chaser, grinder, whale, lottery ticket, margin trader) and margin calls.
4. **`engine/dq_service.py`.** `settle_session` settles every persona. After that it makes margin calls, sweeps payouts, runs one billing cycle for each finished week, and lets autopilot play the next board.
5. **`engine/dq_market.py`.** Orders at 2x or 3x margin, and resolution that settles every persona's positions.
6. **Pages.**
   - A credit page (`book_credit.html`), with the Butter card as its one bold element.
   - A personas page (`book_personas.html`).
   - In the band: spending power or balance with what you owe, a Credit link, and who you're playing as.
   - The host card on the board, bonus bets on the slip, the advance on open parlays, and margin on the trade ticket.
7. **MCP.** New tools: `get_credit`, `borrow`, `repay`, `list_personas` and `set_persona`. Per the MCP agent's note, `get_credit` leaves out the host's settings.

## A season with every persona

A 12 team test season with all five strategies on autopilot showed how each one plays out:

- **Parlay chaser:** ended up in collections by week 5 with its score at the 300 floor, while the host kept raising its Butter limit and sending bonus bets.
- **Lottery ticket:** collected "so close" refunds.
- **Margin trader:** took two margin calls.
- **Whale:** borrowed through markers and a student loan, won its favorites and paid everything off.
- **Grinder:** stayed near even and never borrowed.

## Writing

All new copy got a pass against Ron's microcopy rules: the Nielsen Norman Group's 3 I's and the 18F content guide.

- **Sentence case.** Every new heading, label and button uses it.
- **One job each.** Each line informs, influences or helps you act, never two at once.
- **Buttons say what they do.** For example: "Draw from Butter", "Borrow in 4 payments", "Take a student loan", "Deposit ₳100,000 and claim the match", "Go to credit". Confirmations reuse the button's verb: "Save autopay" confirms "Autopay saved".
- **Visible labels.** Every amount field has one, with the allowed range in the label.
- **Errors.** Each says what happened and how to fix it ("Choose 1x, 2x or 3x margin", "This parlay already has an advance. Each parlay can have one").
- **Influence copy.** "0% interest" and the host's messages appear only with persuasion patterns on. With them off, the same spot states the APR and the cost in bucks.
- **No dashes or bullet dots.** None in the new prose or meta lines.

## Checks

- **New tests in `tests/test_biscuit.py`:**
  - Sweep, cycles and collections.
  - Butter covering checkout only with persuasion on, and bonus bets paying winnings only.
  - Personas switching, autopilot betting after a week, and the new pages.
  - The old account becoming "you".
- **MCP test:** a new test of the credit and persona tools.
- **Results:** the Biscuit, MCP, frozen NiceGUI and root redirect tests pass.
- **Screenshots** on desktop and phone, with persuasion on and off. Fixes from them:
  - The host card had landed inside the results note.
  - The Butter card showed the score's APR while the loan row showed the loan's.
  - The advance button's text was too dark.
  - Fieldsets had raw borders.
  - The phone top bar ran off the screen.
  - An advance could reach eight times the stake. It's now capped at three.

## Left for later

- Autopilot acts once each time settlement runs. Simulating several weeks at once gives personas one turn, not one each week.
- Pick 'em and pool state lives in the season, not the persona. Switching personas mid pool shares that pool's state.
- Older Biscuit screens still use Title Case. The credit and persona pages use sentence case.

## Sources

- [UK Gambling Commission: gambling on credit cards to be banned from April 2020](https://www.gamblingcommission.gov.uk/news/article/gambling-on-credit-cards-to-be-banned-from-april-2020)
- [Gambling911: How Bookies Settle Up With Customers](https://www.gambling911.com/node/27904)
- [Shouse Law: casino markers](https://www.shouselaw.com/?p=9691)
- [Las Vegas Advisor: using markers in casinos](https://www.lasvegasadvisor.com/blog/using-markers-in-casinos/)
- [CDC Gaming: Kalshi seeks CFTC approval on margin trading](https://cdcgaming.com/brief/kalshi-seeks-cftc-approval-on-margin-trading/)
- [Crypto Briefing: Kalshi partners with BitGo for crypto backed loans](https://cryptobriefing.com/kalshi-bitgo-crypto-backed-loans-futures/)
- [CBS News: online betting companies lavish losers with rewards while capping winners](https://www.cbsnews.com/news/online-betting-apps-losers-perks-limiting-winners/)
- [Legal Sports Report: NJ sportsbooks caught encouraging players to cancel withdrawals](https://www.legalsportsreport.com/47170/nj-sportsbooks-caught-canceling-withdrawals/)
