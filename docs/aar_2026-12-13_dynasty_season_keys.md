# AAR: a dynasty save in its next season (Dec 13)

## What was asked

Ron started the 1993 season in his Market dynasty and wanted a fantasy lineup in this week's Main Slate. Entering failed with no reason given.

## What was wrong

A dynasty keeps one save id from season to season. Three weekly records were kept by save id and week number only:

* **Contest entries.** "One entry per contest per week" found the 1991 week 1 Main Slate entry and refused the 1993 one.
* **Credit billing cycles.** Weeks 1 to 15 of 1991 were already counted, so no 1993 regular season week would close a cycle.
* **Toast rate steps.** The same: the rates would not have stepped in 1993.

## Fix

Contest entries now check the season name too. Rate steps and billing cycles are kept by save and season (`season_key` in `engine/dq_service.py`). A test covers entering week 1 again in a later season.

## Note

A save that is partway through a season when this lands keeps its old records under the plain save id, so its finished weeks would count again under the new key on the next settle. The only live save was at week 1 of 1993 with nothing finished, so nothing counts twice.

## Also looked at

Biscuit spun in Brave but loaded in Safari, and the server answered in half a second throughout. The site's service worker only handles /stats/ pages and the stuck tab was the home page, so it points at Brave holding a dead connection from the deploy restart, not the site.
