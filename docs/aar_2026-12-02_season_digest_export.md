# AAR: Season digest and Export page for agents

Date: 2026-12-02

## What was asked

The owner wants to give AI agents a window into sim runs without screenshots or a huge file, asked whether sharing `.viperball` save files is enough, and asked that the export be visible rather than buried and that the analytics be part of it.

## Answer on save files

No. A `.viperball` file is a gzipped, HMAC signed pickle of the session. It opens only on the server that holds the signing secret, with the same code version, and it is raw game objects rather than numbers. The Export page now says so next to the save download.

## What changed

- **Season digest.** New `stats_site/agent_digest.py` and route `/stats/data/college/{session}/digest.md` (Markdown, readable from any origin like the other data routes). Sections: league numbers from the team box scores; standings; analytics from the Analytics page's own report builder (team efficiency, scoring by method, expected points added, late down decision value, Delta and bonus points per drive, Deserve to Win luck, player WAR leaders and the best WAR at each position); coaching and game management (objective shares, 6th down calls, timeouts by reason, kneels, bad snaps, other decisions); the thirteen a side roles (flex slot share, per player game production, a leader at each role by what the role is for, since WAR does not see blocking or coverage); outliers; and the address of every table. Takes `?week=N` and `?team=Name`.
- **Analytics as tables.** The data route serves six Analytics views as CSV or JSON: `analytics_teams`, `analytics_scoring`, `analytics_expected`, `analytics_decisions`, `analytics_delta`, `analytics_dtw`. The data index lists the digest.
- **Visible.** The season page opens with a "Share this season with an agent" card. The season tab "Data" is now "Export", and its page leads with the digest (copy link, open, download, week and team pickers), then the analytics tables, the data tables and the save file. The season directory link reads "Export for agents and notebooks". The site Export page links each season's digest.
- **Analytics for every game.** Expected points, decision value, Delta and Deserve to Win need each play's analytics state, which the trimmed play log dropped, so computer versus computer games could not feed the model: a league without enough human team games had none of these views, on the Analytics page as well. The trimmed log now keeps `analytics_before`, `analytics_resolution` and `analytics_terminal_kick`, about 2.8 KB a game compressed on top of about 30 KB (roughly 9 percent). After the change the model fit on trimmed games.
- **Result.** Each game result carries `bad_snaps` by side.

## Measured

A default league (205 programs) after 4 simulated weeks: the season digest is 11.8 KB and a single week's 7.0 KB. Decision value shows how many decisions could be compared; none could after 4 weeks, so its values read n/a.

## Tests

New `tests/test_agent_digest.py` (digest sections, size, week and team scope, analytics tables, the season page, season Export page and site Export page links). `tests/test_data_export.py` covers the new tables and now allows the model based ones to be empty after one week. Lazy box scores, box score ledger, game tape and NiceGUI freeze tests pass. `tests/test_advanced_analytics.py::test_event_attribution_and_boundaries` fails before and after this change (it predates the discount scoring method).

## Standings ratings fix

The standings export (and the standings JSON on the Export page) asked each team record for `adj_o`, `adj_d`, `tempo` and `em`, but `TeamRecord.kenpom_metrics` produces `raw_o`, `raw_d`, `net_rating` and `adj_tempo`, so those columns were always empty. The export now carries raw_o and raw_d (points per 10 drives for and against), net_rating, tempo (plays per game), stop rate, Pythagorean wins, luck, and Deserve to Win expected wins and luck. There is no opponent adjusted rating in the engine, so adj_o and adj_d are gone rather than left empty. The digest's standings show raw o, raw d, net rating, tempo and luck with a one line key. `tests/test_data_export.py` checks the values are filled.

## Open

- Decision value needs more weeks before it can compare decisions.
