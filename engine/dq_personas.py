"""Personas: extra Biscuit accounts that play a set way, for testing.

Each persona is its own account with its own balance, bets, credit and
settings. A persona on autopilot places its bets on the board each week,
borrows the way its strategy says, and takes the host's offers, so you can
watch how a style of play and the credit products work out over a season.
Autopilot runs when a week's results come in (play the season a week at a
time to let it act every week). You can also switch to any persona and play
it yourself.
"""
from __future__ import annotations

import random
import zlib
from typing import Dict, List, Optional, Tuple

from engine import dq_account as A
from engine import dq_credit as C

#: Strategies: key, name and what it does, in plain words.
STRATEGIES = {
    "manual": ("Manual", "Plays only when you switch to it and play."),
    "chaser": ("Parlay chaser", "Two parlays of 4 to 7 legs a week, about 15% of its money each. Doubles up after a "
                                "losing week, draws on Butter and JellyCash when it runs dry, takes advances on open "
                                "parlays and every bonus bet."),
    "grinder": ("Grinder", "Three singles a week on spreads and totals, 3% of its money each. Never borrows."),
    "whale": ("Whale", "One or two big moneyline singles on favorites, 30% of its money each. Signs markers and "
                       "takes student loans to keep going."),
    "lottery": ("Lottery ticket", "Three long parlays of 8 to 10 legs at ₳5,000 each, bonus bets first, Butter at "
                                  "checkout."),
    "trader": ("Margin trader", "Buys market contracts at 3x margin on the side the Desk's model favors."),
}


def _rng(*parts) -> random.Random:
    return random.Random(zlib.crc32("|".join(str(p) for p in parts).encode()))


def _acted(user_id: str, session_id: str, week: int) -> bool:
    conn = A._conn()
    try:
        r = conn.execute("SELECT value FROM dq_settings WHERE user_id=? AND key=?",
                         (user_id, f"acted:{session_id}")).fetchone()
        if r is not None and str(r["value"]) == str(week):
            return True
        conn.execute("INSERT INTO dq_settings (user_id, key, value) VALUES (?,?,?) "
                     "ON CONFLICT(user_id, key) DO UPDATE SET value=excluded.value",
                     (user_id, f"acted:{session_id}", str(week)))
        conn.commit()
        return False
    finally:
        conn.close()


def _sides(board: Dict, rng: random.Random, kinds=("moneyline", "spread")) -> List[Tuple[str, str, float, int]]:
    """One price from each game: (market id, selection, odds, game index)."""
    out = []
    for gi, g in enumerate(board.get("games", [])):
        ms = [m for m in g.get("markets", []) if m.get("kind") in kinds and m.get("options")]
        if not ms:
            continue
        m = rng.choice(ms)
        o = rng.choice(m["options"])
        out.append((m["id"], o["sel"], float(o["odds"]), gi))
    rng.shuffle(out)
    return out


def _money(uid: str) -> int:
    return A.balance(uid) + (C.butter_available(uid) if C.hooks(uid) else 0)


def _fund(uid: str, need: int, ways: Tuple[str, ...]) -> None:
    """Borrow until the balance covers `need`, in the order given."""
    for way in ways:
        short = need - A.balance(uid)
        if short <= 0:
            return
        try:
            if way == "butter":
                C.butter_draw(min(short, C.butter_available(uid)), uid, note="Autopilot")
            elif way == "pay4":
                C.jelly(max(10_000, min(short, int(C.PAY4_MAX * A.status(uid)["mult"]))), "pay4", uid)
            elif way == "marker":
                C.marker(max(10_000, min(short, int(C.MARKER_MAX * A.status(uid)["mult"]))), uid)
            elif way == "student":
                C.student(max(C.STUDENT_MIN, min(short * 2, int(C.STUDENT_MAX * A.status(uid)["mult"]))), uid)
        except ValueError:
            continue


def _place(session_id, sess, season, uid, picks, stake, parlay, bonus=False) -> bool:
    from engine import dq_service
    try:
        if parlay:
            dq_service.place(session_id, sess, season, picks, {}, parlay_stake=stake, user_id=uid, bonus=bonus)
        else:
            dq_service.place(session_id, sess, season, picks, {f"{m}|{s}": stake for m, s in picks},
                             user_id=uid, bonus=bonus)
        return True
    except ValueError:
        return False


def _parlay(session_id, sess, season, uid, legs, stake, bonus=False) -> bool:
    """Place a parlay, dropping legs the book refuses together."""
    picks = [(m, s) for m, s, _, _ in legs]
    while len(picks) >= 2:
        if _place(session_id, sess, season, uid, picks, stake, True, bonus):
            return True
        picks = picks[:-1]
    return False


def _last_week_net(uid: str) -> int:
    rows = A.ledger(uid, limit=60)
    play = ("stake", "payout", "refund", "cashout")
    return sum(r["amount"] for r in rows[:30] if r["kind"] in play)


def act(session_id: str, sess: Dict, season) -> List[str]:
    """Let every persona on autopilot play the current board once."""
    from engine import dq_service
    week, board = dq_service.current_board(session_id, sess, season)
    if board is None:
        return []
    done = []
    for p in A.personas():
        uid, strat = p["user_id"], p["strategy"]
        if strat == "manual" or _acted(uid, session_id, week):
            continue
        rng = _rng(uid, session_id, week)
        try:
            # Take any advance on open parlays first, if the strategy does.
            if strat == "chaser":
                for b in A.open_bets(None, uid):
                    if b["kind"] == "parlay" and len(b["legs"]) >= 4:
                        try:
                            C.advance(b["id"], uid)
                        except ValueError:
                            pass
            st = C.state(uid)
            if strat == "chaser":
                chase = 2 if _last_week_net(uid) < 0 else 1
                for _ in range(2):
                    legs = _sides(board, rng)[:rng.randint(4, 7)]
                    stake = max(5_000, int(_money(uid) * 0.15 * chase))
                    stake = min(stake, int(dq_service.PARLAY_LIMIT * A.status(uid)["mult"]))
                    if st["bonus"] >= 5_000:
                        _parlay(session_id, sess, season, uid, legs, st["bonus"], bonus=True)
                        st = C.state(uid)
                        continue
                    _fund(uid, stake, ("butter", "pay4", "marker"))
                    _parlay(session_id, sess, season, uid, legs, min(stake, A.balance(uid) + C.butter_available(uid)))
            elif strat == "grinder":
                for m, s, _, _ in _sides(board, rng, ("spread", "total"))[:3]:
                    stake = max(1_000, int(A.balance(uid) * 0.03))
                    if stake <= A.balance(uid):
                        _place(session_id, sess, season, uid, [(m, s)], stake, False)
            elif strat == "whale":
                favs = sorted([x for x in _sides(board, rng, ("moneyline",)) if x[2] < 1.9], key=lambda x: x[2])
                for m, s, _, _ in favs[:rng.randint(1, 2)]:
                    if A.balance(uid) < 500_000:
                        _fund(uid, 500_000, ("marker", "student", "butter"))
                    stake = max(10_000, int(A.balance(uid) * 0.30))
                    _place(session_id, sess, season, uid, [(m, s)], stake, False)
            elif strat == "lottery":
                for _ in range(3):
                    legs = _sides(board, rng)[:rng.randint(8, 10)]
                    st = C.state(uid)
                    _parlay(session_id, sess, season, uid, legs, 5_000, bonus=st["bonus"] >= 5_000)
            elif strat == "trader":
                _trade(session_id, sess, season, uid, rng)
            done.append(uid)
            A.log("autopilot", session_id, {"week": week, "strategy": strat}, uid)
        except Exception:
            continue
    return done


def _trade(session_id, sess, season, uid, rng) -> None:
    from engine import dq_market, dq_service
    m = dq_service.markets(session_id, sess, season)
    week = dq_market.current_week(season)
    picks = []
    for c in m["contracts"].values():
        if c.get("resolved"):
            continue
        st = dq_market.card_stats(c, week)
        if abs(st["edge"]) >= 3:
            picks.append((abs(st["edge"]), c["id"], st["edge_side"]))
    for _, cid, side in sorted(picks, reverse=True)[:2]:
        spend = max(5_000, int(A.balance(uid) * 0.10))
        try:
            dq_market.buy(session_id, sess, season, cid, side, spend, uid, leverage=3)
        except ValueError:
            continue


def margin_calls(session_id: str, sess: Dict, season, uid: str) -> List[Dict]:
    """Sell any position bought on margin whose equity falls under 30% of
    its value, and say so."""
    from engine import dq_market
    m = sess.get("dq_market")
    if not m:
        return []
    out = []
    for loan in C.margin_loans(uid):
        pos = A.position(loan["ref"], uid)
        if pos is None or pos["status"] != "open" or pos["session_id"] != session_id:
            continue
        c = m["contracts"].get(pos["contract"])
        if c is None or c.get("resolved"):
            continue
        value = dq_market.sale_value(c, pos["side"], pos["shares"])
        if value - loan["balance"] < C.MAINTENANCE * value:
            try:
                res = dq_market.sell(session_id, sess, season, pos["id"], uid)
            except ValueError:
                continue
            C.say(uid, f"Margin call. Your position on \"{pos['question']}\" fell below the 30% you must keep, "
                       f"so it was sold for {A.bucks(res['proceeds'])} to repay the loan.", "margin_call", res["proceeds"])
            A.log("margin_call", session_id, {"position": pos["id"], "proceeds": res["proceeds"]}, uid)
            out.append({"position": pos["id"], "proceeds": res["proceeds"]})
    return out
