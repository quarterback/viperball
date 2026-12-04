"""The completed game page: recap, line score and the play by play tape.

Everything here is read from what the engine records for a finished game
(play_by_play entries or the compact tape, drive_summary, team and player
stats, the referee record). Nothing is invented: when a field is missing,
the part that needs it is left out.

The words for each play come from stats_site/play_text.py, the same builder
the live replay and the player page use. This module adds what only the game
page shows: the recap, key plays, drives, leaders and the field tape's
lineups and ball paths.
"""

from __future__ import annotations

import re

from stats_site.play_text import (DEFENSE_TD, SCORE_RESULTS, full_log, lines, one, other as _other,
                                  plays_of, plain, plural, pts, short, side_of as _side, tag, word)


def _yards(n):
    return plural(abs(n), "yard")


def _team(side, names):
    return names.get(side) or side

def _drive_label(d):
    r = d.get("result") or ""
    if r == "successful_kick":
        return ("Snap kick" if d.get("scoring_channel") == "drop_kick" else "FG"), "kick"
    labels = {"touchdown": ("TD", "td"), "int_return_td": ("DTD", "def"),
              "interception_mark": ("Int mark", "none"), "punt_return_td": ("Return TD", "def"),
              "missed_dk_return_td": ("Return TD", "def"), "kick_pass_intercepted": ("Pick", "none"),
              "lateral_intercepted": ("Pick", "none"), "fumble": ("Fumble", "none"),
              "turnover_on_downs": ("Downs", "none"), "punt": ("Punt", "none"), "stall": ("Stall", "none"),
              "kneel": ("Kneel", "none"), "safety": ("Safety", "def"), "blocked_kick": ("Blocked", "none")}
    return labels.get(r, (r.replace("_", " ").capitalize() or "End", "none"))


def line_score(fr, game):
    """[(label, away pts, home pts)] by quarter, or [] when it does not add up."""
    final_h, final_a = float(game.get("home_score") or 0), float(game.get("away_score") or 0)
    plays = fr.get("play_by_play") or []
    qs = {}
    for p in plays:
        q = p.get("quarter")
        if q is not None and p.get("home_score") is not None:
            qs[int(q)] = (float(p.get("away_score") or 0), float(p.get("home_score") or 0))
    rows = []
    if qs and abs(qs[max(qs)][0] - final_a) < 0.01 and abs(qs[max(qs)][1] - final_h) < 0.01:
        prev = (0.0, 0.0)
        for q in range(1, max(qs) + 1):
            cur = qs.get(q, prev)
            rows.append(("Q" + str(q) if q <= 4 else ("OT" if q == 5 else f"OT{q - 4}"), cur[0] - prev[0], cur[1] - prev[1]))
            prev = cur
        return rows
    hm = ((fr.get("stats") or {}).get("home") or {}).get("viperball_metrics") or {}
    am = ((fr.get("stats") or {}).get("away") or {}).get("viperball_metrics") or {}
    hq = (hm.get("quarter_scoring") or {}).get("quarters") or {}
    aq = (am.get("quarter_scoring") or {}).get("quarters") or {}
    if hq and aq:
        for q in (1, 2, 3, 4):
            a = (aq.get(q) or aq.get(str(q)) or {}).get("team_pts", 0)
            h = (hq.get(q) or hq.get(str(q)) or {}).get("team_pts", 0)
            rows.append((f"Q{q}", float(a or 0), float(h or 0)))
        if abs(sum(r[1] for r in rows) - final_a) < 0.01 and abs(sum(r[2] for r in rows) - final_h) < 0.01:
            return rows
    return []


def _kp_pass(p):
    # kick_pass_yards adds a player's passing and receiving yards together;
    # use the split counters when the game has them.
    return p.get("kick_pass_passing_yards", p.get("kick_pass_yards", 0))


def _kp_rec(p):
    return p.get("kick_pass_receiving_yards", p.get("kick_pass_yards", 0))


def _leaders(fr, names):
    ps = fr.get("player_stats") or {}
    cats = []

    def best(key, cond, fmt):
        rows = []
        for side in ("home", "away"):
            cand = [p for p in (ps.get(side) or []) if isinstance(p, dict) and cond(p)]
            if cand:
                top = max(cand, key=key)
                rows.append({"side": side, "team": names.get(side), "name": top.get("name"), "tag": top.get("tag"),
                             "face": top.get("face_src"), "line": fmt(top), "_k": key(top)})
        return sorted(rows, key=lambda r: r["_k"], reverse=True)

    def kp(p):
        s = f"{p.get('kick_passes_completed', 0)} of {p.get('kick_passes_thrown', 0)}, {_yards(_kp_pass(p))}"
        if p.get("kick_pass_tds"):
            s += f", {p['kick_pass_tds']} TD"
        if p.get("kick_pass_interceptions_thrown"):
            s += f", {p['kick_pass_interceptions_thrown']} INT"
        return s

    def rush(p):
        s = f"{_yards(p.get('rushing_yards', 0))} on {plural(p.get('rush_carries', 0), 'carry', 'carries')}"
        return s + (f", {p['rushing_tds']} TD" if p.get("rushing_tds") else "")

    def rec(p):
        s = f"{plural(p.get('kick_pass_receptions', 0), 'catch', 'catches')} for {_yards(_kp_rec(p))}"
        rt = p.get("kick_pass_receiving_tds")
        return s + (f", {rt} TD" if rt else "")

    def de(p):
        bits = [plural(p.get("tackles", 0), "tackle")]
        if p.get("tfl"):
            bits.append(f"{p['tfl']} for loss")
        if p.get("sacks"):
            bits.append(plural(p["sacks"], "sack"))
        di = p.get("def_ints", p.get("kick_pass_ints", 0)) or 0
        if di:
            bits.append(plural(di, "interception"))
        return ", ".join(bits)

    for title, key, cond, fmt in (
        ("Kick passing", lambda p: (_kp_pass(p), p.get("kick_passes_thrown", 0)), lambda p: p.get("kick_passes_thrown", 0) > 0, kp),
        ("Rushing", lambda p: p.get("rushing_yards", 0), lambda p: p.get("rush_carries", 0) > 0, rush),
        ("Receiving", lambda p: (_kp_rec(p), p.get("kick_pass_receptions", 0)), lambda p: p.get("kick_pass_receptions", 0) > 0, rec),
        ("Defense", lambda p: (p.get("tackles", 0), p.get("sacks", 0)), lambda p: p.get("tackles", 0) > 0, de),
    ):
        rows = best(key, cond, fmt)
        if rows:
            cats.append({"title": title, "rows": rows})
    return cats


def _defense(fr, names, faces=None):
    """Defensive player of the game and the pass defense and pressure table.

    The disruption score (engine/front_ratings.py) adds sacks, tackles for
    loss, runs stopped for no gain, hurries, interceptions, fumble
    recoveries, passes defended and tackles. Pressures are sacks plus
    hurries. Players with none of these are left out of the table."""
    from engine.front_ratings import disruption_score, disruption_note, disruption_parts
    ps = fr.get("player_stats") or {}
    faces = faces or {}
    rows = []
    for side in ("away", "home"):
        for p in ps.get(side) or []:
            if not isinstance(p, dict) or not p.get("name"):
                continue
            parts = disruption_parts(p)
            sacks, hurries = parts["sacks"], parts["hurries"]
            pd = parts["passes_defended"]
            ints = parts["interceptions"]
            if not (sacks or hurries or pd or ints or p.get("tfl") or p.get("run_stuffs")):
                continue
            rows.append({"side": side, "team": names.get(side), "name": p["name"], "tag": p.get("tag"),
                         "pos": p.get("position") or "", "sacks": sacks, "pressures": sacks + hurries,
                         "hurries": hurries, "tfl": p.get("tfl") or 0, "stuffs": p.get("run_stuffs") or 0,
                         "pd": pd, "ints": ints, "tackles": p.get("tackles") or 0,
                         "score": disruption_score(p), "note": disruption_note(p["name"], p),
                         "face": (faces.get(side) or {}).get(p["name"])})
    rows.sort(key=lambda r: -r["score"])
    best = rows[0] if rows and rows[0]["score"] >= 4 and rows[0]["note"] else None
    return {"player": best, "rows": rows[:14]} if rows else None


def turnovers(s):
    return int((s.get("fumbles_lost") or 0) + (s.get("kick_pass_interceptions") or 0) + (s.get("lateral_interceptions") or 0))


def _team_stats(fr):
    st = fr.get("stats") or {}
    h, a = st.get("home") or {}, st.get("away") or {}
    if not h and not a:
        return []

    def of(s, made, att):
        return f"{int(s.get(made) or 0)} of {int(s.get(att) or 0)}" if s.get(att) else "None"

    rows = [("Total yards", lambda s: str(int(s.get("total_yards") or 0))),
            ("Rushing", lambda s: str(int(s.get("rushing_yards") or 0))),
            ("Kick passing", lambda s: f"{int(s.get('kick_passes_completed') or 0)} of {int(s.get('kick_passes_attempted') or 0)}, {int(s.get('kick_pass_yards') or 0)}"),
            ("Yards per play", lambda s: f"{float(s.get('yards_per_play') or 0):.1f}"),
            ("Turnovers", lambda s: str(turnovers(s))),
            ("Lateral chains completed", lambda s: of(s, "successful_laterals", "lateral_chains")),
            ("Field goals", lambda s: of(s, "place_kicks_made", "place_kicks_attempted")),
            ("Snap kicks", lambda s: of(s, "drop_kicks_made", "drop_kicks_attempted"))]
    if "penalties" in h or "penalties" in a:
        rows.append(("Penalties", lambda s: f"{int(s.get('penalties') or 0)} for {int(s.get('penalty_yards') or 0)}"))
    return [(label, f(a), f(h)) for label, f in rows]


def _officials(fr, names):
    ref = fr.get("referee") or {}
    if not ref.get("name"):
        return None
    crew = ref["name"].split(", ")
    lead = crew[0]
    bits = []
    log = ref.get("blown_call_log") or []
    swallowed = [b for b in log if b.get("type") == "swallowed_whistle"]
    if ref.get("flags_thrown") is not None:
        bits.append(f"threw {plural(ref.get('flags_thrown', 0), 'flag')}")
    let_go = ref.get("no_calls", len(swallowed)) or 0
    if let_go:
        kinds = {}
        for b in swallowed:
            kinds[b.get("penalty_missed")] = kinds.get(b.get("penalty_missed"), 0) + 1
        top = max(kinds.items(), key=lambda kv: kv[1]) if kinds else None
        s = f"let {word(let_go)} foul{'s' if let_go != 1 else ''} go"
        if top and top[1] > 1 and top[0]:
            s += f", {word(top[1])} of them " + ("holds" if top[0] == "Holding" else f"for {top[0].lower().replace('-', ' ')}")
        bits.append(s)
    out = [f"{lead}'s crew " + " and ".join(bits) + "." if bits else f"{lead} led the crew."]
    ps = fr.get("player_stats") or {}
    odd = [b for b in swallowed if b.get("penalty_missed") and (len(swallowed) < 2 or sum(1 for x in swallowed if x.get("penalty_missed") == b.get("penalty_missed")) == 1)]
    if odd:
        b = odd[-1]
        who = next((p.get("name") for p in (ps.get(b.get("on_team")) or []) if isinstance(p, dict) and p.get("tag") == b.get("player")), None)
        q = b.get("quarter")
        qtxt = {1: "first", 2: "second", 3: "third", 4: "fourth"}.get(q, "")
        if who:
            out.append(f"{who} got away with {b['penalty_missed'].lower().replace('-', ' ')}" + (f" in the {qtxt} quarter." if qtxt else "."))
    ch = ref.get("challenged_calls") or 0
    reviews = ref.get("review_log")
    if ch:
        if reviews is None:
            ov = ref.get("overturned_calls") or 0
        else:
            ov = sum(1 for r in reviews if r.get("by") != "booth" and r.get("overturned"))
        out.append(f"{word(ch, True)} challenge{'s were' if ch != 1 else ' was'} thrown and "
                   + ("none overturned a call." if not ov else f"{word(ov)} overturned a call." if ov == 1 else f"{word(ov)} overturned calls."))
    booth = sum(1 for r in (reviews or []) if r.get("by") == "booth" and r.get("overturned"))
    if booth:
        out.append(f"The booth reversed {word(booth)} call{'s' if booth != 1 else ''} on review.")
    return {"crew": crew, "text": " ".join(out)}


def _recap(game, fr, names, plays, leaders):
    """A headline and standfirst from the score, yards, turnovers and leaders."""
    hs, as_ = float(game.get("home_score") or 0), float(game.get("away_score") or 0)
    if hs == as_:
        return {"head": f"{names['home']} and {names['away']} finish level", "stand": ""}
    w, l = ("home", "away") if hs > as_ else ("away", "home")
    W, L = names[w], names[l]
    margin = abs(hs - as_)
    st = fr.get("stats") or {}
    ws, ls = st.get(w) or {}, st.get(l) or {}
    def_tds = [p for p in plays if p.get("result") in DEFENSE_TD and _side(p) == l]
    discounts = [p for p in def_tds if p.get("result") == "int_return_td"]
    free_kicks = [p for p in plays if p.get("result") == "interception_mark"
                  and (p.get("interception_mark") or {}).get("made") and _side(p) == l]
    # Did the winner trail in the fourth quarter?
    trailed = any(int(p.get("quarter") or 0) >= 4 and
                  ((p.get("home_score") or 0) - (p.get("away_score") or 0)) * (1 if w == "home" else -1) < 0 for p in plays)
    rusher = next((r for c in leaders if c["title"] == "Rushing" for r in c["rows"] if r["side"] == w), None)
    rush_tds = 0
    for p in (fr.get("player_stats") or {}).get(w) or []:
        if isinstance(p, dict) and rusher and p.get("name") == rusher["name"]:
            rush_tds = p.get("rushing_tds") or 0
    if len(discounts) >= 2:
        head = f"{word(len(discounts), True)} discounts carry {W} past {L}"
    elif len(free_kicks) >= 2:
        head = f"{word(len(free_kicks), True)} interception free kicks carry {W} past {L}"
    elif len(def_tds) >= 2:
        head = f"{word(len(def_tds), True)} defensive scores carry {W} past {L}"
    elif trailed and margin <= 12:
        head = f"{W} comes back to beat {L}"
    elif margin <= 3:
        head = f"{W} holds off {L}"
    elif margin >= 30:
        head = f"{W} runs away from {L}"
    elif rusher and rush_tds >= 3:
        head = f"{rusher['name']} runs for {word(rush_tds)} scores as {W} beats {L}"
    else:
        head = f"{W} beats {L} by {pts(margin)}"
    sents = []
    wy, ly = int(ws.get("total_yards") or 0), int(ls.get("total_yards") or 0)
    wt, lt = turnovers(ws), turnovers(ls)
    if ly > wy and lt > wt:
        sents.append(f"{L} outgained {W} by {_yards(ly - wy)} and turned it over {word(lt) if lt <= 9 else lt} times." if lt != 1 else f"{L} outgained {W} by {_yards(ly - wy)} and turned it over once.")
    elif ly > wy:
        sents.append(f"{L} outgained {W} by {_yards(ly - wy)} and still lost.")
    elif wy > ly:
        sents.append(f"{W} outgained {L}, {wy} yards to {ly}.")
    if lt > wt and not (ly > wy):
        sents.append(f"{L} turned it over {lt} time{'s' if lt != 1 else ''} to {W}'s {wt}.")
    if discounts:
        sents.append(f"{W} took {word(len(discounts))} of those back for discounts." if len(discounts) > 1 and lt > 1 and ly > wy
                     else f"{W} returned {word(len(discounts))} interceptions for discounts." if len(discounts) > 1
                     else f"{W} returned an interception for a discount.")
    elif free_kicks:
        sents.append(f"{W} marked {word(len(free_kicks))} interceptions and kicked the free kicks." if len(free_kicks) > 1
                     else f"{W} marked an interception and kicked the free kick.")
    if rusher and rush_tds >= 2 and "runs for" not in head:
        sents.append(f"{rusher['name']} ran for {word(rush_tds)} scores.")
    elif not rusher or rush_tds < 2:
        kp = next((r for c in leaders if c["title"] == "Kick passing" for r in c["rows"] if r["side"] == w), None)
        if kp:
            sents.append(f"{kp['name']} went {kp['line']} through the air.")
    return {"head": head, "stand": " ".join(sents[:3])}


def build(fr, game, abbr=None, mascots=None, faces=None, coaches=None):
    """Everything the game page needs beyond the raw full_result.

    "full" is True when the game has plays to show on the field: its full
    play by play or the compact tape every game keeps (engine/play_log.py)."""
    if not fr:
        return {}
    names = {"home": game.get("home_team") or "Home", "away": game.get("away_team") or "Away"}
    abbr = dict(abbr or {})
    for s in ("home", "away"):
        abbr[s] = abbr.get(s) or re.sub(r"[^A-Za-z]", "", names[s])[:3].upper()
    raw = plays_of(fr)
    full = bool(raw)
    drives = fr.get("drive_summary") or []
    drive_of = {}
    for di, d in enumerate(drives):
        for k in range(int(d.get("play_log_start") or 0), int(d.get("play_log_end") or 0)):
            drive_of.setdefault(k, di)
    plays_out = []
    for p, ln in zip(raw, lines(raw, names, abbr)):
        i, side, kind = ln["i"], ln["side"], ln["kind"]
        change = f"+{pts(ln['delta'])} {names[ln['by']]}" if ln["by"] else ""
        width = p.get("width") or {}
        y0 = float(width.get("snap_x") or 26.67)
        y1 = float(width.get("end_x") if width.get("end_x") is not None else y0)
        lineup = p.get("snap_lineup") or {}
        players = ln["players"]
        from engine.thirteen import TAGS
        expansion = dict(lineup.get("expansion") or {})
        for roster in ("offense_roles", "defense_roles"):
            expansion.update({TAGS[role]: name for name, role in (lineup.get(roster) or {}).items()
                              if role in TAGS})
        o = {
            "i": i, "q": ln["q"], "clock": ln["clock"],
            "side": side, "fp": ln["fp"], "togo": ln["togo"], "dd": ln["dd"], "sit": ln["sit"],
            "spot": ln["spot"], "hy": round(y0, 2), "ey": round(y1, 2),
            "kind": kind, "result": ln["result"], "gain": ln["gain"],
            "complete": ln["result"] not in ("kick_pass_incomplete", "kick_pass_intercepted"),
            "head": ln["head"], "text": ln["text"], "meta": ln["chips"],
            "hs": ln["hs"], "as": ln["as"], "score": bool(ln["delta"] >= 1), "change": change,
            # Any scoreboard change, bells (half a point) included, for the scoring table.
            "scored": bool(ln["dh"] > 0 or ln["da"] > 0),
            "upH": bool(ln["dh"] > 0), "upA": bool(ln["da"] > 0),
            "scoreLine": f"{names['home']} {pts(ln['hs'])}, {names['away']} {pts(ln['as'])}",
            "flag": ln["flag"],
            "off": list(lineup.get("offense") or []),
            "def": list(lineup.get("defense") or []),
            "roles": {tag(name): role for role, name in expansion.items() if name},
            "snapper": tag(lineup.get("snapper") or ""),
            "recipient": tag(lineup.get("snap_recipient") or ""),
            "monitorDepth": lineup.get("wide_monitor_depth"),
            "roverDepth": lineup.get("rover_depth"),
            "carrier": tag(players[0]) if players and kind in ("run", "lateral", "punt", "fg") else "",
            "kicker": tag(players[0]) if players and kind == "kick" else "",
            "target": tag(players[1]) if len(players) > 1 and kind == "kick" else "",
            "labels": {tag(x): short(x) for x in players[:2] if tag(x)},
            "who": [plain(x) for x in players[:2] if plain(x)],
            "drive": drive_of.get(i),
        }
        if o["scored"]:
            o["textFull"] = one(p, names)[1]
            # A bell is half a point and play goes on, so it rides along on
            # another play's row. Name it so the running totals add up.
            bells = [names[s] for s, g in (("away", ln["da"]), ("home", ln["dh"]))
                     if g > 0 and round(g * 2) % 2 == 1]
            if bells:
                o["bellNote"] = ("Bell, ½ point: " if len(bells) == 1 else "Bells, ½ point each: ") + " and ".join(bells) + "."
        plays_out.append(o)
    # Plays outside any drive (bonus possession notices) join the next drive.
    nxt = None
    for o in reversed(plays_out):
        if o["drive"] is None:
            o["drive"] = nxt
        nxt = o["drive"]
    drive_rows = []
    for di, d in enumerate(drives):
        label, tone = _drive_label(d)
        side = d.get("team") or "home"
        sl = int(d.get("start_yard_line") or 0)
        start = f"from its own {sl}" if sl < 50 else ("from midfield" if sl == 50 else f"from the {names[_other(side)]} {100 - sl}")
        first = next((o["i"] for o in plays_out if o["drive"] == di), None)
        drive_rows.append({"n": di, "side": side, "q": int(d.get("quarter") or 0), "label": label, "tone": tone,
                           "from": f"{names[side]} {start}", "first": first,
                           "plays": d.get("plays"), "yards": d.get("yards")})
    quarters = []
    for di, d in enumerate(drive_rows):
        if not quarters or quarters[-1][1] != d["q"]:
            quarters.append((di, d["q"]))
    leaders = _leaders(fr, names)
    # Faces for the players who actually took a snap, so the page only carries what it draws.
    faces = faces or {}
    on_field = {"home": set(), "away": set()}
    for o in plays_out:
        d_side = _other(o["side"])
        for tagged in o["off"]:
            on_field[o["side"]].add(plain(tagged))
        for tagged in o["def"]:
            on_field[d_side].add(plain(tagged))
        for name in o.get("who") or []:
            on_field["home"].add(name)
            on_field["away"].add(name)
    tape_faces = {s: {n: u for n, u in (faces.get(s) or {}).items() if n in on_field[s]} for s in ("home", "away")}
    return {
        "faces": tape_faces, "coaches": coaches or {},
        "names": names, "abbr": abbr, "mascots": mascots or {},
        "full": full, "detail": full_log(fr), "plays": plays_out,
        "drives": drive_rows, "quarters": [{"col": c, "q": ("Q" + str(q)) if q <= 4 else "OT"} for c, q in quarters],
        "line": line_score(fr, game), "leaders": leaders, "team_stats": _team_stats(fr),
        "officials": _officials(fr, names), "recap": _recap(game, fr, names, raw or (fr.get("play_by_play") or []), leaders),
        "weather": fr.get("weather_label") or "",
        "worm": _worm(plays_out),
        "lineups": _lineups(fr, faces),
        "stat_bars": _stat_bars(_team_stats(fr)),
        "defense": _defense(fr, names, faces),
    }


_LINEUP_ORDER = ("Zeroback", "Halfback", "Wingback", "Slotback", "Viper", "Seagull",
                 "Upback", "Split End", "Concierge", "Offensive Line", "Defensive Line",
                 "Rover", "Keeper", "Wide Monitor")


def _lineups(fr, faces):
    """Both sides' players who took a snap, paired row by row in position
    order like a team sheet: face, short name, position and number."""
    ps = fr.get("player_stats") or {}
    sides = {}
    for side in ("away", "home"):
        rows = []
        for p in ps.get(side) or []:
            if not isinstance(p, dict) or not p.get("name"):
                continue
            snaps = (p.get("offensive_snaps") or 0) + (p.get("defensive_snaps") or 0)
            if not snaps and not p.get("touches") and not p.get("tackles"):
                continue
            pos = p.get("position") or ""
            first, _, last = p["name"].partition(" ")
            num = re.sub(r"\D", "", p.get("tag") or "")
            rows.append({"name": p["name"], "short": f"{first[:1]} {last}".strip() if last else first,
                         "pos": pos, "num": num, "snaps": snaps,
                         "face": (faces.get(side) or {}).get(p["name"]),
                         "_o": _LINEUP_ORDER.index(pos) if pos in _LINEUP_ORDER else len(_LINEUP_ORDER)})
        rows.sort(key=lambda r: (r["_o"], -r["snaps"]))
        sides[side] = rows
    if not sides["away"] and not sides["home"]:
        return None
    n = max(len(sides["away"]), len(sides["home"]))
    pad = lambda rows: rows + [None] * (n - len(rows))
    return list(zip(pad(sides["away"]), pad(sides["home"])))


def _worm(plays):
    """The score worm: home margin after every play, as SVG points on a
    600 by 160 box, with quarter dividers. Home leads above the middle."""
    if len(plays) < 2:
        return None
    margins = [float(p["hs"]) - float(p["as"]) for p in plays]
    top = max(9.0, max(abs(m) for m in margins))
    w, h, mid = 600.0, 160.0, 80.0
    step = w / (len(plays) - 1)
    pts, last_y = [], mid
    for i, m in enumerate(margins):
        y = round(mid - m / top * (mid - 8), 1)
        x = round(i * step, 1)
        pts.append(f"{x},{last_y}")  # stepped like a scoreboard
        pts.append(f"{x},{y}")
        last_y = y
    qx, prev = [], plays[0]["q"]
    for i, p in enumerate(plays):
        if p["q"] != prev:
            qx.append({"x": round(i * step, 1), "q": "Q" + str(p["q"]) if p["q"] <= 4 else "OT"})
            prev = p["q"]
    peak_home = max(margins)
    peak_away = min(margins)
    return {"points": " ".join(pts), "quarters": qx, "top": top,
            "lead_home": peak_home if peak_home > 0 else 0,
            "lead_away": -peak_away if peak_away < 0 else 0}


def _stat_bars(rows):
    """Team stats as mirrored bars: the first number in each cell sets the bar."""
    def num(v):
        m = re.search(r"-?\d+(?:\.\d+)?", str(v))
        return float(m.group()) if m else 0.0
    out = []
    for label, a, h in rows:
        av, hv = abs(num(a)), abs(num(h))
        tot = (av + hv) or 1.0
        out.append({"label": label, "away": a, "home": h,
                    "aw": round(av / tot * 100), "hw": round(hv / tot * 100)})
    return out
