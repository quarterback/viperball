# AAR: Scouting fog and staff driven development

November 30, 2026

**Changed later the same day.** The owner ruled that scouting estimates are internal to the game. Pages now show real ratings by default, and a "Real ratings" and "Show scout ratings" toggle (`?ratings=scout`) swaps in the staff and ViperScout estimates for players you do not coach. Where this record says a page "shows" estimates, read "shows them when the toggle is on". The model itself is unchanged. See the follow up in [aar_2026-11-30_ratings_scouting_merge_and_nil_study.md](aar_2026-11-30_ratings_scouting_merge_and_nil_study.md). The formulas and constants are under "The mechanics in numbers" below, and the consolidated record is [mechanics_record_2026-11-30.md](mechanics_record_2026-11-30.md).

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
  The line play ratings join their category: pass rush strength with strength and
  conditioning, pass rush technique and run stop with tackling and defense, pass block and
  run block with blocking. (When this was first written the names were guesses; they were
  renamed to the real ones at the merge.)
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
  the other side at half; the special teams coach everyone at 0.6 of a coordinator's reach
  (0.48 in all); a position coach their own group; the kicking coach Zerobacks and Keepers, as the old instruction did.
* `dev_stock.ENABLED = False` restores the old path exactly.

### Wiring (small, local edits)

* `engine/dynasty.py`: the offseason development call goes through
  `dev_stock.develop_team` when enabled; a `dev_stock_ledger` field and `dev_ledger()`
  accessor (old pickled saves get an empty ledger); the ledger is pruned to current players
  and is written to and read from the JSON save.
* `stats_site/router.py`: the player page, recruit profile, my team portal page and the
  dynasty hub's portal and recruiting board use the estimates. The hub's portal list is
  ordered by the estimate, not the true overall. (Superseded: these pages now show real
  ratings unless the scout toggle is on. See the note at the top.)
* Templates: `college/player.html` shows "Scouted ratings" with your staff and ViperScout
  side by side and potential as a range for players you do not coach, and a development
  line ("Last offseason your staff taught reading the game (+2), ball skills (+1).
  Development stock left: some.") for your own players. `recruiting/recruit_profile.html`
  shows both reports. `my_team/portal.html` shows estimates, a ViperScout overall column
  and a note.
* README: Scouting and Player development paragraphs in the coaching section.

## The mechanics in numbers

Added in the evening audit of 30 November, read from the code as it stands.

### Scouting fog (`engine/scouting.py`)

1. **Fog.** `player_fog` draws a whole number from `FOG_RANGE` (4 to 16 rating points) once per
   player, from a stream keyed `vb-fog-v1:fog:{player id}`.
2. **Staff quality**, 0 to 1. A coach rating of 25 to 95 becomes `unit = (rating - 25) / 70`.
   `quality = HEAD_WEIGHT * unit(head coach recruiting) + (1 - HEAD_WEIGHT) * pos`, with
   `HEAD_WEIGHT` 0.6. `pos` is the mean of the position coach's recruiting and development
   units, times 0.8 when a coordinator is covering the group. A missing head coach or
   position coach counts as 0.3.
3. **Error scale.** `scale = 1 - (1 - SCALE_BEST) * quality` with `SCALE_BEST` 0.30, so quality
   1 leaves 30 percent of the fog and quality 0 leaves all of it. ViperScout is a fixed
   `SERVICE_QUALITY` of 0.45, which is a scale of 0.685. Your own staff's scale is then
   multiplied by `SCOUT_LEVEL_SCALE` for a recruit: none 1.0, basic 0.8, full 0.5.
4. **Report.** `err = fog * scale`. A stream keyed `vb-fog-v1:report:{season}:{source}:{player id}`
   draws one lean for the whole player from `-0.4` to `0.4`, then for each rating a draw from
   `-0.6` to `0.6`. The shown rating is `true + u * err`, where `u` is the lean plus the draw
   held to `-1` to 1, rounded and held to 10 to 99. So no shown rating is ever further from
   the truth than `err`. The source is `service` or `team:{your program}`.
5. **Overall** on a report is the ordinary position weighted overall worked out from the
   blurred ratings.
6. **Potential.** `center = true stars + draw(-1, 1) * err / 10`; `half = 0.5 + err / 14`; the
   range runs from `floor(center - half + 0.5)` to `ceil(center + half - 0.5)`, held to 1 to 5.
7. **Exact views.** Your own roster, and any view with no human program, get the true numbers.

Worked sizes: the worst case for your own staff is 16 points (highest fog, quality 0). An
elite staff on the same player is 4.8, and 2.4 after a full visit on a recruit. ViperScout on
that player is about 11.

Nothing is stored and nothing draws from the game's dice. The same season, source and
player always give the same report. The accuracy of reports was not measured on a league.

### Development stock (`engine/dev_stock.py`)

**The player's hidden profile** (`latent_profile`, stream `vb-devstock-v1:profile:{player id}`):

* Work ethic: `ETHIC_DRAW_W` (0.55) times a Beta(2.2, 2.0) draw, plus 0.45 times her
  coachability rating as a unit.
* Trainability per category: a uniform draw raised to `TRAIN_SKEW` (1.6), so most players
  are modest and a few are very trainable.
* Coachability per category: half her work ethic, half a Beta(2, 2) draw.
* `rho`, the share of headroom the stock can fund: uniform inside `STOCK_REALISE`, 0.60 to 1.00.
* A jitter per rating, standard deviation `TRAIN_JITTER` (1.0).

**Ceilings and the stock** (`headroom`, `new_ledger`):

* Trainable headroom on one rating:
  `trainability * TRAIN_SPAN * sqrt((99 - natural value) / 89) + jitter`, never below zero,
  with `TRAIN_SPAN` 44. It is pinned the first time the player is seen.
* Stock total: `NATURAL_PER_YEAR * 4 + rho * sum of the headrooms`, with `NATURAL_PER_YEAR` 15.
* A player first seen part way through college starts with `15 * years already played` spent.
* Each offseason the raw points natural growth added are charged to the stock first.

**One coach's offer in one category** (`season_offers`):

`offer = TEACH_RATE * reach * d * intensity * fit * coachability * ethic_term * reps * bond`

| Term | Value |
|---|---|
| `TEACH_RATE` | 85 raw points |
| `reach` | head coach 1.0 (`HEAD_W`); coordinator 0.8 (`COORD_W`) on her side of the ball, 0.4 on the other (`OFF_SIDE` 0.5); special teams coach 0.48 (`COORD_W` times `STC_REACH` 0.6); position coach 0.8 (`POS_W`) for her own group; kicking coach 0.8 for Zerobacks and Keepers |
| `d` | teaching quality: `q` is the coach's governing ratings as a weighted unit (`GOVERNING`), `d = ((q - 0.20) / 0.70) ** 1.3` held to 0 to 1 (`D_FLOOR`, `D_SPAN`, `D_CURVE`). A program changer head coach teaches at no less than 0.75 (`PROGRAM_CHANGER_D`) |
| `intensity` | the coach's portfolio weight for the category (`PORTFOLIO`), 0.3 to 1.0. A head coach adds 0.4 in ball skills, defense or kicking by her affinity, or 0.3 in movement when balanced (`HC_LEAN`) |
| `fit` | a fixed draw per player, coach and category inside `FIT_BAND`, 0.6 to 1.3 |
| `ethic_term` | `ETHIC_FLOOR + (1 - ETHIC_FLOOR) * ethic`, with `ETHIC_FLOOR` 0.3 |
| `reps` | `REPS_FLOOR + (1 - REPS_FLOOR) * min(1, games / GAMES_FULL)`, with `REPS_FLOOR` 0.25 and `GAMES_FULL` 8 |
| `bond` | `0.85 + 0.30 * unit(head coach leadership)`, plus a fixed jitter of up to 0.04 either way per player and coach, times the mentor multiplier, held inside `BOND_BAND` 0.85 to 1.15 |

The offer only exists if a seeded check says the teaching took: chance
`SUCCESS[0] + SUCCESS[1] * coachability * ethic_term`, which is 0.35 to 0.90. Offers in the
same category are sorted largest first and weighted by `OVERLAP`: 1.0, 0.25, 0.10, 0.05.

**Spending the offers** (`allocate`, `coach_player`). Categories are served largest offer
first. Inside a category the points are shared by the room each rating has. Limits:

* `ATTR_RATE`: 5 coached points on one rating in a season.
* `SEASON_RAW_CAP`: 24 coached raw points in a season.
* `SEASON_OVR_CAP`: 3.0 coached overall points in a season (raw points times the rating's
  share of her position overall).
* The pinned ceiling for the rating, the stock left, and 99.
* Fractions are rounded up or down by a seeded draw, so only whole points land.

**Streams.** All keyed on `vb-devstock-v1`: `profile:{player}`, `took:{player}:{coach}:{category}:{season}`,
`fit:{player}:{coach}:{category}`, `bond:{player}:{head coach}`, `round:{player}:{season}`. The
natural growth step still uses the offseason generator it always used.

**The word on the player page** (`stock_word`): plenty with half or more of the stock left,
some with a fifth or more, little above 2 percent, none below that.

The strength and conditioning coach was added to this module later the same day as a
separate pass with its own limits. See
[aar_2026-11-30_nil_general_manager_and_sc.md](aar_2026-11-30_nil_general_manager_and_sc.md).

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
  recruiting and portal pages are fogged as asked. (Superseded: real ratings are now the
  default everywhere, and only the player, recruit and portal pages have the scout toggle.)
* The season only "run it back" path in `api/main.py` has no staff and still uses natural
  growth only.
* Done at the merge: the line play ratings are mapped by their real names
  (`pass_rush_technique`, `pass_rush_strength`, `run_stop`, `pass_block`, `run_block`) in
  `CATEGORIES` in `engine/dev_stock.py` and `FRONT_ATTRS` in `engine/scouting.py`.
* The calibration uses generated rosters without turnover. A long national save should
  confirm the numbers.
