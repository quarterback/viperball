# Viperball on your own computer

Viperball can be played as a downloadable game on Windows and Mac. It is the
same game as the website. It runs entirely on your computer, works offline,
and keeps your saves in your own user folder, so updating the game never
touches your leagues and dynasties.

## Giving it to players

The "Desktop builds" workflow on the Actions tab makes two zips (pushing a
tag like `desktop-v1` also puts them on a GitHub release):

- `Viperball-windows.zip` for Windows
- `Viperball-mac-apple-silicon.zip` for Macs with Apple chips (2021 and later)

Each zip is self contained and made for someone seeing the game for the
first time: it carries a `READ ME FIRST.txt` (the player instructions,
including the one time unsigned app warnings on each system), needs no
install, no account and no internet, and starts every new player with a
fresh game. Send the zip any way you like. If the repository is public,
anyone can also download it straight from the release page.

A new player double clicks `Viperball.exe` (Windows) or opens
`Viperball.app` (Mac, right click and Open the first time) and the game
opens in its own window.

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
