"""The coach page as a career profile: the bio strip, one row per season
grouped by school with subtotals, expected against actual wins, unit ranks
for assistant seasons, and the career moves feed."""
import os
from urllib.parse import quote


def _seed(card, rows, moves):
    cd = card.career_development
    cd["seasons"] = rows
    cd["moves"] = moves


def test_coach_page_shows_the_career_profile(tmp_path, monkeypatch):
    monkeypatch.setenv("VIPERBALL_DB_PATH", str(tmp_path / "career.db"))
    from fastapi.testclient import TestClient
    import api.main as api
    client = TestClient(api.app)
    sid = client.post("/sessions", json={}).json()["session_id"]
    base = f"/sessions/{sid}"
    client.post(base + "/dynasty", json={"coach_team": "Gonzaga", "dynasty_name": "Career page"}).raise_for_status()
    client.post(base + "/dynasty/start-season", json={"ai_seed": 20261201}).raise_for_status()
    season = api.sessions[sid]["season"]
    staff = season.coaching_staffs["Gonzaga"]
    hc, oc = staff["head_coach"], staff["oc"]
    _seed(hc, [
        {"year": 2023, "team": "Little State", "conference": "Small", "role": "dc", "wins": 6, "losses": 6,
         "unit_rank": 14, "unit": "points allowed", "postseason": "", "rank": None, "expected_wins": 5.0,
         "flags": []},
        {"year": 2024, "team": "Little State", "conference": "Small", "role": "head_coach", "wins": 10,
         "losses": 2, "conf_wins": 7, "conf_losses": 1, "postseason": "Won Sun Bowl", "rank": 18,
         "expected_wins": 4.2, "flags": ["conference_champion", "bowl_win"]},
        {"year": 2025, "team": "Little State", "conference": "Small", "role": "head_coach", "wins": 11,
         "losses": 1, "conf_wins": 8, "conf_losses": 0, "postseason": "Lost in playoff", "rank": 9,
         "expected_wins": 4.5, "flags": ["playoff", "conference_champion"]},
    ], [
        {"year": 2024, "kind": "promotion", "team": "Little State", "role": "dc",
         "to_team": "Little State", "to_role": "head_coach", "salary": 900000},
        {"year": 2026, "kind": "poached", "team": "Little State", "role": "head_coach",
         "to_team": "Gonzaga", "to_role": "head_coach", "salary": 9000000, "track": "stair_step"},
    ])
    page = client.get(f"/stats/college/{sid}/coach/{quote('Gonzaga')}/head_coach")
    assert page.status_code == 200
    t = page.text
    for value in ("Career by season", "Career moves", "Expected W", "Little State, 3 seasons",
                  "Hired away by Gonzaga as head coach for ₳9,000,000 a year", "Promoted inside",
                  "Conference champion", "14th in points allowed", "Won Sun Bowl", "21 and 3",
                  "Head coach record", "School and role", "Contract", "Season in progress"):
        assert value in t, value
    # An old card with no season rows still renders.
    oc.career_development.pop("seasons", None)
    oc.career_development.pop("moves", None)
    assert client.get(f"/stats/college/{sid}/coach/{quote('Gonzaga')}/oc").status_code == 200
    # The NIL page lists the poach with its track.
    from engine import coach_money as cm
    dyn = api.sessions[sid]["dynasty"]
    cm._log(dyn, 2027, kind="poached", team="Gonzaga", from_team="Little State", coach=hc.full_name,
            coach_id=hc.coach_id, role="head_coach", from_role="head_coach", salary=8000000,
            booster=1000000, years=5, track="stair_step", from_tier=1, to_tier=3)
    nil = client.get(f"/stats/nil/{sid}/")
    assert nil.status_code == 200
    import html
    assert (f"{html.escape(hc.full_name)} left Little State for Gonzaga as head coach, \u20b39,000,000 a year "
            "(stair step climb, proving ground to destination)") in nil.text
    if os.environ.get("VB_DUMP_COACH_PAGE"):
        open(os.environ["VB_DUMP_COACH_PAGE"], "w").write(t)
