"""Elects as a league setting tied to coach traits, and the coach's charts (December 7, 2026)."""
import glob
import random

import engine.game_engine as G
from engine import decision_chart as DC

FILES = sorted(glob.glob("data/teams/*.json"))


def _game(seed, **kw):
    random.seed(seed)
    home = G.load_team_from_json(FILES[2], fresh=True)
    away = G.load_team_from_json(FILES[8], fresh=True)
    return G.ViperballEngine(home, away, seed=seed, **kw).simulate_game()


def test_only_a_tied_or_trailing_team_elects():
    kicks = [k for s in range(5, 10) for k in _game(s, elects=True)["kickoff_punts"]]
    elected = [k for k in kicks if k["elected"]]
    assert elected and all(k["lead"] <= 0 for k in elected)
    assert _game(5)["kickoff_punts"] == []


def test_team_stats_count_elects():
    r = _game(6, elects=True)
    el = [k for k in r["kickoff_punts"] if k["elected"]]
    assert r["stats"]["home"]["elects"] + r["stats"]["away"]["elects"] == len(el)


def test_coach_traits_set_the_margin():
    gambler = DC.elect_margin({"risk_tolerance": 75, "aggression": 70, "turnover_caution": 35})
    careful = DC.elect_margin({"risk_tolerance": 30, "aggression": 40, "turnover_caution": 75})
    assert gambler < DC.elect_margin({}) == DC.MARGIN_AVERAGE < careful
    assert DC.MARGIN_LOW <= gambler and careful <= DC.MARGIN_HIGH


def test_elect_chart_shape():
    rows = {r["label"]: r for r in DC.elect_chart()}
    assert rows["Tied"]["cells"][0]["call"] == "elect"
    assert rows["Down 17+"]["cells"][0]["call"] == "delta"
    # A discount on the return is 6: it cannot save a team down 7 at the end.
    assert rows["Down 7"]["cells"][-1]["call"] == "delta"
    assert rows["Down 6"]["cells"][-1]["call"] != "delta"


def test_a_short_clock_makes_the_return_worth_more():
    args = dict(delta_spot=25, penalty_spot=37)
    full = DC.elect_win_chances(-5, 0, 0, 1.0, **args)
    short = DC.elect_win_chances(-5, 0, 0, 0.1, **args)
    assert (short[2] - short[0]) / max(short[0], 1e-9) > (full[2] - full[0]) / full[0]


def test_charts_page_opens():
    from fastapi.testclient import TestClient
    import main
    r = TestClient(main.fastapi_app).get("/stats/charts")
    assert r.status_code == 200
    assert "6th down" in r.text and "Coach's call" in r.text and "Field goal" in r.text
