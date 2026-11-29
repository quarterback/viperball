# AAR: The Twist offense and the Hi-Top Fade defense

November 28, 2026

## What was asked

Ron asked for two coaching clinic schemes. The Twist is a grounded, run and kick first
offense built on the movement of Chubby Checker's Twist: the core stays planted while the
point of attack, the cutback, the kick pass lane or the snap kick timing twists across the
field. The Hi-Top Fade is a layered defense: a high layer that contests kick passes, high
balls and snap kick lanes, over a disciplined front that holds its gaps and edges and saves
its legs. Lateral chains of three or more were to stay rare; the Twist works with running,
one lateral at most, kick passes and snap kicks.

## What changed

1. New module `engine/twist_hitop.py`, built on the same pattern as the cross code books
   (`engine/cross_code.py`): the call is made after the defense sets, from what the offense
   sees, and the read only decides who has the ball and where it goes.
   * **The show.** The Zeroback shows each Twist play to one side, the wide side first and
     the other side on the next Twist call. The defender on that side bites or holds,
     from the front (pressing fronts bite most), the Zeroback's agility and the defender's
     awareness. A defender who bites is taken out of the play when the call goes the other
     way.
   * **Twist Dive** (`tw_dive_cut`): planted inside run, counter cut back by the Halfback
     against an over shift, power push into a stacked box on short yardage, bounce to the
     weak side against a stacked box otherwise.
   * **Twist Kick** (`tw_kick_pass`): territory kick into the far side's open grass when
     the coverage turns, the chain is 12 or more yards away and the ball is in its own
     half; a quick kick into the corridor when it turns otherwise; a quick outlet against
     a blitz; an inside run when the coverage holds. Landing spot rules for uncaught kicks
     are the engine's existing ones.
   * **Twist Shot** (`tw_snap_kick`): on normal snaps inside snap kick range, a planted run
     between the hashes, a cutback when the rush chases, one lateral away from a blitz. On
     4th and 5th down it moves the existing snap kick gate by up to 1.5 yards of stalled
     distance for a kicking or dual threat Zeroback (`snap_kick_shift`). On the kick play
     the show is rolled against the two fastest defenders; when they freeze, the kick's
     pressure miss chance drops by 55 percent times practice. Kick range and accuracy off
     the boot do not change.
   * **Twist Offload** (`tw_offload`): one lateral to the fresher of the Halfback and the
     Viper when the box tackler commits to the Zeroback; the Zeroback keeps when he waits
     or the offense's average energy is under 65.
   * **Coordinator weighting** (`weight`): multiplies the play caller's preference for each
     installed Twist call by the yards a down still needed to make 20, field zone (own deep,
     midfield, kick range, red zone), score late in the game, both teams' energy, and the
     archetypes of the Zeroback and Viper on the field. Twist Shot is never called outside
     kick range.
   * **Hi-Top Fade** (`ht_hitop_fade`) and **Hi-Top Lid** (`ht_hitop_lid`): spread
     alignment, fewer rushers (both are cover packages in `rush_commitment`), run deltas
     that hold edges, counters and lateral chains and concede inside runs, more on short
     yardage of 4 or fewer; kick deltas against territory kicks and bombs; more
     interceptions of territory kicks and bombs; fewer breakaways; tacklers drain 25 percent
     less energy at full strength; a 0.30 discipline cut to the bite chance on a Twist show.
     The Fade triggers on early downs against a kicking or deep offense or a tired defense;
     the Lid on 3rd down and later inside snap kick range.
   * **Standing kick lane contain.** A defense with either call practiced adds 0.04 (Fade)
     or 0.06 (Lid) times strength to snap kick pressure, and that strength holds rushers
     against the Twist Shot's show.
2. `data/playbooks/packages.json`: the six packages, with their schools, situations, costs
   and counters. `docs/playbook_packages/INVENTORY.md` regenerated.
3. `engine/game_engine.py`: the Twist look in `_read_cross_concept`, memory of the show
   side, Hi-Top postures, run, kick, explosive and interception tables, the tackler drain,
   `_hitop_standing` and `_twist_hitop_kick` on snap kicks, and the Twist Shot in
   `_package_snap_kick_shift`.
4. `engine/team_installation.py`: Twist weights in `choose_offensive_package`.
   `engine/defensive_commitments.py`: Hi-Top eligibility and cover packages.
5. `engine/custom_playbooks.py`: ready made books "The Twist" and "Hi-Top Fade" for every
   school that can install them. `stats_site/router.py` and
   `stats_site/static/playbook_cookbook.js`: alignments and field previews for all six calls
   on the Playbooks page, with a choice for each branch.
6. README rules record: The Twist and the Hi-Top Fade under the Playbook Cookbook.
7. `tests/test_twist_hitop.py`, 24 tests.

## Checks

Per Ron's standing instruction the full suite was not run. Run: `tests/test_twist_hitop.py`
and the suites that touch the same code (cross code, Cape Cod, house books, catalog, custom
playbooks, clinic, defensive tactics and package preferences, matchup matrix, kick accuracy,
offensive concepts, team installation, reproducibility, offensive package execution,
midgame calls, opening script, field width, defensive personnel, rules doc, UI wording,
NiceGUI frozen). All passed.

Small engine studies, Alabama against Duke, full installation, Drift defense. The home side
only. These are directional checks, not balance targets.

East Coast offense, 40 games each, against Drift with and without both Hi-Top calls:

| | Kick pass completion | Kick pass interception | Short yardage inside run | Snap kick make |
|---|---|---|---|---|
| Drift base | 55.1% | 4.1% | 3.74 yd | 40.5% |
| Drift with Hi-Top | 49.6% | 6.8% | 4.49 yd | 38.5% |

The Twist against the base of three schools, 50 games each:

| Offense | Points | TDs | Lateral plays | Lateral fumbles | Snap kicks |
|---|---|---|---|---|---|
| Ground Control | 48.4 | 4.12 | 92 | 8 | 94 |
| Ground Control with Twist | 44.5 | 3.48 | 245 | 10 | 115 |
| Ball Control | 42.7 | 3.02 | 74 | 8 | 139 |
| Ball Control with Twist | 40.3 | 2.68 | 209 | 13 | 150 |
| Slick 'n Slide | 48.5 | 3.64 | 78 | 15 | 155 |
| Slick 'n Slide with Twist | 50.5 | 4.04 | 216 | 17 | 134 |

Lateral plays by laterals thrown, Ground Control, 30 games: base 0 one lateral, 15 two,
11 three, 18 four or more; with the Twist 141 one lateral, 10 two, 2 three, 16 four or more.
The added lateral plays are single offloads, and chains of three or more did not rise.

Against both Hi-Top calls over three games, Hi-Top defenders held on the Twist show far more
often than they bit, and the kick lane contain fired on snap kicks.

## Left for later

The study sizes are small; the point differences between the Twist and the base books are
within a few standard errors and are not settled. The Twist's numbers are first calibration
guesses (bite base rates, the 55 percent freeze, the 1.5 yard kick gate, the archetype fits)
and have not been tuned against season data. The box score shows Twist and Hi-Top branches
in the existing cross code counts; the stats site has no page of its own for them yet.
