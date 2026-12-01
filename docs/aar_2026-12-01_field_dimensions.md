# AAR: field dimensions for 13 a side

**Date:** December 1, 2026
**Scope:** rules decision written into `docs/spec_2026-12-01_thirteen_a_side.md`. No engine or interface change.

## What the owner asked for

The rules committee adopted 13 a side. The owner had not looked at field size, to avoid breaking the game at once, and chose soccer's approach: field size may vary within set bands. The field's dimensions had never been spelled out beyond the American college field the game started on, so the owner asked for them to be written into the same rules as the 13 a side decision.

## What was decided

- Length stays 100 yards goal line to goal line, end zones stay 10 yards deep, and the Gaelic posts stay on the back line on every ground. Field position notation, the 20 yards a set of downs must gain, expected points and every kick distance (yards to goal plus 10, in at least five places in `engine/game_engine.py`) depend on them.
- Width varies by ground within a band for each level, preferred 65 yards everywhere: pro leagues 63 to 70, college 60 to 72, high school 55 to 65, neutral site postseason games 63 to 70.
- Width is registered before the season and fixed for it. Grass grounds may change up to 3 yards a season, turf grounds only when resurfaced, fixed roof grounds never. Coach requests drive the changes.
- Hash marks sit three eighths of the width in from each sideline, which is 20 yards on the old field.
- Canadian end zones were considered and not adopted. A 20 yard end zone moves every kick 10 yards, longer with the posts at the back or shorter with them on the goal line, and would reopen the November 28 kicking work.

## Why these numbers

At 63 yards, 13 a side has the same space per player as 11 a side on the old 53⅓ yard field (242 square yards each), so 63 is the pro floor. The preferred 65 gives 250. College at 60 gives 231 and high school at 55 gives 212. References: IFAB Law 1 (90 to 120 meters by 45 to 90, international 100 to 110 by 64 to 75), Premier League rules K.18 to K.22 (dimensions registered before the season and not changed during it), rugby league's 100 by 68 meter field for 13 a side, and the CFL's 65 yard width.

## For the implementer

The spec's Field implementation list names the work: `width_yd` on `Venue`, a per game field object in place of the module constants in `engine/field_width.py`, room measured against a fixed 26⅔ yard reference so width counts in yards, width in the flex and no Keeper choices, neutral site bands, width in game records, and RULES.md and README.md updated in the same PR as the engine change. RULES.md and README.md were left alone here, since the engine still plays on 53⅓ yards and the rulebooks must match the engine.

## Checks

None run. Documentation only.
