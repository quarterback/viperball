"""International recruiting regression tests: identity, funds, and school isolation."""
import json
import random
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace

import pytest

from engine import commissioner_recruiting as market
from engine import nil_economy
from engine.international_recruiting import is_international, overseas_rows, validate_prospect
from engine.recruiting import generate_single_recruit, HSRecruitingPipeline, RecruitingBoard, simulate_phased_signing
from scripts.feeder_markets import FEEDER_MARKETS


def recruit(rid, region="irish_european"):
    return generate_single_recruit(rid, region=region, rng=random.Random(rid))


def dynasty():
    return SimpleNamespace(dynasty_name="Market test", current_year=2027, nil_state={},
        coach=SimpleNamespace(team_name="A"), retired_programs=[], _coaching_staffs={},
        seasons={}, _nil_programs={
            "A": SimpleNamespace(recruiting_pool=60_000, annual_budget=300_000),
            "B": SimpleNamespace(recruiting_pool=40_000, annual_budget=200_000),
        })


@pytest.mark.parametrize("region", list(FEEDER_MARKETS))
def test_country_and_name_generation(region):
    r = recruit("INTL-2027-00000", region)
    card = r.to_player_card("A")
    code = r.hometown.rsplit(",", 1)[-1].strip()
    m = next(m for m in FEEDER_MARKETS[region] if m[0] == code)
    assert card.hometown_country == m[1]
    assert card.nationality == m[2]
    assert card.player_id == r.recruit_id
    assert card.hometown_city in m[3]
    assert r.first_name and r.last_name


def test_cohort_persists_and_roundtrips():
    rows, new = overseas_rows(2026, "11th", 150, None, .40)
    assert len(rows) == len(new) == 100
    assert {p.recruit.region for p in rows} == set(FEEDER_MARKETS)
    assert len({p.recruit.recruit_id for p in rows}) == len(rows)
    for p in rows:
        validate_prospect(p, 2026, "11th")
        assert is_international(p.recruit)
    old = HSRecruitingPipeline(classes={"11th": rows}, source_league_year=2026)
    saved = HSRecruitingPipeline.from_save_state(json.loads(json.dumps(old.save_state())))
    later, new = overseas_rows(2027, "12th", 150, saved, .40)
    assert new == []
    assert {p.recruit.recruit_id for p in rows} == {p.recruit.recruit_id for p in later}
    before = {p.recruit.recruit_id: p.recruit for p in rows}
    for p in later:
        validate_prospect(p, 2027, "12th")
        orig = before[p.recruit.recruit_id]
        assert (p.recruit.full_name, p.recruit.hometown, p.recruit.high_school) == (
            orig.full_name, orig.hometown, orig.high_school)
        assert orig is not p.recruit


def test_territory_and_reports_are_school_specific():
    d = dynasty()
    r = recruit("INTL-2027-00001")
    with pytest.raises(ValueError, match="territory"):
        market.scout(d, 2027, "A", r, "basic")
    market.open_market(d, 2027, "A", r.region)
    market.open_market(d, 2027, "A", r.region)
    assert market.plan_for(d, 2027, "A")["scouting_spent"] == 4
    market.scout(d, 2027, "A", r, "basic")
    market.scout(d, 2027, "A", r, "full")
    assert market.plan_for(d, 2027, "A")["scouting_spent"] == 7
    assert r.scout_level == "none"
    assert not market.plan_for(d, 2027, "B")["reports"]
    d.nil_state = json.loads(json.dumps(d.nil_state))
    market.open_market(d, 2028, "A", r.region)
    assert market.plan_for(d, 2028, "A")["scouting_spent"] == 1
    assert d.coach.team_name == "A"


def test_offer_reservations_and_withdrawal():
    d = dynasty()
    r, s = recruit("INTL-2027-00001"), recruit("INTL-2027-00002")
    market.open_market(d, 2027, "B", r.region)
    market.set_offer(d, 2027, "B", r, 20_000, 3)
    assert market.reserved(market.plan_for(d, 2027, "B")) == 20_000
    with pytest.raises(ValueError, match="unreserved"):
        market.set_offer(d, 2027, "B", s, 25_000, 3)
    with pytest.raises(ValueError, match="per-player"):
        market.set_offer(d, 2027, "B", r, 40_001, 3)
    with pytest.raises(ValueError, match="nonnegative whole amount"):
        market.set_offer(d, 2027, "B", r, .3, 3)
    market.set_offer(d, 2027, "B", r, 10_000, 3)
    assert market.reserved(market.plan_for(d, 2027, "B")) == 10_000
    market.withdraw(d, 2027, "B", r.recruit_id)
    assert market.reserved(market.plan_for(d, 2027, "B")) == 0
    assert market.reserved(market.plan_for(d, 2027, "A")) == 0


def test_manual_and_automatic_offers_share_funds_and_compete():
    d = dynasty()
    r, s = recruit("INTL-2027-00001"), recruit("INTL-2027-00002")
    boards = {t: RecruitingBoard(t, scholarships_available=1) for t in ("A", "B")}
    boards["A"].offer(r)
    boards["B"].offer(s)
    market.open_market(d, 2027, "B", r.region)
    market.set_offer(d, 2027, "B", r, 20_000, 1)
    cash = market.merge_funding(d, 2027, [r,s], boards,
        {"A": {r.recruit_id: 50_000}, "B": {s.recruit_id: 30_000}}, {"A":60_000, "B":40_000})
    for t in boards:
        assert sum(cash[t].values()) <= d._nil_programs[t].recruiting_pool
    assert cash["B"][r.recruit_id] == 20_000
    assert r.offers.count("A") == r.offers.count("B") == 1
    result = simulate_phased_signing([r,s], boards, {"A":50,"B":50},
        {"A":"midwest","B":"northeast"}, cash, rng=random.Random(42))
    signed = result["signed_by_team"]
    ids = [p.recruit_id for rows in signed.values() for p in rows]
    assert len(ids) == len(set(ids))
    assert all(len(rows) <= 1 for rows in signed.values())
    nil_economy.record_signings(d, signed, cash, 2027)
    pending = d.nil_state["pending"]["2027"]
    for team, rows in signed.items():
        for p in rows:
            entry = pending.get(team, {}).get(p.recruit_id+"|"+p.full_name, {})
            assert "aid" not in entry
            if cash[team].get(p.recruit_id, 0) > 0:
                assert entry.get("kind") == "recruit"


def test_overseas_signings_use_ordinary_nil_payroll():
    d = dynasty()
    r = recruit("INTL-2027-00001")
    nil_economy.record_signings(d, {"A":[r]}, {"A":{r.recruit_id: 10_000}}, 2027)
    card = r.to_player_card("A")
    key = nil_economy.pkey(card)
    c = d.nil_state["pending"]["2027"]["A"]
    assert c[key]["kind"] == "recruit"
    assert "aid" not in c[key]
    b = nil_economy.build_sheet("A", [card], {id(card):.5}, 300_000, {},
                                2027, c, "test")
    assert b["pay"][key]["kind"] == "recruit"
    assert b["spent"] == b["pay"][key]["amount"]
    assert "scholarship_aid" not in b
    assert market.networks(d, "A")[r.region] == 1


def test_overseas_signing_without_nil_offer_enters_normal_pay_sheet():
    d = dynasty()
    r = recruit("INTL-2027-00002")
    nil_economy.record_signings(d, {"A":[r]}, {"A":{}}, 2027)
    card = r.to_player_card("A")
    key = nil_economy.pkey(card)
    c = d.nil_state["pending"]["2027"].get("A", {})
    assert key not in c
    b = nil_economy.build_sheet("A", [card], {id(card):.5}, 300_000, {},
                                2027, c, "test")
    assert key in b["pay"]
    assert b["spent"] == b["pay"][key]["amount"]
    assert market.networks(d, "A")[r.region] == 1


def test_market_template_parses():
    from jinja2 import Environment
    env = Environment()
    path = Path(__file__).resolve().parents[1] / "stats_site/templates/dynasty/recruiting_market.html"
    env.parse(path.read_text())


def test_commissioner_api_school_switch(monkeypatch):
    from fastapi.testclient import TestClient
    from api import main
    from engine import motivation
    d = dynasty()
    r = recruit("INTL-2027-00001")
    sid = "international-market-test"
    main.sessions[sid] = {"dynasty": d, "phase":"offseason", "offseason":{
        "phase":"recruiting", "player_cards":{"A":[],"B":[]}, "portal":None,
        "recruit_pool":[r],
    }}
    # Only the prospect's outlook is replaced; the market, balances and
    # mutation/phase/eligibility logic run through the real endpoints.
    monkeypatch.setattr(motivation.World, "build", lambda *a, **kw: None)
    monkeypatch.setattr(motivation, "recruit_outlook", lambda *a, **kw:"Available")
    c = TestClient(main.app)
    url = f"/sessions/{sid}/offseason/recruiting/market"
    try:
        assert c.get(url, params={"team":"invalid"}).status_code == 404
        assert c.get(url, params={"team":"B"}).json()["team"] == "B"
        assert c.post(url, json={"team":"B","action":"offer","recruit_id":r.recruit_id,"nil":1000}).status_code == 400
        assert c.post(url, json={"team":"B","action":"territory","region":r.region}).status_code == 200
        assert c.post(url, json={"team":"B","action":"offer","recruit_id":r.recruit_id,"nil":1000}).status_code == 200
        b = c.get(url, params={"team":"B"}).json()
        a = c.get(url, params={"team":"A"}).json()
        assert b["reserved"] == 1_000 and a["reserved"] == 0
        assert d.coach.team_name == "A"
        main.sessions[sid]["offseason"]["phase"] = "ready"
        assert c.post(url, json={"team":"B","action":"withdraw","recruit_id":r.recruit_id}).status_code == 409
    finally:
        main.sessions.pop(sid, None)
