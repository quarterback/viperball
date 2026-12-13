# AAR: closing lines kept (Dec 13)

## What was asked

Ron asked which long shot paid in week 2. Biscuit drops a game's odds once it's played, so the answer had to come from team ratings instead. He asked for past lines to be kept somewhere an agent or a person can read, nothing elaborate.

## What was built

* `engine/dq_lines.py`: when a week settles, each finished game on the book's boards gets one row: both moneylines, each side's chance with the book's cut removed, spread, total, final score, winner, the winner's price and whether it was an upset. Rows go to a `dq_lines` table and to `data/closing_lines/<save id>.csv` beside the database. A game is kept once.
* Settling calls it, after the book learns the week.
* MCP `get_closing_lines`: filter by week, team or upsets only (longest price first), with the CSV's path.
* README: a Closing lines paragraph and the MCP line.

## Past weeks

The book keeps every week's board in the save, so the first settle after this lands also writes the earlier weeks of the current season whose boards are still there.

## Checks

A test sims a week and checks the rows, the chances, the CSV and that nothing is kept twice. Biscuit, MCP and Toast tests: 54 passed.
