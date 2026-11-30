"""Run seasons and offseasons through the app and measure where players go:
portal entries by reason, who finds a new school and starts there, where
five and four star recruits sign, how far from home, how the top 300 spread,
and the franchise players.

Usage, from the repository root:
    python scripts/motivation_check.py <tag> [seasons] [checkpoint.pkl]

Four game seasons to keep it short. Writes <tag>_metrics.json, a scratch
database and a checkpoint after each season (<tag>_ck<n>.pkl) into the folder
named by VB_CHECK_DIR, or a new temporary folder. Pass a checkpoint to rerun
an offseason from the end of a season already played. Set VB_FRANCHISE=0 to
run without franchise players.
"""
import os, sys, json, pickle, time, statistics, collections, tempfile
HERE = os.environ.get("VB_CHECK_DIR") or tempfile.mkdtemp(prefix="vb-motivation-")
TAG = sys.argv[1] if len(sys.argv) > 1 else "run"
SEASONS = int(sys.argv[2]) if len(sys.argv) > 2 else 2
LOAD = sys.argv[3] if len(sys.argv) > 3 else None
os.environ["VIPERBALL_DB_PATH"] = os.path.join(HERE, f"{TAG}.db")
if os.path.exists(os.environ["VIPERBALL_DB_PATH"]) and not LOAD:
    os.remove(os.environ["VIPERBALL_DB_PATH"])
sys.path.insert(0, os.getcwd())

from fastapi.testclient import TestClient
from api import main as api_main
from engine import nil_economy
from engine.home_miles import miles
from engine.roster_continuity import COLLEGE_DEPTH

client = TestClient(api_main.app)
if os.environ.get("VB_FRANCHISE") == "0":
    nil_economy.FRANCHISE_CUTOFF = 0.0
COACH = "Gonzaga"


def ok(r):
    assert r.status_code == 200, (r.status_code, r.text[:400])
    return r.json()


def n_start(pos):
    return max(1, round(COLLEGE_DEPTH.get(pos, 4) * 0.5))


def tiers(prestige):
    order = sorted(prestige, key=lambda t: (-prestige[t], t))
    n = len(order)
    out = {}
    for i, t in enumerate(order):
        out[t] = 1 if i < n * 0.2 else (2 if i < n * 0.5 else 3)
    return out


def play_season(sid):
    t0 = time.time()
    ok(client.post(f"/sessions/{sid}/dynasty/start-season", json={}))
    ok(client.post(f"/sessions/{sid}/season/simulate-rest", json={}))
    s = api_main.sessions[sid]
    if s["phase"] == "bowls_pending":
        ok(client.post(f"/sessions/{sid}/season/bowls"))
    if s["phase"] == "playoffs_pending":
        ok(client.post(f"/sessions/{sid}/season/playoffs"))
    print("season done", s["phase"], round(time.time() - t0), "s", flush=True)


def offseason(sid):
    s = api_main.sessions[sid]
    dyn = s["dynasty"]
    m = {}
    ok(client.post(f"/sessions/{sid}/dynasty/advance"))
    year = dyn.current_year
    m["year"] = year
    off = s["offseason"]
    portal = off["portal"]
    cards = off["player_cards"]
    st = nil_economy.state(dyn)
    plans = (st["open"].get(str(year)) or {}).get("plans", {})
    budgets = {t: p["budget"] for t, p in plans.items()}
    top20 = set(sorted(budgets, key=lambda t: -budgets[t])[:20])
    prestige = dict(dyn.team_prestige)
    tier = tiers(prestige)
    btier = tiers(budgets)
    states = {t: nil_economy.home_state(t, dyn, dyn.seasons.get(year - 1)) for t in cards}

    m["roster_players"] = sum(1 for cs in cards.values() for c in cs if c.year != "Graduate")
    m["portal_size"] = len(portal.entries)
    m["portal_reasons"] = dict(collections.Counter(e.reason for e in portal.entries))
    opn = st["open"].get(str(year)) or {}
    m["whisperer"] = {k: opn.get(k) for k in ("asked", "kept", "left")}

    ok(client.post(f"/sessions/{sid}/offseason/nil/allocate", json={}))
    ok(client.post(f"/sessions/{sid}/offseason/portal/resolve"))

    # Portal outcomes
    moved = [e for e in portal.entries if e.committed_to and e.committed_to != e.origin_team]
    m["portal_moved"] = len(moved)
    m["portal_moved_by_reason"] = dict(collections.Counter(e.reason for e in moved))
    m["portal_with_offers"] = sum(1 for e in portal.entries if e.offers)
    log = (st.get("portal_log") or {}).get(str(year))
    if log:
        mv = [r for r in log if r["to"]]
        m["log_moved_by_reason"] = dict(collections.Counter(r["reason"] for r in mv))
        m["log_starts_by_reason"] = dict(collections.Counter(r["reason"] for r in mv if r.get("starts")))
        hm = [r for r in mv if r["reason"] == "closer_to_home" and "miles_was" in r]
        m["log_home_closer"] = [sum(1 for r in hm if r["miles_now"] < r["miles_was"]), len(hm)]

    def starts_at(e, team):
        better = sum(1 for c in cards.get(team, []) if c.year != "Graduate" and c.position == e.position
                     and c is not e.player_card and c.overall > e.overall)
        # other incoming transfers at the same position who are better
        better += sum(1 for o in moved if o is not e and o.committed_to == team and o.position == e.position
                      and o.overall > e.overall)
        better -= sum(1 for o in moved if o.origin_team == team and o.position == e.position
                      and o.overall > e.overall)
        return better < n_start(e.position)

    pt = [e for e in moved if e.reason == "seeking_playing_time"]
    m["pt_moved"] = len(pt)
    m["pt_starts_at_new"] = sum(1 for e in pt if starts_at(e, e.committed_to))
    m["pt_started_at_old"] = sum(1 for e in pt if starts_at(e, e.origin_team))
    m["all_moved_start_new"] = sum(1 for e in moved if starts_at(e, e.committed_to))
    home_moved = [e for e in moved if e.reason == "closer_to_home"]
    d_old = [miles(e.player_card.hometown_state, states.get(e.origin_team, "")) for e in home_moved]
    d_new = [miles(e.player_card.hometown_state, states.get(e.committed_to, "")) for e in home_moved]
    pairs = [(a, b) for a, b in zip(d_old, d_new) if a is not None and b is not None]
    m["home_moved"] = len(home_moved)
    m["home_moved_closer"] = sum(1 for a, b in pairs if b < a)
    m["home_moved_avg_old_new"] = [round(statistics.mean(a for a, _ in pairs)) if pairs else None,
                                   round(statistics.mean(b for _, b in pairs)) if pairs else None]
    top_portal = sorted(portal.entries, key=lambda e: -e.overall)[:100]
    tp_moved = [e for e in top_portal if e.committed_to and e.committed_to != e.origin_team]
    m["top100_portal_moved"] = len(tp_moved)
    m["top100_portal_to_top20_budgets"] = sum(1 for e in tp_moved if e.committed_to in top20)
    m["portal_moved_dest_tier"] = dict(collections.Counter(tier.get(e.committed_to, 0) for e in moved))

    ok(client.post(f"/sessions/{sid}/offseason/recruiting/resolve"))
    pool = off["recruit_pool"]
    signed = [r for r in pool if r.signed and r.committed_to and not r.is_walkon]
    m["recruits_pool"] = len(pool)
    m["recruits_signed"] = len(signed)
    for stars in (5, 4, 3):
        grp = [r for r in signed if r.stars == stars]
        c = collections.Counter(tier.get(r.committed_to, 0) for r in grp)
        m[f"star{stars}"] = {"n": len(grp), "tier1": c[1], "tier2": c[2], "tier3": c[3],
                              "outside_top_pct": round(100 * (c[2] + c[3]) / max(1, len(grp)), 1),
                              "pool": sum(1 for r in pool if r.stars == stars)}
    for stars in (5, 4):
        grp = [r for r in signed if r.stars == stars]
        c = collections.Counter(btier.get(r.committed_to, 0) for r in grp)
        m[f"star{stars}_by_budget"] = {"n": len(grp), "tier1": c[1], "tier2": c[2], "tier3": c[3],
                                        "outside_top_pct": round(100 * (c[2] + c[3]) / max(1, len(grp)), 1)}
    try:
        from engine import motivation as mo
        from engine.roster_continuity import projected_rosters
        w = mo.World.build(dyn, projected_rosters(cards, portal), year, dyn.seasons.get(year - 1))
        why = collections.Counter()
        for r in signed:
            if r.stars != 5 or btier.get(r.committed_to) == 1:
                continue
            prof = mo.profile_of(r)
            mine = mo.recruit_parts(r, r.committed_to, w)
            alts = [t for t in r.offers if btier.get(t) == 1]
            if not alts:
                why["no offer from a top program"] += 1
                continue
            def core(t):
                pp = mo.recruit_parts(r, t, w)
                return sum(prof[k] * pp[k] for k in ("playing_time", "scheme", "home", "prestige")), pp
            best = max(alts, key=lambda t: core(t)[0])
            bp = core(best)[1]
            gain = {k: prof[k] * (mine[k] - bp[k]) for k in ("playing_time", "scheme", "home")}
            k = max(gain, key=gain.get)
            why[k if gain[k] > 2 else "other (money, coaches, chance)"] += 1
        m["star5_outside_top_budget_why"] = dict(why)
    except Exception as exc:
        m["why_error"] = repr(exc)
    dist = []
    same_state = 0
    usa = 0
    for r in signed:
        hs = r.hometown.split(",")[-1].strip() if "," in r.hometown else ""
        d = miles(hs, states.get(r.committed_to, ""))
        if d is not None:
            dist.append(d)
            usa += 1
            same_state += hs == states.get(r.committed_to, "")
    m["recruit_miles_avg"] = round(statistics.mean(dist)) if dist else None
    m["recruit_miles_median"] = round(statistics.median(dist)) if dist else None
    m["recruit_same_state_pct"] = round(100 * same_state / max(1, usa), 1)
    for stars in (5, 4):
        dd = [miles(r.hometown.split(",")[-1].strip(), states.get(r.committed_to, "")) for r in signed if r.stars == stars]
        dd = [x for x in dd if x is not None]
        m[f"star{stars}_miles_avg"] = round(statistics.mean(dd)) if dd else None
    top300 = sorted(pool, key=lambda r: (-r.stars, -r.true_overall, r.recruit_id))[:300]
    t3 = [r for r in top300 if r.signed and r.committed_to and not r.is_walkon]
    progs = collections.Counter(r.committed_to for r in t3)
    m["top300_signed"] = len(t3)
    m["top300_programs"] = len(progs)
    m["top300_to_top20_budgets_pct"] = round(100 * sum(v for t, v in progs.items() if t in top20) / max(1, len(t3)), 1)
    m["top300_max_one_program"] = max(progs.values()) if progs else 0
    top20p = set(sorted(prestige, key=lambda t: -prestige[t])[:20])
    m["top300_to_top20_prestige_pct"] = round(100 * sum(v for t, v in progs.items() if t in top20p) / max(1, len(t3)), 1)
    # franchise players, if the build has them
    fr = (st.get("franchise") or {}).get(str(year))
    if fr is not None:
        opn2 = st["open"].get(str(year)) or {}
        m["franchise_eligible"] = len(opn2.get("franchise_ok") or [])
        m["franchise_by_how"] = dict(collections.Counter(r["how"] for r in fr))
        m["franchise_bids_recruit"] = len([b for b in (opn2.get("franchise_bids") or {}).values()])
        m["franchise_bids_portal"] = sum(len(getattr(e, "franchise_bids", {}) or {}) for e in portal.entries)
        m["franchise_booster_median"] = round(statistics.median([r["booster"] for r in fr])) if fr else None
        by_team = collections.defaultdict(list)
        for r in signed:
            by_team[r.committed_to].append(r)
        rec = [r for r in fr if r["how"] == "recruit"]
        if rec:
            others = []
            for r in rec:
                o = [x for x in by_team[r["team"]] if f"{x.recruit_id}|{x.first_name} {x.last_name}" != r["key"]]
                if o:
                    b = max(o, key=lambda x: (x.stars, x.true_overall))
                    others.append((b.stars, b.true_overall))
            m["franchise_recruit_avg_stars_ovr"] = [round(statistics.mean(r["stars"] for r in rec), 2), round(statistics.mean(r["ovr"] for r in rec), 1)]
            if others:
                m["franchise_recruit_next_best_stars_ovr"] = [round(statistics.mean(a for a, _ in others), 2), round(statistics.mean(b for _, b in others), 1)]
        okset = set(opn2.get("franchise_ok") or [])
        nof = [max(v, key=lambda x: (x.stars, x.true_overall)) for t, v in by_team.items() if t in okset and t not in {r["team"] for r in rec} and v]
        if nof:
            m["eligible_no_franchise_best_recruit_stars_ovr"] = [round(statistics.mean(x.stars for x in nof), 2), round(statistics.mean(x.true_overall for x in nof), 1)]
        tr = [r for r in fr if r["how"] == "transfer"]
        if tr:
            m["franchise_transfer_avg_ovr"] = round(statistics.mean(r["ovr"] for r in tr), 1)
            oth = []
            for r in tr:
                o = [e.overall for e in moved if e.committed_to == r["team"] and e.player_name != r["player"]]
                if o: oth.append(max(o))
            m["franchise_transfer_next_best_ovr"] = round(statistics.mean(oth), 1) if oth else None
        allmv = [e.overall for e in moved if e.committed_to in okset]
        m["eligible_transfer_avg_ovr"] = round(statistics.mean(allmv), 1) if allmv else None
        kp = [r for r in fr if r["how"] == "kept"]
        if kp:
            m["franchise_kept_avg_ovr"] = round(statistics.mean(r["ovr"] for r in kp), 1)
    ok(client.post(f"/sessions/{sid}/offseason/complete"))
    return m


def main():
    if LOAD:
        with open(LOAD, "rb") as f:
            sid, sess = pickle.load(f)
        api_main.sessions[sid] = sess
        start = 0
    else:
        sid = ok(client.post("/sessions"))["session_id"]
        ok(client.post(f"/sessions/{sid}/dynasty", json={
            "dynasty_name": "Motives", "coach_name": "Test", "coach_team": COACH,
            "games_per_team": 4, "playoff_size": 4, "bowl_count": 0}))
        start = 0
    out = []
    for i in range(SEASONS):
        if not (LOAD and i == 0):
            play_season(sid)
            try:
                with open(os.path.join(HERE, f"{TAG}_ck{i + 1}.pkl"), "wb") as f:
                    pickle.dump((sid, api_main.sessions[sid]), f)
            except Exception as exc:
                print("no checkpoint:", exc)
        t0 = time.time()
        m = offseason(sid)
        print("offseason", round(time.time() - t0), "s", flush=True)
        print(json.dumps(m, indent=1), flush=True)
        out.append(m)
        json.dump(out, open(os.path.join(HERE, f"{TAG}_metrics.json"), "w"), indent=1)
    print("written to", HERE)


if __name__ == "__main__":
    main()
