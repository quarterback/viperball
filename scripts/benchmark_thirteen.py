#!/usr/bin/env python3
"""Matched seed personnel study. Run from the engine revision under study.

Set PYTHONPATH to that checkout when running this script against the old
engine. Save each mode's JSON and pass all four files to the report command.
"""
import argparse
from collections import Counter, defaultdict
import inspect
import json
from pathlib import Path
import random

FIXTURES = [
    ("alabama", "auburn", "ground_control", "boot_raid"),
    ("ohio_state", "michigan", "stampede", "quick_strike"),
    ("oregon", "washington", "chain_gang", "balanced"),
]
SEEDS = range(401, 405)
MODES = ("eleven", "upback-heavy", "split-end-heavy", "adaptive")
POSITIONS = ("Concierge", "Wide Monitor", "Rover", "Upback", "Split End")


def collect(mode):
    from engine.game_engine import ViperballEngine, load_team_from_json

    class StudyEngine(ViperballEngine):
        def compute_sack_probability(self, *args, **kwargs):
            result = super().compute_sack_probability(*args, **kwargs)
            # The baseline kick range was local to the contest. Read that
            # exact intended distance without changing its choices or RNG.
            if mode == "eleven" and getattr(self, "_rush_event", None) is not None:
                frame = inspect.currentframe()
                self._rush_event["distance"] = frame.f_back.f_locals.get("kick_distance")
                del frame
            return result

    rows = []
    for home, away, home_style, away_style in FIXTURES:
        for seed in SEEDS:
            random.seed(seed)
            teams = [load_team_from_json(f"data/teams/{key}.json") for key in (home, away)]
            settings = {} if mode == "eleven" else {"personnel_mode": mode}
            engine = StudyEngine(*teams, seed=seed,
                                 style_overrides={teams[0].name: home_style, teams[1].name: away_style}, **settings)
            game = engine.simulate_game()
            assert (game["home_style"], game["away_style"]) == (home_style, away_style)
            for side, team in zip(("home", "away"), (engine.home_team, engine.away_team)):
                stats = game["stats"][side]
                plays = [p for p in game["play_by_play"] if p.get("snap_possession") == side
                         and not (p.get("penalty") or {}).get("nullified")]
                runs = [p for p in plays if p["play_type"] in ("run", "trick_play")]
                laterals = [p for p in plays if p.get("laterals")]
                rush = [p["rush_event"] for p in plays if p.get("rush_event")]
                completed = [p for p in plays if (p.get("rush_event") or {}).get("completed")]
                snaps = [p["snap_lineup"] for p in plays if p.get("snap_lineup")]
                drives = [d for d in game["drive_summary"] if d["team"] == side and d["plays"] > 0]
                distance = {label: [0, 0] for label in ("2–8", "9–15", "16+")}
                for event in rush:
                    yards = event.get("distance")
                    if yards is None or event["outcome"] == "sack":
                        continue
                    bucket = distance["2–8" if yards <= 8 else "9–15" if yards <= 15 else "16+"]
                    bucket[0] += bool(event.get("completed"))
                    bucket[1] += 1
                positions = defaultdict(Counter)
                for p in game["player_stats"][side]:
                    if p["position"] in POSITIONS:
                        position = positions[p["position"]]
                        for key in ("rushing_yards", "kick_pass_receiving_yards", "laterals_thrown",
                                    "tackles", "def_ints", "marks", "blocks",
                                    "offensive_snaps", "defensive_snaps", "sacks", "hurries"):
                            position[key] += p.get(key, 0)
                active = [p for p in team.players if p.game_field_snaps]
                rows.append({
                    "seed": seed, "team": team.name, "style": game[f"{side}_style"],
                    "points": game["final_score"][side]["score"],
                    "drives": len(drives), "drive_points": sum(d["offensive_points"] for d in drives),
                    "yards": stats["total_yards"], "plays": stats["total_plays"],
                    "carries": stats["rushing_carries"], "rush_yards": stats["rushing_yards"],
                    "run_plays": len(runs), "negative_runs": sum(p["yards"] < 0 for p in runs),
                    "nonpositive_runs": sum(p["yards"] <= 0 for p in runs),
                    "explosive_runs": sum(p["yards"] >= 20 for p in runs),
                    "explosive_receiving": sum(p["yards"] >= 20 for p in completed),
                    "rush_events": len(rush), "sacks": sum(e["outcome"] == "sack" for e in rush),
                    "pressure": sum(e.get("pressure") or e["outcome"] == "sack" for e in rush),
                    "distance": distance, "chains": stats["lateral_chains"],
                    "lateral_yards": stats["lateral_yards"],
                    "laterals": sum(p["laterals"] for p in laterals),
                    "lateral_plays": len(laterals), "successful_chains": stats["successful_laterals"],
                    "kick_pass_ints": stats["kick_pass_interceptions"],
                    "lateral_ints": stats["lateral_interceptions"],
                    "discounts": stats["discounts"], "marks": stats["interception_marks"],
                    "mark_makes": stats["free_kicks_made"], "positions": positions,
                    "upback": sum(s.get("personnel") == "Upback" for s in snaps),
                    "offensive_snaps": len(snaps),
                    "total_participant_snaps": sum(p.game_field_snaps for p in active),
                    "energy": sum(p.game_energy for p in active), "active_players": len(active),
                    "shifts": sum(p.game_shifts for p in active),
                    "expansion_shifts": sum(p.game_shifts for p in active if p.position in POSITIONS),
                })
    return {"mode": mode, "rows": rows}


def report(inputs):
    datasets = {data["mode"]: data["rows"] for data in
                (json.loads(path.read_text()) for path in inputs)}
    by_mode = [datasets[mode] for mode in MODES]

    def print_table(headers, rows):
        print("| " + " | ".join(headers) + " |")
        print("| " + " | ".join("---" for _ in headers) + " |")
        for row in rows:
            print("| " + " | ".join(map(str, row)) + " |")
        print()

    def total(rows, key):
        return sum(row[key] for row in rows)

    def ratio(rows, numerator, denominator=None, scale=1):
        den = total(rows, denominator) if denominator else len(rows)
        return f"{scale * total(rows, numerator) / den:.2f}" if den else "—"

    measures = [
        ("Combined points per game", "points", None, 2),
        ("Drives per team game", "drives", None, 1),
        ("Offensive points per drive", "drive_points", "drives", 1),
        ("Yards per play", "yards", "plays", 1),
        ("Rushing yards per carry", "rush_yards", "carries", 1),
        ("Negative yardage runs (%)", "negative_runs", "run_plays", 100),
        ("Zero or negative yardage runs (%)", "nonpositive_runs", "run_plays", 100),
        ("Pressure including sacks (%)", "pressure", "rush_events", 100),
        ("Sacks per called kick pass (%)", "sacks", "rush_events", 100),
        ("Runs of 20+ yards per team game", "explosive_runs", None, 1),
        ("Completions of 20+ yards per team game", "explosive_receiving", None, 1),
        ("Lateral chains per 100 plays", "chains", "plays", 100),
        ("Lateral yards per chain", "lateral_yards", "chains", 1),
        ("Recorded lateral transfers per 100 plays", "laterals", "plays", 100),
        ("Lateral plays without a turnover (%)", "successful_chains", "lateral_plays", 100),
        ("Kick pass INTs per team game", "kick_pass_ints", None, 1),
        ("Lateral INTs per team game", "lateral_ints", None, 1),
        ("Discounts per team game", "discounts", None, 1),
        ("Marks per team game", "marks", None, 1),
        ("Free kicks made per team game", "mark_makes", None, 1),
        ("Participation snaps per team game", "total_participant_snaps", None, 1),
        ("Mean final energy of players who took a snap", "energy", "active_players", 1),
        ("Fatigue shift exits per team game", "shifts", None, 1),
        ("New position shift exits per team game", "expansion_shifts", None, 1),
        ("Upback share of charted offensive snaps (%)", "upback", "offensive_snaps", 100),
    ]
    rows = [[label, *(ratio(r, n, d, s) for r in by_mode)] for label, n, d, s in measures]
    rows[-1][1] = "—"
    for band in ("2–8", "9–15", "16+"):
        rows.append([f"Completion from {band} yards",
                     *(f"{sum(x['distance'][band][0] for x in r)}/{sum(x['distance'][band][1] for x in r)}"
                       for r in by_mode)])
    print_table(["Measure", *MODES], rows)

    styles = sorted({r["style"] for r in by_mode[0]})
    rows = []
    for style in styles:
        row = [style]
        for mode, dataset in zip(MODES, by_mode):
            matches = [r for r in dataset if r["style"] == style]
            points = ratio(matches, "points")
            row.append(points if mode == "eleven" else
                       f"{points} / {ratio(matches, 'upback', 'offensive_snaps', 100)}%")
        rows.append(row)
    print_table(["Scheme", *MODES], rows)

    rows = []
    for mode, dataset in zip(MODES[1:], by_mode[1:]):
        for position in POSITIONS:
            values = Counter()
            for row in dataset:
                values.update(row["positions"].get(position, {}))
            rows.append([mode, position, values["offensive_snaps"], values["defensive_snaps"],
                         values["rushing_yards"], values["kick_pass_receiving_yards"],
                         values["laterals_thrown"], values["blocks"], values["tackles"],
                         values["sacks"], values["hurries"], values["def_ints"], values["marks"]])
    print_table(["Mode", "Position", "Off snaps", "Def snaps", "Rush yd", "Rec yd", "Laterals",
                 "Blocks", "Tackles", "Sacks", "Hurries", "INT", "Marks"], rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="command", required=True)
    gather = modes.add_parser("capture")
    gather.add_argument("mode", choices=MODES)
    gather.add_argument("output", type=Path)
    compare = modes.add_parser("report")
    compare.add_argument("inputs", type=Path, nargs=4)
    args = parser.parse_args()
    if args.command == "capture":
        args.output.write_text(json.dumps(collect(args.mode), indent=2))
    else:
        report(args.inputs)
