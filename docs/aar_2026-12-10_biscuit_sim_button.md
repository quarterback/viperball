# After action record: play the next week from Biscuit

Date: December 10, 2026

## What was asked

Ron said Biscuit had no good way back into simming the season: getting from Biscuit to the sim button took three or more clicks.

## What was found

The only sim buttons were on the season and week pages. The advance route always went back to the season page, which follows the job and then opens the week's scores. So a week from Biscuit took a trip out (back arrow, season page, sim) and a trip back (menu, Biscuit, Activity).

## What was built

* A sim button in Biscuit's top bar, gold like the main button, named for the step: Sim week N, Play bowls or Play playoffs. It is hidden when there is nothing left to play, and shows a pulsing "Simulating week N" link while a sim runs.
* Sims started from Biscuit carry a landing (`then=biscuit`). The season page follows the job as before, and when the games are final it goes to Biscuit's Activity results, where the new results note shows what settled and what was paid. A job that ends before the season page loads (a small league) redirects straight there.
* On phones the button moves from the top bar, which had no room on a small phone, to the row under the logo, and drops to its own line when a mode has three sub tabs. Tab labels no longer wrap.

One click from anywhere in Biscuit plays the week and brings you back.

## Checks

* `tests/test_biscuit.py::test_sim_from_biscuit_comes_back_to_results`: the button is on the page, the sim runs, job.json and the season page both send the browser to Biscuit's results, and the button moves on to the next week.
* Screenshots on desktop, iPhone 13 and iPhone SE across Sportsbook, Markets, Fantasy, Pick 'em and Activity: no page wider than the screen.
* Smoke: `tests/test_biscuit.py`, `tests/test_nicegui_frozen.py`, `tests/test_root_opens_stats.py`.
