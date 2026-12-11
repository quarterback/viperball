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
    assert "Open Toast" in html and "Keep your winnings warm." in html
    html = c.get("/stats/biscuit/toast").text
    assert "Zero volatility. Pure Toast." in html
    assert "auto sweep</button>" not in html               # tucked into settings when patterns are on
    dq_account.set_setting("hooks", "0")
    html = c.get("/stats/biscuit/toast").text
    assert "Zero volatility" not in html and "Turn on auto sweep" in html
    r = c.post("/stats/biscuit/toast/cashout", data={"chips": "13500"}, follow_redirects=False)
    assert r.status_code == 303 and "ok=" in r.headers["location"]
    assert toast.wallet()["toast"] == 10.0


def test_daily_dollar_rate_is_read_once_a_day_and_carried(fresh_db, monkeypatch):
    calls = []

    def fake():
        calls.append(1)
        return {"usd": 1.3382, "as_of": "Thu, 10 Dec 2026"}
    monkeypatch.setattr(toast, "FX_MODE", "daily")
    monkeypatch.setattr(toast, "_fetch", fake)
    monkeypatch.setattr(toast, "_today", lambda: "2026-12-10")
    assert toast.rates()["usd_basket"] == 1.3382
    toast.rates()
    assert len(calls) == 1                              # once a day
    assert toast.history()[-1]["kind"] == "day"         # a day step keeps peg and Bourse
    toast.tick("s1", [1])
    assert toast.history()[-1]["usd_basket"] == 1.3382  # weekly steps use the day's price

    def down():
        raise OSError("offline")
    monkeypatch.setattr(toast, "_fetch", down)
    monkeypatch.setattr(toast, "_today", lambda: "2026-12-11")
    assert toast.rates()["usd_basket"] == 1.3382        # carried from the last published day
    assert toast.usd_days()[0]["source"] == "carried"


def test_the_sdr_basket_prices_near_a_dollar_thirty_five():
    rates = {"USD": 1.0, "EUR": 0.86, "CNY": 7.1, "JPY": 150.0, "GBP": 0.75}
    usd = sum(a / rates[c] for c, a in toast.SDR_AMOUNTS.items())
    assert 1.25 < usd < 1.45


def test_show_dollars_puts_a_dollar_value_beside_bucks(fresh_db):
    from fastapi.testclient import TestClient
    import main
    c = TestClient(main.fastapi_app)
    assert "≈ $" not in c.get("/stats/biscuit").text
    c.post("/stats/biscuit/usd", data={"usd": "1", "_back": "/stats/biscuit"}, follow_redirects=False)
    html = c.get("/stats/biscuit").text
    assert "≈ $250.00" in html                          # ₳250,000 at $1.35 per ₳1,350


def test_each_persona_has_its_own_toast_wallet(fresh_db):
    """"default" is the active persona, so Toast follows a switch."""
    toast.cash_out(13_500)
    uid = dq_account.add_persona("Chase", "manual")
    dq_account.switch(uid)
    try:
        assert toast.wallet()["units"] == 0
        toast.cash_out(2_700)
        assert toast.wallet()["units"] == 2_700
    finally:
        dq_account.switch("you")
    assert toast.wallet()["units"] == 13_500
    assert dq_account.lifetime()["net"] == 0


def test_partner_apps_review_then_confirm(fresh_db):
    """Toast, JellyCash and Butter each take an amount, show a review of
    exactly what happens, and end on a receipt. Nothing moves at review."""
    import re
    from fastapi.testclient import TestClient
    import main
    from engine import dq_credit
    c = TestClient(main.fastapi_app)
    dq_account.set_setting("hooks", "0")
    bal = dq_account.balance()
    html = c.get("/stats/biscuit/toast?do=add&step=review&amount=27000").text
    assert "₶20.00" in html and dq_account.balance() == bal
    r = c.post("/stats/biscuit/toast/cashout", data={"chips": "27000", "_back": "/stats/biscuit/toast?do=add&step=done"},
               follow_redirects=False)
    assert "Moved to Toast" in c.get(r.headers["location"]).text
    html = c.get("/stats/biscuit/toast?do=send&step=review&pay=jelly&amount=8").text
    assert "Payment schedule" in html and "₶2.00" in html
    assert "which is your Toast balance" in c.get("/stats/biscuit/toast?do=send&step=review&pay=toast&amount=999").text
    html = c.get("/stats/biscuit/jellycash?step=review&plan=pay4&amount=100000").text
    assert "₳104,000" in html and "APR" in html and not dq_credit.loans()
    r = c.post("/stats/biscuit/credit", data={"action": "pay4", "amount": "100000", "_back": "/stats/biscuit/jellycash?step=done"},
               follow_redirects=False)
    assert "all set" in c.get(r.headers["location"]).text
    assert "Monthly approval" in c.get("/stats/biscuit/jellycash?step=review&plan=monthly&amount=5").text
    # Amounts are preset blocks, not a typed field. With hooks off nothing is picked.
    html = c.get("/stats/biscuit/jellycash?plan=pay4").text
    blocks = html[html.index('class="pt-blocks"'):html.index("</fieldset>", html.index('class="pt-blocks"'))]
    assert 'class="pt-block' in blocks and 'type="text"' not in blocks and " checked" not in blocks
    html = c.get("/stats/biscuit/butter?do=draw&step=review&amount=50000").text
    assert "Review your cash draw" in html
    c.post("/stats/biscuit/credit", data={"action": "butter", "amount": "50000", "_back": "/stats/biscuit/butter"})
    html = c.get("/stats/biscuit/butter?do=pay").text
    assert "Full balance" in html and "₳50,000" in html
    lid = re.search(r'name="loan" value="(\d+)"', html).group(1)
    r = c.post("/stats/biscuit/credit", data={"action": "pay", "loan": lid, "amount": "50000",
                                              "_back": "/stats/biscuit/butter?do=pay&step=done"}, follow_redirects=False)
    assert "Payment sent" in c.get(r.headers["location"]).text
    assert all(x in c.get("/stats/biscuit/credit").text for x in ("Open Toast", "Open JellyCash", "Open Butter"))
    html = c.get("/stats/biscuit/butter?do=draw").text
    assert "All available" in html and "required checked" not in html
    # With hooks on, the app picks the whole line for you.
    dq_account.set_setting("hooks", "1")
    html = c.get("/stats/biscuit/jellycash?plan=pay4").text
    assert "You're approved for" in html
    assert re.search(r'value="(\d+)" required checked', html).group(1) == re.findall(r'value="(\d+)" required', html)[-1]
    html = c.get("/stats/biscuit/butter?do=draw").text
    assert re.search(r'value="(\d+)" required checked', html).group(1) == re.findall(r'value="(\d+)" required', html)[-1]
