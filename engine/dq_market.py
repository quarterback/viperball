"""Biscuit Markets: a prediction market on the season.

Each contract asks a yes or no question about the season (wins the
national title, makes the playoff, wins a conference, wins N games, wins a
player award) or about the coming week (weekly specials). A Yes share pays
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
#: The market maker's depth (b, in shares). Eight times the first release,
#: so a large order moves a price far less.
LIQUIDITY = {"title": 200_000, "playoff": 144_000, "conf": 96_000,
             "wins": 120_000, "award": 80_000, "special": 64_000}
DEPTH = 8             # stored contracts from before are rescaled once to this depth
#: Most one order may spend, before the status multiplier (₳2.5M at Hall of Fame).
MAX_ORDER = 250_000
DESK_PULL = 0.6       # how far the Desk moves a price toward the model each week
SIMS = 400
TYPE_LABEL = {"title": "National Title", "playoff": "Playoff Berth", "conf": "Conference Title",
              "wins": "Win Totals", "award": "Player Awards", "special": "Weekly Specials"}
TYPE_ORDER = {k: i for i, k in enumerate(TYPE_LABEL)}
#: The awards with markets: the trophy's name and what it is for.
AWARDS = {"Persephone Award": "Player of the Year", "Best Zeroback": "Top Zeroback",
          "Best Viper": "Top Viper", "Bellona Award": "Defensive Player of the Year"}
#: Weekly specials: the key and the question, with {w} for the week.
SPECIALS = {"discounts": "Will Week {w} have 3+ discounts?",
            "sixty": "Will any team score 60+ in Week {w}?",
            "upset": "Will a top 5 team lose in Week {w}?"}
SIXTY = 59.75         # between 59.5 and 60: scores move in half points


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
    left_games = {t: 0 for t in teams}
    for g in remaining:
        for t in (g.home_team, g.away_team):
            if t in left_games:
                left_games[t] += 1
    wins_at: Dict[str, Dict[int, int]] = {t: {} for t in teams if left_games[t]}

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
        for t in wins_at:
            wins_at[t][w[t][0]] = wins_at[t].get(w[t][0], 0) + 1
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
    out = {k: v / sims for k, v in counts.items()}
    # Season win totals: the chance of reaching each number of wins.
    for t, dist in wins_at.items():
        base_w = base[t][0]
        for k in range(base_w + 1, base_w + left_games[t] + 1):
            out[f"wins|{t}|{k}"] = sum(n for v, n in dist.items() if v >= k) / sims
    return out


def award_model(season, sims: int = SIMS, seed: int = 0) -> Dict[str, float]:
    """Chances for each award from the stats so far: each contender's award
    score, shaken by the share of the season still to play."""
    try:
        from engine import awards as A
        agg = A._aggregate_player_season_stats(season)
    except Exception:
        return {}
    standings = getattr(season, "standings", {}) or {}
    sched = list(getattr(season, "schedule", []) or [])
    if not sched or sum(1 for g in sched if g.completed) < max(2, len(sched) // 10):
        return {}
    left = sum(1 for g in sched if not g.completed) / len(sched)
    out: Dict[str, float] = {}
    rng = random.Random(seed)
    for award in AWARDS:
        cands = []
        for t_name, t in (getattr(season, "teams", {}) or {}).items():
            try:
                mult = A._team_perf_mult(t_name, standings, t)
                pct = A._team_win_pct(t_name, standings)
            except Exception:
                mult, pct = 1.0, 0.5
            for pl in getattr(t, "players", []) or []:
                ps = (agg.get(t_name) or {}).get(pl.name)
                if not ps or not ps.get("games"):
                    continue
                grp = A._pos_group(pl.position)
                defense = grp in A.DEFENSIVE_GROUPS
                if award == "Persephone Award":
                    sc = A._stat_score_defense(ps, mult) if defense else A._stat_score_any_offense(ps, mult)
                    gate = A._MIN_WIN_PCT_MVP
                elif award == "Best Zeroback":
                    if grp != "zeroback":
                        continue
                    sc, gate = A._stat_score_zeroback(ps, mult), A._MIN_WIN_PCT_POSITIONAL
                elif award == "Best Viper":
                    if grp != "viper":
                        continue
                    sc, gate = A._stat_score_viper(ps, mult), A._MIN_WIN_PCT_POSITIONAL
                else:
                    if not defense:
                        continue
                    sc, gate = A._stat_score_for_group(ps, grp, mult), A._MIN_WIN_PCT_POY
                if pct < gate:
                    sc *= 0.6
                cands.append((float(sc), t_name, pl.name))
        cands.sort(reverse=True)
        top = cands[:10]
        if len(top) < 2 or top[0][0] <= 0:
            continue
        spread = max(1e-6, top[0][0] - top[-1][0])
        noise = spread * (0.12 + 0.75 * left)
        wins: Dict[int, int] = {}
        for _ in range(sims):
            best = max(range(len(top)), key=lambda i: top[i][0] + rng.gauss(0, noise))
            wins[best] = wins.get(best, 0) + 1
        for i, (_, t_name, name) in enumerate(top):
            out[f"award|{award}|{t_name}|{name}"] = wins.get(i, 0) / sims
    return out


def special_model(season, book, week: Optional[int], games: List) -> Dict[str, float]:
    """Chances for the coming week's specials, from the book's game models."""
    if week is None or week >= 900 or not games:
        return {}
    try:
        book._set_priors(season)
        lam, p60, keep = 0.0, 1.0, 1.0
        top5 = top_five(season)
        for g in games:
            h, a = g.home_team, g.away_team
            book._team(h, season)
            book._team(a, season)
            e = book.expected(h, a, bool(getattr(g, "neutral_site_location", None)))
            lam += book.count_mean("discounts", h, a)
            for pts in (e["home"], e["away"]):
                p60 *= _phi((SIXTY - pts) / e["team_sd"])      # this team stays under 60
            p_home = _phi(e["margin"] / e["margin_sd"])
            if h in top5:
                keep *= p_home
            if a in top5:
                keep *= 1 - p_home
    except Exception:
        return {}
    p_disc = 1 - math.exp(-lam) * (1 + lam + lam * lam / 2)
    out = {f"special|{week}|discounts": p_disc, f"special|{week}|sixty": 1 - p60}
    if top5 and any(g.home_team in top5 or g.away_team in top5 for g in games):
        out[f"special|{week}|upset"] = 1 - keep     # only once a poll or a record ranks teams
    return out


def _phi(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def top_five(season) -> List[str]:
    try:
        ranks = season._get_current_rankings()
    except Exception:
        return []
    return [t for t, r in sorted(ranks.items(), key=lambda x: x[1]) if r <= 5][:5]


# ── the market ───────────────────────────────────────────────────────────────

def _label(cid: str) -> Tuple[str, str, str]:
    parts = cid.split("|")
    if parts[0] == "title":
        return "title", parts[1], f"Will {parts[1]} win the national title?"
    if parts[0] == "playoff":
        return "playoff", parts[1], f"Will {parts[1]} make the playoff?"
    if parts[0] == "wins":
        return "wins", parts[1], f"Will {parts[1]} win {parts[2]}+ games?"
    if parts[0] == "award":
        return "award", parts[2], f"Will {parts[3]} win the {parts[1]}?"
    if parts[0] == "special":
        return "special", "", SPECIALS[parts[2]].format(w=parts[1])
    return "conf", parts[2], f"Will {parts[2]} win the {parts[1]}?"


def get_market(sess: Dict) -> Dict:
    m = sess.get("dq_market")
    if not isinstance(m, dict) or "contracts" not in m:
        m = {"contracts": {}, "model_week": None, "model": {}, "depth": DEPTH}
        sess["dq_market"] = m
    if m.get("depth") != DEPTH:
        # Deepen stored contracts. Scaling b and both share counts together
        # keeps every price where it was.
        for c in m["contracts"].values():
            base = LIQUIDITY.get(c["type"])
            if base and c["b"] < base:
                f = base / c["b"]
                c["b"], c["qy"], c["qn"] = c["b"] * f, c["qy"] * f, c["qn"] * f
        m["depth"] = DEPTH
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
        seed = zlib.crc32(f"{session_id}|{stage}".encode())
        probs = model(season, book, playoff_size, seed=seed)
        probs.update(award_model(season, seed=seed))
        from engine.dq_book import next_games
        sw, sgames = next_games(season)
        probs.update(special_model(season, book, sw, sgames))
        m["model"] = probs
        m["model_week"] = stage
        _list_contracts(m, probs, week, season)
        settle(session_id, sess, season)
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


def _list_contracts(m: Dict, probs: Dict[str, float], week: int, season=None) -> None:
    by_type: Dict[str, List[Tuple[str, float]]] = {k: [] for k in TYPE_LABEL}
    for cid, p in probs.items():
        by_type[cid.split("|")[0]].append((cid, p))
    pick = [c for c, p in sorted(by_type["title"], key=lambda x: -x[1])[:16] if p >= 0.004]
    pick += [c for c, p in sorted(by_type["playoff"], key=lambda x: -x[1])[:32] if 0.02 <= p]
    per_conf: Dict[str, List[Tuple[str, float]]] = {}
    for cid, p in by_type["conf"]:
        per_conf.setdefault(cid.split("|")[1], []).append((cid, p))
    for rows in per_conf.values():
        pick += [c for c, p in sorted(rows, key=lambda x: -x[1])[:3] if p >= 0.05]
    # Win totals: one line a team, for the 24 teams likeliest to make the
    # playoff, set where over and under are closest to even.
    open_wins = {c["team"] for c in m["contracts"].values() if c["type"] == "wins" and not c.get("resolved")}
    ranked = [cid.split("|")[1] for cid, _ in sorted(by_type["playoff"], key=lambda x: -x[1])]
    lines: Dict[str, List[Tuple[str, float]]] = {}
    for cid, p in by_type["wins"]:
        lines.setdefault(cid.split("|")[1], []).append((cid, p))
    for t in [t for t in ranked if t in lines][:24]:
        if t in open_wins:
            continue
        cid, p = min(lines[t], key=lambda x: abs(x[1] - 0.5))
        if 0.15 <= p <= 0.85:
            pick.append(cid)
    # Awards: up to six contenders an award, each listed once its chance reaches 4 percent.
    per_award: Dict[str, List[Tuple[str, float]]] = {}
    for cid, p in by_type["award"]:
        per_award.setdefault(cid.split("|")[1], []).append((cid, p))
    for aw, rows in per_award.items():
        have = sum(1 for c in m["contracts"].values() if c["type"] == "award" and c["id"].split("|")[1] == aw)
        for c, p in sorted(rows, key=lambda x: -x[1])[:4]:
            if p >= 0.04 and c not in m["contracts"] and have < 6:
                pick.append(c)
                have += 1
    pick += [c for c, _ in by_type["special"]]
    for cid in pick:
        if cid in m["contracts"]:
            continue
        typ, team, q = _label(cid)
        p0 = min(0.97, max(0.03, probs[cid]))
        b = LIQUIDITY[typ]
        c = {"id": cid, "type": typ, "team": team, "question": q, "b": b, "qn": 0.0,
             "qy": b * math.log(p0 / (1 - p0)), "listed_week": week, "resolved": None,
             "history": [], "model": round(probs[cid], 4)}
        if typ == "special" and season is not None:
            c["top5"] = top_five(season)
        if typ == "award":
            c["award"], c["player"] = cid.split("|")[1], cid.split("|")[3]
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
    if c["type"] == "wins":
        need = int(c["id"].split("|")[2])
        won = _record(season, c["team"])[0]
        left = sum(1 for g in getattr(season, "schedule", []) or []
                   if not g.completed and c["team"] in (g.home_team, g.away_team))
        if won >= need:
            return True
        if won + left < need:
            return False
        return None
    if c["type"] == "award":
        return award_answer(c, season)
    if c["type"] == "special":
        return special_answer(c, season)
    if any(not g.completed for g in getattr(season, "schedule", []) or []):
        return None
    conf = c["id"].split("|")[1]
    return season.get_conference_champions().get(conf) == c["team"]


def award_answer(c: Dict, season) -> Optional[bool]:
    """Yes when this player wins the award, once the season's honors are final."""
    try:
        from engine import awards as A
        if not A.season_awards_ready(season):
            return None
        honors = A.finalize_season_awards(season)
    except Exception:
        return None
    if honors is None:
        return None
    _, aw, team, player = c["id"].split("|", 3)
    win = honors.get_award(aw)
    return bool(win and win.player_name == player and win.team_name == team)


def special_answer(c: Dict, season) -> Optional[bool]:
    """Yes or no once every game of the week is final."""
    from engine.dq_book import all_games, game_counts
    _, w, kind = c["id"].split("|")
    games = [g for g in all_games(season) if g.week == int(w) and g.home_team and g.away_team]
    if not games or any(not g.completed or g.home_score is None for g in games):
        return None
    if kind == "discounts":
        return sum((game_counts(g.full_result or {}).get("discounts") or 0) for g in games) >= 3
    if kind == "sixty":
        return any(max(float(g.home_score), float(g.away_score)) >= 60 for g in games)
    top5 = set(c.get("top5") or [])
    for g in games:
        h, a = float(g.home_score), float(g.away_score)
        if (g.home_team in top5 and h < a) or (g.away_team in top5 and a < h):
            return True
    return False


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
        raise ValueError("This market is closed to trading.")
    if side not in ("yes", "no"):
        raise ValueError("Choose Yes or No.")
    cap = order_limit(user_id)
    if bucks > cap:
        raise ValueError(f"The most one order can spend at your status is {dq_account.bucks(cap)}. Lower the amount.")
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


def order_limit(user_id: str = "default") -> int:
    """Most one order may spend: ₳250,000 times the status multiplier."""
    return int(MAX_ORDER * dq_account.status(user_id)["mult"])


def card_stats(c: Dict, week: int) -> Dict:
    """What a market card shows beside the price: the move since the week
    began, the Desk's last move, volume in bucks and the Desk's edge (the
    model against the market, in points of chance)."""
    hist = c["history"]
    p = price_yes(c)
    before = [h for h in hist if h["week"] < week]
    start = before[-1]["p"] if before else (hist[0]["p"] if hist else p)
    shift = 0.0
    for i in range(len(hist) - 1, 0, -1):
        if hist[i]["by"] == "Desk (AI)":
            shift = hist[i]["p"] - hist[i - 1]["p"]
            break
    vol = 0
    for h in hist:
        n = int(h.get("shares") or 0)
        if n:
            vol += int(n * SHARE * (h["p"] if str(h.get("side", "")).endswith("yes") else 1 - h["p"]))
    edge = float(c.get("model", 0)) - p
    return {"week_change": round((p - start) * 100, 1), "desk_shift": round(shift * 100, 1),
            "volume_bucks": vol, "edge": round(edge * 100, 1),
            "edge_side": "yes" if edge > 0 else "no"}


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
