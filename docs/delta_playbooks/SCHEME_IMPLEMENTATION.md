# Four-unit Delta special teams scheme books

Status: implementation candidate; coefficients uncalibrated. No new possession, scoring, down or manpower rules.

The ST coordinator carries one independently configurable identity per PPO, PPD, PKO and PKD. The program installation record persists the coordinator ID, four scheme IDs and four 0–100 proficiency values. A new coordinator brings stable preferences; explicit saved coach preferences can override the defaults. Continuity grows proficiency; changing a scheme resets its proficiency. Existing OC/DC packages remain available, but STC packages have separate familiarity scaled by delegation and deduplicate shared IDs.

## Catalog

| Unit | Scheme | Primary | Supporting |
| --- | --- | --- | --- |
| PPO | Umbrella | `pp_umbrella` | `pp_five_nine`, `pp_advantage_entry`, `pp_second_shot` |
| PPO | Overload | `pp_overload` | `pp_double_threat`, `pp_advantage_entry`, `pp_rapid_finish` |
| PPO | Five-Nine | `pp_five_nine` | `pp_umbrella`, `pp_compression`, `pp_advantage_entry` |
| PPO | Compression | `pp_compression` | `pp_advantage_entry`, `pp_overload`, `pp_five_nine` |
| PPO | Crossfire | `pp_double_threat` | `pp_overload`, `pp_five_nine`, `pp_second_shot` |
| PPO | Second Wave | `pp_second_shot` | `pp_umbrella`, `pp_five_nine`, `pp_advantage_entry` |
| PPO | Quick Strike | `pp_rapid_finish` | `pp_overload`, `pp_double_threat`, `pp_advantage_entry` |
| PPO | Squeeze | `pp_advantage_entry` | `pp_compression`, `pp_five_nine` |
| PPD | Safety Hunt | `ppd_collapse_interior` | `ppd_deny_twenty`, `ppd_sideline_force` |
| PPD | Full Press | `ppd_contest_exits` | `ppd_sideline_force`, `ppd_deny_twenty` |
| PPD | Boundary Trap | `ppd_sideline_force` | `ppd_show_and_drop`, `ppd_deny_twenty` |
| PPD | Bell Hunt | `ppd_strip_exchange` | `ppd_contest_exits`, `ppd_deny_twenty` |
| PPD | Territorial Lock | `ppd_deny_twenty` | `ppd_sideline_force`, `ppd_show_and_drop`, `ppd_concede_and_tackle` |
| PPD | False Pressure | `ppd_show_and_drop` | `ppd_deny_twenty`, `ppd_sideline_force` |
| PPD | Clock Drain | `ppd_concede_and_tackle` | `ppd_deny_twenty`, `ppd_sideline_force` |
| PKO | Escape | `pko_escape` | `pko_secure_twenty`, `pko_territory_exit` |
| PKO | Secure Twenty | `pko_secure_twenty` | `pko_escape`, `pko_fortress_protect`, `pko_territory_exit` |
| PKO | Territory Exit | `pko_territory_exit` | `pko_escape`, `pko_secure_twenty`, `pko_short_circuit_kicks` |
| PKO | Counterpunch | `pko_counterpunch` | `pko_reversal_counter`, `pko_breakout_edge`, `pko_short_circuit_kicks` |
| PKO | Short Circuit | `pko_short_circuit_kicks` | `pko_escape`, `pko_secure_twenty` |
| PKO | Breakout | `pko_breakout_edge` | `pko_escape`, `pko_counterpunch`, `pko_secure_twenty` |
| PKO | Fortress | `pko_fortress_protect` | `pko_escape`, `pko_secure_twenty`, `pko_territory_exit` |
| PKO | Reversal | `pko_reversal_counter` | `pko_counterpunch`, `pko_short_circuit_kicks`, `pko_escape` |
| PKD | Compact Box | `pk_compact_box` | `pk_goal_line_wall`, `pk_range_denial` |
| PKD | Kicker Diamond | `pk_kicker_diamond` | `pk_late_down_surge`, `pk_range_denial` |
| PKD | Side Lock | `pk_side_lock` | `pk_rotating_shell`, `pk_range_denial` |
| PKD | Rotating Shell | `pk_rotating_shell` | `pk_side_lock`, `pk_range_denial` |
| PKD | Range Denial | `pk_range_denial` | `pk_compact_box`, `pk_rotating_shell` |
| PKD | Goal Line Wall | `pk_goal_line_wall` | `pk_compact_box`, `pk_range_denial` |
| PKD | Late Surge | `pk_late_down_surge` | `pk_rotating_shell`, `pk_kicker_diamond` |
| PKD | Takeaway Trap | `pk_takeaway_trap` | `pk_rotating_shell`, `pk_side_lock` |
| PKD | Shadow | `pkd_kicker_shadow` | `pk_kicker_diamond`, `pk_rotating_shell`, `pk_range_denial` |
| PKD | Funnel | `pkd_interior_funnel` | `pk_compact_box`, `pk_rotating_shell` |
| PKD | Kick Acceptance | `pkd_deny_nine` | `pk_goal_line_wall`, `pk_range_denial` |

All 34 primary packages are executable through existing family weights or the defensive posture, rush, run and kick contests. The possessing team's latched bucket controls both assignments. Hunting is permitted only at a defender lead of 0–5. Kick Acceptance applies only in the last 180 seconds of Q4 when conceding five preserves a nine-point path. Shadow requires an available Rover; Crossfire requires two credible on-field kickers. A scheme's primary can be ineligible while its supporting packages remain in contention. An ordinary call is always available.

The current simulator has no full individual spatial assignment system. Boundary Trap, False Pressure, Funnel and Shadow are coarse contest and coverage commitments. Crossfire alternates eligible kickers by snap parity, not actual left/right geometry. Bell Hunt increases existing fumble exposure modestly; it does not create a turnover or point outside the existing resolver. Clock Drain suppresses explosive contests but does not create a separate clock rule. No recruiting AI, coach career reputation, UI controls, fitted matchup effects, or expected-points attribution are added here. The existing installation data and event fields provide a basis for those follow-ups.

## Verification

Run `python -m engine.playbook_catalog` and `pytest -q tests/test_delta_playbook.py tests/test_delta_schemes.py tests/test_team_installation.py tests/test_defensive_package_preferences.py tests/test_offensive_concepts.py`, then the full suite and matched seeded simulations. Compare scheme calls and outcomes conditional on original Delta bucket and start, score and time. Measure PPO points/drive and kick/TD rates, PPD first downs and net exits, PKO escape/first down/safety/punt exit and PKD scoring and turnover rates. The `delta_schemes_enabled` configuration is a matched-control switch. No simulation calibration is claimed.

The ordinary OC/DC compatibility browser excludes the 14 new STC-only packages; the full catalog still resolves them by stable ID. Territory Exit now adds at most 0.75 points (scaled by installed proficiency and authority) to the existing sixth-down punt value only when not trailing. It never bypasses the head coach's no-punt policy.
