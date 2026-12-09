"""Same game parlays: pricing legs from one game together.

Legs from one game are not independent. A team to win and the same team to
cover move together; a high total and a lot of touchdowns move together. A
book that simply multiplied their prices would pay far too much. Biscuit
prices them the way books do: it plays the game many times from its own
model (the same numbers, with the same error, that set this week's singles)
and counts how often every leg lands at once. The price is that joint
chance with the same game margin on top.
"""
from __future__ import annotations

import math
import random
import zlib
from typing import Dict, List, Optional

SAMPLES = 6000
#: The same game margin: 10 percent for two legs, 4 more for each leg after.
SGP_MARGIN = 0.10
SGP_MARGIN_STEP = 0.04


def _poisson(rng: random.Random, lam: float) -> int:
    if lam <= 0:
        return 0
    if lam > 30:
        return max(0, int(round(rng.gauss(lam, math.sqrt(lam)))))
    L, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= L:
            return k
        k += 1


def _draw(model: Dict, legs: List[Dict], rng: random.Random) -> Dict:
    m = rng.gauss(model["mu"], model["sd"])
    t = max(0.0, rng.gauss(model["mu_t"], model["sd_t"]))
    lam = model.get("lam", {})
    d = {"margin": m, "total": t, "home": (t + m) / 2, "away": (t - m) / 2}
    # Counts move a little with the total, as they do in real games.
    scale = max(0.3, t / max(1.0, model["mu_t"]))
    for k in ("bells", "touchdowns", "snap_kicks", "pindown", "discount"):
        if k in lam:
            d[k] = _poisson(rng, lam[k] * (scale if k in ("touchdowns", "snap_kicks") else 1.0))
    f_mu, f_sd = model.get("flags", [14.0, 4.0])
    d["flags"] = rng.gauss(f_mu, f_sd)
    for k, p in model.get("p", {}).items():
        d[k] = rng.random() < p
    r, acc = rng.random(), 0.0
    d["first"] = None
    for k, p in model.get("first", {}).items():
        acc += p
        if r <= acc:
            d["first"] = k
            break
    pl = model.get("players", {})
    for leg in legs:
        pid = leg.get("player")
        if not pid:
            continue
        if leg["kind"] in ("player_td", "player_td2"):
            # A player's touchdowns rise and fall with her team's points.
            team_pts = d["home"] if leg.get("team") == leg.get("home_team") else d["away"]
            d[f"{pid}|td"] = _poisson(rng, pl.get(f"{pid}|td", 0.3) * max(0.3, team_pts / max(1.0, model["mu_t"] / 2)))
        else:
            mu, sd = pl.get(f"{pid}|{leg['stat']}", [leg["line"], 10.0])
            d[f"{pid}|{leg['stat']}"] = rng.gauss(mu * max(0.5, scale ** 0.5), sd)
    return d


def _hit(leg: Dict, d: Dict) -> bool:
    k, sel, line = leg["kind"], leg["sel"], leg.get("line")
    if k == "moneyline":
        return (d["margin"] > 0) == (sel == leg["home"])
    if k in ("spread", "alt_spread"):
        return (d["margin"] + line > 0) if sel == "home" else (-d["margin"] + line > 0)
    if k in ("total", "alt_total"):
        return (d["total"] > line) == (sel == "over")
    if k == "team_total":
        return (d[leg["side"]] > line) == (sel == "over")
    if k == "half_point":
        return (d.get("bells", 0) % 2 == 1) == (sel == "yes")
    if k in ("bells", "touchdowns", "snap_kicks"):
        return (d.get(k, 0) > line) == (sel == "over")
    if k in ("pindown", "discount"):
        return (d.get(k, 0) > 0) == (sel == "yes")
    if k == "flags":
        return (d["flags"] > line) == (sel == "over")
    if k in ("overturn", "challenge"):
        return bool(d.get(k)) == (sel == "yes")
    if k == "first_score":
        return d["first"] == sel
    if k == "player_td":
        return (d.get(f"{leg['player']}|td", 0) > 0) == (sel == "yes")
    if k == "player_td2":
        return (d.get(f"{leg['player']}|td", 0) >= 2) == (sel == "yes")
    if k == "player_ms":
        return (d.get(f"{leg['player']}|{leg['stat']}", 0) > line) == (sel == "yes")
    if k in ("player_yards", "player_kp", "player_tackles"):
        return (d.get(f"{leg['player']}|{leg['stat']}", 0) > line) == (sel == "over")
    return random.random() < leg.get("book_p", 0.5)


def joint_probability(model: Dict, legs: List[Dict], samples: int = SAMPLES) -> float:
    seed = zlib.crc32("|".join(sorted(f"{l['market']}:{l['sel']}" for l in legs)).encode())
    rng = random.Random(seed)
    for leg in legs:
        leg.setdefault("home_team", leg.get("home"))
    hits = 0
    for _ in range(samples):
        d = _draw(model, legs, rng)
        if all(_hit(l, d) for l in legs):
            hits += 1
    return hits / samples


def price(model: Dict, legs: List[Dict]) -> Optional[Dict]:
    """The same game price for these legs, or None when the book won't
    offer it (legs that can't land together)."""
    p = joint_probability(model, legs)
    if p < 1 / 400:
        return None
    margin = SGP_MARGIN + SGP_MARGIN_STEP * max(0, len(legs) - 2)
    odds = round(max(1.01, 1 / (p * (1 + margin))), 3)
    product = 1.0
    for l in legs:
        product *= l["odds"]
    return {"odds": odds, "p": round(p, 4), "margin": margin, "product": round(product, 3),
            "ratio": round(odds / product, 4)}
