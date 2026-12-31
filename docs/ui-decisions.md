# UI decisions

Screens Ron approved or rejected, with the reason. Read before the next screen.

## Getting around (December 31, 2026)

- **Rejected: a website bar.** Thirteen modes listed across the top of every
  page. None of them was the game being played, so players got lost and
  restarted the game.
- **Rejected: patching that bar.** A second row with the season's sections,
  and later a Menu button that folded the modes away. Ron: it is "broken as
  is", and the menus should come from how game menus are designed.
- **Approved model: Tony La Russa Baseball.** One bar of a few named menus
  that drop down, the same on every screen. Ron: "it's not complicated. we
  can improve a model that worked".
- **Not the model: Out of the Park.** It does not work for Ron. Its three
  rows of menus and tabs were not copied. Its always present play button was.
- **Football Manager** is cluttered, but hiding things behind menus makes it
  easier to find your way. The long lists live inside menus for that reason.
- **Words, not signs.** Back, Forward and Menu are written out. No arrows and
  no three line menu sign. This follows Ron's Scrumptious UI guide.
- **Scrumptious UI** is used for navigation rules and its layout checker. It
  is not used to restyle the site.
- **Pro and WVL are on ice.** Not tested in a long time. Do not rework them
  until Ron asks.
- **Long pages are split by section**, one on screen at a time. A single long
  table is left whole.
- **The bracket is a screen of its own.** Ron sent a picture of a football
  game's playoff screen: rounds on both sides, the championship in the
  middle, all in one window. Viperball's bracket takes that form in its own
  look. The other game's art, colours and logos were not copied.
- **Approved: no path line.** Ron removed Home / College / season from the
  top of every page. The bar and Back do its job, and tables start higher.
- **One ad a page, at the foot.** The top ad pushed every table down. Ron
  asked for tables to start higher; the top slot was the cost. Easy to put
  back in `base.html` if he wants it.
- **Winners by weight, not by an arrow.** The scoreboard on the season
  overview dims the loser and sets the winner's score in bold.

## Type (December 31, 2026)

- **One scale of nine named sizes**, set at the top of `base.html`: micro
  12, small 14, body 16, lede 18, h3 22, h2 28, h1 up to 40, display up to
  56, jumbo up to 72. Every text size on the site is one of these names.
  Do not write a size in pixels.
- **12 is the floor.** Ron's Scrumptious UI guide asks for 14. Table
  headings, tags and text inside small fixed boxes stay at 12 so dense
  tables keep their columns. Raising them is a separate choice.
- **Left on their own sizes:** Biscuit (a brand of its own inside the game,
  with its own scale and style page), the title screen (one composed
  screen), and logos set in type.

