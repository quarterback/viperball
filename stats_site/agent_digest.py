"""A short, readable summary of a college season for an AI agent or a person.

One Markdown page, usually 20 to 50 KB, that gives the shape of a sim run
without screenshots or a large download: league numbers, standings, the
analytics portal's views (team efficiency, expected points, decision value,
Delta and bonus, Deserve to Win, player WAR), the head coach's game
management decisions, the thirteen a side roles, outliers, and the addresses
of the full tables for anything deeper.

Every number comes from the same records the site's pages use: the games'
full results, the analytics portal's report builder and the players page
totals. Nothing here is a second calculation of the game.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from statistics import mean
from typing import Dict, Iterable, List, Optional

from stats_site.analytics_portal import build_report, games_for, matching_games

NEW_ROLES = ("Concierge", "Upback", "Split End", "Rover", "Wide Monitor")


def _f(x, nd=1):
    if x is None:
        return "n/a"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def _pct(a, b):
    return f"{100.0 * a / b:.1f}%" if b else "n/a"


def _table(headers: List[str], rows: Iterable[Iterable]) -> str:
    rows = [list(r) for r in rows]
    if not rows:
        return "_None._\n"
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    for r in rows:
        out.append("| " + " | ".join(_f(c) for c in r) + " |")
    return "\n".join(out) + "\n"


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _top(rows, key, n=5, reverse=True, min_key=None, min_value=0):
    pool = [r for r in rows if _num(r.get(key)) is not None
            and (min_key is None or (_num(r.get(min_key)) or 0) >= min_value)]
    return sorted(pool, key=lambda r: _num(r.get(key)), reverse=reverse)[:n]


# ── sections ─────────────────────────────────────────────────────────────

def _league(games) -> str:
    n = len(games)
    if not n:
        return "## League\n\nNo completed games in this scope yet.\n"
    totals, margins, drives, plays = [], [], [], []
    box = Counter()
    keys = ("touchdowns", "drop_kicks_made", "drop_kicks_attempted", "place_kicks_made",
            "place_kicks_attempted", "punts", "pindowns", "discounts", "interception_marks",
            "free_kicks_made", "fumbles_lost", "kick_pass_interceptions", "lateral_interceptions",
            "turnovers_on_downs", "penalties", "penalty_yards", "kick_passes_attempted",
            "kick_passes_completed", "rushing_carries", "rushing_yards", "total_yards",
            "total_plays", "lateral_chains", "bonus_possessions", "safeties_conceded",
            "snap_kick_misses_snap")
    for g in games:
        fr = g["result"] or {}
        hs, as_ = g["home_score"] or 0, g["away_score"] or 0
        totals.append(hs + as_)
        margins.append(abs(hs - as_))
        drives.append(len(fr.get("drive_summary") or []))
        for side in ("home", "away"):
            st = (fr.get("stats") or {}).get(side) or {}
            for k in keys:
                v = _num(st.get(k))
                if v is not None:
                    box[k] += v
    tg = 2 * n
    lines = [
        "## League",
        "",
        f"- Games: {n}. Points per game (both teams): {_f(mean(totals))}. Average margin: {_f(mean(margins))}.",
        f"- Drives per game: {_f(mean(drives))}. Plays per team game: {_f(box['total_plays'] / tg)}. Yards per play: {_f(box['total_yards'] / max(1, box['total_plays']), 2)}.",
        f"- Per team game: touchdowns {_f(box['touchdowns'] / tg, 2)}, snap kicks {_f(box['drop_kicks_made'] / tg, 2)} of {_f(box['drop_kicks_attempted'] / tg, 2)} ({_pct(box['drop_kicks_made'], box['drop_kicks_attempted'])}), field goals {_f(box['place_kicks_made'] / tg, 2)} of {_f(box['place_kicks_attempted'] / tg, 2)} ({_pct(box['place_kicks_made'], box['place_kicks_attempted'])}), punts {_f(box['punts'] / tg, 2)}, pindowns {_f(box['pindowns'] / tg, 2)}.",
        f"- Kick passes: {_pct(box['kick_passes_completed'], box['kick_passes_attempted'])} complete, {_f(box['kick_passes_attempted'] / tg)} per team game. Runs: {_f(box['rushing_carries'] / tg)} per team game at {_f(box['rushing_yards'] / max(1, box['rushing_carries']), 2)} a carry. Lateral chains: {_f(box['lateral_chains'] / tg, 2)}.",
        f"- Turnovers per team game: fumbles lost {_f(box['fumbles_lost'] / tg, 2)}, kick pass interceptions {_f(box['kick_pass_interceptions'] / tg, 2)}, lateral interceptions {_f(box['lateral_interceptions'] / tg, 2)}, turnovers on downs {_f(box['turnovers_on_downs'] / tg, 2)}.",
        f"- Interceptions: discounts (DTD) {_f(box['discounts'] / tg, 2)}, marks {_f(box['interception_marks'] / tg, 2)}, free kicks made {_f(box['free_kicks_made'] / tg, 2)}; bonus possessions {_f(box['bonus_possessions'] / tg, 2)}.",
        f"- Penalties per team game: {_f(box['penalties'] / tg, 2)} for {_f(box['penalty_yards'] / tg)} yards. Safeties: {int(box['safeties_conceded'])}.",
        "",
    ]
    return "\n".join(lines)


def _standings(standings_rows, n=12) -> str:
    rows = sorted(standings_rows or [], key=lambda r: (-(_num(r.get("wins")) or 0),
                                                     (_num(r.get("losses")) or 0)))
    keep = [k for k in ("team", "conference", "wins", "losses", "raw_o", "raw_d", "net_rating",
                        "tempo", "luck") if any(r.get(k) is not None for r in rows)]
    if not rows:
        return ""
    head = (f"## Standings (top {min(n, len(rows))} of {len(rows)})\n\n"
            "raw o and raw d are scoreboard points per 10 drives scored and allowed (including non-drive scores); older saved standings may use estimated offensive drive counts. Net rating is the difference; "
            "tempo is plays per game; luck is wins minus Pythagorean wins.\n\n")
    return head + _table([k.replace("_", " ") for k in keep],
                         ([r.get(k) for k in keep] for r in rows[:n])) + "\n"


def _analytics(games, filters, conferences, training, player_agg) -> str:
    parts = ["## Analytics", "",
             "The same numbers as the Analytics page. PPD counts audited drive points only, excluding non-drive scoring; it is not simply Raw O/D divided by ten. Leaders need at least 3 games.", ""]

    teams = build_report(games, "teams", filters, conferences)["rows"]
    if teams:
        cols = ["team", "games", "ppg", "papg", "ppd", "opp_ppd", "turnover_margin", "kick_pct"]
        parts += ["### Team efficiency: best offense (points per drive)", "",
                  _table(cols, ([r.get(c) for c in cols] for r in _top(teams, "ppd", 6, min_key="games", min_value=3)))]
        parts += ["### Team efficiency: best defense (fewest points per drive allowed)", "",
                  _table(cols, ([r.get(c) for c in cols] for r in _top(teams, "opp_ppd", 6, reverse=False, min_key="games", min_value=3)))]

    scoring = build_report(games, "scoring", filters, conferences, training)["rows"]
    if scoring:
        methods = ("rush_td", "lateral_td", "kp_td", "return_td", "discount", "dk", "pk",
                   "free_kick", "safety", "pindown", "bell")
        total = {m: sum(_num(r.get(m)) or 0 for r in scoring) for m in methods}
        allp = sum(total.values())
        parts += ["### Where the points came from (whole scope)", "",
                  _table(["method", "points", "share"],
                         ((m, int(v), _pct(v, allp)) for m, v in sorted(total.items(), key=lambda kv: -kv[1]) if v))]

    if training and training.get("model") is not None:
        expected = build_report(games, "expected", filters, conferences, training)["rows"]
        if expected:
            cols = ["team", "epa", "epa_n", "expected", "realized"]
            parts += ["### Expected points added per play: best and worst", "",
                      _table(cols, ([r.get(c) for c in cols] for r in _top(expected, "epa", 5, min_key="epa_n", min_value=30))),
                      _table(cols, ([r.get(c) for c in cols] for r in _top(expected, "epa", 5, reverse=False, min_key="epa_n", min_value=30)))]
        decisions = build_report(games, "decisions", filters, conferences, training)["rows"]
        if decisions:
            agg = defaultdict(lambda: Counter())
            for r in decisions:
                a = agg[r.get("action")]
                a["n"] += _num(r.get("n")) or 0
                sup = _num(r.get("supported")) or 0
                a["supported"] += sup
                for k, w in (("value", sup), ("regret", sup), ("above", _num(r.get("above_n")) or 0)):
                    v = _num(r.get(k))
                    if v is not None and w:
                        a[k] += v * w
                        a[k + "_n"] += w
            parts += ["### Decision value (all eligible downs, league weighted by decisions)", "",
                      "Value is the observed conditional net points over the current and next possession; above continue and regret are observational comparisons, not causal estimates. Only supported alternatives at a shared context level get values; n/a means insufficient comparison support.", "",
                      _table(["action", "decisions", "compared", "value", "above continue", "regret"],
                             ((act, int(c["n"]), int(c["supported"]), c["value"] / c["value_n"] if c["value_n"] else None,
                               c["above"] / c["above_n"] if c["above_n"] else None,
                               c["regret"] / c["regret_n"] if c["regret_n"] else None)
                              for act, c in sorted(agg.items(), key=lambda kv: -kv[1]["n"])))]
        delta = build_report(games, "delta", filters, conferences, training)["rows"]
        if delta:
            agg = defaultdict(Counter)
            for r in delta:
                b = agg[r.get("bucket")]
                b["drives"] += _num(r.get("drives")) or 0
                b["points"] += _num(r.get("points")) or 0
            parts += ["### Delta and bonus: points per drive by restart context", "",
                      _table(["context", "drives", "points per drive"],
                             ((k, int(v["drives"]), v["points"] / v["drives"] if v["drives"] else None)
                              for k, v in sorted(agg.items(), key=lambda kv: -kv[1]["drives"])))]
        dtw = build_report(games, "dtw", filters, conferences, training)["rows"]
        if dtw:
            cols = ["team", "games", "wins", "xwins", "luck"]
            parts += ["### Deserve to Win: luckiest and unluckiest (wins minus expected wins)", "",
                      _table(cols, ([r.get(c) for c in cols] for r in _top(dtw, "luck", 5, min_key="games", min_value=3))),
                      _table(cols, ([r.get(c) for c in cols] for r in _top(dtw, "luck", 5, reverse=False, min_key="games", min_value=3)))]
    else:
        parts += ["_Expected points, decision value, Delta and Deserve to Win need a few completed weeks to fit; they appear once the season has enough games._", ""]

    players = [p for p in (player_agg or []) if (_num(p.get("games_played")) or 0) >= 3]
    if players:
        cols = ["name", "team", "tag", "games_played", "war", "owar", "dwar", "conversions", "stops", "yards", "tds", "tackles"]
        parts += ["### Players: WAR leaders", "",
                  _table(cols, ([p.get(c) for c in cols] for p in _top(players, "war", 10)))]
        by_pos = defaultdict(list)
        for p in players:
            by_pos[p.get("position") or p.get("tag")].append(p)
        rows = []
        for pos in sorted(by_pos):
            best = _top(by_pos[pos], "war", 1)
            if best:
                b = best[0]
                rows.append((pos, None, None, None, len(by_pos[pos])) if pos == "Concierge" else (pos, b.get("name"), b.get("team"), b.get("war"), len(by_pos[pos])))
        parts += ["### Best WAR at each position", "",
                  "WAR is wins above a replacement at the position, scaled by the league's own points per win. It adds oWAR (yards, half of each completed kick pass to the passer and half to the receiver, and turnovers) and dWAR (yards saved against an average defender at the position on every tackle, coverage snap and rush). It does not measure blocking, so Concierge values are not available.", "",
                  _table(["position", "player", "team", "war", "players"], rows)]
    return "\n".join(parts) + "\n"


def _coaching(games) -> str:
    obj, dec, to_cat, kneels = Counter(), Counter(), Counter(), 0
    bad_snaps = 0
    for g in games:
        fr = g["result"] or {}
        gm = fr.get("game_management") or {}
        for side in ("home", "away"):
            obj.update((gm.get("objective_counts") or {}).get(side) or {})
            dec.update((gm.get("decisions") or {}).get(side) or {})
        for t in fr.get("timeout_log") or []:
            to_cat[t.get("category")] += 1
        for p in fr.get("play_by_play") or []:
            if p.get("play_type") == "kneel":
                kneels += 1
        bad_snaps += sum((fr.get("bad_snaps") or {}).values())
    n = len(games)
    if not n:
        return ""
    lines = ["## Coaching and game management", ""]
    if obj:
        total = sum(obj.values())
        lines += ["Share of snaps under each live objective (both teams):", "",
                  _table(["objective", "share"], ((k, _pct(v, total)) for k, v in obj.most_common()))]
    sixth = {k.split(":", 1)[1]: v for k, v in dec.items() if k.startswith("sixth:")}
    if sixth:
        lines += ["6th down calls by the head coach, per game: " + ", ".join(
            f"{k} {v / n:.2f}" for k, v in sorted(sixth.items(), key=lambda kv: -kv[1])) + ".", ""]
    if to_cat:
        lines += ["Timeouts per game by reason: " + ", ".join(
            f"{k} {v / n:.2f}" for k, v in to_cat.most_common()) + ".", ""]
    other = {k: v for k, v in dec.items() if not k.startswith(("sixth:", "timeout:"))}
    lines += [f"Kneels per game: {kneels / n:.2f}. Bad snaps per game: {bad_snaps / n:.2f}."
              + (" Other decisions per game: " + ", ".join(f"{k} {v / n:.2f}" for k, v in sorted(other.items())) + "." if other else ""), ""]
    return "\n".join(lines)


def _roles(games, player_agg) -> str:
    flex = Counter()
    for g in games:
        for p in (g["result"] or {}).get("play_by_play") or []:
            pers = (p.get("snap_lineup") or {}).get("personnel")
            if pers:
                flex[pers] += 1
    players = [p for p in (player_agg or []) if p.get("position") in NEW_ROLES]
    if not flex and not players:
        return ""
    lines = ["## Thirteen a side roles", ""]
    if flex:
        tot = sum(flex.values())
        lines += [f"Flex slot on charted snaps: Upback {_pct(flex.get('Upback', 0), tot)}, Split End {_pct(flex.get('Split End', 0), tot)} ({tot} snaps with a full play log).", ""]
    if players:
        stats = ("yards", "tds", "blocks", "pancakes", "tackles", "run_stuffs", "kick_pass_ints", "marks")
        rows, leaders = [], []
        for role in NEW_ROLES:
            group = [p for p in players if p.get("position") == role]
            gp = sum(_num(p.get("games_played")) or 0 for p in group)
            if not group or not gp:
                continue
            rows.append([role, len(group)] + [sum(_num(p.get(k)) or 0 for p in group) / gp for k in stats])
            best = max(group, key=lambda p: _role_score(role, p))
            leaders.append((role, best.get("name"), best.get("team"), best.get("games_played"),
                            _role_line(role, best)))
        lines += ["Per player game, everyone who played the role:", "",
                  _table(["role", "players", "yards", "TD", "blocks", "pancakes", "tackles",
                          "run stuffs", "INT", "marks"], rows),
                  "Leader at each role, by what the role is for (WAR does not see blocking):", "",
                  _table(["role", "player", "team", "games", "line"], leaders)]
    return "\n".join(lines) + "\n"


def _role_score(role, p):
    g = lambda k: _num(p.get(k)) or 0
    return {
        "Concierge": g("blocks") * 2 + g("pancakes") * 6,
        "Upback": g("yards") * 0.8 + g("tds") * 15 + g("blocks") * 3 + g("pancakes") * 8,
        "Split End": g("yards") + g("tds") * 15,
        "Rover": g("tackles") * 2.5 + g("sacks") * 10 + g("tfl") * 5 + g("run_stuffs") * 3 + g("kick_pass_ints") * 15,
        "Wide Monitor": g("tackles") * 2 + g("kick_pass_ints") * 18 + g("marks") * 8,
    }.get(role, g("war"))


def _role_line(role, p):
    g = lambda k: int(_num(p.get(k)) or 0)
    if role == "Concierge":
        return f"{g('blocks')} blocks, {g('pancakes')} pancakes"
    if role in ("Upback", "Split End"):
        return f"{g('yards')} yards, {g('tds')} TD, {g('blocks')} blocks"
    if role == "Rover":
        return f"{g('tackles')} tackles, {g('tfl')} TFL, {g('run_stuffs')} run stuffs, {g('kick_pass_ints')} INT"
    return f"{g('tackles')} tackles, {g('kick_pass_ints')} INT, {g('marks')} marks"


def _outliers(games) -> str:
    if not games:
        return ""
    def label(g):
        return f"week {g['week']}: {g['away']} {g['away_score']} at {g['home']} {g['home_score']}"
    margin = sorted(games, key=lambda g: -abs((g["home_score"] or 0) - (g["away_score"] or 0)))[:3]
    high = sorted(games, key=lambda g: -((g["home_score"] or 0) + (g["away_score"] or 0)))[:3]
    low = sorted(games, key=lambda g: (g["home_score"] or 0) + (g["away_score"] or 0))[:3]
    lines = ["## Outliers", ""]
    for title, pool in (("Biggest margins", margin), ("Highest scoring", high), ("Lowest scoring", low)):
        lines.append(f"- {title}: " + "; ".join(label(g) for g in pool) + ".")
    return "\n".join(lines) + "\n\n"


def _links(base_url, session_id, week, tables) -> str:
    q = f"?week={week}" if week else ""
    lines = ["## Go deeper", "",
             f"Every table below is plain CSV (or JSON with .json). Add ?week=N or ?team=Name to narrow it.", ""]
    for name, about in tables.items():
        lines.append(f"- {name}: {about} {base_url}/{name}.csv{q}")
    lines += ["", f"Index of all tables: {base_url}/", ""]
    return "\n".join(lines)


def build_digest(season, session_id: str, *, week: Optional[str] = None, team: Optional[str] = None,
                 base_url: str = "", standings_rows=None, player_agg=None, training=None,
                 tables: Optional[Dict[str, str]] = None) -> str:
    filters = {"week": week or "", "team": team or "", "scope": "all"}
    all_games = list(games_for(season, session_id))
    games = [g for g in matching_games(all_games, filters) if g["result"]]
    conferences = getattr(season, "team_conferences", {}) or {}
    if team:
        player_agg = [p for p in (player_agg or []) if p.get("team") == team]
        standings_rows = [r for r in (standings_rows or []) if r.get("team") == team]
    scope = []
    if week:
        scope.append(f"week {week}")
    if team:
        scope.append(team)
    weeks = sorted({g["week"] for g in all_games})
    head = [
        f"# Viperball season digest: {getattr(season, 'name', 'Season')}",
        "",
        f"Scope: {', '.join(scope) if scope else 'whole season so far'}. Completed games in scope: {len(games)}"
        + (f" (weeks {weeks[0]} to {weeks[-1]} played)" if weeks else "") + ".",
        "",
        "This is a summary of a Viperball simulation built for reading by a person or an AI agent. "
        "Viperball is a gridiron code with six downs to gain 20 yards, a 9 point touchdown, a 5 point snap kick, "
        "a 3 point field goal, kick passes instead of forward passes, and (in this version) thirteen players a side. "
        "Season totals for players come from the Players page; team analytics come from the Analytics page.",
        "",
        "",
    ]
    body = [
        _league(games),
        _standings(standings_rows) if not week else "",
        _analytics(games, filters, conferences, training, player_agg if not week else None),
        _coaching(games),
        _roles(games, player_agg if not week else None),
        _outliers(games),
        _links(base_url, session_id, week, tables or {}),
    ]
    return "\n".join(head) + "\n".join(b for b in body if b)
