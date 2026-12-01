# Pagination and conference filters across the stats site

1 December 2026. The owner asked: "All lists should have pagination across the site and, when it makes sense, be organized with conference dropdowns." This run added one shared pager and used it on every long list outside the Finances and NIL pages, which another build is redesigning and which already page.

## The shared pattern

* **Router helper.** `_paginate(rows, request, per_page=50, param="page", anchor="")` in `stats_site/router.py` takes a list that is already sorted, reads the page number from the address, and returns the rows for that page and a small dict (page, pages, total, first, last, offset, and the Previous and Next links). A bad or out of range page number falls back to the nearest real page. `_qs(request, **changes)` rebuilds the query string with some parameters changed, so the links keep every filter, sort, view and year. `LIST_PAGE` is 50.
* **Sorting before slicing.** `_sort_rows(rows, key, desc)` sorts the whole list at full precision (blank values last) before the page is cut, so page 2 is always the next rows of the full list.
* **Conference filter.** `_conf_rows(rows, conference, known)` filters to one conference. "Independent" picks rows whose conference is blank or not one of the league's conferences, and the select only offers Independents when the league has some.
* **Template macros.** `stats_site/templates/_pager.html`, imported with `{% import "_pager.html" as pg with context %}`:
  * `pager(p, noun, label)` renders Previous and Next as 44 pixel buttons with "Players 51 to 100 of 6,997, page 2 of 140" between them, inside a `nav` with its own name. It shows nothing for a list that fits on one page. Its look matches the portal tracker's pager.
  * `th(label, key, sort, dir, ...)` is a header cell that sorts the whole list on the server. It is a plain link, so it works without scripts, and the sorted column carries `aria-sort`.
  * `select_form`, `conf_form` and `search_form` are GET forms that keep every other parameter, go back to page 1, and have an Apply or Search button for when scripts are off. The conference select matches the existing "Conference" fields.
* **Browser sort.** A table with more than one page gets `data-paged`; the shared script in `base.html` then leaves its headers alone, because sorting one page in the browser would mislead. Short lists still sort in the browser as before. The pager styles (`.vb-pager`, `.vb-th-link`, `.vb-filter-form`) live in `base.html`.

## Pages changed

| Page | Address | Page size | Conference or group filter | Notes |
|---|---|---|---|---|
| College player stats | `/stats/college/{sid}/players` | 50 | Conference, with Independents when any | Every column header sorts the whole list; the category, conference and sort selects now work without scripts; the search box searches every page. |
| College team stats | `/stats/college/{sid}/team-stats` | 50 | Conference, with Independents | Every stat header sorts the whole list; search covers every page. Fixed a crash on the bonus possessions view (`t.gp` did not exist). |
| KenPom | `/stats/college/{sid}/kenpom` | 50 | Conference, with Independents | Header sort and search on the server. |
| Luck | `/stats/college/{sid}/luck` | 50 | Conference, with Independents | Luckiest and unluckiest cards still read the whole list. |
| Schedule and results | `/stats/college/{sid}/schedule` | 50 | Conference (a game counts when either team is in it), with Independents | Week arrows and the week menu keep the conference and search. Box score links are set before filtering, so they stay right. |
| Referees | `/stats/college/{sid}/referees` | 50 | None (officials have no conference) | Header sort and search on the server. |
| Injuries | `/stats/college/{sid}/injuries` | 25 teams | Conference, plus "Only teams with injuries" or "All teams" | Each team holds its own table, so the page counts teams. The filters now work without scripts. |
| Alumni | `/stats/college/{sid}/alumni` | 50 | Conference | Header sort and search on the server. |
| Composite ratings | `/stats/college/{sid}/ratings` | 50 within the chosen top 25, 50, 100 or all | Conference | Sort links keep the conference. "Most argued about" still reads the whole chosen list. |
| Awards | `/stats/college/{sid}/awards` | No paging (each table is short) | Conference, for the conference awards and all conference teams | |
| High school | `/stats/high-school/` | 25 teams, 25 seniors | State | Team rankings and top seniors now page through everyone instead of stopping at 25. Removed the link to the retired recruiting rankings. |
| WVL careers | `/stats/wvl/{league_id}/players` | 50 | Club, and status (active or retired) | Header sort and search on the server. |
| World rankings | `/stats/international/rankings` | 50 | Confederation | Search by nation name or code on the server; nation names shown. |
| International team stats | `/stats/international/team-stats` | 50 | Confederation | |
| Pro schedule | `/stats/pro/{league}/{sid}/schedule` | One week at a time, or every week | None | The week menu and arrows now load the page, so they work without scripts; `?week=all` shows every week. |
| Pro team stats | `/stats/pro/{league}/{sid}/team-stats` | No paging (24 teams) | Division | The division menu now works without scripts. |
| Saves | `/stats/saves` | 25 | Mode | Each row holds its own edit form, so 25 to a page. |
| Search | `/stats/search` | 50 per group | None | College teams, college players and WVL players page on their own, best first. |
| Season archives | `/stats/archives/` | 50 | None | Only the page's 50 archive summaries load. |

Every existing address still works. Filters and pages are query parameters.

## Left alone, and why

* **Finances and NIL** (`/stats/nil/` and `templates/nil/`): another build is redesigning them and they already page.
* **College standings**: grouped by conference on one screen per conference, with a conference menu already. The instructions exempt standings.
* **Polls**: one week's top 25 and regional top 10s at a time; never long.
* **Season leaders** (college season home, pro stats, WVL season, international leaders): each is capped at 10 to 20 names per category.
* **Recruiting pages** under `/stats/recruiting/`: retired; every address there sends the reader to the dynasty hub.
* **High school state and team pages**: one state's conferences or one team's roster; short.
* **Pro team stats, WVL standings and schedule, archive schedule and standings**: short or already one week at a time.
* **NiceGUI app** (`nicegui_app/`, `ui/`): frozen, not touched.

## Checks

* Pages rendered through a FastAPI test client on a fresh session (dynasty with Gonzaga, season started, three weeks played), plus a pro league, a WVL league and an FIV cycle with the continental stage played. Each page above was loaded on page 1, a middle page, past the last page, with a bad page number, with a conference and with a search, and returned 200 with the expected "1 to 50 of" counts (for example 6,997 players over 140 pages, 1,224 games over 25 pages, 354 officials, 1,538 high school teams, 86 nations).
* New `tests/test_list_pagination.py` (4 tests) covers the helper, the fallbacks, the Independents filter and the macro markup.
* Ran `tests/test_ui_unslop.py`, `tests/test_stats_accessibility.py`, `tests/test_root_opens_stats.py`, `tests/test_nicegui_frozen.py` and `tests/test_high_school_pages.py`: all pass. The full suite was not run, as the owner asked.

## Open

* The college standings conference menu and team search still work only with scripts (without them every conference shows, which is still usable).
* The pro schedule team search filters only the week on screen.
* Alumni and saves paging could not be seen with many rows on a one season test; the helper is the same one tested elsewhere.
* No axe-core pass was run on the changed pages in this run.
