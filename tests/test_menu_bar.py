"""The menu bar, Back, and pages that show one section at a time.

Players got lost in the desktop game and restarted it to find their season.
The window has no browser buttons, the old bar listed every mode but not the
game being played, and some pages were dozens of screens tall. These checks
hold the fix: one menu bar on every page with Back and Forward, the same
menus wherever you are, the button that plays the next step, and long pages
split into views.
"""
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from stats_site import router as site

SID = "11111111-2222-3333-4444-555555555555"


def _request(path, cookies=None):
    return SimpleNamespace(url=SimpleNamespace(path=path), cookies=cookies or {})


def _with_session(monkeypatch, dynasty=None, phase="regular", mine=True):
    season = SimpleNamespace(name="Test Season", get_last_completed_week=lambda: 6)
    sessions = {SID: {"season": season, "dynasty": dynasty, "phase": phase}}
    monkeypatch.setattr(site, "_get_api", lambda: {"sessions": sessions})
    monkeypatch.setattr(site, "_my_team_sid", lambda request=None: SID if mine else None)


def _menus(bar):
    return {m["label"]: m for m in bar["menus"]}


def _lit(bar):
    return [(m["label"], i["label"]) for m in bar["menus"] for i in m["items"] if i.get("on")]


def test_the_same_menus_on_every_page_once_a_game_is_loaded(monkeypatch):
    _with_session(monkeypatch)
    paths = [f"/stats/college/{SID}/{t}" for t in ("", "standings", "team/Navy", "player/Navy/A%20B", "game/3/0")]
    paths += ["/stats/", "/stats/biscuit", "/stats/search", "/stats/saves", "/stats/pro/", "/stats/my-team/portal"]
    for path in paths:
        bar = site._menu_bar(_request(path))
        assert [m["label"] for m in bar["menus"]] == ["Game", "Season", "Stats", "My team", "Biscuit", "Tools"], path
        assert bar["game"]["name"] == "Test Season" and bar["game"]["hub"] == f"/stats/college/{SID}/"
    season = [i["label"] for i in _menus(bar)["Season"]["items"]]
    assert season[:3] == ["Overview", "Schedule", "Standings"] and "Awards" in season


def test_the_bar_shows_where_you_are(monkeypatch):
    _with_session(monkeypatch)
    lit = lambda path: _lit(site._menu_bar(_request(path)))
    assert lit(f"/stats/college/{SID}/") == [("Season", "Overview")]
    assert lit(f"/stats/college/{SID}/standings") == [("Season", "Standings")]
    assert lit(f"/stats/college/{SID}/game/3/0") == [("Season", "Schedule")]     # a game belongs to the schedule
    assert lit(f"/stats/college/{SID}/players") == [("Stats", "Players")]
    assert lit("/stats/my-team/portal") == [("My team", "Transfer portal")]
    assert lit("/stats/saves") == [("Game", "Saves")]
    assert lit("/stats/dynasty/") == [("Game", "Dynasties")]


def test_the_play_button_names_the_next_step(monkeypatch):
    _with_session(monkeypatch)
    play = site._menu_bar(_request("/stats/search"))["play"]
    assert play == {"what": "week", "label": "Simulate week 7", "action": f"/stats/college/{SID}/advance"}
    _with_session(monkeypatch, phase="playoffs_pending")
    assert site._menu_bar(_request("/stats/"))["play"]["label"] == "Play playoffs"
    _with_session(monkeypatch, phase="complete")
    assert site._menu_bar(_request("/stats/"))["play"] is None


def test_no_game_means_no_game_menus(monkeypatch):
    monkeypatch.setattr(site, "_get_api", lambda: {"sessions": {}})
    bar = site._menu_bar(_request("/stats/"))
    assert [m["label"] for m in bar["menus"]] == ["Game", "Biscuit", "Tools"]
    assert bar["game"] is None and bar["play"] is None
    every = [i["label"] for i in _menus(bar)["Game"]["items"] if "label" in i]
    for mode in ("College seasons", "Dynasties", "Pro", "WVL", "High School", "International", "Saves", "Archives"):
        assert mode in every                         # every mode is still reachable


def test_a_dynasty_gets_its_own_menu_and_alumni(monkeypatch):
    _with_session(monkeypatch)
    assert "Dynasty" not in _menus(site._menu_bar(_request(f"/stats/college/{SID}/")))
    dynasty = SimpleNamespace(dynasty_name="Navy Years", current_year=2031)
    _with_session(monkeypatch, dynasty=dynasty)
    bar = site._menu_bar(_request(f"/stats/college/{SID}/alumni"))
    assert bar["game"]["name"] == "Navy Years, year 2031" and bar["game"]["hub"] == f"/stats/dynasty/{SID}/"
    assert [i["label"] for i in _menus(bar)["Dynasty"]["items"]] == ["Dynasty home", "Alumni", "Finances and NIL"]
    assert _lit(bar) == [("Dynasty", "Alumni")]


def test_the_page_shell_draws_the_bar_in_words():
    app = FastAPI()
    app.include_router(site.router, prefix="/stats")
    page = TestClient(app).get("/stats/saves").text
    head = page.split('<header class="topbar', 1)[1].split("</header>", 1)[0]
    assert '<button type="button" id="hist-back"' in head and ">Back</button>" in head
    assert ">Forward</button>" in head and ">Menu</button>" in head
    assert '<details class="mb-menu" name="vb-menubar">' in head
    assert 'class="active" aria-current="page">Saves</a>' in head
    # Words, not arrow or menu glyphs (docs/ui-decisions.md).
    for glyph in ("&#8592;", "&#8594;", "&#9776;", "\u2190", "\u2192", "\u25be", "\u2630"):
        assert glyph not in head


def test_long_pages_show_one_section_at_a_time():
    from pathlib import Path
    folder = Path(site.__file__).parent / "templates" / "college"
    for name in ("standings", "team", "player", "awards", "ratings"):
        text = (folder / f"{name}.html").read_text()
        assert "vw.switch(" in text, name
    views = (folder / "_views.html").read_text()
    assert 'aria-current="page"' in views and "?view=" in views
