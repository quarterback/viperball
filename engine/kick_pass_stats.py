"""Kick-pass passing and receiving numbers for one player in one game.

The engine keeps a ``game_kick_pass_yards`` counter that both the kicker and
the receiver add to. For a long time the player box exported that counter
as ``kick_pass_yards`` and gave the kicker and the target the same
``kick_pass_tds`` credit, so a player who both kicked and caught passes had
the two added together, and one kick-pass score counted as a passing TD
and a receiving TD under one name.

New results export passing under ``kick_pass_yards`` / ``kick_pass_tds``
and receiving under ``kick_pass_receiving_yards`` /
``kick_pass_receiving_tds``. ``split_kick_pass`` returns those four values
for any saved box, old or new, so season totals and pages agree.
"""
from __future__ import annotations

KEYS = ("kick_pass_yards", "kick_pass_tds",
        "kick_pass_receiving_yards", "kick_pass_receiving_tds")


def split_kick_pass(p: dict) -> dict:
    """Return passing and receiving yards and TDs for one player box.

    A box from before the split has no ``kick_pass_receiving_tds``. Its
    yards may still have the separate passing and receiving counters; its
    TDs do not, so they go to passing for a player who kicked passes and
    to receiving for one who only caught them.
    """
    p = p or {}
    combined = p.get("kick_pass_yards", p.get("game_kick_pass_yards", 0)) or 0
    tds = p.get("kick_pass_tds", p.get("game_kick_pass_tds", 0)) or 0
    threw = (p.get("kick_passes_thrown", p.get("game_kick_passes_thrown", 0)) or 0) > 0
    if "kick_pass_receiving_tds" in p:
        return {
            "kick_pass_yards": p.get("kick_pass_passing_yards", combined) or 0,
            "kick_pass_tds": tds,
            "kick_pass_receiving_yards": p.get("kick_pass_receiving_yards", 0) or 0,
            "kick_pass_receiving_tds": p.get("kick_pass_receiving_tds", 0) or 0,
        }
    passing = p.get("kick_pass_passing_yards")
    receiving = p.get("kick_pass_receiving_yards")
    return {
        "kick_pass_yards": passing if passing is not None else (combined if threw else 0),
        "kick_pass_tds": tds if threw else 0,
        "kick_pass_receiving_yards": receiving if receiving is not None else (0 if threw else combined),
        "kick_pass_receiving_tds": 0 if threw else tds,
    }


def with_split(p: dict) -> dict:
    """A copy of a player box with the four kick-pass keys split."""
    out = dict(p or {})
    out.update(split_kick_pass(out))
    return out
