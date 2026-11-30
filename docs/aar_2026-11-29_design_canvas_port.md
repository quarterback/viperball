# AAR: the "Viperball" design canvas, ported to the stats site

This is the session record. Each page group has its own AAR, listed under the steps.

## What was asked
Build the design canvas "Viperball" (twelve artboards on four pages: Game day, Season,
Teams and players, Type and text) in the stats site, using the site's own parts.

## Steps
1. **Shared base** (`stats_site/templates/base.html`, "2026 redesign layer").
   - The top bar now matches the design. The pixel wordmark goes home. The leagues
     sit on the left, and Archives, Search, Saves, Tools and My Team (in green) sit
     on the right. Nav icons are hidden because the design has none.
   - The type scale from the Type and text artboard applies to every page. H1 is
     Departure Mono 56. H2 to H6 are Geist 32, 24, 19, 16 and 14. Standfirst, body,
     play text and meta text each have a style, and numbers use Geist Mono.
   - Shared classes (`vb-*`) cover cards, dark panels, buttons, form fields,
     segmented pickers, tables with group rows, rating meters, chips and link lists.
     They use the theme variables, so every theme still works.
   - The page width is 1360 like the design. The external font service is gone, so
     every font now comes from the site itself.
   - A `head` block was added so a page can carry its own styles.
2. **Season home, new season form, week results.** The week results page is new, at
   `/college/{sid}/week/{week}`. See `aar_2026-11-29_season_home_new_season_week_page.md`.
3. **Team, player and faces pages.** Every section the old pages had is kept, in the
   new style. The faces page copy says how faces are really made (picked from a
   drawn pool by player id), not what the mockup claimed.
4. **Finished game page.** It opens on a recap, with Recap, Field, Box score, Play by
   play and Charts tabs. The Field tab is the tape viewer from the "Tape" artboard.
   See `aar_2026-11-29_completed_game_page.md`.
5. **Game day.** The preview, live replay and halftime report pages are new. The
   season home's next game card links to the preview ("Go to the game"). The week
   page links your own game to the live replay. See
   `aar_2026-11-29_game_day_preview_and_live.md`.

6. **The tape moves and shows faces.** Plays animate on the Field tab, players are
   drawn as their own sprites, and the faces of the players in each play (and the
   head coach on a score) sit above the call. See
   `aar_2026-11-29_tape_movement_and_faces.md`.

## Left out on purpose
- **"Call the plays yourself" and the halftime adjustments.** The engine plays a
  whole week at once and cannot stop at the half or take a call. A choice that
  changes nothing would mislead, so those controls are not shown. "Watch it live"
  and "Sim to halftime" replay the finished game. Both need engine work first.
- **Mockup details the engine does not record.** These are the coin toss and
  weather before kickoff, team logos and team color values, depth chart and
  recruiting tabs, and exact player spots on the field. The field shows the
  design's formation set around the recorded line of scrimmage.

## Checked
- Each page group was screenshotted at 1440 and 390 wide.
- The Field tab and the live replay were clicked through in Playwright, with no
  console errors and no sideways scroll.
- The full test suite was run, and `tests/test_game_day_pages.py` was added.
- The NiceGUI app was not touched.

## Copy pass (same day)
The owner flagged copy the agents wrote that breaks the house style guide and the CLAUDE.md rules. Cut or rewritten:
- Sentences that explain the interface or the engine ("The whole week is simulated at once", "Counted from the plays", "The three highest rated healthy players on each side", the weather note on the preview, the "Watch next time" nag on the week page, the long notes under the play by play checkboxes).
- Filler pitches ("Watch it live, sim to the half or go straight to the final" on the season card).
- Records and results in AP form: "1-1, 10th in the Big Ten. No. 4 in the poll. Beat Wisconsin 59-38 in week 4."
- Recap numbers: one through nine spelled out, 10 and up as numerals.
- Faces page: shorter, no talk of hashing or API requests.
- Finished game page team stats: sentence case and no shorthand ("Kick pass interceptions", "Snap kicks, made of tried", "Yards a play").
- The player page's list of her plays now uses the same play writer as the game page, so engine codes and dashes stay out of the sentence. It also now reads saved games, so it shows up after a restart instead of coming back empty.

## Title screen (same day)
- The home page opens on a title screen and then a main menu, the way a game starts, instead of a list of leagues.
- Title: a small night stadium in 3D, built in code from boxes and low polygon shapes (no model files). Players run a snap and a kick while the camera circles. It renders at 320 pixels wide and scales up with hard pixel edges, so it sits with the pixel art. Any key or tap goes on; it shows once per visit.
- three.js r180 (MIT) is kept in `stats_site/static/vendor/three/` like Phaser, and only loads on the title screen. Reduced motion gets a still frame; without WebGL the CSS night scene stays.
- Main menu: Continue for the latest season, then Quick game, New college season, Dynasty, Pro, WVL, High school, International, Load a save and Options. The leagues list follows.
- References used: the three.js scene and materials skills and the game UI skill from gamedev-skills/awesome-gamedev-agent-skills, and three-best-practices from emalorenzo/three-agent-skills. Read as references, not installed.

## Share card and description (same day)
- The share image (`/stats/pwa/social.png`, 1200 by 630) is now a capture of the 3D title screen with the wordmark and "Football from the future". The old drawn card stays as the fallback if the file is missing.
- The meta description, Open Graph and Twitter descriptions now read: "Football from the future. Coach a college program, build a dynasty or run a pro league in Viperball, where every game is played out snap by snap."
- The home page title is "Viperball: football from the future". The image alt text no longer uses a dash. Added `og:image:secure_url` and a canonical link. A page can set its own description with a `description` block.

## Broken faces on the server (same day)
- Faces showed as broken images on the deployed site. `stats_site/face_gen.py` draws them with Pillow, which was installed in the build container by other tools but was never in `requirements.txt`, so the server's face route failed.
- Pillow is now in `requirements.txt` (pinned 12.3.0), `pyproject.toml` and `uv.lock`. A test fails if it drops out of either file.

## Week scoreboard (same day)
- The owner called "Away team on top." slop and said the week results were impossible to sort or search. The line is gone, and the results are now a scoreboard modeled on the college scores pages at Fox Sports and ESPN.
- Controls: week picker, Show (Top 25 by default, in rank order; All games split into conference sections; your teams; or one conference), a team search, and a sort (by conference, closest first, biggest margin, most points, ranked teams first). The choices stay in the address, so a filtered view can be shared or bookmarked.
- Each game is a card: status and note, rank going into the week, school color, name, record after the week, score, a marker on the winner, the top kick passer, rusher and receiver, and links to watch it and the box score. Your games carry an accent edge.
- Games are grouped under their conference; games between conferences sit under Non-conference, and bowls and playoffs have their own group.
- ESPN and Fox Sports Australia refused automated page reads, so only the Fox Sports US page was read directly.
- After the owner shared ESPN phone screenshots: games are now compact rows like ESPN's list (rank in small type before the name, the winner in bold with a marker, the loser grayed, status and a Watch button to the right of a divider, dotted lines between games). The Show menu reads Top 25, All conferences, then each conference, then Your teams. Top performers show on wider screens only.
- The finished game page has a strip of the week's other scores across the top, your games first, with the open game outlined and an All scores link. The breadcrumb's week link goes to the scoreboard.
- Standings follow ESPN's standings page: an All conferences menu and a team search at the top, then one table per conference with Conference (W-L, Pct, GB, point difference) and Overall (W-L, Pct, PF, PA, Home, Away, Streak) bands, the poll rank before the name, school color, your teams highlighted, and the team column pinned while the numbers scroll on phones. Percentages read .500 as in box scores. The old full table and the efficiency table moved under "Advanced numbers" and follow the same filter. Every column still sorts. The conference race bars were dropped; GB carries the same news.
- From Fox Sports Australia screenshots: the game page opens on a banner in the two schools' colors with the big score and an FT badge; the recap headline is now the page title; a score worm shows the margin after every play with quarter lines and how far each side led; team stats are mirrored bars in school colors. The week page has arrows either side of the week picker. A scoring breakdown under each record (like an AFL 14.15) was tried and removed: that notation belongs to Australian rules, and Viperball scores don't work that way.
- Line-ups tab on the game page, after Fox Sports Australia's team sheet: both sides side by side in position order, each player a compact card with face, initial and surname, position and number, linking to the player. Only players who took a snap are listed. Phone spacing across the site was tightened (smaller gaps between sections and smaller heading margins) so less of a phone screen goes to white space.
- Standings tab on the game page, after Fox Sports Australia's Ladder tab: each team's conference table with both teams in the game highlighted, and a link to every conference.
- The owner called "Plays that decided it" slop: drawn squiggles on a field sketch, invented titles like "Lead change" and "Go ahead touchdown", and Watch it buttons. It is replaced by a plain scoring summary, as on ESPN and Fox: every score with quarter, clock, a team badge in school colors, what happened, and the score after it, with the scoring side in bold. The sketch, the picker that chose the "deciding" plays and the field macro behind them were deleted.

## Game style setup screens (same day)
- The owner asked for Quick game and New season to feel like a video game's team select instead of a form.
- A shared team picker (`templates/_team_picker.html`, `static/team_picker.js`) shows one school as a card in its colors, with a badge, mascot, conference, hometown and five team ratings (speed, kicking, laterals, defense, stamina). Arrows and the arrow keys step through schools; a search list jumps to one. The native select stays in the form, so it works without scripts and the form fields did not change. School cards are built once per server (`_team_cards` in router.py, about a third of a second for 205 schools).
- Quick game: a dark stadium screen titled QUICK GAME, AWAY and HOME pickers with VS between them (two random schools to start), weather as six icon tiles, the seed tucked under a disclosure, and a big KICK OFF button. The tool links became small pills.
- New season: the same dark look, numbered steps (Your schools, Format, Options), the picker for each school you coach, big playoff size buttons and a START SEASON button in the bottom bar.

## Old pages brought into the new style: college season pages
- Pages: schedule, polls, newspaper, players, team stats, KenPom, luck, referees, referee, the analytics portal, ratings, ratings glossary, injuries, bracketology, playoffs, awards, alumni, alumni profile, DraftyQueenz, save file, compare, head to head, coach and defensive calls, plus the shared matchup list.
- A shared kit, `stats_site/templates/college/_season_kit.html`, holds what these pages repeat: the season tab strip (now the same list on every page, with Newspaper and Compare added), pill rows for sort and category choices, a conference menu, a find a team box that hides rows as you type, big number figures, key and value tables, glossaries and the ESPN style table rules with the team column pinned on phones. Each page imports it and adds its own small style block in the head.
- Search and filters: team search on schedule, polls, players, team stats, KenPom, luck, ratings, alumni and referees; conference menus on polls, injuries, team stats, KenPom, luck, players and alumni. Injuries now shows every conference at once with a switch for only teams with injuries, instead of a blank page until a conference was picked. The search box keeps its text in the address. Every table still sorts by its headings.
- The old link bars of tiny type became pills, old dark form controls became the standard fields, metric tiles became the figures used on the team page, and inline colors from the old dark theme were removed. The playoff bracket and bowl cards had no styles at all; they now have them.
- Copy: dashes and arrows out of headings and notes, sentence case headings ("Luck rankings", "Head to head", "Playoff bracket", "Rank in each system"), status words in sentence case instead of capitals.
- router.py: only the ratings glossary route changed. Its Markdown to HTML step no longer writes inline styles or extra breaks, and it skips the file's own title since the page has one.
- Left as is: `college/analytics.html` is not served by any route (the analytics portal replaced it). The coach page keeps "Program Leadership" and "Season-by-season Career Evidence" because tests look for those exact words. Field zone labels in the analytics heat map and the analytics view names come from `analytics_portal.py` and still use an en dash and an ampersand. In the dev league every team stats row reads conference "Other"; that comes from the season data, not the page.
- Checked at 1440 and 390 wide on a four week league and a finished season with playoffs: no page scrolls sideways. Alumni pages need dynasty mode, so they were rendered with sample data instead.

## Old pages brought into the new style: dynasty, my team, tools and saves
- Pages: the dynasty list, New dynasty and the dynasty hub; my team (home, retention, transfer portal, finalize); the seven recruiting pages; the ten archive pages; Saves, Search, Export, Compare runs, Playbooks, Sprite pools and the College list. The faces page was already in the new style and was left alone.
- A shared kit, `templates/_career_kit.html`, holds what these pages have in common: big figures in Departure Mono (`ck-tiles`), position chips, star ratings, status pills, inline offer and bid forms, numbered steps, link cards, filter pills, notes for empty states, and the tab strips for tools, recruiting and archives. Each page loads it in its head block, so base.html did not change.
- New dynasty is now a setup screen in the same dark game style as New season: numbered steps (Your coach, Your program, League format, Options), the team picker for the program, playbook choices beside it, the program archetypes as cards, big playoff size buttons and a CREATE DYNASTY bar. The form still posts the same field names. The route now passes the school cards to the page (`team_cards`), the only router.py change.
- The dynasty hub reads like a career home: the program and the coach's career figures in a dark panel, this year's next action beside it (set up the season, play the season or go to the offseason), then tabs for this year, programs, team history, awards and the record book. The offseason shows its four steps with the current one marked. Every form, action and field name is unchanged; the NIL, portal, recruiting, finalize and start season forms were each run through on a dev dynasty.
- My team pages share the same step strip (team home, retention, transfer portal, finalize and play, plus Playbooks), a dark status panel with the round, slots, budget or week, and the roster tables with chips and stars.
- Copy: headings in sentence case ("Offseason actions", "Signing log", "High school rankings"), status words no longer in capitals, arrows and dashes out of headings and notes. The my team test in `tests/test_ui_unslop.py` now looks for "Offseason actions".
- Playbooks keeps every id the editor script uses; the Phaser field preview was checked in a browser with no script errors.
- Left as is: every `/stats/recruiting/` address still redirects to the dynasty list (the recruiting hub was retired in favor of the dynasty hub). The recruiting templates were restyled anyway and checked by rendering them with sample data, so they are ready if the pages come back.
- Checked at 1440 and 390 wide: no page scrolls sideways. A hidden table heading label pushed the dynasty portal table past the phone width, and the file picker on Saves did too; both are fixed.

## Old pages brought into the new style: other leagues
- Pages: pro (league list, standings, schedule, stat leaders, team stats, playoffs, team, player, box score), WVL (league list, standings, careers, schedule, history, club, player and the shared header), high school (overview, state, team) and international (overview, rankings, team stats, World Cup, World Cup stats, confederation, confederation stats, nation, player, box score).
- Two shared files hold what these pages repeat: `templates/_league_style.html` (page head with actions, big figures, the college standings table look with the team column pinned on phones, scoreboard rows, rating meters, player head, empty state cards) and `templates/_league_macros.html` (a scoreboard row, a result word, a rating meter and plain words for stage names). Box scores also load `templates/_league_game_style.html`. Small partials: `pro/_tabs.html`, `international/_tabs.html`, `international/_new_cycle.html`, `international/_matches.html`, `international/_leaders.html`, `high_school/_games.html`.
- Patterns reused from the college pages: the week page scoreboard rows with a week picker and team search (pro and WVL schedules, World Cup and confederation results, high school postseason), the standings page table with bands, a division menu and team search (pro standings), the team page roster grouped by position with rating meters (pro and nation rosters), the player page head, ratings meters and key and value tables (pro and international players), and the game page dark score band (pro and international box scores).
- The box scores keep the class names the Copy Box Score button reads. Sections it skips (game context, play distribution, plays per quarter, drive summary, play by play) now sit in a section element, so the copy still skips them after the headings went to sentence case.
- Fixes found on the way: the pro schedule read its weeks wrongly and showed question marks for every team; it now lists each week. The pro box score always gave a server error because a college only helper read the pro schedule; the route now catches that (router.py, `pro_game`). The pro team stats bonus tab gave a server error from a missing field; it now uses games played. The scoring profile note named an undefined game and could fail.
- International pages with no cycle (World Cup, World Cup stats, team stats, a confederation and its stats) now render with an empty state and a link to start a cycle instead of a 404 (five small edits in router.py). A match page with no cycle still returns 404.
- Copy: no capitals or dashes in titles ("WVL career league", "Stat leaders", "World Cup stat leaders"), column heads in plain words where they fit, stage keys as words ("Group A", "Quarterfinals").
- Left as is: `wvl/game.html`, `wvl/stats.html`, `wvl/team_stats.html`, `wvl/playoffs.html`, `wvl/economy.html`, `wvl/coaching.html` and `wvl/data.html` are not served by any route, so they were not changed. The high school tabs still link to the recruiting pages, which redirect to the dynasty list. Pro rosters have no faces in the data, so the roster has no face column.
- Checked at 1440 and 390 wide on a dev server with a pro league through the playoffs, a WVL league, a full FIV cycle and a dynasty for high school: all 29 pages return 200, none scroll sideways and none log a script error. The Copy Box Score output was checked on a pro game.

## After a sim: land on the scores (same day)
- The owner said finishing a run of games dropped them on a plain page. When a sim job ends, the season page now goes to that week's scoreboard instead of reloading itself (`_job_landing` in router.py, `next` in job.json). After "Simulate remaining games" it opens the final week with a line saying which weeks were played and links to the standings and poll. Bowls and playoffs land on their own week's scores.
- The season home shows the latest week as a grid of score cards (your games first, then ranked games) instead of one sentence and a button.
- The stadium banner on the season home is no longer covered by the title panel; the title sits under it.
- The banners are AI generated pixel art from the old PixelLab pool, and the lettering on their stands (for example "OLUMEN", "TERAS SPRITIE") is made up text from the image model, not real words.

## Banners: no lettering, more looks, one per school (same day)
- The PixelLab banners had made up lettering on their stands. Every banner prompt now ends with a firm request for no text and blank signs, scoreboards and banners (PixelLab's negative prompt field is deprecated, so it lives in the prompt), and asks the model to follow the text more closely.
- Prompts now mix five things per image: stadium type (12, from a horseshoe to high school bleachers, lakeside, mountain, desert, coastal, snowy north), camera spot (6), time of day (6), weather (7) and crowd (6), plus colors.
- Each school can have its own banner in its colors (`team_<school>.png`), used on its team page and on the season home when you coach it; schools without one fall back to a league banner. The Sprites page explains where each kind shows, shows a sample prompt, and has a "Make school banners" button that makes a few at a time (`/generate-teambanner-pool?count=`).
- A PixelLab key was added to this cloud environment through the secure credential form. The first test call failed: the account has used 40 of 40 generations and has 0 credits, so no new banners were made yet.

## Bowl games on one page (Nov 30)
- The engine gives each bowl its own week number (1001, 1002 and up). The week scores page treated each one as its own week, so the week picker listed "Bowl games" once per bowl and each page showed a single bowl.
- Every bowl now shares one scores page (`/week/1001`, and any bowl week opens it). Each card still links to its own box score at its own week. The picker lists "Bowl games" once, the game page's scores strip shows every bowl, and a bowl game's breadcrumb and "See every result" lead back to the bowl page. Finishing the bowls lands on that page.
- On phones the scores rows cut school names short ("Johns H…") because the status column took a third of the width. On phones the status, note, Box score and Watch now sit in one row under the teams, names get the full width and wrap instead of cutting off.
- Playoff round pages grouped their games under "Non-conference". Every postseason page now shows one section named for the round or "Bowl games". On phones the week picker takes the full width, so round names like "National championship" fit instead of reading "First".
