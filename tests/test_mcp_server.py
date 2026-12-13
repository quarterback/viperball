"""The MCP endpoint at /mcp: tools list, ratings before the first game,
stats as of a week, and a full fantasy round trip (set, fill, enter, settle)."""
import json

import pytest

HEADERS = {"accept": "application/json, text/event-stream", "content-type": "application/json"}


def _rpc(client, method, params=None, rid=1, headers=None):
    r = client.post("/mcp", headers={**HEADERS, **(headers or {})},
                    json={"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}})
    return r


def _call(client, name, **args):
    r = _rpc(client, "tools/call", {"name": name, "arguments": args})
    assert r.status_code == 200, r.text
    res = r.json()["result"]
    assert not res.get("isError"), res["content"][0]["text"]
    if res.get("structuredContent") is not None:
        sc = res["structuredContent"]
        return sc.get("result", sc) if set(sc) == {"result"} else sc
    return json.loads(res["content"][0]["text"])


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("VIPERBALL_DB_PATH", str(tmp_path / "data.db"))
    # The env var is read when engine.db is first imported; an earlier test
    # may have imported it already, so point the live path here as well.
    from engine import db as vdb
    monkeypatch.setattr(vdb, "_db_path", tmp_path / "data.db")
    monkeypatch.setenv("VIPERBALL_MCP_HOSTS", "testserver")
    monkeypatch.delenv("VIPERBALL_MCP_TOKEN", raising=False)
    from fastapi.testclient import TestClient
    import api.main as api
    with TestClient(api.app) as c:
        yield c


def test_mcp_tools_data_and_fantasy(client):
    init = _rpc(client, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                       "clientInfo": {"name": "test", "version": "1"}})
    assert init.status_code == 200 and init.json()["result"]["serverInfo"]["name"] == "viperball"
    names = {t["name"] for t in _rpc(client, "tools/list").json()["result"]["tools"]}
    assert {"list_seasons", "search_players", "get_fantasy_slate", "enter_contest", "simulate_week",
            "place_bet", "quote_bet", "get_closing_lines", "get_toast_wallet", "move_to_toast",
            "buy_bucks_with_toast", "set_auto_sweep"} <= names

    sid = client.post("/sessions", json={}).json()["session_id"]
    client.post(f"/sessions/{sid}/season", json={}).raise_for_status()

    # Before any game: ratings are there and the slate is priced from them.
    status = _call(client, "get_season_status", session_id=sid)
    assert status["games_played"] == 0 and status["fantasy_week"] == status["next_week"]
    top = _call(client, "search_players", session_id=sid, position="Zeroback", limit=5)
    assert top["total"] > 0 and top["players"][0]["overall"] >= top["players"][-1]["overall"]
    assert {"speed", "hands", "awareness", "player_id", "available"} <= set(top["players"][0])
    slate = _call(client, "get_fantasy_slate", session_id=sid, limit=500)
    assert slate["rows"] and {"salary", "projection", "overall", "opponent_defensive_strength"} <= set(slate["rows"][0])
    rules = _call(client, "get_fantasy_rules")
    assert rules["salary_cap"] == 50_000 and len(rules["slots"]) == 8

    # Pick the two best zerobacks: one fits ZB, the other the Flex; fill the rest.
    zbs = [r["player_id"] for r in slate["rows"] if r["position"] == "Zeroback"][:2]
    bad = _call(client, "validate_lineup", session_id=sid, player_ids=zbs + [zbs[0]])
    assert not bad["valid"] and bad["problems"]
    lineup = _call(client, "set_lineup", session_id=sid, player_ids=zbs)
    assert lineup["lineup"]["ZB"]["player_id"] in zbs and lineup["lineup"]["FLEX"]["player_id"] in zbs
    full = _call(client, "fill_lineup", session_id=sid, mode="best")
    assert not full["open_slots"] and full["cap_left"] >= 0
    entered = _call(client, "enter_contest", session_id=sid, contest="main")
    assert "balance" in entered
    assert _call(client, "get_fantasy_results", session_id=sid)["open"] == 1

    # The analyst's week: read the board, pick'em and markets, log calls.
    board = _call(client, "get_betting_board", session_id=sid, limit=5)
    g0 = board["rows"][0]
    assert {m["kind"] for m in g0["markets"]} == {"moneyline", "spread", "total"}
    assert "fair_p" not in json.dumps(board) and "edge" not in json.dumps(board["boosts"])
    longs = _call(client, "get_betting_board", session_id=sid, sort="longest_odds", limit=50)["rows"]
    top_px = [max(o["odds"] for m in r["markets"] if m["kind"] == "moneyline" for o in m["options"]) for r in longs]
    assert top_px == sorted(top_px, reverse=True)
    props = _call(client, "get_betting_board", session_id=sid, game_id=g0["game_id"], family="scoring")
    assert props["rows"][0]["markets"] and all(m["family"] == "scoring" for m in props["rows"][0]["markets"])
    slate_pk = _call(client, "get_game_slate", session_id=sid, limit=3)
    assert slate_pk["rows"][0]["book"]["moneyline"] and "team_ratings" in slate_pk["rows"][0]["home"]
    mk = _call(client, "get_prediction_markets", session_id=sid, limit=5)
    assert mk["rows"] and 0 < mk["rows"][0]["price_yes"] < 1 and "model" not in mk["rows"][0]
    ml = g0["markets"][0]
    _call(client, "record_recommendation", session_id=sid, kind="bet", market_id=ml["market_id"],
          sel=ml["options"][0]["sel"], probability=0.6, approach="ratings", reasoning="test")
    _call(client, "record_recommendation", session_id=sid, kind="pick", game_id=g0["game_id"],
          team=g0["home"], probability=0.55, approach="ratings", reasoning="test")
    _call(client, "record_recommendation", session_id=sid, kind="market", contract_id=mk["rows"][0]["contract_id"],
          side="yes", probability=0.3, approach="futures", reasoning="test")
    _call(client, "record_recommendation", session_id=sid, kind="fantasy", player_id=zbs[0], line=10,
          side="over", probability=0.5, approach="ratings", reasoning="test")
    assert _call(client, "review_recommendations", session_id=sid)["open"] == 4

    # Toast Wallet: move bucks in, buy some back, read the dollar report.
    before_bal = _call(client, "get_biscuit_account")["balance"]
    moved = _call(client, "move_to_toast", chips=13_500)
    assert moved["toast"] == 10.0 and moved["balance"] == before_bal - 13_500
    back = _call(client, "buy_bucks_with_toast", toast_amount=4)
    assert back["chips"] == 5_400 and back["wallet"] == 6.0
    tw = _call(client, "get_toast_wallet")
    assert tw["wallet"]["toast"] == 6.0 and {"put_in", "betting", "currency", "net"} <= set(tw["dollars"])

    # Pick 'em and the pools.
    pk = _call(client, "get_pickem_lines", session_id=sid, stat="fpts", limit=200)
    assert pk["rows"] and pk["payouts"]["power"] and pk["payouts"]["break_even_hit_rate"]["2 power"] > 0.5
    first = pk["rows"][0]
    other = next(r for r in pk["rows"] if r["team"] != first["team"])
    entry = _call(client, "set_pickem_entry", session_id=sid,
                  picks=[{"line_id": first["line_id"], "side": "higher"}, {"line_id": other["line_id"], "side": "lower"}])
    assert len(entry["entry"]) == 2
    _call(client, "enter_pickem", session_id=sid, stake=10_000, mode="power")
    _call(client, "record_recommendation", session_id=sid, kind="line", market_id=first["line_id"], side="higher",
          probability=0.55, approach="ratings", reasoning="test")
    pools = _call(client, "get_pools", session_id=sid)
    assert pools["survivor"]["joined"] is False and pools["bracket"]["open"] is False
    _call(client, "join_pool", session_id=sid, pool="survivor")
    team = _call(client, "get_pools", session_id=sid)["survivor"]["teams_this_week"][0]
    assert "saved" in _call(client, "survivor_pick", session_id=sid, team=team)["message"]
    _call(client, "join_pool", session_id=sid, pool="bestball")
    avail = _call(client, "get_bestball_available", session_id=sid, limit=5)
    assert avail["rows"] and "overall" in avail["rows"][0]
    _call(client, "bestball_draft", session_id=sid, player_id=avail["rows"][0]["player_id"])
    assert _call(client, "get_pools", session_id=sid)["bestball"]["your_roster"][0]["pid"] == avail["rows"][0]["player_id"]
    # Concierge: place a single and a parlay, cash one out, trade a market, place a combo.
    assert _call(client, "add_funds", amount=500_000)["added"] == 500_000
    g1 = board["rows"][1]
    ml1 = next(m for m in g1["markets"] if m["kind"] == "moneyline")
    q = _call(client, "quote_bet", session_id=sid, picks=[{"market_id": ml["market_id"], "sel": ml["options"][0]["sel"]},
                                                         {"market_id": ml1["market_id"], "sel": ml1["options"][1]["sel"]}],
              parlay=True)
    assert q["odds"] > 1 and q["max_stake"] > 0
    single = _call(client, "place_bet", session_id=sid, picks=[{"market_id": ml["market_id"],
                                                                "sel": ml["options"][0]["sel"], "stake": 2_000}])
    assert single["placed"][0]["stake"] == 2_000
    par = _call(client, "place_bet", session_id=sid, parlay_stake=1_000, board_version=q["board_version"],
                picks=[{"market_id": ml["market_id"], "sel": ml["options"][0]["sel"]},
                       {"market_id": ml1["market_id"], "sel": ml1["options"][1]["sel"]}])
    assert len(par["placed"]) == 1 and len(par["placed"][0]["legs"]) == 2
    mine = _call(client, "get_my_bets", session_id=sid, status="open")
    assert len(mine["tickets"]) == 2 and all(t["cash_out"] for t in mine["tickets"])
    cashed = _call(client, "cash_out_bet", session_id=sid, bet_id=single["placed"][0]["bet_id"])
    assert cashed["status"] == "cashed"
    c0 = mk["rows"][0]["contract_id"]
    bought = _call(client, "buy_market", session_id=sid, contract_id=c0, side="yes", bucks=5_000)
    assert bought["shares"] >= 1
    pos = _call(client, "get_my_bets", session_id=sid, status="open")["positions"][0]
    assert _call(client, "sell_market", session_id=sid, position_id=pos["id"])["proceeds"] > 0
    teams_seen, legs = set(), []
    for r in mk["rows"] + _call(client, "get_prediction_markets", session_id=sid, limit=200)["rows"]:
        if r["team"] not in teams_seen and r["type"] in ("title", "playoff", "conf", "wins"):
            teams_seen.add(r["team"])
            legs.append({"contract_id": r["contract_id"], "side": "no"})
        if len(legs) == 2:
            break
    assert _call(client, "quote_combo", session_id=sid, picks=legs)["odds"] > 1
    assert _call(client, "place_combo", session_id=sid, picks=legs, stake=1_000)["bet_id"]

    games_in = {e["game"] for e in _call(client, "get_game_entries", session_id=sid)["entries"]}
    assert games_in == {"pickem", "survivor", "bestball"}

    # Play the week: the contest settles and stats appear, but not before the week asked.
    week = _call(client, "simulate_week", session_id=sid)
    assert week["games_played"] > 0
    res = _call(client, "get_fantasy_results", session_id=sid)
    assert res["settled"] == 1 and res["entries"][0]["points"] is not None
    assert all(e["contest"] == "main" for e in res["entries"])
    leaders = _call(client, "get_leaders", session_id=sid, stat="fantasy_points", limit=3)["leaders"]
    assert leaders and leaders[0]["rank"] == 1
    pid = leaders[0]["player_id"]
    player = _call(client, "get_player", session_id=sid, player_id=pid)
    assert player["game_log"] and player["totals"]["games"] == 1
    before = _call(client, "get_player", session_id=sid, player_id=pid, through_week=week["week"] - 1)
    assert before["game_log"] == []
    game = _call(client, "get_game", session_id=sid, game_id=player["game_log"][0]["game_id"])
    assert game["completed"] and game["player_stats"]["home"]
    page = _call(client, "export_table", session_id=sid, table="player_games", limit=10)
    assert len(page["rows"]) == 10 and page["next_offset"] == 10
    assert "#" in _call(client, "get_digest", session_id=sid)
    review = _call(client, "review_recommendations", session_id=sid)
    assert review["graded_now"] >= 4 and review["open"] <= 1
    card = {(r["approach"], r["kind"]): r for r in review["scorecard"]}
    assert card[("ratings", "all")]["graded"] >= 2 and card[("ratings", "all")]["brier"] is not None


def test_mcp_token(client, monkeypatch):
    monkeypatch.setenv("VIPERBALL_MCP_TOKEN", "s3cret")
    assert _rpc(client, "tools/list").status_code == 401
    assert _rpc(client, "tools/list", headers={"authorization": "Bearer s3cret"}).status_code == 200
    r = client.post("/mcp?key=s3cret", headers=HEADERS, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert r.status_code == 200


def test_mcp_credit_and_personas(client):
    _rpc(client, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                "clientInfo": {"name": "test", "version": "1"}})
    before = _call(client, "get_credit")["owed"]
    out = _call(client, "borrow", product="butter", amount=50_000)
    assert out["owed"] == before + 50_000
    credit = _call(client, "get_credit")
    assert credit["owed"] == before + 50_000 and any(l["product"] == "butter" for l in credit["loans"])
    assert "host_factor" not in credit["account"]
    made = _call(client, "set_persona", create_name="Tester", strategy="manual")
    assert made["created"] == "p_tester"
    _call(client, "set_persona", persona="p_tester")
    assert _call(client, "get_credit")["owed"] == 0
    names = {p["persona"]: p for p in _call(client, "list_personas")["personas"]}
    assert names["p_tester"]["active"] and names["you"]["owed"] == before + 50_000
    _call(client, "set_persona", persona="you")
