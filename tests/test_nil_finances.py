"""Finances & NIL pages (stats_site/router.py, templates/nil/).

Fast checks on a small made up dynasty: the aggregates follow the owner's
rules (utilization from totals, over budget from unrounded values,
independents apart, booster money and coach pay kept out of NIL spending)
and every view renders with its tabs.
"""
from types import SimpleNamespace

import pytest


def _gm(i, team):
    return {"kind": "gm", "id": f"GM-{i:08x}", "first": "Ann", "last": f"Lee{i}", "gender": "female",
            "age": 44, "judging_ability": 50 + i, "judging_potential": 50, "negotiation": 60,
            "youngsters": 50, "budgeting": 55, "boosters": 40, "ambition": 0.5, "persona": "balanced",
            "background": "former agent", "team": team, "since": 2026, "contract": 3,
            "reputation": 50.0, "seasons": 1, "wins": 6, "losses": 6, "fired": 0,
            "overspend_years": [], "history": [{"team": team, "from": 2026, "to": None, "wins": 6,
                                                "losses": 6, "how": "hired", "left": None}],
            "last_year": None}


def _sheet(budget, spent, gm, n=4, booster=0):
    pay = {}
    each = spent / n
    for k in range(n):
        pay[f"p{k}"] = {"amount": each, "kind": "base", "name": f"Player {k}", "pos": "Viper",
                        "ovr": 70 + k, "year": "Junior", "q": 0.5}
    if booster:
        pay["p0"].update({"franchise": True, "booster": booster})
    return {"budget": budget, "spent": spent, "pay": pay, "gm": gm["id"], "gm_name": f"{gm['first']} {gm['last']}",
            "market": "medium", "prestige": 50, "booster": booster}


def _dynasty():
    teams = {"Alpha": (1000, 1000.4), "Beta": (500, 400), "Gamma": (300, 300), "Delta": (200, 250)}
    gms = {t: _gm(i, t) for i, t in enumerate(teams)}
    books = {"2026": {t: _sheet(b, s, gms[t], booster=(900 if t == "Beta" else 0)) for t, (b, s) in teams.items()},
             "2025": {t: _sheet(b * 0.9, s * 0.9, gms[t]) for t, (b, s) in teams.items()}}
    st = {"v": 1, "gms": gms, "scs": {}, "gm_pool": [], "sc_pool": [], "identity": {}, "books": books,
          "pending": {}, "open": {}, "money_moves": {}, "kept": {}, "events": {}, "user_fired": {},
          "user_fired_sc": {}, "sc_open": {}, "sc_board": {}, "franchise": {}, "franchise_deals": {},
          "portal_log": {}}
    confs = {"East": SimpleNamespace(teams=["Alpha", "Beta", "Gamma"])}
    return SimpleNamespace(
        dynasty_name="Test", current_year=2026, coach=SimpleNamespace(team_name="Gamma"),
        team_histories={}, conferences=confs, get_conferences_dict=lambda: {k: v.teams for k, v in confs.items()},
        team_prestige={t: 50 for t in teams}, nil_state=st, _coaching_staffs={}, recruiting_history={})


def test_aggregates_follow_the_rules():
    from stats_site import router as r
    dyn = _dynasty()
    rows = r._fin_rows({}, dyn, 2026)
    by = {x["team"]: x for x in rows}
    # Over budget from unrounded values: 1000.4 spent on 1000 is over.
    assert by["Alpha"]["over"] and by["Delta"]["over"] and not by["Beta"]["over"]
    nat = r._fin_national(rows)
    assert nat["over"] == 2
    assert nat["used"] == pytest.approx((1000.4 + 400 + 300 + 250) / 2000)
    # Unspent money and deficits are kept apart from the net balance.
    assert nat["unspent"] == pytest.approx(100) and nat["deficit"] == pytest.approx(-50.4)
    assert nat["net"] == pytest.approx(nat["unspent"] + nat["deficit"])
    # Booster money is never NIL spending.
    assert by["Beta"]["spent"] == 400 and by["Beta"]["booster"] == 900
    confs = r._fin_conf_rows(rows)
    east = next(c for c in confs if c["conf"] == "East")
    indep = next(c for c in confs if c["independent"])
    assert indep["conf"] == "Independents" and "rk" not in indep and confs[-1] is indep
    assert east["used"] == pytest.approx((1000.4 + 400 + 300) / 1800)
    assert east["disparity"] == pytest.approx(1000 / 300)
    assert by["Alpha"]["rk"]["budget"] == 1 and by["Alpha"]["crk"]["budget"] == 1


def test_ranks_share_ties_and_bucks_signs():
    from stats_site import router as r
    rk = r._fin_rank([{"v": 3}, {"v": 5}, {"v": 5}, {"v": None}, {"v": 1}], "v")
    assert rk == {1: 1, 2: 1, 0: 3, 4: 4}
    assert r._bucks(-45000) == "−₳45,000"
    assert r._bucks(-1_200_000, True) == "−₳1.2M"
    assert r._fin_pctchg(-0.011) == "−1.1%" and r._fin_pctchg(0.5) == "+50.0%"


def test_every_view_renders(tmp_path, monkeypatch):
    monkeypatch.setenv("VIPERBALL_DB_PATH", str(tmp_path / "fin.db"))
    from fastapi.testclient import TestClient
    from api.main import app, sessions
    sid = "fin-test"
    dyn = _dynasty()
    sessions[sid] = {"dynasty": dyn, "phase": "setup"}
    c = TestClient(app)
    gm_id = dyn.nil_state["gms"]["Alpha"]["id"]
    try:
        for path, needle in (("/", "Alpha"), ("/leaders", "Largest deficits"),
                             ("/conferences", "Conference rankings"), ("/conference/East", "Members by budget"),
                             ("/players", "Player Earnings"), ("/players?view=breakdown", "Pay by position"),
                             ("/players?view=value", "Paid most above her peers"),
                             ("/gms", "Talent evaluation"), (f"/gm/{gm_id}", "Appointments"),
                             ("/team/Alpha", "Budget rank"), ("/payroll/Alpha", "Share of payroll"),
                             ("/team/Alpha/history", "Season by season"), ("/history", "The nation by season"),
                             ("/help", "What the numbers mean"), ("/moves", "Offseason moves")):
            res = c.get(f"/stats/nil/{sid}{path}")
            assert res.status_code == 200, (path, res.text[-500:])
            html = res.text
            assert needle in html, path
            assert html.count("<h1") == 1, path
            assert 'aria-label="Finances and NIL views"' in html, path
        html = c.get(f"/stats/nil/{sid}/").text
        assert "Over budget</dt><dd>2 of 4" in html
        assert 'aria-sort="descending"' in html and "−₳" in html
        r = c.get(f"/stats/nil/{sid}/top-paid?n=25", follow_redirects=False)
        assert r.status_code == 301 and r.headers["location"].endswith("/players")
    finally:
        sessions.pop(sid, None)


def test_finance_records_preserve_ties_and_compact_display():
    from stats_site import router as r
    dyn = _dynasty()
    season = SimpleNamespace(standings={
        "Alpha": SimpleNamespace(wins=8, losses=0, ties=1),
        "Beta": SimpleNamespace(wins=6, losses=1, ties=0),
        "Gamma": SimpleNamespace(wins=0, losses=0, ties=1),
    })
    rows = {x["team"]: x for x in r._fin_rows({"season": season}, dyn, 2026)}
    assert (rows["Alpha"]["w"], rows["Alpha"]["l"], rows["Alpha"]["t"]) == (8, 0, 1)
    assert rows["Alpha"]["pct"] == pytest.approx(8.5 / 9)
    assert rows["Gamma"]["pct"] == 0.5
    from jinja2 import Environment
    from pathlib import Path
    template = (Path(__file__).resolve().parents[1] / "stats_site/templates/nil/conference.html").read_text()
    import re
    record = re.search(r'\{\{ r\.w \}\}-\{\{ r\.l \}\}\{% if r\.t %\}-\{\{ r\.t \}\}\{% endif %\}', template)
    assert record
    render = Environment().from_string(record.group())
    assert render.render(r=rows["Alpha"]) == "8-0-1"
    assert render.render(r=rows["Beta"]) == "6-1"
