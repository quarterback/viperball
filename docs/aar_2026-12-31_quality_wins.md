# AAR for national quality wins and college team records

December 31, 2026

## What went wrong

The national poll showed Indiana at 7-3 with 12.0 quality wins. The poll
stored weighted Power Index points in `quality_wins`. The national rankings
API and the first teams outside the playoff field also used points. Teams
inside the projected field used a count. The two sides of the bubble could
show different units under the same heading.

The engine also looked up the poll for the week of the game. It publishes
that poll after play. Running the calculation again after publication could
change the value of a win or loss. Before the first poll, the engine used
the current standings, which changed throughout the season.

## What to preserve

In [the season engine](../engine/season.py), `_quality_win_totals` returns
two integers. The first counts completed wins over top 100 opponents.
The second sums the [tier points](../README.md#league-format).
Only the Power Index uses the points, capped at 20. The third value in
each row of `get_all_power_rankings()` is the count. The national poll,
power rankings, playoff projections and new poll exports use that count.
The regional polls have a separate count and separate rules.

For wins and loss penalties, use the latest poll **strictly before** the
game week. If no poll exists yet, the opponent is unranked. If the league
skips a poll, use the most recent earlier one. This can change future
rankings even though the weights are unchanged.

Playable saves from the affected builds stored a float for every weighted
total, including 0.0. When a season loads, `Season.__setstate__` recounts
those rows through each poll's week. It preserves published ranks, scores
and playoff selections. A point total alone cannot recover the count.
Previously exported files and static archives stay as written.

## Team records

San Diego State appeared as 9-1 in 11 games on Team Stats and 9-1-1 in
the poll. The table omitted ties and took its record from the regular
season standings even when the totals included postseason games.
The table now counts wins, losses and ties from the same games as GP.
It shows a third number only when the team has a tie. The conference
column also keeps ACC, SEC and Pac-16 intact.

## How to check the change

Run `python -m unittest discover -s tests -p test_quality_wins.py -v`.
The four tests cover both sides of the playoff cutoff, all scoring tiers,
the 20 point cap, poll timing, results that must be excluded and reopening
a save twice. The regional poll test also passed.

A separate check created a 7-3 save with the previous engine. Beating
No. 3 and No. 30 produced 12.0 in the old column. The new engine reopened
it with two quality wins and preserved the 48.5 Power Index. The poll
serializer and rankings endpoint both returned two. This example tests
the reported symptom. Indiana's actual opponents were unavailable.

The team table check rendered 9-1-1 in 11 games. The postseason checks
covered fields with 4, 8, 12, 16, 24 and 32 teams, disabled bowls and
an older save with completed bowls. These checks ran directly with
standard library mocks because pytest was unavailable.

A separate 12 week check used 344 teams and 2,064 games with synthetic
scores. It tallied each qualifying win before publishing the next poll.
All 4,128 team counts and all 300 weekly Top 25 entries matched that tally.
No count exceeded the team's wins.
The 32 team playoff projection and both bubble lists also matched.
