# After action record: reviewing the international recruiting market

Date: 2026-12-06

## What was asked

The owner shared pull request #468, "Add international feeder cohorts and any-school recruiting market", written by another agent. Its description left validation pending: the regression tests, the feeder and financial tests, the dynasty benchmark and a browser smoke test.

## What the pull request adds

Overseas cohorts tracked from ninth grade to graduation alongside the domestic feeder, aiming for 40 percent of the combined class (`engine/international_recruiting.py`, `scripts/feeder_markets.py`, larger name pools). A recruiting market page for any active school in the dynasty offseason (`/stats/dynasty/{sid}/recruiting-market`), with a year plan per school: 30 scouting points, territories, basic and full reports, and offers that may carry NIL money set aside from the school's recruiting money (`engine/commissioner_recruiting.py`, the market endpoints in `api/main.py`). The older commissioner board moved behind a link on the hub.

## What was checked

The pull request's tests with the feeder identity, NIL and frozen and root tests: 31 passed. A 16 team dynasty played through a season and offseason in code: the market listed 200 overseas and 300 domestic prospects, and opening a territory, scouting, offering, signing day and finishing the offseason all worked, with the target signing for the school that offered. The market page at desktop and phone widths drew cleanly with no script errors.

## What was found and fixed

The dynasty benchmark failed on the pull request with a package ledger mismatch. It failed the same way on main, so the pull request did not cause it. Two things had gone stale in `scripts/benchmark_dynasty_tactics.py` after pull request #454:

1. Seasons now keep the full play by play only for human teams' games (`engine/play_log.py`), and the benchmark reads every game's play by play, so it saw no play calls and its ledger did not match. The benchmark now starts each season with `keep_play_by_play` on.
2. The game moved to thirteen players a side, and the benchmark still treated more than eleven on the field as an invalid lineup. It now reads `PLAYERS_PER_SIDE` from `engine/thirteen.py`.

With both fixes the benchmark completes two seasons on main (198 full games) and three seasons on the pull request (297 full games). In the two season run on the pull request, 65 overseas signings went through its new identity check, and every one kept her school, hometown and ratings.

The full suite ran on the pull request and on main. Fourteen failures are shared by both and come from main. One test failed only on the pull request: `test_real_games_produce_evidence` in `tests/test_seagull_learning.py` bets on one generated team showing a defensive Seagull in a few games, and the new name pools changed that team's roster. Across 36 games on each branch the pull request had more defensive Seagull snaps than main (1,091 against 771), and on both branches a few teams showed none in four games. The test now uses the first team whose games show Seagulls on both sides.

The pull request had no rules entry or after action record. The README gained Players from abroad and The recruiting market, and this record and a session step were added.

## Next

The session step is numbered 47, after the steps in open pull requests #462 (45) and #465 (46). Whichever of them merges later will need its step line placed after the others.
