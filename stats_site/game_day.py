"""Game day pages: the preview before the human coach's next game, and the
live replay of any finished game.

The engine simulates a whole week at once, so "live" here is a replay of the
stored plays in the browser. Everything shown is built from what the engine
recorded: the team ratings and coaches before the game, and each play's
quarter, clock, down, distance, spot, play type, result, yards, players,
formation, side of the field and penalty after it.

The words for each play come from stats_site/play_text.py, the same builder
the finished game page and the player page use.
"""

from __future__ import annotations

import re

# ── Finding games ────────────────────────────────────────────────────────


def week_games(season, week: int) -> list:
    """The games of one week in the order the game pages index them.

    Same lookup as the finished game page: the regular schedule first, then
    the playoff bracket, then the bowls."""
    games = [g for g in season.schedule if g.week == week]
    if games:
        return games
    playoff = [g for g in (season.playoff_bracket or []) if g.week == week]
    if playoff:
        return playoff
    return [bg.game for bg in (season.bowl_games or []) if bg.game.week == week]


def find_game(season, week: int, game_idx: int):
    games = week_games(season, week)
    if 0 <= game_idx < len(games):
        return games[game_idx]
    return None


def next_human_game(season) -> dict | None:
    """The human coach's next unplayed game: week, game_idx, home, away.

    None when no human team has a game left (or the season has no human
    team). Regular season first, then the playoffs and bowls."""
    human = set(getattr(season, "human_teams", None) or ())
    if not human:
        return None

    def pick(games_by_week):
        for week in sorted(games_by_week):
            for idx, g in enumerate(games_by_week[week]):
                if not g.completed and (g.home_team in human or g.away_team in human):
                    return {"week": week, "game_idx": idx, "home": g.home_team,
                            "away": g.away_team,
                            "team": g.home_team if g.home_team in human else g.away_team}
        return None

    by_week: dict = {}
    for g in season.schedule:
        by_week.setdefault(g.week, []).append(g)
    found = pick(by_week)
    if found:
        return found
    post: dict = {}
    for g in season.playoff_bracket or []:
        post.setdefault(g.week, []).append(g)
    for bg in season.bowl_games or []:
        if bg.game.week not in post:
            post.setdefault(bg.game.week, []).append(bg.game)
    return pick(post)


def has_play_by_play(fr) -> bool:
    """True when a finished game has plays to replay: its full play by play
    or the compact tape every game keeps (engine/play_log.py)."""
    from stats_site.play_text import has_plays
    return has_plays(fr)


# ── Small text helpers ───────────────────────────────────────────────────

def plain(text) -> str:
    """Prose without dashes: hyphens between words become spaces."""
    if not text:
        return ""
    return re.sub(r"\s*[—–]\s*|(?<=\w)-(?=\w)|\s-\s", " ", str(text)).strip()


def fmt_score(v) -> str:
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "0"
    return str(int(v)) if v == int(v) else f"{v:g}"


def live_payload(fr: dict, home: str, away: str, home_abbr: str = "", away_abbr: str = "") -> dict:
    """Everything the replay needs, one compact dict per play.

    The words come from stats_site/play_text.py, the same builder the game
    page uses. Field positions are on a home view of the field: 0 is the home
    goal line and 100 the away goal line, so home always attacks to the right."""
    from stats_site import play_text as T
    raw = T.plays_of(fr)
    team = {"home": home, "away": away}
    abbr = {"home": home_abbr or home[:3].upper(), "away": away_abbr or away[:3].upper()}
    plays = []
    drive = 0
    last_off = None
    for i, (p, ln) in enumerate(zip(raw, T.lines(raw, team, abbr))):
        off_side = ln["side"]
        fp, ytg, y, pt, res = ln["fp"], ln["togo"], ln["gain"], ln["pt"], ln["result"]
        delta = ln["delta"]
        if off_side != last_off or (plays and plays[-1]["sc"]) or (plays and plays[-1]["q"] <= 2 < ln["q"]):
            drive += 1
        last_off = off_side
        sign = 1 if off_side == "home" else -1
        at = fp if off_side == "home" else 100 - fp
        goal = min(100, fp + ytg) if ytg else fp
        counts = pt in T.SCRIMMAGE and res != "penalty" and not ln["nullified"]
        turnover = res in ("fumble", "kick_pass_intercepted", "lateral_intercepted", "int_return_td",
                           "interception_mark")
        if res == "fumble" and i + 1 < len(raw):
            turnover = (T.side_of(raw[i + 1]) != off_side) or (delta > 0 and ln["by"] != off_side)
        st = {"s": off_side, "pl": 1 if counts else 0, "yd": y if counts else 0,
              "ru": y if counts and pt in ("run", "lateral_chain", "trick_play") else 0,
              "ka": 1 if counts and pt == "kick_pass" else 0,
              "kc": 1 if counts and pt == "kick_pass" and res not in ("kick_pass_incomplete", "kick_pass_intercepted", "lateral_intercepted", "int_return_td", "interception_mark") else 0,
              "ky": y if counts and pt == "kick_pass" else 0,
              "to": 1 if turnover else 0}
        sit = ln["sit"] or (f"{team[off_side]} ball" if pt == "bonus_possession"
                            else f"At {T.spot_long(fp, off_side, team)}")
        plays.append({
            "q": ln["q"], "c": ln["clock"], "o": off_side, "sit": sit,
            "head": ln["head"], "k": ln["tone"], "call": ln["text"], "det": ln["chips"],
            "hs": fmt_score(ln["hs"]), "as": fmt_score(ln["as"]), "hsv": ln["hs"], "asv": ln["as"],
            "sc": 1 if delta > 0 else 0, "pts": fmt_score(delta) if delta > 0 else "",
            "by": ln["by"], "at": at, "gain": goal if off_side == "home" else 100 - goal,
            "dr": drive, "sign": sign, "y": y, "td": 1 if res == "touchdown" else 0, "st": st,
        })
    # Where the ball ends: the next snap of the same drive, or the yards run.
    for i, pl in enumerate(plays):
        nxt = plays[i + 1] if i + 1 < len(plays) else None
        if pl["td"]:
            pl["to"] = 100 if pl["o"] == "home" else 0
        elif nxt and nxt["dr"] == pl["dr"]:
            pl["to"] = nxt["at"]
        else:
            pl["to"] = max(0, min(100, pl["at"] + pl["sign"] * pl["y"]))
        for k in ("td", "sign", "y"):
            pl.pop(k, None)
    half = sum(1 for pl in plays if pl["q"] <= 2)
    toss = fr.get("coin_toss") or {}
    second = toss.get("second_half_receiver")
    return {
        "home": home, "away": away, "home_abbr": abbr["home"], "away_abbr": abbr["away"],
        "plays": plays, "half": half,
        "second_half_receiver": team.get(second, "") if second else "",
    }


def totals(plays: list, upto: int) -> dict:
    """Team numbers over the first `upto` plays, same sums the browser does."""
    out = {s: {"pl": 0, "yd": 0, "ru": 0, "ka": 0, "kc": 0, "ky": 0, "to": 0} for s in ("home", "away")}
    for pl in plays[:upto]:
        st = pl["st"]
        for k in out[st["s"]]:
            out[st["s"]][k] += st[k]
    # A turnover is charged to the side that had the ball.
    return out


def halftime_report(payload: dict) -> dict:
    plays, half = payload["plays"], payload["half"]
    home, away = payload["home"], payload["away"]
    t = totals(plays, half)
    last = plays[half - 1] if half else None
    hs = last["hsv"] if last else 0.0
    as_ = last["asv"] if last else 0.0
    scoring = []
    for pl in plays[:half]:
        if pl["sc"]:
            scoring.append({"q": pl["q"], "c": pl["c"], "team": home if pl["by"] == "home" else away,
                            "side": pl["by"], "head": pl["head"] or f"Points, {home if pl['by'] == 'home' else away}",
                            "call": pl["call"], "pts": pl["pts"], "hs": pl["hs"], "as": pl["as"]})
    # Summary in plain words, from the numbers.
    if hs == as_:
        lead = f"{home} and {away} are level at {fmt_score(hs)}."
    else:
        ahead, behind = (home, away) if hs > as_ else (away, home)
        lead = f"{ahead} leads by {fmt_score(abs(hs - as_))}."
    th, ta = t["home"], t["away"]
    parts = [lead]
    if th["yd"] != ta["yd"]:
        more, less = (home, away) if th["yd"] > ta["yd"] else (away, home)
        parts.append(f"{more} has outgained {less} {max(th['yd'], ta['yd'])} yards to {min(th['yd'], ta['yd'])}.")
    if th["to"] or ta["to"]:
        parts.append(f"Turnovers: {home} {th['to']}, {away} {ta['to']}.")
    rows = [("Yards", "yd"), ("Rushing yards", "ru"), ("Kick pass yards", "ky"), ("Plays", "pl"), ("Turnovers", "to")]
    numbers = []
    for label, k in rows:
        a, b = th[k], ta[k]
        top = max(abs(a), abs(b), 1)
        numbers.append({"label": label, "home": a, "away": b,
                        "hw": round(max(a, 0) / top * 100), "aw": round(max(b, 0) / top * 100)})
    return {"home_score": fmt_score(hs), "away_score": fmt_score(as_), "summary": " ".join(parts),
            "numbers": numbers, "scoring": scoring,
            "kp": {"home": f"{th['kc']} of {th['ka']}", "away": f"{ta['kc']} of {ta['ka']}"},
            "receiver": payload.get("second_half_receiver", "")}


# ── Preview ──────────────────────────────────────────────────────────────

_TAPE = (("Speed", "avg_speed", "faster"), ("Stamina", "avg_stamina", "fitter"),
         ("Kicking", "kicking_strength", "kicks better"),
         ("Laterals", "lateral_proficiency", "handles laterals better"),
         ("Defense", "defensive_strength", "defends better"))


def _and_list(items: list) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def tale_of_the_tape(home_team, away_team) -> tuple[list, str]:
    rows, edges = [], {"home": [], "away": []}
    for label, attr, word in _TAPE:
        from stats_site.team_ratings import to_99
        h = to_99(attr, getattr(home_team, attr, 0) or 0)
        a = to_99(attr, getattr(away_team, attr, 0) or 0)
        rows.append({"label": label, "home": h, "away": a})
        if h - a >= 5:
            edges["home"].append(word)
        elif a - h >= 5:
            edges["away"].append(word)
    hn, an = home_team.name, away_team.name
    bits = []
    for side, name in (("home", hn), ("away", an)):
        if edges[side]:
            bits.append(f"{name} {_and_list(edges[side])} on paper.")
    if not bits:
        bits.append("The two sides are close on paper.")
    # "Indiana is faster" reads better than "Indiana faster".
    bits = [re.sub(r"^(.+?) (faster|fitter)", r"\1 is \2", b) for b in bits]
    return rows, " ".join(bits)


def player_line(pl) -> str:
    bits = []
    year = getattr(pl, "year", "") or ""
    pos = (getattr(pl, "position", "") or "").lower()
    if year or pos:
        bits.append(f"{year} {pos}".strip())
    town = ", ".join(x for x in (getattr(pl, "hometown_city", ""), getattr(pl, "hometown_state", "")) if x)
    if town:
        bits.append(town)
    return " · ".join(bits)


def player_tag(pl) -> str:
    try:
        from engine.game_engine import POSITION_TAGS
    except Exception:  # pragma: no cover
        POSITION_TAGS = {}
    pos = getattr(pl, "position", "") or ""
    return f"{POSITION_TAGS.get(pos, pos[:2].upper())}{getattr(pl, 'number', '')}"


def players_to_watch(team, n: int = 3) -> list:
    pool = [p for p in team.players if not getattr(p, "injured_in_game", False)]
    pool.sort(key=lambda p: -int(getattr(p, "overall", 0) or 0))
    return pool[:n]
