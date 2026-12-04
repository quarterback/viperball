# After action record: game timeouts, college replay review and officiating scorecards

Date: December 4, 2026.

## What was asked

The owner talked through how a team could appeal a bad call, then decided:

1. **Timeouts.** Six for the whole game, used whenever, instead of a set number each half.
   Overtime gives an extra one. Timeouts from regulation do not carry into overtime.
2. **Review, the hybrid option.** The booth reviews scores, turnovers and ejection fouls;
   coaches challenge everything else that can be challenged. A missed foul cannot be
   challenged. The new review is for college games. Professional games keep the challenge
   system they had (the owner did not want it changed), and high school games never get
   review.
3. **Who reads the replay.** The strength and conditioning coach, so the seat has more to do
   and is worth having.
4. **Overturns count against officials.** Build a visible referee scorecard and one overall
   rating, on the model of Umpire Scorecards, from the numbers the engine already keeps, and
   pull the college postseason crews from the best rated officials.

## What was there before

Each team had 4 timeouts a half and 3 challenges a game. A coach could challenge the spot, a
turnover on downs, a fumble or interception, a kick pass catch or a short touchdown, but not a
penalty. In 30 sampled games there were 3.6 missed fouls and 0.5 bad flags a game that nobody
could appeal. Of 17 overturns in those games, 15 came from a dice roll on catches, fumbles and
touchdowns with no officiating mistake behind them; only spot challenges checked a real
error. Officials had a game log and blown call counts, no rating, and postseason crews came
from the top third by hidden accuracy.

## Research

Umpire Scorecards (umpscorecards.com) grades every called pitch. Its pieces, and what each
became here:

* **Accuracy**: share of calls right. Same here, over every call a crew makes.
* **Expected accuracy**: what a typical umpire would have managed on the same pitches,
  from a model of how hard each pitch was; accuracy above expected is the difference.
  Here each call carries the chance an average crew at the same level misses it, from the
  officiating model the engine already uses (foul class, late close game, playoff).
* **Run impact and favor**: run expectancy with the wrong call minus with the right one;
  favor is home impact minus away impact. Here impact is in expected points from the
  engine's EP table, and favor is the share of it that went toward the home side.
* Baseball Prospectus found one game's accuracy is better predicted by how hard the game
  was than by the umpire's season accuracy. That is why the rating adds four average games
  to every record before ranking.

Sources:

* [Umpire Scorecards: accuracy and expected stats](https://umpscorecards.com/page/info/explainers/accuracy)
* [Umpire Scorecards: favor](https://umpscorecards.com/explainers/favor)
* [Umpire Scorecards: glossary](https://umpscorecards.com/page/info/glossary)
* [Baseball Prospectus: some games are harder to umpire than others](https://baseballprospectus.com/news/article/71716/best-of-bp-2021-some-games-are-harder-to-umpire-than-others)

## What was built

### Timeouts

`GAME_TIMEOUTS = 6` and `OT_TIMEOUTS_PER_PERIOD = 1` in `engine/game_engine.py`. Halftime no
longer resets timeouts; each overtime period sets both teams to 1.

The head coach's value for keeping a timeout (`reserve_value` in `engine/game_management.py`)
now reads the timeouts left per half still to play, and before the 4th quarter adds a reserve
for the finish (`finish_reserve`, 0.30 divided by timeouts left). Without that reserve teams
spent about two timeouts each on clock stops before the half, as they did when first half
timeouts expired, and had almost nothing for the 4th quarter.

| Per team per game | Old (4 a half) | New, no finish reserve | New |
|---|---|---|---|
| Timeouts used | 5.9 of 8 | 5.3 of 6 | 4.5 of 6 |
| First half | 3.05 | 3.85 | 2.3 |
| 4th quarter | n/a | 0.36 | 1.6 |

The box score now reads "N used / N left", with "in OT" after an overtime.

### Replay review (college only)

`ViperballEngine._replay_review` is on only when the officiating level is college. Pro games
run the old challenge code unchanged (`_coach_considers_challenge`); high school games have
no challenges or booth at all (they had the old challenge before).

* **The booth** reviews every score, every turnover and every ejection foul. Now and then
  the ruling on the field was wrong (ruled down short, ruled down by contact, kick ruled no
  good); the booth reverses it, so the game keeps the true result and the crew is charged
  with the miss. Rate: 0.004 plus 0.2 times the crew's inaccuracy, about 1.6 percent of
  scores and turnovers for an average college crew. Ejection fouls are always confirmed,
  because the engine only flags ejection fouls that happened. Inside the 3 minute warning of
  each half and each overtime period the booth also reviews every flag thrown during or
  after a play and every spot, and coaches do not challenge.
* **Coach's challenge**: 3 a game, flags thrown during or after a play and the spot only. A
  team needs a timeout to challenge; a failed challenge costs it. Flags before the snap and
  fouls not called cannot be challenged. Catch, fumble and touchdown challenges are gone.
* **Flags are reviewed before they are enforced.** Undoing an enforced penalty would mean
  unwinding scores, possession and player stats; reviewing first means a flag picked up
  simply never applies and the play stands as it ran, which is what a waved off flag does.
* **The video.** A review reverses only a call the officials got wrong, and only when the
  video shows it: procedure 95 percent, ball rules 92, safety 85, coverage 70, conduct 60,
  blocking 45, spots 85.
* **The S&C coach's read.** `replay_belief` in `engine/officiating.py`: she sees the truth
  plus noise (0.60 at replay judgment 0 down to 0.20 at 100), but every staff reads its
  signal as if its noise were 0.35, so a poor eye is confident in calls she has wrong. The
  head coach challenges when that belief clears 0.5 divided by the stakes: the existing
  challenge leverage (score, time, challenges left) times the size of the call (yards, a
  first down, points taken off the board).
* **The S&C card** has a fifth rating, replay judgment (25 to 95), drawn once from her id
  like line play was, so old saves get one. It counts in her overall, so it shows in her pay
  and on the market.

Off line tuning of the judgment model, 200,000 flags with 3.5 percent wrong:

| Replay judgment | Challenges per 10 flags | Won |
|---|---|---|
| Poor (0.1) | 0.84 | 19% |
| Average (0.5) | 0.40 | 42% |
| Elite (0.9) | 0.25 | 72% |

In 80 simulated college games with average S&C coaches: 0.51 coach challenges a game, 17 of
41 won (41 percent: flags 12 of 23, spots 5 of 18), 0.71 booth reviews a game.

### Scorecards and ratings

Every call goes on the crew's `call_log`: each foul decision (a material foul missed is
wrong, a foul let go because it did not matter is right), each bad flag, each bad spot and
each ruling on a score or turnover. Each record has whether it was wrong, its value in
expected points, which side it helped, the chance an average crew misses it, and whether it
was reviewed and overturned. Bad flags and bad spots that did not happen leave no record, so
their expected share is added per opportunity.

`scorecard()` in `engine/officiating.py` gives calls, errors, expected errors, accuracy,
expected accuracy, above expected, impact, favor, overturned and **points saved**: the
impact an average crew would have had minus this crew's impact, minus half of what its
overturned calls would have cost. A call fixed on review still counts against the crew, at
half weight. That is how overturns hurt an official's standing.

The referee card adds the scorecard to each game log and season, and a **rating**: points
saved per game with four average games added. `RefereePool.ranked()` orders every official
by it, and postseason crews are the three best rated officials not yet working a game that
week, so the last game of a week (the title game) gets the best still available. No hidden
attribute is read for postseason picks any more.

80 college games, per game: 43 graded calls, 4.3 wrong against 3.9 expected, accuracy 89.8
percent against 90.9 expected, impact 3.1 points, favor −0.2 (spread 2.0), 0.74 calls
overturned, points saved +0.21 (spread 2.9).

### Site

* Officials page: ranked by rating, with rank, rating, points saved, accuracy, above
  expected, favor per game and overturned, and a plain language key.
* Official's page: a scorecard block (rating, rank, points saved, accuracy, expected
  accuracy, above expected, wrong calls, impact, favor, overturned) with an explanation, and
  scorecard columns in the game log.
* Game page: the officials line shows calls overturned on review and the scorecard.
* Box score text and the game tape recap count coach challenges and booth reversals
  separately.

## Tests

`tests/test_replay_review.py`: six timeouts and one per overtime period; used plus left is
six; college games have a scorecard and every reversal is on the crew's record; pro games
keep the old challenge and high school games have no review; only flags, spots, scores, kicks, turnovers and ejections are reviewed; a
sharp eye challenges less and wins more; video shows plain view fouls more than holding; an
overturned call counts half; the S&C replay rating is stable and in her overall; postseason
crews are the best rated officials not yet working that week; the officials pages show
ratings and scorecards after a played week. Updated: the rules record test, the box score
timeout test, the S&C view test (looks the rating up by key).

Full suite, run on this change and on an untouched copy of main side by side (FastAPI and
the other requirements were installed first; without them two test files fail to load on
both copies):

* Main: 681 pass, 12 fail.
* This change: 691 pass, 13 fail. Eleven failures are the same tests that fail on main
  (advanced analytics, coach career page, three defensive tactics tests, walk on depth,
  corner chase, two S&C line tests that expect 8 offensive linemen where 13 a side carries
  10, S&C pages, Seagull learning). They were left alone.
* `test_twist_hitop` failed only here. The extra random rolls for review shift the random
  sequence, and neither of its two seeded games then had a snap kick in range. It now plays
  three games and passes.
* `test_game_management::test_legacy_defensive_reserve_reads_defensive_clock_management`
  failed in the full run and passes alone and in its file, so it depends on test order; main
  had one order dependent failure of its own (`test_defensive_personnel`).

## Left alone and known limits

* Referee pools are made per season, so an official's career and rating do not carry into
  the next season. That was already so.
* The booth only fixes wrong rulings on plays that really were scores or turnovers. A play
  wrongly ruled a score is not modeled.
* Professional and international games keep the old challenge, including its dice roll on
  catches, fumbles and touchdowns, as the owner asked. High school title games lost the old
  challenge.
* The NiceGUI app was not touched.
