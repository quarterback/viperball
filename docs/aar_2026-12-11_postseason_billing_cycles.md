# AAR: postseason billing cycles (Dec 11)

## What was asked

Ron's Biscuit Score account showed its billing counter at 31 after only the regular season and no new games, then 36. Ron asked me to look into it.

## What was wrong

Credit closes one billing cycle for each finished week number it hasn't counted. Regular season weeks are fine. But every bowl has its own week number (1001, 1002 and on), and playoff rounds have one each (995 to 1000). So the sim that played the bowls ran 16 cycles at once, and the playoff rounds added 5 more. With a loan open, that would have charged 16 weeks of interest and dues in one go, and could have sent a loan to collections on the spot.

## Fix

Regular season weeks still close one cycle each. The postseason games a sim finishes close one cycle between them, however many week numbers they carry. A test covers it.

## Left alone

The live save's counter stays at 36. Nothing is owed there, so the extra cycles charged nothing; the count only sets loan due dates going forward, which run from the counter as it stands.
