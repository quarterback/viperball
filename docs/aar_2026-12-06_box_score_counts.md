# After action record: box score counts

Date: 2026-12-06

## What was asked

Ron pointed out that the game box score spelled out its counts ("snap kicked 1 (0 good), place kicked 2 (1 good), punted 3"; "6/15 (40%)"). No box score writes them that way. He compared it with an NFL team stats box, which prints 3rd down efficiency as 7-11, Red Zone (Made-Att) as 4-6, Comp/Att as 25/34 and Penalties as 8-47.

## What box scores do

- An NFL team stats box prints efficiency and red zone counts as made-att with a hyphen, with no percentage.
- ESPN's and the NCAA's season tables split third and fourth down into made, attempts and percentage columns. So the percentage belongs on season pages, and the hyphenated count belongs in a single game's box.

## Changes

- `_series_box.html`, the series rows on every game page:
  - Series efficiency 6-15.
  - 6th down efficiency (went for it, made-att).
  - 6th down snap kicks, 6th down field goals and 6th down punts, each on its own row.
- College, pro, WVL and international game pages:
  - Snap kicks (Made-Att) and Field goals (Made-Att) print as 1-3.
  - 4th and 5th down efficiency print as 2-3, with no percentage. 6th down comes from the series rows on games that have them, so it isn't shown twice.
  - Penalty kill drives (Scored-Att) replaces "Kill rate, delta scores of drives".
  - Comp/Att keeps the slash, as box scores print it.
- The college team page prints penalty kill drives as Scored-Att.
- README: the Series paragraph states the convention.
- `tests/test_series_stats.py` checks that a game page shows series efficiency as made-att and none of the spelled out forms.

## Earlier record

The 2026-11-29 design canvas record moved these labels to spelled out sentence case ("Snap kicks, made of tried"). That was wrong for box score counts, and this record replaces it for them.
