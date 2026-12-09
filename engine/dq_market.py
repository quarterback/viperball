"""Biscuit Markets: a prediction market on the season.

Each contract asks a yes or no question about the season (wins the
national title, makes the playoff, wins a conference). A Yes share pays
₳100 if the answer is yes; a No share pays ₳100 if it is no. Prices run
from ₳1 to ₳99 and read as a chance: a Yes at ₳37 is the market saying 37
percent.

Prices come from an automated market maker (a logarithmic market scoring
rule, the design most prediction markets started from). Every trade moves
the price: buying Yes pushes it up, buying No pushes it down, and the bigger
the trade the further it moves. The exchange takes a small fee on each
trade.

One other trader works the market: the Desk, an AI trader that is labeled
wherever it appears. After each week's games it reruns the season model
(the rest of the schedule played 400 times from the book's team ratings,
then the playoff) and trades each price part of the way toward the model.
Everything on the price chart is a real trade, yours or the Desk's.
"""
from __future__ import annotations

import math
import random
import time
import zlib
from typing import Dict, List, Optional, Tuple

from engine import dq_account

SHARE = 100           # bucks a winning share pays
FEE = 0.015           # exchange fee on every trade
LIQUIDITY = {"title": 25_000, "playoff": 18_000, "conf": 12_000}
DESK_PULL = 0.6       # how far the Desk moves a price toward the model each week
SIMS = 400
TYPE_LABEL = {"title": "National title", "playoff": "Makes the playoff", "conf": "Conference title"}


# ── the market maker ─────────────────────────────────────────────────────────

def _cost(qy: float, qn: float, b: float) -> float:
    m = max(qy, qn) / b
    return b * (m + math.log(math.exp(qy / b - m) + math.exp(qn / b - m)))


def price_yes(c: Dict) -> float:
    return 1.0 / (1.0 + math.exp((c["qn"] - c["qy"]) / c["b"]))


def cost_to_buy(c: Dict, side: str, shares: float) -> float:
    """Bucks to buy `shares` of a side, before the fee."""
    if side == "yes":
        return SHARE * (_cost(c["qy"] + shares, c["qn"], c["b"]) - _cost(c["qy"], c["qn"], c["b"]))
    return SHARE * (_cost(c["qy"], c["qn"] + shares, c["b"]) - _cost(c["qy"], c["qn"], c["b"]))


def shares_for(c: Dict, side: str, bucks: float) -> float:
    """How many shares `bucks` buys, fee included."""
    budget = bucks / (1 + FEE)
    lo, hi = 0.0, budget / SHARE * 200 + 1
    for _ in range(60):
        mid = (lo + hi) / 2
        if cost_to_buy(c, side, mid) > budget:
            hi = mid
        else:
            lo = mid
    return math.floor(lo)


def _apply(c: Dict, side: str, shares: float) -> None:
    if side == "yes":
        c["qy"] += shares
    else:
        c["qn"] += shares


def _set_price(c: Dict, p: float) -> Tuple[str, float]:
    """The trade that moves the price to `p`."""
    p = min(0.99, max(0.01, p))
    target = c["b"] * math.log(p / (1 - p))      # qy - qn at that price
    gap = target - (c["qy"] - c["qn"])
    if gap >= 0:
        return "yes", gap
    return "no", -gap


# ── the season model ─────────────────────────────────────────────────────────

def _record(season, team) -> Tuple[int, int, int, int]:
    r = (getattr(season, "standings", {}) or {}).get(team)
    if r is None:
        return 0, 0, 0, 0
    return (int(getattr(r, "wins", 0)), int(getattr(r, "losses", 0)),
            int(getattr(r, "conf_wins", 0)), int(getattr(r, "conf_losses", 0)))


def model(season, book, playoff_size: int, sims: int = SIMS, seed: int = 0) -> Dict[str, float]:
    """Chances from the season played out `sims` times: keys like
    'title|Team', 'playoff|Team', 'conf|Conference|Team'."""
    teams = list((getattr(season, "teams", {}) or {}).keys())
    rating = {t: (book.teams.get(t) or {}).get("r", 0.0) for t in teams}
    sd = math.sqrt(book.league.get("margin_var", 400.0))
    edge = book.league.get("home_edge", 1.4)
    conf_of = dict(getattr(season, "team_conferences", {}) or {})
    confs = getattr(season, "conferences", {}) or {}
    remaining = [g for g in (getattr(season, "schedule", []) or []) if not g.completed]
    base = {t: _record(season, t) for t in teams}
    announced = bool(getattr(season, "_postseason_announced", False))
    field_fixed = list(getattr(season, "_playoff_field", []) or []) if announced else None
    reg_done = not remaining
    champs_fixed = season.get_conference_champions() if reg_done and confs else None
    alive = None
    if announced:
        lost = set()
        for g in getattr(season, "playoff_bracket", []) or []:
            if g.completed and g.home_score is not None:
                lost.add(g.away_team if g.home_score > g.away_score else g.home_team)
        alive = [t for t in field_fixed if t not in lost]
    rng = random.Random(seed)
    counts: Dict[str, float] = {}

    def win_p(a, b, neutral=True, home_a=False):
        d = rating[a] - rating[b] + (0 if neutral else (edge if home_a else -edge))
        return 0.5 * (1 + math.erf(d / (sd * math.sqrt(2))))

    for _ in range(sims):
        w = {t: [base[t][0], base[t][1], base[t][2], base[t][3]] for t in teams}
        for g in remaining:
            h, a = g.home_team, g.away_team
            if h not in w or a not in w:
                continue
            neutral = bool(getattr(g, "neutral_site_location", None))
            hw = rng.random() < win_p(h, a, neutral, True)
            win, lose = (h, a) if hw else (a, h)
            w[win][0] += 1
            w[lose][1] += 1
            if g.is_conference_game:
                w[win][2] += 1
                w[lose][3] += 1
        key = lambda t: (w[t][0] - w[t][1], rating[t] + rng.gauss(0, 3))
        champs = {}
        if champs_fixed is not None:
            champs = dict(champs_fixed)
        else:
            for cname, members in confs.items():
                members = [m for m in members if m in w]
                if members:
                    champs[cname] = max(members, key=lambda t: (
                        (w[t][2] / max(1, w[t][2] + w[t][3])), w[t][0] - w[t][1], rating[t] + rng.gauss(0, 3)))
        for cname, t in champs.items():
            counts[f"conf|{cname}|{t}"] = counts.get(f"conf|{cname}|{t}", 0) + 1
        if field_fixed is not None:
            field = field_fixed
        else:
            auto = [t for t in champs.values() if w[t][0] >= w[t][1]]
            auto = sorted(auto, key=key, reverse=True)[:max(0, playoff_size // 2)]
            rest = sorted((t for t in teams if t not in auto), key=key, reverse=True)
            field = sorted(auto + rest[:max(0, playoff_size - len(auto))], key=key, reverse=True)
        for t in field:
            counts[f"playoff|{t}"] = counts.get(f"playoff|{t}", 0) + 1
        if getattr(season, "champion", None):
            champ = season.champion
        else:
            left = list(alive if alive is not None else field)
            left.sort(key=lambda t: rating[t], reverse=True)
            while len(left) > 1:
                nxt = []
                for i in range(len(left) // 2):
                    a, b = left[i], left[-1 - i]
                    nxt.append(a if rng.random() < win_p(a, b) else b)
                if len(left) % 2:
                    nxt.append(left[len(left) // 2])
                left = sorted(nxt, key=lambda t: rating[t], reverse=True)
            champ = left[0] if left else None
        if champ:
            counts[f"title|{champ}"] = counts.get(f"title|{champ}", 0) + 1
    return {k: v / sims for k, v in counts.items()}


# ── the market ───────────────────────────────────────────────────────────────

def _label(cid: str) -> Tuple[str, str, str]:
    parts = cid.split("|")
    if parts[0] == "title":
        return "title", parts[1], f"Will {parts[1]} win the national title?"
    if parts[0] == "playoff":
        return "playoff", parts[1], f"Will {parts[1]} make the playoff?"
    return "conf", parts[2], f"Will {parts[2]} win the {parts[1]}?"


def get_market(sess: Dict) -> Dict:
    m = sess.get("dq_market")
    if not isinstance(m, dict) or "contracts" not in m:
        m = {"contracts": {}, "model_week": None, "model": {}}
        sess["dq_market"] = m
    return m


def _stage(season) -> int:
    """How far the season has gone: completed games, so the Desk trades once
    per batch of results."""
    return sum(1 for g in getattr(season, "schedule", []) or [] if g.completed) + \
        sum(1 for g in getattr(season, "playoff_bracket", []) or [] if g.completed)


def refresh(session_id: str, sess: Dict, season, book, playoff_size: int) -> Dict:
    """Rerun the model after new results, list new contracts, let the Desk
    trade and settle what the season has answered."""
    m = get_market(sess)
    stage = _stage(season)
    if m["model_week"] != stage:
        week = current_week(season)
        probs = model(season, book, playoff_size, seed=zlib.crc32(f"{session_id}|{stage}".encode()))
        m["model"] = probs
        m["model_week"] = stage
        _list_contracts(m, probs, week)
        for cid, c in m["contracts"].items():
            if c.get("resolved"):
                continue
            target = probs.get(cid, 0.0)
            cur = price_yes(c)
            goal = cur + DESK_PULL * (min(0.99, max(0.01, target)) - cur)
            side, shares = _set_price(c, goal)
            if shares >= 1:
                _apply(c, side, shares)
                c["history"].append({"t": time.time(), "week": week, "p": round(price_yes(c), 4),
                                     "by": "Desk (AI)", "side": side, "shares": int(shares)})
            c["model"] = round(target, 4)
    settle(session_id, sess, season)
    return m


def _list_contracts(m: Dict, probs: Dict[str, float], week: int) -> None:
    by_type: Dict[str, List[Tuple[str, float]]] = {"title": [], "playoff": [], "conf": []}
    for cid, p in probs.items():
        by_type[cid.split("|")[0]].append((cid, p))
    pick = [c for c, p in sorted(by_type["title"], key=lambda x: -x[1])[:16] if p >= 0.004]
    pick += [c for c, p in sorted(by_type["playoff"], key=lambda x: -x[1])[:32] if 0.02 <= p]
    per_conf: Dict[str, List[Tuple[str, float]]] = {}
    for cid, p in by_type["conf"]:
        per_conf.setdefault(cid.split("|")[1], []).append((cid, p))
    for rows in per_conf.values():
        pick += [c for c, p in sorted(rows, key=lambda x: -x[1])[:3] if p >= 0.05]
    for cid in pick:
        if cid in m["contracts"]:
            continue
        typ, team, q = _label(cid)
        p0 = min(0.97, max(0.03, probs[cid]))
        b = LIQUIDITY[typ]
        c = {"id": cid, "type": typ, "team": team, "question": q, "b": b, "qn": 0.0,
             "qy": b * math.log(p0 / (1 - p0)), "listed_week": week, "resolved": None,
             "history": [], "model": round(probs[cid], 4)}
        c["history"].append({"t": time.time(), "week": week, "p": round(price_yes(c), 4),
                             "by": "Listing", "side": "", "shares": 0})
        m["contracts"][cid] = c


def current_week(season) -> int:
    pending = [g.week for g in getattr(season, "schedule", []) or [] if not g.completed]
    return min(pending) if pending else 900


def answer(c: Dict, season) -> Optional[bool]:
    """The season's answer, once it has one."""
    if c["type"] == "title":
        champ = getattr(season, "champion", None)
        return None if not champ else champ == c["team"]
    if c["type"] == "playoff":
        if not getattr(season, "_postseason_announced", False):
            return None
        return c["team"] in (getattr(season, "_playoff_field", []) or [])
    if any(not g.completed for g in getattr(season, "schedule", []) or []):
        return None
    conf = c["id"].split("|")[1]
    return season.get_conference_champions().get(conf) == c["team"]


def settle(session_id: str, sess: Dict, season, user_id: str = "default") -> List[Dict]:
    m = get_market(sess)
    out = []
    for cid, c in m["contracts"].items():
        if c.get("resolved"):
            continue
        a = answer(c, season)
        if a is None:
            continue
        c["resolved"] = "yes" if a else "no"
        c["history"].append({"t": time.time(), "week": current_week(season), "p": 1.0 if a else 0.0,
                             "by": "Resolved", "side": c["resolved"], "shares": 0})
        out += dq_account.settle_positions(session_id, cid, c["resolved"], SHARE, user_id)
    return out


def buy(session_id: str, sess: Dict, season, cid: str, side: str, bucks: int,
        user_id: str = "default") -> Dict:
    m = get_market(sess)
    c = m["contracts"].get(cid)
    if c is None or c.get("resolved"):
        raise ValueError("This market has closed, so it can't be traded.")
    if side not in ("yes", "no"):
        raise ValueError("Choose Yes or No.")
    shares = shares_for(c, side, bucks)
    if shares < 1:
        raise ValueError("That amount won't buy one share. Enter a larger amount.")
    cost = cost_to_buy(c, side, shares)
    fee = cost * FEE
    total = int(math.ceil(cost + fee))
    dq_account.buy_position(session_id, getattr(season, "name", "Season"), cid, c["question"], side,
                            int(shares), total, user_id)
    _apply(c, side, shares)
    c["history"].append({"t": time.time(), "week": current_week(season), "p": round(price_yes(c), 4),
                         "by": "You", "side": side, "shares": int(shares)})
    dq_account.log("trade", session_id, {"market": cid, "side": side, "shares": int(shares), "cost": total})
    return {"shares": int(shares), "cost": total, "fee": int(round(fee)), "price": price_yes(c)}


def sell(session_id: str, sess: Dict, season, position_id: int, user_id: str = "default") -> Dict:
    """Sell a whole position back to the market maker (cash out)."""
    m = get_market(sess)
    pos = dq_account.position(position_id, user_id)
    if pos is None or pos["status"] != "open":
        raise ValueError("This position is already sold or settled.")
    c = m["contracts"].get(pos["contract"])
    if c is None or c.get("resolved"):
        raise ValueError("This market has closed. Your position settles when it resolves.")
    proceeds = sale_value(c, pos["side"], pos["shares"])
    dq_account.close_position(position_id, proceeds, user_id)
    _apply(c, pos["side"], -pos["shares"])
    c["history"].append({"t": time.time(), "week": current_week(season), "p": round(price_yes(c), 4),
                         "by": "You", "side": "sell " + pos["side"], "shares": int(pos["shares"])})
    dq_account.log("trade", session_id, {"market": c["id"], "side": "sell " + pos["side"],
                                         "shares": pos["shares"], "proceeds": proceeds})
    return {"proceeds": proceeds}


def sale_value(c: Dict, side: str, shares: int) -> int:
    gross = -cost_to_buy(c, side, -shares)
    return max(0, int(gross * (1 - FEE)))
