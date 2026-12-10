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
field is paid, more at the top. Two high stakes contests pay one winner and
keep 5 percent: the Whale Bowl (ten entries) and the Boss Battle (you
against the Sharp, the AI's best projected lineup).
"""
from __future__ import annotations

import math
import random
import zlib
from typing import Dict, List, Optional, Tuple

from engine import dq_account

CAP = 50_000
SCORING_VERSION = 3   # 2: the game's own points for every scoring play; 3: big plays counted
SLOTS = (("ZB", "Zeroback", ("Zeroback",)),
         ("VP", "Viper", ("Viper",)),
         ("FL1", "Flanker", ("Halfback", "Wingback", "Slotback")),
         ("FL2", "Flanker", ("Halfback", "Wingback", "Slotback")),
         ("END", "Upback or Split End", ("Upback", "Split End")),
         ("FLEX", "Flex", ("Zeroback", "Viper", "Halfback", "Wingback", "Slotback", "Upback", "Split End")),
         ("D1", "Defender", ("Wide Monitor", "Rover", "Keeper", "Defensive Line")),
         ("D2", "Defender", ("Wide Monitor", "Rover", "Keeper", "Defensive Line")))
SCORING_POSITIONS = tuple(sorted({p for _, _, ps in SLOTS for p in ps}))
CONTESTS = (("main", "Main Slate", 25_000, 50), ("high", "High Roller", 250_000, 20),
            ("whale", "Whale Bowl", 1_000_000, 10), ("boss", "Boss Battle", 500_000, 2))
RAKE = 0.12
PAID_SHARE = 0.20
#: Winner take all contests: the house's cut. ₳1M x 10 pays ₳9.5M; ₳500K x 2 pays ₳950K.
WINNER_TAKE_ALL = {"whale": 0.05, "boss": 0.05}
SHARP = "The Sharp (AI)"
#: Scoring plays worth 5 or more, at their fantasy value: touchdowns,
#: discounts, snap kicks and free kicks.
BIG_PLAYS = (("tds", 9), ("discounts", 6), ("dk_made", 5), ("free_kicks_made", 5))
#: Big Play Upside: at least this share of a player's points from big plays,
#: and about a snap kick's worth of them a game (about 1 in 20 of the pool).
BIG_SHARE = 0.45
BIG_FLOOR = 4.5
LEGEND = "TD 9 • DISC 6 • KICK 5 • FG 3 • BELL 0.5"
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
                    h = st["hist"].setdefault(pid, [0.0, 0, 0.0])
                    if len(h) < 3:
                        h.append(0.0)
                    h[0] += points(row)
                    h[1] += 1
                    h[2] += sum(float(row.get(k, 0) or 0) * w for k, w in BIG_PLAYS)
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
    # Big Play Upside: players whose points lean on big plays (boom or bust),
    # with two games on record.
    for r in rows:
        h = st["hist"].get(r["pid"]) or []
        big = h[2] / h[1] if len(h) > 2 and h[1] >= 2 else 0.0
        r["big_rate"] = round(big, 1)
        r["big"] = big >= BIG_FLOOR and h[0] > 0 and h[2] / h[0] >= BIG_SHARE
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


def sharp_lineup(players: List[Dict]) -> Dict[str, Dict]:
    """The best projected lineup under the cap: filled by projection, then
    improved one swap at a time until no swap helps."""
    lineup: Dict[str, Dict] = {}
    spent = 0
    for p in sorted(players, key=lambda p: -p["proj"] / (p["salary"] / 1000) ** 0.5):
        if len(lineup) == len(SLOTS):
            break
        if spent + p["salary"] + (len(SLOTS) - len(lineup) - 1) * 3_000 > CAP:
            continue
        try:
            add(lineup, p)
            spent += p["salary"]
        except ValueError:
            continue
    for _ in range(40):
        better = False
        used = {p["pid"] for p in lineup.values()}
        for slot in list(lineup):
            cur = lineup[slot]
            room = CAP - salary(lineup) + cur["salary"]
            best = max((p for p in players if p["pid"] not in used and slot_ok(slot, p["pos"])
                        and p["salary"] <= room and p["proj"] > cur["proj"]),
                       key=lambda p: p["proj"], default=None)
            if best is not None:
                lineup[slot] = best
                used = {p["pid"] for p in lineup.values()}
                better = True
        if not better:
            break
    return lineup


MIN_SALARY = 3_000


def fits(draft: Dict[str, Dict], slot: str, player: Dict, players_left: int = 0) -> bool:
    """Whether a player can take an open slot and still leave the cheapest
    salary for every other open slot."""
    room = CAP - salary(draft) - players_left * MIN_SALARY
    return slot not in draft and slot_ok(slot, player["pos"]) and player["salary"] <= room


def fill(draft: Dict[str, Dict], players: List[Dict], mode: str = "best",
         seed: Optional[int] = None) -> List[str]:
    """Fill every open slot under the cap and keep the players already in the
    lineup. "best" takes the highest projections the money allows; "quick"
    is a quick pick: a random lineup that leans toward better players, like
    a lottery ticket. Returns the slots it filled."""
    rng = random.Random(seed)
    used = {p["pid"] for p in draft.values()}
    # Fixed slots first, then the Flex, which takes almost anyone.
    order = [s for s, _, _ in SLOTS if s not in draft and s != "FLEX"]
    if "FLEX" not in draft:
        order.append("FLEX")
    filled: List[str] = []
    for i, slot in enumerate(order):
        left = len(order) - i - 1
        cands = [p for p in players if p["pid"] not in used and fits(draft, slot, p, left)]
        if not cands:
            for s in filled:
                draft.pop(s, None)
            raise ValueError("No players fit the open slots under the cap. Remove a high salary player and try again.")
        if mode == "quick":
            weights = [max(0.5, p["proj"]) ** 2 for p in cands]
            pick = rng.choices(cands, weights=weights, k=1)[0]
        else:
            # Spend evenly: aim each slot at its share of what is left.
            share = (CAP - salary(draft)) / (left + 1)
            pick = max(cands, key=lambda p: (p["proj"] if p["salary"] <= share * 1.25 else p["proj"] * 0.6,
                                              -p["salary"]))
        draft[slot] = pick
        used.add(pick["pid"])
        filled.append(slot)
    if mode != "quick":
        # Upgrade the filled slots one swap at a time while money allows.
        for _ in range(40):
            better = False
            for slot in filled:
                cur = draft[slot]
                room = CAP - salary(draft) + cur["salary"]
                best = max((p for p in players if p["pid"] not in used and slot_ok(slot, p["pos"])
                            and p["salary"] <= room and p["proj"] > cur["proj"]),
                           key=lambda p: p["proj"], default=None)
                if best is not None:
                    used.discard(cur["pid"])
                    draft[slot] = best
                    used.add(best["pid"])
                    better = True
            if not better:
                break
    return filled


def contest_field(sess: Dict, week: int, players: List[Dict], seed: int) -> Dict[str, Dict]:
    st = state(sess)
    wk = st["contests"].setdefault(str(week), {})
    for key, name, fee, size in CONTESTS:
        if key not in wk:
            if key == "boss":
                sharp = sharp_lineup(players)
                ai = [{"manager": SHARP, "lineup": {s: p["pid"] for s, p in sharp.items()},
                       "names": {s: p["name"] for s, p in sharp.items()},
                       "proj": round(sum(p["proj"] for p in sharp.values()), 1)}]
            else:
                ai = ai_field(week, key, players, size - 1, seed)
            wk[key] = {"key": key, "name": name, "fee": fee, "size": size, "ai": ai, "settled": False}
    return wk


def payouts(fee: int, size: int, key: str = "") -> List[int]:
    if key in WINNER_TAKE_ALL:
        return [int(fee * size * (1 - WINNER_TAKE_ALL[key]))]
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
        pays = payouts(c["fee"], c["size"], c.get("key", ""))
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
