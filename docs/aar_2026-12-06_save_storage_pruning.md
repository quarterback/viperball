# After action record: dynasty saves stop growing

Date: 2026-12-06

## What was asked

Dynasty saves kept failing with the message that the server's save storage was full. Ron said box scores don't need to persist after the season they were played in, that he never goes back to old game detail, and that the only high school data worth keeping is the recruiting classes and rankings. He also reported that Recruiting on the high school pages sent him back to the dynasty opening screen.

## What was filling the disk

A 16 school dynasty was played and measured season by season.

- Every game's box score is saved as its own row, about 375 KB each. A 16 school season wrote about 31 MB of them, and none were ever deleted. For the full league that is about 750 MB a season, most of the 1 GB volume.
- Each finished season was kept in the dynasty save with every game's full result, about 3.2 MB per season after compression.
- Every graduating pool was kept forever.
- The high school league stays the same size from year to year, about 3.4 MB for 16 schools, so it is not what grows.

## Changes

- `engine/live_saves.py` prunes on every save and every load. Box score rows are kept only for the season being played; a dynasty between seasons keeps none. Finished seasons keep each game's final score, team stats, postseason and rivalry flags, weather, styles, special teams schemes and Delta yards. That is everything the standings, schedules, records and history pages read. Past recruiting years drop the signing day log, walk on details and phase summary and keep every recruit and the class rankings.
- `engine/db.py` gains `keep_only_box_scores`, which deletes a session's other box score rows and then checkpoints the write ahead log so the space is reusable. Graduating pools keep the two newest years. The college to pro bridge record (`cvl_wvl_bridge`) keeps no history copies.
- The Saves page counts free space plus space the database can reuse, and shows it as room for new saves. The low space warning uses the same number.
- The high school tabs had two links into the retired recruiting pages, which redirect to the dynasty opening screen. Both now go to Recruiting classes (`/stats/nil/{sid}/recruits`), which lists each year's class with stars, ranks and class rankings. Player names on the high school pages no longer link to the retired recruit page.

## Results

On the 16 school probe:

- Box score rows at the offseason went from about 31 MB per season played to none.
- Live save growth went from about 4 MB to about 0.6 MB per season.
- Two finished seasons went from 6.3 MB to 0.88 MB in the save.
- Every dynasty page that reads past seasons still renders.

## How a full server recovers

Sessions are loaded when first opened, and loading prunes before anything is written. After this deploys, opening a dynasty frees its old box scores and slims its past seasons, so the next save, or Retry save, has room.

## Not done

Ron said dropping the high school league and generating recruits straight into the college sim would be ideal. The high school league is a fixed size, so removing it would not slow growth, and it is a large engine change: recruits are built from high school players, their stats and their development. It is left as is.

## Checks

- `tests/test_storage_pruning.py` has 4 tests: box score pruning, slimming past seasons, the two year graduate pool limit, and the high school links.
- The related save and dynasty tests show only failures that also happen on main.
