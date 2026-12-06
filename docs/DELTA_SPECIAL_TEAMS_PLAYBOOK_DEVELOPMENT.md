# Delta special teams: power play and penalty kill playbook development

**Status:** Contributor design brief. Existing engine behavior is identified below; all new schemes, interfaces and numerical tuning are proposals until implemented and tested.

## 1. Commission

Develop team-specific power play (PP) and penalty kill (PK) systems that become permanent parts of the special teams playbook. Each system should express a coaching philosophy, make decisions in recognizable situations, use appropriate personnel, and produce a measurable statistical signature. Different agents may develop competing systems independently. The catalog is open-ended; the examples below are starting points, not a closed list or an assignment to implement them all.

Treat Viperball as an established sport. Design tactics around running, kick passing, snap kicks, territorial control, and the six-down series. Do not import hockey's manpower mechanics. In this subsystem, PP and PK describe Delta restart territory, not extra or missing players.

## 2. Read before designing

- [Delta playbook policy](../engine/delta_playbook.py): eligibility, possession context, defensive commitments, read adjustments and finishing thresholds.
- [Special teams integration AAR](aar_2026-11-24_final_special_teams_integration.md): retained PR #354 implementation, existing five ST schemes, personnel/event attribution, benchmark methodology.
- [ST coordinator AAR](aar_2026-11-24_pr354_special_teams_coordinators.md): saved coordinator preferences, authority and feature flag.
- [DYE metrics](../engine/viperball_metrics.py), [DTW](../engine/dtw.py), [analytics events](../engine/analytics_events.py), [season aggregation](../engine/season.py): existing reporting and attribution contracts.
- [ST benchmark](../scripts/benchmark_special_teams_integrated.py) and [analytics clarity benchmark](../scripts/benchmark_analytics_clarity.py): starting points for regression tests.

Inspect current main, relevant callers and tests before coding. Older rule documents and AARs refer to earlier manpower systems; current Delta possession context is authoritative for this work. Do not assume that a package definition alone proves it is selected in live games.

### Existing contract

`possession_context` classifies a score-restart possession by its applied pending cost: negative = PP, positive = PK, zero = neutral. Other origins start neutral unless the current engine explicitly specifies otherwise. The context latches at possession start and persists across quarters. Keep the original start and cost; do not reclassify a drive as the ball advances or the lead changes. Verify how current engine handles overtime, bonus possessions, penalties, score restarts and possession transitions; preserve those rules.

Existing package IDs in delta_playbook.py:

| Family | IDs (prefix omitted) |
|---|---|
| PP offense, pp_ | advantage_entry, umbrella, overload, double_threat, five_nine, compression, rapid_finish, second_shot |
| PK offense, pko_ | escape, secure_twenty, territory_exit, counterpunch |
| PK defense, pk_ | compact_box, kicker_diamond, side_lock, rotating_shell, range_denial, goal_line_wall, late_down_surge, takeaway_trap |

The existing code has eligibility gates based on field position, down, time, score, recent tendencies, kicker success and archetypes; coarse defensive postures and run/kick-family adjustments; bounded read biases; and selected finishing threshold shifts. These are reusable ingredients. There is no separate PP-defense family in this module. Confirm the current call sites and actual effects before extending them.

## 3. Four tactical assignments

A team carries independent preferences for all four assignments:

| Own unit | Opponent / possession context | Purpose |
|---|---|---|
| PP offense | Own PP drive | Convert favorable territory into points |
| PK defense | Opponent PP drive | Deny premium scoring opportunities |
| PK offense | Own PK drive | Escape pressure, restore territory, retain scoring upside |
| PP defense | Opponent PK drive | Exploit poor territory, force punts, safeties or takeaways |

Neutral possessions use ordinary playbooks. These four labels are coaching perspectives, not four new DYE buckets. Defensive selection must use the possessing team's latched bucket and the defending team's own score perspective. Never classify defensive performance using the defense's previous possession.

Retain the existing five base ST schemes. Treat the Delta assignments as modular profiles within special teams, not replacement schemes or a Cartesian product of every possible combination. The OC/DC continue to resolve the normal football contests; STC policy should guide the Delta-specific commitments through existing authority boundaries. No extra player, automatic score, or direct scoreboard adjustment.

## 4. Scheme design catalog

A scheme is a persistent policy that chooses packages and changes decisions. A package is an executable situational tactic. A play family is an existing physical contest. Use existing packages wherever they fit; new names do not require duplicate implementations.

The following 34 candidate identities form a design backlog. Some share names with existing packages but the proposed scheme layer is new. Agents may combine, replace or extend these identities provided they document meaningful differences.

### PP offense (8)

| Candidate | Mechanism to explore | Concession |
|---|---|---|
| Umbrella | Establish snap kick range, seek clean release and favor reliable kicking personnel | Fewer TD attempts |
| Overload | Concentrate threats to one side, then attack a weak coverage commitment | Pressure or exchange risk |
| Five-Nine | Switch between five-point finish and nine-point drive based on down, range and opponent posture | Demands versatile ZB |
| Compression | Favor inside advancement and close-range TD finishes | Downs and clock |
| Crossfire | Alternate kicking threats or sides using real eligible kickers | Personnel depth and protection |
| Second Wave | After a qualifying retained miss, choose reattempt or advancement based on remaining downs and defense | Wasted downs if repeated blindly |
| Quick Strike | Front-load territory kicks and explosive runs when urgency demands | Variance |
| Squeeze | Secure successive series before taking the best scoring chance | Slow under clock pressure |

### PK offense (8)

| Candidate | Mechanism to explore | Concession |
|---|---|---|
| Escape | Prioritize clearing immediate safety danger before returning to normal advancement | Limited early upside |
| Secure Twenty | Optimize first new set of downs through reliable carries and short kicks | Fewer explosive attempts |
| Territory Exit | Choose a punt when continued advancement is less valuable than a territorial reset | Scoreless drives |
| Counterpunch | Attack an overcommitted pressure defense with counters or outlets | Risk against disciplined coverage |
| Short Circuit | Fast release quick kicks and short carries to defeat pressure | Vulnerable to shallow coverage |
| Breakout | Use perimeter speed for a rapid exit | Losses if contained |
| Fortress | Extra protection, safe carriers and minimal exchanges | Predictable and slow |
| Reversal | Motion, draws and counters against observed pursuit tendencies | Requires timing and versatile personnel |

### PK defense (12)

| Candidate | Mechanism to explore | Concession |
|---|---|---|
| Compact Box | Deny interior gains | Perimeter |
| Kicker Diamond | Disrupt kicking release | Draws and interior gains |
| Side Lock | Commit against observed preferred side or perimeter tendency | Opposite side |
| Rotating Shell | Change coverage commitment with observed attacking tendencies | Interior gains |
| Range Denial | Prevent entry into reliable snap kick range | Explosive shots if beaten |
| Goal Line Wall | Deny short-range TD runs | Kicking and wider gains |
| Late Surge | Increase pressure on late downs | Counters and quick outlets |
| Takeaway Trap | Contest predictable kick/lateral distribution | Risk of explosive gains |
| Shadow | Prioritize pressure on the actual primary kicking threat | Secondary threats |
| Funnel | Steer opponent toward a predictable contest for a strong unit | Alternative routes |
| Clock Drain | Concede modest gains when a slow drive favors the defender | Yardage and possession |
| Kick Acceptance | Deny nine when conceding five is strategically tolerable | Higher kick opportunity rate |

### PP defense (6; new family)

| Candidate | Mechanism to explore | Concession |
|---|---|---|
| Safety Hunt | Compress inside gaps when opponent starts near its goal line | Perimeter escapes |
| Full Press | Contest early quick kicks and release lanes | Deep coverage |
| Boundary Trap | Contain escape routes and steer runner toward boundary | Interior gaps |
| Bell Hunt | Prioritize legal disruption and loose-ball recovery through existing contests | Missed tackles |
| Territorial Lock | Deny a fresh series and force an unfavorable punt | Small gains |
| False Pressure | Show pressure then retain coverage; punish predictable outlets | Genuine power runs |

Candidate mechanisms requiring spatial data, player-specific assignments or deception must either add an explicit supported representation with tests or describe a coarse approximation honestly. The current module does not model precise player coordinates. No decorative formation diagrams or new labels count as functionality.

## 5. Required submission

Every agent submits a standalone Markdown design under `docs/delta_playbooks/<assignment>/<scheme-id>.md` (proposed directory convention). Use one file per scheme and a separate branch/PR. Design-only submissions are welcome; mark their status. Do not edit shared registries in a design-only PR. Use unique stable IDs such as `ppd_territorial_lock` for new PP-defense packages; check for collisions. The integration owner approves common contracts and registry changes.

Copy this template:

    # Scheme name
    Status: design / prototype / validated
    Assignment: pp_offense | pk_offense | pp_defense | pk_defense
    Scheme ID:
    Author / branch:
    Inspiration (optional):
    Tactical thesis:
    What it deliberately concedes:
    Closest existing scheme and meaningful difference:

    ## Eligibility and exits
    Possessing team's Delta bucket:
    Restart severity / field position:
    Down, yards to go, clock, score conditions:
    Required personnel / archetypes:
    Ineligible conditions and fallback:
    State reset and possession transition:

    ## Decision policy
    Existing packages reused (exact IDs):
    New packages required (IDs and why):
    Package weights (relative or normalized; state units):
    Formation and play-family biases:
    Defensive postures and personnel commitments:
    Kick-pass subfamily changes:
    Snap kick / place kick / punt decision changes:
    Sequence state, if any (events, transitions, reset):
    Adaptation to observed opponent tendencies:
    Weather, fatigue and composure:
    Familiarity and coordinator authority:
    Bounds and precedence relative to existing modifiers:

    ## Matchups
    Against the opposing Delta assignment:
    Against relevant base offensive/defensive styles:
    Strong matchups, weak matchups and why:
    Counter-adjustment and fallback:

    ## Personnel
    Roles and attributes:
    Actual roster selection and availability:
    Injury/fatigue fallback:
    Recruiting / depth implications:

    ## Measurement
    Predicted signature (direction and rationale):
    Baseline and matched comparison:
    Metrics and denominators:
    Failure criteria:
    Deterministic unit tests:
    Seeded benchmark protocol:
    Results (if implemented; otherwise untested):

    ## Integration
    Files / functions inspected:
    Files / functions to change:
    Data contracts and versioning:
    Compatibility / migration:
    Known limitations and unresolved decisions:

The proposal must specify at least one distinct decision, sequence or contest commitment with a plausible counter. A uniform yardage or scoring multiplier is not a scheme. Numerical values are hypotheses; label them as such, specify units and bounds, and tune with paired simulations.

### Example: Second Wave (design only)

Assignment: PP offense. Reuse pp_second_shot and pp_five_nine. A resolved ordinary retained snap kick miss on downs 1–5, with the same possessing side and a consumed down, makes a second-wave package eligible. It does not trigger on blocks, possession changes, nullified attempts, sixth-down misses, or other events outside the current retained_miss predicate. If the next legal down, range, kicker availability and score/clock justify a retry, prioritize a protected snap kick; otherwise prefer a quick advancement play or normal finish decision. Clear the event flag when consumed or when possession ends. Never award an extra down. Opposing Kicker Diamond pressure is a plausible counter. Compare retry rate, scoring kicks, points per drive and late-down failure against the baseline for equivalent starts. No parameter values are approved by this example.

## 6. Team and coaching integration proposal

Proposed persisted profile (illustrative keys; inspect actual serialization before adopting):

    special_teams:
      base_scheme: <existing scheme ID>
      delta:
        pp_offense: {primary: five_nine, alternatives: [second_wave]}
        pk_offense: {primary: counterpunch, alternatives: [secure_twenty]}
        pp_defense: {primary: territorial_lock, alternatives: [safety_hunt]}
        pk_defense: {primary: range_denial, alternatives: [goal_line_wall]}

Maintain stable IDs distinct from display names. Each team's profile should persist across games and seasons. Assign initial profiles deterministically using coach preferences, existing team identity and roster fit, with a neutral/backward-compatible default. Coaches may favor different systems even within the same base ST scheme. Do not assign schemes randomly each game.

Consider familiarity per assignment, accrued through practice or actual exposure using existing development systems where available. Coaching changes should affect preferred installation and familiarity rather than instant universal proficiency. Respect saved STC preferences, HC delegation, authority and existing feature flags. Do not add duplicate coaching ratings or bypass OC/DC decisions. Proposed familiarity/authority effects must be bounded and monotonic; no scheme should become impossible to counter at maximum familiarity.

Resolve each snap in this order (proposed; adapt to existing call chain):

1. Snapshot the possessing team's latched Delta context and legal game state.
2. Resolve eligible assignment on each side and select installed scheme.
3. Filter packages by legal eligibility, personnel and current situation.
4. Select from weighted eligible packages with the seeded engine RNG. Fall back to ordinary policy if none fit.
5. Apply bounded commitments through existing formation, play-family, personnel and finishing decision paths. Combine modifiers once, with documented precedence; avoid double-counting Delta, coach or base ST effects.
6. Resolve the actual play using normal physical contests and rule enforcement.
7. Record selected and executed tactics, participants, results and state transitions.

Never allow a scheme to override mandatory downs, kick mode, valid alignment, current scoring or possession rules. Neutral/disabled/default paths should preserve current behavior. Do not implement an artificial manpower advantage.

## 7. Analytics and validation

Record scheme IDs for both sides, actual package IDs, assignment, original Delta cost/start, possession/drive ID, and execution status. Use existing event contracts and stable IDs; do not infer outcomes from commentary strings. Distinguish selected, executed, ineligible and nullified actions. Aggregate by drive and by actual executed play without double counting.

| Assignment | Primary measures | Diagnostic measures |
|---|---|---|
| PP offense | Points/drive, scoring drive rate, TD rate | Snap/place kick attempts and conversions, downs consumed, turnovers |
| PK offense | First new series rate, safety avoidance, points/drive | Net territorial recovery, exit punts, turnovers, clock |
| PP defense | Opponent PK points/drive, denied first series rate | Safeties, bells, forced punts, resulting field position |
| PK defense | Opponent PP points/drive, TD denial | Kicking opportunities, blocks, turnovers, clock |

Define net territorial recovery explicitly: report offensive advancement and post-exit opponent starting territory separately or use a documented net measure that handles direction and turnovers. Compare metrics by original Delta severity and starting position, with down/time/score context where appropriate. Raw PP/PK scoring percentages do not establish tactical quality. Use existing DYE denominators where applicable; distinguish an offensive PK escape from defensive PP denial. Preserve neutral, PP and PK drive reconciliation; report non-drive scoring separately when required by current analytics attribution. Do not credit defensive bells or safeties as offensive drive points.

### Test protocol

- Unit: eligibility boundaries, score sign from caller perspective, both sides, possession latch, quarter transition, neutral fallback, no eligible package, personnel shortage, coach authority, modifier bounds, state reset and retained-miss conditions.
- Integration: prove new policies are called during actual games, change intended selections and outcomes, preserve score/possession attribution and do not alter legal rules.
- Regression: run existing engine, ST and analytics tests; verify old saves load and disabled/default paths retain baseline behavior.
- Simulation: paired seeds and identical rosters/matchups for baseline versus candidate; vary opposing schemes, Delta severity, coach authority, weather, personnel, and score/clock situations. Use forced contexts for rare cases and full games for ecosystem effects. Start with 100 paired games per key cell as a proposed screening size, increase for rare events or wide uncertainty. Report denominators, seeds, confidence intervals or paired uncertainty, and actual command/output. Do not treat a small rare-event sample as proof.
- Acceptance: observable intended tactical signature, at least one meaningful weakness, no universal dominant scheme, no illegal state or accounting failures, no unexplained league-wide scoring drift. Establish quantitative limits from the current baseline before tuning; no fixed historical scoring targets are assumed here.

## 8. Parallel agent workflow

Agents may work across any assignment. Suggested work packages: PP finishing and repeat-shot systems; PK escape and territorial systems; PK defense kicking/TD denial; PP defense pressure and territory; coaching/persistence; analytics/benchmarks. Each tactical agent should read the shared contract and submit independently, including counterplay against at least one opposing design. The integration agent owns common registry, schema, dispatch and compatibility decisions. Avoid overlapping shared-file edits; coordinate before changing the engine interfaces. Keep unrelated rule or UI rewrites out of tactical PRs.

Review in this order: design quality, legal eligibility, implementation trace, unit/integration results, paired benchmark, then persistence and presentation. A design may be accepted into the catalog without being approved for production. Mark each status explicitly.

### Definition of done for a playable scheme

- Installed on at least one team through a persisted profile.
- Selectable under its intended context and actually exercised by seeded tests.
- Changes the intended physical contests or decisions, with visible concessions.
- Uses actual available players and legal fallback.
- Compatible with existing rules, saves, coaches and other schemes.
- Produces auditable play/drive/season events and measurable signature.
- Has documented counterplay and reproducible benchmark evidence.

## 9. Presentation

Expose the four scheme identities on team and coaching profiles. Add concise PP/PK scheme usage and results to existing special teams / DYE views, rather than creating a separate oversized dashboard. In box scores distinguish offense and defense assignments and show opportunities alongside rates. Recaps should name the scheme only when actual execution or a measurable tendency supports it. No invented events or performance claims.

## 10. Open integration decisions

The scheme catalog and four assignments are the proposed design direction. Exact storage schema, coordinator authority interactions with OC/DC, default assignment algorithm, familiarity development, new PP-defense dispatch, modifier caps and acceptance thresholds require current-code inspection and benchmark evidence. The document does not claim these changes are shipped. No rule changes are authorized by this brief.
