Viperball — NIL and financial statistics redesign

Redesign the NIL section as a compact, data-rich financial reference for the dynasty simulation. Viperball is a personal, single-player sports simulation. Design for an experienced player who understands the game and wants to explore its economics, personnel, competitive balance and history.

Use Football Manager, Out of the Park Baseball, Spotrac and Sports Reference as references for information organization and density.

1. Eliminate UI bloat

* Remove oversized summary cards and excessive whitespace.
* Replace the existing six summary cards with a compact, horizontal statistics strip.
* Remove introductory explanations of NIL from the primary page. Put mechanics documentation behind a help link.
* Avoid nested cards, decorative icons, excessive borders, gradients and unnecessary section introductions.
* Do not create a separate dashboard landing page.
* Use compact typography consistent with the rest of Viperball.
* Do not turn statistical tables into collections of cards.
* Do not introduce a new visual design system or component library.
* Maintain compatibility with all existing Viperball themes.
* Use the available screen width. Avoid unnecessarily narrow content containers.

The page should feel like a sports management simulation, with substantial information visible at once.

2. Reorganize navigation

Rename the section Finances & NIL.

Use persistent secondary navigation:

Programs | Conferences | Player Earnings | General Managers | History

Default to Programs.

Keep the dynasty name and season selector visible throughout the section. Preserve the selected season when navigating between financial views.

Do not stack every dataset on a single page. The player earnings rankings must not sit underneath a table of 204 programs.

Reuse existing routes and components where appropriate. Preserve existing deep links.

3. National financial summary

Above the tabs, provide a compact statistics strip containing:

* Total national NIL budget
* Total NIL spending
* Net budget balance
* Median program budget
* National budget utilization
* Number of programs over budget

Use inline labels and values rather than individual cards. The entire summary should occupy minimal vertical space.

Distinguish net budget balance from total available funds across programs. Deficits at one school do not represent money available to another.

4. Programs

The programs table is the primary financial reference.

Include the following columns: Rank (national rank for selected sorting metric); Program (linked school name); Conference (linked conference); Market (existing market classification); NIL budget (allocated funds); NIL spending (actual program-funded compensation); Balance (budget minus spending); Used % (budget utilization); Players paid (number of compensated players); Average deal (mean compensation); Largest deal (amount and linked player); GM (linked general manager); GM OVR (overall GM rating).

Default to descending NIL budget.

Support sorting across numerical columns. Add compact inline controls for program search, conference, market size and budget status.

Use right-aligned numerical values and tabular numerals. Display currency consistently across every financial page.

Replace ambiguous labels such as "Share" with "Budget used."

Show budget utilization using a thin inline bar accompanied by its numerical percentage. Show negative balances with a minus sign and appropriate semantic color. Calculate over-budget status using unrounded values.

Provide explicit navigation to program finances, payroll and front-office information.

Preserve filters, sorting and scroll position when returning from a program profile.

5. Conferences

Create a dedicated conference financial rankings table.

Include: Rank; Conference (linked); Members; Total budget; National share (percentage of national NIL budget); Average budget; Median budget; Total spending; Balance (combined net balance); Used % (aggregate budget utilization); Largest budget (program and amount); Smallest budget (program and amount); Disparity (largest budget divided by smallest); Over budget (number of programs in deficit).

Default to total NIL budget. Allow sorting by median and average budget to account for differences in conference membership.

Add two compact visualizations:
* Horizontal bar chart showing each conference's share of national NIL resources.
* Horizontal box plots showing the distribution of program budgets within each conference.

Place these alongside or below the table. Do not allow charts to displace the primary data.

Clicking a conference opens its financial profile, containing:
* Member programs ranked by budget.
* Member programs ranked by spending.
* Highest-paid players.
* Compensation by position.
* General manager rankings.
* Within-conference financial disparities.
* Historical budgets and spending.
* Financial rank compared with competitive performance.

Use historical conference membership for historical seasons. Group independent programs separately.

6. Player earnings

Create a dedicated national compensation leaderboard.

Include: national compensation rank; player; program; conference; position; class; overall rating; program-funded NIL; external booster compensation; total compensation; share of program-funded payroll.

Support filtering by conference, program, position and class.

Link every player to their existing profile.

Add compensation breakdowns by position and class. Include average, median and maximum compensation, along with the number of paid players.

Make it possible to identify highly compensated players relative to their ability, position and statistical production.

7. Program financial profiles

Reorganize existing program finance pages around the following sections:

Finances | Payroll | Front Office | History

The financial summary should include: current NIL budget and spending; available funds or deficit; national and conference budget ranks; national and conference spending ranks; average and median player compensation; number of compensated players; largest individual deal; payroll concentration among the five highest-paid players.

Add compact horizontal bars showing payroll distribution by position.

Keep the full payroll table sortable. Include each player's compensation, overall rating, position, class and percentage of program-funded payroll.

Where season results exist, include budget rank versus performance rank, spending per win and compensation relative to player production.

Keep coaching salaries and other financial categories separate from program-funded NIL accounting.

8. General managers

Expose the existing general manager simulation through a national directory.

Include: name; current program; conference; overall rating; negotiation; talent evaluation; budgeting; booster relations; reputation; current program budget; current program spending; budget utilization; tenure.

Use sortable columns rather than individual staff cards.

General manager profiles should include career histories, previous appointments, program financial records and changes in financial performance during their tenure.

Make general manager names clickable throughout the game.

9. Historical financial records

Treat financial history as a core part of dynasty exploration.

Provide historical records for: national NIL budgets by season; national NIL spending by season; conference financial rankings by season; program financial rankings by season; largest individual deals in dynasty history; highest-paid players by season; largest program budgets in dynasty history; largest budget increases and decreases; most financially unequal conferences; general manager career records.

Add season-over-season comparisons showing absolute and percentage changes.

Support selecting a program or conference and viewing its financial trajectory across the dynasty.

Use line charts for historical trends, horizontal bars for rankings and tables for detailed records.

Do not display empty historical charts during the first season.

10. Financial anomalies and competitive balance

Add compact statistical leaderboards that reveal unusual developments in the simulation.

Include: largest budget deficits; largest available balances; highest payroll concentration; largest individual compensation as a share of program payroll; highest spending per win; lowest spending per win; largest difference between budget rank and performance rank; largest year-over-year financial gains and losses.

These should be secondary views within their relevant sections. Do not build another dashboard to contain them.

11. Cross-navigation

Financial information should connect to the rest of the simulated world.

Link: schools to program profiles; conferences to standings and financial profiles; players to player profiles; general managers to career records; seasons to historical records.

Add relevant financial ranks and compensation information to existing program, conference and player pages.

Avoid duplicate pages that present the same information without adding context.

12. Table and interaction standards

Apply consistent statistical table behavior throughout the section.
* Compact row heights.
* Sticky column headers for long tables.
* Visible sort indicators.
* Clickable column headings.
* Right-aligned numerical columns.
* Left-aligned names and descriptive fields.
* Tabular numerals.
* Subtle row separators.
* Clear hover states.
* Minimal cell padding.
* Consistent currency abbreviations.
* Exact amounts available in detailed views.
* Horizontal scrolling for wide tables on smaller screens.
* Sticky identifying columns where practical.

Prioritize desktop information density. Keep mobile views usable without compromising the desktop interface.

Do not hide useful information behind unnecessary accordions, menus or modal windows.

13. Data integrity

Use existing simulation records and calculation helpers.

Verify that program-funded NIL, external booster compensation and coaching salaries remain distinct throughout all aggregations.

Calculate national and conference utilization from aggregate spending divided by aggregate budgets. Do not average individual program utilization percentages.

Calculate rankings and financial status from full-precision values before formatting.

Handle zero budgets, missing records and unavailable historical data explicitly.

Do not fabricate historical records or introduce new simulation mechanics. Derive additional statistics from existing data.

14. Implementation order

Phase 1 — Organization and UI cleanup
* Remove excessive cards, whitespace and explanatory content.
* Establish persistent financial navigation.
* Refactor the programs table.
* Separate player earnings from program rankings.
* Implement conference financial rankings.

Phase 2 — Financial exploration
* Conference financial profiles.
* Program financial profile improvements.
* General manager directory.
* Compensation breakdowns.
* Financial disparity visualizations.
* Cross-navigation.

Phase 3 — Dynasty history
* Historical financial records.
* Season-over-season comparisons.
* Competitive financial efficiency.
* General manager career financial records.
* All-time financial leaderboards.

Inspect the existing templates, routes, queries, models and shared components before implementation. Reuse established patterns.

The completed section should provide substantially more statistical depth while occupying less vertical space, requiring fewer clicks and maintaining the visual consistency of Viperball.
