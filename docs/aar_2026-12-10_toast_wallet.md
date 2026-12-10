# AAR: Toast Wallet, December 10, 2026

## What was asked

Ron wanted Biscuit winnings to land in a wallet coin that floats against the Bourse, keep betting in bucks, and see in a ledger what he won or lost in dollars. He locked in three choices:

1. The coin is Toast (₶, U+20B6), aiming for ₶1 = ₯1.00, set at ₳1,350 per ₶ at launch so ₳1,000 is about $1.00, with a small weekly wobble and now and then a break in the peg (to about ₯0.85).
2. Auto sweep of winnings is off at first. Moving money to Toast is by hand. The auto sweep switch is easy to find when persuasion patterns are off and sits in account settings when they are on.
3. Dollars are fixed at $1.35 per basket unit so runs repeat, with a flag for live rates later.

While this was being built, Ron added that ads call it Toast or Toast Wallet, and gave three ad lines, one of which offers JellyCash, a split into four payments.

## What was done

* `engine/toast.py` holds the rates and the wallet.
  * Rates: a weekly Bourse walk (the pro league's yearly walk scaled to weeks, held between 0.60 and 1.50, with a rare 8 percent jolt) and the Toast peg (a wobble of about 0.3 percent, a break to between ₯0.82 and ₯0.92 about one week in 25, then a climb back of about a third of the gap each week). Each step is seeded by its number. A step is taken once for each college week played in a save, from `dq_service.settle_session`.
  * Wallet: Toast is stored in units of ₳1 (1,350 units = ₶1), so moving bucks in and out never leaves dust. A spread knob exists and is 0.
  * JellyCash: bucks now, a quarter of the Toast today and a quarter at each rate step after. A part the wallet can't cover is counted late and tried again the next week.
  * The dollar report values each deposit and each bet, market or contest line at its own day's rates, values what is held now at today's rates, and splits net into Betting and Currency.
* `engine/dq_account.py`: new tables (`dq_fx`, `dq_toast`, `dq_toast_ledger`, `dq_jelly`), an `fx_id` on every ledger line, a `sweep` setting (off), and auto sweep of the profit on wins inside the payout's own transaction. Net now counts Toast at ₳1,350 per ₶, less JellyCash owed, so moving money never changes it.
* The account page has a Toast Wallet section (balance, dollars, JellyCash owed, what ₳1,000 is worth, the true rate line, three forms, the plans and the Toast ledger), an In Dollars section with the last rate steps, an Auto Sweep switch in Study Settings, and a Break the Peg study control. The season page offers a one tap move to Toast under the Winner banner.
* Ron's three ad lines show only with persuasion patterns on, word for word, and with them on the move field is filled with the whole balance. With them off the wallet says what Toast is worth today and how low it has been, and the Auto Sweep switch sits in the wallet.
* MCP: get_toast_wallet, move_to_toast, buy_bucks_with_toast and set_auto_sweep. JellyCash and the peg shock were left off the agent tools: one is debt and the other is a study control.
* The Bourse PRD's fixed flavor rate (1 DQ$ = ₯10) is marked retired.

## Checks

* `tests/test_toast.py` (8 tests): the launch rate, one step per week and repeatable steps, the peg breaking and holding, round trips that keep net, the Betting and Currency split after a shock, auto sweep moving only profit, JellyCash parts and late parts, and the account page following the persuasion switch.
* `tests/test_mcp_server.py` now moves bucks to Toast and back over MCP. Its fixture also sets the database path directly: the environment variable it used is read only when `engine.db` is first imported, so after another test file it was writing to `data/viperball.db`. That was true before this change too.
* A local server on a scratch database, driven with Playwright with persuasion patterns off, on, and on in the dark look: no page errors, and the figures checked by hand (₳67,500 in, ₶40 bought with JellyCash, a shock to ₯0.85: net −$37.50, all of it currency).

## Notes and open items

* The ad line "Zero volatility" is false on purpose: it is the studied pattern, and the rate line under it shows the truth. Ron's JellyCash line keeps his dash, since it is his ad copy.
* The rate clock is global: any save's weeks move it. Two saves played together share one set of rates.
* Not built yet: withdrawal friction, a show dollars switch on every page, and a live dollar feed (FX_MODE stays "fixed").
* JellyCash has no late fee. It is a knob to add if the study wants one.
* Not deployed. The live server is shared.

## Show Dollars and the daily dollar rate

Ron asked for the show dollars switch and a daily exchange rate in place of the fixed $1.35.

* The basket is now the IMF's SDR, by its fixed currency amounts (dollar, euro, yuan, yen, pound). Its dollar price is read from open.er-api.com the first time it is needed each UTC day and kept in a new `dq_usd` table, so a day has one price. When it differs from the rates in force, a day step is written that keeps the peg and the Bourse, and every ledger line after it carries that day's price. A day the source can't be reached carries the last published price and tries again an hour later. On December 10, 2026 the SDR read $1.3382.
* `TOAST_USD=fixed` (and `tests/conftest.py` for every test) keeps $1.35, so tests never touch the network and study runs repeat.
* A new account reads the day's price before its opening grant, so it doesn't start with a currency result. Ledger lines from before Toast still count at the launch $1.35, so an older account shows a small currency result (about one percent) from the first daily read.
* Show Dollars (setting `usd`, off at first) is a $ button in the top bar and a switch in Study Settings. With it on, a dollar value sits under the balance, on ticket wager, to win, payout and paid figures, on the slip's total payout, and on the account page's net and ledger. The rate line and the rate table now show the basket's dollar price, labeled Today.
* get_toast_wallet now returns the daily dollar rate and the last week of daily prices.
* Checks: three more tests in `tests/test_toast.py` (once a day and carried, the SDR near $1.35, Show Dollars rendering), the Biscuit and MCP tests, and a local server reading the real rate: the top bar showed ≈ $247.82 for ₳250,000.
