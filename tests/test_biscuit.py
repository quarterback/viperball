"""Biscuit, the book (README, Biscuit): lines, prices, settlement and the
lifetime account."""
import json
import random
import re
import shutil
from pathlib import Path

import pytest

from engine import db as vdb
from engine import dq_account
from engine.dq_book import (Book, MARGIN, _price, american, quarter_line, settle_leg,
                            first_score_kind)

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def fresh_db(tmp_path):
    old = vdb.get_db_path()
    vdb.set_db_path(tmp_path / "biscuit.db")
    yield
    vdb.set_db_path(old)


def test_lines_never_push_on_half_points():
    for x in (0, 3.1, -4.4, 59.9, 61.2, 0.5):
        line = quarter_line(x)
        assert (line * 4) % 2 == 1          # ends in .25 or .75
        assert abs(line - x) <= 0.5


def test_prices_carry_the_margin_and_favour_the_house_on_long_shots():
    for probs, kind in (([0.5, 0.5], "spread"), ([0.8, 0.2], "moneyline"),
                        ([0.5, 0.2, 0.1, 0.1, 0.05, 0.03, 0.02], "first_score")):
        prices = _price(probs, MARGIN[kind])
        assert abs(sum(1 / p for p in prices) - (1 + MARGIN[kind])) < 0.01
        assert all(p * q < 1 for p, q in zip(probs, prices))   # no bet is free money at fair odds
    fav, dog = _price([0.8, 0.2], 0.045)
    assert 0.8 * fav > 0.2 * dog * 0.99    # the long shot carries more of the margin
    assert american(1.909) == "-110" and american(2.5) == "+150"


def test_sharpness_drifts_by_stretch_and_is_fixed_per_season():
    a, b = Book(seed=5), Book(seed=5)
    vals = [a.sharpness("scoring", s) for s in range(12)]
    assert vals == [b.sharpness("scoring", s) for s in range(12)]
    assert all(0.44 <= v <= 2.23 for v in vals)
    assert len(set(vals)) > 3
    assert Book.segment(1) == Book.segment(3) != Book.segment(4)


def _fr(plays=(), stats=None, ref=None):
    return {"play_by_play": list(plays), "stats": stats or {}, "referee": ref or {}}


def test_settling_each_kind_of_leg():
    home, away = 31.5, 24.0
    leg = lambda **k: dict({"home": "H", "away": "A", "side": "", "line": None}, **k)
    assert settle_leg(leg(kind="moneyline", sel="H"), {}, home, away) == "won"
    assert settle_leg(leg(kind="moneyline", sel="A"), {}, 20, 20) == "push"
    assert settle_leg(leg(kind="spread", sel="home", line=-7.25), {}, home, away) == "won"
    assert settle_leg(leg(kind="spread", sel="away", line=7.25), {}, home, away) == "lost"
    assert settle_leg(leg(kind="total", sel="over", line=55.25), {}, home, away) == "won"
    assert settle_leg(leg(kind="team_total", sel="under", line=24.75, side="away"), {}, home, away) == "won"
    assert settle_leg(leg(kind="half_point", sel="yes"), {}, home, away) == "won"
    stats = {"home": {"bells": 1, "pindowns": 0, "discounts": 1, "touchdowns": 3, "drop_kicks_made": 1},
             "away": {"bells": 0, "pindowns": 0, "discounts": 0, "touchdowns": 2, "drop_kicks_made": 0}}
    fr = _fr(stats=stats, ref={"flags_thrown": 12, "replay_review": True, "overturned_calls": 1,
                               "challenged_calls": 0})
    assert settle_leg(leg(kind="bells", sel="over", line=0.5), fr, home, away) == "won"
    assert settle_leg(leg(kind="pindown", sel="yes"), fr, home, away) == "lost"
    assert settle_leg(leg(kind="discount", sel="yes"), fr, home, away) == "won"
    assert settle_leg(leg(kind="touchdowns", sel="under", line=5.5), fr, home, away) == "won"
    assert settle_leg(leg(kind="flags", sel="over", line=12.5), fr, home, away) == "lost"
    assert settle_leg(leg(kind="overturn", sel="yes"), fr, home, away) == "won"
    assert settle_leg(leg(kind="challenge", sel="no"), fr, home, away) == "won"
    # No replay review (not college): the officiating leg is void.
    assert settle_leg(leg(kind="overturn", sel="yes"), _fr(stats=stats), home, away) == "void"


def test_first_score_reads_the_first_change_on_the_board():
    plays = [{"home_score": 0, "away_score": 0}, {"home_score": 0, "away_score": 0.5},
             {"home_score": 9, "away_score": 0.5}]
    assert first_score_kind(_fr(plays)) == "bell"
    plays = [{"home_score": 0, "away_score": 5}]
    assert first_score_kind(_fr(plays)) == "snap_kick"


def test_account_parlay_and_push_rules(fresh_db):
    acct = dq_account.account()
    assert acct["balance"] == dq_account.OPENING_GRANT
    legs = [{"label": "a", "odds": 2.0}, {"label": "b", "odds": 1.5}]
    bid = dq_account.place(legs, 10_000, 3.0, session_id="s", league="college", season="X", week=1)
    assert dq_account.balance() == dq_account.OPENING_GRANT - 10_000
    # One leg pushes: the parlay pays on the other leg alone.
    res = dq_account.settle(bid, [dict(legs[0], result="won"), dict(legs[1], result="push")])
    assert res["status"] == "won" and res["payout"] == 20_000
    bid = dq_account.place(legs, 10_000, 3.0, session_id="s", league="college", season="X", week=1)
    assert dq_account.settle(bid, [dict(legs[0], result="won"), dict(legs[1], result="lost")])["payout"] == 0
    bid = dq_account.place(legs[:1], 10_000, 2.0, session_id="s", league="college", season="X", week=1)
    assert dq_account.settle(bid, [dict(legs[0], result="void")])["status"] == "void"
    with pytest.raises(ValueError):
        dq_account.place(legs, 10 ** 9, 2.0, session_id="s", league="college", season="X", week=1)
    dq_account.deposit(100_000)
    life = dq_account.lifetime()
    assert life["won"] == 1 and life["lost"] == 1
    assert life["put_in"] == dq_account.OPENING_GRANT + 100_000
    assert life["net"] == life["balance"] - life["put_in"]
    assert life["profit"] == 20_000 - 10_000 + 0 - 10_000 + 10_000 - 10_000


def test_biscuit_in_a_season(tmp_path, monkeypatch, fresh_db):
    from fastapi.testclient import TestClient
    import api.main as api
    src = sorted((ROOT / "data" / "teams").glob("*.json"))
    league = tmp_path / "teams"
    league.mkdir()
    names = []
    for i in range(8):
        f = src[round(i * (len(src) - 1) / 7)]
        shutil.copy(f, league / f.name)
        info = json.loads(f.read_text())["team_info"]
        names.append(info.get("school") or info["school_name"])
    monkeypatch.setattr(api, "TEAMS_DIR", str(league))
    random.seed(4)
    client = TestClient(api.app)
    sid = client.post("/sessions", json={}).json()["session_id"]
    base = f"/sessions/{sid}"
    client.post(base + "/season", json={"name": "Biscuit test", "ai_seed": 4, "games_per_team": 3,
                                        "playoff_size": 0, "bowl_count": 0,
                                        "conferences": {"One": names}}).raise_for_status()
    client.post(base + "/season/portal/skip")
    page = f"/stats/college/{sid}/biscuit"
    r = client.get(f"/stats/college/{sid}/draftyqueenz", follow_redirects=False)
    assert r.status_code == 301 and r.headers["location"].endswith("/biscuit")
    r = client.get(page)
    assert r.status_code == 200 and "Bet slip" in r.text
    picks = [p for p in re.findall(r'name="pick" value="([^"]+)"', r.text) if not p.startswith("BOOST")]
    assert picks
    # Two singles and a parlay of two different games' moneylines.
    r = client.post(page + "/slip", data={"pick": picks[:2], "stake": "20000", "as": "single"},
                    follow_redirects=False)
    assert "ok=" in r.headers["location"], r.headers["location"]
    games = {}
    for p in picks:
        key = p.rsplit("|", 2)[0]
        if p.split("|")[3] == "moneyline":
            games.setdefault(key, p)
    legs = list(games.values())[:2]
    r = client.post(page + "/slip", data={"pick": legs, "stake": "5000", "as": "parlay"},
                    follow_redirects=False)
    assert "ok=" in r.headers["location"], r.headers["location"]
    assert len(dq_account.open_bets(sid)) == 3
    client.post(base + "/season/simulate-week", json={}).raise_for_status()
    assert dq_account.open_bets(sid) == []
    settled = dq_account.bets(session_id=sid)
    assert all(b["status"] in ("won", "lost", "push", "void") for b in settled)
    assert client.get(page + "?view=bets").status_code == 200
    assert client.get(page + "?view=report").status_code == 200
    acct = client.get("/stats/biscuit")
    assert acct.status_code == 200 and "Biscuit test" in acct.text
    r = client.post("/stats/biscuit/deposit", data={"amount": "100000"}, follow_redirects=False)
    assert "ok=" in r.headers["location"]
    # The research log saw the page views, the slips and the settlement.
    kinds = {e["event"] for e in dq_account.events()}
    assert {"screen_view", "confirm", "settlement_view"} <= kinds
    assert "biscuit_events.csv" in client.get("/stats/biscuit/events.csv").headers["content-disposition"]
    # Persuasion patterns are off until switched on.
    assert "Quick stakes" not in client.get(page).text
    client.post("/stats/biscuit/settings", data={"hooks": "1", "log": "1"})
    assert "Quick stakes" in client.get(page).text


def test_stale_slips_and_played_games_are_refused(tmp_path, fresh_db):
    from engine import dq_service
    from engine.season import Game

    class S:
        name = "Stale"
        teams = {}
        schedule = [Game(week=1, home_team="A", away_team="B")]
        bowl_games = []
        playoff_bracket = []
    sess = {}
    week, board = dq_service.current_board("s1", sess, S)
    mid = board["games"][0]["markets"][0]["id"]
    with pytest.raises(ValueError, match="Prices changed"):
        dq_service.place("s1", sess, S, [(mid, "A")], {f"{mid}|A": 100}, ver="stale")
    assert dq_service.place("s1", sess, S, [(mid, "A")], {f"{mid}|A": 100}, ver=board["ver"])
    S.schedule[0].completed = True
    S.schedule.append(Game(week=2, home_team="A", away_team="C"))
    with pytest.raises(ValueError):
        dq_service.place("s1", sess, S, [(mid, "A")], {f"{mid}|A": 100})


def test_status_tiers_rise_with_winnings_and_raise_limits(fresh_db):
    assert dq_account.status(won=0)["tier"] == "Walk-on"
    st = dq_account.status(won=6_000_000)
    assert st["tier"] == "Starter" and st["mult"] == 2.0 and st["next"] == "All Conference"
    assert dq_account.status(won=10 ** 10)["next"] is None
    # Winnings count only the profit on won bets; a loss never lowers them.
    bid = dq_account.place([{"label": "a", "odds": 3.0}], 100_000, 3.0, session_id="t",
                           league="college", season="X", week=1)
    dq_account.settle(bid, [{"label": "a", "odds": 3.0, "result": "won"}])
    bid = dq_account.place([{"label": "b", "odds": 2.0}], 100_000, 2.0, session_id="t",
                           league="college", season="X", week=1)
    dq_account.settle(bid, [{"label": "b", "odds": 2.0, "result": "lost"}])
    assert dq_account.winnings() == 200_000


def test_style_guide_draws_the_real_parts(fresh_db):
    from fastapi.testclient import TestClient
    import api.main as api
    r = TestClient(api.app).get("/stats/biscuit/style")
    assert r.status_code == 200
    for part in ("bk-odd", "bk-slip", "bk-ticket", "bk-tier", "Version history"):
        assert part in r.text
    # Every text color clears 4.5 to 1 on the cards it sits on.
    from stats_site.router import BISCUIT_COLORS, _bk_contrast as _contrast
    for token, hexv, _ in BISCUIT_COLORS:
        if token in ("--bk-fg", "--bk-dim", "--bk-mute", "--bk-win", "--bk-loss"):
            assert _contrast(hexv, "#11141c") >= 4.5, token
