# Session AAR, November 29, 2026

## Steps

1. **Second half restart, coin toss and Delta Yards bookkeeping.** Applied the uploaded
   patch as written. It fixes the missing second half restart, adds the coin toss, and stops
   bonus possessions from carrying the other team's Delta cost. Ran the full test suite file
   by file on the change and on main: 456 tests in 64 files pass on both. Record:
   [aar_2026-11-28_halftime_restart_coin_toss.md](aar_2026-11-28_halftime_restart_coin_toss.md).
2. **Scores link and faster reopening.** The slow season page came from reopening the save,
   which read every box score before the first page. Box scores now load per game when a
   page asks. Reopening a full season went from 4.0s to 0.68s, and the season page reads one
   box score instead of 1,224. Added a Scores link to the latest week. Full suite: 525 pass,
   1 fails, and that one fails on main too. Record:
   [aar_2026-11-30_scores_link_and_fast_reopen.md](aar_2026-11-30_scores_link_and_fast_reopen.md).
3. **Defensive pressure, in game adjustment and run stops.** Each school now has its own rush
   count habit, the situation and the offense's recent kick passes and runs move the rush and
   the front with a lag set by the coordinator's adaptability and stubbornness, who rushes
   varies, and each call records its reason. Correct run reads and school run fits produce
   more stops at or behind the line, and the deep schools cut breakaways short. Over two full
   seasons: run stuffs 19.4 to 22.3 percent, tackles for loss with sacks 7.3 to 8.2 a game,
   sacks 2.30 to 2.38, completion 55.1 to 55.9 percent, points 40.1 to 38.9. Full suite: 526
   pass. Record:
   [aar_2026-11-30_defensive_pressure_and_run_stops.md](aar_2026-11-30_defensive_pressure_and_run_stops.md).
