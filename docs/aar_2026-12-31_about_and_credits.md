# AAR: the About panel, the version and one credits file

Date: 2026-12-31

## What Ron asked

The desktop About showed version 0.0.0, and neither it nor the credits page
named him. He asked for both to be fixed and offered to supply the wording.

## What changed

- `about.json` at the top of the repo is now the one place credits live. It
  holds the game's name, a company line, a copyright line and the credit
  blocks.
- The Credits page (`/stats/credits`) reads that file.
- `desktop/about.py` turns the same file into what the Mac About panel shows
  (`Credits.rtf`) and what Windows shows under Properties, Details.
- The version is the date the copy was built plus the build number, for
  example 2026.12.31 (build 57). Nobody has to bump a number. The Credits
  page shows it in a built copy.
- The build check now fails if a built copy cannot show its version.

## Ron's credit and the colophon

Ron gave the credit, "A Game by Ron Bronson", and asked for the colophon on a
better looking Credits page.

- `about.json` now leads with his credit and holds sections of rows, each a
  thing and who made it: art, typefaces, built with.
- The Credits page is a credits screen in the manner of an old pixel game: a
  dark panel, the pixel typeface, coloured headings and dotted rows.
- Only things found in the repo are listed. The flags row names OpenMoji and
  its licence, which asks for credit.
- At first no AI tool was credited, as the standing rule said. Ron then
  changed the rule: the art tools are a big part of the game's character, so
  PixelLab is credited for the pixel art and Midjourney for the pictures.
  `CLAUDE.md` now says so. Coding tools and agents are still not credited.

## Not done

Nobody has looked at the About panel on a real Mac or the details tab on
Windows. The files they read are produced and checked by the build.

## A key was in the code

While reading the repo for the credits, a PixelLab API key turned up written
into `generate_referees.py` and `generate_female_coaches.py`. The repo is
public, so anyone could read it and spend the credits. Ron said to remove it,
and that PixelLab is no longer in use.

- Both scripts now read the key from the environment and stop with a plain
  message if it is not set.
- `tests/test_no_keys_in_code.py` fails if a key is written into a Python
  file again.

The key is still in the repo's history, which this change cannot reach. Only
revoking it in the PixelLab account makes it useless.

