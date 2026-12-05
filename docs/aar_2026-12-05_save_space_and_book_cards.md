# After action record: dynasty save space and playbook cards

Date: 2026-12-05

## What the owner reported

1. Dynasties stopped working. A new dynasty opened on its hub with "Your latest progress could not be saved" and would not go further.
2. The playbook menus showed no details or personnel graphic, so a player could not tell what a book does.

## What was found

The save code works: a new dynasty saved without error here, before and after its first season starts. A brand new 344 program dynasty, though, took about 52 MB before a single game: about 14 MB of live save and about 38 MB of plain JSON dynasty copy (the backup the dynasty list can open). The copy is mostly the high school recruiting pipeline. Game results then add more as the season plays. The server keeps saves on a 1 GB volume.

Deleting a playable dynasty on the Saves page removed its live save, box scores and archive, but left its dynasty copy behind. Every deleted dynasty kept its tens of MB. The most likely cause of the failed saves is a full volume. A full SQLite disk fails every write, even the few KB of a new dynasty's first save. The server itself could not be reached from here to confirm. This is the same failure the history cleanup fixed earlier (see the note on `_NO_HISTORY_TYPES` in `engine/db.py`).

## What changed

**Smaller copies.** `save_dynasty` now stores the copy gzip compressed, with the dynasty name, year, seasons played and coach beside it so the dynasty list never opens the compressed part. A fresh dynasty's copy went from about 38 MB to about 12 MB, and the dynasty from about 52 MB to about 26 MB. `load_dynasty` reads both forms.

**Old copies compressed at start.** `compress_dynasty_copies()` runs in the background at startup after the history cleanup, rewriting any plain copy in the compressed form one at a time, then vacuums.

**Copies go with their save.** Deleting a playable dynasty on the Saves page deletes its dynasty copy and that copy's notes. The Saves page no longer lists a playable dynasty's copy as a second save.

**Seeing the space.** `/api/health` now reports `save_storage`: the database size and the free and total space on its disk. The Saves page shows used, total and free space at the top, warns when free space falls under 150 MB or a tenth of the disk, gives every save a Size (its own row plus its game results and copies), and can list the biggest first.

**A plain message for a full disk.** When a save fails because the disk is full, the banner says the server's save storage is full and to delete saves on the Saves page, then press Retry save. Other failures keep the old message.

**Playbook cards.** Each playbook menu, on the new season page and the dynasty hub's season start, now has a card under it. It shows the field drawing in the formation the book's packages lean on (offense) or its base school's alignment (defense), the book name and base school with its football name, the roster the book asks for (strong kicker, team speed and so on, each with its plain rule on hover), and each package with its summary, formations, play types and when it is called, lead package first. With no book picked, the card shows the base book of the style picked above. The school groups in the menus now carry the football name too, as in "Ironclad (Power I)". The data comes from the package catalog through `playbook_cards()` in `stats_site/style_scouting.py`.

## Checks

`tests/test_save_space_and_book_cards.py` checks the compressed copy and that it still opens and lists, that an older plain copy is compressed and opens, that the Saves page shows storage and sizes and lists the dynasty once, that deleting the dynasty removes its copy, that the health check reports storage, the full disk message, and that every ready made book has a card and the page loads them, and that the one time clear removes saved games, keeps playbooks and runs only once. The custom playbook, live save, lazy box score, style name, school grid, realignment, accessibility, unslop, frozen NiceGUI and root redirect tests pass. Checked in a browser on the dynasty hub, the season page on a phone, and the Saves page. The full suite was not run.

## One time clear of old saves

The owner said no game on the server is in use and nothing saved there needs to be kept. `clear_saved_games_once()` runs in the background at the first start after this deploys. It deletes every saved game and everything stored with one: live saves and their summaries, dynasty copies, game results, season and league archives, pro and women's league and career saves, hall of fame, save notes, and all save history. Then it vacuums to give the space back. Saved playbooks stay, since they are the player's own library rather than old games. A marker row stops it from ever running again, so games started after the deploy are safe. It does not run under the test suite.

## For the owner

After this deploys the server starts empty of saves. Open `/api/health` on the live site to see `save_storage.free_mb`; it should be close to the whole volume.

## Follow up: the clear could not run on a full disk

After the deploy, `/api/health` showed `db_mb` 1004.1, `free_mb` 0.0 and `total_mb` 1021.0. The volume was completely full, and the one time row clear could not run: SQLite in WAL mode writes to the log before it deletes anything, so a delete fails when there are zero bytes free. The marker row could not be written either.

`reset_saves_file_once()` in `engine/db.py` now runs when the database module loads, before anything opens the file, on the Fly server only and never under the tests. It reads the saved playbooks with a read only connection, deletes the database file and its WAL, shared memory and journal files, starts a fresh database, writes the playbooks back, and leaves a marker file (`.saves_reset_2026_12_05`) next to the database so it never runs again. A fresh file exists before the hub restore thread starts, so the restore (which only runs when the file is missing) does not pull the old saves back. A test checks that it does nothing off the server, keeps playbooks, empties everything else and runs once.
