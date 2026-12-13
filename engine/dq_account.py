"""The DraftyQueenz account: one betting wallet that outlives every save.

A player who speed runs single seasons, plays a dynasty, or does both, bets
from the same account. The account, its ledger and every bet live in their
own tables in the main database, not in any session, so a deleted season or
a new dynasty never touches the balance or the record.

The wallet is in bucks (₳) and is separate from the game: no bet, win or
deposit reaches a program's NIL budget, coaching pool or boosters, and
nothing in the game reaches the wallet.

Money only moves through the ledger. Every row says what happened (the
opening grant, a deposit, a stake, a payout, a refund), by how much, and
the balance after, so the lifetime record can always be rebuilt from it.
Deposits are free (the money is play money) but they are counted, so the
account page can show profit net of what was put in, the number a real app
does not put on its front page.
"""
from __future__ import annotations

import json
import time
from typing import Dict, List, Optional

from engine import db as vdb

#: The account's opening balance.
OPENING_GRANT = 250_000
#: One press of the deposit button.
DEPOSIT_STEP = 100_000
#: Most a single deposit can be.
MAX_DEPOSIT = 5_000_000

#: Status tiers, earned by lifetime winnings (the profit on every winning
#: bet, which losses never take back, like the points real apps count).
#: Each tier multiplies the book's limits.
TIERS = (("Walk-on", 0, 1.0), ("Scholarship", 1_000_000, 1.5), ("Starter", 5_000_000, 2.0),
         ("All Conference", 25_000_000, 3.0), ("All American", 100_000_000, 5.0),
         ("Hall of Fame", 500_000_000, 10.0))

_ready = None


def init_tables() -> None:
    global _ready
    conn = vdb._connect()
    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS dq_accounts (
                user_id     TEXT PRIMARY KEY,
                name        TEXT NOT NULL DEFAULT 'You',
                balance     INTEGER NOT NULL,
                created_at  REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS dq_ledger (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     TEXT NOT NULL,
                ts          REAL NOT NULL,
                kind        TEXT NOT NULL,
                amount      INTEGER NOT NULL,
                balance     INTEGER NOT NULL,
                bet_id      INTEGER,
                note        TEXT NOT NULL DEFAULT ''
            );
            CREATE INDEX IF NOT EXISTS idx_dq_ledger_user ON dq_ledger(user_id, id);
            CREATE TABLE IF NOT EXISTS dq_bets (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     TEXT NOT NULL,
                placed_at   REAL NOT NULL,
                session_id  TEXT NOT NULL,
                league      TEXT NOT NULL DEFAULT '',
                season      TEXT NOT NULL DEFAULT '',
                week        INTEGER NOT NULL DEFAULT 0,
                kind        TEXT NOT NULL,
                stake       INTEGER NOT NULL,
                odds        REAL NOT NULL,
                to_win      INTEGER NOT NULL,
                status      TEXT NOT NULL DEFAULT 'open',
                payout      INTEGER NOT NULL DEFAULT 0,
                settled_at  REAL,
                legs        TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_dq_bets_open ON dq_bets(user_id, status);
            CREATE INDEX IF NOT EXISTS idx_dq_bets_session ON dq_bets(session_id, status);
            CREATE TABLE IF NOT EXISTS dq_positions (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     TEXT NOT NULL,
                opened_at   REAL NOT NULL,
                session_id  TEXT NOT NULL,
                season      TEXT NOT NULL DEFAULT '',
                contract    TEXT NOT NULL,
                question    TEXT NOT NULL DEFAULT '',
                side        TEXT NOT NULL,
                shares      INTEGER NOT NULL,
                cost        INTEGER NOT NULL,
                status      TEXT NOT NULL DEFAULT 'open',
                payout      INTEGER NOT NULL DEFAULT 0,
                closed_at   REAL
            );
            CREATE TABLE IF NOT EXISTS dq_entries (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     TEXT NOT NULL,
                entered_at  REAL NOT NULL,
                session_id  TEXT NOT NULL,
                season      TEXT NOT NULL DEFAULT '',
                week        INTEGER NOT NULL,
                contest     TEXT NOT NULL,
                fee         INTEGER NOT NULL,
                lineup      TEXT NOT NULL,
                status      TEXT NOT NULL DEFAULT 'open',
                points      REAL NOT NULL DEFAULT 0,
                place       INTEGER NOT NULL DEFAULT 0,
                field       INTEGER NOT NULL DEFAULT 0,
                payout      INTEGER NOT NULL DEFAULT 0,
                settled_at  REAL
            );
            CREATE TABLE IF NOT EXISTS dq_settings (
                user_id     TEXT NOT NULL,
                key         TEXT NOT NULL,
                value       TEXT NOT NULL,
                PRIMARY KEY (user_id, key)
            );
            CREATE TABLE IF NOT EXISTS dq_events (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     TEXT NOT NULL,
                ts          REAL NOT NULL,
                event       TEXT NOT NULL,
                session_id  TEXT NOT NULL DEFAULT '',
                hooks       INTEGER NOT NULL DEFAULT 0,
                data        TEXT NOT NULL DEFAULT '{}'
            );
            CREATE TABLE IF NOT EXISTS dq_fx (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                ts          REAL NOT NULL,
                session_id  TEXT NOT NULL DEFAULT '',
                week        INTEGER NOT NULL DEFAULT 0,
                kind        TEXT NOT NULL DEFAULT 'week',
                bourse      REAL NOT NULL,
                peg         REAL NOT NULL,
                usd         REAL NOT NULL
            );
            CREATE UNIQUE INDEX IF NOT EXISTS idx_dq_fx_week ON dq_fx(session_id, week, kind)
                WHERE kind='week';
            CREATE TABLE IF NOT EXISTS dq_usd (
                day         TEXT PRIMARY KEY,
                usd         REAL NOT NULL,
                source      TEXT NOT NULL,
                as_of       TEXT NOT NULL DEFAULT '',
                fetched_at  REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS dq_toast (
                user_id     TEXT PRIMARY KEY,
                units       INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS dq_toast_ledger (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     TEXT NOT NULL,
                ts          REAL NOT NULL,
                kind        TEXT NOT NULL,
                units       INTEGER NOT NULL,
                chips       INTEGER NOT NULL DEFAULT 0,
                balance     INTEGER NOT NULL,
                fx_id       INTEGER,
                note        TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS dq_jelly (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     TEXT NOT NULL,
                opened_at   REAL NOT NULL,
                chips       INTEGER NOT NULL,
                units       INTEGER NOT NULL,
                paid        INTEGER NOT NULL DEFAULT 1,
                late        INTEGER NOT NULL DEFAULT 0,
                last_fx     INTEGER,
                status      TEXT NOT NULL DEFAULT 'open'
            );
            CREATE TABLE IF NOT EXISTS dq_personas (
                user_id     TEXT PRIMARY KEY,
                name        TEXT NOT NULL,
                strategy    TEXT NOT NULL DEFAULT 'manual',
                created_at  REAL NOT NULL
            );
        """)
        cols = {r[1] for r in conn.execute("PRAGMA table_info(dq_ledger)").fetchall()}
        if "fx_id" not in cols:
            conn.execute("ALTER TABLE dq_ledger ADD COLUMN fx_id INTEGER")
        cols = {r[1] for r in conn.execute("PRAGMA table_info(dq_bets)").fetchall()}
        if "funding" not in cols:
            conn.execute("ALTER TABLE dq_bets ADD COLUMN funding TEXT NOT NULL DEFAULT 'cash'")
        # Personas: the account that was "default" becomes "you", and
        # "default" now means whichever persona is active.
        for t in ("dq_accounts", "dq_ledger", "dq_bets", "dq_positions", "dq_entries", "dq_settings", "dq_events",
                  "dq_toast", "dq_toast_ledger", "dq_jelly"):
            conn.execute(f"UPDATE {t} SET user_id='you' WHERE user_id='default'")
        conn.commit()
    finally:
        conn.close()
    _ready = str(vdb.get_db_path())


def _conn():
    global _active
    if _ready != str(vdb.get_db_path()):
        init_tables()
        _active = None
        from engine import dq_credit
        dq_credit._conn().close()
    return vdb._connect()


# ── personas ─────────────────────────────────────────────────────────────────

YOU = "you"
_active = None


def resolve(user_id: str) -> str:
    """"default" means the active persona; every other id is itself."""
    if user_id != "default":
        return user_id
    return active()


def active() -> str:
    global _active
    if _active is None or _active[0] != str(vdb.get_db_path()):
        conn = _conn()
        try:
            r = conn.execute("SELECT value FROM dq_settings WHERE user_id='__site__' AND key='persona'").fetchone()
        finally:
            conn.close()
        _active = (str(vdb.get_db_path()), r["value"] if r else YOU)
    return _active[1]


def switch(persona: str) -> None:
    global _active
    if persona != YOU and persona not in {p["user_id"] for p in personas()}:
        raise ValueError("There's no persona with that name. Choose one from the list.")
    conn = _conn()
    try:
        conn.execute("INSERT INTO dq_settings (user_id, key, value) VALUES ('__site__','persona',?) "
                     "ON CONFLICT(user_id, key) DO UPDATE SET value=excluded.value", (persona,))
        conn.commit()
    finally:
        conn.close()
    _active = None


def personas() -> List[Dict]:
    conn = _conn()
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM dq_personas ORDER BY created_at").fetchall()]
    finally:
        conn.close()


def everyone() -> List[str]:
    """Every account id: you, then each persona."""
    return [YOU] + [p["user_id"] for p in personas()]


def add_persona(name: str, strategy: str = "manual") -> str:
    import re
    name = " ".join(str(name).split())[:40]
    if not name:
        raise ValueError("Give the persona a name.")
    slug = "p_" + re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    if slug == "p_" or slug in everyone():
        raise ValueError("That name is taken. Choose another.")
    conn = _conn()
    try:
        conn.execute("INSERT INTO dq_personas (user_id, name, strategy, created_at) VALUES (?,?,?,?)",
                     (slug, name, strategy, time.time()))
        conn.commit()
    finally:
        conn.close()
    account(slug)
    conn = _conn()
    try:
        conn.execute("UPDATE dq_accounts SET name=? WHERE user_id=?", (name, slug))
        conn.commit()
    finally:
        conn.close()
    return slug


def persona_name(user_id: str) -> str:
    user_id = resolve(user_id)
    if user_id == YOU:
        return "You"
    return next((p["name"] for p in personas() if p["user_id"] == user_id), user_id)


def bucks(n: int) -> str:
    """An amount in words for a sentence: round amounts of a million or more
    read as a numeral and a word (₳2.5 million), the rest in full."""
    n = int(n)
    if n >= 1_000_000 and n % 100_000 == 0:
        return f"₳{n / 1_000_000:g} million"
    return f"₳{n:,}"


def _post(conn, user_id: str, kind: str, amount: int, bet_id: Optional[int] = None,
          note: str = "", profit: Optional[int] = None) -> int:
    """Move bucks and write the ledger line. Every line keeps the id of the
    exchange rates in force (dq_fx), so its dollar value can be rebuilt.
    `profit` marks winnings that auto sweep may move to the Toast Wallet."""
    row = conn.execute("SELECT balance FROM dq_accounts WHERE user_id=?", (user_id,)).fetchone()
    balance = int(row["balance"]) + int(amount)
    if balance < 0 and kind in ("stake", "trade", "entry"):
        from engine import dq_credit
        if dq_credit.cover(conn, user_id, -balance):
            row = conn.execute("SELECT balance FROM dq_accounts WHERE user_id=?", (user_id,)).fetchone()
            balance = int(row["balance"]) + int(amount)
    if balance < 0:
        raise ValueError("Your balance is too low for this. Lower the amount, or deposit more at the top of the page.")
    conn.execute("UPDATE dq_accounts SET balance=? WHERE user_id=?", (balance, user_id))
    fx = conn.execute("SELECT MAX(id) FROM dq_fx").fetchone()[0]
    conn.execute("INSERT INTO dq_ledger (user_id, ts, kind, amount, balance, bet_id, note, fx_id) "
                 "VALUES (?,?,?,?,?,?,?,?)", (user_id, time.time(), kind, int(amount), balance,
                                             bet_id, note, fx))
    if profit and profit > 0:
        row = conn.execute("SELECT value FROM dq_settings WHERE user_id=? AND key='sweep'",
                           (user_id,)).fetchone()
        if (row["value"] if row else SETTINGS["sweep"]) == "1":
            from engine import toast
            balance = toast.sweep_in(conn, user_id, int(profit), note)
    return balance


def account(user_id: str = "default") -> Dict:
    """The account, opened with the grant the first time it is asked for."""
    conn = _conn()
    try:
        row = conn.execute("SELECT * FROM dq_accounts WHERE user_id=?", (user_id,)).fetchone()
        if row is None:
            # Read today's dollar rate first, so the opening grant is valued
            # at it rather than at the launch rate.
            from engine import toast
            try:
                toast.daily()
            except Exception:
                pass
            conn.execute("INSERT INTO dq_accounts (user_id, balance, created_at) VALUES (?,?,?)",
                         (user_id, 0, time.time()))
            _post(conn, user_id, "grant", OPENING_GRANT, note="Opening balance")
            conn.commit()
            row = conn.execute("SELECT * FROM dq_accounts WHERE user_id=?", (user_id,)).fetchone()
        return dict(row)
    finally:
        conn.close()


def balance(user_id: str = "default") -> int:
    return int(account(user_id)["balance"])


def deposit(amount: int = DEPOSIT_STEP, user_id: str = "default") -> int:
    amount = int(amount)
    if amount <= 0 or amount > MAX_DEPOSIT:
        raise ValueError(f"Enter a deposit between ₳1 and {bucks(MAX_DEPOSIT)}.")
    account(user_id)
    from engine import dq_credit
    dq_credit.state(user_id)
    conn = _conn()
    try:
        bal = _post(conn, user_id, "deposit", amount, note="Deposit")
        from engine import dq_credit
        dq_credit.on_deposit(conn, user_id, amount)
        conn.commit()
        return bal
    finally:
        conn.close()


def place(legs: List[Dict], stake: int, odds: float, *, session_id: str, league: str,
          season: str, week: int, user_id: str = "default", bonus: bool = False) -> int:
    """Take a stake and book the bet. `odds` is decimal (stake times odds is
    the total return). Returns the bet id."""
    stake = int(stake)
    if stake <= 0:
        raise ValueError("Enter a stake of ₳1 or more.")
    if not legs:
        raise ValueError("Your slip is empty. Select a price to add it.")
    account(user_id)
    from engine import dq_credit
    dq_credit.state(user_id)
    # A bonus bet keeps only its winnings: the stake is not returned.
    to_win = int(round(stake * odds)) - stake
    conn = _conn()
    try:
        cur = conn.execute(
            "INSERT INTO dq_bets (user_id, placed_at, session_id, league, season, week, kind, "
            "stake, odds, to_win, legs, funding) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (user_id, time.time(), session_id, league, season, int(week),
             "parlay" if len(legs) > 1 else "single", stake, round(odds, 4), to_win,
             json.dumps(legs), "bonus" if bonus else "cash"))
        bet_id = cur.lastrowid
        if bonus:
            dq_credit.use_bonus(conn, user_id, stake)
        else:
            _post(conn, user_id, "stake", -stake, bet_id, note=_describe(legs))
            dq_credit.played_through(conn, user_id, stake)
        conn.commit()
        return bet_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _describe(legs: List[Dict]) -> str:
    if len(legs) == 1:
        return legs[0].get("label", "")
    return f"{len(legs)} leg parlay"


def open_bets(session_id: Optional[str] = None, user_id: str = "default") -> List[Dict]:
    conn = _conn()
    try:
        if session_id:
            rows = conn.execute("SELECT * FROM dq_bets WHERE user_id=? AND status='open' AND "
                                "session_id=? ORDER BY id", (user_id, session_id)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM dq_bets WHERE user_id=? AND status='open' "
                                "ORDER BY id", (user_id,)).fetchall()
        return [_row(r) for r in rows]
    finally:
        conn.close()


def bets(user_id: str = "default", status: Optional[str] = None, limit: int = 200,
         session_id: Optional[str] = None) -> List[Dict]:
    q = "SELECT * FROM dq_bets WHERE user_id=?"
    args: list = [user_id]
    if status == "settled":
        q += " AND status!='open'"
    elif status:
        q += " AND status=?"
        args.append(status)
    if session_id:
        q += " AND session_id=?"
        args.append(session_id)
    q += " ORDER BY id DESC LIMIT ?"
    args.append(int(limit))
    conn = _conn()
    try:
        return [_row(r) for r in conn.execute(q, args).fetchall()]
    finally:
        conn.close()


def _row(r) -> Dict:
    d = dict(r)
    d["legs"] = json.loads(d["legs"])
    return d


def settle(bet_id: int, legs: List[Dict], user_id: str = "default") -> Dict:
    """Close a bet whose legs all have results. A lost leg loses the bet; a
    void or pushed leg drops out of a parlay (its odds become 1)."""
    conn = _conn()
    try:
        row = conn.execute("SELECT * FROM dq_bets WHERE id=? AND user_id=?",
                           (bet_id, user_id)).fetchone()
        if row is None or row["status"] != "open":
            return {}
        stake = int(row["stake"])
        results = [leg.get("result") for leg in legs]
        if "lost" in results:
            status, payout = "lost", 0
        elif all(r in ("push", "void") for r in results):
            status, payout = ("void" if "void" in results else "push"), stake
        else:
            status, payout = "won", int(round(stake * paid_odds(legs)))
        bonus = row["funding"] == "bonus"
        if bonus and status == "won":
            payout -= stake
        conn.execute("UPDATE dq_bets SET status=?, payout=?, settled_at=?, legs=? WHERE id=?",
                     (status, payout, time.time(), json.dumps(legs), bet_id))
        from engine import dq_credit
        if bonus and status in ("push", "void"):
            dq_credit.return_bonus(conn, user_id, stake)
        elif payout:
            _post(conn, user_id, "payout" if status == "won" else "refund", payout, bet_id,
                  note=_describe(legs), profit=payout - stake)
        if status == "lost" and row["kind"] == "parlay":
            dq_credit.near_miss(conn, user_id, stake, legs, bet_id)
        conn.commit()
        return {"id": bet_id, "status": status, "payout": payout, "stake": stake}
    finally:
        conn.close()


def paid_odds(legs: List[Dict]) -> float:
    """What a winning slip pays per buck staked. Pushed and void legs drop
    out. Legs of one same game parlay keep their group's same game price
    (its ratio to the product of their own prices) while two or more of
    them still stand; one left alone pays its own price."""
    odds = 1.0
    groups: Dict[str, List[Dict]] = {}
    for leg in legs:
        if leg.get("result") != "won":
            continue
        if leg.get("sgp"):
            groups.setdefault(leg["sgp"], []).append(leg)
        else:
            odds *= float(leg["odds"])
    for gl in groups.values():
        part = 1.0
        for leg in gl:
            part *= float(leg["odds"])
        if len(gl) >= 2:
            part = max(1.0, part * float(gl[0].get("sgp_ratio", 1.0)))
        odds *= part
    return odds


def cash_out(bet_id: int, amount: int, user_id: str = "default") -> Dict:
    """Close an open bet early for `amount`."""
    conn = _conn()
    try:
        row = conn.execute("SELECT * FROM dq_bets WHERE id=? AND user_id=?", (bet_id, user_id)).fetchone()
        if row is None or row["status"] != "open":
            raise ValueError("This bet is already settled.")
        if row["funding"] == "bonus":
            raise ValueError("Bonus bets can't be cashed out. This one settles after its games.")
        conn.execute("UPDATE dq_bets SET status='cashed', payout=?, settled_at=? WHERE id=?",
                     (int(amount), time.time(), bet_id))
        _post(conn, user_id, "cashout", int(amount), bet_id, note="Cash out",
              profit=int(amount) - int(row["stake"]))
        conn.commit()
        return {"id": bet_id, "status": "cashed", "payout": int(amount), "stake": int(row["stake"])}
    finally:
        conn.close()


def lifetime(user_id: str = "default") -> Dict:
    """The account's whole record, every season and dynasty together."""
    acct = account(user_id)
    conn = _conn()
    try:
        led = conn.execute("SELECT kind, SUM(amount) AS s, COUNT(*) AS n FROM dq_ledger "
                           "WHERE user_id=? GROUP BY kind", (user_id,)).fetchall()
        sums = {r["kind"]: int(r["s"] or 0) for r in led}
        b = conn.execute("SELECT status, COUNT(*) AS n, SUM(stake) AS st, SUM(payout) AS po "
                         "FROM dq_bets WHERE user_id=? GROUP BY status", (user_id,)).fetchall()
        by = {r["status"]: dict(r) for r in b}
        seasons = conn.execute(
            "SELECT session_id, league, season, COUNT(*) AS n, SUM(stake) AS st, "
            "SUM(CASE WHEN status!='open' THEN payout ELSE 0 END) AS po, "
            "SUM(CASE WHEN status!='open' THEN stake ELSE 0 END) AS settled_st, "
            "MIN(placed_at) AS first FROM dq_bets WHERE user_id=? "
            "GROUP BY session_id, league, season ORDER BY first DESC", (user_id,)).fetchall()
        # Bucks still in play outside the book: open market positions at cost and
        # open fantasy entry fees. Net counts them, as it counts open stakes.
        in_play = int(conn.execute("SELECT COALESCE(SUM(cost),0) FROM dq_positions WHERE user_id=? AND status='open'",
                                   (user_id,)).fetchone()[0] or 0)
        in_play += int(conn.execute("SELECT COALESCE(SUM(fee),0) FROM dq_entries WHERE user_id=? AND status='open'",
                                    (user_id,)).fetchone()[0] or 0)
        curve = conn.execute("SELECT id, ts, kind, amount, balance FROM dq_ledger "
                             "WHERE user_id=? ORDER BY id", (user_id,)).fetchall()
        # Bucks moved to the Toast Wallet are still the player's (at the fixed
        # ₳1,350 per ₶), less any JellyCash parts still owed.
        from engine import toast
        tw = conn.execute("SELECT units FROM dq_toast WHERE user_id=?", (user_id,)).fetchone()
        in_toast = (int(tw["units"]) if tw else 0) - toast.owed_units(user_id, conn)
    finally:
        conn.close()
    settled = [s for s in ("won", "lost", "push", "void", "cashed") if s in by]
    staked = sum(int(by[s]["st"] or 0) for s in settled)
    returned = sum(int(by[s]["po"] or 0) for s in settled)
    won = int(by.get("won", {}).get("n", 0) or 0)
    lost = int(by.get("lost", {}).get("n", 0) or 0)
    put_in = sums.get("grant", 0) + sums.get("deposit", 0)
    from engine import dq_credit
    owed = dq_credit.debt(user_id)
    return {
        "name": acct["name"],
        "balance": int(acct["balance"]),
        "since": acct["created_at"],
        "opening": sums.get("grant", 0),
        "deposits": sums.get("deposit", 0),
        "put_in": put_in,
        # Money still riding on open bets counts as the account's until settled.
        # What you owe counts against you.
        "net": int(acct["balance"]) + int(by.get("open", {}).get("st", 0) or 0) + in_play + in_toast - put_in - owed,
        "owed": owed,
        "borrowed": sums.get("borrow", 0),
        "repaid": -sums.get("repay", 0),
        "in_play": in_play,
        "in_toast": in_toast,
        "bets": sum(int(by[s]["n"]) for s in by),
        "open": int(by.get("open", {}).get("n", 0) or 0),
        "open_stake": int(by.get("open", {}).get("st", 0) or 0),
        "won": won,
        "lost": lost,
        "win_rate": round(100 * won / (won + lost), 1) if won + lost else 0.0,
        "staked": staked,
        "returned": returned,
        "profit": returned - staked,
        "roi": round(100 * (returned - staked) / staked, 1) if staked else 0.0,
        "seasons": [{"session_id": s["session_id"], "league": s["league"], "season": s["season"],
                     "bets": int(s["n"]), "staked": int(s["st"] or 0),
                     "profit": int(s["po"] or 0) - int(s["settled_st"] or 0)} for s in seasons],
        "curve": [{"id": c["id"], "ts": c["ts"], "kind": c["kind"], "amount": int(c["amount"]),
                   "balance": int(c["balance"])} for c in curve],
    }


# ── settings and the research log ────────────────────────────────────────────

#: Settings and their defaults. "hooks" turns on the persuasion patterns real
#: books use (a winner banner, quick stake buttons, a filled in stake);
#: "log" keeps the research event log; "look" is the app's theme; "sweep"
#: moves the profit on every win to the Toast Wallet (off by default).
#: "usd" shows a dollar value beside bucks across Biscuit (off by default).
SETTINGS = {"hooks": "1", "log": "1", "odds": "trade", "look": "light", "sweep": "0", "usd": "0"}
#: How prices read: "trade" (return multiplier and implied chance) or "us"
#: (American odds, -110 and +150).
ODDS_FORMATS = ("trade", "us")
#: How the app looks: light (the default) or dark.
LOOKS = ("light", "dark")


def setting(key: str, user_id: str = "default") -> str:
    conn = _conn()
    try:
        row = conn.execute("SELECT value FROM dq_settings WHERE user_id=? AND key=?",
                           (user_id, key)).fetchone()
        return row["value"] if row else SETTINGS.get(key, "")
    finally:
        conn.close()


def set_setting(key: str, value: str, user_id: str = "default") -> None:
    if key not in SETTINGS:
        raise ValueError("Unknown setting")
    conn = _conn()
    try:
        conn.execute("INSERT INTO dq_settings (user_id, key, value) VALUES (?,?,?) "
                     "ON CONFLICT(user_id, key) DO UPDATE SET value=excluded.value",
                     (user_id, key, str(value)))
        conn.commit()
    finally:
        conn.close()
    log("setting", data={"key": key, "value": str(value)}, user_id=user_id, force=True)


def log(event: str, session_id: str = "", data: Optional[Dict] = None,
        user_id: str = "default", force: bool = False) -> None:
    """Note one thing the player did, for studying how the book is used.
    Kept only on this machine; no names or outside identity."""
    if not force and setting("log", user_id) != "1":
        return
    hooks = 1 if setting("hooks", user_id) == "1" else 0
    data = {**(data or {}), "odds": setting("odds", user_id)}
    conn = _conn()
    try:
        conn.execute("INSERT INTO dq_events (user_id, ts, event, session_id, hooks, data) "
                     "VALUES (?,?,?,?,?,?)", (user_id, time.time(), event, session_id or "",
                                              hooks, json.dumps(data or {})))
        conn.commit()
    finally:
        conn.close()


def events(user_id: str = "default", limit: int = 100_000) -> List[Dict]:
    conn = _conn()
    try:
        rows = conn.execute("SELECT * FROM dq_events WHERE user_id=? ORDER BY id LIMIT ?",
                            (user_id, int(limit))).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def clear_events(user_id: str = "default") -> int:
    conn = _conn()
    try:
        n = conn.execute("DELETE FROM dq_events WHERE user_id=?", (user_id,)).rowcount
        conn.commit()
        return n
    finally:
        conn.close()


def winnings(user_id: str = "default") -> int:
    """Lifetime winnings: the profit on every bet, market position and
    fantasy entry that made money. Losses never take it back."""
    conn = _conn()
    try:
        a = conn.execute("SELECT SUM(payout - stake) AS w FROM dq_bets WHERE user_id=? "
                         "AND status IN ('won', 'cashed') AND payout > stake", (user_id,)).fetchone()
        b = conn.execute("SELECT SUM(payout - cost) AS w FROM dq_positions WHERE user_id=? "
                         "AND status != 'open' AND payout > cost", (user_id,)).fetchone()
        c = conn.execute("SELECT SUM(payout - fee) AS w FROM dq_entries WHERE user_id=? "
                         "AND status = 'settled' AND payout > fee", (user_id,)).fetchone()
        return int(a["w"] or 0) + int(b["w"] or 0) + int(c["w"] or 0)
    finally:
        conn.close()


def ledger(user_id: str = "default", limit: int = 200, offset: int = 0) -> List[Dict]:
    """Every change to the balance, newest first, with the balance after it."""
    conn = _conn()
    try:
        return [dict(r) for r in conn.execute(
            "SELECT id, ts, kind, amount, balance, bet_id, note FROM dq_ledger WHERE user_id=? "
            "ORDER BY id DESC LIMIT ? OFFSET ?", (user_id, int(limit), int(offset))).fetchall()]
    finally:
        conn.close()


def ledger_count(user_id: str = "default") -> int:
    conn = _conn()
    try:
        return int(conn.execute("SELECT COUNT(*) FROM dq_ledger WHERE user_id=?", (user_id,)).fetchone()[0])
    finally:
        conn.close()


# ── market positions ─────────────────────────────────────────────────────────

def buy_position(session_id: str, season: str, contract: str, question: str, side: str,
                 shares: int, cost: int, user_id: str = "default") -> int:
    account(user_id)
    conn = _conn()
    try:
        cur = conn.execute("INSERT INTO dq_positions (user_id, opened_at, session_id, season, contract, "
                           "question, side, shares, cost) VALUES (?,?,?,?,?,?,?,?,?)",
                           (user_id, time.time(), session_id, season, contract, question, side,
                            int(shares), int(cost)))
        pid = cur.lastrowid
        _post(conn, user_id, "trade", -int(cost), None, note=f"{side.capitalize()}: {question}")
        conn.commit()
        return pid
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def position(position_id: int, user_id: str = "default") -> Optional[Dict]:
    conn = _conn()
    try:
        r = conn.execute("SELECT * FROM dq_positions WHERE id=? AND user_id=?",
                         (int(position_id), user_id)).fetchone()
        return dict(r) if r else None
    finally:
        conn.close()


def positions(session_id: Optional[str] = None, user_id: str = "default", status: Optional[str] = None,
              limit: int = 500) -> List[Dict]:
    q, args = "SELECT * FROM dq_positions WHERE user_id=?", [user_id]
    if session_id:
        q += " AND session_id=?"
        args.append(session_id)
    if status == "open":
        q += " AND status='open'"
    elif status == "closed":
        q += " AND status!='open'"
    q += " ORDER BY id DESC LIMIT ?"
    args.append(int(limit))
    conn = _conn()
    try:
        return [dict(r) for r in conn.execute(q, args).fetchall()]
    finally:
        conn.close()


def close_position(position_id: int, proceeds: int, user_id: str = "default") -> None:
    conn = _conn()
    try:
        r = conn.execute("SELECT * FROM dq_positions WHERE id=? AND user_id=?", (position_id, user_id)).fetchone()
        if r is None or r["status"] != "open":
            raise ValueError("This position is already sold or settled.")
        conn.execute("UPDATE dq_positions SET status='sold', payout=?, closed_at=? WHERE id=?",
                     (int(proceeds), time.time(), position_id))
        _post(conn, user_id, "sale", int(proceeds), None, note=f"Sold: {r['question']}",
              profit=int(proceeds) - int(r["cost"]))
        conn.commit()
    finally:
        conn.close()


def settle_positions(session_id: str, contract: str, answer: str, share: int,
                     user_id: str = "default") -> List[Dict]:
    conn = _conn()
    out = []
    try:
        # "*" settles every persona's positions on the contract.
        if user_id == "*":
            rows = conn.execute("SELECT * FROM dq_positions WHERE session_id=? AND contract=? AND status='open'",
                                (session_id, contract)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM dq_positions WHERE user_id=? AND session_id=? AND contract=? "
                                "AND status='open'", (user_id, session_id, contract)).fetchall()
        for r in rows:
            user_id_r = r["user_id"]
            won = r["side"] == answer
            payout = int(r["shares"]) * share if won else 0
            conn.execute("UPDATE dq_positions SET status=?, payout=?, closed_at=? WHERE id=?",
                         ("won" if won else "lost", payout, time.time(), r["id"]))
            if payout:
                _post(conn, user_id_r, "market payout", payout, None, note=f"Resolved: {r['question']}",
                      profit=payout - int(r["cost"]))
            out.append({"id": r["id"], "won": won, "payout": payout, "cost": int(r["cost"])})
        conn.commit()
        return out
    finally:
        conn.close()


#: Contest names for ledger notes (dq_fantasy.CONTESTS holds the rest).
CONTEST_NAMES = {"main": "Main Slate", "high": "High Roller", "whale": "Whale Bowl", "boss": "Boss Battle"}
#: Biscuit's other games keep their entries in the same table (dq_games).
GAME_NAMES = {"pickem": "Pick 'em", "survivor": "Survivor", "bracket": "Bracket", "bestball": "Best ball"}


def _entry_label(contest: str) -> str:
    if contest in GAME_NAMES:
        return GAME_NAMES[contest]
    return f"Fantasy {CONTEST_NAMES.get(contest, contest)}"

# ── fantasy entries ──────────────────────────────────────────────────────────

def enter_contest(session_id: str, season: str, week: int, contest: str, fee: int, lineup: List[Dict],
                  user_id: str = "default", unique: bool = True) -> int:
    account(user_id)
    conn = _conn()
    try:
        if unique and conn.execute("SELECT 1 FROM dq_entries WHERE user_id=? AND session_id=? AND season=? AND week=? "
                        "AND contest=?", (user_id, session_id, season, int(week), contest)).fetchone():
            raise ValueError("You've already entered this contest this week. Each contest takes one lineup.")
        cur = conn.execute("INSERT INTO dq_entries (user_id, entered_at, session_id, season, week, contest, "
                           "fee, lineup) VALUES (?,?,?,?,?,?,?,?)",
                           (user_id, time.time(), session_id, season, int(week), contest, int(fee),
                            json.dumps(lineup)))
        eid = cur.lastrowid
        _post(conn, user_id, "entry", -int(fee), None,
              note=f"{_entry_label(contest)} entry, week {week}" if week < 900 else f"{_entry_label(contest)} entry")
        conn.commit()
        return eid
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def entries(session_id: Optional[str] = None, user_id: str = "default", week: Optional[int] = None,
            status: Optional[str] = None, limit: int = 200) -> List[Dict]:
    q, args = "SELECT * FROM dq_entries WHERE user_id=?", [user_id]
    if session_id:
        q += " AND session_id=?"
        args.append(session_id)
    if week is not None:
        q += " AND week=?"
        args.append(int(week))
    if status:
        q += " AND status=?"
        args.append(status)
    q += " ORDER BY id DESC LIMIT ?"
    args.append(int(limit))
    conn = _conn()
    try:
        out = []
        for r in conn.execute(q, args).fetchall():
            d = dict(r)
            d["lineup"] = json.loads(d["lineup"])
            out.append(d)
        return out
    finally:
        conn.close()


def settle_entry(entry_id: int, points: float, place: int, field: int, payout: int, lineup: List[Dict],
                 user_id: str = "default") -> None:
    conn = _conn()
    try:
        # An entry id names one entry, whoever holds it: a pool can settle while
        # another persona is active.
        r = conn.execute("SELECT status, contest, week, fee, user_id FROM dq_entries WHERE id=?",
                         (entry_id,)).fetchone()
        if r is None or r["status"] != "open":
            return
        user_id = r["user_id"]
        conn.execute("UPDATE dq_entries SET status='settled', points=?, place=?, field=?, payout=?, "
                     "settled_at=?, lineup=? WHERE id=?",
                     (float(points), int(place), int(field), int(payout), time.time(), json.dumps(lineup),
                      entry_id))
        if payout:
            if r["contest"] == "pickem":
                note = f"Pick 'em, week {r['week']}: {int(points)} of {field} picks won"
            elif r["contest"] in GAME_NAMES:
                note = f"{_entry_label(r['contest'])}: place {place} of {field}"
            else:
                note = f"{_entry_label(r['contest'])}, week {r['week']}: place {place} of {field}"
            _post(conn, user_id, "fantasy payout", int(payout), None, note=note,
                  profit=int(payout) - int(r["fee"]))
        conn.commit()
    finally:
        conn.close()


def status(user_id: str = "default", won: Optional[int] = None) -> Dict:
    """The account's tier, its limit multiplier and the way to the next one."""
    won = winnings(user_id) if won is None else int(won)
    idx = 0
    for i, (_, floor, _) in enumerate(TIERS):
        if won >= floor:
            idx = i
    name, floor, mult = TIERS[idx]
    from engine import dq_credit
    host = dq_credit.host_factor(user_id)
    mult = round(mult * host, 2)
    nxt = TIERS[idx + 1] if idx + 1 < len(TIERS) else None
    return {"tier": name, "level": idx + 1, "levels": len(TIERS), "mult": mult, "host": host,
            "winnings": won, "next": nxt[0] if nxt else None, "next_at": nxt[1] if nxt else None,
            "to_next": (nxt[1] - won) if nxt else 0,
            "progress": round(100 * (won - floor) / (nxt[1] - floor), 1) if nxt else 100.0}


def _persona_aware(fn):
    """Read user_id "default" as the active persona."""
    import functools
    import inspect
    sig = inspect.signature(fn)
    if "user_id" not in sig.parameters:
        return fn

    @functools.wraps(fn)
    def run(*args, **kw):
        b = sig.bind(*args, **kw)
        b.apply_defaults()
        if b.arguments.get("user_id") == "default":
            b.arguments["user_id"] = active()
        return fn(*b.args, **b.kwargs)
    return run


for _name, _fn in list(globals().items()):
    if callable(_fn) and not _name.startswith("_") and getattr(_fn, "__module__", "") == __name__ \
            and _name not in ("resolve", "active", "switch", "personas", "everyone", "add_persona", "bucks",
                              "init_tables", "paid_odds"):
        globals()[_name] = _persona_aware(_fn)
