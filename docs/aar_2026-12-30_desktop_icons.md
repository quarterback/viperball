# AAR: an icon for the desktop game

Date: 2026-12-30

## What was asked

The downloaded game showed the generic program icon on Windows and Mac. Ron
asked for the game to carry its own icon.

## What changed

- `desktop/icon-source.png` is a 1024 pixel square of the mark the stats site
  already uses as its own icon: the orange pixel V on the dark ground. It was
  drawn by `stats_site.pwa.render_png`, so the app and the site show the same
  mark.
- `desktop/make_icons.py` turns that picture into `desktop/icon.ico` for
  Windows and `desktop/icon.icns` for Mac. It needs Pillow and nothing else.
  Run it again only if the source picture changes.
- `desktop/viperball.spec` now gives the build the icon for the system it is
  building on. Windows gets the `.ico` on `Viperball.exe`. Mac gets the
  `.icns` on `Viperball.app`.

No game code changed. Nothing under `nicegui_app/` or `ui/` changed. The site
already serves its own favicon, so a player who opens the game in a browser
sees the same mark in the tab.

## What was checked

- Both icon files open again in Pillow and hold every size a system asks for:
  16 to 256 pixels for Windows, 16 to 1024 for Mac.
- The mark was looked at by eye at 256, 48, 32 and 16 pixels. The V stays
  readable at 16.
- The build recipe still parses.

## What was not checked

- Nobody has looked at the icon on a real Windows or Mac desktop. The build
  for each system runs after merge and is checked there by reading the icon
  back out of the finished zip.

## For later

To change the icon, replace `desktop/icon-source.png` with a new 1024 pixel
square and run `python3 desktop/make_icons.py`.

## Later

The orange V was replaced by a football the next day. See
`aar_2026-12-31_menu_art_and_football_mark.md`.
