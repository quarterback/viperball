"""Pixel faces built in code.

Every face is a 32 by 32 picture put together from layered parts: a head
shape, a skin tone, hair color and style, brows, eyes, a nose and a mouth,
then the clothes. Players wear their team's jersey with trim in the second
school color, and may wear a headband or eye black. Coaches wear a team polo
or quarter zip and may wear a headset, a cap or a visor; their hair grays
with age and men may have beards. Officials wear the striped shirt and the
black cap.

Everything about the person comes from her id, so the same id always gives
the same face. The colors come from the team, so a player who transfers
keeps her face and changes her jersey. `roster_salts` keeps two players on
the same roster from sharing a look: the later id rerolls until it differs.

The site serves these as small PNG files (see the face route in router.py).
"""
from __future__ import annotations

import glob
import hashlib
import io
import json
import os
from functools import lru_cache
from urllib.parse import quote

from engine.stable_hash import stable_hash

SIZE = 32
VERSION = "1"
OUTLINE = (26, 22, 26)
WHITE = (250, 250, 250)
PUPIL = (30, 26, 30)
NEUTRAL = ("#8c9198", "#efe6cf")  # practice gray with cream trim

Color = tuple


def _hex(h: str) -> Color:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _mul(c: Color, f: float) -> Color:
    return tuple(max(0, min(255, round(v * f))) for v in c)


def _mix(a: Color, b: Color, t: float) -> Color:
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def _lum(c: Color) -> float:
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


def _dist(a: Color, b: Color) -> float:
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


# ── Parts ────────────────────────────────────────────────────────────────

SKINS = [_hex(h) for h in (
    "#fbe0cc", "#f7d0aa", "#ecbc92", "#e0aa7c", "#d39a6a", "#c48a5c",
    "#b27650", "#a06a48", "#8e5c3c", "#805438", "#6e4630", "#62402c", "#4e3222",
)]

# (base, shade). The last three are the gray and white of age, never rolled
# for players.
HAIR = [(_hex(a), _hex(b)) for a, b in (
    ("#2b2626", "#141214"),  # black
    ("#3c2a24", "#2e201c"),  # dark brown
    ("#5e3c26", "#45291a"),  # brown
    ("#8a5a32", "#6a4224"),  # light brown
    ("#a46834", "#7f5128"),  # chestnut
    ("#b24a28", "#8a391f"),  # auburn
    ("#d0702e", "#a4541f"),  # ginger
    ("#c49452", "#98733f"),  # dark blond
    ("#e2c478", "#b49c60"),  # blond
)]
GRAY = (_hex("#a8a8ac"), _hex("#7e7e84"))
SILVER = (_hex("#d8d8da"), _hex("#b0b0b4"))

PLAYER_STYLES = ["crop", "long", "braids", "locs", "bob", "ponytail", "bun",
                 "puffs", "afro", "cornrows", "fringe", "high_pony"]
WOMAN_STYLES = ["crop", "long", "bob", "ponytail", "bun", "afro", "fringe", "braids", "locs"]
MAN_STYLES = ["crop", "buzz", "afro", "fade", "bald", "receding", "side_part", "long"]
EYES = ["open", "wide", "narrow", "lidded"]
BROWS = ["flat", "high", "angled", "thick"]
MOUTHS = ["smile", "flat", "grin", "smirk", "small"]
FACES = ["oval", "square", "round"]
HEADBANDS = ["none", "white", "trim", "jersey"]
COACH_HATS = ["none", "headset", "cap", "cap_headset", "visor", "visor_headset"]
COACH_TOPS = ["polo", "zip"]
GLASSES = ["none", "dark", "wire"]
BEARDS = ["none", "stubble", "mustache", "goatee", "full"]
REF_WOMAN = ["crop", "bun", "puffs", "ponytail", "long"]
REF_MAN = ["crop", "buzz", "bald", "fade", "receding"]


class _Dice:
    """A fixed stream of choices from an id. Same id, same choices."""

    def __init__(self, *parts):
        self.key = "|".join(str(p) for p in parts)
        self.buf = b""
        self.n = 0

    def roll(self, n: int) -> int:
        if len(self.buf) < 2:
            self.buf = hashlib.sha256(f"{self.key}#{self.n}".encode()).digest()
            self.n += 1
        v = int.from_bytes(self.buf[:2], "big")
        self.buf = self.buf[2:]
        return v % n

    def pick(self, seq):
        return seq[self.roll(len(seq))]

    def chance(self, pct: int) -> bool:
        return self.roll(100) < pct


# ── Drawing ──────────────────────────────────────────────────────────────

class _Canvas:
    def __init__(self):
        self.px = [[None] * SIZE for _ in range(SIZE)]

    def set(self, x, y, c):
        if 0 <= x < SIZE and 0 <= y < SIZE:
            self.px[y][x] = c

    def get(self, x, y):
        if 0 <= x < SIZE and 0 <= y < SIZE:
            return self.px[y][x]
        return None

    def hline(self, x0, x1, y, c):
        for x in range(x0, x1 + 1):
            self.set(x, y, c)

    def outline(self):
        add = []
        for y in range(SIZE):
            for x in range(SIZE):
                if self.px[y][x] is None and any(
                    self.get(x + dx, y + dy) not in (None, OUTLINE)
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                ):
                    add.append((x, y))
        for x, y in add:
            self.px[y][x] = OUTLINE

    def mirror(self):
        self.px = [list(reversed(r)) for r in self.px]

    def png(self, scale: int = 1) -> bytes:
        from PIL import Image
        im = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
        im.putdata([(*c, 255) if c else (0, 0, 0, 0) for r in self.px for c in r])
        if scale > 1:
            im = im.resize((SIZE * scale, SIZE * scale), Image.NEAREST)
        out = io.BytesIO()
        im.save(out, "PNG", optimize=True)
        return out.getvalue()


# Skin span (left, right) per row for each head shape. Rows 21 to 24 are the
# neck. Hair and hats sit on rows 2 to 9.
_HEAD = {
    "oval":   {10: (9, 22), 11: (9, 22), 12: (9, 22), 13: (9, 22), 14: (9, 22), 15: (9, 22),
               16: (10, 21), 17: (10, 21), 18: (10, 21), 19: (11, 20), 20: (12, 19)},
    "square": {10: (9, 22), 11: (9, 22), 12: (9, 22), 13: (9, 22), 14: (9, 22), 15: (9, 22),
               16: (9, 22), 17: (10, 21), 18: (10, 21), 19: (10, 21), 20: (11, 20)},
    "round":  {10: (10, 21), 11: (9, 22), 12: (9, 22), 13: (9, 22), 14: (9, 22), 15: (9, 22),
               16: (9, 22), 17: (10, 21), 18: (10, 21), 19: (11, 20), 20: (12, 19)},
}
# Short hair cap over the top of the head.
_DOME = {4: (15, 16), 5: (12, 19), 6: (11, 20), 7: (10, 21), 8: (10, 21), 9: (9, 22)}
_TIGHT = {5: (13, 18), 6: (11, 20), 7: (10, 21), 8: (10, 21), 9: (9, 22)}
_AFRO = {2: (13, 18), 3: (10, 21), 4: (9, 22), 5: (8, 23), 6: (7, 24), 7: (6, 25), 8: (6, 25),
         9: (5, 26), 10: (5, 26), 11: (5, 26), 12: (6, 25), 13: (6, 25), 14: (7, 24), 15: (8, 23)}


def _tex(style, x, y):
    """True where the hair takes its shade color."""
    if style in ("afro", "puffs"):
        return (x + 2 * y) % 5 == 0
    if style in ("locs", "cornrows", "braids"):
        return x % 2 == 0
    if style in ("buzz", "fade"):
        return (x + y) % 2 == 0
    return (x + 3 * y) % 4 == 0 and y < 10


def _hair_px(cv, style, x, y, hair):
    cv.set(x, y, hair[1] if _tex(style, x, y) else hair[0])


def _hair_back(cv, style, hair):
    """Hair that falls behind or beside the face, drawn first."""
    rows = {"long": 23, "braids": 23, "locs": 23, "bob": 18}.get(style)
    if rows:
        for y in range(9, rows + 1):
            for x in (8, 9, 10, 21, 22, 23):
                if style == "bob" and x in (8, 23) and y > 16:
                    continue
                _hair_px(cv, style, x, y, hair)
    if style == "afro":
        for y, (l, r) in _AFRO.items():
            for x in range(l, r + 1):
                _hair_px(cv, style, x, y, hair)
    if style == "ponytail":
        for y in range(9, 21):
            for x in (23, 24):
                if y < 11 and x == 24:
                    continue
                _hair_px(cv, "locs", x, y, hair)
        cv.set(24, 21, hair[1])
    if style == "high_pony":
        for (x, y) in ((22, 4), (23, 4), (23, 5), (24, 5), (24, 6), (25, 6), (24, 7), (25, 7),
                       (25, 8), (26, 8), (25, 9), (26, 9), (25, 10), (26, 11), (25, 12)):
            _hair_px(cv, "locs", x, y, hair)


def _hair_front(cv, style, hair, band=None, hat=False):
    """The hair over the head: dome, sideburns and top pieces."""
    if style == "bald":
        return
    if not hat:
        if style == "afro":
            for y, (l, r) in _AFRO.items():
                if y <= 9:
                    for x in range(l, r + 1):
                        _hair_px(cv, style, x, y, hair)
        elif style in ("cornrows", "buzz", "fade"):
            for y, (l, r) in _TIGHT.items():
                for x in range(l, r + 1):
                    _hair_px(cv, style, x, y, hair)
        elif style == "receding":
            for y, (l, r) in _DOME.items():
                for x in range(l, r + 1):
                    if y >= 6 and 12 <= x <= 19:
                        continue
                    _hair_px(cv, style, x, y, hair)
        else:
            for y, (l, r) in _DOME.items():
                for x in range(l, r + 1):
                    _hair_px(cv, style, x, y, hair)
        if style == "bun":
            for y, (l, r) in {1: (14, 17), 2: (13, 18), 3: (13, 18)}.items():
                for x in range(l, r + 1):
                    _hair_px(cv, "afro", x, y, hair)
        if style == "puffs":
            for cx in (9, 22):
                for y, (l, r) in {2: (cx - 1, cx + 1), 3: (cx - 2, cx + 2), 4: (cx - 2, cx + 2),
                                  5: (cx - 1, cx + 1)}.items():
                    for x in range(l, r + 1):
                        _hair_px(cv, "afro", x, y, hair)
        if style == "side_part":
            for y in range(5, 9):
                cv.set(13, y, hair[1])
        if style == "fringe":
            for x, depth in ((10, 11), (11, 11), (12, 10), (13, 10), (14, 10), (15, 10)):
                for y in range(10, depth + 1):
                    _hair_px(cv, style, x, y, hair)
    # sideburns, or long hair framing the face
    side_to = {"crop": 12, "fringe": 12, "side_part": 12, "ponytail": 12, "high_pony": 12,
               "bun": 12, "puffs": 12, "receding": 11, "fade": 10, "buzz": 10, "cornrows": 10,
               "long": 23, "braids": 23, "locs": 23, "bob": 18}.get(style, 0)
    for y in range(10, side_to + 1):
        for x in ((9, 22) if side_to < 14 else (9, 10, 21, 22)):
            _hair_px(cv, style, x, y, hair)
    if band is not None:
        l, r = (9, 22) if style != "afro" else (6, 25)
        if style in ("cornrows", "buzz", "fade"):
            l, r = 9, 22
        cv.hline(l, r, 9, band)


def _head(cv, shape, skin):
    shade = _mul(skin, 0.8)
    for y, (l, r) in _HEAD[shape].items():
        for x in range(l, r + 1):
            cv.set(x, y, skin)
        if y in (15, 19):
            cv.set(l, y, shade)
            cv.set(r, y, shade)
    for y in range(21, 25):
        cv.hline(13, 18, y, skin)
    # skin under the hair line, covered by the dome for most styles
    for y in range(6, 10):
        l, r = _DOME[y] if y in _DOME else (11, 20)
        cv.hline(max(l, 10), min(r, 21), y, skin)
    cv.hline(13, 18, 5, skin)


def _bald_shade(cv, skin):
    hi = _mix(skin, (255, 255, 255), 0.18)
    cv.set(12, 6, hi)
    cv.set(13, 6, hi)
    cv.set(11, 7, hi)


def _features(cv, skin, hair, eyes, brows, mouth, eye_black=False, gray_brows=False, wrinkles=False):
    shade = _mul(skin, 0.8)
    lip = _mul(skin, 0.56)
    brow = hair[1] if _lum(hair[0]) > 60 else hair[0]
    if _lum(brow) > _lum(skin) - 20:
        brow = _mul(skin, 0.6)
    if gray_brows:
        brow = GRAY[1]
    # brows
    if brows == "flat":
        for x in (12, 13, 18, 19):
            cv.set(x, 12, brow)
    elif brows == "high":
        for x in (12, 13, 18, 19):
            cv.set(x, 11, brow)
    elif brows == "angled":
        for x, y in ((12, 12), (13, 11), (18, 11), (19, 12)):
            cv.set(x, y, brow)
    else:
        for x in (11, 12, 13, 18, 19, 20):
            cv.set(x, 12, brow)
    # eyes (white then pupil looks to the right; the face may be mirrored)
    if eyes == "open":
        for x in (12, 18):
            cv.set(x, 14, WHITE)
            cv.set(x + 1, 14, PUPIL)
    elif eyes == "wide":
        for x in (12, 18):
            cv.set(x, 14, WHITE)
            cv.set(x + 1, 14, PUPIL)
            cv.set(x, 13, _mul(skin, 0.7))
            cv.set(x + 1, 13, _mul(skin, 0.7))
    elif eyes == "narrow":
        for x in (12, 13, 18, 19):
            cv.set(x, 14, PUPIL)
    else:  # lidded
        for x in (12, 18):
            cv.set(x, 14, PUPIL)
            cv.set(x + 1, 14, PUPIL)
            cv.set(x, 13, shade)
            cv.set(x + 1, 13, shade)
    if wrinkles:
        cv.set(11, 15, shade)
        cv.set(20, 15, shade)
        cv.hline(14, 17, 10, _mix(skin, shade, 0.6))
    if eye_black:
        for x in (12, 13, 18, 19):
            cv.set(x, 16, (20, 20, 20))
    # nose
    cv.set(15, 16, shade)
    cv.set(16, 17, shade)
    # mouth
    if mouth == "smile":
        for x, y in ((14, 18), (17, 18), (15, 19), (16, 19)):
            cv.set(x, y, lip)
    elif mouth == "flat":
        cv.hline(14, 17, 19, lip)
    elif mouth == "grin":
        cv.set(14, 18, lip)
        cv.set(17, 18, lip)
        cv.set(15, 18, WHITE)
        cv.set(16, 18, WHITE)
        cv.set(15, 19, lip)
        cv.set(16, 19, lip)
    elif mouth == "smirk":
        for x, y in ((15, 19), (16, 19), (17, 18)):
            cv.set(x, y, lip)
    else:
        cv.set(15, 19, lip)
        cv.set(16, 19, lip)


def _beard(cv, kind, skin, hair):
    if kind == "none":
        return
    if kind == "stubble":
        st = _mix(skin, hair[1], 0.35)
        for x, y in ((11, 19), (20, 19), (12, 20), (19, 20), (13, 20), (18, 20),
                     (14, 20), (17, 20), (15, 20), (16, 20), (10, 18), (21, 18)):
            if cv.get(x, y) == skin or cv.get(x, y) == _mul(skin, 0.8):
                cv.set(x, y, st)
        return
    if kind in ("mustache", "full"):
        cv.hline(13, 18, 18, hair[0])
        cv.set(13, 18, hair[1])
        cv.set(18, 18, hair[1])
    if kind in ("goatee", "full"):
        cv.hline(14, 17, 20, hair[0])
        cv.set(15, 20, hair[1])
        cv.set(14, 19, hair[0])
        cv.set(17, 19, hair[0])
    if kind == "full":
        for y in range(16, 21):
            row = [x for x in range(9, 23) if cv.get(x, y) not in (None,)]
            if not row:
                continue
            l, r = min(row), max(row)
            for x in (l, l + 1, r - 1, r):
                _hair_px(cv, "afro", x, y, hair)
        cv.hline(12, 19, 20, hair[0])
        cv.set(13, 20, hair[1])
        cv.set(18, 20, hair[1])


def _glasses(cv, kind):
    if kind == "none":
        return
    c = (34, 30, 34) if kind == "dark" else (196, 160, 72)
    for x0 in (11, 17):
        cv.hline(x0, x0 + 3, 13, c)
        cv.hline(x0, x0 + 3, 15, c)
        cv.set(x0, 14, c)
        cv.set(x0 + 3, 14, c)
    cv.hline(15, 16, 14, c)
    cv.set(10, 14, c)
    cv.set(21, 14, c)


# Body rows: (left, right) of the shirt.
_BODY = {25: (7, 24), 26: (5, 26), 27: (3, 28), 28: (1, 30), 29: (1, 30), 30: (1, 30), 31: (1, 30)}
_VNECK = {25: (12, 19), 26: (13, 18), 27: (14, 17)}


def _shirt(cv, main, trim, skin, kind):
    edge = _mul(main, 0.8) if _lum(main) > 40 else _mix(main, (90, 90, 96), 0.4)
    for y, (l, r) in _BODY.items():
        for x in range(l, r + 1):
            if kind == "stripes":
                c = (240, 240, 240) if (x // 2) % 2 == 0 else (25, 25, 25)
            else:
                c = main
            cv.set(x, y, c)
        if kind != "stripes":
            cv.set(l, y, edge)
            cv.set(r, y, edge)
    cv.hline(7, 12, 24, OUTLINE)
    cv.hline(19, 24, 24, OUTLINE)
    if kind == "zip":
        # quarter zip: collar up around the neck, zip down the middle
        cv.hline(12, 19, 24, trim)
        cv.hline(12, 19, 25, main)
        cv.set(12, 24, edge)
        cv.set(19, 24, edge)
        for y in range(25, 32):
            cv.set(15 if y % 2 else 16, y, trim)
        cv.hline(13, 18, 23, skin)
        return
    vt = (25, 25, 25) if kind == "stripes" else trim
    for y, (l, r) in _VNECK.items():
        cv.hline(l, r, y, skin)
        cv.set(l - 1, y, vt)
        cv.set(r + 1, y, vt)
    cv.set(14, 28, vt)
    cv.set(17, 28, vt)
    cv.set(15, 28, _mul(skin, 0.8))
    cv.set(16, 28, _mul(skin, 0.8))
    if kind == "jersey":
        for y in range(27, 32):
            for x in (7, 8, 23, 24):
                cv.set(x, y, trim)
    if kind == "polo":
        cv.set(9, 29, trim)
        cv.set(10, 29, trim)


def _headset(cv):
    band, cup, hi = (40, 40, 44), (70, 70, 76), (90, 90, 96)
    for y in range(4, 15):
        cv.set(8, y, band)
    for y in range(4, 7):
        cv.set(9, y, band)
    for y in range(14, 19):
        cv.set(7, y, cup)
        cv.set(8, y, band)
    cv.set(7, 15, hi)
    for x in range(9, 14):
        cv.set(x, 18, band)
    cv.set(14, 18, hi)


def _cap(cv, main, visor=False):
    dark = _mul(main, 0.78) if _lum(main) > 40 else _mix(main, (90, 90, 96), 0.35)
    if not visor:
        crown = {3: (13, 18), 4: (11, 20), 5: (10, 21), 6: (9, 22), 7: (9, 22), 8: (9, 22)}
        for y, (l, r) in crown.items():
            for x in range(l, r + 1):
                cv.set(x, y, main)
        cv.set(15, 2, main)
        cv.set(16, 2, main)
        for y in range(4, 9):
            cv.set(15, y, dark)
    else:
        cv.hline(9, 22, 8, main)
    cv.hline(9, 25, 9, dark)


def _team_pair(colors):
    """Shirt color and trim color from up to two hex colors."""
    cols = [c for c in (colors or []) if c]
    if not cols:
        cols = list(NEUTRAL)
    main = _hex(cols[0])
    trim = _hex(cols[1]) if len(cols) > 1 else None
    if _lum(main) > 225 and trim is not None:  # a white first color: wear the second
        main, trim = trim, main
    if trim is None or _dist(main, trim) < 60:
        trim = _hex("#f3e9d2") if _lum(main) < 150 else _hex("#1a1a1a")
    return main, trim


# ── People ───────────────────────────────────────────────────────────────

def player_traits(pid: str, salt: int = 0) -> dict:
    d = _Dice("p", pid, salt)
    t = {
        "skin": d.roll(len(SKINS)),
        "hair": d.roll(len(HAIR)),
        "style": d.pick(PLAYER_STYLES),
        "shape": d.pick(FACES),
        "eyes": d.pick(EYES),
        "brows": d.pick(BROWS),
        "mouth": d.pick(MOUTHS),
        "band": d.pick(HEADBANDS),
        "eye_black": d.chance(35),
        "mirror": d.chance(50),
    }
    return t


def _signature(t: dict):
    return (t["skin"] // 2, t["hair"], t["style"], t["band"])


def roster_salts(ids) -> dict:
    """{id: salt} so no two players on one roster share skin, hair and
    style. Ids are taken in sorted order; the first keeps her own face and
    a later one rerolls only on a clash, so a transfer rarely changes a face."""
    return dict(_roster_salts(tuple(sorted({str(i) for i in ids if i}))))


@lru_cache(maxsize=512)
def _roster_salts(ids: tuple):
    seen, out = set(), []
    for pid in ids:
        salt = 0
        for salt in range(16):
            sig = _signature(player_traits(pid, salt))
            if sig not in seen:
                break
        seen.add(sig)
        out.append((pid, salt))
    return tuple(out)


def draw_player(pid: str, colors=None, salt: int = 0) -> _Canvas:
    t = player_traits(pid, salt)
    main, trim = _team_pair(colors)
    skin, hair = SKINS[t["skin"]], HAIR[t["hair"]]
    band = {"none": None, "white": (240, 240, 236), "trim": trim, "jersey": main}[t["band"]]
    if band is not None and _dist(band, hair[0]) < 40:
        band = (240, 240, 236)
    cv = _Canvas()
    _hair_back(cv, t["style"], hair)
    _head(cv, t["shape"], skin)
    _hair_front(cv, t["style"], hair, band=band)
    _features(cv, skin, hair, t["eyes"], t["brows"], t["mouth"], eye_black=t["eye_black"])
    _shirt(cv, main, trim, skin, "jersey")
    cv.outline()
    if t["mirror"]:
        cv.mirror()
    return cv


def _gray_stage(d: _Dice, age: int) -> int:
    """0 none, 1 temples, 2 salt and pepper, 3 gray, 4 silver."""
    a = (age or 45) + d.roll(13) - 6
    return max(0, min(4, (a - 38) // 6))


def _aged_hair(hair, stage):
    if stage <= 1:
        return hair
    if stage == 2:
        return (hair[0], GRAY[0])
    return GRAY if stage == 3 else SILVER


def _norm_gender(d: _Dice, gender: str) -> str:
    g = (gender or "").lower()
    if g in ("male", "m", "man"):
        return "m"
    if g in ("female", "f", "woman"):
        return "f"
    return "f" if d.chance(50) else "m"


def coach_traits(cid: str, gender: str = "", age: int = 0) -> dict:
    d = _Dice("c", cid)
    g = _norm_gender(d, gender)
    t = {
        "g": g,
        "skin": d.roll(len(SKINS)),
        "hair": d.roll(len(HAIR)),
        "style": d.pick(WOMAN_STYLES if g == "f" else MAN_STYLES),
        "shape": d.pick(FACES),
        "eyes": d.pick(EYES),
        "brows": d.pick(BROWS),
        "mouth": d.pick(MOUTHS),
        "hat": d.pick(COACH_HATS),
        "top": d.pick(COACH_TOPS),
        "glasses": d.pick(GLASSES) if d.chance(40) else "none",
        "beard": d.pick(BEARDS) if g == "m" else "none",
        "gray": _gray_stage(d, age),
        "mirror": d.chance(50),
    }
    return t


def draw_coach(cid: str, colors=None, gender: str = "", age: int = 0) -> _Canvas:
    t = coach_traits(cid, gender, age)
    main, trim = _team_pair(colors)
    skin = SKINS[t["skin"]]
    hair = _aged_hair(HAIR[t["hair"]], t["gray"])
    hat = t["hat"]
    capped = hat.startswith("cap")
    cv = _Canvas()
    _hair_back(cv, t["style"] if not (capped and t["style"] == "afro") else "crop", hair)
    _head(cv, t["shape"], skin)
    if t["style"] == "bald" and not capped:
        _bald_shade(cv, skin)
    _hair_front(cv, t["style"], hair, hat=capped)
    if t["gray"] == 1:
        for y in range(10, 13):
            for x in (9, 22):
                if cv.get(x, y) is not None and cv.get(x, y) != skin:
                    cv.set(x, y, GRAY[0])
    _features(cv, skin, hair, t["eyes"], t["brows"], t["mouth"],
              gray_brows=t["gray"] >= 3, wrinkles=t["gray"] >= 3)
    _beard(cv, t["beard"], skin, hair)
    _glasses(cv, t["glasses"])
    if capped:
        _cap(cv, main)
    elif hat.startswith("visor"):
        _cap(cv, main, visor=True)
    if hat.endswith("headset"):
        _headset(cv)
    _shirt(cv, main, trim, skin, t["top"])
    cv.outline()
    if t["mirror"]:
        cv.mirror()
    return cv


def referee_traits(rid: str, gender: str = "", age: int = 0) -> dict:
    d = _Dice("r", rid)
    g = _norm_gender(d, gender)
    return {
        "g": g,
        "skin": d.roll(len(SKINS)),
        "hair": d.roll(len(HAIR)),
        "style": d.pick(REF_WOMAN if g == "f" else REF_MAN),
        "shape": d.pick(FACES),
        "eyes": d.pick(EYES),
        "brows": d.pick(BROWS),
        "mouth": d.pick(MOUTHS),
        "beard": d.pick(BEARDS) if g == "m" else "none",
        "gray": _gray_stage(d, age),
        "mirror": d.chance(50),
    }


def draw_referee(rid: str, gender: str = "", age: int = 0) -> _Canvas:
    t = referee_traits(rid, gender, age)
    skin = SKINS[t["skin"]]
    hair = _aged_hair(HAIR[t["hair"]], t["gray"])
    cv = _Canvas()
    _hair_back(cv, t["style"], hair)
    _head(cv, t["shape"], skin)
    if t["style"] in ("puffs", "bun"):
        _hair_front(cv, t["style"], hair)
    _hair_front(cv, t["style"] if t["style"] not in ("puffs", "bun") else "crop", hair, hat=True)
    _features(cv, skin, hair, t["eyes"], t["brows"], t["mouth"],
              gray_brows=t["gray"] >= 3, wrinkles=t["gray"] >= 3)
    _beard(cv, t["beard"], skin, hair)
    _cap(cv, (22, 22, 22))
    _shirt(cv, (240, 240, 240), (25, 25, 25), skin, "stripes")
    cv.outline()
    if t["mirror"]:
        cv.mirror()
    return cv


def combination_counts() -> dict:
    """How many different faces each kind can take, before colors."""
    base = len(SKINS) * len(FACES) * len(EYES) * len(BROWS) * len(MOUTHS) * 2  # 2: facing
    player = base * len(HAIR) * len(PLAYER_STYLES) * len(HEADBANDS) * 2  # 2: eye black
    hair_c = len(HAIR) * 3 + 2  # own color, with gray temples, or salt and pepper; or all gray or silver
    coach_w = base * len(WOMAN_STYLES) * len(COACH_HATS) * len(COACH_TOPS) * len(GLASSES)
    coach_m = base * len(MAN_STYLES) * len(COACH_HATS) * len(COACH_TOPS) * len(GLASSES) * len(BEARDS)
    ref = base * (len(REF_WOMAN) + len(REF_MAN) * len(BEARDS))
    return {
        "player": player,
        "coach": (coach_w + coach_m) * hair_c,
        "referee": ref * hair_c,
    }


def part_counts() -> dict:
    """How many choices each part has, for the faces page."""
    return {
        "skins": len(SKINS), "hair_colors": len(HAIR), "player_styles": len(PLAYER_STYLES),
        "woman_styles": len(WOMAN_STYLES), "man_styles": len(MAN_STYLES), "shapes": len(FACES),
        "eyes": len(EYES), "brows": len(BROWS), "mouths": len(MOUTHS),
        "headbands": len(HEADBANDS), "hats": len(COACH_HATS), "glasses": len(GLASSES),
        "beards": len(BEARDS), "gray_stages": 5,
    }


# ── PNG cache and URLs ──────────────────────────────────────────────────

def _key(colors) -> str:
    return "-".join(c.lstrip("#").lower() for c in (colors or []) if c)[:13]


def _colors_from_key(k: str):
    out = []
    for part in (k or "").split("-")[:2]:
        if len(part) == 6 and all(ch in "0123456789abcdef" for ch in part.lower()):
            out.append("#" + part.lower())
    return out


@lru_cache(maxsize=8192)
def face_png(kind: str, fid: str, k: str = "", s: int = 0, g: str = "", a: int = 0, scale: int = 1) -> bytes:
    colors = _colors_from_key(k)
    if kind == "c":
        cv = draw_coach(fid, colors, g, a)
    elif kind == "r":
        cv = draw_referee(fid, g, a)
    else:
        cv = draw_player(fid, colors, int(s or 0))
    return cv.png(scale)


def _q(fid) -> str:
    return quote(str(fid), safe="-_.")


def player_url(pid: str, colors=None, salt: int = 0) -> str:
    url = f"/stats/face/p/{_q(pid)}.png?v={VERSION}&k={_key(colors)}"
    return url + (f"&s={salt}" if salt else "")


def coach_url(cid: str, colors=None, gender: str = "", age: int = 0) -> str:
    g = {"male": "m", "female": "f"}.get((gender or "").lower(), "")
    return f"/stats/face/c/{_q(cid)}.png?v={VERSION}&k={_key(colors)}&g={g}&a={int(age or 0)}"


def referee_url(rid: str, gender: str = "", age: int = 0) -> str:
    return f"/stats/face/r/{_q(rid)}.png?v={VERSION}&g={gender or ''}&a={int(age or 0)}"


# ── Team colors ──────────────────────────────────────────────────────────

_DATA = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")

# National team kits for the international game: two color names each.
NATION_COLORS = {
    "USA": ("Navy", "Red"), "CAN": ("Red", "White"), "BRA": ("Yellow", "Green"),
    "ARG": ("Sky Blue", "White"), "MEX": ("Green", "Red"), "COL": ("Yellow", "Navy"),
    "CHI": ("Red", "Navy"), "PER": ("White", "Red"), "ECU": ("Yellow", "Blue"),
    "URU": ("Sky Blue", "Black"), "VEN": ("Maroon", "Gold"), "PAR": ("Red", "White"),
    "BOL": ("Green", "Yellow"), "NGA": ("Green", "White"), "RSA": ("Green", "Gold"),
    "GHA": ("White", "Black"), "KEN": ("Red", "Green"), "EGY": ("Red", "Black"),
    "MAR": ("Red", "Green"), "CMR": ("Green", "Red"), "SEN": ("White", "Green"),
    "CIV": ("Orange", "Green"), "TAN": ("Green", "Blue"), "KSA": ("Green", "White"),
    "IRN": ("White", "Red"), "ISR": ("Blue", "White"), "UAE": ("White", "Red"),
    "ETH": ("Green", "Yellow"), "UGA": ("Yellow", "Black"), "COD": ("Sky Blue", "Red"),
    "MDG": ("Red", "Green"), "RWA": ("Sky Blue", "Yellow"), "TOG": ("Yellow", "Green"),
    "AGO": ("Red", "Black"), "MWI": ("Red", "Black"), "CAF": ("Royal Blue", "Yellow"),
    "GIN": ("Red", "Yellow"), "YEM": ("Red", "Black"), "SWE": ("Yellow", "Blue"),
    "GER": ("White", "Black"), "NED": ("Orange", "Navy"), "FRA": ("Navy", "White"),
    "GBR": ("Navy", "Red"), "NOR": ("Red", "Navy"), "DEN": ("Red", "White"),
    "FIN": ("White", "Blue"), "ESP": ("Red", "Gold"), "ITA": ("Royal Blue", "White"),
    "POL": ("White", "Red"), "CZE": ("Red", "Blue"), "IRL": ("Green", "White"),
    "POR": ("Maroon", "Green"), "BEL": ("Red", "Black"), "UKR": ("Yellow", "Blue"),
    "JPN": ("Navy", "White"), "KOR": ("Red", "Black"), "RUS": ("White", "Blue"),
    "CHN": ("Red", "Yellow"), "IND": ("Royal Blue", "Orange"), "THA": ("Blue", "Red"),
    "KAZ": ("Sky Blue", "Yellow"), "TUR": ("Red", "White"), "UZB": ("White", "Sky Blue"),
    "MGL": ("Red", "Blue"), "VNM": ("Red", "Yellow"), "LAO": ("Red", "Navy"),
    "KHM": ("Blue", "Red"), "MYS": ("Yellow", "Black"), "AUS": ("Gold", "Green"),
    "NZL": ("Black", "White"), "PHI": ("Blue", "Red"), "JAM": ("Gold", "Green"),
    "INA": ("Red", "White"), "CUB": ("Red", "Blue"), "DOM": ("Blue", "Red"),
    "PNG": ("Black", "Red"), "FIJ": ("White", "Black"), "TTO": ("Red", "Black"),
    "CRC": ("Red", "Navy"), "PAN": ("Red", "Blue"), "GUA": ("Sky Blue", "White"),
    "HON": ("Navy", "White"), "HAI": ("Blue", "Red"), "SAM": ("Blue", "White"),
    "NIC": ("Blue", "White"), "SLV": ("Blue", "White"),
}

# Pairs used for a team the data has no colors for, picked by its name.
_FALLBACK = [("Navy", "Gold"), ("Maroon", "White"), ("Green", "Gold"), ("Royal Blue", "White"),
             ("Black", "Orange"), ("Purple", "Gold"), ("Red", "Black"), ("Teal", "White"),
             ("Burnt Orange", "White"), ("Columbia Blue", "Navy"), ("Crimson", "Gray"),
             ("Forest Green", "Cream")]


@lru_cache(maxsize=1)
def _team_index() -> dict:
    """{lowercase team name, id or abbreviation: [color names]} from every
    league's team files. College schools win a clash."""
    idx = {}
    dirs = [os.path.join(_DATA, "teams")] + sorted(
        p for p in glob.glob(os.path.join(_DATA, "*_teams")) if os.path.isdir(p))
    for d in dirs:
        for path in sorted(glob.glob(os.path.join(d, "**", "*.json"), recursive=True)):
            try:
                with open(path) as f:
                    data = json.load(f)
            except Exception:
                continue
            if not isinstance(data, dict):
                continue
            ti = data.get("team_info") or {}
            cols = ti.get("colors") or []
            if not cols:
                continue
            name = ti.get("school_name") or ""
            keys = {name, ti.get("school_id"), ti.get("abbreviation"),
                    os.path.splitext(os.path.basename(path))[0],
                    f"{name} {ti.get('mascot') or ''}".strip()}
            for k in keys:
                if k:
                    idx.setdefault(str(k).lower().replace("_", " "), list(cols))
    for code, cols in NATION_COLORS.items():
        idx.setdefault(code.lower(), list(cols))
    return idx


def team_color_names(team: str) -> list:
    """Color names for a team, nation or school, from the data. Empty when
    the name is empty; a fixed pair picked from the name when unknown."""
    if not team:
        return []
    k = str(team).strip().lower().replace("_", " ")
    idx = _team_index()
    if k in idx:
        return idx[k]
    if k.replace("-", " ") in idx:
        return idx[k.replace("-", " ")]
    return list(_FALLBACK[stable_hash(k) % len(_FALLBACK)])


def team_hex(team: str, names_to_hex: dict) -> list:
    """Two hex colors for a team; any name the map lacks is skipped."""
    names = team_color_names(team)
    out = [names_to_hex[n.lower()] for n in names if n and n.lower() in names_to_hex][:2]
    if not out and team:
        a, b = _FALLBACK[stable_hash(str(team).lower()) % len(_FALLBACK)]
        out = [names_to_hex.get(a.lower(), NEUTRAL[0]), names_to_hex.get(b.lower(), NEUTRAL[1])]
    return out


@lru_cache(maxsize=1)
def _name_sets():
    def load(fn):
        out = set()
        try:
            with open(os.path.join(_DATA, "name_pools", fn)) as f:
                data = json.load(f)
            for names in (data.values() if isinstance(data, dict) else [data]):
                out.update(n.lower() for n in names if isinstance(n, str))
        except Exception:
            pass
        return out
    return load("first_names.json"), load("male_first_names.json")


def gender_from_first_name(first: str) -> str:
    """'f' or 'm' when the name pools say so, '' when the name is in both or
    neither (the face then picks from the id)."""
    k = (first or "").strip().lower()
    women, men = _name_sets()
    if k in women and k not in men:
        return "f"
    if k in men and k not in women:
        return "m"
    return ""
