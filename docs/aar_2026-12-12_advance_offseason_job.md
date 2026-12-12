# Advance to offseason as a background job

## What happened

Ron's season ended and "Advance to offseason" on the dynasty page either hung or showed "405, That didn't work, Method Not Allowed" on his phone.

## Why

The button posted to `/stats/do`, which held the web request open while the API ran the whole offseason: every program's graduations, coaching carousel, front office, transfer portal, and the next high school season. The high school season plays every title round on the full game engine (about 101 games, about 33 seconds on a dev machine and longer on the server), then builds the recruiting pipeline.

Phones drop a request held open that long. Safari then asked for the same address again as a GET, and `/stats/do` takes only POST, so the page showed 405. "Finalize offseason" had the same shape.

Sims already avoided this with background jobs (`api/sim_jobs.py`), added after the same problem with the sim buttons.

## What changed

* `api/sim_jobs.py` has two more jobs: `advance` (Moving to the offseason) and `finalize` (Finalizing the offseason). They run the same API functions in the job thread, and save when they end.
* The dynasty page's two buttons now post to `/stats/dynasty/{id}/step`, which starts the job and comes straight back.
* While a dynasty job runs, the dynasty page shows a short status page that says it can take a few minutes and that it is fine to leave or lock the phone. It checks the job every 3 seconds and opens the offseason when the job ends. An error from the job shows on the dynasty page.
* A GET on `/stats/do` now goes back to the page it came from on this site (or `/stats/`) instead of showing 405. A GET on `/stats/dynasty/{id}/step` goes to the dynasty page.

## Checks

* `tests/test_dynasty_step_jobs.py`: the step returns before the slow work ends, the page shows the status while it runs, the job calls the right API function once, and the GET fallbacks redirect.
* Smoke: `tests/test_biscuit.py`, `tests/test_nicegui_frozen.py`, `tests/test_root_opens_stats.py`, plus the new tests.
* A 16 program dynasty run end to end on a dev machine, with a profile of the advance (the profiler slows it, so these are high): the advance took 191 seconds. Of that, 172 seconds was the high school feeder: 136 seconds for the full engine title games and about 28 seconds turning the new class into recruits. The high school league is the same size whatever the number of programs, so a full league pays at least this much, plus the college side for 344 programs.

## High school title games on the quick model

Ron chose to run the live high school season on the quick model too, title games included, as the season before a dynasty already did. `_isolated_sim` in `engine/college_feeder.py` now passes an empty set of engine rounds. High school results change from here on: title games are decided by the fitted model, not by full games, so they keep no play by play.

A whole high school season now takes 2.6 seconds on a dev machine. The title games alone took 136 seconds in the profiled advance before. The README's engine paragraph says high school games, title games included, use the quick model.

Checks: `tests/test_college_feeder_identity.py`, `tests/test_high_school_pages.py`, `tests/test_dynasty_step_jobs.py` (11 passed), plus smoke.
