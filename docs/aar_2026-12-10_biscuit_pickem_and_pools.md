# After action record: Pick 'em and pools in Biscuit

December 10, 2026

## What was asked

Ron asked for Pick 'em as a new game in Biscuit, and asked what else would make Biscuit more fun. He chose:

- Pick 'em as Higher or Lower on player stat lines with fixed payouts and Power or Flex entries, the format Underdog and PrizePicks use.
- Three more games: a Bracket challenge, a Best ball draft and a Survivor pool.
- Build straight into the code, with no mockups first. Keep the writing clean by following the Nielsen Norman Group's "The 3 I's of Microcopy" (Taylor Dykes, Kate Moran and Anna Kaley, August 1, 2025), the 18F content guide and the frontend design skill.

During the build Ron passed on notes from the agent adding Biscuit to the MCP server: put game logic in the engine so the page and the MCP can share it, take session step 84 (83 is that agent's), stay out of the router's data routes and the fantasy POST handler, and keep any hidden model numbers out of what an agent reads.

## Payout research

PrizePicks Power pays 3x, 6x, 10x, 20x and 37.5x for 2 to 6 picks. PrizePicks Flex pays 3x and 1x for 3 picks, 6x and 1.5x for 4, 10x, 2x and 0.4x for 5, and 25x, 2x and 0.4x for 6. A player who doesn't play voids the pick and the entry drops to the next size down. Biscuit uses those tables as they are. A 2 pick Power at 3x needs each pick to win about 57.7 percent of the time to break even, against 52.4 percent for a single at −110.

## What was built

1. **`engine/dq_games.py`**, one module for all four games. State lives in the season's session under `dq_games`, so it is saved with the season. Money runs through the account's entries table, so results outlive the season and show on the ledger.
   - Pick 'em posts a week's lines once: fantasy points for each team's top three projections, all purpose yards for its top two ball carriers, kick pass yards for its passer and tackles for its top defender. Each line is the estimate rounded to a half point. Settlement reads the box scores, voids players who didn't play and pays by the smaller entry left.
   - Survivor runs a 50 manager pool. AI managers pick from roster strength plus their own noise, never from results. A missed pick is made for you.
   - Bracket builds rounds in the season's own pairing order for 4, 8, 12, 16, 24 and 32 team fields, clears later picks when an early pick changes, and scores 10 points in round one, doubling each round.
   - Best ball runs a 6 team, 12 round snake draft with position caps and scores each roster's best lineup each week through the salary cap slots.
   - `act()` is the single entry point for every action, for the page and for an agent tool. `public_view()` leaves out the AI managers' settings.
2. **Account** (`engine/dq_account.py`). `enter_contest` takes `unique=False` so Pick 'em can hold several entries a week. Ledger notes name the game ("Pick 'em entry, week 4", "Best ball: place 2 of 6").
3. **Settlement** (`engine/dq_service.py`). `settle_session` now settles the four games after bets, markets and fantasy.
4. **Router** (`stats_site/router.py`). `_bk_games` builds each view, and one POST route, `/biscuit/play`, calls `dq_games.act`. Fantasy My Contests leaves the new entries out. Activity gets a "Pick 'em and pools" section in Open and a chip in Results. The data routes and the fantasy POST handler were not touched.
5. **Screens** (`college/_book_games.html`, `college/book.html`, `_book_kit.html`). Pick 'em is a fifth mode, with Higher or lower, Survivor and Bracket under it. Best ball sits under Fantasy beside Salary cap. The phone tab bar holds five tabs.
   - Higher or lower: rows with the line in Big Shoulders and teal Higher and coral Lower buttons, stat chips, a labeled search and paging. The entry card lists picks and shows a Power and Flex payout table, the amount field with its limit, and, with persuasion patterns off, the break even chance.
   - Survivor: the pot, who is still alive, the week's games as team buttons with record and the book's chance (biggest favorite first), and your picks with results.
   - Bracket: rounds left to right with seeds, a "Your bracket" card with the champion, prizes, the entry button and standings once entered.
   - Best ball: rules and the join button, then the draft room with position chips showing how full each spot is, and then standings and your best lineup each week.

## Writing

The new screens follow the 18F content guide and the 3 I's:

- Sentence case for headings, buttons and labels ("Your entry", "Place entry", "Draft the rest for me").
- One job for each piece of text. Leads inform ("Pick higher or lower on 2 to 6 players. Picks close at kickoff."). Influence copy stays honest: the break even line sits beside the fact that a pick at the line wins about half the time.
- Buttons name the action and its cost ("Join for ₳50,000", "Enter for ₳25,000"). Every Higher and Lower button tells a screen reader the player, the stat and the line.
- Search fields keep a visible label instead of placeholder text.
- Errors say what happened and how to fix it ("Picks must come from at least two teams. Add a player from another team.").
- Empty states say what to do or when the game opens.

The rest of Biscuit still uses Title Case from Ron's earlier call that it read like a betting app, so the two styles meet in Activity and the nav. The README notes the exception. A later pass can bring the older screens in line.

## Checks

- `tests/test_biscuit.py` gains a test that enters all four games through the page, plays the season and playoffs, and checks settlement, Activity, the ledger, the roster caps and that `public_view` holds no AI settings. Two checks in the fantasy test moved to the new ledger labels ("Entry", "Prize"). The Biscuit tests, the frozen NiceGUI test and the root redirect test pass.
- Screenshots on desktop and phone of each new view. Fixes from them: the site's table copy button landed in the payout table, bracket round titles were staggered, the survivor list ran the full page width, and the pot figure ran off a phone screen.

## Left for later

- MCP tools for the four games: each is a call to `dq_games.act`, once `api/mcp_server.py` is on main.
- The journal could grade Survivor picks with its existing straight up `pick` type.
- Title Case to sentence case across the older Biscuit screens, if Ron wants one voice.
