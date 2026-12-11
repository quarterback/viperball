# After action record: the analyst places sportsbook bets

Date: December 10, 2026

## What was asked

Ron played a season of Biscuit with an agent as analyst, to study how a betting app keeps a player playing. The agent could enter Pick 'em and fantasy but not sportsbook bets, so Ron typed every team bet and parlay himself. Ron asked for the agent to place those bets, since a player who dislikes friction clicks whatever is in front of him, and the agent's stake sizing held only where the agent placed the bet.

## What was found in play

* Where the agent placed the bet, the stake matched its plan. Where the player typed the bet, stakes ran far past the plan: one week planned at about 9 percent of the balance was played at about 80 percent.
* The board sorts games by the best poll rank in each game, so Top 25 games come first. Over two weeks, underdogs in Top 25 games were priced about as fairly as the rest, but about four of every five underdogs the agent rated as good value were in games further down the board.
* Two parlays missed by one leg, one leg lost by half a point. The next week's stakes were the season's largest.

## What was built

1. **quote_parlay** (read). The price of picks as one parlay, with the stake cap and the most a parlay may return at the player's status, without placing it.
2. **place_bet** (spends). Singles at one stake each, or every pick as one parlay. It calls `engine.dq_service.place`, the function behind the slip on the Biscuit page, so limits, the boost rule and the kickoff close are the same. Boosts go in as market_id BOOST with the boost's id.
3. Both events are logged as `confirm` or `reject` with `via: mcp`, so the study log can tell agent bets from page bets.
4. The server instructions tell the agent to size every stake against the balance.

## Choices made

* Replies never carry the book's fair price, as with the other tools.
* place_bet is marked as spending, so clients ask before running it unless the player allows it.
* Market trades (Buy Yes and No) are still left for later.

## Checks

* `tests/test_mcp_server.py`: the tools are listed; a parlay quote has two legs and no fair price; a single and a parlay are placed, the balance drops by both stakes, and both show as open tickets.
* Smoke: `tests/test_biscuit.py`, `tests/test_nicegui_frozen.py`, `tests/test_root_opens_stats.py`.

## Sorting the board by price

Ron passed on a rail that picks long shots for the player. The book keeps its fair price secret, and the player wants to find the long shots and judge them himself. Before this there was no way to sort the board by price.

* The board has a sort menu beside the team search: Featured (the page's order, ranked games first), Longest Odds and Closest Games. Each game carries its biggest moneyline price and the gap between its two moneylines, and the menu reorders the games in the page.
* Choosing Longest Odds or Closest Games while the Top 25 chip is on switches to All, since most long shots are in games the Top 25 hides. Picking a chip afterward still narrows the sorted list.
* get_betting_board takes the same sort as `sort` (longest_odds or closest).
* Nothing new is shown about the book's own view: the sort uses posted prices only.

Checks: the MCP test checks that longest_odds comes back in falling price order. In a browser on a local season, Longest Odds put Oregon State at 6.37x first, then Bates at 5.45x, switched the chip to All, and raised no page errors.

## Left for later

* Trading prediction markets through MCP.
