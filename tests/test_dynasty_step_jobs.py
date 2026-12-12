"""Advance to offseason and Finalize offseason run as background jobs.

On a full league each step takes minutes (the high school title games run on
the full engine), so a phone dropped the request and retried it as a GET,
which showed "405 Method Not Allowed"."""
import time

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    import main
    return TestClient(main.fastapi_app)


def test_get_on_the_action_url_goes_back(client):
    r = client.get("/stats/do", headers={"referer": "http://x/stats/dynasty/abc/?view=command"},
                   follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/stats/dynasty/abc/?view=command"
    r = client.get("/stats/do", headers={"referer": "https://evil.example/x"}, follow_redirects=False)
    assert r.headers["location"] == "/stats/"
    r = client.get("/stats/dynasty/abc/step", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/stats/dynasty/abc/"


@pytest.mark.parametrize("what,fn", [("advance", "dynasty_advance"), ("finalize", "offseason_complete")])
def test_step_runs_in_the_background(client, monkeypatch, what, fn):
    import api.main as A
    from api import sim_jobs
    sid = TestClient(A.app).post("/sessions", json={}).json()["session_id"]
    calls = []

    def slow(session_id):
        time.sleep(0.5)
        calls.append(session_id)
    monkeypatch.setattr(A, fn, slow)
    monkeypatch.setattr(sim_jobs, "_save", lambda *a: True)
    t = time.time()
    r = client.post(f"/stats/dynasty/{sid}/step", data={"what": what}, follow_redirects=False)
    assert r.status_code == 303 and time.time() - t < 0.5   # the page comes straight back
    page = client.get(f"/stats/dynasty/{sid}/")
    assert "You can leave this page" in page.text
    while sim_jobs.running(sid):
        time.sleep(0.05)
    assert calls == [sid]
    job = client.get(f"/stats/college/{sid}/job.json").json()
    assert not job["running"] and job["next"].startswith(f"/stats/dynasty/{sid}/")
    sim_jobs.clear(sid)


def test_unknown_step_is_refused(client):
    assert client.post("/stats/dynasty/abc/step", data={"what": "nope"}).status_code == 400


def test_portal_round_runs_as_a_job_and_lands_on_results(client, monkeypatch):
    import api.main as A
    from api import sim_jobs
    from types import SimpleNamespace
    sid = TestClient(A.app).post("/sessions", json={}).json()["session_id"]
    sess = A.sessions[sid]
    entry = SimpleNamespace(player_name="Wait Here", position="Halfback", overall=81, decide_round=3, offers=["Us"],
                            committed_to=None, withdrawn=False)
    portal = SimpleNamespace(get_available=lambda: [entry], transfers_remaining=lambda t: 4)
    sess["dynasty"] = SimpleNamespace(coach=SimpleNamespace(team_name="Us"))
    sess["offseason"] = {"phase": "portal", "portal_round": 2, "portal": portal, "portal_log": [
        {"round": 1, "signed": 3, "yours": [], "lost": [], "staff_offers": [], "best": []}]}

    def round_(session):
        time.sleep(0.3)
        session["offseason"]["portal_log"].append(
            {"round": 2, "signed": 5, "yours": [{"player": "New Star", "from": "Old U", "to": "Us", "overall": 88, "position": "Slotback"}],
             "lost": [{"player": "Gone Girl", "to": "Rival"}], "staff_offers": ["New Star"], "best": []})
        session["offseason"]["portal_round"] = 3
    monkeypatch.setattr(A, "_portal_round", round_)
    monkeypatch.setattr(sim_jobs, "_save", lambda *a: True)
    r = client.post(f"/stats/dynasty/{sid}/step", data={"what": "portal_round"}, follow_redirects=False)
    assert r.status_code == 303
    page = client.get(f"/stats/dynasty/{sid}/").text
    assert "Playing round 2 of the portal" in page and "Other programs make offers" in page and "Time so far" in page
    while sim_jobs.running(sid):
        time.sleep(0.05)
    nxt = client.get(f"/stats/college/{sid}/job.json").json()["next"]
    assert nxt == f"/stats/dynasty/{sid}/portal-results?from=1"
    res = client.get(nxt).text
    assert "Round 2 results" in res and "New Star" in res and "Gone Girl" in res
    assert "Wait Here" in res and "Play round 3" in res and 'id="wo"' in res
    sim_jobs.clear(sid)
