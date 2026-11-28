#!/usr/bin/env python3
"""Defensive personnel and the four new schemes (engine/defensive_personnel.py).

Personnel: paired games with the same teams, staffs, weather and seed, with
personnel calls on or off. Reports league figures and, for each personnel
group, the offense's yards per snap against it.

Schemes: paired games with the scheme installed at full practice or not,
against the same offenses. Reports what the scheme did and the figures it
is built to move.

    python3 scripts/study_defensive_personnel.py --games 40
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from benchmark_defensive_coaches import coach, dc_variant  # noqa: E402
from engine import defensive_personnel as DP  # noqa: E402
from engine.game_engine import V2_ENGINE_CONFIG, ViperballEngine, load_team_from_json  # noqa: E402
from engine.team_installation import new_installation  # noqa: E402

SNAPS = ("run", "kick_pass", "lateral_chain", "trick_play")
INSIDE = ("dive_option", "power", "draw")
EDGE = ("sweep_option", "speed_option", "viper_jet")


def staff(tag, n):
    return {"head_coach": coach(f"{tag}-hc", "head_coach"), "oc": coach(f"{tag}-oc", "oc"),
            "dc": dc_variant(("run_wall", "selective_pressure", "deep_coverage", "pursuit_zone", "turnover_hunt")[n % 5])}


def run_game(home, away, seed, hs, as_, weather, styles=None):
    random.seed(seed)
    return ViperballEngine(deepcopy(home), deepcopy(away), seed=seed, neutral_site=True,
                           weather=weather, home_coaching=deepcopy(hs), away_coaching=deepcopy(as_),
                           style_overrides=styles or {}).simulate_game()


def tally(game, rows, by_group=None, defense_side=None):
    for play in game["play_by_play"]:
        if play.get("play_type") not in SNAPS:
            continue
        off = play.get("snap_possession")
        if defense_side and off == defense_side:
            continue
        y = play.get("yards") or 0
        fam = play.get("play_family")
        rows["snaps"] += 1
        rows["yards"] += y
        if fam in INSIDE:
            rows["inside"] += 1
            rows["inside_yards"] += y
        if fam in EDGE:
            rows["edge"] += 1
            rows["edge_yards"] += y
        if play.get("play_type") == "kick_pass":
            rows["kick_passes"] += 1
            rows["completions"] += int(play.get("result") not in ("kick_pass_incomplete", "kick_pass_intercepted"))
        if by_group is not None:
            g = by_group[(play.get("defense_personnel_planned") or "base").split(" ")[0]]
            g["snaps"] += 1
            g["yards"] += y
    for side in ("home", "away"):
        rows["points"] += game["final_score"][side]["score"]
    rows["games"] += 1
    rows["snap_kicks"] += sum(1 for p in game["play_by_play"] if p.get("play_type") == "drop_kick")


def summary(rows):
    def r(a, b, d=2):
        return round(rows[a] / rows[b], d) if rows[b] else None
    return {"points_per_game": r("points", "games", 1), "yards_per_snap": r("yards", "snaps"),
            "inside_yards_per_carry": r("inside_yards", "inside"),
            "edge_yards_per_carry": r("edge_yards", "edge"),
            "kick_pass_completion": r("completions", "kick_passes", 3),
            "snap_kicks_per_game": r("snap_kicks", "games")}


def personnel_study(teams, names, games, seed):
    arms = {}
    groups = {"off": defaultdict(Counter), "on": defaultdict(Counter)}
    usage = defaultdict(Counter)
    for arm in ("off", "on"):
        V2_ENGINE_CONFIG["defensive_personnel_enabled"] = arm == "on"
        # Off: the coordinator still makes the call but keeps the base group
        # on the field, so each group is compared with the same situations.
        V2_ENGINE_CONFIG["defensive_personnel_shadow"] = arm == "off"
        rows = Counter()
        for n in range(games):
            h = teams[names[(n * 7) % len(names)]]
            a = teams[names[(n * 11 + 5) % len(names)]]
            if a.name == h.name:
                a = teams[names[(names.index(a.name) + 1) % len(names)]]
            game = run_game(h, a, seed + n, staff("h", n), staff("a", n + 1), ("clear", "rain")[n % 2])
            tally(game, rows, groups[arm])
            if arm == "on":
                for side in ("home", "away"):
                    for name, row in game["defensive_personnel"].get(side, {}).items():
                        usage[name]["snaps"] += row["snaps"]
                        usage[name]["changes"] += row["changes"]
        arms[arm] = summary(rows)
    V2_ENGINE_CONFIG["defensive_personnel_enabled"] = True
    V2_ENGINE_CONFIG["defensive_personnel_shadow"] = False
    out = {"off": arms["off"], "on": arms["on"],
           "groups": {k: {"base_snaps": groups["off"][k]["snaps"],
                          "base_yards_per_snap": round(groups["off"][k]["yards"] / groups["off"][k]["snaps"], 2)
                          if groups["off"][k]["snaps"] else None,
                          "snaps": v["snaps"], "yards_per_snap": round(v["yards"] / v["snaps"], 2)}
                      for k, v in sorted(groups["on"].items()) if v["snaps"]},
           "usage": {k: dict(v) for k, v in sorted(usage.items())}}
    print("PERSONNEL", json.dumps(out), flush=True)
    return out


def scheme_study(teams, names, games, seed):
    out = {}
    for pid in sorted(DP.SCHEMES):
        from engine.playbook_catalog import get_package
        dstyle = get_package(pid)["origin_family"]
        arms = {}
        for arm in ("control", "installed"):
            rows, mech, sel = Counter(), Counter(), 0
            for n in range(games):
                attack = teams[names[(n * 5 + 1) % len(names)]]
                defend = teams[names[(n * 13 + len(pid)) % len(names)]]
                if attack.name == defend.name:
                    defend = teams[names[(names.index(defend.name) + 1) % len(names)]]
                d = deepcopy(defend)
                d_staff = staff("d", n)
                rec = new_installation(d.name, d_staff, "ghost", dstyle, 2026)
                rec["defense"].update(familiarity=1.0, family_familiarity=1.0,
                                      packages=[{"package_id": pid, "familiarity": 1.0}] if arm == "installed" else [])
                d.installation = rec
                game = run_game(attack, d, seed + n, staff("o", n), d_staff, ("clear", "rain")[n % 2],
                                {d.name + "_defense": dstyle})
                tally(game, rows, defense_side="away")
                rows["points"] -= game["final_score"]["away"]["score"]  # offense only
                mech.update(game["defensive_schemes"].get("away", {}).get(pid, {}))
                sel += game["defensive_coach_tactics"]["away"]["packages"]["selected"].get(pid, 0)
            arms[arm] = {**summary(rows), "selected_snaps": sel, "mechanics": dict(mech)}
        out[pid] = {"defense_style": dstyle, **arms}
        print("SCHEME", pid, json.dumps(out[pid]), flush=True)
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--games", type=int, default=40)
    p.add_argument("--seed", type=int, default=20261129)
    p.add_argument("--only", choices=("personnel", "schemes"), default=None)
    p.add_argument("--out", type=Path, default=None)
    a = p.parse_args()
    teams = {}
    for f in sorted((ROOT / "data" / "teams").glob("*.json")):
        t = load_team_from_json(str(f), fresh=True)
        teams[t.name] = t
    names = sorted(teams)
    report = {"games": a.games, "seed": a.seed}
    if a.only in (None, "personnel"):
        report["personnel"] = personnel_study(teams, names, a.games, a.seed)
    if a.only in (None, "schemes"):
        report["schemes"] = scheme_study(teams, names, a.games, a.seed)
    if a.out:
        a.out.write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
