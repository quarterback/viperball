"""Biscuit Fantasy: a weekly salary cap contest for the thirteen a side game.

Pick eight players from this week's games under a $50,000 salary cap (the
cap is fantasy dollars, not bucks): a Zeroback, a Viper, two flankers
(Halfback, Wingback or Slotback), an Upback or Split End, a flex from any
of those, and two defenders (Wide Monitor, Rover, Keeper or Defensive
Line). Linemen and the Concierge don't score.

Each contest has a field of AI managers, labeled as AI, whose lineups are
built from the same pool by projection with some taste of their own. Every
lineup, yours and theirs, is scored on the real box scores. The entry fees
make the prize pool; the house keeps 12 percent and the top fifth of the
field is paid, more at the top.
"""
from __future__ import annotations

import math
import random
import zlib
from typing import Dict, List, Optional, Tuple

from engine import dq_account

CAP = 50_000
SCORING_VERSION = 2   # 2: the game's own points for every scoring play
SLOTS = (("ZB", "Zeroback", ("Zeroback",)),
         ("VP", "Viper", ("Viper",)),
         ("FL1", "Flanker", ("Halfback", "Wingback", "Slotback")),
         ("FL2", "Flanker", ("Halfback", "Wingback", "Slotback")),
         ("END", "Upback or Split End", ("Upback", "Split End")),
         ("FLEX", "Flex", ("Zeroback", "Viper", "Halfback", "Wingback", "Slotback", "Upback", "Split End")),
         ("D1", "Defender", ("Wide Monitor", "Rover", "Keeper", "Defensive Line")),
         ("D2", "Defender", ("Wide Monitor", "Rover", "Keeper", "Defensive Line")))
SCORING_POSITIONS = tuple(sorted({p for _, _, ps in SLOTS for p in ps}))
CONTESTS = (("main", "Main Slate", 25_000, 50), ("high", "High Roller", 250_000, 20))
RAKE = 0.12
PAID_SHARE = 0.20
PRIOR_GAMES = 3

#: Points for each stat. Every scoring play is worth to the player who made
#: it what it is worth on the scoreboard: a touchdown 9, a discount (any
#: return for a touchdown) 6, a snap kick or free kick 5, a field goal 3 and
#: a bell 0.5. Yards and defensive plays add on top.
SCORING = (("tds", 9, "per touchdown"),
           ("discounts", 6, "per discount (a return for a touchdown)"),
           ("dk_made", 5, "per snap kick made"),
           ("free_kicks_made", 5, "per free kick made"),
           ("pk_made", 3, "per field goal made"),
           ("keeper_bells", 0.5, "per bell (a loose ball the defense wins)"),
           ("kick_pass_tds", 4, "per touchdown kick pass thrown"),
           ("all_purpose_yards", 0.1, "per all purpose yard"),
           ("kick_pass_passing_yards", 0.04, "per kick pass yard thrown"),
           ("tackles", 1, "per tackle"),
           ("tfl", 1, "per tackle for loss"),
           ("sacks", 2, "per sack"),
           ("def_ints", 4, "per interception"),
           ("fumbles", -2, "per fumble"),
           ("kick_pass_interceptions_thrown", -2, "per kick pass thrown and intercepted"))


def points(row: Dict) -> float:
    return round(sum(float(row.get(k, 0) or 0) * w for k, w, _ in SCORING), 2)


def state(sess: Dict) -> Dict:
    st = sess.get("dq_fantasy")
    if not isinstance(st, dict) or "hist" not in st:
        st = {"hist": {}, "seen": [], "contests": {}, "draft": {}}
        sess["dq_fantasy"] = st
    if st.get("scoring") != SCORING_VERSION:
        # Scoring changed: relearn every player's average from the box scores.
        st["hist"], st["seen"], st["scoring"] = {}, [], SCORING_VERSION
    return st


def learn(st: Dict, games) -> None:
    """Record fantasy points from every finished game not seen yet."""
    seen = set(st["seen"])
    for g in games:
        key = f"{g.week}|{g.home_team}|{g.away_team}"
        if key in seen or not g.completed:
            continue
        fr = g.full_result or {}
        for side in ("home", "away"):
            for row in (fr.get("player_stats") or {}).get(side) or []:
                pid = row.get("player_id")
                if pid and (row.get("offensive_snaps") or row.get("defensive_snaps")):
                    h = st["hist"].setdefault(pid, [0.0, 0])
                    h[0] += points(row)
                    h[1] += 1
        seen.add(key)
    st["seen"] = list(seen)


def _pos_means(st: Dict, pool: List[Dict]) -> Dict[str, float]:
    tot: Dict[str, List[float]] = {}
    for p in pool:
        h = st["hist"].get(p["pid"])
        if h and h[1]:
            t = tot.setdefault(p["pos"], [0.0, 0])
            t[0] += h[0]
            t[1] += h[1]
    return {k: v[0] / v[1] for k, v in tot.items() if v[1]}


DEFAULT_POS = {"Zeroback": 16.0, "Viper": 9.0, "Halfback": 8.0, "Wingback": 7.0, "Slotback": 7.0,
               "Upback": 8.0, "Split End": 7.0, "Wide Monitor": 5.0, "Rover": 6.0, "Keeper": 5.0,
               "Defensive Line": 5.0}


def pool(sess: Dict, season, games: List) -> List[Dict]:
    """Everyone who can score in this week's games, with a projection and a
    salary."""
    st = state(sess)
    rows = []
    tracker = getattr(season, "injury_tracker", None)
    for g in games:
        for team in (g.home_team, g.away_team):
            t = (getattr(season, "teams", {}) or {}).get(team)
            if t is None:
                continue
            out = set()
            if tracker is not None:
                try:
                    out = set(tracker.get_unavailable_names(team, g.week))
                except Exception:
                    out = set()
            opp = g.away_team if team == g.home_team else g.home_team
            for pl in t.players:
                pos = getattr(pl, "position", "")
                if pos not in SCORING_POSITIONS:
                    continue
                if pl.name in out:
                    continue          # injured and out this week
                rows.append({"pid": getattr(pl, "player_id", pl.name), "name": pl.name, "pos": pos,
                             "team": team, "opp": opp, "ovr": int(getattr(pl, "overall", 50) or 50),
                             "game": f"{g.week}|{g.home_team}|{g.away_team}"})
    means = _pos_means(st, rows)
    for r in rows:
        base = means.get(r["pos"], DEFAULT_POS.get(r["pos"], 6.0)) * (r["ovr"] / 70.0) ** 2
        h = st["hist"].get(r["pid"], [0.0, 0])
        r["games"] = h[1]
        r["avg"] = round(h[0] / h[1], 1) if h[1] else None
        r["proj"] = round((h[0] + PRIOR_GAMES * base) / (h[1] + PRIOR_GAMES), 1)
    # Salaries: the best projection at each position costs most.
    for r in rows:
        r["salary"] = int(min(11_000, max(3_000, round(2_600 + r["proj"] * 330, -2))))
    rows.sort(key=lambda r: -r["proj"])
    return rows


def slot_ok(slot: str, pos: str) -> bool:
    return any(s == slot and pos in ps for s, _, ps in SLOTS)


def add(draft: Dict[str, Dict], player: Dict) -> str:
    if any(p["pid"] == player["pid"] for p in draft.values()):
        raise ValueError(f"{player['name']} is already in your lineup.")
    for s, _, ps in SLOTS:
        if s not in draft and player["pos"] in ps and s != "FLEX":
            draft[s] = player
            return s
    if "FLEX" not in draft and slot_ok("FLEX", player["pos"]):
        draft["FLEX"] = player
        return "FLEX"
    raise ValueError(f"No open slot takes a {player['pos']}. Remove a player from a slot that fits her, then add her again.")


def salary(draft: Dict[str, Dict]) -> int:
    return sum(p["salary"] for p in draft.values())


def ai_field(week: int, contest: str, players: List[Dict], n: int, seed: int) -> List[Dict]:
    """The AI managers' lineups: greedy by value with a taste of their own."""
    rng = random.Random(zlib.crc32(f"{seed}|{week}|{contest}".encode()))
    out = []
    for i in range(n):
        taste = {p["pid"]: p["proj"] * rng.uniform(0.7, 1.3) for p in players}
        order = sorted(players, key=lambda p: -taste[p["pid"]] / (p["salary"] / 1000) ** rng.uniform(0.3, 1.0))
        lineup: Dict[str, Dict] = {}
        spent = 0
        for p in order:
            if len(lineup) == len(SLOTS):
                break
            open_slots = len(SLOTS) - len(lineup)
            if spent + p["salary"] + (open_slots - 1) * 3_000 > CAP:
                continue
            try:
                add(lineup, p)
                spent += p["salary"]
            except ValueError:
                continue
        out.append({"manager": f"AI manager {i + 1}", "lineup": {s: lineup[s]["pid"] for s in lineup},
                    "names": {s: lineup[s]["name"] for s in lineup}})
    return out


def contest_field(sess: Dict, week: int, players: List[Dict], seed: int) -> Dict[str, Dict]:
    st = state(sess)
    wk = st["contests"].setdefault(str(week), {})
    for key, name, fee, size in CONTESTS:
        if key not in wk:
            wk[key] = {"key": key, "name": name, "fee": fee, "size": size,
                       "ai": ai_field(week, key, players, size - 1, seed), "settled": False}
    return wk


def payouts(fee: int, size: int) -> List[int]:
    pot = fee * size * (1 - RAKE)
    paid = max(1, int(size * PAID_SHARE))
    w = [1 / (i + 1) ** 1.1 for i in range(paid)]
    z = sum(w)
    return [int(pot * x / z) for x in w]


def settle_week(session_id: str, sess: Dict, season, week: int, games: List,
                user_id: str = "default") -> List[Dict]:
    """Score every lineup once all the week's games are final and pay out."""
    if any(not g.completed for g in games) or not games:
        return []
    st = state(sess)
    scores: Dict[str, Tuple[float, Dict]] = {}
    for g in games:
        fr = g.full_result or {}
        for side in ("home", "away"):
            for row in (fr.get("player_stats") or {}).get(side) or []:
                if row.get("player_id"):
                    scores[row["player_id"]] = (points(row), row)
    out = []
    wk = st["contests"].get(str(week), {})
    for e in dq_account.entries(session_id, user_id, week=week, status="open"):
        c = wk.get(e["contest"])
        if c is None:
            continue
        def total(lineup_ids):
            return round(sum(scores.get(pid, (0.0, None))[0] for pid in lineup_ids), 2)
        mine = total([p["pid"] for p in e["lineup"]])
        field = [(total(a["lineup"].values()), a["manager"]) for a in c["ai"]]
        field.append((mine, "You"))
        field.sort(key=lambda x: -x[0])
        place = 1 + sum(1 for s, _ in field if s > mine)
        pays = payouts(c["fee"], c["size"])
        payout = pays[place - 1] if place <= len(pays) else 0
        lineup = [dict(p, points=scores.get(p["pid"], (0.0, None))[0],
                       played=p["pid"] in scores) for p in e["lineup"]]
        dq_account.settle_entry(e["id"], mine, place, len(field), payout, lineup, user_id)
        c["standings"] = [{"name": n, "points": s} for s, n in field]
        c["settled"] = True
        out.append({"entry": e["id"], "points": mine, "place": place, "payout": payout})
    for c in wk.values():
        if not c.get("standings"):
            c["standings"] = sorted(({"name": a["manager"],
                                      "points": round(sum(scores.get(pid, (0.0, None))[0]
                                                          for pid in a["lineup"].values()), 2)}
                                     for a in c["ai"]), key=lambda x: -x["points"])
    return out
