# After action record: Viperball over MCP, an analyst for Biscuit

Date: December 10, 2026

## What was asked

Ron asked for an MCP connection to Viperball so agents can work with the league: play and plan fantasy in Biscuit, export league data, and serve as a first real test of MCP with other tools. A test of the data addresses then showed the players JSON and standings CSV failing. Ron added that an agent must see ratings, not only stats, so it can judge players early in the season, and that a data pipe would help with writing content. Midway, Ron set the goal: the agent is a personal analyst across the whole of Biscuit (betting, pick'em, markets and fantasy), Ron advances the season, and the agent reviews its own past recommendations to learn which approaches work.

Another agent's two proposals (tool lists, new export tables, notes on the projection model) were taken as input.

## What was found

* On the live server the 1991 season had 0 games played, so players, games, player_games and team_games were empty lists, which a fetcher reads as a failure.
* Every data address answered GET only. A HEAD request returned 405, and some fetchers check with HEAD first.
* Biscuit has no pick'em contest. Pick'em help is built from every game's lines and team data instead.
* The sportsbook keeps a fair price for every option beside the posted price. That is the answer key to the book's deliberate error, so it is kept away from agents.

## What was built

1. **Data fixes.** Every data address answers HEAD. The players table lists the rosters before the first game. The index reports games played and says when the game tables are empty for that reason.
2. **Shared data layer** (`stats_site/league_data.py`). Rosters with every rating; the schedule with game IDs; player totals and game logs as of any week; leaders; team profiles with schemes, depth and injuries; matchups; game detail; and the fantasy pool with ratings, schemes and the opponent's defensive ratings. The exports and MCP both read it.
3. **New tables.** rosters, schedule, fantasy_pool and fantasy_results, plus `fantasy_rules.json`, and the fantasy week and MCP address in the index.
4. **Shared fantasy actions** (`engine/dq_play.py`). Add, remove, clear, fill and enter, used by both the Biscuit page and MCP.
5. **The MCP server** (`api/mcp_server.py`) at `/mcp`, stateless streamable HTTP with JSON replies, with an optional token and a stdio entry. Thirty tools across the league, betting and picks, markets, fantasy, the account and the season.
6. **The journal** (`engine/dq_journal.py`). The agent logs a bet, a winner pick, a market side or a fantasy over or under with its probability and an approach tag. A review grades finished calls and scores each approach by hit rate, Brier score and units at the recorded prices.

## Choices made

* Prices shown to agents are the ones a bettor sees. The fair price, a boost's edge and the market Desk's model target are left out, so the agent's edges are its own.
* Reads take an empty `session_id` as the latest save.
* `through_week` of 0 means before the first game; leaving it out means every week.
* Write tools carry MCP hints (spends money, changes the save) so clients ask first.
* The endpoint is open unless `VIPERBALL_MCP_TOKEN` is set, matching the open data tables. The token can go in the address for clients that take only an address.

## Checks

* `tests/test_mcp_server.py`: the protocol handshake and tool list; ratings and a priced slate before any game; validating, setting, filling and entering a lineup; the betting board with no fair prices; props for one game; the pick'em slate; markets; four journal entries; a simulated week that settles the contest; leaders, a player as of the week before, a game, a paged export and the digest; the review grading the calls and scoring the approach; and the token.
* `tests/test_data_export.py`: every table including the new ones, and the before the first game and HEAD checks.
* Smoke: `tests/test_biscuit.py`, `tests/test_nicegui_frozen.py`, `tests/test_root_opens_stats.py`.

## Pick 'em and pools (pull request 490)

Ron had another agent build Pick 'em (Higher or lower), Survivor, a Bracket challenge and Best ball in pull request 490, and pointed here. That branch was merged into this one, with both session steps kept (83 and 84). Every action in those games goes through `engine.dq_games.act`, so the new MCP tools call it the same way the page does: get_pickem_lines (with payouts and the hit rate each entry size needs to break even), set_pickem_entry, enter_pickem, get_pools, join_pool, survivor_pick, bracket_pick, enter_bracket, get_bestball_available, bestball_draft and get_game_entries. get_pools reads `public_view`, so AI managers' settings stay hidden.

* The game winner tool was renamed get_game_slate, so it isn't confused with the Pick 'em game. It serves Survivor and Bracket calls too.
* The journal takes a fifth kind, `line`, for a Pick 'em pick, graded from the player's box score.
* The new games keep entries in the fantasy entries table, so the fantasy_results table now lists fantasy contests only.

## Placing bets for the player

Ron uses the agent as a concierge that places bets, not only an analyst, and the first build stopped short of that: it could enter fantasy, Pick 'em and pools, but sportsbook and market tickets came back as a card for Ron to type in, which is the self filed ticket behavior Ron wants to study and remove. Ron shared another agent's week by week transcript showing it.

Added: quote_bet, place_bet (singles, parlays, boosts, with an optional board version that refuses a ticket if prices moved), cash_out_bet, buy_market, sell_market, quote_combo, place_combo and add_funds, plus the cash out offer on each open ticket in get_my_bets. All go through the engine calls the site uses, with the same limits. Each is logged with `via: mcp` in the event log so Ron's research can compare agent placed and self placed tickets. 49 tools in all.

## Left for later

* The fantasy projection still ignores opponent, scheme and tempo. The slate now gives the agent those numbers to weigh itself.
* Setting a token on the live server before sharing the address.
