# After action record: Toast, JellyCash and Butter as partner apps

Date: December 11, 2026

## What was asked

Ron sent a phone screenshot of the account page's Toast Wallet and said the Toast, JellyCash and Butter experiences felt underbaked. The idea had been to borrow from real tools like PayPal, Stripe, Klarna and Robinhood so each feels like a separate service connected to Biscuit, not tacked on. The screen gave no idea what to do, and followed no design system's microcopy or UI rules.

## What was found

Toast, JellyCash and Butter were three bare forms in a row on the account page (Move Bucks to Toast, Buy Bucks with Toast, JellyCash: Pay in 4), each an input and a button with a one line note. Butter and JellyCash loans sat as more forms on the credit page. A form posted straight away with no review, and the only feedback was a note at the top of the page. Nothing set the three services apart from Biscuit or from each other.

## What was built

* `stats_site/templates/_partners.html`: a partner kit. A sheet with the partner's mark, a "Connected to Biscuit" chip and a close button; a three step indicator (Amount, Review, Done); a big amount field; option cards; review rows with the total set apart; a payment schedule timeline; a receipt; and tiles that open each partner. Each partner has its own colors, type, shapes and voice.
* Three pages, each a sheet in Biscuit:
  * `/stats/biscuit/toast`, modeled on PayPal and Cash App wallets with Robinhood's price chart. A big balance with its dollar value, the price of ₶1 in ₯ over the last rate steps against a dashed ₯1.00 line, Add from Biscuit and Send to Biscuit, and its activity. Sending to Biscuit offers JellyCash Pay in 4 as a way to pay, the way pay later appears at checkout.
  * `/stats/biscuit/jellycash`, modeled on Klarna and Affirm. Pick an amount and a plan (Pay in 4 or Monthly); review shows each payment on a dot timeline, the fee or interest, the APR and the total; your plans list the bucks loans and the plans paid with Toast, with a Pay button.
  * `/stats/biscuit/butter`, modeled on a card issuer's app. The card, a statement (balance, minimum due, interest a week, Biscuit Score), Pay card with Full balance or Minimum, Draw cash with a review of the new balance, weekly interest and next minimum, and card activity.
* Every money move goes Amount, Review, Done. Review is a GET page that moves nothing; Confirm posts to the same engine calls as before; Done is a receipt with Back to Biscuit.
* The account page's Toast Wallet section is now Wallets and Pay: three tiles. The credit page's Butter and JellyCash sections are now the same tiles under Connected Services; markers, student loans, what you owe, autopay and bonus bets stay.
* Persuasion patterns follow the account switch inside the sheets: Ron's three Toast ad lines, "0% interest" headlines, filled in amounts, JellyCash picked as the way to pay and Butter's minimum payment picked. With them off, paying in full is picked, the cost comes first, and the auto sweep switch is in the Toast sheet.
* The style guide has a Partner apps section with each partner's look and voice and the shared rules. Inside a sheet the services use sentence case, as the real ones do; Biscuit's Title Case stops at the sheet's edge.
* The partner classes are prefixed (`pt-toast`, not `toast`), since the site already uses `.toast` for its hidden pop up notices and the first Toast sheet rendered blank.

## Checks

* `tests/test_toast.py::test_partner_apps_review_then_confirm`: each partner's review moves nothing, confirm moves it and lands on the receipt, limits give a plain error, and the credit page shows the tiles. The account page test now finds the ads on the tile and the sheet.
* Screenshots on iPhone 13 and a 1280 wide desktop of each sheet, each review and a receipt: no page wider than the screen, no page errors.
* Smoke: `tests/test_biscuit.py`, `tests/test_nicegui_frozen.py`, `tests/test_root_opens_stats.py`, plus `tests/test_toast.py`.

## Not done

* The MCP tools still call the engine directly with no review step, as before.
* The win banner's one tap move to Toast on the season page still posts straight away.

## Copy pass: Microsoft, 18F and red pen

Ron asked for the partner sheets' copy to follow the Microsoft Writing Style Guide's UI rules, the 18F content guide and his red pen editorial standard (quarterback/red-pen-editor: cut what repeats, announces or over explains; keep every fact, number and limit; keep the voice).

Every visible string, label for screen readers, error and receipt was pulled from each sheet and step with persuasion patterns on and off, then rewritten:

* Sentence case for the one Title Case button left ("Turn Auto Sweep On" is now "Turn on auto sweep"), and no end punctuation on labels.
* Words in place of symbols in sentences ("₶1 is worth ₯1.0000", "₳1,350 for each ₶1"), commas in place of bullets inside a line, and one APR format (19%, not 19.0% in one place and 19% in another).
* Errors now say what to enter: "Enter ₳190,000 or less. That's what Butter has available." and "Enter an amount from ₳100,000 to ₳2,000,000 for Monthly."
* Red pen cuts: "Check the numbers." before "Nothing moves until you confirm."; the "From your bucks" note under "Added from Biscuit"; the "Butter: Draw" note under "Charge" (now "Cash draw" or "Paid at checkout"); "JellyCash" repeated in front of each plan name inside JellyCash; a footer that said weekly twice.
* Claims made true: "Split any amount" is now "Split up to ₳500,000", and "No hard credit check" is "No credit check", since JellyCash runs none.
* Receipts and buttons name the result: "Moved to Toast", "Sent to Biscuit", "Move more", "View your plans", "Edit amount".
* Ron's three Toast ad lines stay word for word: they are the studied pattern.

The style guide's shared partner rules now list these rules and their sources, and the README says the sheets follow them.

Checks: `tests/test_toast.py` (13 passed), with its expected strings updated.

## Preset amounts and approved lines

Ron's note: no real app makes you type any amount you like for credit. A lender extends a line, or an ATM shows a block of fast cash amounts. Typing is friction, and picking the amount for the user is itself a dark pattern, a way to make sure they take it.

* JellyCash now opens on an approved line: "You're approved for ₳300,000" (or "Your limit" with persuasion patterns off). The line is the plan's cap times a share set by the Biscuit Score band: 100% Excellent, 80% Good, 60% Fair, 40% Poor, 20% Very poor, rounded down to ₳10,000 and never under the plan minimum. The plan is a tab (Pay in 4, Monthly) instead of a radio pair.
* Under it, a grid of up to five preset amounts from ₳10,000, ₳25,000, ₳50,000, ₳100,000, ₳250,000 and so on, with the whole line as the last, full width block ("Your full approval" or "Full limit").
* Butter's Draw cash is the same grid, up to what is available, with "All available" last.
* With persuasion patterns on, the whole line is picked for you on both. With them off, nothing is picked, and Review asks you to choose one.
* Review now checks against the approved line, not the plan cap. Errors read "Choose an amount from ₳10,000 to ₳300,000. That's your Pay in 4 approval."
* Toast transfers keep a typed amount, since wallets such as PayPal and Cash App take any amount.
* The last block first used a class named `wide`, which the site already pads; it is now `pt-full`.

Not done: the credit page form and the MCP tools still post any amount up to the plan cap, since they skip the sheets.

Checks: `tests/test_toast.py` checks the grid has no typed field, nothing is picked with persuasion patterns off, and the last block is picked on both apps with them on. Screenshots on iPhone 13 of both grids with the patterns on and off: no overflow, no page errors. Smoke plus `tests/test_toast.py`: 51 passed.
