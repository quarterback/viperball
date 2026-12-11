"""Toast (₶): the wallet coin that sits between the betting chips and dollars.

Four layers of money, from the table to the scoreboard:

    ₳ bucks   the chips on the table. Fixed to Toast: ₳1,350 per ₶.
    ₶ Toast   the wallet coin. It aims for ₯1.00, wobbles a little each week,
              and now and then breaks the peg (a drop to about ₯0.85) and
              climbs back.
    ₯ Bourse  floats against a basket of currencies, the same mean reverting
              walk the pro league uses (engine/bourse.py), stepped weekly.
    $ USD     scorekeeping only. The basket is the IMF's SDR (dollar, euro,
              yuan, yen, pound), priced in dollars once a day from published
              rates. FX_MODE "fixed" holds it at $1.35 instead, so runs repeat.

At launch ₶1 = ₯1 = 1 basket = $1.35, so ₳1,000 is about $1.00.

The rates step once for every college week played, in any save, and every
step is seeded by its number, so the same run of weeks gives the same rates.
Every ledger line keeps the id of the rates in force, so any line can be
valued in dollars at its own time. That splits a result in dollars into what
the bets did and what the currency did.

The wallet holds Toast in units of ₳1 (1,350 units = ₶1), so moving chips
in and out never leaves dust. Nothing here touches the game: no team, budget
or booster ever sees a chip or a Toast.
"""
from __future__ import annotations

import datetime
import json
import os
import random
import time
import urllib.request
from typing import Dict, Iterable, List, Optional

from engine import dq_account

#: Chips per Toast. Fixed at launch.
CHIPS_PER_TOAST = 1350
#: Dollars per basket unit when FX_MODE is "fixed", and for ledger lines
#: older than Toast.
USD_PER_BASKET = 1.35
#: "daily": the basket's dollar price is read once a day (UTC) from published
#: rates and kept; a day the source can't be reached carries the last price.
#: "fixed": always USD_PER_BASKET, for tests and repeatable study runs.
FX_MODE = os.environ.get("TOAST_USD", "daily")
#: The SDR basket: units of each currency in one SDR (IMF, August 2022).
SDR_AMOUNTS = {"USD": 0.57813, "EUR": 0.37379, "CNY": 1.0993, "JPY": 13.452, "GBP": 0.08087}
RATES_URL = "https://open.er-api.com/v6/latest/USD"
#: How long a day that carried the last price waits before trying again.
RETRY_SECONDS = 3600
#: The book's cut when Toast buys chips. 0 means none; a knob for studies.
SPREAD = 0.0
#: JellyCash: pay in this many parts, one now and one each week after.
JELLY_PARTS = 4
#: Rates before the first step, and for ledger lines older than Toast.
LAUNCH = {"id": None, "bourse": 1.0, "peg": 1.0, "usd": USD_PER_BASKET}

# Weekly walk. The pro league's yearly walk (reversion 0.25, swing 0.10)
# scaled to about a dozen steps a season.
BOURSE_REVERSION = 0.02
BOURSE_SWING = 0.026
BOURSE_SHOCK_P = 0.01
BOURSE_SHOCK = 0.08
BOURSE_FLOOR, BOURSE_CEIL = 0.60, 1.50
PEG_WOBBLE = 0.003
PEG_BREAK_P = 0.04
PEG_BREAK = (0.82, 0.92)
PEG_RECOVERY = 0.35

#: Chip ledger kinds that are bets, markets or contests (the betting result).
BET_KINDS = ("stake", "payout", "refund", "cashout", "trade", "sale", "market payout",
             "entry", "fantasy payout")


def _fetch() -> Dict:
    """Today's published rates, units per dollar. Raises on any failure."""
    req = urllib.request.Request(RATES_URL, headers={"User-Agent": "viperball"})
    with urllib.request.urlopen(req, timeout=4) as r:
        data = json.load(r)
    rates = data["rates"]
    usd = sum(a / float(rates[c]) for c, a in SDR_AMOUNTS.items())
    return {"usd": round(usd, 6), "as_of": data.get("time_last_update_utc", "")}


def _today() -> str:
    return datetime.datetime.now(datetime.timezone.utc).date().isoformat()


def usd_per_basket(conn=None) -> float:
    """Dollars per basket today. In daily mode the first ask of a day reads
    the published rates and keeps them; later asks that day read the kept
    price."""
    if FX_MODE != "daily":
        return USD_PER_BASKET
    own = conn is None
    conn = conn or dq_account._conn()
    try:
        day = _today()
        row = conn.execute("SELECT * FROM dq_usd WHERE day=?", (day,)).fetchone()
        if row and (row["source"] != "carried" or time.time() - row["fetched_at"] < RETRY_SECONDS):
            return float(row["usd"])
        try:
            got = _fetch()
            usd, source, as_of = got["usd"], "published", got["as_of"]
        except Exception:
            last = conn.execute("SELECT usd FROM dq_usd WHERE source='published' "
                                "ORDER BY day DESC LIMIT 1").fetchone()
            usd, source, as_of = (float(last["usd"]) if last else USD_PER_BASKET), "carried", ""
        conn.execute("INSERT INTO dq_usd (day, usd, source, as_of, fetched_at) VALUES (?,?,?,?,?) "
                     "ON CONFLICT(day) DO UPDATE SET usd=excluded.usd, source=excluded.source, "
                     "as_of=excluded.as_of, fetched_at=excluded.fetched_at",
                     (day, usd, source, as_of, time.time()))
        if own:
            conn.commit()
        return usd
    finally:
        if own:
            conn.close()


def daily() -> None:
    """Bring the rates up to today's dollar price: when it differs from the
    rates in force, write a day step that keeps the peg and the Bourse."""
    conn = dq_account._conn()
    try:
        usd = usd_per_basket(conn)
        prev = _latest(conn)
        if abs(prev["usd"] - usd) > 1e-9:
            conn.execute("INSERT INTO dq_fx (ts, session_id, week, kind, bourse, peg, usd) "
                         "VALUES (?,?,?,?,?,?,?)", (time.time(), _today(), 0, "day",
                                                    prev["bourse"], prev["peg"], usd))
        conn.commit()
    finally:
        conn.close()


def usd_days(limit: int = 14) -> List[Dict]:
    conn = dq_account._conn()
    try:
        return [dict(r) for r in conn.execute("SELECT day, usd, source, as_of FROM dq_usd "
                                              "ORDER BY day DESC LIMIT ?", (int(limit),)).fetchall()]
    finally:
        conn.close()


def fmt(units: int) -> str:
    """₶ amount for a sentence, to the cent."""
    return f"₶{units / CHIPS_PER_TOAST:,.2f}"


def to_units(toast: float) -> int:
    return int(round(float(toast) * CHIPS_PER_TOAST))


# ── rates ────────────────────────────────────────────────────────────────────

def _step(prev: Dict, n: int) -> Dict:
    rng = random.Random(f"toast:{n}")
    b = prev["bourse"] + BOURSE_REVERSION * (1.0 - prev["bourse"]) + rng.gauss(0, BOURSE_SWING)
    if rng.random() < BOURSE_SHOCK_P:
        b *= 1 + rng.choice((-1, 1)) * BOURSE_SHOCK
    b = min(BOURSE_CEIL, max(BOURSE_FLOOR, b))
    p = prev["peg"]
    if p < 0.995:
        p = p + PEG_RECOVERY * (1.0 - p) + rng.gauss(0, PEG_WOBBLE)
    elif rng.random() < PEG_BREAK_P:
        p = rng.uniform(*PEG_BREAK)
    else:
        p = 1.0 + rng.gauss(0, PEG_WOBBLE)
    p = min(1.02, max(0.50, p))
    return {"bourse": round(b, 4), "peg": round(p, 4), "usd": prev["usd"]}


def _latest(conn) -> Dict:
    r = conn.execute("SELECT * FROM dq_fx ORDER BY id DESC LIMIT 1").fetchone()
    return dict(r) if r else dict(LAUNCH)


def rates(fx_id: Optional[int] = None) -> Dict:
    """The rates in force now, or for one ledger line's fx id."""
    if fx_id is None:
        daily()
    conn = dq_account._conn()
    try:
        if fx_id is None:
            r = _latest(conn)
        else:
            row = conn.execute("SELECT * FROM dq_fx WHERE id=?", (fx_id,)).fetchone()
            r = dict(row) if row else dict(LAUNCH)
    finally:
        conn.close()
    return _describe(r)


def _describe(r: Dict) -> Dict:
    usd_toast = r["peg"] * r["bourse"] * r["usd"]
    return {"id": r.get("id"), "week": r.get("week"), "kind": r.get("kind", "launch"),
            "session_id": r.get("session_id", ""),
            "ts": r.get("ts"), "peg": r["peg"], "bourse": r["bourse"], "usd_basket": r["usd"],
            "usd_per_toast": round(usd_toast, 4),
            "usd_per_1000_chips": round(usd_toast * 1000 / CHIPS_PER_TOAST, 4),
            "pegged": abs(r["peg"] - 1.0) < 0.01}


def _usd(chips: int, r: Dict) -> float:
    return chips / CHIPS_PER_TOAST * r["peg"] * r["bourse"] * r["usd"]


def tick(session_id: str, weeks: Iterable[int]) -> int:
    """Step the rates once for each finished week of this save not yet
    counted. Returns how many steps were taken. Collects JellyCash parts."""
    weeks = sorted({int(w) for w in weeks if w is not None})
    daily()
    if not weeks:
        return 0
    conn = dq_account._conn()
    n = 0
    try:
        have = {r[0] for r in conn.execute(
            "SELECT week FROM dq_fx WHERE session_id=? AND kind='week'", (session_id,)).fetchall()}
        for w in weeks:
            if w in have:
                continue
            prev = _latest(conn)
            count = conn.execute("SELECT COUNT(*) FROM dq_fx").fetchone()[0]
            nxt = _step(prev, count + 1)
            conn.execute("INSERT INTO dq_fx (ts, session_id, week, kind, bourse, peg, usd) "
                         "VALUES (?,?,?,?,?,?,?)", (time.time(), session_id, w, "week",
                                                    nxt["bourse"], nxt["peg"], nxt["usd"]))
            n += 1
        if n:
            _collect(conn)
        conn.commit()
    finally:
        conn.close()
    return n


def depeg(peg: float = 0.85, note: str = "shock") -> Dict:
    """Break the peg now, for a study run. The walk climbs back from here."""
    conn = dq_account._conn()
    try:
        prev = _latest(conn)
        conn.execute("INSERT INTO dq_fx (ts, session_id, week, kind, bourse, peg, usd) "
                     "VALUES (?,?,?,?,?,?,?)", (time.time(), "", 0, note,
                                                prev["bourse"], round(float(peg), 4), prev["usd"]))
        conn.commit()
    finally:
        conn.close()
    dq_account.log("toast_depeg", data={"peg": float(peg)}, force=True)
    return rates()


def history(limit: int = 30) -> List[Dict]:
    conn = dq_account._conn()
    try:
        rows = conn.execute("SELECT * FROM dq_fx ORDER BY id DESC LIMIT ?", (int(limit),)).fetchall()
    finally:
        conn.close()
    return [_describe(dict(r)) for r in reversed(rows)]


# ── the wallet ───────────────────────────────────────────────────────────────

def _units(conn, user_id: str) -> int:
    r = conn.execute("SELECT units FROM dq_toast WHERE user_id=?", (user_id,)).fetchone()
    return int(r["units"]) if r else 0


def _move(conn, user_id: str, kind: str, units: int, chips: int, note: str = "") -> int:
    bal = _units(conn, user_id) + int(units)
    if bal < 0:
        raise ValueError(f"Your Toast Wallet holds {fmt(bal - units)}. Lower the amount.")
    conn.execute("INSERT INTO dq_toast (user_id, units) VALUES (?,?) "
                 "ON CONFLICT(user_id) DO UPDATE SET units=excluded.units", (user_id, bal))
    fx = conn.execute("SELECT MAX(id) FROM dq_fx").fetchone()[0]
    conn.execute("INSERT INTO dq_toast_ledger (user_id, ts, kind, units, chips, balance, fx_id, note) "
                 "VALUES (?,?,?,?,?,?,?,?)", (user_id, time.time(), kind, int(units), int(chips),
                                              bal, fx, note))
    return bal


def cash_out(chips: int, user_id: str = "default") -> Dict:
    """Move chips off the table into the Toast Wallet."""
    daily()
    chips = int(chips)
    if chips <= 0:
        raise ValueError("Enter how many bucks to move, ₳1 or more.")
    dq_account.account(user_id)
    conn = dq_account._conn()
    try:
        bal = dq_account._post(conn, user_id, "to toast", -chips, note="Moved to Toast Wallet")
        units = _move(conn, user_id, "cash out", chips, -chips, "From your bucks")
        conn.commit()
    finally:
        conn.close()
    dq_account.log("toast_cash_out", data={"chips": chips})
    return {"chips": chips, "toast": round(chips / CHIPS_PER_TOAST, 2), "balance": bal,
            "wallet": round(units / CHIPS_PER_TOAST, 2)}


def buy_chips(toast: float, user_id: str = "default") -> Dict:
    """Spend Toast from the wallet on chips."""
    daily()
    units = to_units(toast)
    if units <= 0:
        raise ValueError("Enter how much Toast to spend, ₶0.01 or more.")
    chips = int(units * (1 - SPREAD))
    dq_account.account(user_id)
    conn = dq_account._conn()
    try:
        wallet = _move(conn, user_id, "buy chips", -units, chips, "Bought bucks")
        bal = dq_account._post(conn, user_id, "from toast", chips, note="Bought with Toast")
        conn.commit()
    finally:
        conn.close()
    dq_account.log("toast_buy_chips", data={"units": units, "chips": chips})
    return {"chips": chips, "toast": round(units / CHIPS_PER_TOAST, 2), "balance": bal,
            "wallet": round(wallet / CHIPS_PER_TOAST, 2)}


def sweep_in(conn, user_id: str, chips: int, note: str = "") -> int:
    """Auto sweep: move a win's profit to the wallet inside the payout's own
    transaction. Returns the chip balance after."""
    bal = dq_account._post(conn, user_id, "sweep", -int(chips), note="Swept to Toast Wallet")
    _move(conn, user_id, "sweep", int(chips), -int(chips), note or "Winnings")
    return bal


# ── JellyCash: chips now, Toast in four parts ───────────────────────────────

def _parts(units: int) -> List[int]:
    q = units // JELLY_PARTS
    return [q] * (JELLY_PARTS - 1) + [units - q * (JELLY_PARTS - 1)]


def jelly_buy(toast: float, user_id: str = "default") -> Dict:
    """Buy chips worth `toast` now; pay a quarter from the wallet today and a
    quarter each week the rates step. A part the wallet can't cover waits
    and counts as late."""
    daily()
    units = to_units(toast)
    if units < JELLY_PARTS:
        raise ValueError("Enter how much Toast to split, ₶0.01 or more.")
    chips = int(units * (1 - SPREAD))
    first = _parts(units)[0]
    dq_account.account(user_id)
    conn = dq_account._conn()
    try:
        fx = conn.execute("SELECT MAX(id) FROM dq_fx").fetchone()[0]
        cur = conn.execute("INSERT INTO dq_jelly (user_id, opened_at, chips, units, paid, last_fx) "
                           "VALUES (?,?,?,?,1,?)", (user_id, time.time(), chips, units, fx))
        jid = cur.lastrowid
        _move(conn, user_id, "jellycash", -first, 0, f"JellyCash {jid}: part 1 of {JELLY_PARTS}")
        bal = dq_account._post(conn, user_id, "jellycash", chips, note=f"JellyCash {jid}: bucks now")
        conn.commit()
    finally:
        conn.close()
    dq_account.log("jelly_buy", data={"units": units, "chips": chips})
    return {"plan": jid, "chips": chips, "balance": bal, "paid_now": round(first / CHIPS_PER_TOAST, 2),
            "owed": round((units - first) / CHIPS_PER_TOAST, 2)}


def _collect(conn) -> None:
    fx = conn.execute("SELECT MAX(id) FROM dq_fx").fetchone()[0]
    for p in conn.execute("SELECT * FROM dq_jelly WHERE status='open'").fetchall():
        if p["last_fx"] is not None and fx is not None and p["last_fx"] >= fx:
            continue
        part = _parts(int(p["units"]))[int(p["paid"])]
        if _units(conn, p["user_id"]) >= part:
            _move(conn, p["user_id"], "jellycash", -part, 0,
                  f"JellyCash {p['id']}: part {p['paid'] + 1} of {JELLY_PARTS}")
            paid = int(p["paid"]) + 1
            conn.execute("UPDATE dq_jelly SET paid=?, last_fx=?, status=? WHERE id=?",
                         (paid, fx, "paid" if paid >= JELLY_PARTS else "open", p["id"]))
        else:
            conn.execute("UPDATE dq_jelly SET late=late+1, last_fx=? WHERE id=?", (fx, p["id"]))


def owed_units(user_id: str = "default", conn=None) -> int:
    own = conn is None
    conn = conn or dq_account._conn()
    try:
        total = 0
        for p in conn.execute("SELECT units, paid FROM dq_jelly WHERE user_id=? AND status='open'",
                              (user_id,)).fetchall():
            total += sum(_parts(int(p["units"]))[int(p["paid"]):])
        return total
    finally:
        if own:
            conn.close()


def plans(user_id: str = "default") -> List[Dict]:
    conn = dq_account._conn()
    try:
        out = []
        for p in conn.execute("SELECT * FROM dq_jelly WHERE user_id=? ORDER BY id DESC LIMIT 20",
                              (user_id,)).fetchall():
            d = dict(p)
            left = sum(_parts(int(p["units"]))[int(p["paid"]):])
            d.update(toast=round(p["units"] / CHIPS_PER_TOAST, 2), owed=round(left / CHIPS_PER_TOAST, 2),
                     parts=JELLY_PARTS)
            out.append(d)
        return out
    finally:
        conn.close()


# ── the wallet and the dollar report ─────────────────────────────────────────

def wallet(user_id: str = "default") -> Dict:
    """The Toast Wallet: what it holds, what is owed, the rates now."""
    dq_account.account(user_id)
    conn = dq_account._conn()
    try:
        units = _units(conn, user_id)
        owed = owed_units(user_id, conn)
        rows = conn.execute("SELECT * FROM dq_toast_ledger WHERE user_id=? ORDER BY id DESC LIMIT 12",
                            (user_id,)).fetchall()
    finally:
        conn.close()
    r = rates()
    return {"units": units, "toast": round(units / CHIPS_PER_TOAST, 2), "owed": round(owed / CHIPS_PER_TOAST, 2),
            "usd": round(units / CHIPS_PER_TOAST * r["usd_per_toast"], 2), "rates": r,
            "chips_per_toast": CHIPS_PER_TOAST, "sweep": dq_account.setting("sweep", user_id) == "1",
            "ledger": [dict(x, toast=round(x["units"] / CHIPS_PER_TOAST, 2),
                            wallet=round(x["balance"] / CHIPS_PER_TOAST, 2)) for x in rows]}


def report(user_id: str = "default") -> Dict:
    """The account in dollars: what went in (valued when it went in), what
    the chips and Toast are worth now, and the split between the betting
    result and the currency result. Lines older than Toast count at the
    launch rate."""
    life = dq_account.lifetime(user_id)
    daily()
    conn = dq_account._conn()
    try:
        fx = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM dq_fx").fetchall()}
        rows = conn.execute("SELECT kind, amount, fx_id FROM dq_ledger WHERE user_id=?",
                            (user_id,)).fetchall()
        units = _units(conn, user_id)
        owed = owed_units(user_id, conn)
    finally:
        conn.close()
    now = _latest_from(fx)
    put_in = betting = 0.0
    for r in rows:
        at = fx.get(r["fx_id"], LAUNCH)
        if r["kind"] in ("grant", "deposit"):
            put_in += _usd(r["amount"], at)
        elif r["kind"] in BET_KINDS:
            betting += _usd(r["amount"], at)
    riding = life["open_stake"] + life["in_play"]
    betting += _usd(riding, now)
    holdings = _usd(life["balance"] + riding + units - owed, now)
    net = holdings - put_in
    return {"put_in": round(put_in, 2), "now": round(holdings, 2), "net": round(net, 2),
            "betting": round(betting, 2), "currency": round(net - betting, 2),
            "chips_usd": round(_usd(life["balance"], now), 2),
            "toast_usd": round(_usd(units, now), 2), "owed_usd": round(_usd(owed, now), 2),
            "rates": _describe(now)}


def _latest_from(fx: Dict) -> Dict:
    return fx[max(fx)] if fx else dict(LAUNCH)


# "default" means the active persona here too, as in dq_account.
for _name, _fn in list(globals().items()):
    if callable(_fn) and not _name.startswith("_") and getattr(_fn, "__module__", "") == __name__:
        globals()[_name] = dq_account._persona_aware(_fn)
