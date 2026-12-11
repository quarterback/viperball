"""Biscuit's other games: Pick 'em, Survivor, Bracket and Best ball.

Pick 'em is higher or lower on player stat lines with a fixed payout table,
played against the house. Survivor, Bracket and Best ball are pools against
AI managers, labeled as AI, with an entry fee, a prize pool and a house cut.

Each game keeps its state in the season's session (so it is saved with the
season) and its money in the account's entries table (so results outlive
the season). Nothing here touches a team, a player or a program's budgets.
"""
from __future__ import annotations

import math
import random
import zlib
from types import SimpleNamespace
from typing import Dict, List, Optional, Tuple

from engine import dq_account, dq_fantasy
from engine.dq_book import DEFENSE, OFFENSE, all_games

#: Entry kinds kept in the entries table, and their names in Activity.
GAME_NAMES = dq_account.GAME_NAMES


def state(sess: Dict) -> Dict:
    st = sess.get("dq_games")
    if not isinstance(st, dict):
        st = {"pickem": {}, "survivor": {}, "bracket": {}, "bestball": {}}
        sess["dq_games"] = st
    for k in GAME_NAMES:
        st.setdefault(k, {})
    return st


def _rng(*parts) -> random.Random:
    return random.Random(zlib.crc32("|".join(str(p) for p in parts).encode()))


def team_rating(season, team: str) -> float:
    """A team's roster quality: the average overall of its best 22 players."""
    t = (getattr(season, "teams", {}) or {}).get(team)
    if t is None or not getattr(t, "players", None):
        return 60.0
    vals = sorted((float(getattr(p, "overall", 60) or 60) for p in t.players), reverse=True)[:22]
    return sum(vals) / max(1, len(vals))


def regular_weeks(season) -> List[int]:
    return sorted({g.week for g in (getattr(season, "schedule", []) or []) if g.week < 900})


def next_regular_week(season) -> Optional[int]:
    """The first regular season week with a game still to play."""
    pending = [g.week for g in (getattr(season, "schedule", []) or [])
               if g.week < 900 and not g.completed and g.home_team and g.away_team]
    return min(pending) if pending else None


def week_games(season, week: int) -> List:
    return [g for g in all_games(season) if g.week == week and g.home_team and g.away_team]


def winner(g) -> Optional[str]:
    if not g.completed or g.home_score is None:
        return None
    if float(g.home_score) == float(g.away_score):
        return None
    return g.home_team if float(g.home_score) > float(g.away_score) else g.away_team


def _row(g, pid: str) -> Optional[Dict]:
    for side in ("home", "away"):
        for row in ((g.full_result or {}).get("player_stats") or {}).get(side) or []:
            if row.get("player_id") == pid:
                return row
    return None


def _played(row: Optional[Dict]) -> bool:
    return bool(row) and bool(row.get("offensive_snaps") or row.get("defensive_snaps"))


def pool_payouts(fee: int, size: int, rake: float, shares: Tuple[float, ...]) -> List[int]:
    pot = fee * size * (1 - rake)
    return [int(pot * s) for s in shares]


# ── Pick 'em ─────────────────────────────────────────────────────────────────

#: Stats you can pick, as (key, label, short label).
PICKEM_STATS = (("fpts", "Fantasy points", "FPTS"), ("apy", "All purpose yards", "Yds"),
                ("kpy", "Kick pass yards", "KP yds"), ("tackles", "Tackles", "Tkl"))
STAT_LABEL = {k: v for k, v, _ in PICKEM_STATS}
STAT_SHORT = {k: s for k, _, s in PICKEM_STATS}
#: Fixed payouts by number of picks: Power pays only when every pick wins;
#: Flex pays by how many miss (0, 1, 2). Stake included.
POWER = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}
FLEX = {3: (3.0, 1.0), 4: (6.0, 1.5), 5: (10.0, 2.0, 0.4), 6: (25.0, 2.0, 0.4)}
MIN_PICKS, MAX_PICKS = 2, 6
PICKEM_LIMIT = 100_000


def _half(x: float) -> float:
    """A line on a half point, so a pick never ties."""
    return math.floor(max(0.0, x)) + 0.5


def pickem_lines(sess: Dict, season, book, week: int, games: List) -> List[Dict]:
    """This week's lines. They are posted once a week and keep their numbers
    until the week is played. Fantasy points come from the fantasy
    projection; yards, kick pass yards and tackles from the book's own read
    of each player (she needs one game on record, and for kick pass yards she
    must have thrown: Book.throws)."""
    st = state(sess)["pickem"]
    posted = st.setdefault("lines", {})
    wk = str(week)
    if wk in posted:
        return posted[wk]
    pool = dq_fantasy.pool(sess, season, games)
    by_team: Dict[str, List[Dict]] = {}
    for p in pool:
        by_team.setdefault(p["team"], []).append(p)
    seen = getattr(book, "players", {}) or {}
    lines: List[Dict] = []

    def add(p, stat, line):
        lines.append({"id": f"{week}|{p['pid']}|{stat}", "pid": p["pid"], "name": p["name"], "pos": p["pos"],
                      "team": p["team"], "opp": p["opp"], "game": p["game"], "stat": stat,
                      "line": line, "proj": p["proj"]})

    for team, ps in by_team.items():
        ps = sorted(ps, key=lambda p: -p["proj"])
        for p in ps[:3]:
            add(p, "fpts", _half(p["proj"]))
        known = [p for p in ps if p["pid"] in seen and seen[p["pid"]].get("n", 0) >= 1]
        off = [p for p in known if p["pos"] in OFFENSE]
        dfn = [p for p in known if p["pos"] in DEFENSE]
        for p in sorted([p for p in off if book.regular(p["pid"], "apy")],
                        key=lambda p: -book.player_mean(p["pid"], "apy")[0])[:2]:
            mu = book.player_mean(p["pid"], "apy")[0]
            if mu >= 20:
                add(p, "apy", _half(mu))
        passers = sorted([p for p in off if book.throws(p["pid"])],
                         key=lambda p: -book.player_mean(p["pid"], "kpy")[0])[:1]
        for p in passers:
            mu = book.player_mean(p["pid"], "kpy")[0]
            if mu >= 25:
                add(p, "kpy", _half(mu))
        for p in sorted([p for p in dfn if book.regular(p["pid"], "tackles")],
                        key=lambda p: -book.player_mean(p["pid"], "tackles")[0])[:1]:
            mu = book.player_mean(p["pid"], "tackles")[0]
            if mu >= 2:
                add(p, "tackles", _half(mu))
    order = {k: i for i, (k, _, _) in enumerate(PICKEM_STATS)}
    lines.sort(key=lambda l: (order[l["stat"]], -l["proj"]))
    posted[wk] = lines
    return lines


def pickem_payout(n: int, mode: str) -> Tuple[float, ...]:
    """What an entry pays: (all win, one miss, two misses)."""
    if mode == "flex" and n in FLEX:
        return FLEX[n]
    return (POWER.get(n, 0.0),)


def break_even(n: int, mode: str = "power") -> float:
    """The chance each pick must win for an entry to break even."""
    pays = pickem_payout(n, mode)
    lo, hi = 0.0, 1.0
    for _ in range(50):
        p = (lo + hi) / 2
        ev = sum(m * math.comb(n, k) * p ** (n - k) * (1 - p) ** k for k, m in enumerate(pays))
        lo, hi = (p, hi) if ev < 1 else (lo, p)
    return round(hi, 3)


def check_picks(lines: List[Dict], picks: List[Tuple[str, str]], mode: str) -> List[Dict]:
    by_id = {l["id"]: l for l in lines}
    chosen = []
    for lid, side in picks:
        l = by_id.get(lid)
        if l is None:
            raise ValueError("A pick on your entry is no longer posted. Remove it and choose from this week's lines.")
        if side not in ("higher", "lower"):
            raise ValueError("Choose Higher or Lower for each pick.")
        chosen.append(dict(l, side=side))
    n = len(chosen)
    if n < MIN_PICKS:
        raise ValueError(f"An entry needs at least {MIN_PICKS} picks. Add another player.")
    if n > MAX_PICKS:
        raise ValueError(f"An entry can have at most {MAX_PICKS} picks. Remove {n - MAX_PICKS}.")
    pids = [c["pid"] for c in chosen]
    if len(set(pids)) != len(pids):
        raise ValueError("Each player can appear once on an entry. Keep one pick for her.")
    if len({c["team"] for c in chosen}) < 2:
        raise ValueError("Picks must come from at least two teams. Add a player from another team.")
    if mode == "flex" and n < 3:
        raise ValueError("Flex needs 3 or more picks. Add a pick, or play it as Power.")
    return chosen


def pickem_enter(session_id: str, sess: Dict, season, book, week: int, games: List,
                 picks: List[Tuple[str, str]], mode: str, stake: int, user_id: str = "default") -> int:
    if mode not in ("power", "flex"):
        raise ValueError("Choose Power or Flex.")
    lines = pickem_lines(sess, season, book, week, games)
    chosen = check_picks(lines, picks, mode)
    for c in chosen:
        g = next((g for g in games if f"{g.week}|{g.home_team}|{g.away_team}" == c["game"]), None)
        if g is None or g.completed:
            raise ValueError(f"{c['name']}'s game is over. Picks close at kickoff.")
    stake = int(stake)
    cap = int(PICKEM_LIMIT * dq_account.status(user_id)["mult"])
    if stake <= 0:
        raise ValueError("Enter an amount of ₳1 or more.")
    if stake > cap:
        raise ValueError(f"The most you can enter at your status is {dq_account.bucks(cap)}. Lower the amount.")
    entry = [{"name": c["name"], "team": c["team"], "opp": c["opp"], "pid": c["pid"], "stat": c["stat"],
              "line": c["line"], "side": c["side"], "game": c["game"], "id": c["id"]} for c in chosen]
    eid = dq_account.enter_contest(session_id, getattr(season, "name", "Season"), week, "pickem", stake,
                                   {"mode": mode, "picks": entry}, user_id, unique=False)
    dq_account.log("pickem_entry", session_id, {"week": week, "picks": len(entry), "mode": mode, "stake": stake})
    return eid


def _stat_value(row: Dict, stat: str) -> float:
    if stat == "fpts":
        return dq_fantasy.points(row)
    return float(row.get({"apy": "all_purpose_yards", "kpy": "kick_pass_passing_yards",
                          "tackles": "tackles"}[stat], 0) or 0)


def pickem_settle(session_id: str, season, user_id: str = "default") -> List[Dict]:
    games = {f"{g.week}|{g.home_team}|{g.away_team}": g for g in all_games(season)}
    out = []
    for e in dq_account.entries(session_id, user_id, status="open"):
        if e["contest"] != "pickem":
            continue
        picks = e["lineup"]["picks"]
        mode = e["lineup"]["mode"]
        gs = [games.get(p["game"]) for p in picks]
        if any(g is not None and not g.completed for g in gs):
            continue
        for p, g in zip(picks, gs):
            row = _row(g, p["pid"]) if g is not None else None
            if not _played(row):
                p["result"], p["value"] = "void", None
                continue
            v = _stat_value(row, p["stat"])
            p["value"] = round(v, 1)
            p["result"] = "won" if (v > p["line"]) == (p["side"] == "higher") else "lost"
        live = [p for p in picks if p["result"] != "void"]
        misses = sum(1 for p in live if p["result"] == "lost")
        n = len(live)
        if n < 2:
            payout, paid_as = e["fee"], "refund"
        else:
            if mode == "flex" and n < 3:
                mode_now = "power"
            else:
                mode_now = mode
            pays = pickem_payout(n, mode_now)
            mult = pays[misses] if misses < len(pays) else 0.0
            payout, paid_as = int(round(e["fee"] * mult)), f"{n}-pick {mode_now}"
        lineup = {"mode": mode, "picks": picks, "paid_as": paid_as}
        dq_account.settle_entry(e["id"], n - misses, 0, n, payout, lineup, user_id)
        out.append({"entry": e["id"], "payout": payout})
    return out


# ── Survivor ─────────────────────────────────────────────────────────────────

SURVIVOR_FEE = 50_000
SURVIVOR_FIELD = 50          # you and 49 AI managers
SURVIVOR_RAKE = 0.10


def _survivor_choice(season, week: int, used: List[str], seed: str, noise: float) -> Optional[str]:
    """A pick for a week: the team with the biggest roster edge over its
    opponent that hasn't been used, with a manager's own taste mixed in. It
    reads only rosters, never results."""
    rng = _rng(seed, week)
    best, best_v = None, -1e9
    for g in week_games(season, week):
        for team, opp, home in ((g.home_team, g.away_team, True), (g.away_team, g.home_team, False)):
            if team in used:
                continue
            v = team_rating(season, team) - team_rating(season, opp) + (1.0 if home else 0.0) + rng.gauss(0, noise)
            if v > best_v:
                best, best_v = team, v
    return best


def survivor_pool(sess: Dict) -> Optional[Dict]:
    st = state(sess)["survivor"]
    return st.get("pool")


def survivor_join(session_id: str, sess: Dict, season, user_id: str = "default") -> Dict:
    st = state(sess)["survivor"]
    pool = st.get("pool")
    if pool and not pool.get("settled"):
        raise ValueError("You're already in this season's survivor pool.")
    start = next_regular_week(season)
    if start is None:
        raise ValueError("The regular season is over. Survivor opens again next season.")
    eid = dq_account.enter_contest(session_id, getattr(season, "name", "Season"), start, "survivor",
                                   SURVIVOR_FEE, {"start": start, "picks": {}}, user_id, unique=False)
    pool = {"start": start, "entry": eid, "you": {"picks": {}, "out": None, "auto": []},
            "ai": [{"name": f"AI manager {i + 1}", "picks": {}, "out": None,
                    "noise": round(_rng(session_id, "surv", i).uniform(1.0, 6.0), 2)}
                   for i in range(SURVIVOR_FIELD - 1)],
            "done": [], "settled": False}
    st["pool"] = pool
    dq_account.log("survivor_entry", session_id, {"start": start, "fee": SURVIVOR_FEE})
    return pool


def survivor_pick(sess: Dict, season, team: str) -> str:
    pool = survivor_pool(sess)
    if not pool or pool.get("settled"):
        raise ValueError("Join the survivor pool first.")
    if pool["you"]["out"]:
        raise ValueError("You're out of this pool. Your picks are locked.")
    week = next_regular_week(season)
    if week is None:
        raise ValueError("The regular season is over.")
    if team in pool["you"]["picks"].values() and pool["you"]["picks"].get(str(week)) != team:
        raise ValueError(f"You already used {team}. Each team can be picked once.")
    if not any(team in (g.home_team, g.away_team) for g in week_games(season, week)):
        raise ValueError(f"{team} doesn't play in week {week}. Pick a team that does.")
    pool["you"]["picks"][str(week)] = team
    return f"Week {week} pick saved: {team}"


def survivor_settle(session_id: str, sess: Dict, season, user_id: str = "default") -> List[Dict]:
    pool = survivor_pool(sess)
    if not pool or pool.get("settled"):
        return []
    weeks = [w for w in regular_weeks(season) if w >= pool["start"] and str(w) not in pool["done"]]
    managers = [("you", pool["you"])] + [(m["name"], m) for m in pool["ai"]]
    for w in weeks:
        games = week_games(season, w)
        if not games or any(not g.completed for g in games):
            break
        alive = [(n, m) for n, m in managers if not m["out"]]
        if len(alive) <= 1 and w > pool["start"]:
            break
        for name, m in alive:
            pick = m["picks"].get(str(w))
            if not pick:
                noise = 0.5 if name == "you" else m["noise"]
                pick = _survivor_choice(season, w, list(m["picks"].values()), f"{session_id}|{name}", noise)
                m["picks"][str(w)] = pick
                if name == "you":
                    pool["you"]["auto"].append(str(w))
            g = next((g for g in games if pick in (g.home_team, g.away_team)), None)
            if g is None or winner(g) != pick:
                m["out"] = w
        pool["done"].append(str(w))
        still = [m for _, m in managers if not m["out"]]
        if len(still) <= 1:
            break
    alive = [(n, m) for n, m in managers if not m["out"]]
    season_over = next_regular_week(season) is None
    if not (len(alive) <= 1 or season_over):
        return []
    if not pool["done"]:
        return []
    if alive:
        winners = [n for n, _ in alive]
    else:
        last = max(m["out"] for _, m in managers)
        winners = [n for n, m in managers if m["out"] == last]
    pot = pool_payouts(SURVIVOR_FEE, SURVIVOR_FIELD, SURVIVOR_RAKE, (1.0,))[0]
    share = pot // len(winners)
    payout = share if "you" in winners else 0
    weeks_lasted = len([w for w in pool["done"] if not pool["you"]["out"] or int(w) <= pool["you"]["out"]])
    lineup = {"start": pool["start"], "picks": pool["you"]["picks"], "out": pool["you"]["out"],
              "winners": len(winners), "auto": pool["you"]["auto"]}
    place = 1 if "you" in winners else 1 + sum(1 for _, m in managers if not m["out"] or (m["out"] or 0) > (pool["you"]["out"] or 0))
    dq_account.settle_entry(pool["entry"], weeks_lasted, place, SURVIVOR_FIELD, payout, lineup, user_id)
    pool["settled"] = True
    pool["winners"] = winners
    pool["share"] = share
    return [{"entry": pool["entry"], "payout": payout}]


# ── Bracket ─────────────────────────────────────────────────────────────────

BRACKET_FEE = 25_000
BRACKET_FIELD = 30            # you and 29 AI managers
BRACKET_RAKE = 0.10
BRACKET_SHARES = (0.5, 0.3, 0.2)
ROUND_WEEKS = {1: [1000], 2: [999, 1000], 3: [998, 999, 1000], 4: [997, 998, 999, 1000],
               5: [996, 997, 998, 999, 1000]}


def bracket_shape(size: int) -> List[Dict]:
    """The rounds of a playoff field, in the season's own pairing order. A
    side is ("s", seed index) or ("w", round, game) for a winner."""
    s = lambda i: ("s", i)
    w = lambda r, m: ("w", r, m)
    semis = lambda r: [(w(r, 0), w(r, 3)), (w(r, 1), w(r, 2))]
    final = lambda r: [(w(r, 0), w(r, 1))]
    if size == 4:
        rounds = [[(s(0), s(3)), (s(1), s(2))], final(0)]
    elif size == 8:
        rounds = [[(s(i), s(7 - i)) for i in range(4)], semis(0), final(1)]
    elif size == 12:
        rounds = [[(s(4 + i), s(11 - i)) for i in range(4)],
                  [(s(0), w(0, 3)), (s(1), w(0, 2)), (s(2), w(0, 1)), (s(3), w(0, 0))], semis(1), final(2)]
    elif size == 16:
        rounds = [[(s(i), s(15 - i)) for i in range(8)], [(w(0, i), w(0, 7 - i)) for i in range(4)],
                  semis(1), final(2)]
    elif size == 24:
        rounds = [[(s(8 + i), s(23 - i)) for i in range(8)], [(s(i), w(0, 7 - i)) for i in range(8)],
                  [(w(1, i), w(1, 7 - i)) for i in range(4)], semis(2), final(3)]
    elif size == 32:
        rounds = [[(s(i), s(31 - i)) for i in range(16)], [(w(0, i), w(0, 15 - i)) for i in range(8)],
                  [(w(1, i), w(1, 7 - i)) for i in range(4)], semis(2), final(3)]
    else:
        return []
    weeks = ROUND_WEEKS[len(rounds)]
    names = {1000: "Championship", 999: "Semifinals", 998: "Quarterfinals", 997: "Octofinals", 996: "First round"}
    if size == 12:
        names[997] = "First round"
    out = []
    for i, ms in enumerate(rounds):
        out.append({"round": i, "week": weeks[i], "name": names[weeks[i]], "points": 10 * 2 ** i, "games": ms})
    return out


def bracket_open(season) -> Tuple[List[str], bool]:
    """The seeds, and whether picks are still open (no playoff game played)."""
    field = []
    try:
        field = [r["team_name"] for r in season.postseason_field()] if getattr(season, "_postseason_announced", False) else []
    except Exception:
        field = []
    played = any(g.completed for g in (getattr(season, "playoff_bracket", []) or []))
    return field, bool(field) and not played and len(field) in ROUND_WEEKS_SIZES


ROUND_WEEKS_SIZES = (4, 8, 12, 16, 24, 32)


def bracket_matchups(seeds: List[str], picks: Dict[str, str]) -> List[Dict]:
    """Each round's games as the picks so far make them."""
    shape = bracket_shape(len(seeds))
    out = []
    for rd in shape:
        games = []
        for m, (a, b) in enumerate(rd["games"]):
            def team(side):
                if side[0] == "s":
                    return seeds[side[1]]
                return picks.get(f"{side[1]}|{side[2]}")
            ta, tb = team(a), team(b)
            games.append({"key": f"{rd['round']}|{m}", "a": ta, "b": tb,
                          "seed_a": seeds.index(ta) + 1 if ta in seeds else None,
                          "seed_b": seeds.index(tb) + 1 if tb in seeds else None,
                          "pick": picks.get(f"{rd['round']}|{m}")})
        out.append(dict(rd, matchups=games))
    return out


def clean_picks(seeds: List[str], picks: Dict[str, str]) -> Dict[str, str]:
    """Drop picks whose team no longer reaches that game."""
    out: Dict[str, str] = {}
    shape = bracket_shape(len(seeds))
    for rd in shape:
        for m, _ in enumerate(rd["games"]):
            key = f"{rd['round']}|{m}"
            cur = bracket_matchups(seeds, out)[rd["round"]]["matchups"][m]
            if picks.get(key) and picks[key] in (cur["a"], cur["b"]):
                out[key] = picks[key]
    return out


def _ai_bracket(season, seeds: List[str], seed: str) -> Dict[str, str]:
    rng = _rng(seed)
    picks: Dict[str, str] = {}
    chalk = rng.uniform(4.0, 9.0)
    for rd in bracket_shape(len(seeds)):
        for m, _ in enumerate(rd["games"]):
            g = bracket_matchups(seeds, picks)[rd["round"]]["matchups"][m]
            a, b = g["a"], g["b"]
            edge = team_rating(season, a) - team_rating(season, b) + 0.6 * ((g["seed_b"] or 0) - (g["seed_a"] or 0))
            p = 1 / (1 + math.exp(-edge / chalk))
            picks[g["key"]] = a if rng.random() < p else b
    return picks


def bracket_state(sess: Dict, season, session_id: str) -> Optional[Dict]:
    seeds, is_open = bracket_open(season)
    st = state(sess)["bracket"]
    if seeds and st.get("seeds") != seeds and not st.get("entry"):
        st.clear()
        st.update({"seeds": seeds, "picks": {}, "entry": None, "ai": None, "settled": False})
    if not st.get("seeds"):
        return None
    st["open"] = is_open
    return st


def bracket_pick(sess: Dict, season, session_id: str, picks: Dict[str, str]) -> None:
    st = bracket_state(sess, season, session_id)
    if not st or not st["open"]:
        raise ValueError("The bracket is closed. It opens when the playoff field is set and closes at the first playoff game.")
    if st.get("entry"):
        raise ValueError("Your bracket is entered and locked.")
    merged = dict(st["picks"])
    merged.update({k: v for k, v in picks.items() if v})
    st["picks"] = clean_picks(st["seeds"], merged)


def bracket_enter(session_id: str, sess: Dict, season, user_id: str = "default") -> int:
    st = bracket_state(sess, season, session_id)
    if not st or not st["open"]:
        raise ValueError("The bracket is closed.")
    if st.get("entry"):
        raise ValueError("You've already entered a bracket this season.")
    need = sum(len(r["games"]) for r in bracket_shape(len(st["seeds"])))
    if len(st["picks"]) < need:
        raise ValueError(f"Pick a winner in every game first. {need - len(st['picks'])} still open.")
    champ = st["picks"].get(f"{len(bracket_shape(len(st['seeds']))) - 1}|0")
    eid = dq_account.enter_contest(session_id, getattr(season, "name", "Season"), 1000, "bracket", BRACKET_FEE,
                                   {"picks": st["picks"], "champion": champ, "seeds": st["seeds"]},
                                   user_id, unique=False)
    st["entry"] = eid
    st["ai"] = [{"name": f"AI manager {i + 1}", "picks": _ai_bracket(season, st["seeds"], f"{session_id}|br|{i}")}
                for i in range(BRACKET_FIELD - 1)]
    dq_account.log("bracket_entry", session_id, {"fee": BRACKET_FEE, "champion": champ})
    return eid


def bracket_results(season, seeds: List[str]) -> Dict[int, set]:
    """The teams that won a game in each round so far."""
    shape = bracket_shape(len(seeds))
    out: Dict[int, set] = {}
    for rd in shape:
        out[rd["round"]] = {winner(g) for g in (getattr(season, "playoff_bracket", []) or [])
                            if g.week == rd["week"] and winner(g)}
    return out


def bracket_score(seeds: List[str], picks: Dict[str, str], results: Dict[int, set]) -> int:
    shape = {rd["round"]: rd for rd in bracket_shape(len(seeds))}
    return sum(shape[int(k.split("|")[0])]["points"] for k, t in picks.items()
               if t in results.get(int(k.split("|")[0]), set()))


def bracket_settle(session_id: str, sess: Dict, season, user_id: str = "default") -> List[Dict]:
    st = state(sess)["bracket"]
    if not st.get("entry") or st.get("settled"):
        return []
    games = getattr(season, "playoff_bracket", []) or []
    final = [g for g in games if g.week == 1000]
    if not final or not all(g.completed for g in final) or not getattr(season, "champion", None):
        return []
    results = bracket_results(season, st["seeds"])
    mine = bracket_score(st["seeds"], st["picks"], results)
    field = [(bracket_score(st["seeds"], a["picks"], results), a["name"]) for a in st["ai"]] + [(mine, "You")]
    field.sort(key=lambda x: -x[0])
    place = 1 + sum(1 for s, _ in field if s > mine)
    pays = pool_payouts(BRACKET_FEE, BRACKET_FIELD, BRACKET_RAKE, BRACKET_SHARES)
    tied = sum(1 for s, _ in field if s == mine)
    # Ties split the places they cover.
    covered = pays[place - 1: place - 1 + tied]
    payout = int(sum(covered) / tied) if covered else 0
    dq_account.settle_entry(st["entry"], mine, place, len(field), payout,
                            {"picks": st["picks"], "champion": st["picks"].get(f"{len(bracket_shape(len(st['seeds']))) - 1}|0"),
                             "seeds": st["seeds"]}, user_id)
    st["settled"] = True
    st["standings"] = [{"name": n, "points": s} for s, n in field]
    return [{"entry": st["entry"], "payout": payout}]


# ── Best ball ───────────────────────────────────────────────────────────────

BESTBALL_FEE = 100_000
BESTBALL_TEAMS = 6           # you and 5 AI managers
BESTBALL_ROUNDS = 12
BESTBALL_RAKE = 0.10
BESTBALL_SHARES = (0.6, 0.25, 0.15)
#: How many of each kind a roster holds: enough to fill every lineup slot
#: with a spare at each.
GROUPS = (("ZB", "Zerobacks", ("Zeroback",), 2), ("VP", "Vipers", ("Viper",), 2),
          ("FL", "Flankers", ("Halfback", "Wingback", "Slotback"), 3),
          ("END", "Upbacks and split ends", ("Upback", "Split End"), 2),
          ("DEF", "Defenders", ("Wide Monitor", "Rover", "Keeper", "Defensive Line"), 3))
GROUP_OF = {pos: g for g, _, ps, _ in GROUPS for pos in ps}
GROUP_MAX = {g: n for g, _, _, n in GROUPS}
GROUP_NAME = {g: n for g, n, _, _ in GROUPS}


def season_players(sess: Dict, season) -> List[Dict]:
    """Every player who can score, with a projection a game."""
    names = sorted((getattr(season, "teams", {}) or {}).keys())
    week = next_regular_week(season) or 1
    fake = [SimpleNamespace(week=week, home_team=t, away_team="") for t in names]
    rows = dq_fantasy.pool(sess, season, fake)
    return rows


def _needs(roster: List[Dict]) -> Dict[str, int]:
    have: Dict[str, int] = {}
    for p in roster:
        have[GROUP_OF[p["pos"]]] = have.get(GROUP_OF[p["pos"]], 0) + 1
    return {g: GROUP_MAX[g] - have.get(g, 0) for g in GROUP_MAX}


def _ai_pick(avail: List[Dict], roster: List[Dict], rng: random.Random) -> Dict:
    need = _needs(roster)
    cands = [p for p in avail if need.get(GROUP_OF[p["pos"]], 0) > 0]
    cands.sort(key=lambda p: -p["proj"] * rng.uniform(0.85, 1.15))
    return cands[0]


def bestball(sess: Dict) -> Optional[Dict]:
    return state(sess)["bestball"].get("league")


def bestball_join(session_id: str, sess: Dict, season, user_id: str = "default") -> Dict:
    st = state(sess)["bestball"]
    lg = st.get("league")
    if lg and not lg.get("settled"):
        raise ValueError("You're already in this season's best ball league.")
    if next_regular_week(season) is None:
        raise ValueError("The regular season is over. Best ball opens again next season.")
    rng = _rng(session_id, "bb", len(st.get("past", [])))
    mine = rng.randrange(BESTBALL_TEAMS)
    managers = [f"AI manager {i + 1}" for i in range(BESTBALL_TEAMS - 1)]
    managers.insert(mine, "You")
    eid = dq_account.enter_contest(session_id, getattr(season, "name", "Season"), next_regular_week(season),
                                   "bestball", BESTBALL_FEE, {"slot": mine + 1}, user_id, unique=False)
    lg = {"entry": eid, "managers": managers, "you": mine, "picks": [], "rosters": {m: [] for m in managers},
          "start": None, "scores": {}, "settled": False}
    st["league"] = lg
    dq_account.log("bestball_entry", session_id, {"fee": BESTBALL_FEE, "slot": mine + 1})
    _bb_run_ai(sess, season, session_id)
    return lg


def _bb_on_clock(lg: Dict) -> Optional[Tuple[int, str]]:
    n = len(lg["picks"])
    if n >= BESTBALL_TEAMS * BESTBALL_ROUNDS:
        return None
    rnd, i = divmod(n, BESTBALL_TEAMS)
    idx = i if rnd % 2 == 0 else BESTBALL_TEAMS - 1 - i
    return n, lg["managers"][idx]


def _bb_take(lg: Dict, mgr: str, p: Dict) -> None:
    n = len(lg["picks"])
    lg["picks"].append({"n": n + 1, "round": n // BESTBALL_TEAMS + 1, "mgr": mgr, "pid": p["pid"],
                        "name": p["name"], "pos": p["pos"], "team": p["team"], "proj": p["proj"]})
    lg["rosters"][mgr].append({"pid": p["pid"], "name": p["name"], "pos": p["pos"], "team": p["team"],
                               "proj": p["proj"]})


def bestball_available(sess: Dict, season) -> List[Dict]:
    lg = bestball(sess)
    taken = {p["pid"] for p in lg["picks"]} if lg else set()
    return [p for p in season_players(sess, season) if p["pid"] not in taken]


def _bb_run_ai(sess: Dict, season, session_id: str) -> None:
    lg = bestball(sess)
    avail = None
    while True:
        oc = _bb_on_clock(lg)
        if oc is None:
            if lg["start"] is None:
                lg["start"] = next_regular_week(season)
            return
        n, mgr = oc
        if mgr == "You":
            return
        if avail is None:
            avail = bestball_available(sess, season)
        p = _ai_pick(avail, lg["rosters"][mgr], _rng(session_id, "bbp", n))
        _bb_take(lg, mgr, p)
        avail = [a for a in avail if a["pid"] != p["pid"]]


def bestball_draft(sess: Dict, season, session_id: str, pid: Optional[str] = None, auto: bool = False) -> str:
    lg = bestball(sess)
    if not lg:
        raise ValueError("Join the best ball league first.")
    oc = _bb_on_clock(lg)
    if oc is None:
        raise ValueError("The draft is over.")
    if oc[1] != "You":
        _bb_run_ai(sess, season, session_id)
        oc = _bb_on_clock(lg)
        if oc is None or oc[1] != "You":
            raise ValueError("It isn't your pick yet.")
    avail = bestball_available(sess, season)
    mine = lg["rosters"]["You"]
    if auto:
        took = []
        while (oc := _bb_on_clock(lg)) is not None:
            if oc[1] == "You":
                p = _ai_pick(avail, mine, _rng(session_id, "bbyou", oc[0]))
                _bb_take(lg, "You", p)
                took.append(p["name"])
                avail = [a for a in avail if a["pid"] != p["pid"]]
            else:
                _bb_run_ai(sess, season, session_id)
                avail = bestball_available(sess, season)
        if lg["start"] is None:
            lg["start"] = next_regular_week(season)
        return f"Drafted {len(took)} players for you. Your roster is set."
    p = next((a for a in avail if a["pid"] == str(pid)), None)
    if p is None:
        raise ValueError("That player is already taken. Choose someone from the list.")
    g = GROUP_OF[p["pos"]]
    if _needs(mine).get(g, 0) <= 0:
        raise ValueError(f"Your roster already has {GROUP_MAX[g]} {GROUP_NAME[g].lower()}, the most it holds. Choose another position.")
    _bb_take(lg, "You", p)
    _bb_run_ai(sess, season, session_id)
    return f"You drafted {p['name']}."


def best_lineup(roster: List[Dict], scores: Dict[str, float]) -> Tuple[float, List[Dict]]:
    """The week's best lineup from a roster, slot by slot (the slot groups
    don't overlap, so the Flex goes last)."""
    used, lineup, total = set(), [], 0.0
    for slot, label, ps in dq_fantasy.SLOTS:
        if slot == "FLEX":
            continue
        best = max((p for p in roster if p["pid"] not in used and p["pos"] in ps),
                   key=lambda p: scores.get(p["pid"], 0.0), default=None)
        if best is not None:
            used.add(best["pid"])
            pts = scores.get(best["pid"], 0.0)
            lineup.append({"slot": slot, "name": best["name"], "points": pts})
            total += pts
    flex = dict((s, ps) for s, _, ps in dq_fantasy.SLOTS)["FLEX"]
    best = max((p for p in roster if p["pid"] not in used and p["pos"] in flex),
               key=lambda p: scores.get(p["pid"], 0.0), default=None)
    if best is not None:
        pts = scores.get(best["pid"], 0.0)
        lineup.append({"slot": "FLEX", "name": best["name"], "points": pts})
        total += pts
    return round(total, 2), lineup


def bestball_standings(lg: Dict) -> List[Dict]:
    rows = []
    for m in lg["managers"]:
        weeks = {w: s[m] for w, s in lg["scores"].items() if m in s}
        rows.append({"name": m, "points": round(sum(weeks.values()), 2), "weeks": len(weeks),
                     "last": weeks[max(weeks, key=int)] if weeks else None})
    rows.sort(key=lambda r: -r["points"])
    return rows


def bestball_settle(session_id: str, sess: Dict, season, user_id: str = "default") -> List[Dict]:
    lg = bestball(sess)
    if not lg or lg.get("settled") or lg.get("start") is None:
        return []
    for w in regular_weeks(season):
        if w < lg["start"] or str(w) in lg["scores"]:
            continue
        games = week_games(season, w)
        if not games or any(not g.completed for g in games):
            break
        scores: Dict[str, float] = {}
        for g in games:
            for side in ("home", "away"):
                for row in ((g.full_result or {}).get("player_stats") or {}).get(side) or []:
                    if row.get("player_id") and _played(row):
                        scores[row["player_id"]] = dq_fantasy.points(row)
        lg["scores"][str(w)] = {m: best_lineup(lg["rosters"][m], scores)[0] for m in lg["managers"]}
        lg.setdefault("lineups", {})[str(w)] = best_lineup(lg["rosters"]["You"], scores)[1]
    if next_regular_week(season) is not None or not lg["scores"]:
        return []
    table = bestball_standings(lg)
    mine = next(r for r in table if r["name"] == "You")
    place = 1 + sum(1 for r in table if r["points"] > mine["points"])
    pays = pool_payouts(BESTBALL_FEE, BESTBALL_TEAMS, BESTBALL_RAKE, BESTBALL_SHARES)
    payout = pays[place - 1] if place <= len(pays) else 0
    dq_account.settle_entry(lg["entry"], mine["points"], place, BESTBALL_TEAMS, payout,
                            {"roster": lg["rosters"]["You"], "weeks": len(lg["scores"])}, user_id)
    lg["settled"] = True
    return [{"entry": lg["entry"], "payout": payout}]


# ── Settling and Activity ───────────────────────────────────────────────────

def settle(session_id: str, sess: Dict, season, user_id: str = "default") -> List[Dict]:
    out = pickem_settle(session_id, season, user_id)
    if sess.get("dq_games"):
        out += survivor_settle(session_id, sess, season, user_id)
        out += bracket_settle(session_id, sess, season, user_id)
        out += bestball_settle(session_id, sess, season, user_id)
    return out


def describe(e: Dict) -> Dict:
    """A title and one line of detail for an entry in Activity."""
    k, L = e["contest"], e["lineup"]
    if k == "pickem":
        picks = L.get("picks", [])
        title = f"{len(picks)}-pick {L.get('mode', 'power').capitalize()}"
        items = [f"{p['name']} {p['side']} {p['line']:g} {STAT_SHORT.get(p['stat'], p['stat'])}"
                 + (f" ({p['value']:g})" if p.get("value") is not None else "") for p in picks]
        return {"title": f"Pick 'em, {title}", "items": items, "picks": picks}
    if k == "survivor":
        picks = L.get("picks", {})
        items = [f"Week {w}: {t}" for w, t in sorted(picks.items(), key=lambda x: int(x[0]))]
        return {"title": f"Survivor from week {L.get('start', e['week'])}", "items": items}
    if k == "bracket":
        return {"title": "Bracket challenge", "items": [f"Champion pick: {L.get('champion') or 'none'}"]}
    if k == "bestball":
        roster = L.get("roster") or []
        return {"title": "Best ball league", "items": [p["name"] for p in roster]}
    return {"title": k, "items": []}


# ── One entry point for every action ────────────────────────────────────────
# The Biscuit page and any agent tool call act() the same way, so the rules
# live here once. It returns a plain sentence for the person or agent, and
# raises ValueError with a sentence that says what to fix.

def pickem_slip(sess: Dict, week: int) -> Dict[str, str]:
    """The picks on the entry being built this week: line id to side."""
    return state(sess)["pickem"].setdefault("slip", {}).setdefault(str(week), {})


def act(session_id: str, sess: Dict, season, book, game: str, action: str,
        user_id: str = "default", **kw) -> str:
    from engine.dq_book import next_games
    if game == "pickem":
        week, games = next_games(season)
        if week is None:
            raise ValueError("No games left this season. Pick 'em opens again next season.")
        lines = {l["id"]: l for l in pickem_lines(sess, season, book, week, games)}
        slip = pickem_slip(sess, week)
        if action == "pick":
            lid, side = str(kw.get("line") or ""), str(kw.get("side") or "")
            l = lines.get(lid)
            if l is None:
                raise ValueError("That line isn't posted this week. Choose one from the list.")
            if side not in ("higher", "lower"):
                raise ValueError("Choose Higher or Lower.")
            if slip.get(lid) == side:
                slip.pop(lid)
                return f"Removed {l['name']} from your entry"
            same = [k for k in slip if lines.get(k, {}).get("pid") == l["pid"] and k != lid]
            for k in same:
                slip.pop(k)
            if lid not in slip and len(slip) >= MAX_PICKS:
                raise ValueError(f"Your entry has {MAX_PICKS} picks, the most it can hold. Remove one first.")
            slip[lid] = side
            return f"{l['name']}: {side} than {l['line']:g} {STAT_LABEL[l['stat']].lower()}"
        if action == "remove":
            l = lines.get(str(kw.get("line") or ""))
            slip.pop(str(kw.get("line") or ""), None)
            return f"Removed {l['name']} from your entry" if l else "Entry unchanged"
        if action == "clear":
            slip.clear()
            return "Entry cleared"
        if action == "enter":
            mode = str(kw.get("mode") or "power")
            try:
                stake = int(str(kw.get("stake") or "0").replace(",", "").replace("₳", ""))
            except ValueError:
                raise ValueError("Enter the amount as a whole number, like 10000.")
            picks = [(k, v) for k, v in slip.items() if k in lines]
            pickem_enter(session_id, sess, season, book, week, games, picks, mode, stake, user_id)
            n = len(picks)
            top = pickem_payout(n, mode)[0]
            slip.clear()
            return (f"Entry placed: {n} picks, {mode.capitalize()}, {dq_account.bucks(stake)}. "
                    f"It pays {dq_account.bucks(int(stake * top))} if all {n} win.")
    if game == "survivor":
        if action == "join":
            pool = survivor_join(session_id, sess, season, user_id)
            return f"You're in. Your first pick is for week {pool['start']}."
        if action == "pick":
            return survivor_pick(sess, season, str(kw.get("team") or ""))
    if game == "bracket":
        if action == "pick":
            bracket_pick(sess, season, session_id, {str(kw.get("game_key") or ""): str(kw.get("team") or "")})
            return f"{kw.get('team')} picked to advance"
        if action == "clear":
            st = bracket_state(sess, season, session_id)
            if st and not st.get("entry"):
                st["picks"] = {}
            return "Bracket cleared"
        if action == "enter":
            bracket_enter(session_id, sess, season, user_id)
            return f"Bracket entered for {dq_account.bucks(BRACKET_FEE)}. It scores as the playoff games are played."
    if game == "bestball":
        if action == "join":
            bestball_join(session_id, sess, season, user_id)
            return "You're in. The draft is open and it's your pick."
        if action == "draft":
            return bestball_draft(sess, season, session_id, pid=str(kw.get("player") or ""))
        if action == "auto":
            return bestball_draft(sess, season, session_id, auto=True)
    raise ValueError("That action isn't available here.")


def public_view(sess: Dict) -> Dict:
    """What a player (or an agent playing for one) may see of the pools: no
    AI manager's taste settings, only picks already made and results."""
    st = state(sess)
    out: Dict = {}
    pool = st["survivor"].get("pool")
    if pool:
        out["survivor"] = {"start": pool["start"], "you": pool["you"],
                           "alive": sum(1 for m in [pool["you"]] + pool["ai"] if not m["out"]),
                           "field": SURVIVOR_FIELD, "settled": pool["settled"]}
    br = st["bracket"]
    if br.get("seeds"):
        out["bracket"] = {"seeds": br["seeds"], "picks": br.get("picks", {}), "entered": bool(br.get("entry")),
                          "open": br.get("open", False)}
    lg = st["bestball"].get("league")
    if lg:
        out["bestball"] = {"managers": lg["managers"], "picks": lg["picks"],
                           "standings": bestball_standings(lg), "settled": lg["settled"]}
    return out
