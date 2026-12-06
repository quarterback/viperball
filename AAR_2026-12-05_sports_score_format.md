# AAR: Scores and records in sports site format

Date: December 5, 2026

## What was asked

Ron asked whether the score displays had been modeled on how sports sites show scores, and why the college scoreboard lets you sort and puts search first, when ESPN's scoreboard is picked by Top 25 or by conference.

## What we found

The site wrote results as "Lost 17.5 to 24" and records as "1 and 2". That came from the repo rule "No dashes in prose," which agents had applied to scores and records. The deserved record on the team page even ran the engine's "1.4-1.6" through a filter that swapped the hyphen for " and ".

Sports sites and the AP Stylebook write scores with a hyphen and the winning score first ("won 51-48"), and records the same way ("now 7-3"). Team schedules show a W or L and then the score, so a loss reads L 24-17.

ESPN's and CBS Sports' college scoreboards are filtered with one menu: Top 25, FBS, each conference, FCS. They have no sort menu, and team search lives in the site header. The Viperball scoreboard already had that menu (Show: Top 25, All conferences, each conference, Your teams). It also had a Sort menu and a Find a team box, and on narrow screens the CSS moved the search box to the top of the toolbar.

## What changed

- Result columns everywhere (shared result macro, college team schedule, college and pro player game logs, pro team schedule, high school team page) now show W, L or T and the winning score first: L 24-17.5, W 55.5-21.5.
- The "Last game" button on the team page reads "lost 64-34".
- Records on the team header, head coach records, coach career records, game day records and the deserved record use a hyphen: 1-2, 1.4-1.6.
- The college scoreboard toolbar now starts with Show, then Week, then Find a team, then Sort. On phones the search box no longer jumps to the top.
- AGENTS.md and CLAUDE.md now say that scores and records keep the hyphen, so the no dashes rule stays with prose.

## Left as is

- The Sort menu stays until Ron decides whether to drop it.
- Half points still print as decimals (17.5).

## Checks

All changed templates compile, the result macro renders L 24-17.5, W 55.5-21.5, L 64-34 and T 20-20, and router.py parses. The full test suite was not run, per the repo rule.
