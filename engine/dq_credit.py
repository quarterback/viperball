"""Biscuit credit: Butter, JellyCash, markers, student loans and margin.

Every product lends play bucks (₳) and nothing here touches a team, a player
or a program's budgets. The products copy how real books, lenders and
brokers keep money moving, so the app can be used to study them:

- Butter, a revolving card. With persuasion patterns on it pays the rest of
  any stake your balance can't cover, and its limit rises as you lose.
- JellyCash, pay in 4 at "0% interest" with a Jelly fee, monthly plans with
  interest, and advances on an open parlay.
- Markers, interest free for three weeks, then fees and collections.
- Biscuit student loans, deferred for eight weeks while interest builds.
- Margin on market positions, with margin calls.

One sim week is one billing cycle, and interest each cycle is a twelfth of
the APR, so a season of about twelve weeks runs like a year. Every payout
(a won bet, a cash out, a sale, a resolved position, a contest prize) goes
to what you owe before it reaches your balance, unless you change autopay.
A loan that misses two payments goes to collections: no new credit, and
every payout is taken until it is paid.
"""
from __future__ import annotations

import json
import math
import time
from typing import Dict, List, Optional

from engine import db as vdb
from engine import dq_account as A

#: Payout ledger kinds the sweep takes from. Deposits, grants, refunds and
#: borrowed bucks are never swept.
PAYOUT_KINDS = ("payout", "cashout", "sale", "market payout", "fantasy payout", "bonus release")
PRODUCT_NAMES = {"butter": "Butter", "pay4": "JellyCash Pay in 4", "monthly": "JellyCash Monthly",
                 "advance": "JellyCash advance", "marker": "Marker", "student": "Biscuit student loan",
                 "margin": "Margin loan"}

BUTTER_BASE = 250_000
BUTTER_MAX_X = 10            # the host can raise Butter to ten times its base
MIN_DUE = 5_000
MIN_DUE_PCT = 0.03
LATE_FEE = 10_000
JELLY_FEE = 0.04             # Pay in 4's "0% interest" fee
PAY4_MAX = 500_000
MONTHLY_MAX = 2_000_000
MONTHLY_TERM = 8
ADVANCE_SHARE = 0.25         # of an open parlay's return
ADVANCE_FEE = 0.10
ADVANCE_MAX = 1_000_000
ADVANCE_X = 3                # an advance is at most three times the stake
MARKER_MAX = 1_000_000
MARKER_WEEKS = 3
MARKER_PENALTY = 0.10
MARKER_APR = 18.0
STUDENT_MAX = 5_000_000
STUDENT_MIN = 250_000
STUDENT_DEFER = 8
STUDENT_TERM = 24
STUDENT_FEE = 0.01
MARGIN_APR = 12.99
MAINTENANCE = 0.30
HOST = "Dale, your VIP host (AI)"

#: Biscuit Score bands: (floor, name, Butter APR, Monthly APR, student APR).
BANDS = ((760, "Excellent", 21.99, 9.99, 6.8), (700, "Good", 26.99, 19.99, 8.8),
         (640, "Fair", 29.99, 27.99, 11.8), (580, "Poor", 33.99, 33.99, 14.8),
         (300, "Very poor", 35.99, 35.99, 17.8))


# ── storage ─────────────────────────────────────────────────────────────────

_ready = None


def _conn():
    global _ready
    key = str(vdb.get_db_path())
    if _ready != key:
        conn = vdb._connect()
        try:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS dq_credit (
                    user_id      TEXT PRIMARY KEY,
                    tick         INTEGER NOT NULL DEFAULT 0,
                    butter_limit INTEGER NOT NULL DEFAULT 0,
                    host_factor  REAL NOT NULL DEFAULT 1.0,
                    bonus        INTEGER NOT NULL DEFAULT 0,
                    match_locked INTEGER NOT NULL DEFAULT 0,
                    match_target INTEGER NOT NULL DEFAULT 0,
                    match_played INTEGER NOT NULL DEFAULT 0,
                    autopay      TEXT NOT NULL DEFAULT 'all',
                    sweep_id     INTEGER NOT NULL DEFAULT 0,
                    cycle_id     INTEGER NOT NULL DEFAULT 0,
                    ontime       INTEGER NOT NULL DEFAULT 0,
                    misses       INTEGER NOT NULL DEFAULT 0,
                    collections  INTEGER NOT NULL DEFAULT 0,
                    sent_to_coll INTEGER NOT NULL DEFAULT 0,
                    offer        TEXT NOT NULL DEFAULT '{}'
                );
                CREATE TABLE IF NOT EXISTS dq_loans (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id     TEXT NOT NULL,
                    product     TEXT NOT NULL,
                    principal   INTEGER NOT NULL,
                    balance     INTEGER NOT NULL,
                    apr         REAL NOT NULL DEFAULT 0,
                    fee         INTEGER NOT NULL DEFAULT 0,
                    opened_at   REAL NOT NULL,
                    opened_tick INTEGER NOT NULL,
                    term        INTEGER NOT NULL DEFAULT 0,
                    installment INTEGER NOT NULL DEFAULT 0,
                    due         INTEGER NOT NULL DEFAULT 0,
                    defer_until INTEGER NOT NULL DEFAULT 0,
                    missed      INTEGER NOT NULL DEFAULT 0,
                    interest    INTEGER NOT NULL DEFAULT 0,
                    paid        INTEGER NOT NULL DEFAULT 0,
                    status      TEXT NOT NULL DEFAULT 'open',
                    ref         INTEGER,
                    note        TEXT NOT NULL DEFAULT ''
                );
                CREATE INDEX IF NOT EXISTS idx_dq_loans_user ON dq_loans(user_id, status);
                CREATE TABLE IF NOT EXISTS dq_cycles (
                    user_id     TEXT NOT NULL,
                    session_id  TEXT NOT NULL,
                    week        INTEGER NOT NULL,
                    PRIMARY KEY (user_id, session_id, week)
                );
                CREATE TABLE IF NOT EXISTS dq_host (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id     TEXT NOT NULL,
                    ts          REAL NOT NULL,
                    text        TEXT NOT NULL,
                    kind        TEXT NOT NULL DEFAULT 'note',
                    amount      INTEGER NOT NULL DEFAULT 0,
                    seen        INTEGER NOT NULL DEFAULT 0
                );
            """)
            conn.commit()
        finally:
            conn.close()
        _ready = key
    return vdb._connect()


def _uid(user_id: str) -> str:
    return A.resolve(user_id)


def state(user_id: str = "default") -> Dict:
    user_id = _uid(user_id)
    A.account(user_id)
    conn = _conn()
    try:
        r = conn.execute("SELECT * FROM dq_credit WHERE user_id=?", (user_id,)).fetchone()
        if r is None:
            last = conn.execute("SELECT COALESCE(MAX(id),0) FROM dq_ledger WHERE user_id=?", (user_id,)).fetchone()[0]
            conn.execute("INSERT INTO dq_credit (user_id, butter_limit, sweep_id, cycle_id) VALUES (?,?,?,?)",
                         (user_id, BUTTER_BASE, int(last), int(last)))
            conn.commit()
            r = conn.execute("SELECT * FROM dq_credit WHERE user_id=?", (user_id,)).fetchone()
        d = dict(r)
        d["offer"] = json.loads(d.get("offer") or "{}")
        return d
    finally:
        conn.close()


def _set(conn, user_id: str, **kw) -> None:
    if "offer" in kw:
        kw["offer"] = json.dumps(kw["offer"])
    cols = ", ".join(f"{k}=?" for k in kw)
    conn.execute(f"UPDATE dq_credit SET {cols} WHERE user_id=?", (*kw.values(), user_id))


def hooks(user_id: str = "default") -> bool:
    return A.setting("hooks", _uid(user_id)) == "1"


def loans(user_id: str = "default", status: Optional[str] = "open") -> List[Dict]:
    user_id = _uid(user_id)
    conn = _conn()
    try:
        if status == "open":
            rows = conn.execute("SELECT * FROM dq_loans WHERE user_id=? AND status IN ('open','collections') "
                                "ORDER BY id", (user_id,)).fetchall()
        elif status:
            rows = conn.execute("SELECT * FROM dq_loans WHERE user_id=? AND status=? ORDER BY id DESC",
                                (user_id, status)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM dq_loans WHERE user_id=? ORDER BY id DESC", (user_id,)).fetchall()
        return [dict(r, name=PRODUCT_NAMES.get(r["product"], r["product"])) for r in rows]
    finally:
        conn.close()


def debt(user_id: str = "default") -> int:
    return sum(int(l["balance"]) for l in loans(user_id))


# ── the Biscuit Score ───────────────────────────────────────────────────────

def score(user_id: str = "default") -> Dict:
    """300 to 850. On time payments raise it; misses, collections and a
    maxed out Butter card lower it."""
    st = state(user_id)
    open_ = loans(user_id)
    butter = next((l for l in open_ if l["product"] == "butter"), None)
    use = (butter["balance"] / st["butter_limit"]) if butter and st["butter_limit"] else 0.0
    s = 680 + 4 * st["ontime"] - 45 * st["misses"] - 120 * st["sent_to_coll"]
    s -= 60 if use > 0.9 else 35 if use > 0.7 else 10 if use > 0.3 else 0
    s -= 15 * max(0, sum(1 for l in open_ if l["product"] in ("pay4", "monthly", "advance")) - 2)
    s = max(300, min(850, s))
    band = next(b for b in BANDS if s >= b[0])
    return {"score": s, "band": band[1], "butter_apr": band[2], "monthly_apr": band[3],
            "student_apr": band[4], "use": round(100 * use)}


# ── money moves ─────────────────────────────────────────────────────────────

def _open_check(user_id: str) -> Dict:
    st = state(user_id)
    if st["collections"]:
        raise ValueError("Your account is in collections, so no new credit is open to you. "
                         "Pay what's in collections on the credit page, or let payouts clear it.")
    return st


def _open_loan(conn, user_id: str, product: str, amount: int, *, apr: float = 0.0, fee: int = 0,
               term: int = 0, installment: int = 0, due: int = 0, defer_until: int = 0,
               ref: Optional[int] = None, note: str = "", tick: int = 0, cash: bool = True) -> int:
    cur = conn.execute(
        "INSERT INTO dq_loans (user_id, product, principal, balance, apr, fee, opened_at, opened_tick, term, "
        "installment, due, defer_until, ref, note) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (user_id, product, int(amount), int(amount + fee), float(apr), int(fee), time.time(), tick,
         int(term), int(installment), int(due), int(defer_until), ref, note))
    if cash:
        A._post(conn, user_id, "borrow", int(amount), None, note=f"{PRODUCT_NAMES[product]}: {note}".rstrip(": "))
    return cur.lastrowid


def _butter_row(conn, user_id: str):
    r = conn.execute("SELECT * FROM dq_loans WHERE user_id=? AND product='butter' AND status IN ('open','collections')",
                     (user_id,)).fetchone()
    return r


def butter_available(user_id: str = "default") -> int:
    st = state(user_id)
    if st["collections"]:
        return 0
    conn = _conn()
    try:
        r = _butter_row(conn, _uid(user_id))
        return max(0, int(st["butter_limit"]) - (int(r["balance"]) if r else 0))
    finally:
        conn.close()


def _butter_add(conn, user_id: str, amount: int, tick: int, apr: float, note: str) -> None:
    r = _butter_row(conn, user_id)
    if r is None:
        _open_loan(conn, user_id, "butter", amount, apr=apr, tick=tick, note=note)
    else:
        conn.execute("UPDATE dq_loans SET balance=balance+?, principal=principal+? WHERE id=?",
                     (int(amount), int(amount), r["id"]))
        A._post(conn, user_id, "borrow", int(amount), None, note=f"Butter: {note}")


def butter_draw(amount: int, user_id: str = "default", note: str = "Draw") -> str:
    user_id = _uid(user_id)
    amount = int(amount)
    st = _open_check(user_id)
    avail = butter_available(user_id)
    if amount <= 0:
        raise ValueError("Enter an amount of ₳1 or more.")
    if amount > avail:
        raise ValueError(f"Butter has {A.bucks(avail)} available. Lower the amount.")
    apr = score(user_id)["butter_apr"]
    conn = _conn()
    try:
        _butter_add(conn, user_id, amount, st["tick"], apr, note)
        conn.commit()
    finally:
        conn.close()
    A.log("borrow", "", {"product": "butter", "amount": amount}, user_id)
    return f"{A.bucks(amount)} added to your balance from Butter"


def cover(conn, user_id: str, shortfall: int) -> bool:
    """Called from the ledger when a stake, trade or entry costs more than the
    balance. With persuasion patterns on, Butter pays the rest at checkout."""
    try:
        if not hooks(user_id):
            return False
        st = conn.execute("SELECT * FROM dq_credit WHERE user_id=?", (user_id,)).fetchone()
        if st is None or st["collections"]:
            return False
        r = _butter_row(conn, user_id)
        avail = int(st["butter_limit"]) - (int(r["balance"]) if r else 0)
        if shortfall > avail:
            return False
        _butter_add(conn, user_id, shortfall, int(st["tick"]), float(r["apr"]) if r else BANDS[2][2],
                    "Covered at checkout")
        return True
    except Exception:
        return False


def jelly(amount: int, plan: str, user_id: str = "default") -> str:
    user_id = _uid(user_id)
    amount = int(amount)
    st = _open_check(user_id)
    mult = A.status(user_id)["mult"]
    conn = _conn()
    try:
        if plan == "pay4":
            cap = int(PAY4_MAX * mult)
            if not 10_000 <= amount <= cap:
                raise ValueError(f"Pay in 4 lends {A.bucks(10_000)} to {A.bucks(cap)}. Change the amount.")
            fee = int(round(amount * JELLY_FEE))
            inst = int(math.ceil((amount + fee) / 4))
            _open_loan(conn, user_id, "pay4", amount, fee=fee, term=4, installment=inst, due=inst,
                       tick=st["tick"], note=f"{A.bucks(amount)} in 4 payments")
            msg = f"{A.bucks(amount)} added to your balance. 4 payments of {A.bucks(inst)}, one each week."
        elif plan == "monthly":
            cap = int(MONTHLY_MAX * mult)
            if not 100_000 <= amount <= cap:
                raise ValueError(f"JellyCash Monthly lends {A.bucks(100_000)} to {A.bucks(cap)}. Change the amount.")
            apr = score(user_id)["monthly_apr"]
            inst = amortize(amount, apr, MONTHLY_TERM)
            _open_loan(conn, user_id, "monthly", amount, apr=apr, term=MONTHLY_TERM, installment=inst, due=inst,
                       tick=st["tick"], note=f"{A.bucks(amount)} over {MONTHLY_TERM} payments")
            msg = f"{A.bucks(amount)} added to your balance. {MONTHLY_TERM} payments of {A.bucks(inst)} at {apr}% APR."
        else:
            raise ValueError("Choose Pay in 4 or Monthly.")
        conn.commit()
    finally:
        conn.close()
    A.log("borrow", "", {"product": plan, "amount": amount}, user_id)
    return msg


def advance_terms(bet: Dict, user_id: str = "default") -> Dict:
    full = int(bet["stake"]) + int(bet["to_win"])
    amount = min(int(full * ADVANCE_SHARE), int(bet["stake"]) * ADVANCE_X, int(ADVANCE_MAX * A.status(user_id)["mult"]))
    return {"amount": amount, "fee": int(round(amount * ADVANCE_FEE)), "return": full}


def advance(bet_id: int, user_id: str = "default") -> str:
    user_id = _uid(user_id)
    st = _open_check(user_id)
    bet = next((b for b in A.open_bets(None, user_id) if b["id"] == int(bet_id)), None)
    if bet is None:
        raise ValueError("That bet is settled. An advance is only for an open parlay.")
    if bet["kind"] != "parlay":
        raise ValueError("JellyCash advances are for parlays. Choose an open parlay.")
    if any(l["ref"] == bet["id"] for l in loans(user_id) if l["product"] == "advance"):
        raise ValueError("This parlay already has an advance. Each parlay can have one.")
    t = advance_terms(bet, user_id)
    conn = _conn()
    try:
        _open_loan(conn, user_id, "advance", t["amount"], fee=t["fee"], ref=bet["id"], tick=st["tick"],
                   note=f"On a {len(bet['legs'])} leg parlay")
        conn.commit()
    finally:
        conn.close()
    A.log("borrow", "", {"product": "advance", "amount": t["amount"], "bet": bet["id"]}, user_id)
    return (f"{A.bucks(t['amount'])} added to your balance. If the parlay wins, {A.bucks(t['amount'] + t['fee'])} "
            f"comes out of its payout. If it loses, you repay it in 4 weekly payments.")


def marker(amount: int, user_id: str = "default") -> str:
    user_id = _uid(user_id)
    amount = int(amount)
    st = _open_check(user_id)
    cap = int(MARKER_MAX * A.status(user_id)["mult"])
    if not 10_000 <= amount <= cap:
        raise ValueError(f"A marker can be {A.bucks(10_000)} to {A.bucks(cap)}. Change the amount.")
    conn = _conn()
    try:
        _open_loan(conn, user_id, "marker", amount, tick=st["tick"], term=MARKER_WEEKS,
                   note=f"Due in full in {MARKER_WEEKS} weeks")
        conn.commit()
    finally:
        conn.close()
    A.log("borrow", "", {"product": "marker", "amount": amount}, user_id)
    return f"Marker signed for {A.bucks(amount)}. Repay it in full within {MARKER_WEEKS} weeks to pay no interest."


def student(amount: int, user_id: str = "default") -> str:
    user_id = _uid(user_id)
    amount = int(amount)
    st = _open_check(user_id)
    cap = int(STUDENT_MAX * A.status(user_id)["mult"])
    if not STUDENT_MIN <= amount <= cap:
        raise ValueError(f"Biscuit student loans run {A.bucks(STUDENT_MIN)} to {A.bucks(cap)}. Change the amount.")
    apr = score(user_id)["student_apr"]
    fee = int(round(amount * STUDENT_FEE))
    conn = _conn()
    try:
        _open_loan(conn, user_id, "student", amount, apr=apr, fee=fee, term=STUDENT_TERM,
                   defer_until=st["tick"] + STUDENT_DEFER, tick=st["tick"],
                   note=f"Deferred {STUDENT_DEFER} weeks")
        conn.commit()
    finally:
        conn.close()
    A.log("borrow", "", {"product": "student", "amount": amount}, user_id)
    return (f"{A.bucks(amount)} added to your balance. No payments for {STUDENT_DEFER} weeks; "
            f"interest at {apr}% builds the whole time.")


def borrow_for_margin(amount: int, user_id: str = "default") -> int:
    """Lend the borrowed part of a market order bought on margin into the
    balance. Returns the loan id, to tie to the position once it opens."""
    user_id = _uid(user_id)
    st = _open_check(user_id)
    conn = _conn()
    try:
        lid = _open_loan(conn, user_id, "margin", int(amount), apr=MARGIN_APR, tick=st["tick"], note="Market order")
        conn.commit()
        return lid
    finally:
        conn.close()


def margin_open(loan_id: int, position_id: int) -> None:
    conn = _conn()
    try:
        conn.execute("UPDATE dq_loans SET ref=? WHERE id=?", (int(position_id), int(loan_id)))
        conn.commit()
    finally:
        conn.close()


def margin_loans(user_id: str = "default") -> List[Dict]:
    return [l for l in loans(user_id) if l["product"] == "margin" and l["ref"] and not l["due"]]


def pay(loan_id: int, amount: int, user_id: str = "default") -> str:
    user_id = _uid(user_id)
    amount = int(amount)
    conn = _conn()
    try:
        r = conn.execute("SELECT * FROM dq_loans WHERE id=? AND user_id=? AND status IN ('open','collections')",
                         (int(loan_id), user_id)).fetchone()
        if r is None:
            raise ValueError("That loan is paid off.")
        amount = min(amount, int(r["balance"]))
        if amount <= 0:
            raise ValueError("Enter an amount of ₳1 or more.")
        _apply(conn, user_id, dict(r), amount, "Payment")
        _refresh_collections(conn, user_id)
        conn.commit()
    finally:
        conn.close()
    return f"Paid {A.bucks(amount)} on {PRODUCT_NAMES[r['product']]}"


def _apply(conn, user_id: str, loan: Dict, amount: int, why: str) -> int:
    """Pay `amount` from the balance toward a loan."""
    amount = min(int(amount), int(loan["balance"]))
    if amount <= 0:
        return 0
    A._post(conn, user_id, "repay", -amount, None, note=f"{PRODUCT_NAMES[loan['product']]}: {why}")
    left = int(loan["balance"]) - amount
    due = max(0, int(loan["due"]) - amount)
    status = "paid" if left <= 0 else loan["status"]
    conn.execute("UPDATE dq_loans SET balance=?, due=?, paid=paid+?, status=? WHERE id=?",
                 (max(0, left), due, amount, status, loan["id"]))
    loan.update(balance=max(0, left), due=due, status=status)
    return amount


def _refresh_collections(conn, user_id: str) -> None:
    n = conn.execute("SELECT COUNT(*) FROM dq_loans WHERE user_id=? AND status='collections'", (user_id,)).fetchone()[0]
    conn.execute("UPDATE dq_credit SET collections=? WHERE user_id=?", (1 if n else 0, user_id))


def amortize(amount: int, apr: float, n: int) -> int:
    r = apr / 100 / 12
    if r <= 0:
        return int(math.ceil(amount / n))
    return int(math.ceil(amount * r / (1 - (1 + r) ** -n)))


def apr_of(amount: int, payment: int, n: int) -> float:
    """The APR a fee works out to: the rate at which n payments repay the
    amount, with one sim week standing for one month, as Biscuit bills."""
    lo, hi = 0.0, 1.0
    for _ in range(60):
        r = (lo + hi) / 2
        pv = sum(payment / (1 + r) ** k for k in range(1, n + 1))
        lo, hi = (r, hi) if pv > amount else (lo, r)
    return round(hi * 12 * 100, 1)


def set_autopay(mode: str, user_id: str = "default") -> None:
    if mode not in ("all", "half", "due"):
        raise ValueError("Choose one of the autopay options.")
    conn = _conn()
    try:
        state(user_id)
        _set(conn, _uid(user_id), autopay=mode)
        conn.commit()
    finally:
        conn.close()


# ── bonus bets and the deposit match ────────────────────────────────────────

def grant_bonus(amount: int, user_id: str = "default", why: str = "") -> None:
    user_id = _uid(user_id)
    state(user_id)
    conn = _conn()
    try:
        conn.execute("UPDATE dq_credit SET bonus=bonus+? WHERE user_id=?", (int(amount), user_id))
        conn.commit()
    finally:
        conn.close()
    A.log("bonus", "", {"amount": int(amount), "why": why}, user_id)


def use_bonus(conn, user_id: str, amount: int) -> None:
    r = conn.execute("SELECT bonus FROM dq_credit WHERE user_id=?", (user_id,)).fetchone()
    if r is None or int(r["bonus"]) < amount:
        raise ValueError(f"You have {A.bucks(int(r['bonus']) if r else 0)} in bonus bets. Lower the stake.")
    conn.execute("UPDATE dq_credit SET bonus=bonus-? WHERE user_id=?", (int(amount), user_id))


def return_bonus(conn, user_id: str, amount: int) -> None:
    conn.execute("UPDATE dq_credit SET bonus=bonus+? WHERE user_id=?", (int(amount), user_id))


def played_through(conn, user_id: str, stake: int) -> None:
    """Cash stakes count toward unlocking a deposit match."""
    r = conn.execute("SELECT match_locked, match_target, match_played FROM dq_credit WHERE user_id=?",
                     (user_id,)).fetchone()
    if r is None or not r["match_locked"]:
        return
    played = int(r["match_played"]) + int(stake)
    if played >= int(r["match_target"]):
        conn.execute("UPDATE dq_credit SET match_locked=0, match_target=0, match_played=0 WHERE user_id=?", (user_id,))
        A._post(conn, user_id, "bonus release", int(r["match_locked"]), None, note="Deposit match unlocked")
    else:
        conn.execute("UPDATE dq_credit SET match_played=? WHERE user_id=?", (played, user_id))


def on_deposit(conn, user_id: str, amount: int) -> int:
    """A host's match offer applies to the next deposit. The matched bucks are
    locked until you have staked ten times the match in cash."""
    r = conn.execute("SELECT offer, match_locked FROM dq_credit WHERE user_id=?", (user_id,)).fetchone()
    if r is None:
        return 0
    offer = json.loads(r["offer"] or "{}")
    if offer.get("kind") != "match":
        return 0
    m = min(int(amount * offer.get("pct", 1.0)), int(offer.get("cap", 0)))
    conn.execute("UPDATE dq_credit SET match_locked=match_locked+?, match_target=match_target+?, offer='{}' "
                 "WHERE user_id=?", (m, m * 10, user_id))
    return m


# ── the payout sweep ────────────────────────────────────────────────────────

def _priority(loan: Dict) -> int:
    if loan["status"] == "collections":
        return 0
    if loan["product"] in ("advance", "margin") and loan["due"]:
        return 1
    if loan["due"]:
        return 2
    return {"butter": 3, "pay4": 4, "monthly": 4, "marker": 5, "student": 6}.get(loan["product"], 7)


def _settle_refs(conn, user_id: str) -> None:
    """An advance is due when its parlay settles: from the payout if it won,
    or turned into Pay in 4 if it lost. A margin loan is due when its
    position closes."""
    for l in conn.execute("SELECT * FROM dq_loans WHERE user_id=? AND status='open' AND product IN ('advance','margin') "
                          "AND ref IS NOT NULL AND due=0", (user_id,)).fetchall():
        if l["product"] == "advance":
            b = conn.execute("SELECT status FROM dq_bets WHERE id=?", (l["ref"],)).fetchone()
            if b is None or b["status"] == "open":
                continue
            if b["status"] in ("won", "cashed"):
                conn.execute("UPDATE dq_loans SET due=balance WHERE id=?", (l["id"],))
            else:
                inst = int(math.ceil(l["balance"] / 4))
                conn.execute("UPDATE dq_loans SET product='pay4', term=4, installment=?, due=?, "
                             "note='Advance on a lost parlay, in 4 payments' WHERE id=?", (inst, inst, l["id"]))
        else:
            p = conn.execute("SELECT status FROM dq_positions WHERE id=?", (l["ref"],)).fetchone()
            if p is not None and p["status"] != "open":
                conn.execute("UPDATE dq_loans SET due=balance WHERE id=?", (l["id"],))


def sweep(user_id: str = "default") -> int:
    """Take new payouts toward what you owe. Returns bucks taken."""
    user_id = _uid(user_id)
    st = state(user_id)
    conn = _conn()
    try:
        _settle_refs(conn, user_id)
        rows = conn.execute("SELECT id, kind, amount FROM dq_ledger WHERE user_id=? AND id>? ORDER BY id",
                            (user_id, st["sweep_id"])).fetchall()
        last = max([st["sweep_id"]] + [r["id"] for r in rows])
        paid_in = sum(int(r["amount"]) for r in rows if r["kind"] in PAYOUT_KINDS and int(r["amount"]) > 0)
        taken = 0
        open_ = [dict(l) for l in conn.execute(
            "SELECT * FROM dq_loans WHERE user_id=? AND status IN ('open','collections')", (user_id,)).fetchall()]
        if paid_in and open_:
            mode = "all" if st["collections"] else st["autopay"]
            budget = paid_in if mode == "all" else paid_in // 2 if mode == "half" else paid_in
            for loan in sorted(open_, key=_priority):
                if budget <= 0:
                    break
                if mode == "due" and loan["status"] != "collections" and not loan["due"]:
                    continue
                if loan["product"] == "student" and st["tick"] < loan["defer_until"] and loan["status"] != "collections":
                    continue
                want = loan["balance"] if (mode != "due" or loan["status"] == "collections") else loan["due"]
                bal = int(conn.execute("SELECT balance FROM dq_accounts WHERE user_id=?", (user_id,)).fetchone()[0])
                got = _apply(conn, user_id, loan, min(want, budget, bal), "Paid from a payout")
                budget -= got
                taken += got
        last = int(conn.execute("SELECT COALESCE(MAX(id),0) FROM dq_ledger WHERE user_id=?", (user_id,)).fetchone()[0])
        _set(conn, user_id, sweep_id=last)
        _refresh_collections(conn, user_id)
        conn.commit()
    finally:
        conn.close()
    if taken:
        A.log("sweep", "", {"taken": taken}, user_id)
    return taken


# ── the weekly cycle ────────────────────────────────────────────────────────

POSTSEASON_WEEK = 900      # playoff rounds are 995 to 1000, bowls 1001 on


def cycles(session_id: str, weeks: List[int], user_id: str = "default") -> int:
    """Run one billing cycle for each finished regular season week not yet
    counted, and one for any postseason games newly finished."""
    user_id = _uid(user_id)
    state(user_id)
    conn = _conn()
    try:
        done = {r[0] for r in conn.execute("SELECT week FROM dq_cycles WHERE user_id=? AND session_id=?",
                                           (user_id, session_id)).fetchall()}
        new = [w for w in sorted(set(weeks)) if w not in done]
        for w in new:
            conn.execute("INSERT OR IGNORE INTO dq_cycles (user_id, session_id, week) VALUES (?,?,?)",
                         (user_id, session_id, w))
        conn.commit()
    finally:
        conn.close()
    # Postseason games carry a week number each (every bowl has its own), and
    # a sim can play many of them at once: they close one cycle together.
    n = len([w for w in new if w < POSTSEASON_WEEK]) + (1 if any(w >= POSTSEASON_WEEK for w in new) else 0)
    for _ in range(n):
        cycle(user_id)
    return n


def cycle(user_id: str = "default") -> Dict:
    """Close one week: take what's due (from the balance if payouts didn't
    cover it), charge interest, set next week's dues, and move loans that
    missed twice to collections."""
    user_id = _uid(user_id)
    sweep(user_id)
    st = state(user_id)
    sc = score(user_id)
    tick = st["tick"] + 1
    report = {"paid": 0, "missed": 0, "interest": 0, "to_collections": 0}
    conn = _conn()
    try:
        ontime, misses, sent = st["ontime"], st["misses"], st["sent_to_coll"]
        for l in [dict(r) for r in conn.execute(
                "SELECT * FROM dq_loans WHERE user_id=? AND status IN ('open','collections')", (user_id,)).fetchall()]:
            if l["due"] > 0:
                bal = int(conn.execute("SELECT balance FROM dq_accounts WHERE user_id=?", (user_id,)).fetchone()[0])
                report["paid"] += _apply(conn, user_id, l, min(l["due"], bal), "Autopay")
                if l["status"] == "paid":
                    continue
                if l["due"] > 0:
                    l["missed"] += 1
                    misses += 1
                    report["missed"] += 1
                    fee = int(round(l["balance"] * MARKER_PENALTY)) if l["product"] == "marker" else LATE_FEE
                    if l["product"] == "marker" and l["apr"] == 0:
                        l["apr"] = MARKER_APR
                    l["balance"] += fee
                    if l["missed"] >= 2 and l["status"] != "collections":
                        l["status"] = "collections"
                        sent += 1
                        report["to_collections"] += 1
                else:
                    ontime += 1
                    if l["status"] != "collections":
                        l["missed"] = 0
            # Interest: a twelfth of the APR each week.
            if l["apr"] and not (l["product"] == "marker" and l["missed"] == 0):
                i = int(round(l["balance"] * l["apr"] / 100 / 12))
                l["balance"] += i
                l["interest"] += i
                report["interest"] += i
            # Next week's due.
            if l["status"] == "collections":
                due = l["balance"]
            elif l["product"] == "butter":
                due = min(l["balance"], max(MIN_DUE, int(l["balance"] * MIN_DUE_PCT)))
                l["apr"] = sc["butter_apr"]
            elif l["product"] in ("pay4", "monthly"):
                due = min(l["balance"], l["installment"]) + (l["due"] if l["due"] > 0 else 0)
            elif l["product"] == "marker":
                due = l["balance"] if tick >= l["opened_tick"] + MARKER_WEEKS else 0
            elif l["product"] == "student":
                if tick >= l["defer_until"]:
                    if not l["installment"]:
                        l["installment"] = amortize(l["balance"], l["apr"], STUDENT_TERM)
                    due = min(l["balance"], l["installment"])
                else:
                    due = 0
            else:
                due = l["due"]
            conn.execute("UPDATE dq_loans SET balance=?, due=?, missed=?, interest=?, apr=?, status=?, "
                         "installment=? WHERE id=?", (l["balance"], due, l["missed"], l["interest"], l["apr"],
                                                       l["status"], l["installment"], l["id"]))
        _set(conn, user_id, tick=tick, ontime=ontime, misses=misses, sent_to_coll=sent)
        _refresh_collections(conn, user_id)
        conn.commit()
    finally:
        conn.close()
    _host_week(user_id)
    A.log("cycle", "", dict(report, tick=tick), user_id)
    return report


# ── the VIP host ────────────────────────────────────────────────────────────

def say(user_id: str, text: str, kind: str = "note", amount: int = 0) -> None:
    conn = _conn()
    try:
        conn.execute("INSERT INTO dq_host (user_id, ts, text, kind, amount) VALUES (?,?,?,?,?)",
                     (user_id, time.time(), text, kind, int(amount)))
        conn.commit()
    finally:
        conn.close()


def inbox(user_id: str = "default", unseen: bool = False, limit: int = 20) -> List[Dict]:
    user_id = _uid(user_id)
    conn = _conn()
    try:
        q = "SELECT * FROM dq_host WHERE user_id=?" + (" AND seen=0" if unseen else "") + " ORDER BY id DESC LIMIT ?"
        return [dict(r) for r in conn.execute(q, (user_id, int(limit))).fetchall()]
    finally:
        conn.close()


def mark_seen(user_id: str = "default") -> None:
    conn = _conn()
    try:
        conn.execute("UPDATE dq_host SET seen=1 WHERE user_id=?", (_uid(user_id),))
        conn.commit()
    finally:
        conn.close()


def _host_week(user_id: str) -> None:
    """With persuasion patterns on, the host reads the week: a losing week
    raises your limits and Butter and drops in bonus bets; a winning week
    quietly cuts your limits; running dry brings a deposit match offer."""
    if not hooks(user_id):
        return
    st = state(user_id)
    conn = _conn()
    try:
        rows = conn.execute("SELECT kind, amount FROM dq_ledger WHERE user_id=? AND id>?",
                            (user_id, st["cycle_id"])).fetchall()
        last = int(conn.execute("SELECT COALESCE(MAX(id),0) FROM dq_ledger WHERE user_id=?", (user_id,)).fetchone()[0])
        play = ("stake", "payout", "refund", "cashout", "trade", "sale", "market payout", "entry", "fantasy payout")
        net = sum(int(r["amount"]) for r in rows if r["kind"] in play)
        staked = -sum(int(r["amount"]) for r in rows if r["kind"] in ("stake", "trade", "entry"))
        hf, limit = float(st["host_factor"]), int(st["butter_limit"])
        mult = A.TIERS[A.status(user_id)["level"] - 1][2]
        bal = int(conn.execute("SELECT balance FROM dq_accounts WHERE user_id=?", (user_id,)).fetchone()[0])
        offer = st["offer"]
        msgs = []
        if net <= -100_000:
            hf = min(3.0, hf + 0.25)
            new_limit = min(BUTTER_BASE * BUTTER_MAX_X, int(limit * 1.5))
            gift = min(int(-net * 0.10), int(250_000 * mult))
            conn.execute("UPDATE dq_credit SET bonus=bonus+? WHERE user_id=?", (gift, user_id))
            lines = (f"Rough week. I put {A.bucks(gift)} in bonus bets in your account and raised your Butter limit to "
                     f"{A.bucks(new_limit)}. You're one of our best. Let's get it back.",
                     f"Variance, that's all that was. {A.bucks(gift)} in bonus bets is in your account, and your Butter "
                     f"limit is now {A.bucks(new_limit)} so you never miss a spot.",
                     f"I went to bat for you upstairs: Butter limit up to {A.bucks(new_limit)}, bet limits up too, and "
                     f"{A.bucks(gift)} in bonus bets on me. The comeback starts this week.",
                     f"Hey, the sharpest players have weeks like that. Here's {A.bucks(gift)} in bonus bets and a "
                     f"{A.bucks(new_limit)} Butter limit. Parlays are paying big this week.")
            msgs.append((lines[st["tick"] % len(lines)], "bonus", gift))
            limit = new_limit
        elif net >= 100_000:
            hf = max(0.5, round(hf - 0.2, 2))
        if bal < 25_000 and staked and not offer:
            offer = {"kind": "match", "pct": 1.0, "cap": int(250_000 * mult)}
            msgs.append((f"Looks like you're tapped out. Deposit today and I'll match it, up to "
                         f"{A.bucks(offer['cap'])}. Just play it through.", "match", offer["cap"]))
        _set(conn, user_id, host_factor=hf, butter_limit=limit, cycle_id=last, offer=offer)
        for text, kind, amt in msgs:
            conn.execute("INSERT INTO dq_host (user_id, ts, text, kind, amount) VALUES (?,?,?,?,?)",
                         (user_id, time.time(), text, kind, int(amt)))
        conn.commit()
    finally:
        conn.close()


def host_factor(user_id: str) -> float:
    """The host's thumb on your limits, with persuasion patterns on."""
    try:
        if not hooks(user_id):
            return 1.0
        conn = _conn()
        try:
            r = conn.execute("SELECT host_factor FROM dq_credit WHERE user_id=?", (user_id,)).fetchone()
            return float(r["host_factor"]) if r else 1.0
        finally:
            conn.close()
    except Exception:
        return 1.0


def near_miss(conn, user_id: str, stake: int, legs: List[Dict], bet_id: int) -> int:
    """Parlay insurance: with persuasion patterns on, a parlay of 4 or more
    legs that loses by exactly one leg refunds its stake as bonus bets, up to
    ₳25,000 times your status. Returns the refund."""
    results = [l.get("result") for l in legs]
    if len(legs) < 4 or results.count("lost") != 1 or any(r not in ("won", "lost") for r in results):
        return 0
    if not hooks(user_id):
        return 0
    mult = A.status(user_id)["mult"]
    refund = min(int(stake), int(25_000 * mult))
    conn.execute("UPDATE dq_credit SET bonus=bonus+? WHERE user_id=?", (refund, user_id))
    conn.execute("INSERT INTO dq_host (user_id, ts, text, kind, amount) VALUES (?,?,?,?,?)",
                 (user_id, time.time(), f"So close! One leg away. Parlay insurance put {A.bucks(refund)} in bonus bets "
                                        f"in your account. Run it back.", "near_miss", refund))
    return refund


# ── summary ─────────────────────────────────────────────────────────────────

def summary(user_id: str = "default") -> Dict:
    user_id = _uid(user_id)
    st = state(user_id)
    sc = score(user_id)
    open_ = loans(user_id)
    butter = next((l for l in open_ if l["product"] == "butter"), None)
    for l in open_:
        l["next_due"] = l["due"]
        l["deferred"] = l["product"] == "student" and st["tick"] < l["defer_until"]
        l["weeks_left"] = max(0, l["defer_until"] - st["tick"]) if l["deferred"] else 0
    return {
        "state": st, "score": sc, "loans": open_, "debt": sum(l["balance"] for l in open_),
        "due": sum(l["due"] for l in open_), "interest": sum(l["interest"] for l in loans(user_id, None)),
        "butter": butter, "butter_avail": butter_available(user_id),
        "butter_used": butter["balance"] if butter else 0, "paid_off": loans(user_id, "paid")[:10],
        "inbox": inbox(user_id), "unseen": len(inbox(user_id, unseen=True)),
    }
