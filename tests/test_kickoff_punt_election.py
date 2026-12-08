"""Kickoff punt election, a rule under test behind an off switch (December 7, 2026)."""
import glob
import random

import engine.game_engine as G

FILES = sorted(glob.glob("data/teams/*.json"))


def _game(seed):
    random.seed(seed)
    home = G.load_team_from_json(FILES[2], fresh=True)
    away = G.load_team_from_json(FILES[8], fresh=True)
    return G.ViperballEngine(home, away, seed=seed).simulate_game()


def test_off_by_default():
    assert G.V2_ENGINE_CONFIG["kickoff_punt_election"] is False
    assert _game(5)["kickoff_punts"] == []


def test_elections_end_in_the_infraction_or_a_punt(monkeypatch):
    monkeypatch.setitem(G.V2_ENGINE_CONFIG, "kickoff_punt_election", True)
    kicks = [k for s in range(5, 9) for k in _game(s)["kickoff_punts"]]
    assert kicks
    for k in kicks:
        if not k["elected"]:
            continue
        assert k["kick"] in ("out_of_bounds", "out_of_bounds_accident", "in_play")
        if k["kick"].startswith("out_of_bounds"):
            assert k["start"] == min(80, k["delta_spot"] + 12)
