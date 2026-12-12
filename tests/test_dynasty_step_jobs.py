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
