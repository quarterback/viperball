#!/usr/bin/env python3
"""Defensive pressure, run stops and explosive plays across full seasons.

Sims whole CVL regular seasons through the same code the app uses and
reports, from the full play by play of every game:

- league rates per team per game (points, yards per play, completion,
  sacks, sack rate, tackles for loss, run stuffs, blowouts)
- intended rusher count by defensive scheme, by down and distance, and by
  score state
- how the rush call moves after the opponent's passing success
- sack, hurry and completion rates by rusher count
- run stuffs (0 or less), tackles for loss and explosive plays by scheme
- how the front moves after the opponent's running success
- sacks, tackles for loss and run stuffs by the defense's front grade
  (top and bottom quartile pass rush and run stop teams, from
  engine/front_ratings.py), and the top defenders by disruption

    PYTHONHASHSEED=0 python scripts/pressure_report.py --seasons 2
    python scripts/pressure_report.py --seasons 1 --json out.json
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict, deque
import json
import os
import random
import statistics
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

RUN_FAMILIES = {"dive_option", "sweep_option", "speed_option", "power",
                "counter", "viper_jet", "draw"}


def pct(a, b):
    return 100.0 * a / b if b else 0.0


class Collector:
    def __init__(self):
        self.games = 0
        self.team_games = 0
        self.points = []
        self.margins = []
        self.plays = 0
        self.yards = 0
        self.kp = Counter()            # attempts, completions, sacks, hurries, yards
        self.runs = Counter()          # carries, stuffs, tfl, yards, explosive
        self.other_tfl = 0
        self.by_scheme = defaultdict(Counter)
        self.count_by_scheme = defaultdict(Counter)
        self.count_by_down = defaultdict(Counter)
        self.count_by_score = defaultdict(Counter)
        self.by_count = defaultdict(Counter)
        self.adapt = Counter()
        self.front = defaultdict(Counter)
        self.reasons = Counter()
        self.team_def = defaultdict(Counter)   # (season, team) -> defensive counts
        self.team_off = defaultdict(Counter)   # (season, team) -> offensive counts
        self.grades = {}                       # (season, team) -> front grades
        self.disruption = []                   # (score, name, team, note)

    def set_grades(self, season_key, teams):
        from engine.front_ratings import front_grades
        for name, team in teams.items():
            self.grades[(season_key, name)] = front_grades(team.players)

    def add(self, result, season_key=None, names=None):
        self.games += 1
        self.team_games += 2
        fs = result["final_score"]
        self.points += [fs["home"]["score"], fs["away"]["score"]]
        self.margins.append(abs(fs["home"]["score"] - fs["away"]["score"]))
        recent_kp = {"home": deque(maxlen=6), "away": deque(maxlen=6)}
        recent_run = {"home": deque(maxlen=6), "away": deque(maxlen=6)}
        last_call = {"home": None, "away": None}
        prev_score = (0, 0)
        tdef = {}
        if names:
            for side in ("home", "away"):
                key = (season_key, names[side])
                tdef[side] = self.team_def[key]
                tdef[side]["games"] += 1
            from engine.front_ratings import disruption_score, disruption_note
            for side in ("home", "away"):
                for ps in (result.get("player_stats") or {}).get(side) or ():
                    sc = disruption_score(ps)
                    if sc >= 8:
                        self.disruption.append((sc, ps.get("name"), names[side],
                                                disruption_note(ps.get("name"), ps)))
        for p in result.get("play_by_play") or ():
            pt = p.get("play_type")
            off = p.get("snap_possession") or p.get("possession")
            if off not in ("home", "away"):
                continue
            dside = "away" if off == "home" else "home"
            scheme = result.get(f"{dside}_defense_style") or "?"
            lead = prev_score[0] - prev_score[1]
            if dside == "away":
                lead = -lead
            prev_score = (p.get("home_score", 0), p.get("away_score", 0))
            yards = p.get("yards") or 0
            if pt in ("kick_pass", "run", "lateral_chain", "trick_play"):
                self.plays += 1
                self.yards += yards
            sc = self.by_scheme[scheme]
            call = p.get("defensive_call") or {}
            if pt == "run" and p.get("play_family") in RUN_FAMILIES:
                sc["carries"] += 1
                sc["stuffs"] += yards <= 0
                sc["tfl"] += yards < 0
                sc["run_explosive"] += yards >= 15
                sc["run_long"] += yards >= 40
                sc["run_yards"] += yards
                self.runs["carries"] += 1
                self.runs["stuffs"] += yards <= 0
                self.runs["tfl"] += yards < 0
                self.runs["yards"] += yards
                if dside in tdef:
                    tdef[dside]["carries"] += 1
                    tdef[dside]["stuffs"] += yards <= 0
                    tdef[dside]["tfl"] += yards < 0
                r = sorted(recent_run[dside])
                # Trim the longest carry so one breakaway does not decide it.
                hot = len(r) >= 4 and statistics.mean(r[:-1]) >= 5.0
                if call.get("alignment"):
                    self.front["hot" if hot else "normal"][call["alignment"]] += 1
                    fa = (call.get("tactical_context") or {}).get("front_adjust")
                    if fa is not None:
                        key = ("adjust 0.4+" if fa >= .4 else "adjust 0.2-0.4" if fa >= .2
                               else "adjust 0.08-0.2" if fa >= .08 else "adjust under 0.08")
                        self.front[key][call["alignment"]] += 1
                recent_run[dside].append(yards)
            elif pt in ("lateral_chain", "trick_play"):
                self.other_tfl += yards < 0
                if dside in tdef:
                    tdef[dside]["tfl"] += yards < 0
                sc["run_explosive_other"] += yards >= 15
            if pt != "kick_pass":
                continue
            re = p.get("rush_event") or {}
            outcome = re.get("outcome")
            completed = bool(re.get("completed")) or p.get("result") in ("gain", "first_down", "touchdown") and outcome != "sack"
            sack = outcome == "sack"
            sc["kp"] += 1
            sc["kp_comp"] += completed
            sc["kp_sacks"] += sack
            sc["kp_explosive"] += (not sack) and yards >= 20
            sc["kp_yards"] += yards
            self.kp["attempts"] += 1
            self.kp["completions"] += completed
            self.kp["sacks"] += sack
            self.kp["hurries"] += outcome == "hurry"
            if dside in tdef:
                tdef[dside]["kp"] += 1
                tdef[dside]["sacks"] += sack
            if names:
                # The same play from the offense's side: sacks its line allowed.
                o = self.team_off[(season_key, names[off])]
                o["kp"] += 1
                o["sacks_allowed"] += sack
            n = call.get("intended_rushers")
            if n is None:
                recent_kp[dside].append(completed)
                continue
            if call.get("pressure_reason"):
                self.reasons[call["pressure_reason"].split(" after")[0]] += 1
            self.count_by_scheme[scheme][n] += 1
            down = p.get("down") or 1
            ytg = p.get("yards_to_go") or 0
            dd = ("downs 1-3" if down <= 3 else "downs 4-6") + (
                ", 1-5 to go" if ytg <= 5 else ", 6-12 to go" if ytg <= 12
                else ", 13-19 to go" if ytg <= 19 else ", 20+ to go")
            self.count_by_down[dd][n] += 1
            state = "leading 9+" if lead >= 9 else "trailing 9+" if lead <= -9 else "within 8"
            self.count_by_score[state][n] += 1
            bc = self.by_count[n]
            bc["attempts"] += 1
            bc["sacks"] += sack
            bc["hurries"] += outcome == "hurry"
            bc["completions"] += completed
            r = recent_kp[dside]
            if len(r) >= 4:
                rate = sum(r) / len(r)
                key = "hot" if rate >= .70 else "cold" if rate <= .35 else "mid"
                self.adapt[key + "_calls"] += 1
                self.adapt[key + "_rushers"] += n
            if last_call[dside] is not None:
                self.adapt["pairs"] += 1
                self.adapt["changed"] += n != last_call[dside]
                if len(r) >= 4 and sum(r) / len(r) >= .70:
                    self.adapt["hot_pairs"] += 1
                    self.adapt["hot_changed"] += n != last_call[dside]
            last_call[dside] = n
            recent_kp[dside].append(completed)

    def summary(self):
        tg = max(1, self.team_games)
        kp = self.kp
        runs = self.runs
        out = {
            "games": self.games,
            "league": {
                "points_per_team_game": statistics.mean(self.points) if self.points else 0,
                "yards_per_play": self.yards / max(1, self.plays),
                "kick_pass_attempts_per_team_game": kp["attempts"] / tg,
                "completion_pct": pct(kp["completions"], kp["attempts"] - kp["sacks"]),
                "sacks_per_team_game": kp["sacks"] / tg,
                "sack_rate_pct": pct(kp["sacks"], kp["attempts"]),
                "hurry_rate_pct": pct(kp["hurries"], kp["attempts"]),
                "carries_per_team_game": runs["carries"] / tg,
                "yards_per_carry": runs["yards"] / max(1, runs["carries"]),
                "run_stuff_pct": pct(runs["stuffs"], runs["carries"]),
                "run_tfl_per_team_game": runs["tfl"] / tg,
                "tfl_per_team_game_incl_sacks": (runs["tfl"] + self.other_tfl + kp["sacks"]) / tg,
                "median_margin": statistics.median(self.margins) if self.margins else 0,
                "blowout_30_pct": pct(sum(m >= 30 for m in self.margins), len(self.margins)),
            },
            "rushers_by_scheme": {}, "rushers_by_down": {}, "rushers_by_score": {},
            "by_rush_count": {}, "scheme_runs": {}, "adaptation": {}, "front_after_runs": {},
            "pressure_reasons": dict(self.reasons.most_common(12)),
        }

        def dist(c):
            total = sum(c.values())
            d = {str(k): round(pct(c[k], total), 1) for k in range(1, 7)}
            d["mean"] = round(sum(k * v for k, v in c.items()) / max(1, total), 2)
            d["n"] = total
            return d
        for k in sorted(self.count_by_scheme):
            out["rushers_by_scheme"][k] = dist(self.count_by_scheme[k])
        for k in sorted(self.count_by_down):
            out["rushers_by_down"][k] = dist(self.count_by_down[k])
        for k in ("trailing 9+", "within 8", "leading 9+"):
            out["rushers_by_score"][k] = dist(self.count_by_score[k])
        for n in sorted(self.by_count):
            b = self.by_count[n]
            out["by_rush_count"][str(n)] = {
                "attempts": b["attempts"], "sack_pct": round(pct(b["sacks"], b["attempts"]), 1),
                "hurry_pct": round(pct(b["hurries"], b["attempts"]), 1),
                "completion_pct": round(pct(b["completions"], b["attempts"] - b["sacks"]), 1)}
        for k in sorted(self.by_scheme):
            s = self.by_scheme[k]
            out["scheme_runs"][k] = {
                "carries": s["carries"], "ypc": round(s["run_yards"] / max(1, s["carries"]), 2),
                "stuff_pct": round(pct(s["stuffs"], s["carries"]), 1),
                "tfl_pct": round(pct(s["tfl"], s["carries"]), 1),
                "explosive_run_pct": round(pct(s["run_explosive"], s["carries"]), 1),
                "run_40_plus_pct": round(pct(s["run_long"], s["carries"]), 2),
                "kp_comp_pct": round(pct(s["kp_comp"], s["kp"] - s["kp_sacks"]), 1),
                "kp_sack_pct": round(pct(s["kp_sacks"], s["kp"]), 1),
                "explosive_kp_pct": round(pct(s["kp_explosive"], s["kp"]), 1),
                "kp_yards_per_att": round(s["kp_yards"] / max(1, s["kp"]), 2)}
        a = self.adapt
        out["adaptation"] = {
            "mean_rushers_cold": round(a["cold_rushers"] / max(1, a["cold_calls"]), 2),
            "mean_rushers_mid": round(a["mid_rushers"] / max(1, a["mid_calls"]), 2),
            "mean_rushers_hot": round(a["hot_rushers"] / max(1, a["hot_calls"]), 2),
            "call_changed_pct": round(pct(a["changed"], a["pairs"]), 1),
            "call_changed_when_hot_pct": round(pct(a["hot_changed"], a["hot_pairs"]), 1),
        }
        for k, c in sorted(self.front.items()):
            total = sum(c.values())
            out["front_after_runs"][k] = {a: round(pct(v, total), 1) for a, v in sorted(c.items())}
        out["by_front"] = self.front_split()
        out["top_disruption"] = [
            {"score": s, "name": n, "team": t, "note": note}
            for s, n, t, note in sorted(self.disruption, key=lambda x: -x[0])[:8]]
        return out

    def front_split(self):
        """Defensive rates for the top and bottom quartile of teams by front grade."""
        rows = {}
        keys = [k for k in self.team_def if k in self.grades and self.team_def[k]["games"]]
        if len(keys) < 8:
            return rows

        def rates(group):
            c = Counter()
            for k in group:
                c.update(self.team_def[k])
            g = max(1, c["games"])
            return {"teams": len(group),
                    "sacks_per_game": round(c["sacks"] / g, 2),
                    "sack_pct": round(pct(c["sacks"], c["kp"]), 1),
                    "tfl_per_game_incl_sacks": round((c["tfl"] + c["sacks"]) / g, 2),
                    "tfl_no_sacks_per_game": round(c["tfl"] / g, 2),
                    "stuff_pct": round(pct(c["stuffs"], c["carries"]), 1)}
        for grade in ("pass_rush", "run_stop"):
            ranked = sorted(keys, key=lambda k: self.grades[k][grade])
            q = max(1, len(ranked) // 4)
            rows[f"{grade} bottom 25%"] = rates(ranked[:q])
            rows[f"{grade} middle 50%"] = rates(ranked[q:-q])
            rows[f"{grade} top 25%"] = rates(ranked[-q:])
        rows["all teams"] = rates(keys)
        # The offense's side: sacks allowed by the quality of the pass blocking.
        okeys = [k for k in self.team_off if k in self.grades and self.team_off[k]["kp"]]
        ranked = sorted(okeys, key=lambda k: self.grades[k]["pass_block"])
        q = max(1, len(ranked) // 4)

        def allowed(group):
            c = Counter()
            for k in group:
                c.update(self.team_off[k])
            games = sum(self.team_def[k]["games"] for k in group) or 1
            return {"teams": len(group),
                    "sacks_per_game": round(c["sacks_allowed"] / games, 2),
                    "sack_pct": round(pct(c["sacks_allowed"], c["kp"]), 1)}
        if len(ranked) >= 8:
            rows["pass_block bottom 25% (sacks allowed)"] = allowed(ranked[:q])
            rows["pass_block middle 50% (sacks allowed)"] = allowed(ranked[q:-q])
            rows["pass_block top 25% (sacks allowed)"] = allowed(ranked[-q:])
        return rows


def run_seasons(n, seed, collector, weeks=0):
    os.environ["VIPERBALL_DB_PATH"] = os.path.join(tempfile.mkdtemp(), "pressure.db")
    import engine.play_log as PL
    original = PL.keep

    def keep(season, game, result):
        key = state["season"]
        if key not in seen:
            seen.add(key)
            collector.set_grades(key, season.teams)
        collector.add(result, key, {"home": game.home_team, "away": game.away_team})
        return original(season, game, result)
    seen = set()
    state = {"season": 0}
    PL.keep = keep
    from fastapi.testclient import TestClient
    import api.main as api
    client = TestClient(api.app)
    for i in range(n):
        state["season"] = i
        random.seed(seed + i)
        sid = client.post("/sessions", json={}).json()["session_id"]
        client.post(f"/sessions/{sid}/season", json={"name": f"Pressure {i}"}).raise_for_status()
        season = api.sessions[sid]["season"]
        played = 0
        while not season.is_regular_season_complete() and (not weeks or played < weeks):
            season.simulate_week()
            played += 1
        api.sessions.pop(sid, None)


def print_table(title, rows, cols):
    print(f"\n{title}")
    print(f"  {'':22}" + "".join(f"{c[:13]:>14}" for c in cols))
    for name, row in rows.items():
        print(f"  {name[:22]:22}" + "".join(f"{str(row.get(c, '')):>14}" for c in cols))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seasons", type=int, default=1)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--weeks", type=int, default=0, help="stop each season after this many weeks (quick checks)")
    ap.add_argument("--json", help="also write the summary to this file")
    args = ap.parse_args()
    c = Collector()
    run_seasons(args.seasons, args.seed, c, args.weeks)
    s = c.summary()
    print(f"{s['games']} games across {args.seasons} season(s), seed {args.seed}")
    print("\nLeague, per team per game")
    for k, v in s["league"].items():
        print(f"  {k:32} {v:7.2f}")
    cols = ["1", "2", "3", "4", "5", "6", "mean", "n"]
    print_table("Intended rushers by scheme (percent of kick pass calls)", s["rushers_by_scheme"], cols)
    print_table("Intended rushers by down and distance", s["rushers_by_down"], cols)
    print_table("Intended rushers by score state (defense view)", s["rushers_by_score"], cols)
    print_table("Results by rusher count", s["by_rush_count"],
                ["attempts", "sack_pct", "hurry_pct", "completion_pct"])
    print_table("Runs, stops and explosive plays by defensive scheme", s["scheme_runs"],
                ["carries", "ypc", "stuff_pct", "tfl_pct", "explosive_run_pct", "run_40_plus_pct",
                 "kp_comp_pct", "kp_sack_pct", "explosive_kp_pct", "kp_yards_per_att"])
    print("\nRush call after the opponent's last 4 to 6 kick passes")
    for k, v in s["adaptation"].items():
        print(f"  {k:32} {v:7}")
    print("\nFront on runs: after the opponent's last 4 to 6 runs (hot = 5+ yards a carry without the longest)"
          " and by the coordinator's recorded front adjustment")
    for k, v in s["front_after_runs"].items():
        print(f"  {k:8} {v}")
    print_table("Defense by front grade (quartiles of teams by pass rush and by run stop)", s["by_front"],
                ["teams", "sacks_per_game", "sack_pct", "tfl_per_game_incl_sacks", "tfl_no_sacks_per_game",
                 "stuff_pct"])
    if s["top_disruption"]:
        print("\nTop single game disruption scores")
        for r in s["top_disruption"]:
            print(f"  {r['score']:5.1f}  {r['team'][:22]:22} {r['note']}")
    if s["pressure_reasons"]:
        print("\nRecorded pressure reasons (most common)")
        for k, v in s["pressure_reasons"].items():
            print(f"  {v:6}  {k}")
    if args.json:
        with open(args.json, "w") as f:
            json.dump(s, f, indent=1)


if __name__ == "__main__":
    main()
