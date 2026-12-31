# AAR: stadium pictures behind the main menu, and a football for the logo

Date: 2026-12-31

## What was asked

Ron sent ten stadium pictures and a football icon, after the baseball game
got a start screen built around art and its own logo. He sent no words with
them. This run reads them the same way: the pictures go behind the main menu
and the football becomes the game's mark.

Viperball already had a title screen, a main menu with Continue and Load a
save, and a Saves page with rename, copy and delete. None of that was
rebuilt.

## What changed

- The main menu on the home page shows one of the pictures at random,
  full strength, in place of the blocky stadium image. The pictures live in
  `stats_site/static/photos/`. The shade over the picture is lighter in the
  middle so the field shows.
- The football sits above the wordmark on the main menu and beside it in the
  top bar. The file is `stats_site/static/pwa/mark.svg`.
- The app icons are the football in orange on the dark tile. They are real
  files now, `stats_site/static/pwa/icon-32.png`, `icon-180.png`,
  `icon-192.png` and `icon-512.png`. `stats_site/pwa.py` serves the file and
  falls back to the drawn V only if a file is missing. The browser tab icon
  comes from the same 32 pixel file.
- The desktop app icons, `desktop/icon.ico` and `desktop/icon.icns`, were
  rebuilt from the football with `desktop/make_icons.py`.
- The page footer credits the artist: Football by Three Six Five, from the
  Noun Project. The credit is in the footer and not on the logo.

- Page headers show the photos. Team, season and nation pages used a pool of
  pixel banners, and some of those had unreadable lettering in them. The
  header now comes from `_photo_url_for` in `stats_site/router.py`, which
  gives a team the same photo every time. Any picture file added to
  `stats_site/static/photos/` joins the pool with no code change. The pixel
  banners stay on disk and are used only if the photos folder is empty.
- Waiting shows the photos too. Ron asked for the pictures to be used while
  the game sims, so more of them get seen. The wait screen
  (`_wait_overlay.html`) is now a full window picture with the message over
  it, changes picture every six seconds, is included once by `base.html`, and
  also shows for any simulate button (a form sent to an address ending in
  `/advance` or `/step`). The offseason waiting page
  (`dynasty/working.html`) has a picture behind its card that changes when
  the progress line changes. The shared piece is `_sim_art.html`.

Nothing under `nicegui_app/` or `ui/` changed. No game code changed.

## What was left alone

- The title screen keeps its 3D stadium and the pixel wordmark.
- The share picture, `social.png`, still shows the old title screen.
- One picture Ron sent shows a real college team's letter and name on the
  field and stands. It was left out so the game does not carry another
  team's marks.

## What was checked

- The home page was opened in a real browser at 1440 by 900 several times.
  Each picture loaded, the wordmark and Continue stayed readable over it, and
  the menu rows kept their contrast.
- `tests/test_stats_pwa.py`, `tests/test_nicegui_frozen.py` and
  `tests/test_root_opens_stats.py` pass. The icon test reads each icon file
  and checks its size.
- The football was looked at by eye at 256, 48, 32 and 16 pixels. It stays
  readable at 16.

## What was not checked

- Nobody has looked at the new icon on a real Windows or Mac desktop. The
  builds run after merge and the icon is read back out of the finished zip.
- The four pictures added last were not each viewed behind the menu.
- The new wait screen and the offseason waiting page were not seen in a
  browser. A college season sim hands off to a background job at once, so
  the wait screen only flashes there, and the offseason page needs a dynasty
  at the end of a season to reach. Both were read through and the pages that
  include them load without script errors.
- The photo headers were viewed on one season page and one team page.

## Later the same day

Ron sent twenty more football pictures. They went into
`stats_site/static/photos/` and nothing else changed, because every picture
list reads that folder. The pool is thirty pictures. One of them shows a
real soft drink logo on a sideline board, small but readable; it was kept
and Ron was told.

## Correction: the pixel banners stay

Replacing the pixel banners in page headers was wrong. Ron wants them kept:
the photos are more pictures for the same pool, so there is more variety, and
they are not a replacement. `_banner_url_for` now draws from one pool, the
pixel banners and the photos together. A school's own banner still wins when
one has been made. With 250 banners and 30 photos, about one header in nine
is a photo, and that share grows as photos are added. The main menu and the
wait screens still show photos only.

## Garbled banners removed

Ron asked for the pixel banners with garbled lettering to go. All 250 were
laid out on numbered sheets and looked at. Five designs carry readable
gibberish on a sign, scoreboard or ribbon board, and each exists in several
recoloured or mirrored copies, 26 files in all:

- The stadium with a lettered sign and scoreboard: 000, 002, 056, 100, 102,
  156, 200, 202.
- The scoreboard reading two made up words: 006, 012, 106, 112, 206, 212.
- The purple floodlit stadium with a lettered sign: 010, 020, 110, 120, 210,
  220.
- The stand with four lettered boards: 018, 118, 218.
- The red stand with lettered ribbon boards: 037, 137, 237.

Those files were deleted. Kept: the banner whose screen says LIVE, which is
a real word, and the locker room, whose nameplates are too small to read.
The numbering now has gaps, so `_banner_url_for` and the sprites page take
the pool from the list of files, never from a count. The banner maker in
`engine/banner_generator.py` was not changed; if it is run to fill missing
numbers it may draw lettering again.

## Forty one more pictures

Ron sent pictures in batches and asked for them to be held until he said go.
On go, 41 went into `stats_site/static/photos/`, with no code change.
The pool is 71 pictures beside 224 pixel banners, so about
one header in four is now one of Ron's pictures. The new ones include rain,
snow, old time and 1950s crowds, and five drawn or cut paper pictures. Two
show a readable word on a sign or end zone; Ron had said real lettering in
the pictures does not matter to him, so they are in.


## Credits get their own page

Ron asked for credits to have their own place in each game, not a line on
every page. The credit moved from the footer sentence to `/stats/credits`,
reached from Credits on the main menu and a Credits link in the footer.

## Website deploy switched off

Ron took the website offline, so the deploy job no longer runs on every
update. It can still be started by hand. The desktop builds are unchanged.


## National quality wins and team records

The national poll, rankings and playoff projections now count qualifying
victories. The weighted points stay in the Power Index. Playable saves
recount old polls when opened. Team Stats includes ties in the record.
See the [quality wins AAR](aar_2026-12-31_quality_wins.md) for the timing
rule, save behavior and regression tests.
