"""Kick passes and snap kicks come from a player on the field at the snap."""
from engine import ViperballEngine, load_team_from_json
from engine.game_engine import V2_ENGINE_CONFIG


def test_live_kickers_are_on_the_field():
    assert V2_ENGINE_CONFIG.get("live_kickers_on_field") is True
    fr = ViperballEngine(load_team_from_json("data/teams/indiana.json"),
                         load_team_from_json("data/teams/alabama.json"), seed=7).simulate_game()
    checked = 0
    for p in fr["play_by_play"]:
        lineup = (p.get("snap_lineup") or {}).get("offense") or []
        if p.get("play_type") in ("kick_pass", "drop_kick") and p.get("players") and lineup:
            assert p["players"][0] in lineup, (p["play_number"], p["players"][0])
            checked += 1
    assert checked > 20
