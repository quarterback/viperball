"""Scouting fog (engine/scouting.py) and the staff development stock (engine/dev_stock.py)."""
import copy
import inspect
import json
import random
from statistics import mean
from types import SimpleNamespace

from engine import dev_stock as D
from engine import scouting as S
from engine.coaching import generate_coaching_staff
from engine.position_staff import ensure_position_staff
from engine.recruiting import generate_single_recruit


def _coach(level, cid="c"):
    return SimpleNamespace(coach_id=cid, recruiting=level, development=level, instincts=level,
                           leadership=level, composure=level, rotations=level,
                           classification="", hc_affinity="balanced")


def _staff(level):
    return {"head_coach": _coach(level, "hc"), "oc": _coach(level, "oc"), "dc": _coach(level, "dc"),
            "stc": _coach(level, "stc"), "pos_backs": _coach(level, "pb"), "pos_dl": _coach(level, "pd"),
            "pos_zb": _coach(level, "pz"), "pos_ol": _coach(level, "po"),
            "pos_coverage": _coach(level, "pc"), "pos_kicks": _coach(level, "pk")}


def _cards(n=60, seed=3, team="A"):
    rng = random.Random(seed)
    out = []
    for i in range(n):
        c = generate_single_recruit(f"{team}-{seed}-{i}", rng=rng).to_player_card(team)
        c.season_games_played = 10
        out.append(c)
    return out


# --- scouting fog -------------------------------------------------------------

def test_reports_are_deterministic_per_season_team_and_player():
    c = _cards(1)[0]
    staff = _staff(60)
    a = S.scouted_view(c, viewer_team="B", owner_team="A", staff=staff, season=2027)
    b = S.scouted_view(copy.deepcopy(c), viewer_team="B", owner_team="A", staff=staff, season=2027)
    assert a == b
    seasons = [S.scouted_view(c, viewer_team="B", owner_team="A", staff=staff, season=y)["staff"]["ratings"]
               for y in range(2027, 2035)]
    assert len({json.dumps(r, sort_keys=True) for r in seasons}) > 1   # redrawn each offseason
    other = S.scouted_view(c, viewer_team="C", owner_team="A", staff=staff, season=2027)
    assert other["service"] == a["service"]          # the shared service is the same for everyone
    assert S.player_fog(c.player_id) == S.player_fog(c.player_id)


def test_fog_shrinks_with_better_staff():
    cards = _cards(200)

    def err(level):
        staff = _staff(level)
        out = []
        for c in cards:
            v = S.scouted_view(c, viewer_team="B", owner_team="A", staff=staff, season=2027)
            out += [abs(v["staff"]["ratings"][a] - getattr(c, a)) for a in S.BASE_ATTRS]
        return mean(out)
    assert err(95) < err(60) < err(25)
    assert S.staff_quality(_staff(95), "Halfback") > S.staff_quality({}, "Halfback")


def test_own_roster_is_exact_and_engine_ratings_untouched():
    c = _cards(1)[0]
    before = {a: getattr(c, a) for a in S.BASE_ATTRS}
    v = S.scouted_view(c, viewer_team="A", owner_team="A", staff=_staff(25), season=2027)
    assert v["exact"] and v["ratings"] == {a: getattr(c, a) for a in S.true_ratings(c)}
    assert v["potential"] == c.potential and v["overall"] == c.overall
    S.scouted_view(c, viewer_team="B", owner_team="A", staff=_staff(25), season=2027)
    assert {a: getattr(c, a) for a in S.BASE_ATTRS} == before        # a view layer only
    assert S.scouted_view(c, viewer_team=None, owner_team="A", staff={}, season=2027)["exact"]


def test_potential_is_a_range_and_recruits_use_the_same_fog():
    r = generate_single_recruit("rec-1", rng=random.Random(5))
    v = S.site_view(r, dynasty=SimpleNamespace(coach=SimpleNamespace(team_name="B"),
                                               _coaching_staffs={"B": _staff(50)}, current_year=2027))
    assert not v["exact"]
    lo, hi = v["staff"]["potential_low"], v["staff"]["potential_high"]
    assert 1 <= lo <= hi <= 5
    assert "of 5" in v["staff"]["potential_text"]
    full = S.scouted_view(r, viewer_team="B", owner_team=None, staff=_staff(50), season=2027,
                          scout_level="full")
    assert full["staff"]["error"] <= v["staff"]["error"]
    row = S.apply_estimates({"overall": 99, "speed": 99, "potential": 5, "development": "quick"},
                            r.to_player_card("A"), dynasty=SimpleNamespace(
                                coach=SimpleNamespace(team_name="B"), _coaching_staffs={}, current_year=2027),
                            owner_team="A")
    assert row["estimated"] and "development" not in row and "of 5" in str(row["potential"])


# --- development stock ---------------------------------------------------------

def _run(cards, staff, seasons=4, ledger=None):
    ledger = {} if ledger is None else ledger
    for y in range(seasons):
        D.develop_team(cards, staff, season=2027 + y, ledger=ledger, rng=random.Random(y))
    return ledger


def test_stock_never_overspent_and_caps_respected():
    cards = _cards(80)
    staff = _staff(95)
    ledger = {}
    for y in range(5):
        before = {c.player_id: {a: getattr(c, a) for a in D.player_attrs(c)} for c in cards}
        spent_before = {pid: e["coached"].copy() for pid, e in ledger.items()}
        D.develop_team(cards, staff, season=2027 + y, ledger=ledger, rng=random.Random(y))
        for c in cards:
            e = ledger[c.player_id]
            assert e["spent"] <= e["stock_total"] + 1e-9
            coached_now = {a: e["coached"].get(a, 0) - spent_before.get(c.player_id, {}).get(a, 0)
                           for a in D.player_attrs(c)}
            assert all(v <= D.ATTR_RATE for v in coached_now.values())
            assert sum(coached_now.values()) <= D.SEASON_RAW_CAP
            assert all(getattr(c, a) <= 99 for a in D.player_attrs(c))
            for a, n in e["coached"].items():
                assert n <= e["caps"][a]          # the pinned trainable ceiling
            assert before[c.player_id]   # touched


def test_better_staff_develops_more_but_modestly():
    base = _cards(120, seed=9)
    good, poor = copy.deepcopy(base), copy.deepcopy(base)
    _run(good, _staff(95))
    _run(poor, _staff(30))
    g = mean(c.overall for c in good)
    p = mean(c.overall for c in poor)
    assert g > p
    assert g - p < 8


def test_development_is_deterministic():
    a, b = _cards(30), _cards(30)
    la, lb = _run(a, _staff(70)), _run(b, _staff(70))
    assert [c.to_dict()["ratings"] for c in a] == [c.to_dict()["ratings"] for c in b]
    assert la == lb


def test_winning_never_adds_a_point():
    src = inspect.getsource(D)
    for word in ("wins", "standings", "champion", "losses"):
        assert word not in src
    a, b = _cards(30), _cards(30)
    from engine.player_card import SeasonStats
    for c in b:   # a great season on paper changes nothing
        c.career_seasons.append(SeasonStats(season_year=2026, team="A", games_played=10,
                                            touchdowns=30, total_yards=2000))
    _run(a, _staff(70), seasons=2)
    _run(b, _staff(70), seasons=2)
    assert [c.to_dict()["ratings"] for c in a] == [c.to_dict()["ratings"] for c in b]


def test_playing_time_affects_realisation():
    assert D.reps_term(0) < D.reps_term(4) < D.reps_term(10) == D.reps_term(99)


def test_old_saves_load_and_get_a_ledger():
    from engine.dynasty import Dynasty, Coach
    d = Dynasty(dynasty_name="old", coach=Coach(name="x", team_name="A"), current_year=2027)
    del d.__dict__["dev_stock_ledger"]          # an old pickled dynasty has no ledger
    assert d.dev_ledger() == {}
    c = _cards(1)[0]
    c.year = "Junior"
    entry = D.new_ledger(c, D.latent_profile(c.player_id, c.coachability), 2)
    assert entry["spent"] == D.NATURAL_PER_YEAR * 2   # years already played are charged
    assert D.stock_word(entry) in ("plenty", "some", "little", "none")
    d.dev_ledger()["p1"] = entry
    import os
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "d.json")
        d.save(path)
        loaded = Dynasty.load(path)
        assert loaded.dev_ledger()["p1"]["stock_total"] == entry["stock_total"]
        data = json.load(open(path))
        data.pop("dev_stock_ledger")
        json.dump(data, open(path, "w"))
        assert Dynasty.load(path).dev_ledger() == {}


def test_generated_staffs_teach_and_development_line_reads_plainly():
    staffs = {"A": generate_coaching_staff("A", 80, 2026, rng=random.Random(2))}
    ensure_position_staff(staffs, {"A": 80}, 2026)
    cards = _cards(36)
    ledger = _run(cards, staffs["A"], seasons=1)
    lines = [D.development_line(ledger[c.player_id]) for c in cards]
    assert any(l["taught"] for l in lines)
    for l in lines:
        assert l["stock"] in ("plenty", "some", "little", "none")
        assert all("-" not in t for t in l["taught"])


def test_player_page_shows_real_ratings_with_a_scout_toggle_and_dev_line_for_own(tmp_path, monkeypatch):
    monkeypatch.setenv("VIPERBALL_DB_PATH", str(tmp_path / "scout.db"))
    from urllib.parse import quote
    from fastapi.testclient import TestClient
    import api.main as api
    client = TestClient(api.app)
    sid = client.post("/sessions", json={}).json()["session_id"]
    base = f"/sessions/{sid}"
    client.post(base + "/dynasty", json={"coach_team": "Gonzaga", "dynasty_name": "Scout smoke"}).raise_for_status()
    client.post(base + "/dynasty/start-season", json={"ai_seed": 20261130}).raise_for_status()
    sess = api.sessions[sid]
    season, dynasty = sess["season"], sess["dynasty"]
    other = next(t for t in sorted(season.teams) if t != "Gonzaga")
    p = season.teams[other].players[0]
    url = f"/stats/college/{sid}/player/{quote(other)}/{quote(p.name)}"
    # Real ratings are the default; the toggle shows the scouting estimates.
    plain = client.get(url)
    assert plain.status_code == 200
    assert "Scouted ratings" not in plain.text and "Show scout ratings" in plain.text
    page = client.get(url + "?ratings=scout")
    assert page.status_code == 200
    assert "Scouted ratings" in page.text and "ViperScout" in page.text and "of 5" in page.text
    mine = season.teams["Gonzaga"].players[0]
    dynasty.dev_ledger()[mine.player_id] = {"stock_total": 100, "spent": 70, "coached": {},
                                            "last": {"season": 2026, "taught": {"reading": 2}}}
    own = client.get(f"/stats/college/{sid}/player/Gonzaga/{quote(mine.name)}")
    assert own.status_code == 200
    assert "Scouted ratings" not in own.text
    assert "reading the game (+2)" in own.text and "Development stock left: some" in own.text
