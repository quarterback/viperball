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
    assert r.status_code == 200 and "Bet Slip" in r.text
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
    # Persuasion patterns start on and can be switched off.
    hooked = client.get(page).text
    assert "Quick stakes" in hooked and "Cash Out Available" in hooked and "Below Fair Value" not in hooked
    client.post("/stats/biscuit/settings", data={"hooks": "0", "log": "1"})
    plain = client.get(page).text
    assert "Quick stakes" not in plain and "Cash Out Available" not in plain and "Below Fair Value" in plain
    assert 'src="/stats/static/biscuit/wordmark.webp"' in plain and 'alt="Biscuit"' in plain
    # A confirmation shows once, in Biscuit's own note, not again in the site banner.
    assert client.get(page + "?ok=Done%20here").text.count("Done here") == 1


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
    from stats_site.router import BISCUIT_COLORS, BISCUIT_COLORS_DARK, _bk_contrast as _contrast
    text = ("--bk-on-surface", "--bk-on-surface-variant", "--bk-on-surface-muted", "--bk-primary", "--bk-error", "--bk-boost")
    for token, hexv, _ in BISCUIT_COLORS:
        if token in text:
            assert _contrast(hexv, "#ffffff") >= 4.5 and _contrast(hexv, "#edf1f6") >= 4.5, token
    for token, hexv, _ in BISCUIT_COLORS_DARK:
        if token in text:
            assert _contrast(hexv, "#0f1b2b") >= 4.5, token


def _season(tmp_path, monkeypatch, n=8, games=3, playoff=0):
    from fastapi.testclient import TestClient
    import api.main as api
    src = sorted((ROOT / "data" / "teams").glob("*.json"))
    league = tmp_path / "teams"
    league.mkdir()
    names = []
    for i in range(n):
        f = src[round(i * (len(src) - 1) / (n - 1))]
        shutil.copy(f, league / f.name)
        info = json.loads(f.read_text())["team_info"]
        names.append(info.get("school") or info["school_name"])
    monkeypatch.setattr(api, "TEAMS_DIR", str(league))
    random.seed(7)
    client = TestClient(api.app)
    sid = client.post("/sessions", json={}).json()["session_id"]
    base = f"/sessions/{sid}"
    client.post(base + "/season", json={"name": "Biscuit extras", "ai_seed": 7, "games_per_team": games,
                                        "playoff_size": playoff, "bowl_count": 0,
                                        "conferences": {"One": names[:n // 2], "Two": names[n // 2:]}}
                ).raise_for_status()
    client.post(base + "/season/portal/skip")
    return client, sid, base


def test_markets_trade_and_resolve(tmp_path, monkeypatch, fresh_db):
    client, sid, base = _season(tmp_path, monkeypatch)
    page = f"/stats/college/{sid}/biscuit"
    r = client.get(page + "?view=markets")
    assert r.status_code == 200 and "Season Futures" in r.text
    ids = re.findall(r'market=([^"&]+)"', r.text)
    assert ids
    from urllib.parse import unquote
    cid = unquote(ids[0])
    detail = client.get(page + "?view=markets&market=" + ids[0])
    assert detail.status_code == 200 and "Max Payout" in detail.text
    before = dq_account.balance()
    r = client.post(page + "/market", data={"market": cid, "side": "yes", "amount": "20000"},
                    follow_redirects=False)
    assert "ok=" in r.headers["location"], r.headers["location"]
    assert dq_account.balance() < before
    pos = dq_account.positions(sid, status="open")
    assert len(pos) == 1 and pos[0]["shares"] > 0
    # Selling straight back costs the fee both ways, never a profit.
    r = client.post(page + "/market", data={"market": cid, "sell": str(pos[0]["id"])},
                    follow_redirects=False)
    assert "ok=" in r.headers["location"], r.headers["location"]
    assert before - 1000 < dq_account.balance() < before
    # Hold a position to the end of the season; it settles at 100 or 0 a share.
    client.post(page + "/market", data={"market": cid, "side": "no", "amount": "10000"})
    bets = client.get(page + "?view=bets").text
    assert "Market Positions" in bets and "Worth Now" in bets and "Unrealized" in bets
    for _ in range(6):
        if client.post(base + "/season/simulate-week", json={}).status_code != 200:
            break
    client.get(page + "?view=markets")
    done = dq_account.positions(sid, status="settled") + dq_account.positions(sid, status="won") \
        + dq_account.positions(sid, status="lost")
    assert not dq_account.positions(sid, status="open") or done


def test_fantasy_lineup_entry_and_settlement(tmp_path, monkeypatch, fresh_db):
    client, sid, base = _season(tmp_path, monkeypatch)
    page = f"/stats/college/{sid}/biscuit"
    r = client.get(page + "?view=fantasy")
    assert r.status_code == 200 and "Player Roster" in r.text
    # Fill the lineup with the cheapest legal player for each open slot.
    from engine import dq_fantasy, dq_service
    import api.main as api
    sess = api.sessions[sid]
    week, games = dq_service.fantasy_week(sess, sess["season"])
    players = sorted(dq_fantasy.pool(sess, sess["season"], games), key=lambda p: p["salary"])
    for slot, _, _ in dq_fantasy.SLOTS:
        draft = dq_fantasy.state(sess)["draft"].get(str(week), {})
        if slot in draft:
            continue
        taken = {p["pid"] for p in draft.values()}
        pick = next(p for p in players if p["pid"] not in taken and dq_fantasy.slot_ok(slot, p["pos"]))
        client.post(page + "/fantasy", data={"add": pick["pid"], "_back": page + "?view=fantasy"})
    draft = dq_fantasy.state(sess)["draft"][str(week)]
    assert len(draft) == len(dq_fantasy.SLOTS) and dq_fantasy.salary(draft) <= dq_fantasy.CAP
    assert "Remaining" in client.get(page + "?view=fantasy").text
    before = dq_account.balance()
    r = client.post(page + "/fantasy", data={"enter": "main", "_back": page + "?view=fantasy"},
                    follow_redirects=False)
    assert "ok=" in r.headers["location"], r.headers["location"]
    assert dq_account.balance() == before - 25_000
    assert dq_account.entries(sid, status="open")
    client.post(base + "/season/simulate-week", json={}).raise_for_status()
    client.get(page + "?view=fantasy")
    done = dq_account.entries(sid)
    assert done and done[0]["status"] != "open" and done[0]["field"] == 50
    mine = client.get(page + "?view=fantasy&fx=mine").text
    assert "My Contests" in mine and f"of {done[0]['field']}" in mine
    assert ("Paid to Your Balance" in mine) == (done[0]["payout"] > 0)
    # The result shows in Activity too, and any prize is on the balance ledger.
    res = client.get(page + "?view=bets&tab=settled&act=fantasy").text
    assert "Main Slate" in res
    money = client.get(page + "?view=bets&tab=money").text
    assert "Fantasy Main Slate entry" in money
    if done[0]["payout"]:
        assert "<b>Prize</b>" in money


def test_same_game_parlays_boosts_and_cash_out(tmp_path, monkeypatch, fresh_db):
    client, sid, base = _season(tmp_path, monkeypatch)
    from engine import dq_service
    import api.main as api
    sess = api.sessions[sid]
    season = sess["season"]
    week, board = dq_service.current_board(sid, sess, season)
    g = board["games"][0]
    ml = next(m for m in g["markets"] if m["kind"] == "moneyline")
    sp = next(m for m in g["markets"] if m["kind"] == "spread")
    fav = 0 if ml["options"][0]["odds"] < ml["options"][1]["odds"] else 1
    legs = dq_service.legs_for(board, season, [(ml["id"], ml["options"][fav]["sel"]),
                                               (sp["id"], sp["options"][fav]["sel"])])
    q = dq_service.quote(board, legs)
    # Winning by the spread almost always means winning, so the pair pays far
    # less than the two prices multiplied.
    assert q["sgp"] and q["odds"] < 0.9 * legs[0]["odds"] * legs[1]["odds"]
    # A won pair keeps the same game price; with one leg pushed it pays the other alone.
    won = [dict(l, result="won") for l in q["legs"]]
    assert abs(dq_account.paid_odds(won) - q["odds"]) < 0.01
    one = [won[0], dict(won[1], result="push")]
    assert dq_account.paid_odds(one) == won[0]["odds"]
    # Boosts pay longer than the line they boost and only go as singles.
    assert board["boosts"]
    b = board["boosts"][0]
    assert b["odds"] > b["was"]
    leg = dq_service.boost_leg(board, b["id"])
    assert leg["boost"] and leg["odds"] == b["odds"]
    # Cash out is worth less than the bet's fair value.
    dq_account.deposit(100_000)
    bet = dq_account.place([legs[0]], 10_000, legs[0]["odds"], session_id=sid, league="college",
                           season="x", week=week)
    open_bet = dq_account.open_bets(sid)[0]
    value = dq_service.cash_out_value(open_bet, season)
    fair = (open_bet["stake"] + open_bet["to_win"]) * float(legs[0].get("book_p") or 1 / legs[0]["odds"])
    assert 0 < value < fair
    before = dq_account.balance()
    dq_service.cash_out(sid, sess, season, open_bet["id"])
    assert dq_account.balance() == before + value
    assert dq_account.bets(session_id=sid)[0]["status"] == "cashed"


def test_fantasy_scores_each_play_at_its_game_value():
    from engine.dq_fantasy import points
    # Touchdown 9, discount 6, snap kick 5, free kick 5, field goal 3, bell 0.5.
    assert points({"tds": 1}) == 9 and points({"discounts": 1}) == 6
    assert points({"dk_made": 1, "free_kicks_made": 1, "pk_made": 1, "keeper_bells": 1}) == 13.5


def test_net_counts_open_positions_and_entries(fresh_db):
    # Buying a market position moves bucks into play; it is not a loss.
    dq_account.account()
    dq_account.buy_position("s", "Season", "title|X", "Will X win?", "yes", 100, 5_000)
    life = dq_account.lifetime()
    assert life["net"] == 0 and life["in_play"] == 5_000


def test_each_selection_says_when_it_wins():
    """Scores move in half points, so a line's threshold is the next half point."""
    from engine.dq_book import explain
    sp = {"kind": "spread"}
    assert explain(sp, {"sel": "home", "line": -4.25}, "Arizona", "Alcorn State") == \
        "Wins if Arizona wins by 4.5+ points"
    assert explain(sp, {"sel": "away", "line": 4.25}, "Arizona", "Alcorn State") == \
        "Wins if Alcorn State wins, or loses by 4 or less"
    assert explain(sp, {"sel": "away", "line": 0.25}, "A", "B") == "Wins if B wins or ties"
    tot = {"kind": "total"}
    assert explain(tot, {"sel": "over", "line": 62.25}, "A", "B") == "Wins if the combined score is 62.5+ points"
    assert explain(tot, {"sel": "under", "line": 62.75}, "A", "B") == "Wins if the combined score is 62.5 points or fewer"
    assert explain({"kind": "moneyline"}, {"sel": "Arizona"}, "Arizona", "B").startswith("Wins if Arizona wins.")
    assert explain({"kind": "flags"}, {"sel": "over", "line": 7.5}, "A", "B") == "Wins if the game has 8+ flags thrown"


def test_odds_format_switches_between_trading_and_american(tmp_path, monkeypatch, fresh_db):
    client, sid, base = _season(tmp_path, monkeypatch)
    page = f"/stats/college/{sid}/biscuit"
    assert dq_account.setting("odds") == "trade"
    r = client.get(page).text
    # Trading is the default: multipliers with implied chances, American odds small beside them.
    assert re.search(r"<b>\d+\.\d\dx</b>", r) and "Implied Win Chance" in r and 'data-why="Wins if' in r
    assert 'aria-pressed="true" title="Trading' in r
    client.post("/stats/biscuit/odds", data={"odds": "us", "_back": page})
    assert dq_account.setting("odds") == "us"
    r = client.get(page).text
    assert not re.search(r"<b>\d+\.\d\dx</b>", r) and re.search(r"<b>[+-]\d+</b>", r)
    # The account page sets it too, and anything else is ignored.
    client.post("/stats/biscuit/settings", data={"odds": "trade"})
    assert dq_account.setting("odds") == "trade"
    client.post("/stats/biscuit/odds", data={"odds": "decimal", "_back": page})
    assert dq_account.setting("odds") == "trade"


def test_high_stakes_markets_book_and_contests(tmp_path, monkeypatch, fresh_db):
    """The high stakes release: deeper markets with an order cap, win totals
    and weekly specials, alt lines and milestones, winner take all contests."""
    from engine import dq_fantasy, dq_market, dq_service, dq_sgp
    # Winner take all at a 5 percent cut.
    assert dq_fantasy.payouts(1_000_000, 10, "whale") == [9_500_000]
    assert dq_fantasy.payouts(500_000, 2, "boss") == [950_000]
    # Deepening a stored contract keeps its price.
    sess = {"dq_market": {"contracts": {"title|X": {"id": "title|X", "type": "title", "team": "X", "b": 25_000,
                                                   "qy": 8_000.0, "qn": 0.0, "history": []}},
                          "model_week": None, "model": {}}}
    old = 1 / (1 + 2.718281828 ** (-8_000 / 25_000))
    c = dq_market.get_market(sess)["contracts"]["title|X"]
    assert c["b"] == dq_market.LIQUIDITY["title"] and abs(dq_market.price_yes(c) - old) < 1e-6
    assert dq_market.order_limit() == dq_market.MAX_ORDER
    # Alt spreads settle like spreads; two touchdowns is a milestone.
    leg = lambda **k: dict({"home": "H", "away": "A", "side": "", "line": None}, **k)
    assert settle_leg(leg(kind="alt_spread", sel="home", line=-13.25), {}, 40, 24) == "won"
    assert settle_leg(leg(kind="alt_total", sel="under", line=70.25), {}, 40, 24) == "won"
    fr = {"player_stats": {"home": [{"player_id": "p1", "tds": 2, "offensive_snaps": 30,
                                     "all_purpose_yards": 151}], "away": []}}
    assert settle_leg(leg(kind="player_td2", sel="yes", player="p1"), fr, 40, 24) == "won"
    assert settle_leg(leg(kind="player_ms", sel="yes", player="p1", stat="apy", line=149.5), fr, 40, 24) == "won"
    assert dq_sgp._hit(leg(kind="player_td2", sel="yes", player="p1"), {"p1|td": 2})

    client, sid, base = _season(tmp_path, monkeypatch)
    page = f"/stats/college/{sid}/biscuit"
    import api.main as api
    s = api.sessions[sid]
    week, board = dq_service.current_board(sid, s, s["season"])
    kinds = {m["kind"] for g in board["games"] for m in g["markets"]}
    assert {"alt_spread", "alt_total"} <= kinds
    m = dq_service.markets(sid, s, s["season"])
    types = {c["type"] for c in m["contracts"].values()}
    assert "special" in types and "wins" in types, types
    r = client.get(page + "?view=markets")
    assert "Win Totals" in r.text and "Weekly Specials" in r.text and "Wk Δ" in r.text
    cid = next(k for k, c in m["contracts"].items() if c["type"] == "wins")
    over = client.post(page + "/market", data={"market": cid, "side": "yes", "amount": str(dq_market.MAX_ORDER + 1)},
                       follow_redirects=False)
    assert "err=" in over.headers["location"]
    client.post(page + "/market", data={"market": cid, "side": "yes", "amount": "50000"})
    bets = client.get(page + "?view=bets").text
    assert 'name="sell"' in bets
    # Selling from Activity returns to Activity.
    pos = dq_account.positions(sid, status="open")[0]
    r = client.post(page + "/market", data={"market": cid, "sell": str(pos["id"]), "_back": page + "?view=bets"},
                    follow_redirects=False)
    assert r.headers["location"].startswith(page + "?view=bets") and "ok=" in r.headers["location"]
    fx = client.get(page + "?view=fantasy").text
    assert "Whale Bowl" in fx and "Boss Battle" in fx and "TD 9 • DISC 6 • KICK 5 • FG 3 • BELL 0.5" in fx
    # The Sharp fills every slot under the cap.
    wk, games = dq_service.fantasy_week(s, s["season"])
    sharp = dq_fantasy.sharp_lineup(dq_fantasy.pool(s, s["season"], games))
    assert len(sharp) == len(dq_fantasy.SLOTS) and dq_fantasy.salary(sharp) <= dq_fantasy.CAP


def test_long_lists_page_and_game_markets_sit_in_tabs(tmp_path, monkeypatch, fresh_db):
    """No list in Biscuit runs as one long scroll."""
    from starlette.requests import Request
    from stats_site.router import _bk_page, BK_PAGE
    req = lambda q: Request({"type": "http", "query_string": q.encode(), "headers": []})
    pg = _bk_page(req("page=3"), list(range(50)), 24)
    assert pg["rows"] == [48, 49] and pg["pages"] == 3 and pg["total"] == 50
    assert _bk_page(req("page=99"), list(range(5)), 24)["page"] == 1
    assert _bk_page(req("page=x"), [], 24)["rows"] == []
    client, sid, base = _season(tmp_path, monkeypatch)
    page = f"/stats/college/{sid}/biscuit"
    from engine import dq_service
    import api.main as api
    s = api.sessions[sid]
    n = len(dq_service.markets(sid, s, s["season"])["contracts"])
    r = client.get(page + "?view=markets").text
    assert r.count('class="bk-card"') == min(n, BK_PAGE["markets"])
    if n > BK_PAGE["markets"]:
        assert 'aria-label="Markets pages"' in r
        r2 = client.get(page + "?view=markets&page=2").text
        assert r2.count('class="bk-card"') == min(n - BK_PAGE["markets"], BK_PAGE["markets"])
    week, board = dq_service.current_board(sid, s, s["season"])
    g = client.get(page + "?game=" + board["games"][0]["key"]).text
    assert 'role="tablist"' in g and 'id="pane-main"' in g and 'id="pane-alt"' in g
    fx = client.get(page + "?view=fantasy").text
    assert fx.count('name="add"') <= BK_PAGE["pool"] and 'aria-label="Players pages"' in fx


def _fake_season(games, polls=None, teams=("A", "B", "C", "D")):
    from types import SimpleNamespace as NS
    sched = [NS(week=w, home_team=h, away_team=a, home_score=hs, away_score=as_,
                completed=hs is not None) for w, h, a, hs, as_ in games]
    return NS(schedule=sched, teams={t: None for t in teams}, weekly_polls=polls or [],
              conferences={}, _rankings_by_record=lambda: {})


def test_program_and_h2h_markets_settle_from_the_record():
    """Program and head to head futures settle from the schedule and the
    last regular season poll, with the published tiebreakers."""
    from types import SimpleNamespace as NS
    from engine import dq_market as M
    # Head to head decides equal records: A and B are 1-1, A beat B.
    s = _fake_season([(1, "A", "B", 30, 20), (2, "A", "C", 10, 40), (2, "B", "D", 25, 5)])
    assert M.better_record(s, "A", "B") is True and M.better_record(s, "B", "A") is False
    # Split head to head: point differential decides (B +10 against A +0).
    s = _fake_season([(1, "A", "B", 30, 20), (2, "B", "A", 30, 20), (3, "B", "C", 20, 10), (3, "A", "D", 10, 0)])
    assert M.better_record(s, "B", "A") is True
    # Level on every rule: No, both ways.
    s = _fake_season([(1, "A", "C", 20, 10), (1, "B", "D", 20, 10)])
    assert M.better_record(s, "A", "B") is False and M.better_record(s, "B", "A") is False
    # A tie counts half: 1-0-1 beats 1-1.
    s = _fake_season([(1, "A", "C", 20, 20), (2, "A", "D", 20, 10), (1, "B", "C", 20, 10), (2, "B", "D", 0, 50)])
    assert M.better_record(s, "A", "B") is True
    # Undefeated: No at the first loss even mid season; Yes only once the season is done.
    live = _fake_season([(1, "A", "B", 20, 10), (1, "C", "D", 10, 20), (2, "A", "C", None, None)])
    un = lambda t: {"id": f"program|unbeaten|{t}", "type": "program"}
    assert M.program_answer(un("C"), live) is False and M.program_answer(un("A"), live) is None
    done = _fake_season([(1, "A", "B", 20, 10), (2, "A", "C", 30, 10)])
    assert M.program_answer(un("A"), done) is True
    # Top 5 and rank duels read the last poll of the regular season, not a later one.
    poll = lambda w, m: NS(week=w, full_ranking_map=m, rankings=[])
    ranked = _fake_season([(1, "A", "B", 20, 10), (2, "C", "D", 30, 10)],
                          polls=[poll(1, {"B": 1}), poll(2, {"B": 3, "A": 7}), poll(9, {"A": 1})])
    top = lambda k, t: {"id": f"program|{k}|{t}", "type": "program"}
    assert M.program_answer(top("top5", "B"), ranked) is True
    assert M.program_answer(top("top5", "A"), ranked) is False and M.program_answer(top("top10", "A"), ranked) is True
    duel = lambda k, a, b: {"id": f"h2h|{k}|{a}|{b}", "type": "h2h"}
    assert M.h2h_answer(duel("rank", "B", "A"), ranked) is True
    # Both unranked: the record rule decides (C 1-0 against D 0-1).
    assert M.h2h_answer(duel("rank", "C", "D"), ranked) is True
    assert M.h2h_answer(duel("rec", "A", "B"), live) is None


def test_coach_of_the_year_settles_on_the_season_honors(monkeypatch):
    from types import SimpleNamespace as NS
    from engine import awards as A, dq_market as M
    s = _fake_season([(1, "A", "B", 20, 10)])
    monkeypatch.setattr(A, "season_awards_ready", lambda season: False)
    c = {"id": "program|coy|A", "type": "program"}
    assert M.program_answer(c, s) is None
    monkeypatch.setattr(A, "season_awards_ready", lambda season: True)
    monkeypatch.setattr(A, "finalize_season_awards", lambda season: NS(coach_of_year_team="A"))
    assert M.program_answer(c, s) is True
    assert M.program_answer({"id": "program|coy|B", "type": "program"}, s) is False


def test_combo_tickets_price_block_and_settle(tmp_path, monkeypatch, fresh_db):
    from engine import dq_market as M, dq_service
    client, sid, base = _season(tmp_path, monkeypatch)
    import api.main as api
    s = api.sessions[sid]
    m = dq_service.markets(sid, s, s["season"])
    cs = m["contracts"]
    types = {c["type"] for c in cs.values()}
    assert "program" in types and "h2h" in types, types
    title = next(c for c in cs.values() if c["type"] == "title")
    same = next(c for c in cs.values() if c["type"] == "playoff" and c["team"] == title["team"])
    other = next(c for c in cs.values() if c["type"] == "special")
    # Same team: blocked.
    with pytest.raises(ValueError, match="move together"):
        M.combo_quote(s, [(title["id"], "yes"), (same["id"], "yes")])
    with pytest.raises(ValueError, match="2 to 4"):
        M.combo_quote(s, [(title["id"], "yes")])
    q = M.combo_quote(s, [(title["id"], "yes"), (other["id"], "no")])
    p1, p2 = M.price_yes(title), 1 - M.price_yes(other)
    # Each leg at its side's price plus the fee (never under 1.01x), multiplied.
    leg = lambda p: round(1 / min(0.99, p * (1 + M.FEE)), 3)
    assert abs(q["odds"] - leg(p1) * leg(p2)) < 0.002
    # Built and placed through the page; the slip empties.
    page = f"/stats/college/{sid}/biscuit"
    back = page + "?view=markets"
    client.post(page + "/combo", data={"action": "add", "market": title["id"], "side": "yes", "_back": back})
    client.post(page + "/combo", data={"action": "add", "market": other["id"], "side": "no", "_back": back})
    assert "Combo Ticket" in client.get(back).text
    too_big = client.post(page + "/combo", data={"action": "place", "stake": str(M.MAX_ORDER + 1), "_back": back},
                          follow_redirects=False)
    assert "err=" in too_big.headers["location"]
    r = client.post(page + "/combo", data={"action": "place", "stake": "1000", "_back": back}, follow_redirects=False)
    assert "ok=" in r.headers["location"], r.headers["location"]
    assert not s.get("dq_combo")
    bet = dq_account.open_bets(sid)[0]
    assert len(bet["legs"]) == 2 and "Combo" in client.get(page + "?view=bets").text
    # Settles once both legs resolve, the same way every time.
    cs[title["id"]]["resolved"] = "yes"
    dq_service.settle_session(sid, s, s["season"])
    assert dq_account.open_bets(sid)            # one leg still open
    cs[other["id"]]["resolved"] = "no"
    dq_service.settle_session(sid, s, s["season"])
    won = [b for b in dq_account.bets() if b["id"] == bet["id"]][0]
    assert won["status"] == "won" and won["payout"] == round(1000 * bet["odds"])


def test_lists_group_by_conference_and_top_25(tmp_path, monkeypatch, fresh_db):
    """The board, markets and player pool filter by Top 25 and by conference."""
    from stats_site.router import _bk_teams, _bk_groups, _bk_in_group
    client, sid, base = _season(tmp_path, monkeypatch)
    for _ in range(2):
        client.post(base + "/season/simulate-week", json={})
    import api.main as api
    s = api.sessions[sid]
    teams = _bk_teams(s["season"])
    groups = dict(_bk_groups(teams))
    conf = next(k for k in groups if k != "top25")
    one = [t for t, v in teams.items() if v["conf"] == conf]
    assert one and _bk_in_group(teams, [one[0]], conf) and not _bk_in_group(teams, [one[0]], "Nowhere")
    ranked = [t for t, v in teams.items() if v["rank"]]
    assert ("top25" in groups) == bool(ranked)
    if ranked:
        assert _bk_in_group(teams, [ranked[0]], "top25")
    assert all(v["rank"] is None or 1 <= v["rank"] <= 25 for v in teams.values())
    assert all("-" in v["rec"] for v in teams.values())
    page = f"/stats/college/{sid}/biscuit"
    r = client.get(page).text
    if 'class="bk-game"' in r:
        assert 'id="bk-gf"' in r and f'data-f="{conf}"' in r and 'data-confs="|' in r
    m = client.get(page + f"?view=markets&grp={conf}").text
    assert 'aria-label="Teams"' in m
    from engine import dq_service
    shown = [c for c in dq_service.markets(sid, s, s["season"])["contracts"].values()
             if _bk_in_group(teams, [c.get("team"), c.get("rival")], conf)]
    assert m.count('class="bk-card"') == min(len(shown), 24)
    # An unknown group falls back to every team.
    assert client.get(page + "?view=markets&grp=Nope").status_code == 200
    fx = client.get(page + f"?view=fantasy&grp={conf}").text
    assert 'aria-label="Teams"' in fx


def test_team_logos_and_the_phone_app_shell(tmp_path, monkeypatch, fresh_db):
    """Schools with art show their logo; Biscuit carries its phone shell parts."""
    from stats_site.router import _bk_mark, _bk_logo_map
    import json
    logos = _bk_logo_map()
    assert len(logos) > 300
    team, slug = next(iter(logos.items()))
    assert _bk_mark(team)["logo"] == f"/stats/static/logos/{slug}.webp"
    assert (ROOT / "stats_site" / "static" / "logos" / f"{slug}.webp").exists()
    assert _bk_mark("No Such School")["logo"] == "" and _bk_mark("No Such School")["mono"]
    client, sid, base = _season(tmp_path, monkeypatch)
    r = client.get(f"/stats/college/{sid}/biscuit").text
    assert 'class="bk bk-app' in r and 'class="bk-home"' in r and 'aria-label="Biscuit modes"' in r
    assert client.get(f"/stats/static/logos/{slug}.webp").status_code == 200


def test_fantasy_quick_pick_fill_and_slot_finder(tmp_path, monkeypatch, fresh_db):
    """Quick Pick builds a legal lineup; Fill keeps your picks and fills the
    rest under the cap; Find shows only players who fit a slot with the
    money left; the pool sorts by value."""
    client, sid, base = _season(tmp_path, monkeypatch)
    page = f"/stats/college/{sid}/biscuit"
    from engine import dq_fantasy, dq_service
    import api.main as api
    sess = api.sessions[sid]
    week, games = dq_service.fantasy_week(sess, sess["season"])
    players = dq_fantasy.pool(sess, sess["season"], games)

    # The engine: both modes fill every slot, legally and under the cap.
    for mode in ("quick", "best"):
        for seed in range(5):
            d = {}
            dq_fantasy.fill(d, players, mode, seed=seed)
            assert len(d) == len(dq_fantasy.SLOTS) and dq_fantasy.salary(d) <= dq_fantasy.CAP
            assert all(dq_fantasy.slot_ok(s, p["pos"]) for s, p in d.items())
            assert len({p["pid"] for p in d.values()}) == len(d)
    # Quick picks differ from one ticket to the next.
    picks = set()
    for seed in range(6):
        d = {}
        dq_fantasy.fill(d, players, "quick", seed=seed)
        picks.add(tuple(sorted(p["pid"] for p in d.values())))
    assert len(picks) > 1

    # Through the page: pick the priciest Zeroback, then fill the rest.
    zb = max((p for p in players if p["pos"] == "Zeroback"), key=lambda p: p["salary"])
    client.post(page + "/fantasy", data={"add": zb["pid"], "_back": page + "?view=fantasy"})
    # With a lineup part built, the pool shows only players who fit.
    html = client.get(page + "?view=fantasy").text
    assert "Fill My Lineup" in html and "Quick Pick" in html and "who fit your 7 open slots" in html
    # Find for a slot: only players who can take it and leave the minimum for the rest.
    html = client.get(page + "?view=fantasy&slot=D1&sort=value").text
    assert "Players for <b>DEF</b>" in html
    left = dq_fantasy.CAP - zb["salary"] - 6 * dq_fantasy.MIN_SALARY
    assert f"up to <b>${left:,}</b>" in html
    # Adding from a slot's list puts her in that slot.
    dl = next(p for p in sorted(players, key=lambda p: p["salary"]) if dq_fantasy.slot_ok("D2", p["pos"]))
    client.post(page + "/fantasy", data={"add": dl["pid"], "slot": "D2", "_back": page + "?view=fantasy"})
    draft = dq_fantasy.state(sess)["draft"][str(week)]
    assert draft["D2"]["pid"] == dl["pid"]
    r = client.post(page + "/fantasy", data={"fill": "best", "_back": page + "?view=fantasy"},
                    follow_redirects=False)
    assert "ok=" in r.headers["location"], r.headers["location"]
    draft = dq_fantasy.state(sess)["draft"][str(week)]
    assert len(draft) == len(dq_fantasy.SLOTS) and dq_fantasy.salary(draft) <= dq_fantasy.CAP
    assert draft["ZB"]["pid"] == zb["pid"] and draft["D2"]["pid"] == dl["pid"]
    # A full lineup can't be filled again.
    r = client.post(page + "/fantasy", data={"fill": "quick", "_back": page + "?view=fantasy"},
                    follow_redirects=False)
    assert "err=" in r.headers["location"]
    client.post(page + "/fantasy", data={"clear": "1", "_back": page + "?view=fantasy"})
    r = client.post(page + "/fantasy", data={"fill": "quick", "_back": page + "?view=fantasy"},
                    follow_redirects=False)
    assert "Quick+Pick" in r.headers["location"] or "Quick%20Pick" in r.headers["location"]
    assert len(dq_fantasy.state(sess)["draft"][str(week)]) == len(dq_fantasy.SLOTS)


def test_light_look_by_default_and_dark_as_an_option(tmp_path, monkeypatch, fresh_db):
    """Biscuit is its own light page under the site nav; dark is chosen on the account page."""
    client, sid, base = _season(tmp_path, monkeypatch)
    page = f"/stats/college/{sid}/biscuit"
    assert dq_account.setting("look") == "light"
    r = client.get(page).text
    assert 'class="bk-band"' in r and " dark\"" not in r.split('class="bk bk-app', 1)[1].split(">", 1)[0]
    client.post("/stats/biscuit/look", data={"look": "dark", "_back": page})
    assert dq_account.setting("look") == "dark"
    assert 'trade dark"' in client.get(page).text
    client.post("/stats/biscuit/look", data={"look": "purple", "_back": page})
    assert dq_account.setting("look") == "dark"
    client.post("/stats/biscuit/settings", data={"look": "light", "hooks": "1", "log": "1", "odds": "trade"})
    assert dq_account.setting("look") == "light"
    assert 'name="look" value="dark"' in client.get("/stats/biscuit").text


def test_pickem_survivor_bracket_and_best_ball(tmp_path, monkeypatch, fresh_db):
    """The four picking and pool games: enter through the page, settle from
    the season's own results, and show in Activity and on the ledger."""
    from engine import dq_games
    import api.main as api
    client, sid, base = _season(tmp_path, monkeypatch, n=8, games=3, playoff=4)
    client.post(base + "/season/simulate-week", json={}).raise_for_status()
    page = f"/stats/college/{sid}/biscuit"
    play = page + "/play"
    r = client.get(page + "?view=pickem").text
    assert "Pick " in r and "Higher or lower" in r and 'aria-pressed="false"' in r
    sess = api.sessions[sid]

    def go(data, view):
        r = client.post(play, data=dict(data, _back=page + "?view=" + view), follow_redirects=False)
        return r.headers["location"]

    # Higher or lower: two teams, two picks, Power.
    week = min(int(l.split("|")[0]) for l in dq_games.state(sess)["pickem"]["lines"])
    lines = dq_games.state(sess)["pickem"]["lines"][str(week)]
    a = lines[0]
    b = next(l for l in lines if l["team"] != a["team"])
    assert "err=" in go({"game": "pickem", "action": "enter", "mode": "power", "stake": "1000"}, "pickem")
    go({"game": "pickem", "action": "pick", "line": a["id"], "side": "higher"}, "pickem")
    go({"game": "pickem", "action": "pick", "line": b["id"], "side": "lower"}, "pickem")
    loc = go({"game": "pickem", "action": "enter", "mode": "flex", "stake": "1000"}, "pickem")
    assert "Flex+needs+3" in loc or "Flex%20needs%203" in loc
    before = dq_account.balance()
    assert "ok=" in go({"game": "pickem", "action": "enter", "mode": "power", "stake": "1000"}, "pickem")
    assert dq_account.balance() == before - 1000
    assert dq_games.break_even(2) == pytest.approx(0.577, abs=0.001)

    # Survivor and best ball.
    assert "ok=" in go({"game": "survivor", "action": "join"}, "survivor")
    assert "err=" in go({"game": "survivor", "action": "join"}, "survivor")
    assert "ok=" in go({"game": "bestball", "action": "join"}, "bestball")
    assert "ok=" in go({"game": "bestball", "action": "auto"}, "bestball")
    roster = dq_games.bestball(sess)["rosters"]["You"]
    assert len(roster) == dq_games.BESTBALL_ROUNDS
    groups = [dq_games.GROUP_OF[p["pos"]] for p in roster]
    assert all(groups.count(g) == n for g, _, _, n in dq_games.GROUPS)
    act = client.get(page + "?view=bets").text
    assert "and pools" in act and "Best ball league" in act

    # Agents read the pools without the AI managers' settings.
    assert "noise" not in json.dumps(dq_games.public_view(sess))

    # Play the regular season, then fill in and enter the bracket.
    client.post(base + "/season/simulate-rest", json={}).raise_for_status()
    client.get(page + "?view=bracket")
    st = dq_games.bracket_state(sess, sess["season"], sid)
    assert st and st["open"] and len(st["seeds"]) == 4
    assert "err=" in go({"game": "bracket", "action": "enter"}, "bracket")
    for rd in dq_games.bracket_shape(4):
        cur = dq_games.bracket_matchups(st["seeds"], st["picks"])[rd["round"]]
        for m in cur["matchups"]:
            go({"game": "bracket", "action": "pick", "key": m["key"], "team": m["a"]}, "bracket")
    assert "ok=" in go({"game": "bracket", "action": "enter"}, "bracket")
    client.post(base + "/season/playoffs").raise_for_status()
    client.get(page + "?view=bracket")
    done = {e["contest"]: e for e in dq_account.entries(sid)}
    for k in ("pickem", "survivor", "bracket", "bestball"):
        assert done[k]["status"] == "settled", k
    assert done["bracket"]["field"] == dq_games.BRACKET_FIELD
    res = client.get(page + "?view=bets&tab=settled&act=games").text
    assert "Bracket challenge" in res and "Survivor" in res
    money = client.get(page + "?view=bets&tab=money").text
    assert "em entry" in money and "Best ball entry" in money


def test_no_kick_pass_line_for_a_player_who_has_never_thrown():
    """A backup or kicker with no passing of her own used to borrow the
    position average (set by starters) and get a starter's line."""
    book = Book(seed=1)

    def row(pid, name, kpy, snaps=30):
        return {"player_id": pid, "name": name, "position": "Zeroback", "offensive_snaps": snaps,
                "kick_pass_passing_yards": kpy, "all_purpose_yards": 10, "tds": 0, "tackles": 0}
    for wk in range(6):
        book._observe_players({"player_stats": {
            "home": [row("star", "Starter", 160)],
            "away": [row("kicker", "Kicker", 0, snaps=2 if wk < 2 else 0)]}}, "A", "B")
    mu, _ = book.player_mean("kicker", "kpy")
    assert mu > 40                       # the prior alone would have posted a line
    assert book.throws("star") and not book.throws("kicker")


def test_postseason_games_carry_their_bowl_or_round_name():
    from types import SimpleNamespace as NS
    from stats_site.router import _bk_post_names, _bk_week_title
    g = lambda w, h, a: NS(week=w, home_team=h, away_team=a)
    season = NS(bowl_games=[NS(name="Citrus Bowl", game=g(1001, "A", "B")),
                            NS(name="Peach Bowl", game=g(1002, "C", "D"))],
                playoff_bracket=[g(996, "E", "F"), g(996, "G", "H")])
    names = _bk_post_names(season)
    assert names["1001|A|B"] == "Citrus Bowl" and names["996|E|F"] == "First Round"
    assert _bk_week_title(996, [{"key": "996|E|F"}, {"key": "996|G|H"}], names) == "First Round"
    assert _bk_week_title(1001, [{"key": "1001|A|B"}], names) == "Citrus Bowl"
    assert _bk_week_title(1001, [{"key": "1001|A|B"}, {"key": "1002|C|D"}], names) == "Bowl Games"
    assert _bk_week_title(7, [], names) == "Week 7"


def test_sim_from_biscuit_comes_back_to_results(tmp_path, monkeypatch, fresh_db):
    """Biscuit's top bar plays the next week; when the sim ends the browser
    lands on Biscuit's results, not the season page."""
    import time
    from api import sim_jobs
    vdb.init_db()
    client, sid, base = _season(tmp_path, monkeypatch)
    page = f"/stats/college/{sid}/biscuit"
    html = client.get(page).text
    assert 'name="then" value="biscuit"' in html and "Sim week 1" in html
    r = client.post(f"/stats/college/{sid}/advance", data={"what": "week", "then": "biscuit"},
                    follow_redirects=False)
    assert r.status_code == 303
    for _ in range(600):
        job = sim_jobs.get(sid)
        if job is None or not job.running:
            break
        time.sleep(0.2)
    assert job is not None and not job.error, job and job.error
    landing = page + "?view=bets&tab=settled"
    assert client.get(f"/stats/college/{sid}/job.json").json()["next"] == landing
    r = client.get(f"/stats/college/{sid}/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == landing
    assert "Sim week 2" in client.get(page).text


def test_butter_jellycash_sweep_cycles_and_collections(fresh_db):
    """Credit in play bucks: draws add to the balance and count against net,
    payouts pay what's owed first, and two missed payments send a loan to
    collections, which closes new credit."""
    from engine import dq_credit as C
    start = dq_account.balance()
    C.butter_draw(100_000)
    assert dq_account.balance() == start + 100_000 and C.debt() == 100_000
    assert dq_account.lifetime()["net"] == 0
    C.jelly(100_000, "pay4")
    pay4 = next(l for l in C.loans() if l["product"] == "pay4")
    assert pay4["balance"] == 104_000 and pay4["installment"] == 26_000 and pay4["due"] == 26_000
    # A payout goes to what you owe before it reaches the balance.
    conn = dq_account._conn()
    dq_account._post(conn, "you", "payout", 50_000, None, note="test win")
    conn.commit(); conn.close()
    before = C.debt()
    assert C.sweep() == 50_000 and C.debt() == before - 50_000
    # Drain the balance so nothing can pay, then miss twice.
    conn = dq_account._conn()
    dq_account._post(conn, "you", "stake", -dq_account.balance(), None, note="drain")
    conn.commit(); conn.close()
    C.cycle(); C.cycle(); C.cycle()
    st = C.state()
    assert st["collections"] == 1 and C.score()["score"] < 680
    with pytest.raises(ValueError, match="collections"):
        C.butter_draw(1_000)
    assert C.summary()["interest"] > 0


def test_butter_covers_checkout_only_with_persuasion_on_and_bonus_bets_keep_winnings(fresh_db):
    from engine import dq_credit as C
    leg = {"label": "A to win", "odds": 2.0, "game": "g", "result": None}
    bal = dq_account.balance()
    # Persuasion on: Butter pays the part of the stake over the balance.
    bid = dq_account.place([leg], bal + 40_000, 2.0, session_id="s", league="college", season="S", week=1)
    assert dq_account.balance() == 0 and C.debt() == 40_000
    dq_account.set_setting("hooks", "0")
    with pytest.raises(ValueError):
        dq_account.place([leg], 10_000, 2.0, session_id="s", league="college", season="S", week=1)
    dq_account.set_setting("hooks", "1")
    # A bonus bet pays its winnings only.
    C.grant_bonus(10_000)
    leg3 = dict(leg, odds=3.0)
    b2 = dq_account.place([leg3], 10_000, 3.0, session_id="s", league="college", season="S", week=1, bonus=True)
    assert C.state()["bonus"] == 0
    res = dq_account.settle(b2, [dict(leg3, result="won")])
    assert res["payout"] == 20_000


def test_personas_switch_autopilot_and_pages(tmp_path, monkeypatch, fresh_db):
    from engine import dq_credit as C, dq_personas as P
    client, sid, base = _season(tmp_path, monkeypatch, n=8, games=4)
    uid = dq_account.add_persona("Chase", "chaser")
    dq_account.add_persona("Grind", "grinder")
    assert set(dq_account.everyone()) == {"you", "p_chase", "p_grind"}
    dq_account.switch(uid)
    assert dq_account.balance() == dq_account.OPENING_GRANT and dq_account.persona_name("default") == "Chase"
    dq_account.switch("you")
    client.post(base + "/season/simulate-week", json={}).raise_for_status()
    # After a week, autopilot has played the next board for both.
    assert dq_account.bets(uid) and dq_account.bets("p_grind")
    assert not dq_account.bets("you")
    client.post(base + "/season/simulate-week", json={}).raise_for_status()
    assert C.state(uid)["tick"] >= 1
    for path in ("/stats/biscuit/credit", "/stats/biscuit/personas", f"/stats/college/{sid}/biscuit?view=bets"):
        r = client.get(path)
        assert r.status_code == 200, path
    assert "Butter" in client.get("/stats/biscuit/credit").text
    r = client.post("/stats/biscuit/personas", data={"switch": uid}, follow_redirects=False)
    assert "ok=" in r.headers["location"]
    assert "Playing as Chase" in client.get(f"/stats/college/{sid}/biscuit").text
    dq_account.switch("you")


def test_old_default_account_becomes_you(fresh_db):
    import engine.dq_account as A
    conn = A._conn()
    conn.execute("INSERT INTO dq_accounts (user_id, balance, created_at) VALUES ('default', 77, 0)")
    conn.commit(); conn.close()
    A._ready = None
    A._conn().close()
    assert A.balance() == 77


def test_biscuit_and_jellycash_ads_on_the_stats_site(tmp_path, monkeypatch, fresh_db):
    """Ads show on stats pages with persuasion patterns on, never on Biscuit's
    own pages, and not at all with the switch off. A game on this week's board
    carries odds by Biscuit."""
    client, sid, base = _season(tmp_path, monkeypatch, n=8, games=3)
    page = client.get(f"/stats/college/{sid}/standings").text
    assert page.count('class="vb-ad ') == 2 and "Advertisement: " in page
    assert "vb-ad " not in client.get(f"/stats/college/{sid}/biscuit").text
    game = client.get(f"/stats/college/{sid}/game/1/0").text
    assert "Advertisement: odds by Biscuit" in game
    dq_account.set_setting("hooks", "0")
    assert "vb-ad " not in client.get(f"/stats/college/{sid}/standings").text
    dq_account.set_setting("hooks", "1")


def test_postseason_games_close_one_billing_cycle_together(fresh_db):
    """Each bowl has its own week number; a sim that plays them all used to
    run a billing cycle per bowl."""
    from engine import dq_credit as C
    assert C.cycles("s", [1, 2, 3]) == 3
    assert C.cycles("s", [1, 2, 3]) == 0
    assert C.cycles("s", [1, 2, 3] + list(range(1001, 1017))) == 1
    assert C.cycles("s", list(range(995, 1001)) + list(range(1001, 1017))) == 1
    assert C.state()["tick"] == 5


def test_a_dynasty_save_can_enter_each_contest_again_next_season(fresh_db):
    """A dynasty keeps one save id; week 1 of a new season is a new week."""
    from types import SimpleNamespace as NS
    from engine import dq_service
    dq_account.enter_contest("s", "1991 CVL Season", 1, "main", 1000, [])
    with pytest.raises(ValueError, match="already entered"):
        dq_account.enter_contest("s", "1991 CVL Season", 1, "main", 1000, [])
    dq_account.enter_contest("s", "1993 CVL Season", 1, "main", 1000, [])
    assert dq_service.season_key("s", NS(name="1993 CVL Season")) != dq_service.season_key("s", NS(name="1991 CVL Season"))


def test_closing_lines_are_kept_with_the_final_score(tmp_path, monkeypatch, fresh_db):
    """Each finished game keeps the line the book posted, in the database and
    in a CSV beside it, so past long shots can be looked up later."""
    import csv as _csv
    from engine import dq_lines
    client, sid, base = _season(tmp_path, monkeypatch, n=8, games=3)
    client.get(f"/stats/college/{sid}/biscuit")          # the board is posted
    client.post(base + "/season/simulate-week", json={}).raise_for_status()
    client.get(f"/stats/college/{sid}/biscuit")
    rows = dq_lines.lines(sid)
    assert rows and all(r["home_ml"] and r["away_ml"] and r["home_score"] is not None for r in rows)
    assert all(abs(r["home_chance"] + r["away_chance"] - 1) < 0.01 for r in rows)
    assert {r["upset"] for r in rows if r.get("winner")} <= {"yes", "no"}
    with dq_lines.csv_path(sid).open() as f:
        assert len(list(_csv.DictReader(f))) == len(rows)
    n = len(rows)
    client.get(f"/stats/college/{sid}/biscuit")
    assert len(dq_lines.lines(sid)) == n                 # nothing kept twice
