"""The flat season data tables load as CSV and JSON, with CORS for notebooks."""
import csv
import io


def test_data_tables(tmp_path, monkeypatch):
    monkeypatch.setenv("VIPERBALL_DB_PATH", str(tmp_path / "data.db"))
    from fastapi.testclient import TestClient
    import api.main as api
    from stats_site.data_export import TABLES
    client = TestClient(api.app)
    sid = client.post("/sessions", json={}).json()["session_id"]
    client.post(f"/sessions/{sid}/season", json={}).raise_for_status()
    client.post(f"/sessions/{sid}/season/simulate-week", json={}).raise_for_status()
    base = f"/stats/data/college/{sid}"

    index = client.get(base + "/")
    assert index.status_code == 200
    assert index.headers["access-control-allow-origin"] == "*"
    assert [t["name"] for t in index.json()["tables"]] == list(TABLES)
    assert index.json()["tables"][0]["csv"].endswith(f"{base}/games.csv")

    for name in TABLES:
        js = client.get(f"{base}/{name}.json")
        assert js.status_code == 200, name
        rows = js.json()
        # Expected points, decision value and Delta need a fitted model,
        # which one week of games cannot give; they may be empty this early.
        # No contest has been entered in this test, so no fantasy results.
        if name in ("analytics_expected", "analytics_decisions", "analytics_delta", "fantasy_results"):
            if not rows:
                continue
        assert rows, name
        assert all(not isinstance(v, (dict, list)) for v in rows[0].values()), name
        cs = client.get(f"{base}/{name}.csv")
        assert cs.status_code == 200 and cs.headers["access-control-allow-origin"] == "*"
        parsed = list(csv.DictReader(io.StringIO(cs.text)))
        assert len(parsed) == len(rows), name

    standings = client.get(base + "/standings.json").json()
    played = [r for r in standings if r["wins"] + r["losses"] > 0]
    assert played and all(r["net_rating"] is not None and r["tempo"] for r in played)

    games = client.get(base + "/games.json").json()
    team = games[0]["home"]
    tg = client.get(base + "/team_games.json", params={"team": team}).json()
    assert len(tg) == 1 and tg[0]["team"] == team and "total_yards" in tg[0]
    plays = client.get(base + "/plays.json", params={"team": team}).json()
    assert plays and all(p["offense"] == team for p in plays)
    assert client.get(base + "/nope.csv").status_code == 404
    assert client.get(base + "/games.xml").status_code == 404

    page = client.get("/stats/export")
    assert f"{base}/plays.csv" in page.text


def test_data_before_the_first_game_and_head_requests(tmp_path, monkeypatch):
    """Before any game: the index says so, players lists the rosters, and
    every data address answers HEAD as well as GET (fetchers check first)."""
    monkeypatch.setenv("VIPERBALL_DB_PATH", str(tmp_path / "data.db"))
    from fastapi.testclient import TestClient
    import api.main as api
    client = TestClient(api.app)
    sid = client.post("/sessions", json={}).json()["session_id"]
    client.post(f"/sessions/{sid}/season", json={}).raise_for_status()
    base = f"/stats/data/college/{sid}"
    index = client.get(base + "/").json()
    assert index["completed_games"] == 0 and "No games have been played yet" in index["note"]
    players = client.get(base + "/players.json").json()
    assert players and {"name", "team", "position"} <= set(players[0])
    assert client.get(base + "/games.json").json() == []
    for path in ("/", "/standings.csv", "/players.json", "/digest.md"):
        assert client.head(base + path).status_code == 200, path
    assert client.head("/stats/export/sessions.json").status_code == 200
