"""Check the strength and conditioning coach as the line coach.

Runs generated college programs through offseasons of development. Each
offseason the seniors graduate and freshmen arrive, so after four
offseasons every player on the roster has been raised by the same staff.

It reports, for a poor, an average and an elite S&C coach from the same
start:

* how much each of the five line ratings grew a year, offensive linemen
  and defensive linemen apart, and who taught it (the S&C coach, the rest
  of the staff, natural growth);
* the starting line each year: the pass block and run block composites of
  the best five offensive linemen, the pass rush and run stop composites
  of the best four defensive linemen (engine/front_ratings.py);
* the league check: with every program's own generated S&C coach, the
  mean line ratings under the old path (before she taught the lines) and
  the new one, so the league average can be seen not to inflate.

Usage:  python scripts/sc_line_check.py [teams] [offseasons] [seed]
"""
from __future__ import annotations

import copy
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import dev_stock
from engine.coaching import generate_coaching_staff
from engine.front_office import new_sc, sc_line_play, sc_tenure_factor
from engine.front_ratings import (FRONT_ATTRS, pass_block_composite, pass_rush_composite,
                                  run_block_composite, run_stop_composite)
from engine.position_staff import ensure_position_staff
from engine.recruiting import generate_single_recruit
from engine.roster_continuity import COLLEGE_DEPTH

YEARS = ("Freshman", "Sophomore", "Junior", "Senior")
ELITE = {"kind": "sc", "id": "SC-elite", "fitness": 90, "speed": 88, "physio": 92, "line_play": 92, "since": 2022}
AVERAGE = {"kind": "sc", "id": "SC-average", "fitness": 55, "speed": 55, "physio": 55, "line_play": 55, "since": 2022}
POOR = {"kind": "sc", "id": "SC-poor", "fitness": 32, "speed": 30, "physio": 30, "line_play": 32, "since": 2022}
SIDES = (("OL", "Offensive Line"), ("DL", "Defensive Line"))


def fresh(name, pos, tag, rng, year="Freshman"):
    c = generate_single_recruit(f"{name}-{pos}-{tag}", position=pos, rng=rng).to_player_card(name)
    c.year = year
    c.season_games_played = rng.randint(0, 12)
    return c


def build(n, seed):
    rng = random.Random(seed)
    teams, staffs, prestige = {}, {}, {}
    for t in range(n):
        name = f"Team{t:03d}"
        prestige[name] = rng.randint(20, 95)
        staffs[name] = generate_coaching_staff(name, prestige[name], 2026, rng=rng)
        teams[name] = [fresh(name, pos, i, rng, YEARS[i % 4])
                       for pos, k in COLLEGE_DEPTH.items() for i in range(k)]
    ensure_position_staff(staffs, prestige, 2026)
    return teams, staffs, prestige


def starters(cards):
    ol = [c for c in cards if c.position == "Offensive Line"]
    dl = [c for c in cards if c.position == "Defensive Line"]
    top = lambda group, f, k: statistics.mean(sorted((f(c) for c in group), reverse=True)[:k])
    return {"pass block": top(ol, pass_block_composite, 5), "run block": top(ol, run_block_composite, 5),
            "pass rush": top(dl, pass_rush_composite, 4), "run stop": top(dl, run_stop_composite, 4)}


def run(teams, staffs, sc_of, seasons, seed):
    """sc_of(team) -> S&C dict or None. Returns per offseason rows."""
    teams = copy.deepcopy(teams)
    ledger = {}
    out = []
    for y in range(seasons):
        grow = {s: {a: [0.0, 0.0, 0.0, 0] for a in FRONT_ATTRS} for s, _ in SIDES}   # total, sc, staff, n
        for t in sorted(teams):
            cards = teams[t]
            sc = sc_of(t)
            before = {id(c): {a: getattr(c, a) for a in FRONT_ATTRS} for c in cards}
            coached = {id(c): dict((ledger.get(c.player_id) or {}).get("coached", {})) for c in cards}
            dev_stock.develop_team(cards, staffs[t], season=2026 + y, ledger=ledger,
                                   rng=random.Random(f"dev:{seed}:{t}:{y}"), team=t,
                                   sc=sc, sc_tenure=sc_tenure_factor(sc, 2027 + y))
            for side, pos in SIDES:
                for c in cards:
                    if c.position != pos:
                        continue
                    entry = ledger.get(c.player_id) or {}
                    last = entry.get("last") or {}
                    for a in FRONT_ATTRS:
                        g = grow[side][a]
                        by_sc = (last.get("sc_line") or {}).get(a, 0)
                        taught = entry.get("coached", {}).get(a, 0) - coached[id(c)].get(a, 0)
                        g[0] += getattr(c, a) - before[id(c)][a]
                        g[1] += by_sc
                        g[2] += taught - by_sc
                        g[3] += 1
            # Seniors graduate, freshmen arrive.
            r = random.Random(f"class:{seed}:{t}:{y}")
            keep = [c for c in cards if c.year != "Graduate"]
            for i, c in enumerate(cards):
                if c.year == "Graduate":
                    keep.append(fresh(t, c.position, f"y{y}-{i}", r))
            for c in keep:
                if c.year != "Freshman":
                    c.season_games_played = r.randint(0, 12)
            teams[t] = keep
        every = [c for cs in teams.values() for c in cs]
        mean = {s: {a: statistics.mean(getattr(c, a) for c in every if c.position == pos)
                    for a in FRONT_ATTRS} for s, pos in SIDES}
        line = [starters(cs) for cs in teams.values()]
        out.append({"grow": grow, "mean": mean,
                    "starters": {k: statistics.mean(s[k] for s in line) for k in line[0]},
                    "spread": {k: statistics.pstdev(s[k] for s in line) for k in line[0]}})
    return out


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 24
    seasons = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 7
    teams, staffs, prestige = build(n, seed)
    print(f"{n} programs, {sum(len(c) for c in teams.values())} players, {seasons} offseasons, seed {seed}")
    print(f"start line: " + ", ".join(f"{k} {statistics.mean(starters(cs)[k] for cs in teams.values()):.1f}"
                                      for k in ("pass block", "run block", "pass rush", "run stop")))
    own = {"Offensive Line": ("pass_block", "run_block"),
           "Defensive Line": ("pass_rush_technique", "pass_rush_strength", "run_stop")}
    for label, sc in (("poor", POOR), ("average", AVERAGE), ("elite", ELITE)):
        rows = run(teams, staffs, lambda t, sc=sc: dict(sc), seasons, seed)
        print(f"\n{label} S&C (line play {sc_line_play(sc)})")
        for side, pos in SIDES:
            print(f"  {side}, points a player a year (mean of the {seasons} offseasons): total / from S&C / from the rest of the staff / natural")
            for a in FRONT_ATTRS:
                tot = sum(r["grow"][side][a][0] for r in rows)
                s_ = sum(r["grow"][side][a][1] for r in rows)
                st = sum(r["grow"][side][a][2] for r in rows)
                k = sum(r["grow"][side][a][3] for r in rows)
                mark = "*" if a in own[pos] else " "
                print(f"   {mark}{a:20s} {tot / k:5.2f} / {s_ / k:5.2f} / {st / k:5.2f} / {(tot - s_ - st) / k:5.2f}")
            s_ = sum(r["grow"][side][a][1] for r in rows for a in own[pos])
            st = sum(r["grow"][side][a][2] for r in rows for a in own[pos])
            if s_ + st > 0:
                print(f"    share of the coached line points (ratings marked *): S&C {100 * s_ / (s_ + st):.0f}%, "
                      f"rest of the staff {100 * st / (s_ + st):.0f}%")
        for i, r in enumerate(rows, 1):
            print(f"  starting line after {i}: " + ", ".join(f"{k} {v:.1f}" for k, v in r["starters"].items()))

    print("\nleague check: every program's own generated S&C coach, mean line ratings after each offseason")
    scs = {t: dict(new_sc(f"check:{seed}:{t}", prestige[t], 2026), since=2026 - (i % 4))
           for i, t in enumerate(sorted(teams))}
    print(f"  line play ratings in this league: mean {statistics.mean(sc_line_play(s) for s in scs.values()):.1f}, "
          f"lowest {min(sc_line_play(s) for s in scs.values())}, highest {max(sc_line_play(s) for s in scs.values())}")
    for label, on in (("old path", False), ("new path", True)):
        dev_stock.SC_LINE_ENABLED = on
        rows = run(teams, staffs, lambda t: scs[t], max(seasons, 6), seed)
        for i in (0, len(rows) // 2, len(rows) - 1):
            r = rows[i]
            print(f"  {label} after {i + 1}: OL pass block {r['mean']['OL']['pass_block']:.2f}, run block {r['mean']['OL']['run_block']:.2f}; "
                  f"DL technique {r['mean']['DL']['pass_rush_technique']:.2f}, strength {r['mean']['DL']['pass_rush_strength']:.2f}, "
                  f"run stop {r['mean']['DL']['run_stop']:.2f}; starters " +
                  ", ".join(f"{k} {v:.1f}" for k, v in r["starters"].items()))
        print(f"  {label}, spread between programs' starting lines at the end (standard deviation): " +
              ", ".join(f"{k} {v:.1f}" for k, v in rows[-1]["spread"].items()))
    dev_stock.SC_LINE_ENABLED = True


if __name__ == "__main__":
    main()
