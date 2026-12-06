"""Discount and Interception Mark Rule (2026-12-01).

A discount (DTD) is an interception returned for a touchdown: 6 points.
The interceptor may instead mark the ball and take a free kick, an
unopposed snap kick worth 5. Made or missed, her team keeps the ball at its
Delta spot. Marks never earn a bonus possession.
"""
import os
import random

import pytest

from engine.box_score_ledger import scoring_ledger
from engine.game_engine import V2_ENGINE_CONFIG, ViperballEngine
from engine.play_log import encode_tape, tape_plays

ROOT = os.path.join(os.path.dirname(__file__), "..")


def _bm():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "bm", os.path.join(ROOT, "scripts", "benchmark_engine.py"))
    bm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bm)
    return bm


@pytest.fixture(scope="module")
def matchups():
    bm = _bm()
    teams, styles, pairs = bm.build_matchups(24, 11)
    return bm, teams, styles, pairs


def _engine(matchups, i=0, **kw):
    bm, teams, styles, pairs = matchups
    a, b = pairs[i]
    return ViperballEngine(teams[a], teams[b], seed=900 + i,
                           style_overrides=bm.overrides(styles, a, b), **kw)


def test_settings():
    assert V2_ENGINE_CONFIG["discount_points"] == 6
    assert V2_ENGINE_CONFIG["interception_mark_enabled"] is True
    assert V2_ENGINE_CONFIG["bonus_possessions"] is False


def test_ledger_counts_discounts_and_free_kicks():
    plays = [
        {"result": "int_return_td", "play_type": "kick_pass", "possession": "home",
         "snap_possession": "home", "home_score": 0, "away_score": 6},
        {"result": "interception_mark", "play_type": "lateral_chain", "possession": "away",
         "snap_possession": "away", "home_score": 5, "away_score": 6,
         "interception_mark": {"made": True, "marker": "KP3 A B"}},
        {"result": "interception_mark", "play_type": "kick_pass", "possession": "away",
         "snap_possession": "away", "home_score": 5, "away_score": 6,
         "interception_mark": {"made": False}},
    ]
    led = scoring_ledger(plays, {"home": 5, "away": 6})
    assert led["away"]["counts"]["discount"] == 1 and led["away"]["points"]["discount"] == 6
    assert led["home"]["counts"]["free_kick"] == 1 and led["home"]["points"]["free_kick"] == 5
    assert led["home"]["points"]["other"] == 0 and led["away"]["points"]["other"] == 0
    assert led["home"]["score_consistent"] and led["away"]["score_consistent"]


def test_mark_keeps_the_ball_at_the_delta_spot(matchups, monkeypatch):
    eng = _engine(matchups)
    eng.state.possession = "away"            # the interceptors
    eng.state.home_score, eng.state.away_score = 10, 4
    interceptor = max(eng.away_team.players, key=lambda p: p.kicking)
    detail = {"distance": 30}
    monkeypatch.setattr(random, "random", lambda: 0.0)    # the kick goes in
    play = eng._interception_mark_play(interceptor, 80, "home", detail, "X kick",
                                       dict(play_type="kick_pass", play_family="kick_pass",
                                            players_involved=[]))
    assert play.result == "interception_mark"
    assert eng.state.away_score == 9
    assert eng.state.possession == "away"
    # Delta spot from the score after the kick: trailing 9 to 10, own 21.
    assert eng.state.field_position == eng._delta_spot(-1) == 21
    assert eng.state.down == 1 and eng.state.yards_to_go == 20
    assert play.interception_mark["made"] and play.interception_mark["delta_spot"] == 21
    assert interceptor.game_marks == 1 and interceptor.game_free_kick_makes == 1
    assert "marks it and takes a free kick" in play.description

    monkeypatch.setattr(random, "random", lambda: 0.999)  # the kick misses
    play = eng._interception_mark_play(interceptor, 80, "home", detail, "X kick",
                                       dict(play_type="kick_pass", play_family="kick_pass",
                                            players_involved=[]))
    assert eng.state.away_score == 9 and eng.state.possession == "away"
    assert eng.state.field_position == eng._delta_spot(-1)
    assert not play.interception_mark["made"]
    assert interceptor.game_free_kick_attempts == 2 and interceptor.game_free_kick_makes == 1


def test_mark_choice_limits(matchups, monkeypatch):
    eng = _engine(matchups)
    eng.state.possession = "away"
    p = max(eng.away_team.players, key=lambda x: x.kicking)
    # Out of range: never a mark.
    assert eng._interception_mark_choice(p, 20, 5, "kick_pass") == (False, None)
    # Turned off: never a mark.
    monkeypatch.setitem(V2_ENGINE_CONFIG, "interception_mark_enabled", False)
    assert eng._interception_mark_choice(p, 85, 5, "kick_pass") == (False, None)
    monkeypatch.setitem(V2_ENGINE_CONFIG, "interception_mark_enabled", True)
    # A coordinator who always banks the points: a mark in range.
    monkeypatch.setitem(V2_ENGINE_CONFIG, "interception_mark_stc_base", 50.0)
    mark, detail = eng._interception_mark_choice(p, 85, 5, "kick_pass")
    assert mark and detail["distance"] == 25 and 0 < detail["make_chance"] < 1
    # A clear run to goal is a discount; no coordinator talks her out of it.
    mark, detail = eng._interception_mark_choice(p, 85, 60, "kick_pass")
    assert detail["stc_lean"] == 0.0


def test_mark_decision_weighs_the_situation(matchups, monkeypatch):
    """The refined decision (December 2026): tackle risk, her kicking, the
    score and the Delta restart, fatigue, the clock and the coaches."""
    eng = _engine(matchups)
    eng.state.possession = "away"
    eng.state.quarter, eng.state.time_remaining = 1, 500
    monkeypatch.setitem(V2_ENGINE_CONFIG, "interception_mark_read_noise", 0.0)
    assert V2_ENGINE_CONFIG["interception_mark_stc_base"] < 3.0   # less flat lean than before
    players = sorted(eng.away_team.players, key=lambda x: x.kicking)
    weak, strong = players[0], players[-1]

    def choose(p, ret=8, **state):
        for k, v in state.items():
            setattr(eng.state, k, v)
        return eng._interception_mark_choice(p, 75, ret, "kick_pass")[1]

    # Tackled at once: a return of a yard or two reads as contact now.
    assert choose(strong, ret=1)["tackle_risk"] > choose(strong, ret=15)["tackle_risk"]
    # Her own kicking.
    assert choose(strong)["kick_lean"] > choose(weak)["kick_lean"]
    # The score and the Delta restart: trailing leans to the mark, leading away.
    trailing = choose(strong, home_score=14, away_score=0)
    leading = choose(strong, home_score=0, away_score=14)
    assert trailing["delta_lean"] > 0 > leading["delta_lean"]
    assert trailing["score_diff"] == -14 and leading["score_diff"] == 14
    eng.state.home_score = eng.state.away_score = 0
    # Fatigue.
    strong.game_energy = 50.0
    tired = choose(strong)["fatigue_lean"]
    strong.game_energy = 100.0
    assert tired > choose(strong)["fatigue_lean"] == 0.0
    # The clock: late in a half a possession is worth less.
    assert choose(strong, quarter=2, time_remaining=30)["clock"] < 1.0
    assert choose(strong, quarter=3, time_remaining=30)["clock"] == 1.0
    eng.state.quarter, eng.state.time_remaining = 1, 500
    # The special teams coordinator: careful banks points, aggressive runs.
    base = choose(strong)["stc_lean"]
    monkeypatch.setattr(eng, "_st_preferences", lambda team: {"field_position_bias": 0.5})
    assert choose(strong)["stc_lean"] > base
    monkeypatch.setattr(eng, "_st_preferences", lambda team: {"return_aggression": 0.5})
    assert choose(strong)["stc_lean"] < base


def test_free_kick_has_no_rush(matchups):
    eng = _engine(matchups)
    eng.state.possession = "away"
    p = max(eng.away_team.players, key=lambda x: x.kicking)
    execution, weather = eng._free_kick_chance(p, 30, expected=False)
    base = eng._drop_kick_success_base(30, eng._kick_skill(p.kicking)) * eng._kick_angle(30)
    assert execution >= min(0.97, base) * 0.5
    assert eng._free_kick_chance(p, 30) == pytest.approx(execution * (1 - weather))


def test_returns_are_shorter_than_before():
    eng = ViperballEngine.__new__(ViperballEngine)
    eng._turnover_return = lambda y: y
    from types import SimpleNamespace
    avg = SimpleNamespace(speed=70, agility=70)
    random.seed(1)
    ys = [eng._interception_return_yards(avg, "lateral") for _ in range(3000)]
    assert sum(ys) / len(ys) < 22
    # Containment: long open field runs are rare.
    assert sum(1 for y in ys if y >= 50) / len(ys) < 0.01


def test_games_reconcile_and_marks_never_earn_a_bonus(matchups):
    seen_mark = False
    # Lateral intercepts are rare under the rugby passing model, so keep
    # playing past six games until a mark turns up.
    for i in range(len(matchups[3])):
        if i >= 6 and seen_mark:
            break
        r = _engine(matchups, i, bonus_possessions=True).simulate_game()
        plays = r["play_by_play"]
        final = {s: r["final_score"][s]["score"] for s in ("home", "away")}
        led = scoring_ledger(plays, final)
        for s in ("home", "away"):
            assert led[s]["score_consistent"] and led[s]["points"]["other"] == 0
            assert led[s]["counts"]["discount"] == r["stats"][s]["discounts"]
            assert led[s]["counts"]["free_kick"] == r["stats"][s]["free_kicks_made"]
        for j, p in enumerate(plays):
            if p.get("result") != "interception_mark" or j + 1 >= len(plays):
                continue
            seen_mark = True
            nxt = plays[j + 1].get("analytics_before") or {}
            assert not nxt.get("bonus_recipient")
            # Her team has the ball next.
            assert nxt.get("possession") == p["interception_mark"]["marker_side"]
    assert seen_mark


def test_play_text_says_discount_and_mark():
    from stats_site.play_text import lines
    names = {"home": "Home U", "away": "Away U"}
    disc = {"play_type": "kick_pass", "result": "int_return_td", "snap_possession": "home",
            "possession": "home", "players": ["ZB1 Ann Lee", "WB2 Bea Ray"],
            "description": "ZB1 quick kick — INTERCEPTED by KP3! Returned 40 yards for a DISCOUNT! +6",
            "home_score": 0, "away_score": 6, "quarter": 1, "time_remaining": 500,
            "field_position": 40, "down": 1, "yards_to_go": 20, "yards": 0}
    mark = dict(disc, result="interception_mark", home_score=0, away_score=11,
                description="ZB1 quick kick — INTERCEPTED by KP3, who marks it",
                interception_mark={"marker": "KP3 Cat Dee", "distance": 32, "made": True,
                                   "delta_spot": 9})
    out = lines([disc, mark], names)
    text = " ".join(f"{x.get('head', '')} {x.get('text', '')}" for x in out)
    assert "Discount" in text and "for a discount" in text
    assert "touchdown" not in text.lower()
    assert "marks the interception and takes a free kick" in text
    assert "keeps the ball at its own 9" in text
    assert "Cat Dee" in text


def test_tape_keeps_the_mark():
    p = {"play_type": "kick_pass", "result": "interception_mark", "players": [],
         "interception_mark": {"marker": "KP3 Cat Dee", "distance": 32, "made": False,
                               "delta_spot": 24}}
    back = tape_plays(encode_tape([p]))[0]
    assert back["interception_mark"] == {"marker": "KP3 Cat Dee", "distance": 32,
                                         "made": False, "delta_spot": 24}
