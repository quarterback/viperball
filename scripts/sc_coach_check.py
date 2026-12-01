"""Check the strength and conditioning coach (engine/front_office.py).

Runs generated college rosters through offseasons of development three
ways from the same start, with no S&C coach, a poor one and a good one,
and reports the gains in the two categories the S&C teaches. Then runs
seasons of weekly and in game injury rolls with the poor and the good
coach's injury and recovery multipliers.

Usage:  python scripts/sc_coach_check.py [teams] [offseasons] [seed]
"""
from __future__ import annotations

import copy
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.coaching import generate_coaching_staff
from engine.dev_stock import CATEGORIES, develop_team
from engine.front_office import sc_injury_mult, sc_recovery_mult, sc_tenure_factor
from engine.injuries import InjuryTracker
from engine.position_staff import ensure_position_staff
from engine.recruiting import generate_single_recruit
from engine.roster_continuity import COLLEGE_DEPTH

PHYS = CATEGORIES["physical"][:2] + CATEGORIES["movement"]   # power, stamina, speed, agility
OTHER = ("hands", "lateral_skill", "awareness", "tackling", "kicking", "kick_power", "kick_accuracy")
GOOD = {"id": "SC-good", "fitness": 90, "speed": 88, "physio": 92, "since": 2026}
POOR = {"id": "SC-poor", "fitness": 32, "speed": 30, "physio": 30, "since": 2026}


def build(n, seed):
    rng = random.Random(seed)
    teams, staffs, prestige = {}, {}, {}
    for t in range(n):
        name = f"Team{t:03d}"
        prestige[name] = rng.randint(20, 95)
        staffs[name] = generate_coaching_staff(name, prestige[name], 2026, rng=rng)
        cards = []
        for pos, k in COLLEGE_DEPTH.items():
            for i in range(k):
                c = generate_single_recruit(f"{name}-{pos}-{i}", position=pos, rng=rng).to_player_card(name)
                c.year = "Freshman"
                c.season_games_played = rng.randint(0, 12)
                cards.append(c)
        teams[name] = cards
    ensure_position_staff(staffs, prestige, 2026)
    return teams, staffs


def run(teams, staffs, sc, seasons, seed):
    teams = copy.deepcopy(teams)
    ledger = {}
    start = {id(c): {a: getattr(c, a) for a in PHYS + OTHER} for cs in teams.values() for c in cs}
    start_ovr = {id(c): c.overall for cs in teams.values() for c in cs}
    for y in range(seasons):
        for t in sorted(teams):
            s = dict(sc, since=2026) if sc else None
            develop_team(teams[t], staffs[t], season=2026 + y, ledger=ledger,
                         rng=random.Random(f"dev:{seed}:{t}:{y}"), team=t,
                         sc=s, sc_tenure=sc_tenure_factor(s, 2027 + y))
    cards = [c for cs in teams.values() for c in cs]
    phys = statistics.mean(sum(getattr(c, a) - start[id(c)][a] for a in PHYS) for c in cards)
    other = statistics.mean(sum(getattr(c, a) - start[id(c)][a] for a in OTHER) for c in cards)
    ovr = statistics.mean(c.overall - start_ovr[id(c)] for c in cards)
    worse = sum(1 for c in cards for a in PHYS + OTHER if getattr(c, a) < start[id(c)][a])
    return cards, phys, other, ovr, worse


class _P:
    def __init__(self, i, pos, stamina):
        self.name, self.position, self.stamina, self.current_stamina = f"P{i}", pos, stamina, 100.0


class _T:
    def __init__(self, players):
        self.players = players


def injuries(mult, rec, seasons, seed):
    total, weeks = 0, []
    for s in range(seasons):
        tr = InjuryTracker()
        tr.seed(seed * 1000 + s)
        tr.team_injury_mult = {"A": mult}
        tr.team_recovery_mult = {"A": rec}
        r = random.Random(s)
        team = _T([_P(i, pos, r.randint(40, 90)) for i, pos in
                   enumerate(p for p, k in COLLEGE_DEPTH.items() for _ in range(k))])
        for wk in range(1, 13):
            tr.resolve_week(wk)
            tr.process_week(wk, {"A": team})
            for _ in range(60):   # contact plays a game
                p = team.players[r.randrange(len(team.players))]
                tr.roll_in_game_injury(p, "A", wk, "run")
        total += len(tr.season_log)
        weeks += [i.original_weeks_out for i in tr.season_log if i.tier not in ("severe", "day_to_day")]
    return total / seasons, statistics.mean(weeks) if weeks else 0.0


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 24
    seasons = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 7
    teams, staffs = build(n, seed)
    print(f"{n} programs, {sum(len(c) for c in teams.values())} players, {seasons} offseasons")
    for label, sc in (("no S&C", None), ("poor S&C", POOR), ("good S&C", GOOD)):
        for k in (1, seasons):
            _, phys, other, ovr, worse = run(teams, staffs, sc, k, seed)
            print(f"  {label:9s} after {k}: speed, agility, power, stamina +{phys:.2f} a player, "
                  f"other ratings +{other:.2f}, overall +{ovr:.2f}, ratings that fell {worse}")
    print("injuries, one 12 week season of weekly and in game rolls (mean of 400 seasons):")
    for label, sc in (("poor S&C", POOR), ("good S&C", GOOD)):
        m, rec = sc_injury_mult(sc, 2027), sc_recovery_mult(sc)
        n_inj, wk = injuries(m, rec, 400, seed)
        print(f"  {label:9s} rate x{m:.3f} recovery x{rec:.3f}: {n_inj:.2f} injuries a team, {wk:.2f} weeks out each")


if __name__ == "__main__":
    main()
