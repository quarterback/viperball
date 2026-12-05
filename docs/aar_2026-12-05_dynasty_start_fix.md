# After action record: dynasty season start on the server

Date: 2026-12-05

## What the owner reported

Single seasons started fine, but every dynasty failed to start its first season. With the error detail from #461 the page read: "Something went wrong on the server (AttributeError: 'Dynasty' object has no attribute 'retired_programs')". The failed dynasty stayed in the list in setup.

## What was found

Starting a dynasty season gives computer programs playbooks, and that step built its list of programs to skip with `set(dynasty.retired_programs)`. Nothing creates that list on a new dynasty. It only appears once a program is retired, by the player or automatically when the league has an odd number of programs (Coast Guard sits out). With 344 programs the count is even, so a new dynasty never had the list and the step crashed. Every other reader of the list already used `getattr`.

It did not show up here because the local checks built the setup form by reading the page's HTML without decoding it, so schools such as Florida A&amp;M, Texas A&amp;M, William &amp; Mary and St. John's reached the server under their encoded names. That dropped them from the league, made the count odd, retired Coast Guard and created the list, which hid the crash. A browser decodes the names, so the live server always hit it.

## What changed

- `Dynasty` has a `retired_programs` field (an empty list by default), so a new dynasty always has one.
- The computer playbook step reads it with `getattr`, so a dynasty saved before the field existed starts too.
- The tests that read the setup form now decode the HTML (`html.unescape`) the way a browser does: `test_dynasty_start_without_retired_list.py`, `test_realign_and_bowls.py`, `test_save_space_and_book_cards.py`.

## Checks

The new test creates a Florida A&M dynasty from 1989 with the decoded form, confirms it has an empty retired list, removes the field to stand in for an older save, and starts the season with computer playbooks on. It failed before the fix with the same error as the server and passes after. The realignment, save space, live save and custom program tests pass with the decoded form. The full suite was not run.

The failed dynasty staying in the list is expected: creating a dynasty and starting its season are separate steps, so a dynasty left in setup can be opened and started once this deploys.
