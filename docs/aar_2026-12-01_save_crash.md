# The crash after creating a dynasty

1 December 2026. On viperball.xyz, creating a college dynasty showed a bare "Internal Server Error" page at `/stats/dynasty/new`, and starting its season did the same at `/stats/do`, every time. Each step had worked: the dynasty could be reached from the index.

## Cause

* The stats pages call the game API inside the same process (`router._api_call`, through `httpx.ASGITransport`). An error inside the API was raised straight through into the page, which then had no handler for it and returned the server's plain error text.
* The error that kept happening was the dynasty save. Every dynasty save (`db.save_dynasty`, about 31 MB for a fresh 205 program league) copied the previous one into the `save_history` table first, and nothing trimmed that table on its own. Three saves of one dynasty grew a test database from 33 MB to 117 MB. On the live server's disk that runs out within a few seasons, and from then on every write fails.
* The live save (`live_saves.save`) catches its own errors, so it failed quietly, which is why the dynasty list said "No saved dynasties yet".

## Fix

* Dynasty saves keep no history (`db._NO_HISTORY_TYPES`). The live save already holds the whole session.
* At every start, `db.clear_heavy_history` deletes the old dynasty copies from history and runs VACUUM to give the disk space back. In the test database this took it from 117 MB to 31 MB.
* `db.save_dynasty` logs a failure instead of raising, so a failed copy never stops the game.
* `_api_call` turns an error inside the API into a 500 response the page can report (`raise_app_exceptions=False`).
* Every page action saves in the background after sending the player on (`router._save_in_background`): creating a dynasty, every `/stats/do` button, skipping the portal and the play by play switch.
* Any unexpected error on a stats page is logged with its full trace and shows the site's own error page with a way back.

## Checked

With saving forced to fail, creating a 1989 dynasty at Princeton and starting its season both go straight to the next page, and the failure is logged. Three new dynasty saves add no history rows. The root, accessibility and save tests pass. The live server's logs were not available, so the full disk is the cause the evidence points to, not one read from the server.
