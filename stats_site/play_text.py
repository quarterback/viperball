"""One plain sentence for every play, for every page that shows plays.

The finished game page (game_tape.py), the live replay and halftime report
(game_day.py) and the player page's play list all read their play text from
here, so the same play reads the same way everywhere.

A play comes from the engine's full play by play, or, for a game that only
kept the compact tape, from `engine.play_log.tape_plays`, which gives back
dicts with the same keys. `plays_of` picks whichever the game has.

The engine writes one string per play that mixes formation codes and system
tags into the story. `line` splits a play into parts instead: clock,
situation, headline, a plain sentence, detail chips and the score change.
Codes like HEAVY, ZB13 and SB go in the chips, never in the sentence. A
player gets a full name the first time they appear in a game, then position
tag and surname. Numbers follow AP style: one through nine spelled out,
numerals from 10 up.
"""

from __future__ import annotations

import re

from engine.play_log import tape_plays

# int_return_td is a discount (DTD): an interception returned for a
# touchdown, 6 points. interception_mark is an interception the player
# marked for a free kick; her team keeps the ball at its Delta spot.
SCORE_RESULTS = {"touchdown", "successful_kick", "punt_return_td", "int_return_td", "missed_dk_return_td"}
DEFENSE_TD = {"int_return_td", "punt_return_td", "missed_dk_return_td"}
TURNOVERS = {"fumble", "kick_pass_intercepted", "lateral_intercepted", "int_return_td",
             "interception_mark", "muffed_punt"}
SCRIMMAGE = ("run", "lateral_chain", "trick_play", "kick_pass")
WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]


# ── Which plays a game has ───────────────────────────────────────────────

def full_log(fr) -> bool:
    """True when the game kept its full play by play (engine/play_log.py)."""
    if not fr or fr.get("trimmed"):
        return False
    return any(isinstance(p, dict) and p.get("description") for p in fr.get("play_by_play") or ())


def plays_of(fr) -> list:
    """Every play of a finished game: the full log, else the compact tape, else []."""
    if full_log(fr):
        return [p for p in fr.get("play_by_play") or () if isinstance(p, dict)]
    return tape_plays((fr or {}).get("tape"))


def has_plays(fr) -> bool:
    return full_log(fr) or bool(plays_of(fr))


# ── Small helpers ────────────────────────────────────────────────────────

def pts(v) -> str:
    """69.0 -> '69', 58.5 -> '58.5'."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return "0"
    return str(int(f)) if f == int(f) else f"{f:g}"


def word(n: int, cap: bool = False) -> str:
    """AP numbers: one through nine in words, 10 and up as numerals."""
    w = WORDS[n] if 0 <= n < len(WORDS) else str(n)
    return w[:1].upper() + w[1:] if cap else w


def ordinal(n) -> str:
    n = int(n or 0)
    return {1: "1st", 2: "2nd", 3: "3rd"}.get(n, f"{n}th")


def plural(n, one, many=None):
    return f"{n} {one if n == 1 else (many or one + 's')}"


def yards(n) -> str:
    n = abs(int(n or 0))
    return f"{word(n)} yard{'' if n == 1 else 's'}"


def clock(sec) -> str:
    try:
        sec = int(sec)
    except (TypeError, ValueError):
        return ""
    return f"{sec // 60}:{sec % 60:02d}"


def split(tagged):
    """'SB25 Miranda Mitchell' -> ('SB25', 'Miranda Mitchell'). A bare tag has no name."""
    s = str(tagged or "").strip()
    parts = s.split(" ", 1)
    if len(parts) == 2 and re.match(r"^[A-Z]{2}\d+$", parts[0]):
        return parts[0], parts[1]
    if re.fullmatch(r"[A-Z]{2}\d+", s):
        return s, ""
    return "", s


def tag(tagged) -> str:
    return split(tagged)[0]


def plain(tagged) -> str:
    return split(tagged)[1] or str(tagged or "")


def short(tagged) -> str:
    t, name = split(tagged)
    return f"{t} {name.split()[-1]}" if t and name else (name or t)


class Namer:
    """Full name the first time a player appears, then position tag and surname."""

    def __init__(self):
        self.seen = set()

    def __call__(self, tagged) -> str:
        t, name = split(tagged)
        if not name:
            return "a teammate"
        key = (t, name)
        if key in self.seen and t:
            return f"{t} {name.split()[-1]}"
        self.seen.add(key)
        return name


def other(side):
    return "away" if side == "home" else "home"


def side_of(p) -> str:
    """The side that had the ball at the snap."""
    return (p.get("snap_possession") or (p.get("analytics_before") or {}).get("possession")
            or p.get("possession") or "home")


def _num(pattern, desc, default=None):
    m = re.search(pattern, desc or "")
    return int(m.group(1)) if m else default


def _a(w):
    w = str(w or "x")
    if w[0].isdigit():
        return "an" if w[0] == "8" or w[:2] in ("11", "18") and len(w) in (2, 4, 5) else "a"
    if w.lower().startswith(("one", "uni", "eu")):
        return "a"
    return "an" if w[0].lower() in "aeiou" else "a"


def poss(name):
    return f"{name}'" if name.endswith("s") else f"{name}'s"


def _cap(s):
    return s[:1].upper() + s[1:]


def nullified(p) -> bool:
    pen = p.get("penalty") if isinstance(p.get("penalty"), dict) else None
    return bool(pen and (pen.get("nullified") or "play nullified" in (p.get("description") or "")))


def _by_tag(p, t, pool=("defenders", "players")):
    for key in pool:
        for x in p.get(key) or ():
            if isinstance(x, str) and tag(x) == t:
                return x
    return None


# ── The sentence ─────────────────────────────────────────────────────────

RUN_VERB = {"dive": "takes the dive", "sweep": "sweeps", "pitch": "takes the pitch", "power": "runs power",
            "counter": "runs a counter", "draw": "runs a draw", "jet": "takes the jet sweep",
            "keeper": "keeps it", "option": "runs the option"}
RUN_HEAD = {"jet": "Jet sweep"}
KICK_TO = {"quick_kick": ("chips a quick kick to", "Quick kick"), "territory": ("kicks to space for", "Kick to space"),
           "bomb": ("sends it deep for", "Deep kick"), "kick_lateral": ("kicks a lateral to", "Kick lateral")}


def _ret(ret, who="the return"):
    if ret is None:
        return ""
    return " There is no return." if ret == 0 else f" {_cap(who)} goes {yards(ret)}."


def _mark(p, lead, def_team, D, say):
    """An interception mark: who marked, her free kick, and where her team
    keeps the ball. `lead` holds {M} where the marker's name goes."""
    im = p.get("interception_mark") or {}
    M = say(im["marker"]) if im.get("marker") else D
    d = im.get("distance")
    dist = f"{word(d)} yard " if d else ""
    made = im.get("made")
    spot = im.get("delta_spot")
    keep = f" {def_team} keeps the ball at its own {spot}." if spot else f" {def_team} keeps the ball."
    kick = f"Her {dist}free kick is good." if made else f"Her {dist}free kick misses."
    head = f"Interception free kick good, {def_team}" if made else "Interception mark, free kick missed"
    return head, lead.format(M=M) + ", marks the interception and takes a free kick. " + kick + keep


def _last(name):
    """A defender's surname for a short headline ("Thompson")."""
    return name.split()[-1] if name else name


def describe(p, names, say):
    """(headline, sentence) for one play, or None when the play has no shape we know."""
    side = side_of(p)
    pt = p.get("play_type") or ""
    res = p.get("result") or ""
    desc = (p.get("description") or "").split(" | ")[0]
    y = int(round(p.get("yards") or 0))
    players = [x for x in (p.get("players") or []) if isinstance(x, str)]
    defenders = [x for x in (p.get("defenders") or []) if isinstance(x, str)]
    team = names.get(side) or side
    def_team = names.get(other(side)) or other(side)
    ret = _num(r"Returned (\d+)", desc)
    by = re.search(r"(?:INTERCEPTED|BLOCKED|caught) by ([A-Z]{2}\d+)", desc)
    picker = _by_tag(p, by.group(1)) if by else None
    D = say(picker or defenders[0]) if (picker or defenders) else def_team
    tail = f" {def_team} takes over on downs." if res == "turnover_on_downs" else ""

    if pt == "penalty" or (res == "penalty" and p.get("penalty")):
        pen = p.get("penalty") or {}
        name = (pen.get("name") or "a foul").replace("-", " ").lower()
        on = pen.get("on_team")
        who = say(f"{pen.get('player') or ''} {pen.get('player_name')}".strip()) if pen.get("player_name") else ""
        yds = pen.get("yards")
        text = f"Flag on {names.get(on) or on}, {name}" + (f" by {who}" if who else "") + (f", {yards(yds)}" if yds else "") + "."
        if pt != "penalty":
            return "Called back", "A flag wipes out the play. " + text
        return f"Flag on the {'offense' if on == side else 'defense'}", text

    if pt == "bonus_possession":
        m = re.search(r"BONUS POSSESSION\s*\W\s*(.*)", desc)
        text = m.group(1).rstrip(".") + "." if m else f"{team} gets a bonus possession."
        return f"Bonus possession, {team}", text
    if pt == "kneel":
        if "takes a knee" in desc and players:
            text = f"{say(players[0])} takes a knee and {team} runs out the clock."
        elif "play clock" in desc:
            text = f"{team} lets the play clock run out. Game over."
        else:
            text = f"{team} runs out the clock."
        return ("Turnover on downs" if res == "turnover_on_downs" else "Kneel"), text + tail

    if pt in ("place_kick", "drop_kick"):
        what = "field goal" if pt == "place_kick" else "snap kick"
        K = say(players[0]) if players else team
        d = _num(r"(\d+)\s*yd", desc)
        dist = f"{word(d)} yard " if d else ""
        if res == "successful_kick":
            return f"{_cap(what)}, {team}", f"{K} puts the {dist}{what} through."
        if res == "blocked_kick":
            blocker = picker or (players[1] if len(players) > 1 else None)
            bl = f" by {say(blocker)}" if blocker else ""
            rec = f"{def_team} recovers." if "Defense recovers" in desc else f"{team} falls on it."
            return "Kick blocked", f"{poss(K)} {what} is blocked{bl}. {rec}"
        if res == "snap_kick_recovery":
            return f"{_cap(what)} no good", f"{K} misses the {dist}{what}, but {team} keeps the ball."
        if res == "pindown":
            return f"Pindown, {team}", f"{K} misses the {dist}{what}, but it goes dead in the end zone for a pindown."
        if res == "missed_dk_return_td":
            return f"Return touchdown, {def_team}", f"{K} misses the {dist}{what}, and {D} takes the live ball back for a touchdown."
        m = re.search(r"returned[^,\]|]*?to (\d+)", desc)
        if m:
            return f"{_cap(what)} no good", f"{K} misses the {dist}{what}. {def_team} brings it out to the {m.group(1)}."
        if "Defense recovers" in desc:
            return f"{_cap(what)} no good", f"{K} misses the {dist}{what}, and {def_team} recovers the live ball."
        if "Kicking team recovers" in desc:
            return f"{_cap(what)} no good", f"{K} misses the {dist}{what}, and {team} recovers the live ball."
        return f"{_cap(what)} no good", f"{K} misses the {dist}{what}."

    if pt == "punt":
        K = say(players[0]) if players else team
        R = say(players[1]) if len(players) > 1 else def_team
        d = _num(r"punt → (\d+) yards", desc)
        if res == "punt_return_td":
            return f"Return touchdown, {def_team}", f"{K} punts, and {R} takes it all the way back for a touchdown."
        if res == "muffed_punt":
            if "Returner recovers" in desc:
                return "Muffed punt", f"{K} punts, and {R} muffs it but gets it back."
            return "Muffed punt, kicking team recovers", f"{K} punts, {R} muffs it, and {team} recovers."
        if res == "blocked_punt" or "BLOCKED" in desc:
            return "Punt blocked", f"{poss(K)} punt is blocked" + (f" by {D}." if picker else ".")
        m = re.search(r"returns (-?\d+) yards", desc)
        text = f"{K} punts{' ' + yards(d) if d else ''}."
        if m and len(players) > 1:
            text = f"{K} punts{' ' + yards(d) if d else ''}, and {R} returns it {yards(int(m.group(1)))}."
        return (f"Punt, {d} yards" if d else "Punt"), text

    if pt in ("run", "trick_play"):
        if not players:
            return None
        C = say(players[0])
        t = tag(players[0])
        m = re.search(re.escape(t) + r" ([A-Za-z][a-zA-Z ]*?) (?:→|via)", desc) if t else None
        kind = (m.group(1).lower() if m else (p.get("play_family") or "run").replace("_option", "").replace("_", " "))
        kind = re.sub(r"\bvp\b", "viper", re.sub(r"\bhb\b", "halfback", kind)).strip()
        if pt == "trick_play":
            via = f" through {say(players[1])}" if len(players) > 1 else ""
            verb = f"runs {_a(kind)} {kind}{via}"
        else:
            verb = RUN_VERB.get(kind, f"runs {_a(kind)} {kind}")
        head = RUN_HEAD.get(kind) or _cap(kind)
        if res == "touchdown":
            return f"Touchdown, {team}", (f"{C} {verb} and goes {yards(y)} for a touchdown." if y > 0 else f"{C} {verb} and scores.")
        if res == "safety":
            return f"Safety, {def_team}", f"{C} {verb} and is dropped in the end zone for a safety."
        if res == "fumble":
            return "Fumble", f"{C} {verb} and fumbles. {def_team} recovers."
        if "recovered by offense" in desc:
            return "Fumble, offense recovers", f"{C} {verb} and fumbles, but {team} falls on it."
        if y > 0:
            text = f"{C} {verb} for {yards(y)}" + (" and a first down." if res == "first_down" else ".")
            h = f"{head} for {y}" + (", first down" if res == "first_down" else "")
        elif y == 0:
            # Name the defender who made the stop when the engine recorded one.
            text = (f"{C} {verb} and {D} stops her for no gain." if defenders
                    else f"{C} {verb} and is stopped for no gain.")
            h = f"{head}, no gain"
        else:
            text = (f"{C} {verb} and {D} drops her for a loss of {yards(y)}." if defenders
                    else f"{C} {verb} and loses {yards(y)}.")
            h = (f"{head} stuffed by {_last(D)}, loss of {abs(y)}" if defenders and y <= -3
                 else f"{head}, loss of {abs(y)}")
        if res == "turnover_on_downs":
            h = "Turnover on downs"
        return h, text + tail

    if pt == "kick_pass":
        if not players:
            return None
        K = say(players[0])
        sub = p.get("kick_pass_subfamily") or ""
        verb_to, head = KICK_TO.get(sub, ("kicks to", "Kick pass"))
        if re.search(r"SACKED by", desc):
            sacker = _by_tag(p, _num_tag(r"SACKED by ([A-Z]{2}\d+)", desc))
            # D already named the first defender; naming her again would
            # switch to the short tag form in the same sentence.
            S = D if (not sacker or (not picker and defenders and sacker == defenders[0])) else say(sacker)
            head = "Turnover on downs" if res == "turnover_on_downs" else f"Sacked, loss of {abs(y)}"
            return head, f"{K} is sacked by {S} for a loss of {yards(y)}." + tail
        R = say(players[1]) if len(players) > 1 else ""
        aim = f" {verb_to} {R}" if R else f" {verb_to.rsplit(' ', 1)[0]}"
        if res == "kick_pass_incomplete":
            return f"{head}, incomplete", f"{K}{aim}. It falls incomplete."
        if res == "kick_pass_intercepted":
            return "Intercepted", f"{K}{aim}, and {D} picks it off." + _ret(ret)
        if res == "lateral_intercepted":
            return "Lateral picked off", f"{K}{aim}, and {D} picks off a lateral in the chain." + _ret(ret)
        if res == "int_return_td":
            back = f" {yards(ret)}" if ret else ""
            return f"Discount, {def_team}", f"{K}{aim}, and {D} picks it off and takes it back{back} for a discount."
        if res == "interception_mark":
            return _mark(p, f"{K}{aim}, and {{M}} intercepts it", def_team, D, say)
        if res == "fumble":
            return "Fumble", f"{K}{aim}, and the ball comes loose. {def_team} recovers."
        hands = ""
        if sub == "kick_lateral":
            chain = re.search(r"kick lateral: (.+?)(?: →\s*-?\d+\b| — |$)", desc)
            n = len(chain.group(1).split("→")) if chain else 0
            hands = f" The ball goes through {word(n)} hands" if n > 1 else ""
        if res == "touchdown":
            if hands:
                return f"Touchdown, {team}", f"{K}{aim}.{hands} for {_a(word(y))} {word(y)} yard touchdown."
            return f"Touchdown, {team}", f"{K}{aim}, who takes it {yards(y)} for a touchdown."
        first = " and a first down." if res == "first_down" else "."
        if hands:
            text = f"{K}{aim}.{hands} for {yards(y)}{first}" if y >= 0 else f"{K}{aim}.{hands} and loses {yards(y)}."
        elif y > 0:
            text = f"{K}{aim}, who gains {yards(y)}{first}"
        elif y == 0:
            text = f"{K}{aim}, who is stopped for no gain."
        else:
            text = f"{K}{aim}, who loses {yards(y)}."
        h = f"{head}, {y} yards" if y > 0 else (f"{head}, loss of {abs(y)}" if y < 0 else f"{head}, no gain")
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
            back = f" {yards(ret)}" if ret else ""
            return f"Discount, {def_team}", f"{D} steps in front of {_a(team)} {team} lateral and runs it back{back} for a discount."
        if res == "interception_mark":
            return _mark(p, f"{{M}} steps in front of {_a(team)} {team} lateral", def_team, D, say)
        if res == "lateral_intercepted":
            return "Lateral picked off", f"{start}, and {D} picks off a lateral." + _ret(ret)
        if res == "fumble":
            ft = re.search(r"FUMBLE by ([A-Z]{2}\d+)", desc)
            who = next((say(x) for x in players if ft and tag(x) == ft.group(1)), "the ball carrier")
            if ft and ft.group(1) == tag(players[0]):
                return "Fumble", f"{start} and fumbles it. {def_team} recovers."
            return "Fumble", f"{start}, and {who} fumbles it. {def_team} recovers."
        through = f" through {word(n)} hands" if n > 1 else ""
        if res == "touchdown":
            return f"Touchdown, {team}", f"{start} that goes{through} for {_a(word(y))} {word(y)} yard touchdown."
        if "recovered by offense" in desc:
            return "Fumble, offense recovers", f"{start}. The ball comes loose and {team} falls on it."
        if y > 0:
            text = f"{start} that goes{through} for {yards(y)}" + (" and a first down." if res == "first_down" else ".")
            h = f"Lateral chain for {y}" + (", first down" if res == "first_down" else "")
        else:
            text = f"{start} that goes{through} for no gain." if y == 0 else f"{start} that loses {yards(y)}."
            h = "Lateral chain, no gain" if y == 0 else f"Lateral chain, loss of {abs(y)}"
        if res == "turnover_on_downs":
            h = "Turnover on downs"
        return h, text + tail
    return None


def _num_tag(pattern, desc):
    m = re.search(pattern, desc or "")
    return m.group(1) if m else ""


def fallback(p):
    """Headline and sentence for a play `describe` has no shape for, with the codes taken out."""
    desc = (p.get("description") or "").split(" | ")[0]
    desc = re.sub(r"\[[^\]]*\]", "", desc)
    desc = re.sub(r"\b[A-Z]{2}\d+\b\s*", "", desc)
    desc = re.sub(r"^[A-Z ]+ — ", "", desc).replace("—", ",").replace("→", "for")
    desc = re.sub(r"\s+", " ", desc).strip(" ,")
    head = (p.get("result") or p.get("play_type") or "Play").replace("_", " ").capitalize()
    return head, (desc + ".") if desc and not desc.endswith((".", "!")) else desc


# ── Detail chips ─────────────────────────────────────────────────────────

CODE_SKIP = re.compile(r"(pursuit|pulls D|^VP |^VP$|^ZB|\b[A-Z]{2}\d+\b)")


def _bracket_chips(desc: str):
    out = []
    for group in re.findall(r"\[([^\]]+)\]", desc or ""):
        if group.lower().startswith("option read") or group.startswith("DECLINED"):
            continue
        if group.lower().startswith("missed:"):
            out.append("Missed: " + group.split(":", 1)[1].strip())
            continue
        m = re.match(r"Seagull (.+?) on the line sliding", group)
        if m:
            out.append(f"Seagull {m.group(1)} sliding on the line")
            continue
        m = re.match(r"Seagull (.+?) on the line$", group)
        if m:
            out.append(f"Seagull {m.group(1)} on the line")
            continue
        for item in [s.strip() for s in group.split(",")]:
            if not item or CODE_SKIP.search(item):
                continue
            m = re.match(r"(?:vs (\w+) D|DEF (\w+))$", item)
            if m:
                d = (m.group(1) or m.group(2)).replace('_', ' ')
                out.append(f"Against {'an' if d[:1].lower() in 'aeiou' else 'a'} {d} defense")
            elif item == "DEFENSE READ":
                out.append("The defense read it")
            elif re.search(r"[A-Z]{3,}", item):
                continue
            else:
                out.append(_cap(item))
    return out


def _segment_chips(desc: str):
    """Chips from the ' | ' tail of an engine string: challenges and timeouts."""
    out = []
    for seg in (desc or "").split(" | ")[1:]:
        m = re.match(r"CHALLENGE (.+?) — (?:call )?(\w+)", seg)
        if m:
            out.append(f"{m.group(1)} challenged, the call {m.group(2).lower()}")
            continue
        m = re.match(r"TIMEOUT (.+?) \(", seg)
        if m:
            out.append(f"Timeout, {m.group(1)}")
        elif seg.startswith("INJURY TIMEOUT"):
            out.append("Injury timeout")
    return out


def chips(p, names):
    """Detail chips: formation, reads, flags, timeouts. This is where the codes go."""
    out = []
    desc = p.get("description") or ""
    m = re.search(r"([A-Z][\w'. ]+?) reports as the Viper", desc)
    if m:
        out.append(f"{m.group(1).strip()} reports as the Viper")
    if "FAST BREAK" in desc:
        out.append("Fast break")
    form = (p.get("formation") or "").strip()
    if form:
        out.append(f"{form.replace('_', ' ').capitalize()} formation")
    o = p.get("option_read") or {}
    if isinstance(o, dict) and o.get("read_defender"):
        took = (o.get("defender_took") or "runner").replace("_", " ").replace("zeroback", "Zeroback")
        out.append(f"Option read: {plain(o['read_defender'])} took the {took}")
        if o.get("correct") is False:
            out.append("Wrong read")
    out += _bracket_chips(desc.split(" | ")[0])
    pen = p.get("penalty")
    if isinstance(pen, dict) and p.get("play_type") != "penalty":
        if p.get("result") == "penalty":
            out.append("Play wiped out by a flag")
        else:
            bit = f"Flag: {(pen.get('name') or 'foul').replace('-', ' ').lower()} on {names.get(pen.get('on_team')) or pen.get('on_team')}"
            if pen.get("yards"):
                bit += f", {yards(pen['yards'])}"
            if pen.get("declined"):
                bit += ", declined"
            out.append(bit)
    out += _segment_chips(desc)
    if "BELL" in desc or "+½" in desc:
        out.append("Bell, half a point to the defense")
    seen, uniq = set(), []
    for c in out:
        if c.lower() not in seen:
            seen.add(c.lower())
            uniq.append(c)
    return uniq


# ── One play, every part ─────────────────────────────────────────────────

KIND = {"run": "run", "trick_play": "run", "kick_pass": "kick", "lateral_chain": "lateral",
        "penalty": "flag", "place_kick": "fg", "drop_kick": "fg", "punt": "punt"}


def spot_long(fp, side, names):
    fp = int(round(fp or 0))
    if fp == 50:
        return "midfield"
    return f"the {names.get(side)} {max(fp, 0)}" if fp < 50 else f"the {names.get(other(side))} {max(100 - fp, 0)}"


def spot_short(fp, side, abbr):
    fp = int(round(fp or 0))
    if fp == 50:
        return "midfield"
    return f"{abbr.get(side, side)} {fp}" if fp < 50 else f"{abbr.get(other(side), '')} {100 - fp}"


def tone(p, delta, scorer_is_defense):
    """How the live feed colors a play: score, turnover, big, flag or nothing."""
    pt, res = p.get("play_type") or "", p.get("result") or ""
    if nullified(p):
        return "flag"
    if delta > 0:
        return "score"
    if res in TURNOVERS or res in ("turnover_on_downs", "missed_kick", "blocked_kick", "blocked_punt"):
        return "turnover"
    if pt == "bonus_possession":
        return "big"
    if pt in SCRIMMAGE and int(p.get("yards") or 0) >= 20:
        return "big"
    return ""


def lines(plays, names, abbr=None):
    """Every part of every play, in order: what both play pages show.

    names: {"home": team, "away": team}. abbr: {"home": "IND", ...}."""
    abbr = abbr or {}
    say = Namer()
    out = []
    prev_h = prev_a = 0.0
    for i, p in enumerate(plays):
        side = side_of(p)
        fp = int(round(p.get("field_position") or 0))
        down, togo = p.get("down"), p.get("yards_to_go")
        togo = int(round(togo or 0))
        hs, as_ = float(p.get("home_score") or 0), float(p.get("away_score") or 0)
        dh, da = hs - prev_h, as_ - prev_a
        prev_h, prev_a = hs, as_
        built = describe(p, names, say) or fallback(p)
        head, text = built
        pt = p.get("play_type") or ""
        goal = bool(togo and fp + togo >= 100)
        dist = "goal" if goal else str(togo)
        dd = f"{ordinal(down)} & {dist}" if down and togo else ""
        sit = f"{ordinal(down)} and {dist} at {spot_long(fp, side, names)}" if dd else ""
        delta = max(dh, da, 0)
        by = "home" if dh > da and dh > 0 else ("away" if da > 0 else "")
        out.append({
            "i": i, "q": int(p.get("quarter") or 0), "clock": clock(p.get("time_remaining")),
            "side": side, "fp": fp, "down": down, "togo": togo, "dd": dd, "sit": sit,
            "spot": spot_short(fp, side, abbr), "head": head, "text": text, "chips": chips(p, names),
            "hs": hs, "as": as_, "dh": dh, "da": da, "delta": delta, "by": by,
            "kind": KIND.get(pt, "other"), "tone": tone(p, delta, by and by != side),
            "pt": pt, "result": p.get("result") or "", "gain": int(round(p.get("yards") or 0)),
            "nullified": nullified(p), "flag": bool(p.get("penalty")) or pt == "penalty",
            "players": [x for x in (p.get("players") or []) if isinstance(x, str)],
        })
    return out


def one(p, names):
    """Headline and sentence for a single play read on its own (full names)."""
    return describe(p, names, Namer()) or fallback(p)
