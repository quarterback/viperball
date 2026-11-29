# AAR: The Twist and the Hi-Top Fade in the editor and with computer coaches

November 28, 2026

## What was asked

Ron asked whether The Twist and the Hi-Top Fade are in the playbook editor and used by
the computer coaches, because he could not see them, and asked for them to be added.

## What was found

1. **Editor.** All six calls were on the Playbooks page for the schools that can install
   them, but the page's grouping did not know the `tw_` and `ht_` prefixes, so they were
   mixed into "Base packages" with no heading of their own.
2. **Computer coaches.** Coordinators already installed five of the six calls. The Twist
   Shot was almost never installed (2 of 820 team installs in a four league sample with
   random schools): its play family tags are the planted runs it calls on normal snaps,
   a subset of the Twist Dive's, so it ranked below the Dive for every coach, and the
   installation ranking has no tag for the snap kick it is built around.

## What changed

1. `stats_site/static/playbook_cookbook.js`: the editor groups the calls under "The Twist"
   and "Hi-Top Fade".
2. `engine/twist_hitop.py` `install_bonus` and `engine/team_installation.py`
   `_package_preference_score`: the Twist Shot's installation preference gains 0.30 times
   the school's kick mode aggression (Six Shooter 0.26, Ground Control 0.03). No other
   package's score changes.
3. README: the Twist Shot entry says which schools' coordinators install it most.
4. Three tests in `tests/test_twist_hitop.py`: the editor lists and groups all six calls
   with previews, the Shot's bonus follows kick appetite, and computer coaches install
   every Twist and Hi-Top call.

## Checks

The same four league sample, 820 team installs across all 205 teams with random schools
and generated staffs:

| Call | Before | After |
|---|---|---|
| Twist Dive | 79 | 77 |
| Twist Kick | 48 | 52 |
| Twist Shot | 2 | 38 |
| Twist Offload | 30 | 30 |
| Hi-Top Fade | 84 | 86 |
| Hi-Top Lid | 101 | 86 |

Staff generation is not fully seeded, so counts move a few installs between runs. The
Twist Dive is the fourth most installed offensive call in the sample. Ran
`tests/test_twist_hitop.py` and the installation, custom playbook, house book, defensive
preference, cross code, package execution, clinic, catalog, reproducibility and NiceGUI
frozen suites. All passed. The full suite was not run.
