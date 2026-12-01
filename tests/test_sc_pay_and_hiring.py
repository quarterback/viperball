"""The strength and conditioning coach is paid like a coach and can be
fired and hired (engine/front_office.py pay, engine/nil_economy.py
fire_sc, sc_candidates, hire_sc, the AI firing in _sc_turnover, the API
routes and the stats site pages). Fast: no game is played."""
import copy
import pickle
import random

from engine import front_office as fo
from engine import nil_economy as ne
from engine.coaching import CoachCard, calculate_coach_salary, generate_coach_card
from engine.coach_career import ensure
from engine.position_staff import salary_cap

from tests.test_sc_lines_and_careers import _dynasty, _proven


def test_her_pay_is_the_position_coach_formula():
    sc = _proven(1, "T05")
    sc["seasons"] = 6
    prestige = 100
    got = fo.sc_salary(sc, prestige, "T05", 2027)
    # The same coach as a line position coach card, priced by the coaches' code.
    ov = fo.sc_overall(sc)

    class Same(CoachCard):
        visible_score = ov      # her visible ratings are all four of hers

    card = generate_coach_card(role="pos_ol", team_name="T05", prestige=60, year=2027, rng=random.Random(1))
    card.__class__ = Same
    card.seasons_coached = 6
    share = fo.sc_record_share(sc)
    card.career_wins, card.career_losses = int(round(share * 1000)), 1000 - int(round(share * 1000))
    card.championships = 0
    state = ensure(card)
    state["reputation"] = fo.sc_reputation(sc)
    state["role_years"]["pos_ol"] = 6
    coach = calculate_coach_salary(card, rng=fo.srng("sc-pay", sc["id"], "T05", 2027), target_role="pos_ol")
    assert abs(got - min(salary_cap(prestige), coach)) <= 0.002 * got
    # The program's prestige caps it, as it caps a position coach.
    assert fo.sc_salary(sc, 10, "T05", 2027) <= salary_cap(10)
    # The same coach, program and year always ask the same.
    assert fo.sc_salary(copy.deepcopy(sc), prestige, "T05", 2027) == got


def test_contracts_and_old_saves():
    sc = fo.new_sc("pay:test", 60, 2026)
    fo.sign_sc(sc, "T01", 60, 2027)
    assert 2 <= sc["contract"] == sc["contract_years"] <= 4
    assert sc["buyout"] == int(sc["salary"] * sc["contract"] * 0.5)
    assert fo.sc_buyout_owed(sc) == sc["buyout"]
    # An S&C coach from before pay existed is priced the same every time,
    # and keeps the years she has left.
    old = {k: v for k, v in fo.new_sc("pay:old", 55, 2026).items()}
    old.update(team="T02", since=2025, contract=1)
    a = fo.ensure_sc_pay(pickle.loads(pickle.dumps(old)), "T02", 55, 2027)
    b = fo.ensure_sc_pay(pickle.loads(pickle.dumps(old)), "T02", 55, 2027)
    assert a["salary"] == b["salary"] > 0 and a["contract"] == 1 and a["contract_years"] >= 1
    assert a["signed"] == 2025


def test_every_program_pays_its_sc_coach_and_ai_fires_for_poor_lines(monkeypatch):
    dyn, names, cards = _dynasty()
    st = ne.state(dyn)
    assert all(isinstance(s.get("salary"), int) and s["salary"] > 0 for s in st["scs"].values())
    poor, mine = names[3], names[0]
    for team in (poor, mine):
        sc = st["scs"][team]
        sc["since"] = 2023
        sc["lines"] = [{"year": y, "team": team, "ol": {}, "dl": {}, "ol_n": 8, "dl_n": 7,
                        "per_lineman": 0.0} for y in (2025, 2026)]
    for team in names:
        if team not in (poor, mine):
            st["scs"][team].setdefault("lines", []).append(
                {"year": 2026, "team": team, "ol": {}, "dl": {}, "ol_n": 8, "dl_n": 7, "per_lineman": 3.0})
    fired_id = st["scs"][poor]["id"]
    mine_id = st["scs"][mine]["id"]
    monkeypatch.setattr(fo, "SC_FIRE_CHANCE", 1.0)
    ne._sc_turnover(dyn, names, 2027)
    ev = [e for e in st["events"]["2027"] if e["kind"] == "sc_fired"]
    assert [(e["team"], e["why"]) for e in ev] == [(poor, "her lines did not improve")]
    assert st["scs"][poor]["id"] != fired_id and fo.is_sc(st["scs"][poor])
    assert st["scs"][poor]["salary"] > 0
    assert st["scs"][mine]["id"] == mine_id          # the AI never fires the human's
    assert any(s["id"] == fired_id for s in st["sc_pool"])


def test_contract_up_renews_at_her_new_price_and_the_humans_always():
    dyn, names, cards = _dynasty()
    st = ne.state(dyn)
    mine = names[0]
    sc = st["scs"][mine]
    sc.update(contract=0, line_play=30, fitness=30, speed=30, physio=30, salary=1)
    ne._sc_turnover(dyn, names, 2027)
    assert st["scs"][mine] is sc and sc["contract"] >= 2 and sc["salary"] > 1


def test_human_fires_and_hires():
    dyn, names, cards = _dynasty()
    st = ne.state(dyn)
    mine, low = names[-1], names[1]
    dyn.coach.team_name = mine
    st["scs"][low] = _proven(2, low)              # a working coach with a good name, smaller program
    st["sc_pool"].append(fo.new_gm("stray", 99, 2026))   # never a candidate
    old = st["scs"][mine]
    out = ne.fire_sc(dyn, mine, 2027)
    assert out["fired"] == fo.sc_name(old) and mine not in st["scs"] and st["sc_open"][mine] == 2027
    try:
        ne.fire_sc(dyn, mine, 2027)
        raise AssertionError("fired twice in a year")
    except ValueError:
        pass
    rows = ne.sc_candidates(dyn, mine, 2027)
    assert rows and all(fo.is_sc(r["card"]) for r in rows)
    assert old["id"] not in {r["card"]["id"] for r in rows}      # not rehired at once
    sources = {r["source"] for r in rows}
    assert {"new to the market", "working"} <= sources
    assert all(r["asking"] == fo.sc_salary(r["card"], dyn.team_prestige[mine], mine, 2027) for r in rows)
    pick = next(r for r in rows if r["source"] == "working")
    hired = ne.hire_sc(dyn, mine, pick["card"]["id"], 2027)
    assert hired["salary"] == pick["asking"]
    assert st["scs"][mine]["id"] == pick["card"]["id"] and mine not in st["sc_open"]
    assert fo.is_sc(st["scs"][low]) and st["scs"][low]["id"] != pick["card"]["id"]   # her seat refilled
    kinds = [e["kind"] for e in st["events"]["2027"]]
    assert "sc_fired" in kinds and "sc_moved" in kinds and kinds.count("sc_hired") >= 2
    # An open seat left at the start of the season is filled by the market.
    st["scs"].pop(names[2])
    st["sc_open"][names[2]] = 2027
    ne.ensure(dyn, cards, 2027)
    assert names[2] not in st["scs"]                 # page views do not fill it
    ne.fill_open_sc(dyn, 2027)
    assert fo.is_sc(st["scs"][names[2]]) and not st["sc_open"]
    # General managers stay general managers.
    assert all(fo.is_gm(g) for g in st["gms"].values())


def test_pages_and_routes(tmp_path, monkeypatch):
    monkeypatch.setenv("VIPERBALL_DB_PATH", str(tmp_path / "pay.db"))
    from fastapi.testclient import TestClient
    import api.main as api
    client = TestClient(api.app)
    sid = client.post("/sessions", json={}).json()["session_id"]
    base = f"/sessions/{sid}"
    client.post(base + "/dynasty", json={"coach_team": "Gonzaga", "dynasty_name": "SC pay"}).raise_for_status()
    client.post(base + "/dynasty/start-season", json={"ai_seed": 20261201}).raise_for_status()
    sess = api.sessions[sid]
    st = ne.state(sess["dynasty"])
    sc = st["scs"]["Gonzaga"]
    page = client.get(f"/stats/nil/{sid}/team/Gonzaga")
    assert page.status_code == 200 and f"${sc['salary']:,}" in page.text
    assert "You can fire and hire her between seasons" in page.text
    # Mid season: no staff changes.
    assert client.post(base + "/dynasty/front-office/fire-sc").status_code == 400
    sess["phase"] = "complete"
    team = client.get(f"/stats/college/{sid}/team/Gonzaga")
    assert team.status_code == 200 and "Fire S&amp;C coach" in team.text and "Years left" in team.text
    r = client.post(base + "/dynasty/front-office/fire-sc")
    assert r.status_code == 200 and r.json()["seat_open"]
    cands = client.get(base + "/dynasty/front-office/sc-candidates").json()
    assert cands["seat_open"] and cands["candidates"]
    hire = client.get(f"/stats/nil/{sid}/team/Gonzaga/sc-hire")
    assert hire.status_code == 200 and "Your seat is open" in hire.text and "Asks $" in hire.text
    pick = cands["candidates"][0]
    r = client.post(base + "/dynasty/front-office/hire-sc", json={"sc_id": pick["sc"]["id"]})
    assert r.status_code == 200 and r.json()["salary"] == pick["asking"]
    league = client.get(f"/stats/nil/{sid}/").text
    assert "Gonzaga fired strength and conditioning coach" in league
    assert f"Gonzaga hired strength and conditioning coach {pick['sc']['name']}" in league.replace("&#39;", "'")
    # The GM's only lever is still firing.
    assert client.post(base + "/dynasty/front-office/fire-gm").status_code == 200
