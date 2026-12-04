# After action record: Dynasty save durability

December 3, 2026

## Findings

The playable save rejected sessions without a current season, which excluded dynasty creation and the offseason. The Dynasty index opened the older JSON dynasty backup rather than the complete playable session, resetting the session to setup. Server save failures were logged without telling the player. The playable payload and its listing metadata were written in separate transactions.

## Changes

Save and export a dynasty in all phases. Open playable checkpoints directly from the Dynasty index and label older dynasty only snapshots as backups. Commit the playable payload and metadata together. Wait for the save result before redirecting after changes made through the stats site, show a warning on failure, offer a retry and backup download, and retain sessions with known write failures in memory. Pause long simulations when a weekly checkpoint fails rather than accumulate unsaved results. Keep setup and offseason saves out of the season only statistics links.

Regression tests cover setup and offseason reload, download and import, rollback when metadata writes fail, and selection of the newer playable checkpoint over a dynasty only backup. The tests are included in interface CI. The full repository could not be checked out in this environment because GitHub DNS resolution is unavailable; tests have not been run here.

## Production follow up

The actual Fly volume and database were not inspected. The existing configuration requests a 1 GB initial volume, and prior records document disk pressure. Verify free disk space and the persistent volume mount before deployment. Preserve any accessible in-memory game with an existing download option before restarting. The patch does not reconstruct data that was never written or replace a missing signing key. No game rules, save deletions, or volume resizing are included.
