"""Which games keep their full play by play, and the compact tape every game keeps.

The engine produces every play to simulate a game, but most finished games
are never opened again. Keeping all of that costs about 850 KB per game, or
about a gigabyte of memory and disk for a college season. So a finished game
keeps its full play by play only when a human controlled team played in it,
or when the season's keep_play_by_play setting is on (off by default).

Every other game keeps its score, team stats, player box lines, drive
summary and coaching records, plus a short play log with only the fields
the game reads later:

- engine/coach_learning.py: play values, situation cells, Seagull motion,
  rush calls (coach learning in a dynasty offseason)
- engine/fingerprint.py: team identity
- the ratings and team stats pages: quarter by quarter scoring

Every game, trimmed or not, also keeps a compact tape (`fr["tape"]`): for
each play just the fields the play sentence builder (stats_site/play_text.py)
and the two field views read. Columns instead of one dict per play, names
and lineups stored once in a table, then zlib and base64 so it sits in
memory, in the box score row and in a save file as one short string (about
10 KB a game). `tape_plays` turns it back into play dicts with the same keys
as the full play by play, so the pages read either one the same way.
"""

from __future__ import annotations

import base64
import json
import zlib

_PLAY_KEYS = ("snap_possession", "possession", "play_type", "play_family",
              "down", "yards_to_go", "field_position", "result", "yards",
              "quarter", "home_score", "away_score",
              # The scoring ledger tells a lateral touchdown from a rushing
              # one by the play's lateral count.
              "laterals",
              # The analytics state before and after each snap: expected
              # points, decision value, Delta and Deserve to Win need it for
              # every game, not only the human teams' (about 2.8 KB a game
              # compressed).
              "analytics_before", "analytics_resolution", "analytics_terminal_kick")
_MOTION_KEYS = ("seagull_line", "seagull_viper", "defense_seagull")
_CALL_KEYS = ("defending_side", "intended_rushers")

TAPE_VERSION = 1

# Plain columns: tape key -> play_by_play key.
_COLS = (("q", "quarter"), ("t", "time_remaining"), ("dn", "down"), ("tg", "yards_to_go"),
         ("fp", "field_position"), ("s", "snap_possession"), ("po", "possession"),
         ("pt", "play_type"), ("pf", "play_family"), ("r", "result"), ("y", "yards"),
         ("hs", "home_score"), ("as", "away_score"), ("d", "description"),
         ("fm", "formation"), ("ks", "kick_pass_subfamily"), ("lat", "laterals"))
_PEN_KEYS = ("name", "yards", "on_team", "player", "player_name", "declined", "nullified", "phase")
_WIDTH_KEYS = ("snap_x", "end_x", "side_label", "hash")
_READ_KEYS = ("read_defender", "defender_took", "correct")
# Interception mark (the player who marked, free kick distance, made, the
# Delta spot her team kept the ball at): column "im".


def trim(fr: dict) -> dict:
    """A game result with the short play log in place of the full one."""
    if not fr or fr.get("trimmed"):
        return fr
    out = {k: v for k, v in fr.items() if k != "play_by_play"}
    plays = []
    for p in fr.get("play_by_play") or ():
        q = {k: p[k] for k in _PLAY_KEYS if k in p}
        motion = p.get("motion")
        if motion:
            q["motion"] = {k: motion[k] for k in _MOTION_KEYS if k in motion} or {"present": True}
        penalty = p.get("penalty")
        if penalty:
            q["penalty"] = ({"nullified": bool(penalty.get("nullified"))}
                            if isinstance(penalty, dict) else penalty)
        call = p.get("defensive_call")
        if call:
            q["defensive_call"] = {k: call.get(k) for k in _CALL_KEYS}
        plays.append(q)
    out["play_by_play"] = plays
    out["trimmed"] = True
    if "tape" not in out and fr.get("play_by_play"):
        out["tape"] = encode_tape(fr["play_by_play"])
    return out


def keeps_full(season, game) -> bool:
    if getattr(season, "keep_play_by_play", False):
        return True
    human = getattr(season, "human_teams", None) or ()
    return game.home_team in human or game.away_team in human


def keep(season, game, result: dict) -> dict:
    """What a finished game stores: the full result with its tape, or the trimmed one."""
    if keeps_full(season, game):
        if result.get("play_by_play") and "tape" not in result:
            result["tape"] = encode_tape(result["play_by_play"])
        return result
    return trim(result)


# ── The compact tape ─────────────────────────────────────────────────────

def _num(v):
    if isinstance(v, float) and v == int(v):
        return int(v)
    if isinstance(v, float):
        return round(v, 2)
    return v


def encode_tape(plays) -> str:
    """The compact tape string for a full play by play list."""
    names: dict = {}
    lineups: dict = {}

    def nm(label):
        if not isinstance(label, str) or not label:
            return None
        if label not in names:
            names[label] = len(names)
        return names[label]

    def lineup(labels):
        if not labels:
            return None
        key = tuple(nm(x) for x in labels)
        if key not in lineups:
            lineups[key] = len(lineups)
        return lineups[key]

    cols: dict = {k: [] for k, _ in _COLS}
    for k in ("P", "D", "pen", "w", "or", "lo", "ld", "im", "xiii"):
        cols[k] = []
    for p in plays or ():
        if not isinstance(p, dict):
            continue
        side = (p.get("snap_possession") or (p.get("analytics_before") or {}).get("possession")
                or p.get("possession"))
        for k, src in _COLS:
            v = side if k == "s" else p.get(src)
            cols[k].append(_num(v) if v not in ("", None) else None)
        cols["P"].append([nm(x) for x in (p.get("players") or []) if isinstance(x, str)] or None)
        cols["D"].append([nm(x) for x in (p.get("defenders") or []) if isinstance(x, str)] or None)
        pen = p.get("penalty")
        cols["pen"].append([_num(pen.get(k)) for k in _PEN_KEYS] if isinstance(pen, dict) else None)
        w = p.get("width")
        cols["w"].append([_num(w.get(k)) for k in _WIDTH_KEYS] if isinstance(w, dict) else None)
        o = p.get("option_read")
        cols["or"].append([nm(o.get("read_defender")), o.get("defender_took"), o.get("correct")]
                          if isinstance(o, dict) and o.get("read_defender") else None)
        im = p.get("interception_mark")
        cols["im"].append([nm(im.get("marker")), im.get("distance"), bool(im.get("made")),
                           im.get("delta_spot")] if isinstance(im, dict) else None)
        lu = p.get("snap_lineup") or {}
        cols["lo"].append(lineup(lu.get("offense")))
        cols["ld"].append(lineup(lu.get("defense")))
        roles = {**(lu.get("offense_roles") or {}), **(lu.get("defense_roles") or {})}
        from .thirteen import TAGS
        expansion = {TAGS[role]: nm(name) for name, role in roles.items() if role in TAGS}
        cols["xiii"].append(
            [expansion, nm(lu.get("snap_recipient")), lu.get("wide_monitor_depth"), lu.get("rover_depth")]
            if expansion else None)
    # A column that is empty for every play is left out.
    cols = {k: v for k, v in cols.items() if any(x is not None for x in v)}
    doc = {"v": TAPE_VERSION, "n": list(names), "L": [list(k) for k in lineups], "c": cols,
           "len": sum(1 for p in plays or () if isinstance(p, dict))}
    raw = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return base64.b64encode(zlib.compress(raw, 9)).decode("ascii")


def tape_plays(tape) -> list:
    """Play dicts (play_by_play keys) from a compact tape string. [] when it can't be read."""
    if not tape or not isinstance(tape, str):
        return []
    try:
        doc = json.loads(zlib.decompress(base64.b64decode(tape)).decode("utf-8"))
    except (ValueError, zlib.error):
        return []
    if not isinstance(doc, dict) or doc.get("v") != TAPE_VERSION:
        return []
    names, lineups, cols, n = doc.get("n") or [], doc.get("L") or [], doc.get("c") or {}, int(doc.get("len") or 0)

    def col(k):
        v = cols.get(k)
        return v if isinstance(v, list) and len(v) == n else [None] * n

    def label(i):
        return names[i] if isinstance(i, int) and 0 <= i < len(names) else None

    def labels(ids):
        return [x for x in (label(i) for i in ids or ()) if x]

    plain = [(src, col(k)) for k, src in _COLS]
    P, D, pen, w, orr, lo, ld, im = (col(k) for k in ("P", "D", "pen", "w", "or", "lo", "ld", "im"))
    expansion = col("xiii")
    out = []
    for i in range(n):
        p = {src: c[i] for src, c in plain}
        p["formation"] = p.get("formation") or ""
        p["kick_pass_subfamily"] = p.get("kick_pass_subfamily") or ""
        p["description"] = p.get("description") or ""
        p["players"] = labels(P[i])
        p["defenders"] = labels(D[i])
        p["penalty"] = dict(zip(_PEN_KEYS, pen[i])) if pen[i] else None
        p["width"] = dict(zip(_WIDTH_KEYS, w[i])) if w[i] else None
        p["option_read"] = ({"read_defender": label(orr[i][0]), "defender_took": orr[i][1],
                             "correct": orr[i][2]} if orr[i] else None)
        if im[i]:
            p["interception_mark"] = {"marker": label(im[i][0]), "distance": im[i][1],
                                      "made": im[i][2], "delta_spot": im[i][3]}
        lineup = {}
        for key, ids in (("offense", lo[i]), ("defense", ld[i])):
            if isinstance(ids, int) and 0 <= ids < len(lineups):
                lineup[key] = labels(lineups[ids])
        if expansion[i]:
            roles, recipient, monitor_depth, rover_depth = expansion[i]
            lineup.update(expansion={role: label(name) for role, name in roles.items()},
                          snapper=label(roles.get("CC")), snap_recipient=label(recipient),
                          wide_monitor_depth=monitor_depth, rover_depth=rover_depth)
        p["snap_lineup"] = lineup or None
        out.append(p)
    return out
