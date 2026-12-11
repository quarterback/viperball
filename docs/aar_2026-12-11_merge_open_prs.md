# AAR: merging the open Biscuit pull requests (Dec 11)

## What was asked

Ron merged #494 and asked for every remaining open pull request to go in: #492 (credit and personas), #493 (ads, built on #492) and #495 (agent bets, Toast Wallet, Show Dollars).

## What happened

All three conflicted with main after #494. Since #493 holds #492, both were merged into #495's branch along with main, so every conflict was settled once and the three pull requests close together.

## Choices made while merging

* **Placing bets by agent.** Main already had quote_bet and place_bet (with boosts, a board version check and a stake per pick). Those stay. This branch's quote_parlay and its own place_bet were removed, and its MCP test now leaves placing bets to main's test.
* **Biscuit's top bar.** Main's sim button and this branch's bowl and round names share the top bar pill.
* **Personas and Toast.** Personas turn the old "default" account into "you" and read "default" as whichever persona is active. The Toast Wallet and Toast JellyCash tables join that rename, and Toast's functions read "default" the same way, so each persona has its own wallet. Before this, Toast would have posted to an account that no longer exists.
* **Net.** Net now adds what sits in the Toast Wallet and takes off what is owed on credit.
* **Two JellyCash products.** Credit's JellyCash lends bucks (Pay in 4, Monthly). The Toast Wallet's JellyCash splits a Toast purchase into 4 parts. Both stay under the one brand; ledger lines for the Toast kind read "JellyCash Toast".
* **Show Dollars** carries over to the new bonus bet line and to Spending Power in the top bar.
* **Entry settling.** The persona version of the entry settle query had dropped the fee, which the auto sweep needs to work out profit. It's back.

## Checks

* Biscuit, MCP, Toast, the frozen NiceGUI check and the root redirect: 51 passed, then the new Toast persona test.
* The full suite, run once after the merge.

## Left alone

The two CI failures that also fail on main (the walk-on depth test and the aria-sort check in the page audit).
