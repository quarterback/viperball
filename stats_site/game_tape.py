"""The completed game page: recap, line score and the play by play tape.

Everything here is read from what the engine records for a finished game
(play_by_play entries, drive_summary, team and player stats, the referee
record). Nothing is invented: when a field is missing, the part that needs
it is left out.

Each play's engine string mixes formation codes, system tags and the story.
`build` splits it into parts for the page: clock, situation, headline, the
play in plain words, detail chips and the score change. Codes (HEAVY, ZB,
SB...) go in the details, never in the sentence. A player gets a full name
the first time they appear, then jersey tag and surname.
"""

from __future__ import annotations

import re

SCORE_RESULTS = {"touchdown", "successful_kick", "punt_return_td", "int_return_td", "missed_dk_return_td"}
DEFENSE_TD = {"int_return_td", "punt_return_td", "missed_dk_return_td"}
WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]


def pts(v) -> str:
    """69.0 -> '69', 58.5 -> '58.5'."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return "0"
    return str(int(f)) if f == int(f) else f"{f:g}"


def word(n: int, cap: bool = False) -> str:
    w = WORDS[n] if 0 <= n < len(WORDS) else str(n)
    return w[:1].upper() + w[1:] if cap else w


def ordinal(n) -> str:
    n = int(n or 0)
    return {1: "1st", 2: "2nd", 3: "3rd"}.get(n, f"{n}th")


def plural(n, one, many=None):
    return f"{n} {one if n == 1 else (many or one + 's')}"


def clock(sec) -> str:
    if sec is None:
        return ""
    sec = int(sec)
    return f"{sec // 60}:{sec % 60:02d}"


def _split(tagged: str):
    """'SB25 Miranda Mitchell' -> ('SB25', 'Miranda Mitchell')."""
    parts = (tagged or "").split(" ", 1)
    if len(parts) == 2 and re.match(r"^[A-Z]{2}\d+$", parts[0]):
        return parts[0], parts[1]
    return "", tagged or ""


class Namer:
    """Full name the first time a player appears, then jersey tag and surname."""

    def __init__(self):
        self.seen = set()

    def __call__(self, tagged: str) -> str:
        tag, name = _split(tagged)
        if not name:
            return tag or "A player"
        key = (tag, name)
        if key in self.seen and tag:
            return f"{tag} {name.split()[-1]}"
        self.seen.add(key)
        return name


def short(tagged: str) -> str:
    tag, name = _split(tagged)
    return f"{tag} {name.split()[-1]}" if tag and name else (name or tag)


def plain(tagged: str) -> str:
    return _split(tagged)[1] or tagged


RUN_VERB = {"dive": "takes the dive", "sweep": "sweeps", "pitch": "takes the pitch", "power": "runs power",
            "counter": "runs a counter", "draw": "runs a draw", "jet": "takes the jet sweep",
            "keeper": "keeps it", "option": "runs the option"}
KICK_TO = {"quick_kick": ("quick kicks to", "Quick kick"), "territory": ("kicks to open space for", "Kick to space"),
           "bomb": ("kicks deep for", "Deep kick"), "kick_lateral": ("kicks a lateral to", "Kick lateral")}
CODE_SKIP = re.compile(r"(pursuit|pulls D|^VP |^VP$|^ZB|\b[A-Z]{2}\d+\b)")


def _chips_from_brackets(desc: str):
    out = []
    for group in re.findall(r"\[([^\]]+)\]", desc or ""):
        if group.lower().startswith("option read"):
            continue
        m = re.match(r"Seagull (.+?) on the line sliding", group)
        if m:
            out.append(f"Seagull {m.group(1)} sliding on the line")
            continue
        for item in [s.strip() for s in group.split(",")]:
            if not item or CODE_SKIP.search(item):
                continue
            m = re.match(r"(?:vs (\w+) D|DEF (\w+))$", item)
            if m:
                out.append(f"Against a {(m.group(1) or m.group(2)).replace('_', ' ')} defense")
            elif item == "DEFENSE READ":
                out.append("The defense read it")
            elif item.lower().startswith("missed:"):
                out.append("Missed " + item.split(":", 1)[1].strip())
            elif re.search(r"[A-Z]{3,}", item):
                continue
            else:
                out.append(item[:1].upper() + item[1:])
    return out


def _segments(desc: str, names: dict):
    """Chips from the ' | ' tail of an engine string: challenges and timeouts."""
    out = []
    for seg in (desc or "").split(" | ")[1:]:
        m = re.match(r"CHALLENGE (.+?) — call (\w+)", seg)
        if m:
            out.append(f"{m.group(1)} challenged, the call {m.group(2)}")
            continue
        m = re.match(r"TIMEOUT (.+?) \(", seg)
        if m:
            out.append(f"Timeout, {m.group(1)}")
    return out


def _num(pattern, desc, default=None):
    m = re.search(pattern, desc or "")
    return int(m.group(1)) if m else default


def _team(side, names):
    return names.get(side) or side


def _other(side):
    return "away" if side == "home" else "home"


def _a(w):
    return "an" if (w or "x")[0].lower() in "aeiou" else "a"


def _ret(ret):
    if ret is None:
        return ""
    return " There is no return." if ret == 0 else f" The return goes {_yards(ret)}."


def _yards(n):
    return plural(abs(n), "yard")


def _describe(p, side, names, say):
    """(headline, sentence) for one play from its recorded fields."""
    pt = p.get("play_type") or ""
    res = p.get("result") or ""
    desc = (p.get("description") or "").split(" | ")[0]
    y = int(round(p.get("yards") or 0))
    players = p.get("players") or []
    defenders = p.get("defenders") or []
    D = say(defenders[0]) if defenders else "the defense"
    team = _team(side, names)
    def_team = _team(_other(side), names)
    ret = _num(r"Returned (\d+)", desc)
    tail = ""
    if res == "turnover_on_downs":
        tail = " That is a turnover on downs."

    if pt == "penalty" or (res == "penalty" and p.get("penalty")):
        pen = p.get("penalty") or {}
        name = (pen.get("name") or "A foul").replace("-", " ")
        name = name[:1].upper() + name[1:].lower()
        on = pen.get("on_team")
        who = say(f"{pen.get('player') or ''} {pen.get('player_name')}".strip()) if pen.get("player_name") else ""
        unit = "offense" if on == side else "defense"
        yds = pen.get("yards")
        if res == "penalty" and pt != "penalty":
            text = f"A flag wipes out the play. {name} on {_team(on, names)}{', ' + who if who else ''}."
            return "Flag, play wiped out", text + (f" {_yards(yds)}." if yds else "")
        text = f"{name} on {_team(on, names)}{', ' + who if who else ''}." + (f" {_yards(yds).capitalize()}." if yds else "")
        return f"Flag on the {unit}", text

    if pt == "bonus_possession":
        return "Bonus possession", (desc.split("— ", 1)[1] if "— " in desc else desc).rstrip(".") + "."
    if pt == "kneel":
        if "takes a knee" in desc and players:
            return "Kneel", f"{say(players[0])} takes a knee and {team} runs out the clock."
        if "play clock" in desc:
            return "Kneel", f"{team} lets the play clock expire. Game over."
        return "Kneel", f"{team} runs out the clock."

    if pt in ("place_kick", "drop_kick"):
        what = "field goal" if pt == "place_kick" else "snap kick"
        K = say(players[0]) if players else team
        d = _num(r"(\d+)yd", desc)
        dist = f"{d} yard " if d else ""
        if res == "successful_kick":
            return f"{what.capitalize()}, {team}", f"{K} makes a {dist}{what}."
        if res == "blocked_kick":
            rec = "The defense recovers." if "Defense recovers" in desc else "The kicking team recovers."
            return "Kick blocked", f"{K}'s {what} is blocked. {rec}"
        if res == "snap_kick_recovery":
            return f"{what.capitalize()} no good", f"{K}'s {dist}{what} is no good, but {team} keeps the ball."
        return f"{what.capitalize()} no good", f"{K}'s {dist}{what} is no good."

    if pt == "punt":
        K = say(players[0]) if players else team
        d = _num(r"punt → (\d+) yards", desc)
        m = re.search(r"(\w+) returns (-?\d+) yards", desc)
        text = f"{K} punts{' ' + _yards(d) if d else ''}."
        if m and len(players) > 1:
            text = f"{K} punts{' ' + _yards(d) if d else ''}, and {say(players[1])} returns it {_yards(int(m.group(2)))}."
        return (f"Punt, {_yards(d)}" if d else "Punt"), text

    if pt in ("run", "trick_play"):
        if not players:
            return None
        C = say(players[0])
        tag = _split(players[0])[0]
        m = re.search(re.escape(tag) + r" ([A-Za-z][a-zA-Z ]*?) (?:→|via)", desc) if tag else None
        kind = (re.sub(r"\bhb\b", "halfback", re.sub(r"\bvp\b", "viper", m.group(1).lower())) if m else (p.get("play_family") or "run").replace("_option", "").replace("_", " ")).strip()
        if pt == "trick_play":
            via = f" through {say(players[1])}" if len(players) > 1 else ""
            verb = f"runs a {kind}{via}"
        else:
            verb = RUN_VERB.get(kind, f"runs a {kind}")
        head = kind[:1].upper() + kind[1:]
        if res == "touchdown":
            return f"Touchdown, {team}", (f"{C} {verb} and goes {_yards(y)} for a touchdown." if y > 0 else f"{C} {verb} and scores.")
        if res == "fumble":
            return "Fumble", f"{C} {verb} and fumbles. The defense recovers."
        if y > 0:
            text = f"{C} {verb} for {_yards(y)}"
            text += " and a first down." if res == "first_down" else "."
            h = f"{head} for {y}" + (", first down" if res == "first_down" else "")
        elif y == 0:
            text, h = f"{C} {verb} and is stopped for no gain.", f"{head}, no gain"
        else:
            text, h = f"{C} {verb} and loses {_yards(y)}.", f"{head}, loss of {abs(y)}"
        if res == "turnover_on_downs":
            h = "Turnover on downs"
        return h, text + tail

    if pt == "kick_pass":
        if not players:
            return None
        K = say(players[0])
        sub = p.get("kick_pass_subfamily") or ""
        verb_to, head = KICK_TO.get(sub, ("kicks to", "Kick pass"))
        sack = re.search(r"SACKED by (\w+) for (-?\d+)", desc)
        if sack:
            return f"Sacked, loss of {abs(y)}", f"{K} is sacked by {D} for a loss of {_yards(y)}."
        R = say(players[1]) if len(players) > 1 else ""
        aim = f" {verb_to} {R}" if R else f" {verb_to.rsplit(' ', 1)[0]}"
        if res == "kick_pass_incomplete":
            return f"{head}, incomplete", f"{K}{aim}. It falls incomplete."
        if res == "kick_pass_intercepted":
            return "Intercepted", f"{K}{aim} and {D} intercepts it." + _ret(ret)
        if res == "lateral_intercepted":
            return "Lateral picked off", f"{K}{aim}, and {D} picks off a lateral in the chain." + _ret(ret)
        if res == "int_return_td":
            return f"Pick six, {def_team}", f"{K}{aim}, and {D} picks it off and takes it back for a touchdown."
        if res == "fumble":
            return "Fumble", f"{K}{aim}, and the ball is fumbled. The defense recovers."
        hands = ""
        if sub == "kick_lateral":
            chain = re.search(r"kick lateral: (.+?)(?: →\s*-?\d+\b| — |$)", desc)
            n = len(chain.group(1).split("→")) if chain else 0
            hands = f" The ball goes through {word(n)} hands" if n > 1 else ""
        if res == "touchdown":
            if hands:
                return f"Touchdown, {team}", f"{K}{aim}.{hands} for a {y} yard touchdown."
            return f"Touchdown, {team}", f"{K}{aim}, who takes it {_yards(y)} for a touchdown."
        if hands:
            text = f"{K}{aim}.{hands} for {_yards(y)}" + (" and a first down." if res == "first_down" else ".")
        elif y > 0:
            text = f"{K}{aim}, who gains {_yards(y)}" + (" and a first down." if res == "first_down" else ".")
        elif y == 0:
            text = f"{K}{aim}, who is stopped for no gain."
        else:
            text = f"{K}{aim}, who loses {_yards(y)}."
        h = f"{head}, {_yards(y)}" if y else f"{head}, no gain"
        if res == "first_down":
            h += ", first down"
        if res == "turnover_on_downs":
            h = "Turnover on downs"
        return h, text + tail

    if pt == "lateral_chain":
        if not players:
            return None
        P0 = say(players[0])
        n = len(players)
        start = f"{P0} starts a lateral chain"
        if res == "int_return_td":
            return f"Pick six, {def_team}", f"{D} steps in front of {_a(team)} {team} lateral and runs it back" + (f" {_yards(ret)}" if ret else "") + " for a touchdown."
        if res == "lateral_intercepted":
            return "Lateral picked off", f"{start}, and {D} picks off a lateral." + _ret(ret)
        if res == "fumble":
            ft = re.search(r"FUMBLE by (\w+)", desc)
            who = next((say(x) for x in players if ft and _split(x)[0] == ft.group(1)), "the ball carrier")
            return "Fumble", f"{start}, and {who} fumbles it. The defense recovers."
        through = f" through {word(n)} hands" if n > 1 else ""
        if res == "touchdown":
            return f"Touchdown, {team}", f"{start} that goes{through} for a {y} yard touchdown."
        if "recovered by offense" in desc:
            return "Fumble, offense recovers", f"{start}. The ball comes loose and {team} falls on it."
        if y > 0:
            text = f"{start} that goes{through} for {_yards(y)}" + (" and a first down." if res == "first_down" else ".")
            h = f"Lateral chain for {y}" + (", first down" if res == "first_down" else "")
        else:
            text = f"{start} that goes{through} for no gain." if y == 0 else f"{start} that loses {_yards(y)}."
            h = "Lateral chain, no gain" if y == 0 else f"Lateral chain, loss of {abs(y)}"
        if res == "turnover_on_downs":
            h = "Turnover on downs"
        return h, text + tail
    return None


def _fallback(p):
    desc = (p.get("description") or "").split(" | ")[0]
    desc = re.sub(r"\[[^\]]*\]", "", desc)
    desc = re.sub(r"^[A-Z ]+ — ", "", desc).replace("—", ",").replace("→", "for")
    desc = re.sub(r"\s+", " ", desc).strip(" ,")
    return (p.get("play_type") or "Play").replace("_", " ").capitalize(), (desc + ".") if desc and not desc.endswith(".") else desc


def _meta(p, side, names):
    chips = []
    desc = p.get("description") or ""
    m = re.match(r"(.+?) reports as the Viper\.", desc)
    if m:
        chips.append(f"{m.group(1)} reports as the Viper")
    form = (p.get("formation") or "").strip()
    if form:
        chips.append(f"{form.replace('_', ' ').capitalize()} formation")
    o = p.get("option_read") or {}
    if o.get("read_defender"):
        chips.append(f"Option read: {plain(o['read_defender'])} took the {(o.get('defender_took') or 'runner').replace('_', ' ').replace('zeroback', 'Zeroback')}")
        if o.get("correct") is False:
            chips.append("Wrong read")
    chips += _chips_from_brackets(desc.split(" | ")[0])
    pen = p.get("penalty")
    if isinstance(pen, dict) and p.get("play_type") != "penalty" and p.get("result") != "penalty":
        name = (pen.get("name") or "Foul").replace("-", " ")
        bit = f"Flag: {name.lower()} on {_team(pen.get('on_team'), names)}"
        if pen.get("yards"):
            bit += f", {_yards(pen['yards'])}"
        if pen.get("declined"):
            bit += ", declined"
        chips.append(bit)
    elif isinstance(pen, dict) and p.get("result") == "penalty" and p.get("play_type") != "penalty":
        chips.append("Play wiped out by a flag")
    chips += _segments(desc, names)
    if "BELL" in desc:
        chips.append("Bell, half a point to the defense")
    seen, out = set(), []
    for c in chips:
        if c.lower() not in seen:
            seen.add(c.lower())
            out.append(c)
    return out


def _spot(fp, side, abbr):
    fp = int(round(fp or 0))
    if fp == 50:
        return "midfield"
    return f"{abbr.get(side, side)} {fp}" if fp < 50 else f"{abbr.get(_other(side), '')} {100 - fp}"


def _spot_long(fp, side, names):
    fp = int(round(fp or 0))
    if fp == 50:
        return "midfield"
    return f"the {_team(side, names)} {fp}" if fp < 50 else f"the {_team(_other(side), names)} {100 - fp}"


def _side(p):
    return p.get("snap_possession") or (p.get("analytics_before") or {}).get("possession") or p.get("possession") or "home"


def _drive_label(d):
    r = d.get("result") or ""
    if r == "successful_kick":
        return ("Snap kick" if d.get("scoring_channel") == "drop_kick" else "FG"), "kick"
    labels = {"touchdown": ("TD", "td"), "int_return_td": ("Pick 6", "def"), "punt_return_td": ("Return TD", "def"),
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
        s = f"{p.get('kick_passes_completed', 0)} of {p.get('kick_passes_thrown', 0)}, {_yards(p.get('kick_pass_yards', 0))}"
        if p.get("kick_pass_tds"):
            s += f", {p['kick_pass_tds']} TD"
        if p.get("kick_pass_interceptions_thrown"):
            s += f", {p['kick_pass_interceptions_thrown']} INT"
        return s

    def rush(p):
        s = f"{_yards(p.get('rushing_yards', 0))} on {plural(p.get('rush_carries', 0), 'carry', 'carries')}"
        return s + (f", {p['rushing_tds']} TD" if p.get("rushing_tds") else "")

    def rec(p):
        return f"{plural(p.get('kick_pass_receptions', 0), 'catch', 'catches')} for {_yards(p.get('kick_pass_yards', 0))}"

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
        ("Kick passing", lambda p: (p.get("kick_pass_yards", 0), p.get("kick_passes_thrown", 0)), lambda p: p.get("kick_passes_thrown", 0) > 0, kp),
        ("Rushing", lambda p: p.get("rushing_yards", 0), lambda p: p.get("rush_carries", 0) > 0, rush),
        ("Receiving", lambda p: (p.get("kick_pass_yards", 0), p.get("kick_pass_receptions", 0)), lambda p: p.get("kick_pass_receptions", 0) > 0, rec),
        ("Defense", lambda p: (p.get("tackles", 0), p.get("sacks", 0)), lambda p: p.get("tackles", 0) > 0, de),
    ):
        rows = best(key, cond, fmt)
        if rows:
            cats.append({"title": title, "rows": rows})
    return cats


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
    if ch:
        ov = ref.get("overturned_calls") or 0
        out.append(f"{word(ch, True)} challenge{'s were' if ch != 1 else ' was'} thrown and "
                   + ("none overturned a call." if not ov else f"{word(ov)} overturned a call." if ov == 1 else f"{word(ov)} overturned calls."))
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
    pick6 = [p for p in def_tds if p.get("result") == "int_return_td"]
    # Did the winner trail in the fourth quarter?
    trailed = any(int(p.get("quarter") or 0) >= 4 and
                  ((p.get("home_score") or 0) - (p.get("away_score") or 0)) * (1 if w == "home" else -1) < 0 for p in plays)
    rusher = next((r for c in leaders if c["title"] == "Rushing" for r in c["rows"] if r["side"] == w), None)
    rush_tds = 0
    for p in (fr.get("player_stats") or {}).get(w) or []:
        if isinstance(p, dict) and rusher and p.get("name") == rusher["name"]:
            rush_tds = p.get("rushing_tds") or 0
    if len(pick6) >= 2:
        head = f"{word(len(pick6), True)} pick sixes carry {W} past {L}"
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
        sents.append(f"{L} outgained {W} by {_yards(ly - wy)} and turned it over {word(lt) if lt <= 10 else lt} times." if lt != 1 else f"{L} outgained {W} by {_yards(ly - wy)} and turned it over once.")
    elif ly > wy:
        sents.append(f"{L} outgained {W} by {_yards(ly - wy)} and still lost.")
    elif wy > ly:
        sents.append(f"{W} outgained {L}, {wy} yards to {ly}.")
    if lt > wt and not (ly > wy):
        sents.append(f"{L} turned it over {lt} time{'s' if lt != 1 else ''} to {W}'s {wt}.")
    if pick6:
        sents.append(f"{W} took {word(len(pick6))} of those back for touchdowns." if len(pick6) > 1 and lt > 1 and ly > wy
                     else f"{W} returned {word(len(pick6))} interception{'s' if len(pick6) != 1 else ''} for touchdowns." if len(pick6) > 1
                     else f"{W} returned an interception for a touchdown.")
    if rusher and rush_tds >= 2 and "runs for" not in head:
        sents.append(f"{rusher['name']} ran for {word(rush_tds)} scores.")
    elif not rusher or rush_tds < 2:
        kp = next((r for c in leaders if c["title"] == "Kick passing" for r in c["rows"] if r["side"] == w), None)
        if kp:
            sents.append(f"{kp['name']} went {kp['line']} through the air.")
    return {"head": head, "stand": " ".join(sents[:3])}


def _key_plays(plays_out, game, names):
    """The plays that decided it: defensive scores, lead changes, the go ahead score and the last word."""
    hs, as_ = float(game.get("home_score") or 0), float(game.get("away_score") or 0)
    if hs == as_ or not plays_out:
        return []
    w = "home" if hs > as_ else "away"
    sign = 1 if w == "home" else -1
    cand = []
    prev = (0.0, 0.0)
    margin_hist = []
    for p in plays_out:
        cur = (p["hs"], p["as"])
        d_h, d_a = cur[0] - prev[0], cur[1] - prev[1]
        if max(d_h, d_a) >= 3:
            before = (prev[0] - prev[1]) * sign
            after = (cur[0] - cur[1]) * sign
            cand.append({"p": p, "before": before, "after": after, "scorer": "home" if d_h > d_a else "away"})
        margin_hist.append((cur[0] - cur[1]) * sign)
        prev = cur
    if not cand:
        return []
    # The play after which the winner led for good.
    go_idx = None
    for i, c in enumerate(cand):
        later = [m for m in margin_hist[plays_out.index(c["p"]):]]
        if c["after"] > 0 and c["before"] <= 0 and all(m > 0 for m in later):
            go_idx = i
    for i, c in enumerate(cand):
        p = c["p"]
        score = 0
        if p["result"] in DEFENSE_TD or (c["scorer"] != p["side"] and p["result"] in SCORE_RESULTS):
            score += 3
            c["title"] = "Pick six" if p["result"] == "int_return_td" else "Return touchdown"
        if (c["before"] > 0) != (c["after"] > 0) and c["after"] != 0:
            score += 2 + (2 if p["q"] >= 4 else 0)
            c.setdefault("title", "Lead change")
        if i == go_idx:
            score += 5
            kind = "touchdown" if p["result"] == "touchdown" or p["result"] in DEFENSE_TD else ("field goal" if p["kind"] == "fg" and "Field" in p["head"] else "kick")
            c["title"] = f"Go ahead {kind}"
        if i == len(cand) - 1 and c["scorer"] == w and go_idx is not None and i > go_idx:
            score += 3
            c["title"] = "The clincher"
        c.setdefault("title", p["head"].split(",")[0])
        c["score"] = score
    top = sorted(cand, key=lambda c: (c["score"], plays_out.index(c["p"])), reverse=True)[:4]
    top = [c for c in top if c["score"] > 0] or top[:2]
    top.sort(key=lambda c: plays_out.index(c["p"]))
    return [{"i": c["p"]["i"], "title": c["title"], "when": f"Q{c['p']['q']} {c['p']['clock']}".strip(),
             "text": c["p"].get("textFull") or c["p"]["text"], "line": c["p"]["scoreLine"], "path": c["p"]["mini"]} for c in top]


def _mini_path(side, fp, yards, y0, y1, result, kind):
    d = 1 if side == "home" else -1
    x0 = (10 + fp) if side == "home" else (110 - fp)
    if result in DEFENSE_TD:
        x1 = 7 if side == "home" else 113
    elif result == "touchdown":
        x1 = 113 if side == "home" else 7
    elif kind == "fg":
        x1, y1 = (119.5 if side == "home" else 0.5), 26.67
    else:
        x1 = x0 + d * yards
    x0, x1 = max(1, min(119, x0)), max(1, min(119, x1))
    mx = (x0 + x1) / 2
    return {"d": f"M{x0:.1f} {y0:.1f} C {mx:.1f} {y0:.1f}, {mx:.1f} {y1:.1f}, {x1:.1f} {y1:.1f}",
            "bx": round(x1, 1), "by": round(y1, 1)}


def build(fr, game, abbr=None, mascots=None, faces=None, coaches=None):
    """Everything the game page needs beyond the raw full_result."""
    if not fr:
        return {}
    names = {"home": game.get("home_team") or "Home", "away": game.get("away_team") or "Away"}
    abbr = dict(abbr or {})
    for s in ("home", "away"):
        abbr[s] = abbr.get(s) or re.sub(r"[^A-Za-z]", "", names[s])[:3].upper()
    raw = fr.get("play_by_play") or []
    full = bool(raw) and not fr.get("trimmed")
    say = Namer()
    drives = fr.get("drive_summary") or []
    drive_of = {}
    for di, d in enumerate(drives):
        for k in range(int(d.get("play_log_start") or 0), int(d.get("play_log_end") or 0)):
            drive_of.setdefault(k, di)
    plays_out = []
    prev = (0.0, 0.0)
    for i, p in enumerate(raw):
        side = _side(p)
        fp = int(round(p.get("field_position") or 0))
        hs_, as_ = float(p.get("home_score") or 0), float(p.get("away_score") or 0)
        d_h, d_a = hs_ - prev[0], as_ - prev[1]
        prev = (hs_, as_)
        built = _describe(p, side, names, say) if full else None
        head, text = built if built else (_fallback(p) if full else (_drive_head(p, side, names), ""))
        pt = p.get("play_type") or ""
        kind = {"run": "run", "trick_play": "run", "kick_pass": "kick", "lateral_chain": "lateral",
                "penalty": "flag", "place_kick": "fg", "drop_kick": "fg", "punt": "punt"}.get(pt, "other")
        change = ""
        if d_h or d_a:
            who = "home" if d_h > d_a else "away"
            change = f"+{pts(max(d_h, d_a))} {names[who]}"
        width = p.get("width") or {}
        y0 = float(width.get("snap_x") or 26.67)
        y1 = float(width.get("end_x") if width.get("end_x") is not None else y0)
        lineup = p.get("snap_lineup") or {}
        down, togo = p.get("down"), p.get("yards_to_go")
        dd = f"{ordinal(down)} & {int(round(togo))}" if down and togo else ""
        players = p.get("players") or []
        o = {
            "i": i, "q": int(p.get("quarter") or 0), "clock": clock(p.get("time_remaining")),
            "side": side, "fp": fp, "togo": int(round(togo or 0)), "dd": dd,
            "sit": (f"{ordinal(down)} and {int(round(togo))} at {_spot_long(fp, side, names)}" if dd else ""),
            "spot": _spot(fp, side, abbr), "hy": round(y0, 2), "ey": round(y1, 2),
            "kind": kind, "result": p.get("result") or "", "gain": int(round(p.get("yards") or 0)),
            "complete": p.get("result") not in ("kick_pass_incomplete", "kick_pass_intercepted"),
            "head": head, "text": text, "meta": _meta(p, side, names) if full else [],
            "hs": hs_, "as": as_, "score": bool(max(d_h, d_a) >= 1), "change": change,
            "scoreLine": f"{names['home']} {pts(hs_)}, {names['away']} {pts(as_)}",
            "flag": bool(p.get("penalty")) or pt == "penalty",
            "off": list(lineup.get("offense") or [])[:11] if full else [],
            "def": list(lineup.get("defense") or [])[:11] if full else [],
            "carrier": _split(players[0])[0] if players and kind in ("run", "lateral", "punt", "fg") else "",
            "kicker": _split(players[0])[0] if players and kind == "kick" else "",
            "target": _split(players[1])[0] if len(players) > 1 and kind == "kick" else "",
            "labels": {_split(x)[0]: short(x) for x in players[:2] if _split(x)[0]},
            "who": [plain(x) for x in players[:2] if plain(x)] if full else [],
            "drive": drive_of.get(i),
        }
        if full and o["score"]:
            again = _describe(p, side, names, Namer())
            o["textFull"] = again[1] if again else text
        o["mini"] = _mini_path(side, fp, o["gain"], y0, y1, o["result"], kind)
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
        "full": full, "plays": plays_out if full else [],
        "drives": drive_rows, "quarters": [{"col": c, "q": ("Q" + str(q)) if q <= 4 else "OT"} for c, q in quarters],
        "line": line_score(fr, game), "leaders": leaders, "team_stats": _team_stats(fr),
        "officials": _officials(fr, names), "recap": _recap(game, fr, names, raw, leaders),
        "key_plays": _key_plays(plays_out, game, names) if full else [],
        "weather": fr.get("weather_label") or "",
    }


def _drive_head(p, side, names):
    r = p.get("result") or ""
    return r.replace("_", " ").capitalize()
