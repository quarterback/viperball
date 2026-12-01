"""Coach money over a few synthetic seasons of a league: the carousel runs
for real; only the games are replaced by a record drawn from prestige."""
import json, math, random, statistics, sys, time
ROOT = sys.argv[1]
SEASONS = int(sys.argv[2]) if len(sys.argv) > 2 else 5
ANNUITY = (sys.argv[3] != "off") if len(sys.argv) > 3 else True
NTEAMS = int(sys.argv[4]) if len(sys.argv) > 4 else 205
sys.path.insert(0, ROOT)
import os
os.chdir(ROOT)
from engine.dynasty import create_dynasty
from engine.nil_system import compute_team_prestige
from engine import coach_money as cm
from engine.season import load_teams_from_directory, estimate_team_prestige_from_roster
from engine.coach_roles import POSITION_ROLES

cm.PROMOTION_ANNUITY = ANNUITY
t0 = time.time()
teams = load_teams_from_directory("data/teams", fresh=True)
names = sorted(teams)[:NTEAMS]
conf = {}
for n in names:
    c = json.load(open(f"data/teams/{teams[n].school_id if hasattr(teams[n],'school_id') else ''}.json")) if False else None
import glob
by_name = {}
for f in glob.glob("data/teams/*.json"):
    info = json.load(open(f))["team_info"]
    by_name[info["school_name"]] = info.get("conference", "Independent")
dyn = create_dynasty("Measure", "Coach", names[0], starting_year=2026)
for n in names:
    conf.setdefault(by_name.get(n, "Independent"), []).append(n)
for c, ts in conf.items():
    dyn.add_conference(c, ts)
base = {n: estimate_team_prestige_from_roster(teams[n]) for n in names}
dyn.team_prestige = dict(base)
print("prestige low/mid/high", min(base.values()), statistics.median(base.values()), max(base.values()), file=sys.stderr)
rng = random.Random(4242)


def play_season(year):
    strength = {n: dyn.team_prestige.get(n, 50) + rng.gauss(0, 12) for n in names}
    recs = {}
    for n in names:
        p = 1 / (1 + math.exp(-(strength[n] - 50) / 14))
        w = sum(rng.random() < p for _ in range(12))
        recs[n] = {"wins": w, "losses": 12 - w}
    order = sorted(names, key=lambda n: (-recs[n]["wins"], -strength[n]))
    for c, ts in conf.items():
        champ = max(ts, key=lambda n: (recs[n]["wins"], strength[n]))
        recs[champ]["conference_champion"] = True
    field = order[:8]
    for n in field:
        recs[n]["playoff"] = True

    def game(a, b):
        pa = 1 / (1 + math.exp(-(strength[a] - strength[b]) / 12))
        return (a, b) if rng.random() < pa else (b, a)
    qf = [game(field[i], field[7 - i]) for i in range(4)]
    semis = [w for w, _ in qf]
    for n in semis:
        recs[n]["semi"] = True
    f1, f2 = game(semis[0], semis[3]), game(semis[1], semis[2])
    fin = [f1[0], f2[0]]
    champ, runner = game(*fin)
    recs[champ]["champion"] = True
    recs[runner]["finalist"] = True
    for n in semis:
        if n not in fin:
            recs[n]["final_four"] = True
    bowl = order[8:24]
    for i in range(0, len(bowl), 2):
        w, _ = game(bowl[i], bowl[i + 1])
        recs[w]["bowl_win"] = True
    for n, r in recs.items():
        r.pop("semi", None)
        h = dyn.team_histories[n]
        h.season_records[year] = r
        h.total_wins += r["wins"]
        h.total_losses += r["losses"]
        h.total_championships += int(bool(r.get("champion")))


def quart(rows):
    rows = sorted(rows)
    if not rows:
        return (0, 0, 0)
    return rows[0], rows[len(rows) // 2], rows[-1]


out = {"years": []}
for k in range(SEASONS + 1):
    year = 2026 + k
    if k > 0:
        play_season(year - 1)
        dyn.current_year = year
        hist = dyn.run_coaching_offseason({}, rng=random.Random(year + 7))
        for n in names:
            h = dyn.team_histories[n]
            dyn.team_prestige[n] = compute_team_prestige(h.total_wins, h.total_losses,
                                                         h.total_championships,
                                                         h.season_records[year - 1]["wins"])
    else:
        dyn.run_coaching_offseason({}, rng=random.Random(year + 7))  # builds staffs; opens the books
        hist = None
    st = cm.state(dyn)
    staffs = dyn._coaching_staffs
    pm = dyn.team_prestige
    ranked = sorted(names, key=lambda n: pm.get(n, 50))
    qn = len(ranked) // 4
    quarters = [ranked[i * qn:(i + 1) * qn] if i < 3 else ranked[3 * qn:] for i in range(4)]
    row = {"year": year}
    row["hc_by_quarter"] = [quart([cm.total_pay(staffs[n]["head_coach"]) for n in q if "head_coach" in staffs[n]])
                            for q in quarters]
    row["coord"] = quart([staffs[n][r].contract_salary for n in names for r in ("oc", "dc") if r in staffs[n]])
    row["stc"] = quart([staffs[n]["stc"].contract_salary for n in names if "stc" in staffs[n]])
    row["position"] = quart([c.contract_salary for n in names for r, c in staffs[n].items() if r in POSITION_ROLES])
    pools = [cm.pool(dyn, n, year) for n in names]
    starts = [st["pools"][n]["start"] for n in names]
    row["pool"] = quart(pools)
    row["pool_vs_start"] = round(sum(pools) / sum(starts), 4)
    row["pools_above_start"] = sum(p > s for p, s in zip(pools, starts))
    row["committed_over_pool"] = sum(cm.committed(dyn, n) > cm.pool(dyn, n, year) for n in names)
    log = st["log"].get(str(year), [])
    ext = [e for e in log if e["kind"] == "extension"]
    kinds = {}
    for e in ext:
        kinds[e["earned"]] = kinds.get(e["earned"], 0) + 1
        for why in e["reasons"]:
            kinds[why] = kinds.get(why, 0) + 1
    row["extensions"] = len(ext)
    row["extension_kinds"] = kinds
    row["boosters"] = {}
    for e in log:
        if e["kind"] == "booster":
            row["boosters"][e["why"]] = row["boosters"].get(e["why"], 0) + 1
    row["booster_amounts"] = quart([e["booster"] for e in log if e["kind"] == "booster"])
    row["priced_out"] = sum(e["kind"] == "priced_out" for e in log)
    row["kept"] = sum(e["kind"] == "kept" for e in log)
    if hist is not None:
        hires = hist["portal_hires"]
        seats = [h for h in hires if h.get("reason") not in ("kept_by_counter",)]
        row["seats_internal"] = sum(h.get("reason") == "internal_promotion" for h in seats)
        row["seats_external"] = len(seats) - row["seats_internal"]
        row["internal_by_role"] = {}
        for h in seats:
            if h.get("reason") == "internal_promotion":
                g = cm.group(h["role"])
                row["internal_by_role"][g] = row["internal_by_role"].get(g, 0) + 1
        hc = [h for h in seats if h["role"] == "head_coach"]
        row["hc_hires"] = len(hc)
        row["coord_to_hc"] = sum(h.get("previous_role") in ("oc", "dc", "stc") for h in hc)
        row["coord_to_hc_internal"] = sum(h.get("previous_role") in ("oc", "dc", "stc")
                                          and h.get("reason") == "internal_promotion" for h in hc)
        row["pos_to_hc"] = sum(h.get("previous_role") in POSITION_ROLES for h in hc)
        apps = [cm.appeal(c) for n in names for r, c in staffs[n].items() if r in ("oc", "dc")]
        row["coord_appeal"] = quart([round(a, 1) for a in apps])
    out["years"].append(row)
    print(json.dumps(row), flush=True)
print("seconds", round(time.time() - t0), file=sys.stderr)
