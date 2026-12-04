"""The strength and conditioning coach as the line coach, and her career
(engine/dev_stock.py line pass, engine/front_office.py, engine/sc_careers.py,
the S&C market in engine/nil_economy.py). Fast: no season is played except
in the one page test."""
import copy
import pickle
import random

from engine import dev_stock as D
from engine import front_office as fo
from engine import nil_economy as ne
from engine import sc_careers
from engine.coaching import CoachCard, generate_coaching_staff
from engine.position_staff import ensure_position_staff
from engine.recruiting import generate_single_recruit
from engine.roster_continuity import COLLEGE_DEPTH

LINE = ("Offensive Line", "Defensive Line")
ELITE = {"kind": "sc", "id": "SC-elite", "fitness": 90, "speed": 88, "physio": 92, "line_play": 92, "since": 2020}
POOR = {"kind": "sc", "id": "SC-poor", "fitness": 30, "speed": 30, "physio": 30, "line_play": 30, "since": 2020}


def _roster(team="A", seed=3):
    rng = random.Random(seed)
    cards = []
    for pos, k in COLLEGE_DEPTH.items():
        for i in range(k):
            c = generate_single_recruit(f"{team}-{pos}-{i}", position=pos, rng=rng).to_player_card(team)
            c.year, c.season_games_played = "Freshman", 10
            cards.append(c)
    return cards


def _staff(team="A", prestige=60, seed=5):
    staffs = {team: generate_coaching_staff(team, prestige, 2026, rng=random.Random(seed))}
    ensure_position_staff(staffs, {team: prestige}, 2026)
    return staffs[team]


def _develop(sc, seasons=3):
    cards, staff, ledger = _roster(), _staff(), {}
    start = {id(c): {a: getattr(c, a) for a in D.CATEGORY_OF} for c in cards}
    for y in range(seasons):
        report = D.develop_team(cards, staff, season=2026 + y, ledger=ledger,
                                rng=random.Random(f"d{y}"), team="A",
                                sc=copy.deepcopy(sc) if sc else None)
    return cards, start, ledger, report


def _line_gain(cards, start):
    return sum(getattr(c, a) - start[id(c)][a] for c in cards if c.position in LINE
               for a in D.LINE_ATTRS[c.position])


def test_line_play_rating_is_derived_once_and_stays():
    sc = {"kind": "sc", "id": "SC-0000beef", "fitness": 70, "speed": 50, "physio": 50}
    first = fo.sc_line_play(sc)
    assert 25 <= first <= 95 and sc["line_play"] == first
    assert fo.sc_line_play({"kind": "sc", "id": "SC-0000beef", "fitness": 70}) == first
    new = fo.new_sc("seed:team:2026", 60, 2026)
    assert new["line_play"] == fo.sc_line_play(dict(new, line_play=None))
    old = pickle.loads(pickle.dumps({k: v for k, v in new.items() if k != "line_play"}))
    ratings = {r["key"]: r["value"] for r in fo.sc_view(old, 2027)["ratings"]}
    assert ratings["line_play"] == new["line_play"]


def test_elite_sc_builds_the_lines_and_a_poor_one_adds_nothing():
    none_cards, s0, _, _ = _develop(None)
    poor_cards, s1, poor_ledger, _ = _develop(POOR)
    elite_cards, s2, elite_ledger, report = _develop(ELITE)
    base, poor, elite = _line_gain(none_cards, s0), _line_gain(poor_cards, s1), _line_gain(elite_cards, s2)
    assert poor == base                      # a poor one adds nothing, and takes nothing away
    assert elite > base * 1.6                # an elite one visibly builds the lines
    assert not any(e.get("sc_line") for e in poor_ledger.values())
    # She teaches linemen only, and only the ratings of their own line.
    for c in elite_cards:
        got = (elite_ledger[c.player_id].get("sc_line") or {})
        assert set(got) <= set(D.LINE_ATTRS.get(c.position, ()))
    assert report.sc_lines["ol_n"] == COLLEGE_DEPTH["Offensive Line"]
    assert set(report.sc_lines["dl"]) == set(D.LINE_ATTRS["Defensive Line"])


def test_sc_is_the_main_voice_and_the_staff_a_small_one():
    cards, start, ledger, _ = _develop(ELITE)
    by_sc = sum(sum((ledger[c.player_id].get("sc_line") or {}).values()) for c in cards)
    coached = sum(ledger[c.player_id]["coached"].get(a, 0) for c in cards if c.position in LINE
                  for a in D.LINE_ATTRS[c.position])
    assert by_sc > 0.7 * coached


def test_line_pass_limits_and_stock_hold():
    cards, staff, ledger = _roster(), _staff(), {}
    for y in range(4):
        before = {c.player_id: copy.deepcopy(ledger.get(c.player_id, {}).get("sc_line", {})) for c in cards}
        D.develop_team(cards, staff, season=2026 + y, ledger=ledger, rng=random.Random(y),
                       sc=dict(ELITE))
        for c in cards:
            e = ledger[c.player_id]
            assert e["spent"] <= e["stock_total"] + 1e-9
            now = e.get("sc_line", {})
            got = {a: now.get(a, 0) - before[c.player_id].get(a, 0) for a in now}
            assert all(0 <= v <= D.SC_LINE_ATTR_RATE for v in got.values())
            assert sum(got.values()) <= D.SC_LINE_SEASON_RAW_CAP
            for a in D.LINE_ATTRS.get(c.position, ()):
                assert e["coached"].get(a, 0) <= e["caps"][a] + D.SC_LINE_EXTRA_ROOM + 1e-9
                assert getattr(c, a) <= 99


def test_line_pass_is_deterministic_and_can_be_switched_off():
    a, sa, _, _ = _develop(ELITE, 2)
    b, sb, _, _ = _develop(ELITE, 2)
    assert [(c.pass_block, c.run_stop) for c in a] == [(c.pass_block, c.run_stop) for c in b]
    D.SC_LINE_ENABLED = False
    try:
        off, so, ledger, _ = _develop(ELITE, 2)
    finally:
        D.SC_LINE_ENABLED = True
    assert not any(e.get("sc_line") for e in ledger.values())


def test_reputation_rises_with_her_lines_and_reads_plainly():
    sc = fo.new_sc("rep", 50, 2026)
    low = fo.sc_reputation(sc)
    fo.record_sc_lines(sc, 2026, "A", {"ol": {"pass_block": 3.1, "run_block": 2.0},
                                        "dl": {"run_stop": 2.5}, "ol_n": 8, "dl_n": 7,
                                        "per_lineman": 6.0}, injuries=10, league_injuries=20.0)
    assert fo.sc_reputation(sc) > low
    fo.record_sc_lines(sc, 2026, "A", {"per_lineman": 9.0, "ol_n": 8})     # one row a year
    assert len(sc["lines"]) == 1
    view = fo.sc_view(sc, 2027)
    assert view["line_sentence"] == "Lines: pass block up 3.1 and run stop up 2.5 a player last offseason"
    assert "-" not in view["line_sentence"]


def _proven(i, team, since=2022):
    sc = fo.new_sc(f"proven:{i}", 90, since)
    sc.update({"fitness": 90, "speed": 85, "physio": 88, "line_play": 92, "team": team, "since": since,
               "seasons": 9, "age": 40, "wants_coaching": True,
               "history": [{"team": team, "from": since, "to": None}]})
    fo.record_sc_lines(sc, 2026, team, {"ol": {"pass_block": 3.5, "run_block": 3.2},
                                         "dl": {"run_stop": 2.0, "pass_rush_strength": 2.0,
                                                "pass_rush_technique": 2.0},
                                         "ol_n": 8, "dl_n": 7, "per_lineman": 7.0})
    return sc


def test_sc_becomes_a_normal_coach_card():
    sc = _proven(1, "A")
    assert sc_careers.roles_open_to(sc)[0] == "head_coach"
    card = sc_careers.sc_to_coach(sc, "pos_ol", 2027, 60)
    again = sc_careers.sc_to_coach(copy.deepcopy(sc), "pos_ol", 2027, 60)
    assert isinstance(card, CoachCard) and card.to_dict() == again.to_dict()
    assert card.role == "pos_ol" and card.full_name == fo.sc_name(sc)
    assert card.development >= 85 and card.seasons_coached == 0
    back = CoachCard.from_dict(card.to_dict())
    assert back.career_development["sc_career"]["seasons"] == 9
    oc = sc_careers.sc_to_coach(sc, "oc", 2027, 60)
    assert oc.role == "oc" and oc.tactical_profile.get("origin_role") == "pos_ol"


def test_general_managers_and_coaches_never_cross():
    gm = fo.new_gm("gm:1", 60, 2026)
    sc = fo.new_sc("sc:1", 60, 2026)
    assert fo.is_gm(gm) and not fo.is_gm(sc) and fo.is_sc(sc) and not fo.is_sc(gm)
    try:
        sc_careers.sc_to_coach(gm, "pos_ol", 2027)
        raise AssertionError("a general manager was turned into a coach")
    except ValueError:
        pass


def _dynasty(n=12):
    from engine.dynasty import create_dynasty
    names = [f"T{i:02d}" for i in range(n)]
    dyn = create_dynasty("SC careers", "Coach", names[0], starting_year=2026)
    dyn.add_conference("Test", names)
    rng = random.Random(11)
    cards = {}
    for i, t in enumerate(names):
        dyn.team_prestige[t] = 30 + 5 * i
        dyn._coaching_staffs[t] = generate_coaching_staff(t, dyn.team_prestige[t], 2026, rng=rng)
        dyn.team_histories[t].season_records[2026] = {"wins": 6, "losses": 6}
        cards[t] = _roster(t, seed=i)
    ne.ensure(dyn, cards, 2026)
    return dyn, names, cards


def test_markets_keep_the_two_careers_apart_and_sc_moves_up():
    dyn, names, cards = _dynasty()
    st = ne.state(dyn)
    low, high = names[1], names[-1]
    st["scs"][low] = _proven(2, low)
    # A wrong card slipped into each pool must never be hired.
    st["gm_pool"].append(_proven(3, None))
    st["sc_pool"].append(fo.new_gm("stray", 99, 2026))
    old = st["scs"].pop(high)
    hires = ne._fill_sc_vacancies(dyn, [high], 2027, move_up=True)
    assert st["scs"][high]["id"] == st["scs"][high]["id"] and fo.is_sc(st["scs"][high])
    assert st["scs"][high]["id"] != old["id"]
    assert any("hired away from " + low in h["how"] for h in hires)      # she moved up
    assert fo.is_sc(st["scs"][low]) and st["scs"][low]["id"] != st["scs"][high]["id"]
    assert st["scs"][high]["history"][-2]["left"] == f"moved up to {high}"
    del st["gms"][names[3]]
    ne._fill_vacancies(dyn, [names[3]], 2027, move_up=True)
    assert all(fo.is_gm(g) for g in st["gms"].values())
    assert all(fo.is_sc(s) for s in st["scs"].values())
    assert set(st["scs"]) == set(names) and set(st["gms"]) == set(names)


def test_sc_takes_a_coaching_seat_and_her_seat_is_refilled():
    from engine.coaching_portal import CoachingPortal
    dyn, names, cards = _dynasty()
    st = ne.state(dyn)
    home, target = names[4], names[6]
    sc = _proven(4, home)
    st["scs"][home] = sc
    newcomer = dyn._coaching_staffs[target]["oc"]
    for attr in ("instincts", "leadership", "composure", "rotations", "development", "recruiting"):
        setattr(newcomer, attr, 30)
    portal = CoachingPortal(year=2027)
    portal.hires.append({"coach_id": newcomer.coach_id, "to_team": target, "role": "oc",
                         "reason": "generated_fill"})
    main = random.Random(99)
    state_before = main.getstate()
    moves = sc_careers.run(dyn, portal, dyn._coaching_staffs, dyn.team_prestige, 2027, human=names[0])
    assert main.getstate() == state_before
    assert [(m["sc_id"], m["to_team"], m["role"]) for m in moves] == [(sc["id"], target, "oc")]
    card = dyn._coaching_staffs[target]["oc"]
    assert card.full_name == fo.sc_name(sc) and card.role == "oc" and card.team_name == target
    assert card.career_development["sc_career"]["programs"][-1]["left"] == f"became offensive coordinator at {target}"
    assert portal.hires[0]["reason"] == "sc_move" and portal.hires[0]["previous_role"] == "sc"
    assert fo.is_sc(st["scs"][home]) and st["scs"][home]["id"] != sc["id"]       # seat refilled
    assert sc["id"] not in {s["id"] for s in st["scs"].values()}
    kinds = [e["kind"] for e in st["events"]["2027"]]
    assert "sc_coach" in kinds and "sc_hired" in kinds
    # A new S&C coach hired this offseason is not booked for last season.
    ne._book_seasons(dyn, 2026)
    assert st["scs"][home].get("seasons", 0) == 0
    # The human's own S&C coach and seats are left alone.
    st["scs"][names[0]] = _proven(5, names[0])
    assert all(c["team"] != names[0] for c in sc_careers.candidates(dyn, 2028, names[0]))


def test_pages_show_her_line_work_and_her_moves(tmp_path, monkeypatch):
    monkeypatch.setenv("VIPERBALL_DB_PATH", str(tmp_path / "sc.db"))
    from urllib.parse import quote
    from fastapi.testclient import TestClient
    import api.main as api
    client = TestClient(api.app)
    sid = client.post("/sessions", json={}).json()["session_id"]
    base = f"/sessions/{sid}"
    client.post(base + "/dynasty", json={"coach_team": "Gonzaga", "dynasty_name": "SC smoke"}).raise_for_status()
    client.post(base + "/dynasty/start-season", json={"ai_seed": 20261130}).raise_for_status()
    sess = api.sessions[sid]
    season, dyn = sess["season"], sess["dynasty"]
    st = ne.state(dyn)
    sc = st["scs"]["Gonzaga"]
    fo.record_sc_lines(sc, 2026, "Gonzaga", {"ol": {"pass_block": 3.1, "run_block": 2.2},
                                              "dl": {"run_stop": 1.4}, "ol_n": 8, "dl_n": 7,
                                              "per_lineman": 5.0}, injuries=12, league_injuries=18.0)
    page = client.get(f"/stats/nil/{sid}/team/Gonzaga")
    assert page.status_code == 200
    assert "Lines: pass block up 3.1 and run stop up 1.4 a player last offseason" in page.text
    assert "Line play teaching" in page.text and "Her lines, year by year" in page.text
    team = client.get(f"/stats/college/{sid}/team/Gonzaga")
    assert team.status_code == 200 and "Lines: pass block up 3.1" in team.text
    other = next(t for t in sorted(season.teams) if t != "Gonzaga")
    ne._event(st, dyn.current_year, kind="sc_coach", team=other, old="Gonzaga", sc="Pat Example",
              id="SC-1", role="pos_ol", role_label="offensive line coach")
    ne._event(st, dyn.current_year, kind="sc_moved", team=other, old="Gonzaga", sc="Sam Example", id="SC-2")
    league = client.get(f"/stats/nil/{sid}/")
    assert league.status_code == 200
    assert f"Pat Example, strength and conditioning coach at Gonzaga, became offensive line coach at {other}." in league.text.replace("&#39;", "'")
    assert "Sam Example moved up from Gonzaga to be strength and conditioning coach at" in league.text
    # A coach who used to be an S&C coach shows that career on her page.
    card = sc_careers.sc_to_coach(_proven(6, "Gonzaga"), "oc", dyn.current_year, 60)
    card.team_name = other
    season.coaching_staffs[other]["oc"] = card
    coach = client.get(f"/stats/college/{sid}/coach/{quote(other)}/oc")
    assert coach.status_code == 200
    assert "Before coaching: strength and conditioning" in coach.text
    assert "Former strength and conditioning coach" in coach.text
