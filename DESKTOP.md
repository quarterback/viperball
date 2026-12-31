# Viperball on your own computer

Viperball can be played as a downloadable game on Windows and Mac. It is the
same game as the website. It runs entirely on your computer, works offline,
and keeps your saves in your own user folder, so updating the game never
touches your leagues and dynasties.

## Giving it to players

Every update to main rebuilds the game and refreshes the public release, so
there is one permanent link to share and it always has the newest version:

    https://github.com/quarterback/viperball/releases/tag/desktop-latest

It holds two zips, downloadable by anyone, no account needed:

- `Viperball-windows.zip` for Windows
- `Viperball-mac-apple-silicon.zip` for Macs with Apple chips (2021 and later)

Each zip is self contained and made for someone seeing the game for the
first time: it carries a `READ ME FIRST.txt` (the player instructions,
including the one time unsigned app warnings on each system), needs no
install, no account and no internet, and starts every new player with a
fresh game. Pushing a tag like `desktop-v2` also publishes a frozen,
numbered release, and the workflow can still be run by hand from the
Actions tab.

A new player double clicks `Viperball.exe` (Windows) or opens
`Viperball.app` (Mac, right click and Open the first time) and the game
opens in its own window.

The game carries its own icon, the same orange football the site uses. The icon
files live in `desktop/` and are rebuilt with `python3 desktop/make_icons.py`
if the source picture ever changes.

## Where a player's saves live

- Windows: `%APPDATA%\Viperball`
- Mac: `~/Library/Application Support/Viperball`

The folder holds `viperball.db` (every save, dynasty and archive) and
`viperball.log` (useful when something goes wrong). It belongs to the
player's user account, so a new version of the game picks up their old
saves, and backing up the folder backs up everything.

## For developers

The launcher is `desktop/launcher.py` and runs from a checkout too:

    pip install -r requirements.txt
    python desktop/launcher.py

It starts the normal FastAPI app on 127.0.0.1 on a free port and opens a
native window (pywebview) when available, or your default browser otherwise.
Useful flags: `--no-window` (serve only, prints the URL), `--browser`,
`--port N`, `--data-dir D`.

Build a bundle locally with:

    pip install -r desktop/requirements-desktop.txt
    pyinstaller desktop/viperball.spec --noconfirm

The result lands in `dist/Viperball` (and `dist/Viperball.app` on Mac).
