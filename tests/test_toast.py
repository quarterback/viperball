"""Toast (README, Biscuit, Toast Wallet): the peg, the weekly rate walk, the
wallet, auto sweep, JellyCash, the dollar report and the account page."""
import pytest

from engine import db as vdb
from engine import dq_account, toast


@pytest.fixture
def fresh_db(tmp_path):
    old = vdb.get_db_path()
    vdb.set_db_path(tmp_path / "toast.db")
    yield
    vdb.set_db_path(old)


def test_launch_rate_makes_a_thousand_bucks_a_dollar(fresh_db):
    r = toast.rates()
    assert r["peg"] == 1.0 and r["bourse"] == 1.0 and r["usd_basket"] == 1.35
    assert r["usd_per_1000_chips"] == pytest.approx(1.0)


def test_rates_step_once_per_week_and_repeat(fresh_db, tmp_path):
    assert toast.tick("s1", [1, 2, 3]) == 3
    assert toast.tick("s1", [1, 2, 3]) == 0            # a week counts once
    first = [(h["peg"], h["bourse"]) for h in toast.history()]
    vdb.set_db_path(tmp_path / "again.db")
    toast.tick("other", [7, 8, 9])
    assert [(h["peg"], h["bourse"]) for h in toast.history()] == first   # seeded by step number
    for h in toast.history():
        assert 0.6 <= h["bourse"] <= 1.5 and 0.5 <= h["peg"] <= 1.02


def test_the_peg_breaks_some_weeks_and_climbs_back(fresh_db):
    toast.tick("s1", range(1, 400))
    pegs = [h["peg"] for h in toast.history(400)]
    assert min(pegs) < 0.93                           # it breaks
    assert sum(1 for p in pegs if abs(p - 1) < 0.01) > len(pegs) * 0.7   # mostly holds
    shocked = toast.depeg(0.85)
    assert shocked["peg"] == 0.85 and not shocked["pegged"]


def test_moving_bucks_keeps_net_and_rounds_trip(fresh_db):
    dq_account.account()
    net = dq_account.lifetime()["net"]
    res = toast.cash_out(135_000)
    assert res["toast"] == 100.0 and dq_account.balance() == dq_account.OPENING_GRANT - 135_000
    assert dq_account.lifetime()["net"] == net        # still the player's money
    toast.buy_chips(40)
    assert dq_account.balance() == dq_account.OPENING_GRANT - 135_000 + 54_000
    assert toast.wallet()["toast"] == 60.0
    with pytest.raises(ValueError):
        toast.buy_chips(61)


def test_dollar_report_splits_betting_from_currency(fresh_db):
    dq_account.account()
    dq_account.deposit(100_000)
    rep = toast.report()
    assert rep["put_in"] == pytest.approx(350.0) and rep["currency"] == pytest.approx(0.0)
    toast.depeg(0.80)
    rep = toast.report()
    assert rep["betting"] == pytest.approx(0.0)
    assert rep["currency"] == pytest.approx(-70.0)     # 20% off $350


def test_auto_sweep_moves_only_the_profit(fresh_db):
    dq_account.account()
    dq_account.set_setting("sweep", "1")
    leg = {"game": "1|H|A", "market": "moneyline", "side": "H", "odds": 3.0, "label": "H"}
    bid = dq_account.place([leg], 10_000, 3.0, session_id="s1", league="college", season="S", week=1)
    dq_account.settle(bid, [dict(leg, result="won")])
    assert dq_account.balance() == dq_account.OPENING_GRANT - 10_000 + 10_000   # stake back
    assert toast.wallet()["units"] == 20_000                                   # profit swept
    assert dq_account.lifetime()["net"] == 20_000


def test_jellycash_pays_in_four_and_counts_late_parts(fresh_db):
    dq_account.account()
    toast.cash_out(135_000)                           # ₶100 in the wallet
    res = toast.jelly_buy(200)                        # ₳270,000 now, ₶50 today
    assert res["paid_now"] == 50.0 and res["owed"] == 150.0
    assert dq_account.lifetime()["net"] == 0          # debt counted against the chips
    toast.tick("s1", [1])                             # part 2 paid, wallet empty
    toast.tick("s1", [2])                             # part 3 can't be paid
    p = toast.plans()[0]
    assert p["paid"] == 2 and p["late"] == 1 and p["owed"] == 100.0


def test_account_page_shows_the_wallet_and_ads_follow_the_switch(fresh_db):
    from fastapi.testclient import TestClient
    import main
    c = TestClient(main.fastapi_app)
    dq_account.set_setting("hooks", "1")
    html = c.get("/stats/biscuit").text
    assert "Toast Wallet" in html and "Zero volatility. Pure Toast." in html
    assert "Turn Auto Sweep" not in html               # tucked into settings when patterns are on
    dq_account.set_setting("hooks", "0")
    html = c.get("/stats/biscuit").text
    assert "Zero volatility" not in html and "Turn Auto Sweep On" in html
    r = c.post("/stats/biscuit/toast/cashout", data={"chips": "13500"}, follow_redirects=False)
    assert r.status_code == 303 and "ok=" in r.headers["location"]
    assert toast.wallet()["toast"] == 10.0
