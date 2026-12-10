"""The analyst's journal: recommendations an agent makes, graded against what
happened, so it can see which approaches work.

A recommendation is one of four kinds:

* ``bet``: a sportsbook selection (market ID and selection). Graded the way
  the book settles it, with the price at the time of the call.
* ``pick``: a straight up winner for one game (pick'em).
* ``market``: Yes or No on a prediction market contract, at the price then.
* ``fantasy``: a player over or under a fantasy points line for a week.
* ``line``: a Pick 'em line, higher or lower.

Each carries the probability the agent gave it and an ``approach`` tag (for
example ``ratings``, ``recent form``, ``book fade``). The review reports, per
approach and kind, how often calls hit, the Brier score of the probabilities
and the units won at the recorded prices. Nothing here moves money.
"""
from __future__ import annotations

import json
import time
from typing import Dict, List, Optional

from engine import dq_account

KINDS = ("bet", "pick", "market", "fantasy", "line")
_ready = ""


def _conn():
    global _ready
    from engine import db as vdb
    conn = dq_account._conn()
    if _ready != str(vdb.get_db_path()):
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS dq_journal (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     TEXT NOT NULL,
                ts          REAL NOT NULL,
                session_id  TEXT NOT NULL,
                week        INTEGER,
                kind        TEXT NOT NULL,
                ref         TEXT NOT NULL,
                pick        TEXT NOT NULL,
                prob        REAL,
                odds        REAL,
                approach    TEXT NOT NULL DEFAULT '',
                reasoning   TEXT NOT NULL DEFAULT '',
                status      TEXT NOT NULL DEFAULT 'open',
                result      TEXT NOT NULL DEFAULT '',
                graded_at   REAL
            );
            CREATE INDEX IF NOT EXISTS dq_journal_session ON dq_journal (user_id, session_id, status);
        """)
        conn.commit()
        _ready = str(vdb.get_db_path())
    return conn


def record(session_id: str, week: Optional[int], kind: str, ref: Dict, pick: str, prob: Optional[float],
           odds: Optional[float], approach: str = "", reasoning: str = "", user_id: str = "default") -> int:
    if kind not in KINDS:
        raise ValueError("kind is one of: " + ", ".join(KINDS) + ".")
    if prob is not None and not 0 < float(prob) < 1:
        raise ValueError("probability is between 0 and 1, for example 0.58.")
    conn = _conn()
    try:
        cur = conn.execute(
            "INSERT INTO dq_journal (user_id, ts, session_id, week, kind, ref, pick, prob, odds, approach, "
            "reasoning) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (user_id, time.time(), session_id, week, kind, json.dumps(ref), pick,
             None if prob is None else float(prob), None if odds is None else float(odds),
             (approach or "").strip().lower()[:60], (reasoning or "")[:2000]))
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def rows(session_id: Optional[str] = None, user_id: str = "default", status: Optional[str] = None,
         limit: int = 1000) -> List[Dict]:
    q, args = "SELECT * FROM dq_journal WHERE user_id=?", [user_id]
    if session_id:
        q += " AND session_id=?"
        args.append(session_id)
    if status == "open":
        q += " AND status='open'"
    elif status == "graded":
        q += " AND status!='open'"
    q += " ORDER BY id DESC LIMIT ?"
    args.append(int(limit))
    conn = _conn()
    try:
        out = []
        for r in conn.execute(q, args).fetchall():
            d = dict(r)
            d["ref"] = json.loads(d["ref"])
            out.append(d)
        return out
    finally:
        conn.close()


def _grade_one(r: Dict, season) -> Optional[tuple]:
    """(status, result text) once the outcome is known, else None."""
    from engine import dq_book
    ref = r["ref"]
    if r["kind"] in ("bet", "pick"):
        g = dq_book.find_game(season, ref.get("game") or ref.get("game_id") or "")
        if g is None:
            return ("void", "Game not found.")
        if not g.completed or g.home_score is None:
            return None
        score = f"{g.away_team} {g.away_score:g}, {g.home_team} {g.home_score:g}"
        if r["kind"] == "pick":
            if g.home_score == g.away_score:
                return ("push", f"Tie: {score}")
            winner = g.home_team if g.home_score > g.away_score else g.away_team
            return ("won" if winner == ref.get("team") else "lost", f"{winner} won. {score}")
        st = dq_book.settle_leg(ref, getattr(g, "full_result", None) or {}, g.home_score, g.away_score)
        return (st, score)
    if r["kind"] == "market":
        from engine import dq_market
        sess_market = ref.get("_contract")
        if not sess_market:
            return None
        ans = dq_market.answer(sess_market, season)
        if ans is None:
            return None
        yes = bool(ans)
        return ("won" if yes == (ref.get("side") == "yes") else "lost", "Yes" if yes else "No")
    if r["kind"] == "line":
        from engine import dq_book, dq_games
        g = dq_book.find_game(season, ref.get("game") or "")
        if g is None:
            return ("void", "Game not found.")
        if not g.completed:
            return None
        row = dq_games._row(g, ref["pid"])
        if not dq_games._played(row):
            return ("void", "Did not play.")
        v = dq_games._stat_value(row, ref["stat"])
        if v == float(ref["line"]):
            return ("push", f"{v:g}")
        return ("won" if (v > float(ref["line"])) == (ref["side"] == "higher") else "lost", f"{v:g}")
    if r["kind"] == "fantasy":
        from stats_site import league_data as ld
        week = int(ref.get("week") or r["week"] or 0)
        games = [g for g in ld.all_games(season) if g.week == week and g.home_team and g.away_team]
        if not games or any(not g.completed for g in games):
            return None
        log = [x for x in ld.game_log(season, ref["player_id"]) if x["week"] == week]
        if not log:
            return ("void", "Did not play.")
        pts = log[0]["fantasy_points"]
        line = float(ref.get("line") or 0)
        if pts == line:
            return ("push", f"{pts:g} points")
        over = pts > line
        return ("won" if over == (ref.get("side", "over") == "over") else "lost", f"{pts:g} points")
    return None


def grade(session_id: str, sess: Dict, season, user_id: str = "default") -> int:
    """Grade every open recommendation in a save whose outcome is known."""
    open_rows = rows(session_id, user_id, "open")
    if not open_rows:
        return 0
    contracts = ((sess or {}).get("dq_market") or {}).get("contracts") or {}
    done = []
    for r in open_rows:
        if r["kind"] == "market":
            r["ref"]["_contract"] = contracts.get(r["ref"].get("contract_id"))
        try:
            out = _grade_one(r, season)
        except Exception:
            out = None
        if out:
            done.append((out[0], out[1], time.time(), r["id"]))
    if done:
        conn = _conn()
        try:
            conn.executemany("UPDATE dq_journal SET status=?, result=?, graded_at=? WHERE id=?", done)
            conn.commit()
        finally:
            conn.close()
    return len(done)


def _units(r: Dict) -> float:
    if r["status"] == "won" and r["odds"]:
        return r["odds"] - 1
    if r["status"] == "lost" and r["odds"]:
        return -1.0
    return 0.0


def summary(entries: List[Dict]) -> List[Dict]:
    """Per approach and kind: calls, hits, hit rate, Brier score, units."""
    groups: Dict[tuple, List[Dict]] = {}
    for r in entries:
        if r["status"] in ("won", "lost"):
            groups.setdefault((r["approach"] or "(none)", r["kind"]), []).append(r)
            groups.setdefault((r["approach"] or "(none)", "all"), []).append(r)
    out = []
    for (approach, kind), rs in sorted(groups.items()):
        won = sum(1 for r in rs if r["status"] == "won")
        probs = [(r["prob"], r["status"] == "won") for r in rs if r["prob"] is not None]
        priced = [r for r in rs if r["odds"]]
        out.append({"approach": approach, "kind": kind, "graded": len(rs), "won": won,
                    "hit_rate": round(won / len(rs), 3),
                    "avg_probability": round(sum(p for p, _ in probs) / len(probs), 3) if probs else None,
                    "brier": round(sum((p - hit) ** 2 for p, hit in probs) / len(probs), 4) if probs else None,
                    "units": round(sum(_units(r) for r in priced), 2) if priced else None,
                    "roi": round(sum(_units(r) for r in priced) / len(priced), 3) if priced else None})
    return out
