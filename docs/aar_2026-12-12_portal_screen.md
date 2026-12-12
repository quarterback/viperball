# Transfer portal as a search screen

## What happened

Ron sent a phone screenshot of the transfer portal step on the dynasty page: about 880 players in one list, each row carrying full sentences (what she cares about, why she left, how your program looks to her). He called it abysmal on mobile and nothing like Football Manager or any text sim.

## What changed

The portal step is now a scouting list, the way management sims show one:

* A bar at the top of the list: how many are in the portal, transfer spots left, how many you offered, and Close the portal.
* Filters: name or school, position, and Show (everyone, would start for you, left for money, you offered).
* Every column header that holds a number or a name sorts the whole list on the server, with the arrow showing which way.
* 25 players to a page, with the shared pager, and each page link and sort keeps you at the list.
* One short line per player: name, position, OVR, POT and seven ratings (speed, agility, power, awareness, hands, tackling, kicking), the school she left, a short reason tag (Playing time, Scheme, Coach left, Home, Money, Fresh start, Better program, Grad transfer), offers, and Offer and Sign buttons.
* Potential shows as one to five stars, since it is a 1 to 5 scale. Ratings are colored in four bands: 85 and up solid green, 75 to 84 light green, 60 to 74 plain, under 60 red.
* Tags on the name: Starter when she would start for you, Offered once you offered.
* The sentences moved into a profile under the name: why she left, what she wants, how your program looks to her, the money she asks, and all eleven ratings.
* On a phone the rating, school, reason and offer columns hide. Each row becomes the name with a second line (year, school, reason, asking price, offers), then position, OVR and POT, then the buttons.
* Offer and Sign come back to the same page of the list, filters kept, instead of the top of the dynasty page. Offer hides once you offered.

The router does the filtering and sorting (`_portal_screen` in `stats_site/router.py`), and `_pager.html`'s sort header takes an optional anchor.

## Checks

* `tests/test_portal_screen.py`: 25 to a page sorted by OVR, each filter, sort by name.
* Screenshots of a 16 program dynasty's portal on an iPhone 13 and a 1366 wide desktop, with a profile open. The first shots showed potential (1 to 5) colored as if it were a 0 to 100 rating, a top bar that slid under the site header, and big buttons on the phone; all three were fixed and shot again.
* Smoke: `tests/test_biscuit.py`, `tests/test_nicegui_frozen.py`, `tests/test_root_opens_stats.py`.

## Not done

* The rest of the dynasty page (program card, ads, tabs) still sits above the portal. 
* The recruiting market page was not changed.

## The portal in rounds, a staff brief and a budget filter

Ron's next notes: he needs to search the portal by ratings and by what he can afford (Football Manager hides players you can't afford, with a switch to show them), he wants to hand offers to his GM or a coaching staff member instead of searching or ignoring the portal, and the portal should play in rounds the way Front Office Football runs free agency, not all at once.

Research first (Football Manager, Out of the Park Baseball, Hattrick, Civilization VI, Papers, Please, Front Office Football). The patterns taken:

* Football Manager: a search starts from position, age and budget; an assistant option hides players you could not afford, and you can turn it off; a Recruitment Focus is a brief your scouts work on their own, reported back as recommended and near matches; any task can be delegated or taken back.
* Front Office Football: each top free agent picks the day he signs, the best go early, and an early offer does not end his wait.
* Civilization VI: put the answer where you are looking, not one click away.

What changed:

* The engine already ran four rounds of offers and decisions inside Close the portal. They now play one at a time. `assign_decide_rounds` gives each player her round (by rank, best first, with a small draw of its own) and `resolve_all` takes a `ready` rule so only players whose round it is choose. The last round settles everyone holding an offer, then the portal draft runs as before.
* `POST /offseason/portal/round` plays one round; `POST /offseason/portal/resolve` now plays every round left; `POST /offseason/portal/brief` hands the portal to the GM or the coaching staff, or takes it back.
* `_staff_portal_offers` makes the brief's offers at the start of each round, through the same offer path as the Offer button, so the GM still prices them.
* `nil_economy.gm_would_pay` answers whether the GM would meet a money mover's asking without spending anything (the GM's pricer takes the money as it prices, so the old check could not be used to filter a list).
* The page: a round tracker with Play round N and Play every round left, a line on how rounds work, the last round's results (how many signed, the biggest moves, who you signed, who you lost and who your staff offered), the staff brief form, a Decides column (This round or Round N), Decides this round in Show, a Ratings at least panel for OVR, POT and the seven ratings, and the budget filter on by default with a count of who it hides.

Results change: players now decide by their round, not all in the first round they hold an offer.

Checks: `tests/test_portal_screen.py` (budget on by default, rating minimums, decides this round, decision rounds best first and set once, only players whose round it is decide). A 16 program dynasty: brief to the GM, round 1 played through the API, screenshots.

## Loading and results screens between rounds

Ron: between offseason rounds there must be a loading screen or an interstitial, or a player (on a phone most of all) thinks nothing is happening.

* Play round N and Play every round left now run as background jobs (`portal_round`, `portal_rest` in `api/sim_jobs.py`), like Advance and Finalize.
* While one runs, the dynasty page is a loading screen: what is being played ("Playing round 2 of the portal"), a moving bar, a line that steps through what is happening (your staff's offers, other programs' offers, GMs pricing, players weighing offers, signings), the time so far, and a note that it is fine to leave or lock the phone. Advance and Finalize get their own steps. With reduced motion the bar stands still.
* When a round ends the page moves to a results screen (`/stats/dynasty/{id}/portal-results`): how many signed, how many with you, how many you lost, transfer spots left, who signed with you, who you lost and where she went, who your staff offered, who is still weighing your offer and when she decides, and the biggest moves. Its buttons come after the cards: Play the next round, or Back to the portal list. They were pinned to the bottom of the screen at first, but on a phone they covered the first card, so they now sit in the page. After the last round it says the portal is closed and leads to recruiting.
* Every other offseason form (Open the portal, Offer, Sign, Save brief, signing day and the rest) shows a full screen working layer the moment it is sent, named for the button, and Advance to offseason shows one too. Coming back with the Back button clears it.

Checks: `tests/test_dynasty_step_jobs.py` plays a round through the job: the loading screen shows, the job lands on the results screen, and the screen lists who signed, who was lost, who is still waiting and the next round's button.

## Plain UI and microcopy pass on the round screens

Ron asked for the loading screen, the results screen and the portal step to be checked against plain UI rules (no decoration that does no work) and the Microsoft Writing Style Guide's UI rules. No skill for the first was installed, so the rules were applied by hand.

What changed and why:

* **The loading screen no longer pretends.** Its step line ticked through a list every 2.5 seconds, whatever the engine was doing. That is fake progress. It now shows a plain list of what the step does, without claiming which part is running, and a real progress line when there is one: playing the rest of the portal now runs round by round and says "Round 2 of 4". The time reads 0:12, the same way at every length.
* **The results screen is tables, not cards.** Green and red tinted cards gave way to sections with a heading rule and a table each (player, position, previous school, new school, OVR), as a text sim lays out a news report. On a phone the From column drops out. The row of big numbers became one sentence. The separate "Your staff offered" card only repeated names already shown, so those rows now carry a small "Staff offer" tag instead.
* **The working layer is flatter.** The blurred backdrop and drop shadow are gone; the card has a plain border.
* **Copy, to the Microsoft rules** (sentence case, verb first buttons, short, no sentence on a button, device neutral words):
  * "Round 1 is over" became "Round 1 results"; the all caps kicker became a sentence case link back to the portal.
  * "The portal is closed. Go to recruiting" was a sentence on a button. It is now a line of text and a "Go to recruiting" button.
  * "Back to the portal list" became "Back to portal"; "Play every round left" became "Play the rest".
  * Ron's follow up: use the words sports sites use for transfers, as ESPN's and On3's portal trackers do. "You lost" became "Targets who committed elsewhere" with a "Committed to" column, "Signed with Air Force" became "Air Force commitments", "Still weighing your offer" became "Uncommitted targets", "Biggest moves" became "Top commitments", From and To became "Previous school" and "New school", and the summary reads "7 players committed. Air Force landed 1 and missed on 1." The portal step's short report uses "Commitments" and "Committed elsewhere".
  * "Hand the portal to your staff" became "Let your staff make offers"; "Positions of need (none checked means any)" became "Positions you need (leave all clear for any)"; "OVR at least" and "Ratings at least" became "Minimum OVR" and "Minimum ratings".
  * "Tap a name" became "Select a name", which works for touch and mouse.
  * "You can leave this page or lock your phone. It keeps going, and this page moves on by itself when it's done." became "You can leave this page. The work keeps going, and this page updates when it's done."
  * The how rounds work line was cut to three short sentences.
* The last round's results on the portal step link to the full results screen.

Checks: the smoke tests and the portal and step job tests; phone screenshots of the loading and results screens.

Ron then asked for the same words across all recruiting copy. The recruiting pages already used tracker terms (committed to, signed with on signing day, signing day tracker, class rankings, offers, stars), so the changes were in the transfer copy outside the round screens:

* The NIL moves page: "Left" became "Previous school", "Signed with" became "Committed to", "Why she left" became "Why she entered", "Left for money, 2027 portal" became "Entered the portal for NIL, 2027", "left for the portal" became "entered the portal", and "Stayed, not drafted" became "Returned to school".
* The portal step: the From and Left for columns became "Previous school" and "Reason", the "Left for money" filter became "Entered for NIL", the link reads "See who entered the portal for NIL", and signing a player confirms "Name committed to Team".
