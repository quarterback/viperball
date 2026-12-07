"""Timeouts, college replay review and officiating scorecards.

Six timeouts a game and one per overtime period; replay review only in
college games; reviews reverse only calls the officials really got wrong;
the S&C coach's replay judgment decides how well a staff challenges; every
college game scores its crew; postseason crews come from the best rated
officials."""
import os
import random
import statistics

import pytest

from engine import officiating as off
from engine.game_engine import (GAME_TIMEOUTS, OT_TIMEOUTS_PER_PERIOD, GameState,
                                ViperballEngine, load_team_from_json)
from engine.referee_card import RefereePool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEAMS = sorted(os.listdir(os.path.join(ROOT, "data", "teams")))


def _game(i, level="college"):
    random.seed(4100 + i)
    h = load_team_from_json(os.path.join(ROOT, "data", "teams", TEAMS[(i * 7) % len(TEAMS)]))
    a = load_team_from_json(os.path.join(ROOT, "data", "teams", TEAMS[(i * 7 + 3) % len(TEAMS)]))
    return ViperballEngine(h, a, seed=4100 + i, officiating_level=level).simulate_game()


@pytest.fixture(scope="module")
def college_games():
    return [_game(i) for i in range(6)]


def test_six_timeouts_a_game_and_one_per_overtime_period():
    assert GAME_TIMEOUTS == 6 and OT_TIMEOUTS_PER_PERIOD == 1
    st = GameState()
    assert st.home_timeouts == st.away_timeouts == 6


def test_timeouts_used_and_left_add_up_to_six(college_games):
    for g in college_games:
        if any(p["quarter"] > 4 for p in g["play_by_play"]):
            continue
        for side in ("home", "away"):
            s = g["stats"][side]
            assert s["timeouts_used"] + s["timeouts_remaining"] == 6


def test_college_games_have_a_scorecard_and_reviews_only_reverse_real_mistakes(college_games):
    for g in college_games:
        ref = g["referee"]
        assert ref["replay_review"] is True
        sc = ref["scorecard"]
        for key in ("calls", "errors", "expected_errors", "accuracy", "expected_accuracy",
                    "impact", "favor", "overturned", "value"):
            assert key in sc
        assert sc["calls"] >= sc["errors"] >= sc["overturned"]
        assert 0 <= sc["accuracy"] <= 100
        # Every reversal is on the crew's record as a call it got wrong.
        reversed_ = sum(1 for r in ref["review_log"] if r["overturned"])
        assert reversed_ == sc["overturned"] == ref["overturned_calls"]
        # A coach's challenge needs a challenge to spend.
        assert ref["home_challenges_remaining"] >= 0 and ref["away_challenges_remaining"] >= 0


def test_pro_games_keep_their_old_challenges_and_high_school_has_no_review():
    pro = [_game(i, level="pro") for i in range(4)]
    for g in pro:
        ref = g["referee"]
        assert ref["replay_review"] is False and ref["review_log"] == []
        assert not any("BOOTH REVIEW" in p["description"] for p in g["play_by_play"])
    # The old pro challenge (spot, turnover, catch, short touchdown) still runs.
    assert sum(g["referee"]["challenged_calls"] for g in pro) > 0
    hs = _game(0, level="high_school")
    assert hs["referee"]["challenged_calls"] == 0 and hs["referee"]["review_log"] == []
    assert not any("CHALLENGE" in p["description"] or "REVIEW" in p["description"]
                   for p in hs["play_by_play"])


def test_missed_fouls_and_pre_snap_flags_are_never_challenged(college_games):
    for g in college_games:
        for r in g["referee"]["review_log"]:
            assert r["what"] in ("flag", "spot", "score", "kick", "turnover", "ejection")


def _challenge_rate(eye, n=60000, seed=3):
    rng = random.Random(seed)
    thrown = won = 0
    for _ in range(n):
        wrong = rng.random() < 0.035
        belief = off.replay_belief(wrong, eye, off.FLAG_PRIOR, rng)
        if off.wants_challenge(belief, rng.uniform(0.7, 1.8)):
            thrown += 1
            won += wrong and rng.random() < 0.72
    return thrown / n, won / max(1, thrown)


def test_sharp_replay_judgment_challenges_less_and_wins_more():
    poor_rate, poor_win = _challenge_rate(0.1)
    avg_rate, avg_win = _challenge_rate(0.5)
    elite_rate, elite_win = _challenge_rate(0.9)
    assert poor_rate > avg_rate > elite_rate
    assert poor_win < 0.3 < avg_win < 0.55 < elite_win


def test_video_shows_plain_view_fouls_more_than_holding():
    assert off.video_proof("False Start") > off.video_proof("Facemask") > off.video_proof("Holding")


def test_an_overturned_call_counts_half():
    class Crew:
        level = "college"
        call_log = [{"kind": "phantom", "wrong": True, "x": 0.0, "raw": 2.0, "actual": 0.0,
                     "benefit": "home", "overturned": True}]
        review_log = []
        x_errors_extra = 0.0
        x_impact_extra = 0.0
    sc = off.scorecard(Crew)
    assert sc["impact"] == 0 and sc["overturned"] == 1
    assert sc["value"] == pytest.approx(-1.0)


def test_sc_replay_rating_is_stable_and_counts_in_overall():
    from engine import front_office as fo
    sc = {"kind": "sc", "id": "SC-0000cafe", "fitness": 60, "speed": 60, "physio": 60, "line_play": 60}
    first = fo.sc_replay(sc)
    assert 25 <= first <= 95 and sc["replay"] == first
    assert fo.sc_replay({"kind": "sc", "id": "SC-0000cafe"}) == first
    assert "replay" in fo.SC_RATINGS
    assert fo.sc_overall(sc) == round((60 * 4 + first) / 5)


def _rated_pool():
    pool = RefereePool(seed=11)
    pool.generate(30)
    games = [_game(i) for i in range(2)]
    rng = random.Random(5)
    for week in range(1, 7):
        for g in games:
            crew = pool.assign_crew(rng, week=week)
            pool.record_game(crew, dict(g, week=week))
    return pool


def test_postseason_crews_are_the_best_rated_officials_not_yet_working_that_week():
    pool = _rated_pool()
    ranked = [c.full_name for c in pool.ranked()]
    rng = random.Random(1)
    first = pool.assign_crew(rng, is_playoff=True, week=901)
    second = pool.assign_crew(rng, is_playoff=True, week=901)
    assert first == ranked[:3]
    assert second == ranked[3:6]
    # One postseason game an official a season: the next week starts with
    # the best officials who have not worked one yet.
    assert pool.assign_crew(rng, is_playoff=True, week=902) == ranked[6:9]
    ratings = [c.rating for c in pool.ranked()]
    assert ratings == sorted(ratings, reverse=True)
    assert statistics.pstdev(ratings) > 0


def test_officials_pages_show_ratings_and_scorecards(tmp_path, monkeypatch):
    monkeypatch.setenv("VIPERBALL_DB_PATH", str(tmp_path / "refs.db"))
    from urllib.parse import quote
    from fastapi.testclient import TestClient
    import api.main as api
    client = TestClient(api.app)
    sid = client.post("/sessions", json={}).json()["session_id"]
    base = f"/sessions/{sid}"
    client.post(base + "/dynasty", json={"coach_team": "Gonzaga", "dynasty_name": "Refs"}).raise_for_status()
    client.post(base + "/dynasty/start-season", json={"ai_seed": 20261204}).raise_for_status()
    client.post(base + "/season/simulate-week", json={}).raise_for_status()
    page = client.get(f"/stats/college/{sid}/referees")
    assert page.status_code == 200
    for text in ("Rating", "Acc%", "Above exp", "Favor/G", "Overturned", "postseason"):
        assert text in page.text, text
    pool = api.sessions[sid]["season"].referee_pool
    worked = next(c for c in pool.ranked() if c.career_games)
    prof = client.get(f"/stats/college/{sid}/referee/{quote(worked.full_name)}")
    assert prof.status_code == 200
    for text in ("Scorecard", "Expected accuracy", "Points saved", "Favor per game", "Saved"):
        assert text in prof.text, text
    assert worked.game_log[-1].has_scorecard
