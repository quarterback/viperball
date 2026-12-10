"""League data for agents: rosters with ratings, the schedule, player logs
and totals as of any week, teams, games and the fantasy slate.

The data export routes and the MCP server both read from here, so a number
an agent gets over MCP is the same number the CSV and JSON tables give.

Player IDs are the game's own ``player_id`` and stay fixed for a season.
Game IDs are ``week|home|away``, as Biscuit uses.
"""
from __future__ import annotations

from typing import Dict, Iterable, List, Optional

#: Ratings a player carries, 0 to 100 (potential is 1 to 5).
RATINGS = ("overall", "speed", "stamina", "agility", "power", "awareness", "hands", "lateral_skill",
           "kicking", "kick_power", "kick_accuracy", "tackling", "run_stop", "pass_rush_technique",
           "pass_rush_strength", "pass_block", "run_block", "work_rate")
PROFILE = ("year", "height", "weight", "potential", "development", "archetype", "variance_archetype",
           "redshirt", "nationality", "hometown_state")
#: Box score fields summed into season totals.
SUM_FIELDS = ("touches", "rush_carries", "yards", "rushing_yards", "rushing_tds", "lateral_yards", "tds",
              "all_purpose_yards", "fumbles", "laterals_thrown", "lateral_receptions", "lateral_tds",
              "kick_att", "kick_made", "pk_att", "pk_made", "dk_att", "dk_made", "keeper_bells",
              "kick_returns", "kick_return_yards", "kick_return_tds", "punt_returns", "punt_return_yards",
              "punt_return_tds", "kick_passes_thrown", "kick_passes_completed", "kick_pass_yards",
              "kick_pass_tds", "kick_pass_receptions", "kick_pass_receiving_yards", "kick_pass_receiving_tds",
              "kick_pass_interceptions_thrown", "tackles", "tfl", "run_stuffs", "sacks", "hurries",
              "blocks", "pancakes", "def_ints", "kick_pass_ints", "lateral_ints", "int_return_tds",
              "discounts", "free_kicks_attempted", "free_kicks_made", "offensive_snaps",
              "defensive_snaps", "wpa", "vpa")


def _scalar(v):
    return v is None or isinstance(v, (int, float, str, bool))


def game_id(g) -> str:
    return f"{g.week}|{g.home_team}|{g.away_team}"


def all_games(season) -> List:
    """Regular season and postseason games, in week order."""
    try:
        from engine.dq_service import all_games as _all
        games = list(_all(season))
    except Exception:
        games = list(getattr(season, "schedule", []) or [])
    return sorted(games, key=lambda g: (g.week or 0, g.home_team or "", g.away_team or ""))


def completed_weeks(season) -> List[int]:
    return sorted({g.week for g in all_games(season) if g.completed})


def current_week(season) -> Optional[int]:
    """The next week with a game still to play, or None when the season is over."""
    open_weeks = [g.week for g in all_games(season) if not g.completed and g.home_team and g.away_team]
    return min(open_weeks) if open_weeks else None


def unavailable(season, team: str, week: Optional[int]) -> set:
    tracker = getattr(season, "injury_tracker", None)
    if tracker is None or week is None:
        return set()
    try:
        return set(tracker.get_unavailable_names(team, week))
    except Exception:
        return set()


# ── players ──────────────────────────────────────────────────────────────

def ratings(p) -> Dict:
    out = {}
    for k in RATINGS:
        v = getattr(p, k, None)
        if v is not None and _scalar(v):
            out[k] = v
    return out


def player_row(p, team: str, season, week: Optional[int] = None, out: Optional[set] = None) -> Dict:
    confs = getattr(season, "team_conferences", {}) or {}
    row = {"player_id": getattr(p, "player_id", p.name), "name": p.name, "team": team,
           "conference": confs.get(team, ""), "position": getattr(p, "position", ""),
           "number": getattr(p, "number", None)}
    for k in PROFILE:
        v = getattr(p, k, None)
        if _scalar(v):
            row[k] = v
    row.update(ratings(p))
    if out is not None:
        row["available"] = p.name not in out
    return row


def roster_rows(season, team: Optional[str] = None, position: Optional[str] = None) -> Iterable[Dict]:
    """Every rostered player with ratings and whether they can play in the
    current week."""
    week = current_week(season)
    for t_name, t in sorted((getattr(season, "teams", {}) or {}).items()):
        if team and t_name != team:
            continue
        out = unavailable(season, t_name, week)
        for p in getattr(t, "players", []) or []:
            if position and getattr(p, "position", "") != position:
                continue
            yield player_row(p, t_name, season, week, out)


def find_player(season, player_id: str):
    for t_name, t in (getattr(season, "teams", {}) or {}).items():
        for p in getattr(t, "players", []) or []:
            if str(getattr(p, "player_id", p.name)) == str(player_id):
                return t_name, p
    return None, None


def _box_rows(season, through_week: Optional[int] = None):
    """(game, team, opponent, home, row) for every player line in completed games."""
    for g in all_games(season):
        if not g.completed or (through_week is not None and g.week > through_week):
            continue
        ps = (getattr(g, "full_result", None) or {}).get("player_stats") or {}
        for side, team, opp in (("home", g.home_team, g.away_team), ("away", g.away_team, g.home_team)):
            for row in ps.get(side) or []:
                yield g, team, opp, side == "home", row


def game_log(season, player_id: str, through_week: Optional[int] = None) -> List[Dict]:
    """One row per game the player appeared in, with fantasy points."""
    from engine import dq_fantasy
    out = []
    for g, team, opp, home, row in _box_rows(season, through_week):
        if str(row.get("player_id")) != str(player_id):
            continue
        line = {"game_id": game_id(g), "week": g.week, "team": team, "opponent": opp, "home": home,
                "team_score": g.home_score if home else g.away_score,
                "opponent_score": g.away_score if home else g.home_score,
                "fantasy_points": round(dq_fantasy.points(row), 2)}
        line.update({k: v for k, v in row.items() if _scalar(v) and k not in ("name", "player_id")})
        out.append(line)
    return out


def season_totals(season, through_week: Optional[int] = None) -> Dict[str, Dict]:
    """Totals by player ID from box scores through a week (all weeks if None),
    so an agent never sees results from after the week it is judging."""
    from engine import dq_fantasy
    cache_key = ("_ld_totals", through_week, sum(1 for g in all_games(season) if g.completed))
    cache = getattr(season, "_ld_cache", None)
    if not isinstance(cache, dict):
        cache = {}
        try:
            setattr(season, "_ld_cache", cache)
        except Exception:
            pass
    if cache_key in cache:
        return cache[cache_key]
    tot: Dict[str, Dict] = {}
    for g, team, opp, home, row in _box_rows(season, through_week):
        pid = row.get("player_id")
        if not pid:
            continue
        t = tot.setdefault(pid, {"player_id": pid, "name": row.get("name"), "team": team, "games": 0,
                                 "fantasy_points": 0.0})
        t["games"] += 1
        t["fantasy_points"] += dq_fantasy.points(row)
        for k in SUM_FIELDS:
            v = row.get(k)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                t[k] = t.get(k, 0) + v
    for t in tot.values():
        t["fantasy_points"] = round(t["fantasy_points"], 2)
        t["fantasy_ppg"] = round(t["fantasy_points"] / t["games"], 2) if t["games"] else 0.0
        for k in ("wpa", "vpa"):
            if k in t:
                t[k] = round(t[k], 3)
    if len(cache) > 8:
        cache.clear()
    cache[cache_key] = tot
    return tot


def search_players(season, *, team: str = "", position: str = "", conference: str = "",
                   min_overall: int = 0, available_only: bool = False, name: str = "",
                   sort_by: str = "overall", through_week: Optional[int] = None,
                   limit: int = 25, offset: int = 0) -> Dict:
    """Players with ratings and totals, filtered and sorted on the server."""
    totals = season_totals(season, through_week)
    rows = []
    q = name.strip().lower()
    for r in roster_rows(season, team or None, position or None):
        if conference and r.get("conference") != conference:
            continue
        if min_overall and (r.get("overall") or 0) < min_overall:
            continue
        if available_only and not r.get("available", True):
            continue
        if q and q not in r["name"].lower():
            continue
        t = totals.get(r["player_id"]) or {}
        r = dict(r, games=t.get("games", 0), fantasy_points=t.get("fantasy_points", 0.0),
                 fantasy_ppg=t.get("fantasy_ppg", 0.0),
                 stats={k: v for k, v in t.items() if k not in ("player_id", "name", "team", "games",
                                                                "fantasy_points", "fantasy_ppg")})
        rows.append(r)
    rows.sort(key=lambda r: -(_num(r.get(sort_by)) if sort_by in r else _num(r["stats"].get(sort_by))))
    return {"total": len(rows), "offset": offset, "through_week": through_week,
            "players": rows[offset: offset + limit]}


def _num(v) -> float:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else float("-inf")


def leaders(season, stat: str, *, position: str = "", conference: str = "", min_games: int = 1,
            through_week: Optional[int] = None, per_game: bool = False, limit: int = 20) -> List[Dict]:
    totals = season_totals(season, through_week)
    pos_of, conf_of = {}, {}
    confs = getattr(season, "team_conferences", {}) or {}
    for t_name, t in (getattr(season, "teams", {}) or {}).items():
        for p in t.players:
            pos_of[getattr(p, "player_id", p.name)] = getattr(p, "position", "")
            conf_of[getattr(p, "player_id", p.name)] = confs.get(t_name, "")
    rows = []
    for pid, t in totals.items():
        if t["games"] < min_games or stat not in t:
            continue
        if position and pos_of.get(pid) != position:
            continue
        if conference and conf_of.get(pid) != conference:
            continue
        val = t[stat] / t["games"] if per_game else t[stat]
        rows.append({"player_id": pid, "name": t["name"], "team": t["team"], "position": pos_of.get(pid, ""),
                     "games": t["games"], "value": round(val, 2)})
    rows.sort(key=lambda r: -r["value"])
    return [dict(r, rank=i + 1) for i, r in enumerate(rows[:limit])]


# ── schedule, teams, games ───────────────────────────────────────────────

def schedule_rows(season, week: Optional[int] = None, team: Optional[str] = None) -> Iterable[Dict]:
    confs = getattr(season, "team_conferences", {}) or {}
    for g in all_games(season):
        if not g.home_team or not g.away_team:
            continue
        if week is not None and g.week != week:
            continue
        if team and team not in (g.home_team, g.away_team):
            continue
        yield {"game_id": game_id(g), "week": g.week, "home": g.home_team, "away": g.away_team,
               "home_conference": confs.get(g.home_team, ""), "away_conference": confs.get(g.away_team, ""),
               "completed": bool(g.completed),
               "home_score": g.home_score if g.completed else None,
               "away_score": g.away_score if g.completed else None,
               "conference_game": bool(getattr(g, "is_conference_game", False)),
               "rivalry": bool(getattr(g, "is_rivalry_game", False)),
               "neutral_site": getattr(g, "neutral_site_location", None) or "",
               "postseason": (g.week or 0) >= 900 or bool(getattr(g, "is_postseason", False))}


def team_ratings(t) -> Dict:
    keys = ("prestige", "avg_speed", "avg_stamina", "kicking_strength", "lateral_proficiency",
            "defensive_strength", "halo_offense", "halo_defense")
    return {k: getattr(t, k) for k in keys if _scalar(getattr(t, k, None)) and getattr(t, k, None) is not None}


def team_schemes(t) -> Dict:
    return {"offense_style": getattr(t, "offense_style", ""), "defense_style": getattr(t, "defense_style", ""),
            "special_teams_scheme": getattr(t, "st_scheme", "")}


def team_record(season, team: str, through_week: Optional[int] = None) -> Dict:
    w = l = tie = pf = pa = 0
    for g in all_games(season):
        if not g.completed or team not in (g.home_team, g.away_team):
            continue
        if through_week is not None and g.week > through_week:
            continue
        mine, theirs = (g.home_score, g.away_score) if g.home_team == team else (g.away_score, g.home_score)
        pf += mine or 0
        pa += theirs or 0
        if mine > theirs:
            w += 1
        elif mine < theirs:
            l += 1
        else:
            tie += 1
    rec = f"{w}-{l}" + (f"-{tie}" if tie else "")
    games = w + l + tie
    return {"record": rec, "wins": w, "losses": l, "ties": tie, "points_for": round(pf, 1),
            "points_against": round(pa, 1),
            "points_per_game": round(pf / games, 1) if games else None,
            "points_allowed_per_game": round(pa / games, 1) if games else None}


def team_profile(season, team: str, through_week: Optional[int] = None) -> Optional[Dict]:
    t = (getattr(season, "teams", {}) or {}).get(team)
    if t is None:
        return None
    week = current_week(season)
    out_now = unavailable(season, team, week)
    roster = sorted((player_row(p, team, season, week, out_now) for p in t.players),
                    key=lambda r: (r["position"], -(r.get("overall") or 0)))
    by_pos: Dict[str, List[Dict]] = {}
    for r in roster:
        by_pos.setdefault(r["position"], []).append(
            {"player_id": r["player_id"], "name": r["name"], "overall": r.get("overall"),
             "year": r.get("year"), "available": r.get("available", True)})
    upcoming = [r for r in schedule_rows(season, team=team) if not r["completed"]][:3]
    return {"team": team, "abbreviation": getattr(t, "abbreviation", ""), "mascot": getattr(t, "mascot", ""),
            "conference": (getattr(season, "team_conferences", {}) or {}).get(team, ""),
            **team_record(season, team, through_week), "schemes": team_schemes(t),
            "team_ratings": team_ratings(t), "depth_by_position": by_pos,
            "injured_or_out": sorted(out_now), "next_games": upcoming, "roster": roster}


def game_detail(season, gid: str, plays: int = 0) -> Optional[Dict]:
    g = next((x for x in all_games(season) if game_id(x) == gid), None)
    if g is None:
        return None
    base = next(iter(schedule_rows(season, week=g.week, team=g.home_team)), {})
    if not g.completed:
        return dict(base, note="Not played yet.")
    fr = getattr(g, "full_result", None) or {}
    from engine import dq_fantasy
    box = {}
    for side in ("home", "away"):
        box[side] = [dict({k: v for k, v in r.items() if _scalar(v)},
                          fantasy_points=round(dq_fantasy.points(r), 2))
                     for r in (fr.get("player_stats") or {}).get(side) or []]
    team_stats = {side: {k: v for k, v in ((fr.get("stats") or {}).get(side) or {}).items() if _scalar(v)}
                  for side in ("home", "away")}
    drives = [{k: v for k, v in d.items() if _scalar(v)} for d in fr.get("drive_summary") or []]
    out = dict(base, weather=fr.get("weather_label") or fr.get("weather") if _scalar(fr.get("weather")) else fr.get("weather_label"),
               team_stats=team_stats, player_stats=box, drives=drives)
    if plays:
        pbp = fr.get("play_by_play") or []
        out["play_by_play"] = [{k: v for k, v in p.items() if _scalar(v)} for p in pbp[:plays]]
        out["plays_total"] = len(pbp)
    return out


def matchup(season, team_a: str, team_b: str) -> Optional[Dict]:
    a, b = team_profile(season, team_a), team_profile(season, team_b)
    if a is None or b is None:
        return None
    slim = lambda p: {k: p[k] for k in ("team", "conference", "record", "points_per_game",
                                        "points_allowed_per_game", "schemes", "team_ratings",
                                        "injured_or_out")}
    met = [r for r in schedule_rows(season, team=team_a) if team_b in (r["home"], r["away"])]
    top = lambda p: sorted(p["roster"], key=lambda r: -(r.get("overall") or 0))[:8]
    return {"a": dict(slim(a), top_players=top(a)), "b": dict(slim(b), top_players=top(b)), "games": met}


# ── fantasy ──────────────────────────────────────────────────────────────

def fantasy_rules() -> Dict:
    from engine import dq_fantasy as f
    return {
        "salary_cap": f.CAP, "min_salary": f.MIN_SALARY,
        "slots": [{"slot": s, "label": label, "positions": list(ps)} for s, label, ps in f.SLOTS],
        "scoring": [{"stat": k, "points": w, "about": about} for k, w, about in f.SCORING],
        "big_plays": [{"stat": k, "points": w} for k, w in f.BIG_PLAYS],
        "contests": [{"key": k, "name": n, "fee": fee, "entries": size,
                      "payouts": f.payouts(fee, size, k),
                      "format": ("head to head against The Sharp (AI)" if k == "boss"
                                 else "winner take all" if k in f.WINNER_TAKE_ALL else "top fifth paid")}
                     for k, n, fee, size in f.CONTESTS],
        "projection_method": ("Biscuit projects a player from her fantasy points so far blended with "
                              f"her position's average scaled by (overall / 70) squared, the rating "
                              f"counting as {f.PRIOR_GAMES} games. Opponent, scheme and tempo are not in it."),
        "salary_method": "salary = 2,600 + 330 x projection, to the nearest $100, from $3,000 to $11,000",
        "the_sharp": "The Boss Battle opponent: Biscuit's best projected lineup, built greedily then improved one swap at a time.",
        "entry": "One lineup per contest per week. The fee is charged on entry and the lineup is locked. "
                 "Contests score from the real box scores once every game that week is final, and prizes go "
                 "to the Biscuit balance.",
    }


def fantasy_pool_rows(sess, season, session_id: str) -> List[Dict]:
    """This week's eligible players: Biscuit's own projection and salary, plus
    ratings, the team's schemes and the opponent's defensive ratings."""
    from engine import dq_fantasy, dq_service
    week, games = dq_service.fantasy_week(sess, season)
    if week is None:
        return []
    st = dq_fantasy.state(sess)
    dq_fantasy.learn(st, [g for g in dq_service.all_games(season) if g.completed])
    pool = dq_fantasy.pool(sess, season, games)
    teams = getattr(season, "teams", {}) or {}
    by_id = {}
    for t_name, t in teams.items():
        for p in t.players:
            by_id[getattr(p, "player_id", p.name)] = p
    contests = dq_fantasy.contest_field(sess, week, pool, _seed(session_id))
    field = (contests.get("main") or {}).get("ai") or []
    picked: Dict[str, int] = {}
    for m in field:
        for pid in m["lineup"].values():
            picked[pid] = picked.get(pid, 0) + 1
    rows = []
    for p in pool:
        pl = by_id.get(p["pid"])
        opp_t = teams.get(p["opp"])
        own_t = teams.get(p["team"])
        _, home, _away = p["game"].split("|", 2)
        row = {"player_id": p["pid"], "name": p["name"], "position": p["pos"], "team": p["team"],
               "opponent": p["opp"], "home": p["team"] == home, "game_id": p["game"], "week": week,
               "salary": p["salary"], "projection": p["proj"], "fppg": p["avg"], "games": p["games"],
               "value": round(p["proj"] / (p["salary"] / 1000), 3),
               "big_play_rate": p["big_rate"], "big_play_upside": p["big"],
               "rostered_pct": round(100 * picked.get(p["pid"], 0) / max(1, len(field))),
               "slots": " ".join(s for s, _, ps in dq_fantasy.SLOTS if p["pos"] in ps)}
        if pl is not None:
            row.update(ratings(pl))
            for k in ("year", "archetype", "variance_archetype"):
                if _scalar(getattr(pl, k, None)):
                    row[k] = getattr(pl, k)
        if own_t is not None:
            row["team_offense_style"] = getattr(own_t, "offense_style", "")
            row["team_halo_offense"] = getattr(own_t, "halo_offense", None)
        if opp_t is not None:
            row["opponent_defense_style"] = getattr(opp_t, "defense_style", "")
            row["opponent_defensive_strength"] = getattr(opp_t, "defensive_strength", None)
            row["opponent_halo_defense"] = getattr(opp_t, "halo_defense", None)
        rows.append(row)
    return rows


def _seed(text) -> int:
    import zlib
    return zlib.crc32(str(text).encode())


def fantasy_results_rows(session_id: str) -> List[Dict]:
    from engine import dq_account
    from engine.dq_account import CONTEST_NAMES
    rows = []
    for e in dq_account.entries(session_id):
        if e["contest"] not in CONTEST_NAMES:
            continue          # Pick 'em and the pools keep their entries in the same table
        rows.append({"entry_id": e["id"], "week": e["week"], "contest": e["contest"],
                     "contest_name": CONTEST_NAMES.get(e["contest"], e["contest"]), "status": e["status"],
                     "fee": e["fee"], "points": e["points"], "place": e["place"] or None,
                     "field": e["field"] or None, "payout": e["payout"], "net": e["payout"] - e["fee"]
                     if e["status"] == "settled" else None,
                     "lineup": "; ".join(f"{p.get('slot', '')} {p['name']} ({p.get('team', '')})"
                                         + (f" {p['points']}" if "points" in p else "")
                                         for p in e["lineup"])})
    return rows


def validate_lineup(sess, season, player_ids: List[str]) -> Dict:
    """Check a lineup against Biscuit's rules and place each player in a slot.
    Fixed slots fill first, then the Flex, as Biscuit does."""
    from engine import dq_fantasy, dq_service
    week, games = dq_service.fantasy_week(sess, season)
    problems = []
    if week is None:
        return {"valid": False, "problems": ["The season has no games left."], "lineup": {}}
    pool = {p["pid"]: p for p in dq_fantasy.pool(sess, season, games)}
    ids = [str(x) for x in player_ids]
    if len(ids) != len(dq_fantasy.SLOTS):
        problems.append(f"A lineup has {len(dq_fantasy.SLOTS)} players; this one has {len(ids)}.")
    if len(set(ids)) != len(ids):
        problems.append("A player appears twice.")
    players = []
    for pid in ids:
        if pid not in pool:
            problems.append(f"{pid} is not in this week's pool (not playing, or out injured).")
        else:
            players.append(pool[pid])
    draft: Dict[str, Dict] = {}
    # Place the hardest players first: those who fit the fewest slots.
    for p in sorted(players, key=lambda p: sum(1 for _, _, ps in dq_fantasy.SLOTS if p["pos"] in ps)):
        try:
            dq_fantasy.add(draft, p)
        except ValueError:
            problems.append(f"No open slot takes {p['name']} ({p['pos']}).")
    sal = dq_fantasy.salary(draft)
    if sal > dq_fantasy.CAP:
        problems.append(f"${sal - dq_fantasy.CAP:,} over the ${dq_fantasy.CAP:,} cap.")
    return {"valid": not problems and len(draft) == len(dq_fantasy.SLOTS), "problems": problems,
            "week": week, "salary": sal, "cap_left": dq_fantasy.CAP - sal,
            "projection": round(sum(p["proj"] for p in draft.values()), 2),
            "lineup": {s: {"player_id": p["pid"], "name": p["name"], "position": p["pos"], "team": p["team"],
                           "salary": p["salary"], "projection": p["proj"]} for s, p in draft.items()},
            "_draft": draft}
