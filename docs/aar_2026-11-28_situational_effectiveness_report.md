# AAR: situational effectiveness report

November 28, 2026

## What was asked

Ron shared the 10flow NFL play by play effectiveness site, its GitHub repository and the
Eagles Rewind post "The Tecmo Bowl Model" to see how they differ from Viperball and whether
anything in them is useful. He asked for the findings as a report in the repo, with a
citation. The report is for reading; it changes nothing in the game.

## What changed

1. Added `docs/report_2026_11_28_situational_effectiveness.md`: what the 10flow tools and
   the post do, how Viperball differs, a 10flow style success and conversion table for 150
   Viperball games by down and distance, the findings, and the sources.

## How it was checked

1. Read the 10flow repository's parser, success rule and query page directly, and read the
   live site and the post.
2. Ran the 150 games on `main` at `17d9f4e`. An earlier run of the same study in this
   session used the Twist and Hi-Top Fade branch by mistake; those numbers were dropped and
   the report uses only the `main` run. The patterns were the same in both runs.
3. Checked each finding's ranges against the tables.

## Notes

The post's byline gives only the author's first name, Brent, and the report cites it that
way.
