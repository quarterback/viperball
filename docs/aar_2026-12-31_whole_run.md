# AAR: the whole run, three games

Date: 2026-12-31

One long session across three of Ron's sports games: Play to Clinch
(tennis), Superinnings (baseball) and Viperball. Each game has its own
records for each piece of work. This one tells the whole run in one place,
with what is worth passing on.

## What was asked for, in order

1. Desktop builds of all three games for Windows and Mac, rebuilt on every
   change.
2. A start screen for each game, with Ron's pictures, a mark and a name
   face of his choosing.
3. A week advance in tennis that does not make you wait.
4. Credits that name Ron, and an About box that shows a real version.
5. Viperball, played as a desktop game, to stop losing the player.

## What shipped

**All three games**

- A Windows build and a Mac build, made by the repository on every merge
  and posted as a download. Each build starts the game and checks that it
  answers before it is posted.
- One file, `about.json`, holds the credits, the copyright line and the
  maker's name. The credits screen, the Mac About box and the Windows file
  details are all made from it. The version is the build date and build
  number. It used to read 0.0.0.
- "A Game by Ron Bronson" on every credits screen.

**Play to Clinch (tennis)**

- A title screen with Ron's pictures, the court mark and the name in PP
  Pangram Compressed. Pictures on the wait screens too.
- The choice between College and High School moved from a system box into
  the game's own window.
- A week advance that no longer redoes work it has already done.

**Superinnings (baseball)**

- A start screen with dark glass panels over Ron's ballpark pictures, the
  fastball mark and the name in PP Valve.
- Pictures between segments of a sim.

**Viperball**

- A football mark, Ron's photos in the menu and headers, garbled pixel
  banners removed.
- A credits screen in the style of an old game's credits, naming PixelLab
  and Midjourney for the art.
- One menu bar on every page: Back, Forward, the football, six named menus
  that drop down, the game's name, and the button that plays the next step.
- Long pages split into views. Standings went from 48,626 px to 1,590 px.
- A playoff bracket drawn as a bracket, on one screen.
- No path line and one ad at the foot, so tables start higher.
- One scale of nine text sizes in place of 33.

## What is worth passing on

**A website in a window is not a desktop game.** The Viperball pages linked
to each other well. The trouble was the window: it has no Back button, and
the bar listed thirteen modes without ever naming the game being played.
The only way back to a season was Continue on the main menu, which is why
restarting the game worked. None of this shows in a browser, where Back is
always there.

**Count before changing.** A script walked every page and wrote down what
each gave you for getting around. The season's own menu was on 19 of 72
kinds of page. Those numbers made the problem plain and gave something to
count again afterward.

**Two rounds of patches were the wrong answer.** The first fix added a
second row under the bar. The second folded the modes behind a button. Ron
called it broken as it stood and pointed at Tony La Russa Baseball: a few
named menus that drop down, the same on every screen. The third version was
built from that and from the manuals and pictures of the other games. It is
simpler than either patch. When the owner names a model that worked, start
from the model.

**Take what works from each game, not the whole game.** Out of the Park has
three rows of menus and tabs, and does not work for Ron. Its play button
that is always on screen does. Football Manager is cluttered, but hiding
long lists inside menus is right.

**Split a page by the questions it answers, not by its height.** Standings
held every conference and two league tables. A team page held a roster, a
staff, a schedule, stats, tactics and an edit form. Those became views with
their own addresses, so Back returns to the view you were on. A page that
is one long table was left whole, because it answers one question.

**A scale nobody uses is not a scale.** Viperball's pages set text in 33
different pixel sizes. Nine named sizes replaced them in one pass, and the
same 54 pages were measured before and after to show nothing broke: 50 pages
over the limit became 3, and no page gained a sideways scroll.

**A subject has its own form.** A bracket has early rounds on both edges
and the final in the middle. The page had the data and listed it in
columns. Drawing it in its own form put it on one screen.

**White type over a picture needs dark glass.** A soft dark fade read well
over dark pictures and failed over bright ones. A dark panel behind the
words works over every picture.

**A system box in front of the window is not a loading screen.** Tennis
asked College or High School in a system dialog before its window opened.
The first thing a player saw was not the game.

**Let the build check itself before it posts.** The Mac build of tennis
failed its start up check: every picture and style file answered "not
found" inside the Mac bundle, because the bundle links its data folder and
the code compared two spellings of one path. Nothing broken was posted.

**One file for credits and version.** With the credits in three places,
none of them named the maker and the About box read 0.0.0.

**Keys do not belong in files.** A paid service key was sitting in two
scripts in a public repository. It was removed, Ron replaced the key, and a
check now fails if one comes back.

**Check a worry before reporting it.** One listed risk was that going Back
could ask to send a form again. A look at all 37 form routes showed none of
them could. It should have been checked before it was written down.

## What went wrong along the way

- Credits were first a line in the footer. Ron wanted a screen of their own.
- The art tools were left out of Viperball's credits under an old rule. Ron
  wanted them named.
- A script that wraps parts of a page handled nested parts in the wrong
  order and broke the awards page. It was caught on the first load.
- The first bracket code assumed winners are paired in a fixed order. The
  engine pairs a top seed with the lowest winner, so each game's feeders
  are now found by following its teams back a round.
- Tests that read a section from a page's first view failed once pages had
  views. Six were pointed at the right view.
- A full test run was started late in the work and Ron stopped it. He tests
  by playing.

## Not checked

- No build was opened on a real Mac or Windows machine in this session.
  Every check ran in a browser or inside the build's own start up check.
- A Viperball dynasty was not played through in a browser.
- Brackets of 12, 16, 24 and 32 teams were laid out with made up games, not
  played ones.
- Three Viperball tests fail with and without this work and were left alone.

## Still open

- Viperball's season overview is 3 px too wide on a phone.
- Pro and WVL in Viperball are on ice until Ron asks.
- Tennis still keeps one world in each save file. The plan for save slots
  is written and not built.

## Where the detail is

- Viperball: `docs/information-architecture.md`, `docs/ui-decisions.md`,
  `docs/aar_2026-12-31_getting_around.md`,
  `docs/aar_2026-12-31_about_and_credits.md`,
  `docs/aar_2026-12-31_menu_art_and_football_mark.md`.
- Superinnings: `docs/aar-start-screen.md`, `docs/aar-about-and-credits.md`,
  `docs/ui-decisions.md`.
- Play to Clinch: `docs/AAR-title-screen-and-waiting-pictures.md`,
  `docs/AAR-week-advance-performance.md`,
  `docs/DESIGN-file-per-save-slots.md`.
