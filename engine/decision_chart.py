"""The coach's charts: when to elect, and what to call on 6th down.

Pure functions the engine's coaches and the stats site's chart page both
use, so the page shows the same sums the coaches run.

Elects. A team due a Delta restart that is tied or trailing may take a punt
from the scoring team's own 20 instead. Early, the choice is field position:
the punt is worth a start at the own 30.7 (returns average the own 33, less
the risk of a lost muff, plus the chance of a return discount), so the gain
over the Delta spot shrinks a yard for every point of deficit. How many
yards a head coach wants before she elects comes from her own traits
(``elect_margin``). Late in a half the chance to win decides, and a drive
that has no time to score is worth less than a return that might.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

from . import punting as PUNT
from .game_management import _convolve, possession_points

# What a kickoff punt is worth to the receiving team, as the start spot
# worth the same, by the kicking team's yard line (750 forced kickoff
# punts, plus 250 from the own 15; December 7, 2026).
ELECT_VALUE = {15: 35.5, 20: 30.7, 25: 27.1, 30: 23.3}
# Where a kept kickoff punt ends up, by fifths, and the rare outcomes.
ELECT_RETURNS = {15: (21, 31, 38, 45, 55), 20: (18, 26, 33, 39, 49)}
ELECT_TD, ELECT_LOST, ELECT_LOST_FP = 0.027, 0.036, 70
POSSESSION_SECONDS = 100.0
# Yards over the Delta spot a head coach wants before electing: the league
# runs from about -4 (a gambler) to 10 (a protector), 2 for the average.
MARGIN_AVERAGE, MARGIN_LOW, MARGIN_HIGH = 2.0, -4.0, 10.0


def elect_value(spot: int) -> float:
    nearest = min(ELECT_VALUE, key=lambda k: abs(k - spot))
    return ELECT_VALUE[nearest] - (spot - nearest) * 0.74


def elect_returns(spot: int) -> Tuple[float, ...]:
    if spot in ELECT_RETURNS:
        return ELECT_RETURNS[spot]
    return tuple(r - 0.9 * (spot - 20) for r in ELECT_RETURNS[20])


def elect_margin(sliders: Optional[Dict]) -> float:
    """Yards a head coach wants over her Delta spot before she elects, from
    traits she already has: turnover caution raises it; risk tolerance and
    aggression lower it."""
    g = lambda k: float((sliders or {}).get(k, 50))
    m = (MARGIN_AVERAGE + 0.20 * (g("turnover_caution") - 50)
         - 0.20 * (g("risk_tolerance") - 50) - 0.10 * (g("aggression") - 50))
    return max(MARGIN_LOW, min(MARGIN_HIGH, m))


def _scaled(start: float, scale: float):
    """Point outcomes of a possession with only part of the time it needs."""
    if scale >= 1.0:
        return possession_points(start)
    out = [(pts, q * scale) for pts, q in possession_points(start) if pts]
    return out + [(0, 1.0 - sum(q for _, q in out))]


def _win(lead: float, drives) -> float:
    """Chance to win from a lead after a list of (sign, start, scale) drives."""
    dist = {int(round(lead)): 1.0}
    for sign, start, scale in drives:
        dist = _convolve(dist, _scaled(start, scale), sign)
    return (sum(p for m, p in dist.items() if m > 0)
            + 0.5 * sum(p for m, p in dist.items() if m == 0))


def elect_win_chances(lead: float, own: int, opp: int, first_scale: float,
                      delta_spot: float, penalty_spot: float, spot: int = 20,
                      p_oob: float = 0.045, delta_restart=None) -> Tuple[float, float, float]:
    """The receiving team's chance to win taking its Delta spot, after the
    12 yard infraction, and with the punt in play.

    ``own`` and ``opp`` are the possessions each team has after the coming
    one; ``first_scale`` is the share of a full possession's time the coming
    one has (1 with plenty of clock). ``delta_restart(lead)`` gives a
    restart spot for the team that trails by ``lead`` after a score.
    """
    later = [(+1, 20.0, 1.0)] * own + [(-1, 20.0, 1.0)] * opp

    def wc(new_lead, first=None):
        return _win(new_lead, ([first] if first else []) + later)
    returns = elect_returns(spot)
    keep = (1 - ELECT_TD - ELECT_LOST) / len(returns)
    kicker_spot = delta_restart(lead + 6) if delta_restart else 20.0
    in_play = (sum(keep * wc(lead, (+1, r, first_scale)) for r in returns)
               + ELECT_TD * wc(lead + 6, (-1, kicker_spot, first_scale))
               + ELECT_LOST * wc(lead, (-1, ELECT_LOST_FP, first_scale)))
    penalty = wc(lead, (+1, penalty_spot, first_scale))
    in_play = (1 - p_oob) * in_play + p_oob * penalty
    return wc(lead, (+1, delta_spot, first_scale)), penalty, in_play


def possessions_after(seconds: float, pace: float = POSSESSION_SECONDS) -> Tuple[int, int, float]:
    """(own, opp, first_scale) for the team about to get the ball."""
    n = int(math.floor(seconds / pace + 0.35))
    return max(0, (n - 1) // 2), max(0, n // 2), max(0.05, min(1.0, seconds / pace))


# ── The charts ────────────────────────────────────────────────────────

ELECT_DEFICITS = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 17]
ELECT_CLOCKS = [("Q1 to Q3", None), ("Q4 5:00", 300), ("Q4 2:00", 120),
                ("Q4 1:00", 60), ("Q4 0:30", 30), ("Q4 0:10", 10)]


def _delta(point_differential: float, floor: int = 10, ceiling: int = 80) -> int:
    return max(floor, min(ceiling, int(20 - point_differential)))


def elect_chart(spot: int = 20, penalty: int = 12) -> List[Dict]:
    """Rows by deficit, cells by clock: "elect", "call" (depends on the
    coach) or "delta", with the gain in yards or in chance to win."""
    rows = []
    for d in ELECT_DEFICITS:
        delta_spot = _delta(-d)
        cells = []
        for label, secs in ELECT_CLOCKS:
            if secs is None:
                gain = elect_value(spot) - delta_spot
                call = "elect" if gain >= 5 else "call" if gain > -1 else "delta"
                cells.append({"call": call, "note": f"{gain:+.0f} yd"})
                continue
            own, opp, scale = possessions_after(secs)
            dwc, pen, live = elect_win_chances(
                -d, own, opp, scale, delta_spot, min(80, delta_spot + penalty), spot,
                delta_restart=lambda lead: _delta(-lead))
            diff = min(live, pen) - dwc
            call = "elect" if diff > 0.02 else "call" if diff > 0.001 else "delta"
            cells.append({"call": call, "note": f"{100 * diff:+.1f}%"})
        rows.append({"label": "Tied" if d == 0 else f"Down {d}" + ("+" if d == 17 else ""),
                     "delta_spot": delta_spot, "cells": cells})
    return rows


SIXTH_YTG = [("1", 1), ("2 to 3", 3), ("4 to 7", 6), ("8 to 12", 10), ("13 to 19", 16), ("20+", 20)]
SIXTH_LABELS = {"go": "Go", "snap": "Snap kick", "fg": "Field goal", "punt": "Punt"}


def sixth_down_chart(snap_make, fg_make, punt_spot) -> List[Dict]:
    """Rows by field position, cells by yards to go, in a tied game with an
    average kicker and punter: the call worth the most points, and a mark
    when the next best is within a quarter point (the coach's feel).

    ``snap_make(distance)`` and ``fg_make(distance)`` give make chances;
    ``punt_spot(fp)`` gives (opponent start, pindown chance) or None.
    """
    dv = PUNT.drive_value
    rows = []
    for fp in range(5, 100, 5):
        dist = (100 - fp) + 10
        cells = []
        for label, ytg in SIXTH_YTG:
            if ytg > 100 - fp and not (label == "1" or ytg - 100 + fp < 3):
                cells.append(None)
                continue
            ytg = min(ytg, 100 - fp)
            p_go = PUNT.sixth_down_conversion(ytg)
            reach = fp + ytg + 3
            won = 9.0 - dv(20) if reach >= 100 and ytg >= 100 - fp else dv(min(95, reach))
            values = {"go": p_go * won - (1 - p_go) * dv(100 - fp)}
            ps = snap_make(dist)
            if ps >= 0.10:
                values["snap"] = ps * (5.0 - dv(_delta(-5))) - (1 - ps) * dv(20)
            pf = fg_make(dist)
            if pf >= 0.20:
                values["fg"] = pf * (3.0 - dv(_delta(-3))) - (1 - pf) * dv(20)
            ps_ = punt_spot(fp)
            if ps_ is not None:
                values["punt"] = -dv(ps_[0]) + ps_[1]
            order = sorted(values, key=values.get, reverse=True)
            edge = values[order[0]] - values[order[1]] if len(order) > 1 else 9.0
            cells.append({"call": order[0], "label": SIXTH_LABELS[order[0]],
                          "close": edge < 0.25, "next": SIXTH_LABELS[order[1]] if len(order) > 1 else "",
                          "edge": round(edge, 2)})
        spot = f"Own {fp}" if fp < 50 else "Midfield" if fp == 50 else f"Opp {100 - fp}"
        rows.append({"label": spot, "fp": fp, "cells": cells})
    return rows
