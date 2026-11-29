# Defensive penetration and negative-yardage audit
28 November 2026. Candidate tuning on latest main, after CASE-04 merged (#402, 26f9839). User observed Maine–RPI play finder listing unusually few negative runs. This sample is one game, not a league-wide estimate.

## Findings
- Run contest uses positive power-ratio yardage center, positive-center busts (40% of center), 65% suppression floor, reliable variance compression toward a positive moderate baseline, and final -2 floor. Consequently defensive superiority often means a short gain rather than a backfield stop. Star override may also impose a positive floor if enabled.
- Existing late-down clamp multiplies signed yardage by a range that includes negative values, potentially converting a loss into a gain. Hero-ball defensive keying similarly attenuated negative gains toward zero.
- Run and lateral TFL credit was assigned before late-down clamp and included zero gains. Kick-pass completion yards floor at 1. This PR corrects final run/lateral negative credit, not every historical TFL definition.
- Nov 24 AAR (aar_2026-11-24_rules_drift_sacks_ladder_fastsim.md) records sack reduction from 12.9% to 6.9% of kick passes, with pressure about 32%; three-week season 7.4%. The .55 sack scale was chosen to imitate gridiron rather than establish a Viperball-specific distribution. Current engine still uses .55. Physical rush/protection contest and coverage cost exist.
- Sack resolver clamped new spot to >=1 before testing <=0, making sack safety unreachable. Sack log could also report more loss than actual field movement.

## Candidate implementation
- New bounded penetration branch in actual run resolver before breakaway. Uses current fatigue-adjusted player contest ratings, called front and real attacked channel/box leverage, family exposure. Base probability .075 plus bounded matchup adjustment and family offset; candidate range .015–.25. Loss sampled from zero to two yards at even matchup, up to five with stronger defense. No automatic negative gain based solely on scheme label; correct option reads retain their existing defender selection. Existing normal positive-yard distribution unchanged when branch does not trigger.
- Preserve zero/negative yards through late-down clamp and defensive keying; credit TFL only on final negative ordinary run/lateral resolution. Fumble branches and trick-play TFL accounting are not comprehensively reworked here.
- Candidate sack_rate_scale .75 (vs .55). Resolve same one pressure contest; cap sack threshold by unchanged pressure threshold, so pressure incidence is not deliberately increased and no new sack roll or rusher is introduced.
- Sack spot can reach zero; score safety and restart using existing run-safety possession pattern, credit signed actual yardage. No scoring amounts or Delta formula changes.

## Verification
Added tests/test_defensive_losses.py and scripts/benchmark_defensive_losses.py. Run python -m pytest tests/test_defensive_losses.py followed by existing integrated regression/scoreboard audit. Run PYTHONHASHSEED=0 python scripts/benchmark_defensive_losses.py --games 40 --seed 20261128 for four matched arms: baseline tuning, run-only, sack-only, combined. All arms retain accounting fixes, so baseline is not bit-identical to old main. Use actual staff, installed packages, varied offenses/defenses and weather. Inspect negative, zero, positive and explosive shares by family, defense and down; sack and pressure per kick pass; points, safety, turnovers. Then inspect national season before tuning acceptance. Existing user-supplied play finder is not a representative sample and archived games do not change retroactively.
 
No local checkout or test execution available via connector; tests authored but not run. Candidate probabilities are not validated; do not merge as a calibrated result until integrated checks and full game results are reviewed. Preserve six-down rules and all six scoring channels. No live deployment claim.
