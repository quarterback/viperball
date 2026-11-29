"""Game day pages: the preview before the human coach's next game, and the
live replay of a finished game that kept its play by play.

The engine simulates a whole week at once, so "live" here is a replay of the
stored plays in the browser. Everything shown is built from what the engine
recorded: the team ratings and coaches before the game, and each play's
quarter, clock, down, distance, spot, play type, result, yards, players,
formation, side of the field and penalty after it.

The engine writes one string per play that mixes formation codes and system
tags into the story. These helpers split a play into parts instead: clock,
situation, headline, a plain sentence with names, and detail chips. Codes
like HEAVY, ZB and SB go in the chips, never in the sentence.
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
    """True when a finished game kept its full play log (engine/play_log.py)."""
    if not fr or fr.get("trimmed"):
        return False
    plays = fr.get("play_by_play") or []
    return any(p.get("description") for p in plays)


# ── Small text helpers ───────────────────────────────────────────────────

_ORD = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th", 5: "5th", 6: "6th"}
_TAG = re.compile(r"^([A-Z]{2}\d+)\s+(.*)$")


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


def clock(secs) -> str:
    try:
        secs = int(secs)
    except (TypeError, ValueError):
        return ""
    return f"{secs // 60}:{secs % 60:02d}"


def _split_tag(label: str):
    """'ZB69 Kennedy Madu' -> ('ZB69', 'Kennedy Madu'). A bare tag has no name."""
    if not label:
        return "", ""
    m = _TAG.match(str(label).strip())
    if m:
        return m.group(1), m.group(2)
    s = str(label).strip()
    if re.fullmatch(r"[A-Z]{2}\d+", s):
        return s, ""
    return "", s


def spot(fp, off_team: str, def_team: str) -> str:
    """'the Indiana 20' from the offense's yards from its own goal line."""
    try:
        fp = int(round(float(fp)))
    except (TypeError, ValueError):
        return ""
    if fp == 50:
        return "midfield"
    if fp < 50:
        return f"the {off_team} {max(fp, 0)}"
    return f"the {def_team} {max(100 - fp, 0)}"


# ── Plays ────────────────────────────────────────────────────────────────

_RUN_WORDS = {
    "dive_option": "dive", "sweep_option": "sweep", "power": "power run",
    "counter": "counter", "viper_jet": "jet sweep", "speed_option": "pitch",
    "draw": "draw", "zeroback_keep": "keeper", "triple_option": "option",
}
_KICK_WORDS = {
    "quick_kick": ("quick kicks to", "quick kick", "Quick kick"),
    "territory": ("kicks to space for", "kick to space", "Kick to space"),
    "bomb": ("goes deep for", "deep kick", "Bomb"),
    "kick_lateral": ("kicks to", "kick lateral", "Kick lateral"),
}
_SIDE = {"boundary": "Short side", "field": "Wide side"}
_SCRIMMAGE = ("run", "lateral_chain", "trick_play", "kick_pass")
_RUSH = ("run", "lateral_chain", "trick_play")
_TURNOVER_RESULTS = ("fumble", "kick_pass_intercepted", "lateral_intercepted", "int_return_td")


class _Names:
    """Full name the first time a player appears in the feed, then surname."""

    def __init__(self, plays):
        self.by_tag: dict = {}
        for p in plays:
            for lab in list(p.get("players") or []) + list(p.get("defenders") or []):
                if isinstance(lab, str):
                    tag, name = _split_tag(lab)
                    if tag and name:
                        self.by_tag.setdefault(tag, name)
        self.seen: set = set()

    def name(self, label) -> str:
        tag, name = _split_tag(label) if isinstance(label, str) else ("", "")
        if not name and tag:
            name = self.by_tag.get(tag, "")
        if not name:
            return "a teammate"
        if name in self.seen:
            return name.split()[-1]
        self.seen.add(name)
        return name


def _yards_phrase(y) -> str:
    y = int(y or 0)
    if y > 0:
        return f"{y} yard{'s' if y != 1 else ''}"
    if y < 0:
        return f"a loss of {-y}"
    return "no gain"


def _returned(desc: str) -> str:
    m = re.search(r"Returned (\d+)", desc or "")
    return m.group(1) if m else ""


def _intercepted_by(p: dict, names: _Names, dfn: str) -> str:
    m = re.search(r"INTERCEPTED by ([A-Z]{2}\d+)", p.get("description") or "")
    if m:
        return names.name(m.group(1))
    for lab in p.get("defenders") or []:
        if isinstance(lab, str) and _split_tag(lab)[1]:
            return names.name(lab)
    return dfn


def _kick_distance(desc: str) -> str:
    m = re.search(r"(\d+)\s*yd", desc or "")
    return m.group(1) if m else ""


def _sentence(p: dict, names: _Names, off: str, dfn: str) -> str:
    """One plain sentence (or two) for a play, from the recorded fields."""
    pt = p.get("play_type") or ""
    res = p.get("result") or ""
    desc = p.get("description") or ""
    players = [x for x in (p.get("players") or []) if isinstance(x, str)]
    y = p.get("yards") or 0
    pen = p.get("penalty") if isinstance(p.get("penalty"), dict) else None
    nullified = bool(pen and (pen.get("nullified") or "play nullified" in desc))

    if pt == "penalty" or (res == "penalty" and not players):
        if pen:
            who = off if pen.get("on_team") == p.get("_off_side") else dfn
            what = plain(pen.get("name", "a penalty")).lower()
            yds = pen.get("yards")
            s = f"Flag on {who} for {what}"
            if pen.get("player_name"):
                s += f", {pen['player_name']}"
            return s + (f". {yds} yards." if yds else ".")
        return "A flag stops the play."
    if pt == "bonus_possession":
        m = re.search(r"BONUS POSSESSION\s*[—\-]\s*(.*)", desc)
        return plain(m.group(1)).rstrip(".") + "." if m else f"{off} gets a bonus possession."
    if pt == "kneel":
        return f"{off} lets the clock run out."
    if pt in ("place_kick", "drop_kick"):
        who = names.name(players[0]) if players else off
        dist = _kick_distance(desc)
        kind = "field goal" if pt == "place_kick" else "snap kick"
        d = f"{dist} yard " if dist else ""
        if res == "successful_kick":
            return f"{who} puts the {d}{kind} through."
        if res == "snap_kick_recovery":
            return f"{who} misses the {d}{kind}, and {off} keeps the ball."
        if res == "missed_kick":
            m = re.search(r"returned[^,\]|]*?to (\d+)", desc)
            tail = f" {dfn} takes it out to the {m.group(1)}." if m else ""
            return f"{who} misses the {d}{kind}.{tail}"
        return f"{who} tries a {d}{kind}."

    a = names.name(players[0]) if players else off
    if pt == "kick_pass":
        sub = p.get("kick_pass_subfamily") or ""
        verb = _KICK_WORDS.get(sub, ("kicks to",))[0]
        b = names.name(players[1]) if len(players) > 1 else "a teammate"
        if res == "kick_pass_incomplete":
            s = f"{a} {verb.replace(' to', ' for') if verb.endswith(' to') else verb} {b}. Incomplete."
        elif res in ("kick_pass_intercepted", "lateral_intercepted"):
            r = _returned(desc)
            s = f"{a} {verb} {b}, and {_intercepted_by(p, names, dfn)} picks it off" + (f", back {r} yards." if r else ".")
        elif res == "int_return_td":
            r = _returned(desc)
            s = f"{a} {verb} {b}. {_intercepted_by(p, names, dfn)} picks it off and takes it back" + (f" {r} yards" if r else "") + " for a touchdown."
        elif res == "touchdown":
            s = f"{a} {verb} {b}, {_yards_phrase(y)} and into the end zone."
        elif res == "fumble":
            s = f"{a} {verb} {b} for {_yards_phrase(y)}, then the ball comes loose and {dfn} falls on it."
        else:
            s = f"{a} {verb} {b}. {_yards_phrase(y).capitalize()}."
    elif pt == "lateral_chain":
        chain = [names.name(x) for x in players]
        if len(chain) > 1:
            lead = f"{chain[0]} starts the lateral chain, on to {', '.join(chain[1:-1]) + ' and ' if len(chain) > 2 else ''}{chain[-1]}"
        else:
            lead = f"{a} runs the lateral chain"
        if res in ("lateral_intercepted", "int_return_td"):
            r = _returned(desc)
            s = f"{lead}. {_intercepted_by(p, names, dfn)} steps in front of a pitch"
            s += (f" and goes {r} yards for a touchdown." if res == "int_return_td" and r else
                  " and scores." if res == "int_return_td" else f", back {r} yards." if r else ".")
        elif res == "fumble":
            s = f"{lead}. The ball hits the ground and {dfn} recovers."
        elif res == "touchdown":
            s = f"{lead}. {_yards_phrase(y).capitalize()} and a touchdown."
        else:
            s = f"{lead}. {_yards_phrase(y).capitalize()}."
    elif pt == "trick_play":
        m = re.search(r"[A-Z]{2}\d+\s+([a-z][a-z ]+?) via", desc)
        trick = plain(m.group(1)) if m else "trick play"
        trick = trick.replace("hb kick", "halfback kick").replace("HB kick", "halfback kick")
        b = names.name(players[1]) if len(players) > 1 else ""
        s = f"{a} runs the {trick}" + (f" through {b}" if b else "") + f". {_yards_phrase(y).capitalize()}."
        if res == "touchdown":
            s = s[:-1] + ", touchdown."
        elif res == "fumble":
            s += f" The ball comes loose and {dfn} recovers."
    else:  # run
        word = _RUN_WORDS.get(p.get("play_family") or "", "run")
        if res == "touchdown":
            s = f"{a} takes the {word} {_yards_phrase(y)} for the touchdown."
        elif res == "fumble":
            s = f"{a} takes the {word}, and the ball comes loose. {dfn} recovers."
        elif y > 0:
            s = f"{a} takes the {word} for {_yards_phrase(y)}."
        elif y < 0:
            s = f"{a} is caught behind the line on the {word}, {_yards_phrase(y)}."
        else:
            s = f"{a} on the {word}. No gain."
        if res == "turnover_on_downs":
            s += f" {dfn} takes over on downs."
    if nullified:
        s += " A flag wipes it out."
    return s


def _chips(p: dict, names_by_tag: dict, off: str, dfn: str) -> list:
    out = []
    form = p.get("formation") or ""
    if form:
        out.append(f"{plain(form).capitalize()} formation")
    sub = p.get("kick_pass_subfamily") or ""
    if sub in _KICK_WORDS:
        out.append(_KICK_WORDS[sub][2])
    if p.get("laterals"):
        n = int(p["laterals"])
        out.append(f"{n} lateral{'s' if n != 1 else ''}")
    w = p.get("width") if isinstance(p.get("width"), dict) else {}
    side = _SIDE.get(w.get("side_label") or "")
    if side:
        out.append(side)
    if (p.get("play_type") in ("place_kick", "drop_kick")) and w.get("hash") in ("left_hash", "right_hash"):
        out.append("From the " + w["hash"].replace("_", " "))
    orr = p.get("option_read") if isinstance(p.get("option_read"), dict) else None
    if orr and orr.get("read_defender"):
        _t, nm = _split_tag(orr["read_defender"])
        took = (orr.get("defender_took") or "").replace("_", " ")
        took = {"zeroback": "the Zeroback", "carrier": "the runner"}.get(orr.get("defender_took"), f"the {took}" if took else "")
        out.append(f"Option read: {nm or 'the end'} took {took}".strip())
    pen = p.get("penalty") if isinstance(p.get("penalty"), dict) else None
    if pen and p.get("play_type") != "penalty":
        bits = [plain(pen.get("name", "")).lower() or "flag"]
        if pen.get("yards"):
            bits.append(f"{pen['yards']} yards")
        if pen.get("declined"):
            bits.append("declined")
        elif pen.get("nullified") or "play nullified" in (p.get("description") or ""):
            bits.append("play wiped out")
        out.append("Penalty: " + ", ".join(bits))
    desc = p.get("description") or ""
    m = re.search(r"\| TIMEOUT ([^(|]+?) \(", desc)
    if m:
        out.append(f"Timeout, {m.group(1).strip()}")
    m = re.search(r"\| CHALLENGE ([^—|]+?) — ([^(|]+)", desc)
    if m:
        out.append(f"Challenge, {m.group(1).strip()}: {m.group(2).strip()}")
    m = re.search(r"([A-Z][\w'. ]+?) reports as the Viper", desc)
    if m:
        out.append(f"Viper: {m.group(1).strip()}")
    if "FAST BREAK" in desc:
        out.append("Fast break")
    return out


def _headline(p: dict, off: str, dfn: str, scorer: str, delta: float, y: int, names_last: str):
    pt = p.get("play_type") or ""
    res = p.get("result") or ""
    desc = p.get("description") or ""
    pen = p.get("penalty") if isinstance(p.get("penalty"), dict) else None
    if pen and (pen.get("nullified") or "play nullified" in desc):
        return "Called back", "flag"
    if res == "touchdown":
        return f"Touchdown, {scorer or off}", "score"
    if res == "int_return_td":
        return f"Pick six, {scorer or dfn}", "score"
    if res == "successful_kick":
        return (f"Field goal, {off}" if pt == "place_kick" else f"Snap kick, {off}"), "score"
    if res == "fumble":
        if delta and scorer == dfn:
            return f"Fumble, and a bell for {dfn}", "turnover"
        return "Fumble", "turnover"
    if res in ("kick_pass_intercepted", "lateral_intercepted"):
        return "Intercepted", "turnover"
    if res == "turnover_on_downs":
        return "Turnover on downs", "turnover"
    if res == "missed_kick":
        return "No good", "turnover"
    if res == "snap_kick_recovery":
        return "No good, but they keep it", ""
    if pt == "bonus_possession":
        return f"Bonus possession, {off}", "big"
    if delta and scorer:
        return f"Points, {scorer}", "score"
    if pt in _SCRIMMAGE and y >= 20:
        return f"{names_last} breaks loose" if names_last else "Big play", "big"
    if res == "first_down":
        return "First down", ""
    return "", ""


def live_payload(fr: dict, home: str, away: str, home_abbr: str = "", away_abbr: str = "") -> dict:
    """Everything the replay needs, one compact dict per play.

    Field positions are on a home view of the field: 0 is the home goal line
    and 100 the away goal line, so home always attacks to the right."""
    raw = [p for p in (fr.get("play_by_play") or []) if isinstance(p, dict)]
    names = _Names(raw)
    team = {"home": home, "away": away}
    plays = []
    prev_h = prev_a = 0.0
    drive = 0
    last_off = None
    for i, p in enumerate(raw):
        before = p.get("analytics_before") if isinstance(p.get("analytics_before"), dict) else {}
        off_side = p.get("snap_possession") or before.get("possession") or p.get("possession") or "home"
        def_side = "away" if off_side == "home" else "home"
        off, dfn = team[off_side], team[def_side]
        fp = before.get("field_position", p.get("field_position"))
        down = before.get("down", p.get("down"))
        ytg = before.get("yards_to_go", p.get("yards_to_go"))
        try:
            fp = int(round(float(fp)))
        except (TypeError, ValueError):
            fp = 50
        try:
            ytg = int(round(float(ytg)))
        except (TypeError, ValueError):
            ytg = 0
        hs = float(p.get("home_score") or 0)
        as_ = float(p.get("away_score") or 0)
        dh, da = hs - prev_h, as_ - prev_a
        scorer = home if dh > 0 else (away if da > 0 else "")
        delta = dh if dh > 0 else da if da > 0 else 0
        pp = dict(p)
        pp["_off_side"] = off_side
        y = int(p.get("yards") or 0)
        players = [x for x in (p.get("players") or []) if isinstance(x, str)]
        last_name = ""
        if players:
            pt0 = p.get("play_type")
            star = players[1] if pt0 == "kick_pass" and len(players) > 1 else (
                players[-1] if pt0 == "lateral_chain" else players[0])
            _t, nm = _split_tag(star)
            nm = nm or names.by_tag.get(_t, "")
            last_name = nm.split()[-1] if nm else ""
        call = _sentence(pp, names, off, dfn)
        head, kind = _headline(pp, off, dfn, scorer, delta, y, last_name)
        chips = _chips(pp, names.by_tag, off, dfn)

        if off_side != last_off or (plays and plays[-1]["sc"]) or (plays and plays[-1]["q"] <= 2 < int(p.get("quarter") or 1)):
            drive += 1
        last_off = off_side

        sign = 1 if off_side == "home" else -1
        at = fp if off_side == "home" else 100 - fp
        goal = min(100, fp + ytg) if ytg else fp
        gain = goal if off_side == "home" else 100 - goal
        pt = p.get("play_type") or ""
        res = p.get("result") or ""
        nullified = bool(isinstance(p.get("penalty"), dict) and (p["penalty"].get("nullified") or "play nullified" in (p.get("description") or "")))
        counts = pt in _SCRIMMAGE and res != "penalty" and not nullified
        turnover = res in _TURNOVER_RESULTS
        if res == "fumble" and i + 1 < len(raw):
            nxt = raw[i + 1].get("snap_possession")
            turnover = (nxt != off_side) or (delta > 0 and scorer == dfn)
        st = {"s": off_side, "pl": 1 if counts else 0, "yd": y if counts else 0,
              "ru": y if counts and pt in _RUSH else 0,
              "ka": 1 if counts and pt == "kick_pass" else 0,
              "kc": 1 if counts and pt == "kick_pass" and res not in ("kick_pass_incomplete", "kick_pass_intercepted", "lateral_intercepted", "int_return_td") else 0,
              "ky": y if counts and pt == "kick_pass" else 0,
              "to": 1 if turnover else 0}
        q = int(p.get("quarter") or 1)
        d_txt = _ORD.get(int(down), f"{down}th") if down else ""
        if ytg and fp + ytg >= 100:
            sit = f"{d_txt} and goal at {spot(fp, off, dfn)}"
        elif d_txt:
            sit = f"{d_txt} and {ytg} at {spot(fp, off, dfn)}"
        else:
            sit = f"At {spot(fp, off, dfn)}"
        if pt in ("bonus_possession",):
            sit = f"{off} ball"
        plays.append({
            "q": q, "c": clock(p.get("time_remaining")), "o": off_side, "sit": sit,
            "head": head, "k": kind, "call": call, "det": chips,
            "hs": fmt_score(hs), "as": fmt_score(as_), "hsv": hs, "asv": as_,
            "sc": 1 if delta > 0 else 0, "pts": fmt_score(delta) if delta > 0 else "",
            "by": "home" if dh > 0 else ("away" if da > 0 else ""),
            "at": at, "gain": gain, "dr": drive, "sign": sign, "y": y,
            "td": 1 if res in ("touchdown",) else 0, "st": st,
        })
        prev_h, prev_a = hs, as_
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
        "home": home, "away": away,
        "home_abbr": home_abbr or home[:3].upper(), "away_abbr": away_abbr or away[:3].upper(),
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
        h = int(round(float(getattr(home_team, attr, 0) or 0)))
        a = int(round(float(getattr(away_team, attr, 0) or 0)))
        rows.append({"label": label, "home": h, "away": a})
        if h - a >= 3:
            edges["home"].append(word)
        elif a - h >= 3:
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
