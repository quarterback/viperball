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
