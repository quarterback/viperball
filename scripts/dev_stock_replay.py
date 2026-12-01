"""Calibration harness for the staff development stock (engine/dev_stock.py).

Builds generated college rosters and staffs, then runs several offseasons
twice from the same start: once with the old path (head coach dev_boost and
position allowances widening the natural arcs, as dynasty.py did before) and
once with the stock path (natural arcs plus staff teaching). It prints the
league rating distribution after each offseason for both, and the gap
between the best and worst coached programs.

Usage:  python scripts/dev_stock_replay.py [teams] [seasons] [seed]
"""
from __future__ import annotations

import copy
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.coaching import compute_dev_boost, generate_coaching_staff, get_sub_archetype_effects
from engine.coach_career import position_boost
from engine.development import apply_team_development
from engine.dev_stock import develop_team
from engine.position_staff import ensure_position_staff, instruction
from engine.recruiting import generate_single_recruit
from engine.roster_continuity import COLLEGE_DEPTH

ATTRS = ("speed", "stamina", "agility", "power", "awareness", "hands", "kicking",
         "kick_power", "kick_accuracy", "lateral_skill", "tackling")
YEARS = ("Freshman", "Sophomore", "Junior", "Senior")


def build(n_teams: int, seed: int):
    rng = random.Random(seed)
    teams = {}
    staffs = {}
    prestige = {}
    for t in range(n_teams):
        name = f"Team{t:03d}"
        prestige[name] = rng.randint(20, 95)
        staffs[name] = generate_coaching_staff(name, prestige[name], 2026, rng=rng)
        cards = []
        for pos, n in COLLEGE_DEPTH.items():
            for i in range(n):
                c = generate_single_recruit(f"{name}-{pos}-{i}", position=pos, rng=rng).to_player_card(name)
                # Start everyone as a freshman so four offseasons cover a career.
                c.year = "Freshman"
                cards.append(c)
        teams[name] = cards
    ensure_position_staff(staffs, prestige, 2026)
    return teams, staffs


def set_games(cards, rng):
    by_pos = {}
    for c in cards:
        by_pos.setdefault(c.position, []).append(c)
    for pos, group in by_pos.items():
        group.sort(key=lambda c: -c.overall)
        starters = max(1, len(group) // 2)
        for i, c in enumerate(group):
            c.season_games_played = 10 if i < starters else rng.randint(0, 10)


def legacy(cards, staff, rng):
    boost = compute_dev_boost(staff)
    hc = staff.get("head_coach")
    if hc:
        boost *= get_sub_archetype_effects(hc).get("development_bonus_multiplier", 1.0)
    apply_team_development(cards, rng=rng, dev_boost=boost,
                           position_boosts={p.position: position_boost(staff, p.position) for p in cards},
                           position_instructions={p.position: instruction(staff, p.position, {}) for p in cards})


def stock(cards, staff, rng, ledger, season):
    hc = staff.get("head_coach")
    mult = get_sub_archetype_effects(hc).get("development_bonus_multiplier", 1.0) if hc else 1.0
    develop_team(cards, staff, season=season, ledger=ledger, rng=rng, dq_boost=0.0,
                 hc_multiplier=mult)


def summary(teams):
    ovr = [c.overall for cards in teams.values() for c in cards]
    attr = [getattr(c, a) for cards in teams.values() for c in cards for a in ATTRS]
    q = statistics.quantiles(ovr, n=10)
    return {"ovr_mean": statistics.mean(ovr), "ovr_sd": statistics.pstdev(ovr),
            "ovr_p10": q[0], "ovr_p90": q[-1], "attr_mean": statistics.mean(attr),
            "share_80": sum(o >= 80 for o in ovr) / len(ovr)}


def staff_score(staff):
    """A rough teaching score, for splitting programs into quartiles."""
    vals = [getattr(c, "development", 50) for c in staff.values() if hasattr(c, "development")]
    hc = staff.get("head_coach")
    return (getattr(hc, "development", 50) * 2 + sum(vals)) / (2 + len(vals))


def gains_by_quartile(start, end, staffs):
    order = sorted(staffs, key=lambda t: staff_score(staffs[t]))
    n = len(order)
    out = {}
    for label, names in (("bottom quarter", order[: n // 4]), ("top quarter", order[-(n // 4):])):
        g = []
        for t in names:
            s = {c.player_id: c.overall for c in start[t]}
            g += [c.overall - s[c.player_id] for c in end[t]]
        out[label] = statistics.mean(g)
    return out


def main():
    n_teams = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    seasons = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 7
    teams, staffs = build(n_teams, seed)
    start = copy.deepcopy(teams)
    old = copy.deepcopy(teams)
    new = copy.deepcopy(teams)
    ledger = {}
    print(f"{n_teams} programs, {sum(len(c) for c in teams.values())} players, seed {seed}")
    s = summary(start)
    print(f"start      ovr mean {s['ovr_mean']:.2f} sd {s['ovr_sd']:.2f} p10 {s['ovr_p10']:.1f} "
          f"p90 {s['ovr_p90']:.1f} attr {s['attr_mean']:.2f}")
    for y in range(seasons):
        season = 2026 + y
        for t in sorted(teams):
            g = random.Random(f"games:{seed}:{t}:{season}")
            set_games(old[t], g)
            g = random.Random(f"games:{seed}:{t}:{season}")
            set_games(new[t], g)
            legacy(old[t], staffs[t], random.Random(f"dev:{seed}:{t}:{season}"))
            stock(new[t], staffs[t], random.Random(f"dev:{seed}:{t}:{season}"), ledger, season)
        a, b = summary(old), summary(new)
        print(f"after {y + 1}    old ovr {a['ovr_mean']:.2f} sd {a['ovr_sd']:.2f} attr {a['attr_mean']:.2f} 80+ {a['share_80']:.3f}"
              f"  |  new ovr {b['ovr_mean']:.2f} sd {b['ovr_sd']:.2f} attr {b['attr_mean']:.2f} 80+ {b['share_80']:.3f}")
    qo = gains_by_quartile(start, old, staffs)
    qn = gains_by_quartile(start, new, staffs)
    print("overall gain over the run by staff quality quarter:")
    for k in qo:
        print(f"  {k:15s} old {qo[k]:.2f}  new {qn[k]:.2f}")
    print(f"  spread (top minus bottom)  old {qo['top quarter'] - qo['bottom quarter']:.2f}"
          f"  new {qn['top quarter'] - qn['bottom quarter']:.2f}")
    left = [max(0.0, e['stock_total'] - e['spent']) / e['stock_total'] for e in ledger.values()]
    print(f"stock left at the end: mean share {statistics.mean(left):.2f}, "
          f"none left {sum(x <= 0.02 for x in left) / len(left):.3f}")


if __name__ == "__main__":
    main()
