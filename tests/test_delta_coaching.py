"""Delta play and the coaching staff.

The head coach picks each unit's scheme, leaning on her special teams
coordinator as much as she delegates. The coordinator's Power play and
Penalty kill ratings decide how well each unit runs its scheme. Teams carry
hockey style PP% and PK%.
"""

import random
from pathlib import Path
from shutil import copyfile

import pytest
from fastapi.testclient import TestClient

from engine import db, delta_schemes as ds
from engine.coaching import CoachCard, generate_coaching_staff


def staffs(n=60):
    return [generate_coaching_staff(team_name=f"T{i}", prestige=60, year=2026, rng=random.Random(i))
            for i in range(n)]


def test_every_coach_has_delta_ratings_and_old_saves_get_the_same_ones():
    for staff in staffs(20):
        for coach in staff.values():
            assert 25 <= coach.power_play <= 95 and 25 <= coach.penalty_kill <= 95
            data = coach.to_dict()
            assert CoachCard.from_dict(data).power_play == coach.power_play
            # A coach saved before the ratings existed gets the same values.
            old = {k: v for k, v in data.items() if k not in ("power_play", "penalty_kill")}
            again = CoachCard.from_dict(old)
            assert (again.power_play, again.penalty_kill) == (coach.power_play, coach.penalty_kill)


def test_coordinator_overall_and_pay_weigh_delta_ratings():
    stc = staffs(1)[0]["stc"]
    stc.power_play = stc.penalty_kill = 95
    high = (stc.overall, stc.visible_score)
    stc.power_play = stc.penalty_kill = 25
    assert stc.overall < high[0] and stc.visible_score < high[1]


def test_head_coach_picks_and_delegation_hands_picks_to_the_coordinator():
    staff = staffs(1)[0]
    hc, stc = staff["head_coach"], staff["stc"]
    hc.tactical_profile["head_coach"]["delegation"] = 1.0
    book = ds.choose_book(staff)
    assert all(book[f] == ds.preferred(stc, f) and book["chosen_by"][f] == "stc" for f in ds.FAMILIES)
    hc.tactical_profile["head_coach"]["delegation"] = 0.0
    book = ds.choose_book(staff)
    assert all(book[f] == ds.preferred(hc, f) and book["chosen_by"][f] == "head_coach" for f in ds.FAMILIES)
    assert book == ds.choose_book(staff)  # stable for the same pair


def test_every_scheme_reaches_some_staff():
    seen = {ds.choose_book(s)[f] for s in staffs(200) for f in ds.FAMILIES}
    assert seen == set(ds.REGISTRY)


def test_program_choice_stays_through_a_new_coordinator_and_known_schemes_carry_over():
    a, b = staffs(2)
    record = {}
    ds.sync_book(record, a)
    ds.apply_program_choices(record, {"delta_pkd": "pkd_funnel"})
    book = record["delta_schemes"]
    assert book["pkd"] == "pkd_funnel" and book["chosen_by"]["pkd"] == "program"
    book["proficiency"]["pkd"] = 80.0
    new_staff = dict(a, stc=b["stc"])
    ds.sync_book(record, new_staff)
    book = record["delta_schemes"]
    assert book["coach_id"] == b["stc"].coach_id
    assert book["pkd"] == "pkd_funnel" and book["locked"]["pkd"]
    assert book["proficiency"]["pkd"] == 80.0
    assert book["ratings"] == {"power_play": b["stc"].power_play, "penalty_kill": b["stc"].penalty_kill}


def test_a_stronger_coordinator_starts_her_schemes_better_known():
    stc = staffs(1)[0]["stc"]
    stc.penalty_kill = 95
    high = ds.start_proficiency(stc, ds.PKD, own=False)
    stc.penalty_kill = 25
    assert ds.start_proficiency(stc, ds.PKD, own=False) < high
    assert ds.start_proficiency(stc, ds.PKD, own=True) == ds.start_proficiency(stc, ds.PKD, own=False) + 10


def test_pp_and_pk_percent_count_the_hockey_way():
    from stats_site.router import _add_pp_pk, _pp_pk_rates
    t = {}
    _add_pp_pk(t, {"dye": {"power_play": {"count": 4, "scores": 3}}},
               {"dye": {"power_play": {"count": 5, "scores": 1}}})
    _pp_pk_rates(t)
    assert t["pp_pct"] == 75.0 and t["pk_pct"] == 80.0
    empty = {}
    _add_pp_pk(empty, {}, {})
    _pp_pk_rates(empty)
    assert empty["pp_pct"] is None and empty["pk_pct"] is None


def test_setup_pick_reaches_the_games_and_the_pages(tmp_path, monkeypatch):
    from api import main
    from engine import team_installation
    from tests.test_team_installation import STATS
    monkeypatch.setattr(main, "sessions", {})
    monkeypatch.setattr(db, "_db_path", tmp_path / "delta.db")
    db.init_db()
    team_dir = tmp_path / "teams"
    team_dir.mkdir()
    for team in ("alabama", "duke", "gonzaga", "lafayette"):
        copyfile(Path("data/teams") / f"{team}.json", team_dir / f"{team}.json")
    monkeypatch.setattr(main, "TEAMS_DIR", str(team_dir))
    monkeypatch.setattr(team_installation, "league_roster_profiles",
                        lambda teams: {name: STATS.copy() for name in teams})
    client = TestClient(main.app)

    new = client.get("/stats/college/new").text
    assert 'name="h0_delta_pkd"' in new and "Kick Acceptance" in new
    books = client.get("/stats/playbooks").text
    assert "Special teams schemes" in books and books.count("<dt>") == len(ds.SCHEMES)

    sid = client.post("/sessions").json()["session_id"]
    teams = sorted(main.load_teams_from_directory(str(team_dir)))
    mine = teams[0]
    setup = client.post(f"/sessions/{sid}/season", json={
        "games_per_team": 2, "human_teams": [mine], "conferences": {"Test": teams}, "ai_seed": 3,
        "human_configs": {mine: {"offense_style": "balanced", "defense_style": "swarm",
                                 "st_scheme": "aces", "delta_pkd": "pkd_funnel"}},
    })
    assert setup.status_code == 200, setup.text
    assert client.post(f"/sessions/{sid}/season/portal/skip").status_code == 200
    week = client.post(f"/sessions/{sid}/season/simulate-week", json={})
    assert week.status_code == 200, week.text
    season = main.sessions[sid]["season"]
    book = season.team_installations[mine]["delta_schemes"]
    assert book["pkd"] == "pkd_funnel" and book["chosen_by"]["pkd"] == "program"

    page = client.get(f"/stats/college/{sid}/team/{mine}?view=staff").text
    assert "Delta units" in page and "Funnel" in page and "program&#39;s pick" in page
    assert "Power play " in page and "Penalty kill " in page
    stats = client.get(f"/stats/college/{sid}/team-stats?cat=delta").text
    assert "PP%" in stats and "PK%" in stats and "PK OFF%" in stats
