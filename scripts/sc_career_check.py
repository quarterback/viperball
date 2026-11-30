"""Check strength and conditioning coaches in the carousel.

Builds a small dynasty of generated programs and runs offseasons without
playing games: each year every program gets a win and loss record drawn
from its prestige, its players develop (which books the S&C coach's line
work on her record), the coaching carousel runs, then the front office
offseason. It reports how many S&C coaches moved into coaching jobs, how
many moved to a bigger program as S&C coach, who they were, and checks:

* no general manager ever holds a coaching or S&C seat, and no coach or
  S&C coach ever holds a general manager seat;
* every program always has exactly one S&C coach and one general manager;
* the same seed gives the same moves twice.

Usage:  python scripts/sc_career_check.py [teams] [years] [seed]
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import dev_stock, front_office as fo, nil_economy as ne
from engine.coaching import generate_coaching_staff
from engine.dynasty import create_dynasty
from engine.front_office import sc_tenure_factor
from engine.recruiting import generate_single_recruit
from engine.roster_continuity import COLLEGE_DEPTH

YEARS = ("Freshman", "Sophomore", "Junior", "Senior")


def fresh(name, pos, tag, rng, year="Freshman"):
    c = generate_single_recruit(f"{name}-{pos}-{tag}", position=pos, rng=rng).to_player_card(name)
    c.year = year
    c.season_games_played = rng.randint(0, 12)
    return c


def simulate(n, years, seed):
    rng = random.Random(seed)
    names = [f"Team{t:03d}" for t in range(n)]
    dyn = create_dynasty(f"SC check {seed}", "Coach", names[0], starting_year=2026)
    dyn.add_conference("Test", names)
    cards = {}
    for t in names:
        dyn.team_prestige[t] = rng.randint(20, 95)
        dyn._coaching_staffs[t] = generate_coaching_staff(t, dyn.team_prestige[t], 2026, rng=rng)
        cards[t] = [fresh(t, pos, i, rng, YEARS[i % 4]) for pos, k in COLLEGE_DEPTH.items() for i in range(k)]
    ne.ensure(dyn, cards, 2026)
    ledger = {}
    log = {"coach": [], "moved": [], "problems": []}
    for y in range(years):
        year = 2026 + y
        for t in names:
            p = dyn.team_prestige[t]
            w = max(0, min(12, int(round(rng.gauss(2 + 8 * p / 100.0, 1.8)))))
            dyn.team_histories[t].season_records[year] = {"wins": w, "losses": 12 - w}
            sc = ne.sc_for(dyn, t)
            report = dev_stock.develop_team(cards[t], dyn._coaching_staffs[t], season=year, ledger=ledger,
                                            rng=random.Random(f"dev:{seed}:{t}:{y}"), team=t,
                                            sc=sc, sc_tenure=sc_tenure_factor(sc, year + 1))
            fo.record_sc_lines(sc, year, t, getattr(report, "sc_lines", None))
            r = random.Random(f"class:{seed}:{t}:{y}")
            keep = [c for c in cards[t] if c.year != "Graduate"]
            keep += [fresh(t, c.position, f"y{y}-{i}", r) for i, c in enumerate(cards[t]) if c.year == "Graduate"]
            cards[t] = keep
        dyn.current_year = year + 1
        result = dyn.run_coaching_offseason(cards, rng=random.Random(f"carousel:{seed}:{y}"))
        ne.offseason_open(dyn, cards, year + 1)
        ne.ensure(dyn, cards, year + 1)
        st = ne.state(dyn)
        log["coach"] += [dict(m, year=year + 1) for m in result.get("sc_moves", [])]
        log["moved"] += [dict(e, year=year + 1) for e in st["events"].get(str(year + 1), [])
                         if e.get("kind") == "sc_moved"]
        # The standing checks.
        for t in names:
            if not fo.is_sc(st["scs"].get(t)):
                log["problems"].append(f"{year + 1}: {t} has no S&C coach")
            if not fo.is_gm(st["gms"].get(t)):
                log["problems"].append(f"{year + 1}: {t} has no general manager")
            for role, c in dyn._coaching_staffs[t].items():
                if isinstance(c, dict) or str(getattr(c, "coach_id", "")).startswith("GM-"):
                    log["problems"].append(f"{year + 1}: {t} {role} is not a coach card")
        ids = [s["id"] for s in st["scs"].values()]
        if len(ids) != len(set(ids)):
            log["problems"].append(f"{year + 1}: one S&C coach holds two seats")
        if any(not fo.is_gm(g) for g in st["gm_pool"]) or any(not fo.is_sc(s) for s in st["sc_pool"]):
            log["problems"].append(f"{year + 1}: a market pool holds the wrong kind of card")
    return dyn, log


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    years = int(sys.argv[2]) if len(sys.argv) > 2 else 12
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 7
    dyn, log = simulate(n, years, seed)
    _, again = simulate(n, years, seed)
    print(f"{n} programs, {years} offseasons, seed {seed}")
    print(f"S&C coaches hired into coaching jobs: {len(log['coach'])} ({len(log['coach']) / years:.1f} a year)")
    by_role = {}
    for m in log["coach"]:
        by_role[m["role"]] = by_role.get(m["role"], 0) + 1
    print("  by job: " + (", ".join(f"{r} {k}" for r, k in sorted(by_role.items())) or "none"))
    for m in log["coach"][:12]:
        print(f"  {m['year']}: {m['name']} ({m['seasons']} seasons, reputation {m['reputation']:.0f}), "
              f"S&C at {m['from_team']} (prestige {dyn.team_prestige[m['from_team']]}), became {m['role']} at "
              f"{m['to_team']} (prestige {dyn.team_prestige[m['to_team']]})")
    print(f"S&C coaches hired away by a bigger program: {len(log['moved'])} ({len(log['moved']) / years:.1f} a year)")
    for e in log["moved"][:8]:
        print(f"  {e['year']}: {e['sc']} from {e['old']} (prestige {dyn.team_prestige[e['old']]}) "
              f"to {e['team']} (prestige {dyn.team_prestige[e['team']]})")
    reps = sorted(fo.sc_reputation(s) for s in ne.state(dyn)["scs"].values())
    print(f"working S&C reputations at the end: lowest {reps[0]:.0f}, middle {reps[len(reps) // 2]:.0f}, highest {reps[-1]:.0f}")
    print("same seed, same moves: " + ("yes" if (log["coach"], log["moved"]) == (again["coach"], again["moved"]) else "NO"))
    print("standing checks: " + ("all passed" if not log["problems"] else "; ".join(log["problems"][:10])))


if __name__ == "__main__":
    main()
