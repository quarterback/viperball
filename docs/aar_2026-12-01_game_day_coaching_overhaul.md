# AAR: Game day coaching overhaul

Date: 2026-12-01

## What was asked

Give the head coach real game management. She sets a strategic objective, hears her assistants and makes the big calls; coordinators keep their play calling. Use the existing coaching attributes, personalities, experience, delegation and management ratings, with no new rating system, no coaching bonuses to yards or scoring, and no interface changes. Repair victory formation, timeouts, scheme resets, late downs, late game scoring, lead protection, comebacks, the end of the half and in game adaptation. Targeted unit tests and minimal smoke testing.

## What was built

A new module, `engine/game_management.py`, holds one `GameManager` per game. The engine creates it at kickoff when `game_management_enabled` is on (the default) and asks it for decisions. Every play still resolves through the existing engine. Tuning lives in `GM_CONFIG`.

- **Reading the staff.** One profile per team from the existing cards: game management and delegation from the head coach's management record, clock management from the game day modifiers, instincts, composure, leadership, and the adaptability, stubbornness, risk tolerance, aggression and late down aggression sliders. Each coordinator's advice quality comes from her instincts, composure, years calling that unit and readiness for the role. The S&C coach's line play, fitness and physio come from her front office card. With no card, the staff's rotations rating stands in at about average.
- **Live objectives.** Thirteen objectives, from the normal game plan to damage limitation, chosen each snap from score, clock, possessions left and who has the ball. Instincts decide how soon the coach acts on a change; adaptability and stubbornness decide how readily she leaves the game plan. The objective tilts the existing play family, defensive alignment and special teams choices through the same path the pregame program objective used (`_program_choice_bias`), and sets the pace between snaps in place of the old flat three minute rule.
- **Victory formation.** The fixed 50 second rule is gone. A team kneels when its remaining downs, the opponent's timeouts, whether the clock is running and the three minute warning add up to running out the game. A kneel now burns 2 to 4 seconds on a stopped clock and 35 to 40 on a running one. A team deep in its own end kneels out the first half the same way.
- **Timeouts.** Requests now compete: clock stops, scheme reset, momentum stop, icing, recovery (asked by the S&C coach) and regrouping. The head coach weighs each request's gain against what keeping the timeout is worth, read with her own clock management. The defect where the defensive reserve used the offense's clock management is fixed in both the new path and the old one. A clock stop is only asked for on a running clock.
- **Clock defect found and fixed.** A team timeout did not stop the clock: the next snap still burned the full play clock, so clock stopping timeouts saved no time. With game management on, a timeout (and the defense's timeout after a kneel) now stops the clock until the next snap.
- **Scheme resets.** A scheme reset or regrouping timeout moves the offense off the family that has been failing for three snaps, and after a sack it calls fewer kick passes. A momentum stop gives the defensive coordinator one extra step of adjustment.
- **Late downs.** On 6th down, going for it, the snap kick, the field goal and the punt are each valued in the existing value model (`_sixth_down_value_choice`); the old shortcut that took any kick when trailing in the fourth is gone. Late in the game the head coach blends in each option's chance to win, from a small model of possessions left, points per possession from the start spot (`punting.drive_value`) and the opponent's Delta restart after a score. The OC's conversion estimate and the STC's kick estimate carry errors that shrink with experience; the head coach's judgment, composure, risk tolerance and late down aggression shape the final call. Kick futility now comes from possessions left instead of a fixed three minute rule, and on 4th or 5th down late in a half the team kicks at once if the clock will run out before 6th down.
- **Adaptation.** The defensive coordinator's adjustment rate scales with her experience and the head coach's openness to change; she backs off a pressure lean that is getting no sacks against a hot offense; she shadows a receiver who is taking over the game with her best cover player through the existing marking used by the Triangle and two. The OC leans away from a loaded box or a rush that is getting home, and feeds a receiver who keeps winning.
- **S&C on game day.** She runs routine offensive line, defensive line and two way rotations; she recommends riding the best players on a decisive late possession, which the head coach approves; she sets how hard Seagulls work on the line. Seasons now carry `sc_coaches` and pass each program's S&C card to the engine (`home_sc`, `away_sc`), set from the dynasty when a season starts and when the human hires one.
- **Challenges.** The head coach weighs the leverage of the ruling against keeping the challenge.
- **Diagnostics.** The game result carries `game_management`: objective counts and changes, decision counts and a short decision log. Nothing on the site reads it.

## Measured

Smoke runs only, as asked. 60 benchmark matchups with generated staffs, the same seeds with game management off and on:

| | Off | On |
|---|---|---|
| Points per game | 79.4 | 76.0 |
| Drives per game | 23.5 | 23.2 |
| Plays per game | 161.5 | 161.7 |
| Kneels per game | 0.85 | 4.5 |
| Clock stop timeouts per game | 2.2 | 4.4 |
| Scheme reset timeouts per game | 4.2 | 3.0 |
| 6th down punts per game | 2.05 | 2.5 |

In 30 games checked play by play, every kneel ran out its half or game; none handed the ball back with time left. Kneels went up because six downs against no timeouts can run off about four minutes.

## Tests

`tests/test_game_management.py`, 17 tests: staff reading, victory formation against downs, timeouts and clock status, kneel clock, each team's own reserve, the legacy reserve fix, clock stops only on a running clock, late objectives, objective bias bounds, win chance direction, kick futility, 6th down choices late, scheme reset adjustment, receiver shadow, S&C rotations, and a full game with the system on and off.

The full suite was run once before these changes (598 passed) and once after (597 passed, 1 failed). Two existing tests in `tests/test_offensive_concepts.py` were changed:

- `test_paired_drive_changes_calls_against_observed_fronts` needs rare events in one seeded game; it now switches game management off, the same way it already switched off midgame calls and side learning.
- `test_corner_chase_dispatches_through_the_sixth_down_decision` asserted the old rule that a trailing team never punts in the fourth, even with ten minutes left. It now asserts no punt when trailing with 45 seconds left.

The owner asked not to run the full suite again, so the final full run was stopped. The targeted files passed.

## Rules record

README: the 6th down rule, the futile kick rule, the S&C coach's game day role, and a new Game day management entry under Coaching Staffs and Team Installation.

## Open

- No calibration was done, by request. The `GM_CONFIG` values are first settings.
- Without the S&C card (exhibitions, old season saves) the line coach is an average stand in until the next season start passes cards in.
- With game management off, the old timeout clock defect remains, so that setting stays a true control.

## Follow up: victory formation as a terminal action

The owner judged that kneeling out up to four minutes was wrong: victory formation should end a game, not consume it. Changes:

- **Eligibility.** A kneel is allowed only once the clock is under 25 seconds or under the play clock, whichever is lower (`kneel_max_seconds` in `GM_CONFIG`), and only when downs, opponent timeouts and clock status still show the kneels finish the game. The clock calculations and the rest of the clock management are unchanged.
- **Clock management before that.** The consume clock and close out objectives keep the deliberate pace and conservative, secure calls.
- **Defensive countermeasures.** A trailing defense facing a clock burning offense reads it (`clock_burn_read`, from its coordinator's experience and the head coach's instincts), loads the box through the existing front adjustment (`effective_front`, up to `burn_front` 0.22), leans to stacked and aggressive fronts, and uses its timeouts on a running clock as before.
- **Offensive countermeasures.** Against a stacked box while protecting a lead, the OC leans to counters, draws and edge runs and away from dives and power, without putting the ball in the air.
- **Goal line.** A leading carrier goes down at the 1 only when the next snap is the final kneel. A brief idea of a trailing defense letting a score in was removed before commit; it was not asked for.
- **Bonus possessions (PR #445 makes them optional, off by default).** Coaches read `bonus_possessions_enabled` when the engine has it (an engine without it always had the rule on). A pending bonus counts as one more drive in the possession read; with the rule on, a team protecting the ball avoids kick passes, laterals and trick plays more (`bonus_turnover_weight` 1.35), and a trailing defense hunting a turnover leans a little more aggressive.

Smoke run, 30 games: kneels fell from about 4.5 to 1.2 a game, every kneel ended its half or game, points about 81 a game. Targeted tests: `tests/test_game_management.py` (21) and `tests/test_offensive_concepts.py` pass. The full suite was not run, at the owner's request.

PR #445 changes the same 6th down function (`_sixth_down_value_choice`, its own `_scoring_kick_value`) and adds receiver coverage inside the coordinator monitor. Whichever merges second needs those two places reconciled: keep #445's kick values and route the choice through `GameManager.sixth_down`, and keep one receiver focus (the #445 monitor) with this shadow mark as its marking.

## Merge with PR #445

PR #445 (engine tuning batch) and then the discount and interception mark rule reached main first, so this branch merged main.

- **6th down.** One kick formula: #445's `_scoring_kick_value` values every kick. With game management on, the list of viable kicks (`_sixth_down_kicks`) feeds that formula and the head coach makes the call through `GameManager.sixth_down`, which still blends in the chance to win late. With it off, #445's path is untouched, including its rule that a trailing team in the fourth takes the better kick. The merged signature takes both #445's `dk_ok` and `pk_ok` and this branch's `alternatives`; without that, the auto merged call would have crashed on the path with game management off.
- **Dominant receivers.** #445 added an extra defender on a dominant receiver inside the coordinator monitor (`_cover_focus`). That is now the only coverage system. This branch's shadow mark through the Triangle and two marking was removed so the defense does not answer the same receiver twice. The offensive coordinator reads `_cover_focus` and looks to other receivers when an extra defender is on her.
- **Box threshold.** The offensive counters and the clock burn countermeasures read #445's `dc_front_threshold` (0.05) instead of their own 0.08.
- **Constructor.** The engine takes `bonus_possessions` from #445 and `home_sc` and `away_sc` from this branch.
- **README.** The 6th down rule keeps #445's sentence on weighing each kick and replaces "a trailing team never punts" with the chance to win rule.
- **Discounts and marks.** Interception returns for a touchdown now score 6 and an interceptor may mark for a free kick. No coaching change was needed here: the possession model works from drive values, and marks never earn a bonus possession, which `bonus_pending` already reflects.
