# After action record: the Discount and Interception Mark Rule (2026-12-01)

## What was asked

The owner felt interceptions were returned for touchdowns far too often. Players are slower than that, and the field is well covered, closer to Australian rules, where a player who takes the ball marks it and has a shot at goal. The rules committee decided:

1. An interception returned for a touchdown is a **discount**, worth 6 points (it was 9). The short form is DTD.
2. Returns are shorter, with more pursuit and containment, so discounts are rare. Interception frequency is not changed.
3. The intercepting player may instead **mark** the ball and take a **free kick**: an unopposed snap kick worth 5, taken by the player who marked, with the normal snap kick distance, angle, skill and weather and no rush or block. No place kick option and no substitute kicker. Made or missed, her team keeps the ball at its Delta spot, counted after the kick's points. A miss is a dead ball: no return, no pindown, no further turnover.
4. Marks are always on. The bonus possession setting (off by default) does not govern them, and a marked interception never earns a bonus possession.
5. The player decides at once, with no sideline conference, from her kicking, awareness, composure, speed, nearby defenders and field position. The special teams coordinator sets how readily to mark at a distance; the head coach sets risk tolerance with the score and time. The decision weighs the expected points of marking against playing on.
6. Every word users see says discount; the scoring reconciliation lists discounts and interception free kicks as their own lines; players get marks, free kick attempts and makes.

There are no past saves to support.

## The rules as built

| Outcome | Points | Next possession |
|---|---|---|
| Returned short of goal | 0 | Intercepting team at the end of the return |
| Discount (DTD) | 6 | The other team at its Delta spot |
| Mark, free kick made | 5 | Intercepting team at its Delta spot after the 5 points |
| Mark, free kick missed | 0 | Intercepting team at its Delta spot |

**The decision** (`_interception_mark_choice` in `engine/game_engine.py`). No mark from farther than 60 yards of kick distance (yards to goal plus 10). Otherwise:

* Marking is worth: make chance times (5 plus the drive value from the Delta spot after a make), plus the miss chance times the drive value from the Delta spot as it stands, less the value of the other team's following drive. Drive values are the engine's fitted table, `punting.DRIVE_VALUE`.
* Playing on is worth the drive value at the spot where she expects the return to end, less the same following drive; or, if she sees a clear run to goal, 6 less the other team's drive from its Delta spot.
* What she sees: the usual return for her (base, plus her speed and agility, after the chase) moved toward the real return in front of her by her read. Her read is 0.35 plus half her awareness (scaled 20 to 90) plus 0.15 of her team's composure (100 is neutral), between 0.1 and 1. A poor read also adds noise to her choice.
* The special teams coordinator's kicking preference adds points to marking: 3.0 for an ordinary coordinator plus 1.0 per unit of her field position bias (a careful one banks points), in full out to 40 yards and fading to nothing at 60. It does not apply when she sees a clear run to goal.
* The head coach's risk tolerance adds 1.5 points per unit above 1.0 to playing on, doubled late in a game (last five minutes or overtime) the team trails by more than 5. Leading late adds 0.5 to marking.

Why the coordinator lean is needed: by the engine's fitted drive values, a possession at the end of a return near goal is worth 2 to 3 points more than a free kick and a restart at the Delta spot for a typical defender at 20 to 40 yards (the drive value rises from about 3.0 at the 20 to 6.9 at the opponent's 15). With no lean, the expected points rule marked under 1 percent of interceptions. With the lean at 3.0, about one interception in five is marked, mostly from 30 to 55 yards; playing on stays the choice for poor kickers, long distances and open fields.

**The free kick** (`_free_kick_chance`, `_interception_mark_play`). The snap kick model (`_drop_kick_success_base`, the angle, the archetype and offensive style accuracy bonus, the weather miss chance) without the pressure miss and without the block roll. Then `kickoff` gives her team the ball at the Delta spot. The play result is `interception_mark`, with a record `interception_mark` (marker, side, distance, make chance, values, made, the Delta spot).

**Returns** (`_interception_return_yards`, `_interception_pursuit`). Same helper on all three paths. The chase: the other team's three fastest players on the field take 15 percent of the return when they are as fast as the interceptor, plus 1.2 percent for each point of speed they have on her, up to 35 percent (a faster interceptor loses less, down to a 10 percent gain). Containment: yards past 18 are kept at 70 percent. Then Transition Net and Blanket as before.

## Settings (V2_ENGINE_CONFIG)

| Setting | Value | Before |
|---|---|---|
| `int_return_kick_pass` | (11, 9, 13) | (18, 15, 15) |
| `int_return_lateral` | (12, 10, 14) | (20, 18, 15) |
| `int_return_kick_lateral` | (12, 10, 14) | (20, 18, 15) |
| `int_return_pursuit` | 0.012 | none |
| `int_return_pursuit_cap` | 0.35 | none |
| `int_return_open_field` | 18 | none |
| `int_return_open_field_keep` | 0.70 | none |
| `discount_points` | 6 | 9 |
| `interception_mark_enabled` | True | none |
| `interception_mark_max_distance` | 60 | none |
| `interception_mark_stc_base` | 3.0 | none |
| `interception_mark_stc_weight` | 1.0 | none |
| `interception_mark_stc_full_distance` | 40 | none |
| `interception_mark_risk_weight` | 1.5 | none |
| `interception_mark_lead_bonus` | 0.5 | none |
| `interception_mark_read_noise` | 1.0 | none |

## What changed

* `engine/game_engine.py`: the settings above; `_delta_spot` (the Delta formula, now shared with `kickoff`); return talent, pursuit and containment helpers; the mark decision, the free kick and the mark play; all three interception paths offer the mark and score a discount as 6; the drive loop ends the drive on a mark, stops the clock, treats it as a turnover for composure and for cancelling a pending bonus, and never grants a bonus for it; player counters `game_marks`, `game_free_kick_attempts`, `game_free_kick_makes`; player stats `discounts`, `marks`, `free_kicks_attempted`, `free_kicks_made`; team stats `discounts`, `interception_marks`, `free_kicks_attempted`, `free_kicks_made` for the intercepting team; the play record carries `interception_mark`; lateral efficiency counts a marked lateral as intercepted.
* `engine/box_score_ledger.py`: methods `discount` (6) and `free_kick` (5). Discounts no longer sit in `return_td`.
* `engine/viperball_metrics.py`, `engine/analytics_events.py`, `stats_site/analytics_portal.py`: the scoring profile, events and the analytics scoring table carry the two methods; turnover margins count marks.
* `engine/play_log.py`: the compact tape keeps the mark (column `im`), so trimmed games still say who marked.
* `engine/box_score.py`: the text box score's scoring table now comes from the ledger, with discounts and free kicks on their own lines.
* `engine/coach_learning.py`, `engine/field_width.py`: marks count as turnovers and stop the ball.
* `stats_site/play_text.py`: "Discount, Team" with "for a discount"; a mark reads "Ann Lee intercepts it, marks the interception and takes a free kick. Her 32 yard free kick is good. Away U keeps the ball at its own 9."
* `stats_site/game_tape.py`: drive label DTD and Int mark; recaps say discounts and interception free kicks.
* `stats_site/game_day.py`: marks count as turnovers in the live feed.
* `stats_site/router.py` and templates (college, pro and WVL game pages, college players and player pages): DTD, MK and FK columns in the defensive box score, season sums, leaders sorts (dtd, marks, fk), the scoring reconciliation lines "Discounts (DTD)" and "Interception free kicks", and the scoring profile lines.
* `scripts/benchmark_boxscore_reconciliation.py`: checks ledger discounts and free kicks against the team line and the players, and marks against free kick attempts.
* README: the scoring table, the Interceptions section with the rule and its table, the bonus possession note and the glossary.

## Smoke test

100 games, fixed matchups from `scripts/benchmark_engine.py` (seed 2026), game seeds 5000 to 5099, no coaching staffs (so every coordinator lean is the ordinary 3.0), bonus possessions off. Before is the branch at `b1ee0d1`.

| Measure | Before | After |
|---|---|---|
| Interceptions per game | 4.26 | 4.16 |
| Kick pass interception rate | 0.0434 | 0.0416 |
| Discounts per game | 0.82 (as 9 point return touchdowns) | 0.18 |
| Discounts per interception | 0.192 | 0.043 |
| Marks and free kicks per game | 0 | 0.79 |
| Marks per interception | 0 | 0.19 |
| Free kick make rate | none | 0.23 |
| Average free kick distance | none | 41.5 yards |
| Snap kicks per game | 2.56 | 2.20 |
| Points per game, both teams | 78.9 | 75.4 |
| Bonus drives (setting off) | 0 | 0 |
| Ledger failures | 0 | 0 |

The interception rate is within run to run noise (about 0.002 on these samples). With bonus possessions on, the new test plays six games and finds no bonus pending after any mark. Reconciliation benchmark, 20 games: no failures, 4 discounts, 28 marks, 3 free kicks made.

## Tests

New: `tests/test_discounts_and_marks.py` (ledger, the mark play and Delta spot, decision limits, no rush on the free kick, shorter returns, full games reconcile with bonus possessions on and no bonus after a mark, play text, tape). Updated: `tests/test_box_score_ledger.py` (discount is 6) and `tests/test_play_text.py` (discount wording). Run and passing: those, `test_engine_tuning_batch`, `test_bonus_possession_toggle`, `test_box_score_credit`, `test_cch03_cch04_reconciliation`, `test_discipline_boxscore`, `test_game_day_pages`, `test_game_tape_faces`, `test_lazy_box_scores`, `test_nicegui_frozen`, `test_root_opens_stats`, `test_rules_doc`, `test_advanced_analytics`. The full suite was not run.

## Left open

* The mark share rests on the coordinator lean of 3.0. The drive value table says playing on is usually worth more; if the owner wants more or fewer marks, `interception_mark_stc_base` is the lever (2.5 gave about a third of in range interceptions marked in a 40 game check, 3.0 about one interception in five overall).
* Free kicks are made about 23 percent of the time because most interceptors are defenders with modest kicking. Kicking now matters for Keepers and defensive backs, but player generation and recruiting do not yet value it for them.
* The player page play list finds plays by the names on the play; the marker is recorded in the mark record, not in the players list, so a mark does not yet show in her own play list.
* Blocked kick returns, punt returns and missed kick returns still score 9 as touchdowns; the rule covers interceptions only.
* The smoke test ran without coaching staffs; with real staffs the coordinator's field position bias moves the lean by up to half a point either way.


## Follow up: every return touchdown is a discount

The owner ruled that all returned touchdowns are discounts. Punt returns, returned missed snap kicks and blocked kicks returned all the way now score 6 points (`discount_points`) instead of 9, with the play text saying "for a DISCOUNT". The scoring ledger books all of them as discounts (`box_score_ledger`), the team and player discount totals add punt, kick and blocked kick return touchdowns (a new `game_blocked_kick_return_tds` counter credits the blocker), and two ledger tests were updated to the 6 point value. The README scoring table, the kicking, punt return and blocked kick rules and the glossary say so. Checked: the scoring, ledger, play text, reconciliation and credit tests pass (47), and the reconciliation benchmark over 20 games has no failures.

## Follow up: marks on player pages

The owner asked for marks on player pages as free kick attempts and made. The player page's Kicking section now shows "Interception free kicks: made of attempted" for any player who has taken one, even a defender with no other kicks, and the Defense section shows her marks and discounts even without a tackle. Her play list now includes the plays where she marked an interception (the marker is named in the mark record, which the play list did not read before); a made free kick files under scores, a missed one under kicks. Checked on a fresh season after two weeks: a defender with one mark shows "Interception free kicks 0 of 1", "Interception marks 1", and the mark in her plays.


## Follow up: defensive kicking and the mark decision

### What was asked

The owner asked for two things, keeping the free kick make rate near 23 percent and without raising kicking accuracy:

1. Develop defensive kicking through how players are generated, developed and recruited. Kicking is the Zeroback's primary skill, a significant secondary skill for a Keeper, a valuable secondary skill for a defensive back, archetype dependent for Vipers and flankers, and an occasional lineman specialty. Add the ball playing Keeper (coverage, interceptions and kicking). Let the special teams coordinator help develop these players, and let recruiting value kicking at those positions. League kicking should rise for the specialists, not across the board.
2. Make the mark decision depend more on the chance of being tackled at once, her kicking, the score and the Delta restart, fatigue and time left, and coaching philosophy, and lean less on the flat 3 point preference, keeping it as a setting.

### Positions as built

Viperball has no separate defensive back position. The Viper and the flankers (Halfback, Wingback, Slotback) play defensive back from the midfield line. Here a Viper or flanker "plays defensive back" when her defensive back skills (`position_fit` profile: tackling, speed, awareness, agility) are at least her skills in her own group; about 42 percent of them do.

### Defensive kicking (`engine/kicking_specialists.py`)

One table says how much kicking matters, from 0 to 1:

| Player | Importance |
|---|---|
| Zeroback | 1.0 (no specialty roll; the generation offsets already make her the kicker) |
| Keeper | 0.6; ball playing Keeper 1.0 |
| Viper or flanker who plays defensive back | 0.35 |
| Viper by archetype | Hybrid 0.3, Receiving and Decoy 0.1, Power 0.05 |
| Flanker by archetype | Diving Wing 0.35, Reliable 0.2, Power 0.1, Speed and Elusive 0.05 |
| Lineman | 0.05 |

* **Generation.** Every new player, from the opening rosters (`scripts/generate_rosters.generate_player_attributes`, also used for fresh teams and dynasty walk ons) and from `talent.roll_stats` (recruits, high school players, portal players), may be a kicking specialist with a chance of `SPECIALTY_RATE` 0.4 times her importance. A specialist gains about 10 points (sd 3) on kicking and kick accuracy and 7 on kick power. The draw is seeded from her own rolled ratings, not from the generator's stream, so no other roll moved: every seed rolls the same players as before, apart from the specialists' kicking.
* **The ball playing Keeper** (`game_engine.assign_archetype`). Kicking and kick accuracy average at least 45 (old scale 77.5) and at least her tackling; awareness and hands average at least 35. No kick accuracy bonus. The roster generator's own archetype label uses the same rule.
* **The overall.** A Keeper's overall weights: kicking 0.6 to 0.8, kick accuracy 0.4 to 0.6, kick power 0.4 to 0.5.
* **Teaching** (`dev_stock.reach`). The special teams coordinator reaches every Keeper, and every defensive back with kicking of 40 or more (`STC_EYE`), with a full coordinator's voice (`STC_KEEPER_REACH`, `STC_BACK_REACH` 1.0, against the ordinary 0.6). Her portfolio is unchanged (kicking 1.0, movement 0.3), so the extra teaching lands mostly in kicking.
* **Recruiting.** `recruit_kicking_fit`: (her kicking mean less her other ratings' mean) over 30, from 0 to 1, times her importance, times `RECRUIT_KICK_FIT` 0.10, added to the CPU board's fit in `recruiting.auto_recruit_team` and to `program_policy.portal_preference`. Zerobacks are left to the overall.

### The mark decision (`_interception_mark_choice`)

The drive value comparison is the same. On top of it:

| Factor | How | Setting |
|---|---|---|
| Tackled at once | chance = 0.30 + 0.02 per point the chasers are faster than her, less 0.01 per point of agility over 35, moved by her read toward 1 when the return in front of her is 4 yards or less (toward 0 when longer); points to marking = 1.5 times that | `interception_mark_tackle_weight` 1.5, `_tackle_base` 0.30, `_tackle_speed` 0.02, `_tackle_agility` 0.01, `_tackle_yards` 4 |
| Her kicking | 3.0 times (make chance less 0.22) | `interception_mark_kick_weight` 3.0, `_kick_pivot` 0.22 |
| Score and Delta restart | 1.5 times (drive value from her Delta spot less drive value from the 20): positive trailing, negative leading | `interception_mark_delta_weight` 1.5 |
| Fatigue | 2.0 times (1 less her energy share) | `interception_mark_fatigue_weight` 2.0 |
| Clock | last 240 seconds of a half: every drive value scaled by time left over 240, never below 0.3 | `interception_mark_late_seconds` 240, `_late_floor` 0.3 |
| Special teams coordinator | 1.5 flat, plus 2.0 per unit of field position bias, less 1.5 per unit of return aggression (each between minus 0.5 and 0.5) | `interception_mark_stc_base` 3.0 to 1.5, `_stc_weight` 1.0 to 2.0, `_stc_return_weight` 1.5 (new) |
| Head coach | 2.0 per unit of risk tolerance above 1.0 to playing on, doubled late trailing by more than 5 | `interception_mark_risk_weight` 1.5 to 2.0 |

A clear run to goal still drops the coordinator lean, and now the tackle lean too. Every factor lands in the mark record (`tackle_risk`, `tackle_lean`, `kick_lean`, `delta_lean`, `fatigue_lean`, `clock`, `score_diff`).

### Smoke test

A fresh league from `scripts/benchmark_engine.build_matchups` (seed 2026, 205 teams), 30 games (seeds 7000 to 7029), no coaching staffs. Before is `ff2d370`.

Kicking in the fresh league (kicking, kick accuracy, kick power):

| Group | Before | After |
|---|---|---|
| Keepers (615) | 36.4, 35.8, 35.8 | 39.5, 38.9, 38.1 |
| Vipers and flankers (3,075) | 35.0, 34.8, 34.7 | 36.1, 35.9, 35.5 |
| Linemen (3,075) | 32.0, 32.6, 32.3 | 32.3, 32.8, 32.5 |
| Zerobacks (615) | 40.4, 38.5, 38.3 | 40.4, 38.5, 38.3 |
| Ball playing Keepers, share of Keepers | 11.7 percent by ratings alone | 15.8 percent |

Marks, 30 games:

| Measure | Before | After |
|---|---|---|
| Interceptions per game | 3.63 | 4.33 |
| Marks per game | 0.73 | 0.77 |
| Marks per interception | 0.202 | 0.177 |
| Free kicks made | 8 of 22 (36 percent) | 8 of 23 (35 percent) |
| Mean make chance when she marked | 0.221 | 0.206 |
| Leading: marks of interceptions | 14 of 70 (20 percent) | 9 of 74 (12 percent) |
| Tied | 4 of 10 | 3 of 10 |
| Trailing: marks of interceptions | 4 of 29 (14 percent) | 11 of 46 (24 percent) |

Thirty games give only about 22 free kicks, so the made share swings by 10 points either way from run to run; the mean make chance at the moment she marks is the steadier measure, and it stayed near 0.22. With the specialists alone (before the decision change) it was 0.223. As a check of the make rate, one 100 game run of the same kind gave 17 of 74 free kicks made (23 percent, mean chance 0.228; before 21 of 94, 22 percent, mean chance 0.195), 0.74 marks per game (before 0.94), and marks on 11 percent of interceptions by leading teams and 30 percent by trailing teams (before 21 and 31). The games are not the same games before and after (different rosters and decisions change everything after the first mark), which is why interceptions per game differ.

### Tests

New: `tests/test_defensive_kicking.py` (specialists raise kicking for Keepers and not for linemen or Zerobacks, the specialty draw moves no other roll, the ball playing Keeper rule and no accuracy bonus, the importance table and Keeper overall weights, the coordinator's reach, the recruiting fit) and `test_mark_decision_weighs_the_situation` in `tests/test_discounts_and_marks.py`. Run and passing: those, `test_engine_tuning_batch`, `test_talent_ladder`, `test_scouting_dev_stock`, `test_program_policy`, `test_motivation`, `test_kick_accuracy`, `test_dynasty_roster_continuity`, `test_coach_tactics`, `test_rules_doc`, `test_root_opens_stats`, `test_nicegui_frozen` (60 in the main batch). The full suite was not run.

### Left open

* The free kick make rate holds near 23 percent because few specialists are on the field at the moment of an interception. As dynasties run, the coordinator's teaching and recruiting will raise kicking for Keepers and defensive backs over seasons; nobody has measured that drift in a long dynasty yet, and the make rate may creep up. `SPECIALTY_RATE`, `STC_EYE` and `RECRUIT_KICK_FIT` are the levers.
* Marks per interception fell a little (about 0.24 to 0.18 in the 100 game check, which had no coaching staffs). With staffs, careful coordinators mark more and aggressive ones less. If the owner wants the old share back, `interception_mark_stc_base` 1.75 to 2.0 would do it.
* The stats site shows the new archetype by name ("Ball playing keeper") wherever archetypes show; there is no page yet that lists kicking specialists or the mark decision's reasons.
* Pro, WVL and international players are generated by their own code and get no specialty roll.
