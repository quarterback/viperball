# After action record: the weekly archive save and the betting lag

Date: December 11, 2026

## What was asked

Ron said every week's sim wrote an archive save of the league, and that betting later in the season lagged badly. Deleting the archive helped a little, but play was still slow.

## What was found

A season you can play was saved twice after every sim. One was the live save, the real save the game reopens from. The other was a full archive copy of the league: every roster, every game, the polls and the standings. The Saves page hides that copy while a live save exists, and nothing reads it, but it was rebuilt and rewritten after every sim.

Measured on the full 344 team league, simming 11 weeks:

| Week | Archive copy | Live save | Biscuit page |
| --- | --- | --- | --- |
| 1 | 25.8 MB | 4.6 MB | 0.42 s |
| 6 | 31.3 MB | 9.0 MB | 0.57 s |
| 11 | 36.7 MB | 13.2 MB | 0.52 s |

The copy took up to 2.2 seconds to build and 0.5 seconds to write each week, and grew every week.

At week 11, with the season already in memory: a bet and the page after it took 0.54 s, Markets 1.83 s, Fantasy 1.64 s, Pick 'em 0.64 s and Activity 0.53 s.

The large pauses come from two other places:

* A week of the full league takes 85 to 95 seconds of work on the server's one worker. A click made while a sim runs waits for it.
* After a restart or a deploy, the first Markets view that has to rerun the market model reads every game's box score from the database. It took 8.6 s at week 11. Later views are fast again.

Deleting the archive from the Saves page, for a season with no live save, also deletes that season's box scores. Pages got lighter because the data was gone.

## What was changed

* A season with a live save no longer writes the archive copy after each sim, and the next sim deletes any copy left from before. Seasons without a live save still get one.
* `tests/test_custom_playbooks.py` now checks the playbooks in the live save, and that no archive copy is written.

## Not changed yet

* Keeping the season's player stat totals with the save, so the market model does not read every box score after a restart.
* Running sims so they do not hold up page requests.

## Checks

* `tests/test_custom_playbooks.py`.
* Smoke: `tests/test_biscuit.py`, `tests/test_nicegui_frozen.py`, `tests/test_root_opens_stats.py`.
