"""Season estimates for each team's four Delta units.

One season of power play or penalty kill drives is mostly noise, so a team's
raw numbers are pulled toward the league by n / (n + K). K comes from the
benchmark in reports/delta_skill (scripts/benchmark_delta_skill.py and
scripts/analyze_delta_skill.py). Everything else comes from the season's own
drives: what each start spot usually scores, and the league figure for each unit.

Every estimate reads as points per drive better than the league. Positive is
good on offense and on defense.
"""
import json
import os
from collections import defaultdict

from engine import delta_schemes as ds

UNITS = (ds.PPO, ds.PPD, ds.PKO, ds.PKD)

# Fallback copy of reports/delta_skill/baseline.json, used if the file is missing.
_DEFAULT = {
    ds.PPO: {"K_drives": 549, "slope_per_edge": 0.547},
    ds.PPD: {"K_drives": 257, "slope_per_edge": 0.781},
    ds.PKO: {"K_drives": 725, "slope_per_edge": 0.464},
    ds.PKD: {"K_drives": 164, "slope_per_edge": 1.002},
}
_BIN = 5
_BIN_PRIOR = 30  # drives; thin start spot bins lean on the season average


def _baseline():
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "reports", "delta_skill", "baseline.json")
    try:
        with open(path) as f:
            units = json.load(f)["estimation"]["units"]
        return {u: {"K_drives": units[u]["K_drives"], "slope_per_edge": units[u]["slope_per_edge"]}
                for u in UNITS}
    except Exception:
        return _DEFAULT


BASELINE = _baseline()


def _drive_points(d, side, prev):
    pts = d.get("offensive_points")
    if isinstance(pts, (int, float)):
        return pts
    after = d.get(side + "_score_after")
    if isinstance(after, (int, float)):
        return after - prev.get(side, 0)
    return None


def _drives(home, away, result):
    """Yield (offense, defense, start, delta_cost, points) for each drive."""
    prev = {"home": 0, "away": 0}
    for d in (result or {}).get("drive_summary") or []:
        side = d.get("team")
        if side not in ("home", "away"):
            continue
        pts = _drive_points(d, side, prev)
        for s in ("home", "away"):
            v = d.get(s + "_score_after")
            if isinstance(v, (int, float)):
                prev[s] = v
        start = d.get("start_yard_line")
        if pts is None or not isinstance(start, (int, float)):
            continue
        off, de = (home, away) if side == "home" else (away, home)
        yield off, de, start, d.get("delta_cost") or 0, pts


def estimates(games):
    """games: iterable of (home id, away id, full result).

    Returns {team id: {unit: {"n", "raw", "est"}}}. raw is the team's own
    points per drive better than the league; est is raw pulled toward the
    league by n / (n + K).
    """
    rows = []
    for home, away, result in games:
        rows.extend(_drives(home, away, result))
    if not rows:
        return {}
    total = sum(r[4] for r in rows) / len(rows)
    bins = defaultdict(lambda: [0.0, 0])
    for r in rows:
        b = bins[min(95, max(0, int(r[2]) // _BIN * _BIN))]
        b[0] += r[4]; b[1] += 1
    ep = {k: (s + _BIN_PRIOR * total) / (n + _BIN_PRIOR) for k, (s, n) in bins.items()}

    # Each drive counts for the offense's unit and the defense's unit. Defense
    # values are flipped so that a stop reads as positive.
    sums = defaultdict(lambda: defaultdict(lambda: [0.0, 0]))
    league = defaultdict(lambda: [0.0, 0])
    for off, de, start, cost, pts in rows:
        if cost == 0:
            continue
        res = pts - ep[min(95, max(0, int(start) // _BIN * _BIN))]
        o_unit, d_unit = (ds.PPO, ds.PKD) if cost < 0 else (ds.PKO, ds.PPD)
        for team, unit, v in ((off, o_unit, res), (de, d_unit, -res)):
            s = sums[team][unit]; s[0] += v; s[1] += 1
            lg = league[unit]; lg[0] += v; lg[1] += 1
    lg_mean = {u: (s / n if n else 0.0) for u, (s, n) in league.items()}
    out = {}
    for team, units in sums.items():
        out[team] = {}
        for u in UNITS:
            s, n = units.get(u, (0.0, 0))
            if not n:
                out[team][u] = {"n": 0, "raw": None, "est": None}
                continue
            raw = s / n - lg_mean.get(u, 0.0)
            K = BASELINE[u]["K_drives"]
            out[team][u] = {"n": n, "raw": _r(raw), "est": _r(raw * n / (n + K))}
    return out


def _r(x):
    """Round to the two places the pages show, without a minus zero."""
    return round(x, 2) + 0.0


def attach(rows, est, key="team"):
    """Add est_<unit> and n_<unit> to aggregated team rows."""
    for t in rows:
        e = est.get(t.get(key)) or {}
        for u in UNITS:
            v = e.get(u) or {}
            t["est_" + u] = v.get("est")
            t["n_" + u] = v.get("n", 0)


def predicted(book):
    """What the coordinator's ratings predict for each unit, in points per drive
    better than an even (70) coordinator."""
    return {u: _r(BASELINE[u]["slope_per_edge"] * ds.edge(book, u)) for u in UNITS}
