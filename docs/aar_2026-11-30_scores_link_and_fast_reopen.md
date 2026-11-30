# AAR: Scores link and faster reopening of a saved season

November 30, 2026

## What was asked

Ron: the 1989 season page took a long time to load from the week page, and it seemed to be
"caching all the data" first. A sports site would also offer "Scores", not only "Schedule".

## What was found

* With the season already in memory, every college page rendered quickly on the server: the
  season page in about 0.03s and the week pages in about 0.03s with a full season played.
  The offline cache (the service worker) only keeps the offline page and two icons, and
  viewing a page writes no save.
* The slow step was reopening a season from its live save, which happens after a server
  restart, after four idle hours, or when the session was dropped to stay under the session
  cap. `live_saves.load` read every game's full result out of the database before the first
  page could render. For one full season (1,224 games, 277 MB of box score JSON) that took
  4.0s locally, 3.2s of it parsing JSON, and left about 1 GB in memory. A slower server
  takes longer.

## What changed

* `engine/season.py`: a reopened save now gives each game a `StoredBoxScore` marker in place
  of its result. `Game.full_result` reads that game's result from the database the first time
  something asks for it and keeps it. `Game.has_full_result()` answers whether a result
  exists without reading it.
* `engine/live_saves.py`: reopening no longer reads results. Saving again writes unread
  results back as markers without reading them. A downloadable save file still reads every
  result first, since it has to stand alone.
* `api/main.py`: the schedule's "has a box score" flag uses `has_full_result()`, so the
  schedule page reads none.
* `stats_site/router.py`: a new `/stats/college/{session}/scores` address opens the latest
  week with a final, or the schedule before any game is played. A "Scores" link sits before
  "Schedule" on the season page, the college index, standings and analytics.

## Checks

On the full test season:

| Step | Before | After |
|---|---:|---:|
| Reopen the save | 4.0s | 0.68s |
| Box scores read by the season page after reopening | 1,224 | 1 |
| Box scores read by the schedule page | 1,224 | 0 |
| Box scores read by a week page | 1,224 | about 85 |

Every marker sits on its game; none ended up anywhere else in the session. New test
`tests/test_lazy_box_scores.py` covers reopening, reading once, saving again without reading,
and the save file. The full suite was run file by file: 525 tests in 73 files pass and 1 fails,
`test_offensive_concepts.py::test_paired_drive_changes_calls_against_observed_fronts`. It
fails the same way on main without this change.

## Open

* Pages that need every game still read every result the first time: Players (4.5s on the
  test season). Ratings (4.9s), Bracketology (7.3s) and Awards (1.8s) are slow without reading
  any box score; that is their own computation and was not changed.
* The week page still reads the box scores of every game that week, about 85.
