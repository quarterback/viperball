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

## Not done

Ron's own credit is not in yet. There was no wording for it anywhere in the
repo and it is his to write. It goes in `about.json`.

Nobody has looked at the About panel on a real Mac or the details tab on
Windows. The files they read are produced and checked by the build.
