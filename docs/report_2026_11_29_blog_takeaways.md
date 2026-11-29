# Report: blog takeaways — a sport evolved by experiment

November 29, 2026. Basis: `main` snapshot `8df493d` (November 28) and the November 26–28 AARs. Prepared as source material for a post on blog.ronbronson.dev (Sideline Engineering): what was added in the November 26–28 run, and the development philosophy behind it — thousands of playtested games as an evolutionary mechanism, analogous to how real sports (baseball, pesäpallo, gridiron, basketball, volleyball) adapted in response to changes in play.

---

## The story in one line

Real sports got their rules from a century of accidents, deaths, and slow committee corrections. Viperball is doing the same evolution on purpose — in compressed time, with a control group.

## Hunch and receipt

**Hunch:** a sport's rules aren't a design document, they're a fossil record. Every rule in baseball, basketball, gridiron, volleyball, or pesäpallo is a scar from something that broke. The question for an invented sport is whether you can grow those scars faster than history did — without faking them.

**Receipt:** the November 28 kicking counterweight study ([report_2026_11_28_kicking_counterweight.md](report_2026_11_28_kicking_counterweight.md)). The sim's own box scores convicted the snap kick: 89.8% accuracy, 6.59 made per game, 41.8% of all points from kicks. The fix wasn't a number tweak, it was infrastructure — the snap kick repriced as a three-pointer (about 42% from close in for a typical starter, −3 to −7 points per five yards, elite legs dangerous out to 45), real miss physics (strike, weather, and pressure as three independent causes, pressured misses 30 points more likely to come back live), Gaelic H-posts for the field goal (6.5m wide, 2.5m crossbar — wide posts change the make curve, 49%→58% at 55 yards), and punting built as a trained skill with six punt types and a coaching philosophy spectrum. Then 200 paired games, same matchups, same seeds:

| Per game | Before | After |
|---|---|---|
| Points | 106.1 | 85.4 |
| Touchdowns | 5.44 | 6.26 |
| Snap kicks made | 6.59 | 2.13 |
| Snap kick accuracy | 89.8% | 38.2% |
| Points from kicks | 41.8% | 22.9% |
| Points from touchdowns | 46.1% | 65.9% |
| Made field goals vs. made snap kicks | fewer | more |

All four February 2026 calibration targets finally landed in range. And the honest part: **games got no closer.** Average margin went 19.0 → 20.5, games decided by ≤9 points 25% → 24%. The fix made the sport truer, not tighter. A real league office would have called that a failure and quietly reverted it. The AAR just reports it.

## The evolution analogy

Mapping the week onto sports history:

- **The snap kick crash is Viperball's dead-ball era.** Baseball played decades with a mush ball and a spitball before the live-ball era forced the issue. Viperball diagnosed its dead-ball era from box scores and corrected it in one paired 200-game run.
- **The missed-snap-kick turnover study is the rule change that *didn't* happen** ([aar_2026-11-28_snap_kick_turnover_study.md](aar_2026-11-28_snap_kick_turnover_study.md)). The counterfactual — a missed snap kick turns the ball over on any down — ran across three simulated season-slices (~800 games). Almost nothing moves: the free miss props up only ~0.9 kicks a game, and 71% of snap kicks already come on 4th down. Real sports can never run this experiment; they change the rule and argue about it forever. Viperball tested the rule and kept the receipts. Both settings exist in the engine, off by default.
- **The shot clock parallel.** Basketball got the 24-second clock because of a 19–18 game — one pathological night forced a structural fix. Viperball's equivalent is the February 2026 calibration targets (TDs 3–5, snap kicks 0.5–1.5, FGs 1.5–2.5, points 80–120) that took nine months of iterations to all hold at once. The targets are the sport's conscience.
- **Volleyball's rally scoring.** Volleyball switched to rally scoring in 1999 because side-out scoring made matches unwatchably long — a scoring-system change made for spectators, not players. The kicking counterweight is the same kind of move: change what the point values reward (65.9% of points from touchdowns now) and the sport's *shape* changes even though margins don't.
- **Pesäpallo is the patron saint.** Pihkala didn't wait for baseball to evolve into something Finnish — he engineered the divergence on purpose (vertical pitch, zigzag bases). Viperball is pesäpallo with a test suite: deliberate invention, but every invention gets playtested before it's canon.
- **Gridiron's forward pass.** Legalized in 1906 after eighteen deaths in 1905 — the sport changed under moral pressure. Viperball's version is Delta Yards and the penalty structure: rules that exist because the sport decided what it wanted to *test* (completeness across game states) rather than inheriting what 19th-century field position happened to reward.

The punchline: **real sports evolve by anecdote; Viperball evolves by experiment.** With the honest limit — the simulator only tests against its own assumptions. The 19–18 game that forced the shot clock was a human surprise. Nothing in the engine can surprise the engine. That is what the live deployment and long dynasty runs on the development plan are for.

## What shipped in the November 26–28 run

**The kicking counterweight (the headline)**

- Snap kick repriced as a three-pointer with three independent miss causes, tagged by cause in play text and box score ([aar_2026-11-28_snap_kick_misses.md](aar_2026-11-28_snap_kick_misses.md))
- Field goals through Gaelic H-posts, with a `gaelic_posts` toggle for before/after comparison ([aar_2026-11-28_kick_accuracy_and_goal_posts.md](aar_2026-11-28_kick_accuracy_and_goal_posts.md))
- Punting as a trained skill: ~1 in 20 players trained, best punter per team rates 30–99 (median 60), ~1/6 of teams have nobody trained; six punt types (spiral, drop punt, rugby roll out, quick kick, corner punt, pindown try); coaching philosophy from −1 (never punt) to +1 (field position first). Over 600 generated head coaches: 73% by the book, 17% field-position lean, 5% field-position first, 4.5% never punt — and the extremes went 50–50 head to head ([aar_2026-11-28_punting.md](aar_2026-11-28_punting.md))
- Sixth-down decision-making refit from 400 engine games: go/kick/punt shares moved 1.30/0.89/0.95 → 2.09/1.50/1.06

**The field got wider (literally)**

- The ball now carries a lateral spot: NCAA hash spacing, short side/wide side, defensive channels, edge runs priced by side value (5.38 yards per play to the open side vs 4.17 into the loaded side; ~71% of edge runs go wide) ([aar_2026-11-28_field_width.md](aar_2026-11-28_field_width.md))
- Part 2: kick angle from the hash (~5% cost on a 20-yarder), punt returns that pick a side, defenses that learn an offense's side tendencies mid-game after four plays of evidence ([aar_2026-11-28_field_width_part_2.md](aar_2026-11-28_field_width_part_2.md))
- League totals flat (104.95 → 104.92 points per game) — realism without scoring drift
- Bonus receipt: simulation caught a real bug — a tiebreaker bias left the left side a defender short, and offenses drifted to the left hash 35% vs 16–20%. Playtesting as debugging.

**The coaches grew up**

- Opening scripts (Walsh): 3–6 scripted probes, held in urgent situations, and the probe that gained 5+ against a front becomes the answer for that front — 282 of 364 offenses scripted, 254 answers found and used 505 times ([aar_2026-11-28_opening_scripts.md](aar_2026-11-28_opening_scripts.md))
- Midgame play-calling changes (Reid): trailing by 9+ at halftime, a delegating head coach can take the offense over. 36 caller changes in two sim weeks; teams that changed were outscored by 4.0 on average after halftime — the game is honest about desperation moves ([aar_2026-11-28_midgame_play_calling.md](aar_2026-11-28_midgame_play_calling.md))
- Between-series assistant suggestions, taken at a rate set by adaptability vs. stubbornness (1,420 suggested, 610 taken, 421 called, 5.9 yards per)
- Live option reads (Paul Johnson): the Zeroback reads a real committed defender, 79% read right, Zeroback carries up 60% ([aar_2026-11-28_option_read.md](aar_2026-11-28_option_read.md))
- System changes (Saban): a 4+ season coach can flip the side she doesn't specialize in after two straight bottom-40% seasons ([aar_2026-11-28_system_change.md](aar_2026-11-28_system_change.md))
- Program-building: roster horizon, developmental vs. win-now recruiting, transfer-portal fit ranking ([aar_2026-11-27_case04_program_staff.md](aar_2026-11-27_case04_program_staff.md))
- Seagull learning: coaches watch how their Seagulls did and update preference each offseason (capped at 0.03/year, 0.08/career; "copy what beat us" for staffs with none). In one 16-team dynasty, two-Seagull programs went 44% → 56% adoption over four seasons while holdouts sat at ~20%. The meta evolves inside the sim ([aar_2026-11-28_seagull_learning.md](aar_2026-11-28_seagull_learning.md))

**The sport itself changed**

- Rulebook v2.1: Canadian-style motion (everyone can move, the defense can't know who's who), anchored by one fixed point — the Viper jersey ([aar_2026-11-28_formations_motion_seagull.md](aar_2026-11-28_formations_motion_seagull.md))
- The Seagull: a positionless, multi-listed player floating outside the midfield lines, the one line player allowed pre-snap motion; college-only; ~1.7 listed per team per game
- Cape Cod: a lateral-chain hook with a matching defensive trap — first cross-sport defensive answer, with the trap's intended concession explicitly flagged as unproven at sample size ([aar_2026-11-28_cape_cod.md](aar_2026-11-28_cape_cod.md))
- Playbook Cookbook with 2D animated previews; 120 ready-made house books covering all 61 packages; computer teams adopt the least-used book first (package coverage went 32/39 offensive → 39/39) ([aar_2026-11-28_ready_made_playbooks.md](aar_2026-11-28_ready_made_playbooks.md))

## Open threads

- Games are no closer. Delta Yards still isn't a parity machine — it's a completeness audit, and the counterweight didn't change that.
- ~220 field goals from 60+ in a 270-game slice; pindowns still rare (~1 per 7 games); field position still cheap (~0.5 pts from own goal to midfield)
- The Seagull adoption finding is one league, one seed — another seed can trend the other way (the AAR says so itself)
- Merged ≠ calibrated ≠ deployed: [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md) still lists long dynasty validation (VAL-07), browser regression, and live deployment proof (DEP-01/OPS-01) as open

## Suggested post structure

1. Cold open with the receipt: 89.8% → 38.2%. The sport caught itself cheating.
2. The hunch: rules are scars. Real-sport parallels in one breath each — dead ball, shot clock, rally scoring, forward pass, pesäpallo.
3. The week: counterweight study as centerpiece, the turnover counterfactual as the "rule change we didn't make," field width and coaches as connective tissue.
4. The honest paragraph: games no closer, the sim can't surprise itself, deployment is the next fossil layer.
5. Kicker: a sport that playtests itself a thousand times before breakfast is still only as real as its next surprise.
