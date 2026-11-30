# AAR: Scouting fog and staff driven development

November 30, 2026

## What was asked

Ron: "you can use the same models in my baseball and tennis games around how scouting and
player development works if viperball doesn't have it, i want that in there too". The feel
is Front Office Football College Years: the ratings you see depend on your staff's
scouting, and your staff decides how players develop.

## What Viperball had

* Recruits had true ratings, a scouting level (none, basic, full) and a small error on a
  basic scout. The recruit profile page still printed every true rating.
* Every other college player and every portal player showed true ratings and the exact
  potential.
* Development: the dev trait arcs in `engine/development.py`, widened by the head coach's
  development rating (`compute_dev_boost`, up to 8) and by position allowances that
  reallocated growth toward technical ratings.

## What changed

### Scouting fog (`engine/scouting.py`, new)

From the baseball game (`o27v2/college.py`):

* Kept: a fixed fog per player; two independent reports, the shared ViperScout service and
  your own staff; reports redrawn every season; potential reported as a blur, not the
  exact value; owning the player removes the fog.
* Adapted: baseball fog is 7 to 31 on a 20 to 80 scale and the same for every team. Here
  it is 4 to 16 on the 10 to 99 scale, and your staff's quality scales it. Quality is 60%
  head coach recruiting and 40% the position coach for the group (recruiting and
  development), or the coordinator covering the group at 80% weight. An elite staff leaves
  30% of the fog, a poor one all of it. ViperScout reads as a slightly below middle staff.
  A full scouting visit on a recruit halves your staff's error, a basic one cuts it by a
  fifth, so the existing scouting points still matter.
* Adapted: baseball blurs potential grades. Viperball shows current ratings beside box
  score stats, so current ratings are blurred and potential shows as a star range.
* Dropped: the baseball access lens (hidden gems who never show their grade in college).
  In Viperball the engine plays true ratings, and a lens would change play.
* Own roster is exact. You coach those players every day, the baseball game drops the fog
  once you own the player, and you set depth charts on the numbers the engine plays.
* Spectator leagues with no human team see true ratings.
* Determinism: every report comes from a sha256 seeded stream keyed on (season, source,
  player). Nothing is stored, so old saves need no migration.

### Development stock (`engine/dev_stock.py`, new)

From the tennis game (`app/jhsaa_develop.py`, `app/coaches.py`):

* Kept: a latent profile per player drawn from the player id (work ethic, coachability per
  category, trainability per category, share of headroom the stock can fund); a finite
  stock that natural growth spends first and coaching spends after; teaching offers from
  every coach in their portfolio categories, governed by the coach's ratings; diminishing
  overlap (1, 0.25, 0.10, 0.05); a stable player x coach x category fit; a seeded success
  check; per rating, per season and per overall caps; a head coach bond of 0.85 to 1.15;
  playing time scaling realisation with a practice floor; no winning bonus; separate rng
  streams.
* Adapted: seven categories over Viperball's ratings: speed and agility, strength and
  conditioning, ball skills, reading the game, kicking, tackling and defense, blocking.
  Front ratings (strength, pass rush, run stop, pass block, run block) join their category
  for any player who has them; they do not exist on this branch yet.
* Adapted: tennis stores natural targets. Viperball's natural path is a random arc, so the
  trainable ceiling is headroom above the natural path, pinned in the ledger the first time
  the player is seen.
* Adapted: tennis replays every season from pinned history. Viperball keeps a small ledger
  per player on the dynasty (stock total, spent, pinned ceilings, coached points, last
  offseason). A player first seen part way through college is charged the natural spend for
  the years already played.
* Kept from Viperball: the dev traits (quick, normal, slow, late bloomer, bust) remain the
  natural path, playing the part of the baseball bloomer tiers. DraftyQueenz donations still
  widen the natural path. The head coach's development boost and the position allowances
  no longer widen it, because the staff now teaches through the stock. The mentor
  sub archetype multiplier now scales the bond.
* Dropped: the tennis research export (every attempt as a row). The ledger keeps the last
  offseason's summary, which the player page shows.
* Who teaches whom: the head coach everyone; a coordinator their side of the ball fully and
  the other side at half; the special teams coach everyone at 0.6 reach; a position coach
  their own group; the kicking coach Zerobacks and Keepers, as the old instruction did.
* `dev_stock.ENABLED = False` restores the old path exactly.

### Wiring (small, local edits)

* `engine/dynasty.py`: the offseason development call goes through
  `dev_stock.develop_team` when enabled; a `dev_stock_ledger` field and `dev_ledger()`
  accessor (old pickled saves get an empty ledger); the ledger is pruned to current players
  and is written to and read from the JSON save.
* `stats_site/router.py`: the player page, recruit profile, my team portal page and the
  dynasty hub's portal and recruiting board use the estimates. The hub's portal list is
  ordered by the estimate, not the true overall.
* Templates: `college/player.html` shows "Scouted ratings" with your staff and ViperScout
  side by side and potential as a range for players you do not coach, and a development
  line ("Last offseason your staff taught reading the game (+2), ball skills (+1).
  Development stock left: some.") for your own players. `recruiting/recruit_profile.html`
  shows both reports. `my_team/portal.html` shows estimates, a ViperScout overall column
  and a note.
* README: Scouting and Player development paragraphs in the coaching section.

## Calibration

`python scripts/dev_stock_replay.py teams seasons seed` builds generated rosters (all
freshmen) and staffs with position coaches, then runs the old and new paths from the same
start with the same natural rng. Starters play 10 games, backups 0 to 10.

| Run | Old overall after | New overall after | Old spread | New spread |
|---|---|---|---|---|
| 40 teams, 4 seasons, seed 7 | 45.13 | 43.90 | 2.89 | 2.46 |
| 60 teams, 4 seasons, seed 11 | 44.33 | 43.58 | 2.65 | 2.26 |
| 60 teams, 5 seasons, seed 23 | 46.54 | 45.07 | 3.37 | 1.91 |

Start overall means were 33.70, 33.12 and 32.48. Spread is the career overall gain of the
top quarter of staffs minus the bottom quarter. The league average does not inflate: it
runs 0.6 to 1.5 overall below the old path by the end of a career, and slightly above it
after the first offseason. Players at 80 or more overall run a little under the old path
(3.0% against 4.5% after four seasons, seed 7). The gap between well and poorly coached
programs is visible and modest, about 2 to 2.5 overall points over a career. At the end of
a four year run about 38% of the average stock is left and about 10% of players have spent
it all.

Every constant in both modules is a first pass. The first long save should be measured
with the replay script before any tuning.

## Checks

* New tests in `tests/test_scouting_dev_stock.py` (12): reports deterministic and redrawn
  each season, ViperScout shared across viewers, fog shrinking with better staff, own
  roster exact and engine ratings untouched, potential as a range, recruits on the same
  fog, stock never overspent, per rating, per season and lifetime caps respected, better
  staff developing more but modestly, development deterministic, no winning bonus, playing
  time ordering, old saves loading (no ledger attribute, JSON without the key), plain
  development line, and the player page rendering estimates for another team and the
  development line for your own.
* Related suites: development, rating scale, talent ladder, cohort continuity, coach
  career, program policy, dynasty roster continuity, dynasty program count, coaching pages,
  high school pages, career continuity, reconciliation, the root level dynasty and
  recruiting tests, the NiceGUI freeze and root redirect tests. All pass.
* Direct checks: the changed recruit profile and portal templates render with estimates,
  and a generated 36 player roster with a generated staff develops through
  `develop_team` with every player getting a plain development line.
* A full dynasty season followed by the offseason advance was started as a smoke run and
  stopped on Ron's instruction not to run long checks. The dynasty offseason path itself
  has not been run end to end; that is the first thing to watch on the next real save.

## Left open

* Other pages that show ratings for other teams (team rosters, the players list, compare,
  ratings tables, the edit player form) still show true ratings. The player page,
  recruiting and portal pages are fogged as asked.
* The season only "run it back" path in `api/main.py` has no staff and still uses natural
  growth only.
* Front ratings are mapped by name (strength, pass_rush, run_stop, pass_block, run_block).
  If the front ratings work lands with other names, update `CATEGORIES` in
  `engine/dev_stock.py` and `FRONT_ATTRS` in `engine/scouting.py`.
* The calibration uses generated rosters without turnover. A long national save should
  confirm the numbers.
