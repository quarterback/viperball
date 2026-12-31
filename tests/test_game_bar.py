"""The game bar and the Back button.

The desktop window has no browser buttons, and a team, player or game page
used to have no way back to Standings or the Schedule. Players got lost and
restarted the game to find their season again. These checks hold the fix:
Back and Forward on every page, and the game's own menu on every page of a
season.
"""
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from stats_site import router as site

SID = "11111111-2222-3333-4444-555555555555"


def _request(path):
    return SimpleNamespace(url=SimpleNamespace(path=path))


def _with_session(monkeypatch, dynasty=None):
    season = SimpleNamespace(name="Test Season")
    sessions = {SID: {"season": season, "dynasty": dynasty}}
    monkeypatch.setattr(site, "_get_api", lambda: {"sessions": sessions})


def test_every_page_of_a_season_gets_the_same_menu(monkeypatch):
    _with_session(monkeypatch)
    for tail in ("", "standings", "team/Navy", "player/Navy/A%20B", "game/3/0", "coach/Navy/dc"):
        bar = site._game_bar(_request(f"/stats/college/{SID}/{tail}"))
        assert bar and bar["name"] == "Test Season" and bar["hub"] == f"/stats/college/{SID}/"
        assert [i["label"] for i in bar["items"]][:3] == ["Overview", "Standings", "Schedule"]
    on = lambda tail: [i["label"] for i in site._game_bar(_request(f"/stats/college/{SID}/{tail}"))["items"] if i["on"]]
    assert on("") == ["Overview"] and on("standings") == ["Standings"]
    assert on("game/3/0") == ["Schedule"]          # a game belongs to the schedule
    assert on("team/Navy") == []                   # a team page lights nothing up


def test_pages_outside_a_game_have_no_game_menu(monkeypatch):
    _with_session(monkeypatch)
    for path in ("/stats/", "/stats/college/", "/stats/college/new", "/stats/pro/", "/stats/search",
                 "/stats/college/99999999-2222-3333-4444-555555555555/"):
        assert site._game_bar(_request(path)) is None


def test_alumni_is_offered_only_in_a_dynasty(monkeypatch):
    # The Alumni page needs a dynasty. Offered in a plain season it was a dead link.
    _with_session(monkeypatch)
    plain = site._game_bar(_request(f"/stats/college/{SID}/"))
    assert "Alumni" not in [m["label"] for m in plain["more"]]
    _with_session(monkeypatch, dynasty=SimpleNamespace(dynasty_name="My Dynasty", current_year=2030))
    dyn = site._game_bar(_request(f"/stats/college/{SID}/standings"))
    assert "Alumni" in [m["label"] for m in dyn["more"]]
    assert dyn["name"] == "My Dynasty, year 2030" and dyn["hub"] == f"/stats/dynasty/{SID}/"
    assert dyn["items"][0]["label"] == "Dynasty"


def test_back_and_forward_are_on_every_page():
    app = FastAPI()
    app.include_router(site.router, prefix="/stats")
    client = TestClient(app)
    for path in ("/stats/", "/stats/saves", "/stats/credits", "/stats/pro/", "/stats/search"):
        page = client.get(path).text
        assert 'id="hist-back"' in page and 'id="hist-fwd"' in page, path
        assert 'id="game-return"' in page, path


def test_the_bar_is_short_and_the_modes_are_behind_menu():
    # Ron's choice: Back, the football, Menu and your game on every page.
    app = FastAPI()
    app.include_router(site.router, prefix="/stats")
    page = TestClient(app).get("/stats/saves").text
    assert '<header class="topbar short' in page
    head = page.split('<header class="topbar short', 1)[1].split("</header>", 1)[0]
    for group in ("Play", "Your program", "Betting", "Library"):
        assert f'<span class="mg-h">{group}</span>' in head
    assert head.count('<a title="') == 13            # every mode is still reachable
    assert 'id="nav-toggle"' in head
