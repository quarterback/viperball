# AFTER ACTION REPORT: Desktop builds for Windows and Mac

**Date:** December 30, 2026
**Scope:** New `desktop/` folder, one workflow, one doc. No game code changed.

## 1. What this adds

Viperball can now be packaged as a downloadable game that anyone can play on
Windows or on a Mac with an Apple chip. It is the same FastAPI app the
website runs, served on 127.0.0.1 and opened in a native window. There is no
install step, no account and no internet requirement. It is made for a first
time player: each zip carries a READ ME FIRST.txt with the one time unsigned
app warnings explained, and a fresh computer starts a fresh game.

Pieces:

- `desktop/launcher.py` is the entry point. It sets `VIPERBALL_DB_PATH` and
  `NICEGUI_STORAGE_PATH` to a per user app data folder before importing
  `main`, picks a free port, serves on 127.0.0.1 in a background thread, and
  opens a pywebview window. Without pywebview it falls back to the default
  browser. Flags: `--no-window`, `--browser`, `--port`, `--data-dir`.
- `desktop/viperball.spec` is the PyInstaller build. It bundles `data/`, the
  stats site templates and static files, every submodule of the game's own
  packages (the code uses `__import__` in places), and the NiceGUI and
  plotly package assets.
- `.github/workflows/desktop.yml` builds both zips on demand from the
  Actions tab, smoke tests each build by serving it and fetching a page, and
  publishes a release when a `desktop-v*` tag is pushed.
- `DESKTOP.md` explains distribution; `desktop/README-player.txt` ships
  inside each zip for the player.

## 2. Why no game code changed

Three properties the app already had carried the whole feature. The database
honors `VIPERBALL_DB_PATH`, so saves could be moved to the player's own
folder from the outside. Templates, static files and team data resolve off
`__file__` or the working directory, and `main.py` chdirs to its own folder,
which in a frozen bundle is the bundle folder. And the server is a single
uvicorn worker, which fits one player on one machine exactly.

Two startup behaviors were checked and are safe for a desktop player:
`clear_saved_games_once` is a one time server cleanup behind a marker row,
so on a fresh desktop database it deletes nothing and never runs again, and
the hub restore in `api/main.py` is a no op without `RESTORE_DB_URL`.

## 3. Validation

Verified on Linux in this session, from source and from the frozen bundle,
each starting with an empty save folder:

- The root redirects to `/stats/`, and `/stats/`, saves, college, dynasty,
  game sim and charts all return 200.
- A real game simmed through the frozen build (Air Force 23, Akron 22) and
  its full game page rendered.
- The database, NiceGUI storage and log all landed in the per user folder.

Not verified here: the Windows and Mac builds themselves (this session is a
Linux container) and the pywebview window (no display). The workflow's smoke
test covers each platform's build the same way the Linux check did. The
window should be confirmed by a person on each system once the first builds
come out of the Actions tab.

## 4. Addendum, same day: builds on every update and a public link

The first run built both zips green on the real runners, Windows and Mac,
smoke tests included. Two changes followed, both at the owner's request:

- The workflow now runs on every push to main, not only on changes to the
  desktop files, so updating the game is what makes a new build.
- A `publish` job keeps a rolling public release, `desktop-latest`, holding
  the newest two zips with permanent download links that need no GitHub
  account. A `desktop-v*` tag still publishes a frozen numbered release.
  The release work moved out of the matrix jobs into the one publish job so
  both zips land on the release together.

A note for later agents on why the triggers look the way they do: a cloud
session cannot dispatch a workflow, push a tag or create a release (the
session proxy refuses all three), but it can merge a pull request, and a
merge is a push to main. The push trigger is therefore also the only way an
agent here can produce builds.

## 5. Known limits and later options

- Builds are unsigned, so each system warns once. The readme walks a player
  through it. Signing (an Apple developer account and a Windows certificate)
  can be added later without changing anything here.
- The Mac build is Apple silicon only. An Intel build is one more matrix row
  if a runner for it is available.
- The bundle is about 360 MB unzipped, mostly pandas, plotly and NiceGUI.
- Updates are manual: a player downloads a new zip. Saves live outside the
  app folder, so replacing the app keeps every save.

## 6. Later step, same session: the app icon

The downloaded game now carries its own icon, the same orange V the stats
site uses. The record for that step is `aar_2026-12-30_desktop_icons.md`.
