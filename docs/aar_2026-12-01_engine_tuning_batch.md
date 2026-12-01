# After action record: engine tuning batch (2026-12-01)

## What was asked

The owner asked for eight engine changes, treated as provisional tuning, with tuning values kept in settings, no large simulation study, targeted tests and a small smoke test only. After a source review the owner revised the list. The revised list is what was built:

1. A setting for bonus possessions, off by default. It turns off only the extra possession after an interception of a kick pass or a lateral. Fumbles and turnovers on downs are unchanged either way.
2. Interception returns: no flat cut. The kick lateral path (a lateral intercepted after a kick pass catch) used gauss(35, 18) and ignored the interceptor. Use the ordinary lateral formula there and treat all three paths the same.
3. Dominant receiver coverage inside the existing coordinator monitor, not a second system.
4. A better response to repeated successful runs inside the existing adjustment, without touching run penetration, front_run_edge or front_run_base.
5. snap_kick_bar_scale from 0.40 to 0.55, and the sixth down value model weighs the snap kick and the place kick each on its own.
6. sack_rate_scale from 1.10 to 0.85. No small rush cap unless the smoke test still showed extreme rates.
7. Procedural fouls at 0.85 of their old rate, one setting.
8. Reconciliation: separate passing and receiving yards, fix fumble paths that credit the kicker without the receiver, team kick pass yards from the receiving counter, and a passing against receiving check in the reconciliation benchmark.

The owner also said there are no past saves to account for, so no save migration was written. A missing setting reads as off.

## What changed

### 1. Bonus possessions are optional

* `engine/game_engine.py`: `V2_ENGINE_CONFIG["bonus_possessions"] = False`. The engine takes a `bonus_possessions` argument; when it is not given the setting above is used. The only place a bonus is granted (a fresh interception with no bonus pending) now also needs the setting on.
* `engine/season.py`: `Season.bonus_possessions` (False), passed to every game the season plays.
* `engine/dynasty.py` and `engine/db.py`: `Dynasty.bonus_possessions` (False), saved and loaded, and copied to each new dynasty season in `api/main.py`.
* `api/main.py`: `CreateSeasonRequest.bonus_possessions` and `CreateDynastyRequest.bonus_possessions`, both False.
* `stats_site/router.py` and the new college season and new dynasty pages: a "Bonus possessions" box, unchecked, that explains the rule.
* README: the bonus possession rule is marked optional and off by default.

### 2. Interception returns

* `engine/game_engine.py`: one helper, `_interception_return_yards`, for all three paths. Return talent comes from the interceptor's speed and agility on every path, then the same live return modifiers (`_turnover_return`: Transition Net and Blanket). Settings, as (base yards, yards per unit of return talent, spread): `int_return_kick_pass` (18, 15, 15), `int_return_lateral` (20, 18, 15), `int_return_kick_lateral` (20, 18, 15, was a flat gauss(35, 18)).
* The interception chances themselves were not changed. None of the three paths had a pursuit term on return yards before, so none was added; the pursuit modifier that shapes the lateral interception chance is as it was.

### 3. Dominant receiver coverage

Inside `_note_offense_result`, the same monitor that watches the last eight kick passes and six runs now also counts each receiver's targets and yards. `defensive_commitments.receiver_focus` decides whether one receiver dominates. The coordinator's extra defender moves toward her with the same adjustment rate (the lag) as the other calls, and starts from nothing again if the focus switches. Each call records `coverage_reason`, for example "extra defender on WB12 after 7 targets for 96 yards". Settings: `dc_receiver_focus_enabled` True, `dc_receiver_focus_min_targets` 4, `dc_receiver_focus_min_yards` 40, `dc_receiver_focus_share` 0.40, `dc_receiver_focus_lead` 1.6, `dc_receiver_focus_cap` 0.25 (share of her completion chance removed at full strength), `dc_receiver_focus_yac_cut` 0.25, `dc_receiver_focus_others_bump` 0.03.

Check in 40 coached games: while the focus was on, kick passes to the focused receiver completed 54 percent for 6.0 yards a try, against 59 percent and 7.4 yards for the others.

### 4. Run recognition

In the same monitor: `front_target` now takes its thresholds from settings, the run adjustment moves faster than the pass one, the box loads at a lower level, and the coordinator prefers her box packages while the runs keep gaining. Settings (old value in brackets): `dc_run_heat_ypc` 3.5 (4.0), `dc_run_success_yards` 4 (4), `dc_run_success_par` 0.40 (0.5), `dc_run_success_weight` 0.80 (0.5), `dc_run_rate_scale` 1.5 (1.0, capped at 0.60 a play), `dc_front_threshold` 0.05 (0.08), `dc_front_stacked_weight` 3.5 (2.5), `dc_run_counter_package_weight` 2.0 (none). Run play resolution, `run_penetration_enabled`, `front_run_edge` and `front_run_base` are unchanged.

### 5. Kicking

`snap_kick_bar_scale` 0.40 to 0.55. The sixth down value model now values the snap kick and the place kick each on its own (`_scoring_kick_value`) when both are available, next to the punt and going for it. When trailing late, the better kick by the same value is taken. Kick accuracy is unchanged. With the bar at 0.40 and the new model, the kick mix barely moved (767 snap kicks, 746 place kicks in 150 games); the large shift toward place kicks below comes from the 0.55 bar.

### 6. Sacks

`sack_rate_scale` 1.10 to 0.85. `front_rush_exponent` 2.6, `front_rush_par` 0.95 and the per snap caps are unchanged. No small rush cap was added: after the change two man rushes are sacked 8.5 percent of the time and three man rushes 12.2 percent. The three man rate is higher than the four or more rate (11.3 percent), which the owner may want to look at, but it is not extreme.

### 7. Procedural fouls

`procedural_penalty_scale` 0.85 multiplies every foul in the procedural class of `engine/officiating.py`, including the play clock delay of game. Personal fouls, blocking and coverage fouls are unchanged.

### 8. Reconciliation

* Players now carry `game_kick_pass_passing_yards` and `game_kick_pass_receiving_yards`, kept apart even for a player who throws and catches. The old `game_kick_pass_yards` stays as a combined counter for the pages that read it. Bad spots move the new counters with the play.
* Defect fixed: a catch fumbled and recovered by the offense credited the kicker with the kick distance and gave the receiver nothing, though she was credited the catch. She now gets the same yards. Before the fix, 2 of 120 team games had passing yards above receiving yards, both from this path (276 against 270 and 78 against 67).
* Team kick pass yards come from the receiving counter, and the team stats add `kick_pass_passing_yards`. All purpose yards now use receiving yards only; before, a player who kicked passes had her passing yards added to her all purpose yards.
* `scripts/benchmark_boxscore_reconciliation.py` checks passing yards against receiving yards, team kick pass yards against receiving yards, and team passing yards against the players. 30 games: no failures.
* A pindown with no punts is not a defect (missed scoring kicks can also pin) and was left alone.
* Not confirmed or not found: no other path credits a kicker without a receiver; every completion goes through one place.

## Smoke test

150 games through the engine, each team with its real coaching staff (the coordinator monitor only runs for coached teams), seeds 1000 to 1149, matchups from `scripts/benchmark_engine.py` seed 2026. Before is the branch before this work (bonus possessions were always on then); after is the end of this work with bonus possessions off.

| Measure | Before | After |
| --- | --- | --- |
| Interception return touchdowns per game | 0.733 | 0.600 |
| Return touchdowns per interception | 0.207 | 0.168 |
| Kick pass path: interceptions, touchdowns, rate | 233, 39, 0.167 | 263, 37, 0.141 |
| Lateral path | 148, 29, 0.196 | 151, 36, 0.238 |
| Kick lateral path | 150, 42, 0.280 | 122, 17, 0.139 |
| Sacks per team game | 2.86 | 2.54 |
| Sack rate per kick pass | 0.125 | 0.102 |
| Sack rate with 2, 3, 4 or more rushers | 0.118, 0.147, 0.120 | 0.085, 0.122, 0.113 |
| Procedural penalties per game | 7.99 | 6.63 |
| All penalties per game | 15.15 | 14.20 |
| Snap kicks, place kicks, punts | 760, 739, 338 | 396, 971, 322 |
| Top receiver's share of team receiving yards | 0.428 | 0.418 |
| Run stuff rate (runs for zero or less) | 0.243 | 0.251 |
| Points per game (both teams) | 76.4 | 76.6 |
| Bonus possessions | 308 | 0 |
| Plays with a coverage reason | 0 | 4,161 |
| Plays with a box loaded reason | 7,228 | 11,841 |

With bonus possessions turned on, 40 games gave 98 bonus possessions; with them off, none.

The path rates are small samples (about 120 to 260 interceptions a path) and moved a lot from run to run while the work went on: the kick lateral rate read 0.21 to 0.24 in runs after the return change and 0.14 here. Read them as a direction, not a measurement.

## Tests run

Targeted only: `tests/test_engine_tuning_batch.py` and `tests/test_bonus_possession_toggle.py` (new), and the existing box score ledger, box score credit, CCH-03 and CCH-04 reconciliation, lazy box scores, discipline box score, snap participation, officiating, player discipline, formations, front ratings, defensive losses, pressure calls, defensive tactics, defensive package preferences, coach tactics (defense and game play), midgame calls, punting, offensive concepts, kick accuracy, live kickers, delta playbook, reproducibility, rules doc, root opens stats and NiceGUI frozen tests. All pass. The new college season and new dynasty pages render with the box, and a dynasty created with it on keeps the setting through its save.

## Commits

One commit per item on the worktree branch; items 3 and 4 share one commit because they change the same monitor.
