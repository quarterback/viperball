"""Every team style keeps its Viperball name and shows a football one.

The style menus read "Ironclad (Power I)", and each choice gets a scouting
card from the engine's own numbers. Every offense, defense and special teams
style needs a football name, and the cards must cover every style.
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("VIPERBALL_DB_PATH", os.path.join(tempfile.mkdtemp(), "styles.db"))


def test_every_style_has_a_football_name_and_card():
    from engine.game_engine import DEFENSE_STYLES, OFFENSE_STYLES, ST_SCHEMES
    from stats_site.style_scouting import DEFENSE_FOOTBALL, OFFENSE_FOOTBALL, ST_FOOTBALL, scouting
    assert set(OFFENSE_FOOTBALL) == set(OFFENSE_STYLES)
    assert set(DEFENSE_FOOTBALL) == set(DEFENSE_STYLES)
    assert set(ST_FOOTBALL) == set(ST_SCHEMES)
    cards = scouting()
    for kind, styles in (("offense", OFFENSE_STYLES), ("defense", DEFENSE_STYLES), ("st", ST_SCHEMES)):
        assert set(cards[kind]) == set(styles)
        for card in cards[kind].values():
            assert card["football"] and card["bars"]
            assert all(0 <= v <= 100 for _, v in card["bars"])
    assert cards["offense"]["ironclad"]["formations"][0] == "heavy"
    assert cards["defense"]["fortress"]["alignment"] == "stacked"


def test_season_menus_read_both_names():
    from fastapi.testclient import TestClient
    import main
    html = TestClient(main.fastapi_app).get("/stats/college/new").text
    assert "Ironclad (Power I)" in html and "Fortress (46 Bear)" in html and "Aces (Standard Units)" in html
    assert 'name="h0_offense_style"' in html and "style_pick.js?v=" in html
