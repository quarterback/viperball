# International recruiting market

Open a dynasty's offseason, finish the portal phase, then select **Open recruiting market**. You can choose any active school without changing your coach or controlling its games. Resolve signing day once after making the desired offers; schools without manual targets recruit automatically.

## Player pool
The existing domestic feeder retains its competition-backed identities. Overseas cohorts are tracked separately from grade 9 through their graduating year and keep their names, hometowns and identities as they develop. They supplement rather than replace the domestic pool. New cohorts target 40% of the combined tracked class. The initial overseas weighting prioritizes Ireland, Australia, Britain and Northern Ireland, New Zealand, Canada, the Caribbean, South Africa, Fiji, Samoa and Tonga. These are game design weights, not participation estimates. Nationality does not increase ratings.

The feeder geography and name tables also support opening roster generation. Existing saved player identities are not regenerated; old saves with an existing domestic board gain the overseas intake at the next cohort rollover.

## Commissioner recruiting
Each school has a year-specific plan with territory access, individual scouting reports, target offers and an automatic-offer preference. The plan is stored in the dynasty financial state and survives school changes. Scouting starts with 30 points: opening a new territory costs four, an established territory costs one, a basic player report costs one, and a full report costs three (two to upgrade a basic report). Territory relationships carry forward and modestly influence the staff's targeting.

The global market is browsable; open a territory before scouting or offering to an international prospect. Domestic recruits do not need a territory unlocked. Filter by school, territory, country, position, name/hometown or current manual targets. A school may compete for the same prospect as another school.

## Scholarship and NIL accounting
Roster vacancies are distinct from money. An offer can include no aid, a quarter, half, three quarters or full first-year entry aid (full = ₳30,000), plus separate NIL. The whole quoted cost is reserved against the school's existing recruiting allocation, not against new funding. NIL is capped by the existing per-player budget limit. Withdrawing or reducing an offer releases its reservation. This version funds entry aid for the first season only; renewal is not implied.

Manual targets reserve funds first. Automatic offers use the remainder unless disabled. The existing phased signing and player-motivation models resolve competing offers, with aid and NIL contributing to the offer's financial value. Only accepted offers become commitments; entry aid is booked separately from player NIL and deducted from the annual spending envelope. The existing booster mechanism applies to NIL. No matching, coaching, game or player abilities are directly overridden.

The legacy commissioner editor remains available for explicit direct assignments; those are overrides, not funded offers.

## Review
Historical recruiting records retain country and territory. The signing-day tracker retains the actual signing phases. The existing roster-continuity benchmark checks domestic and international graduating identities and ratings. Run `python -m pytest tests/test_international_recruiting.py tests/test_college_feeder_identity.py tests/test_nil_finances.py` before merging, followed by the dynasty benchmark and a browser smoke test of the market and signing day. Full integration execution was not available in the authoring environment.
