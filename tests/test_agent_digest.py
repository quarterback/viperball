"""The season digest for agents and the Export page that offers it."""


def test_digest_and_export_page(tmp_path, monkeypatch):
    monkeypatch.setenv("VIPERBALL_DB_PATH", str(tmp_path / "data.db"))
    from fastapi.testclient import TestClient
    import api.main as api
    client = TestClient(api.app)
    sid = client.post("/sessions", json={}).json()["session_id"]
    client.post(f"/sessions/{sid}/season", json={}).raise_for_status()
    for _ in range(2):
        client.post(f"/sessions/{sid}/season/simulate-week", json={}).raise_for_status()
    base = f"/stats/data/college/{sid}"

    d = client.get(base + "/digest.md")
    assert d.status_code == 200
    assert d.headers["content-type"].startswith("text/markdown")
    assert d.headers["access-control-allow-origin"] == "*"
    text = d.text
    for heading in ("# Viperball season digest", "## League", "## Analytics",
                    "## Coaching and game management", "## Outliers", "## Go deeper"):
        assert heading in text, heading
    assert "analytics_dtw.csv" in text and "plays.csv" in text
    assert "net rating" in text
    assert len(text.encode()) < 80_000

    week = client.get(base + "/digest.md", params={"week": 1}).text
    assert "Scope: week 1" in week
    games = client.get(base + "/games.json").json()
    team = games[0]["home"]
    one = client.get(base + "/digest.md", params={"team": team}).text
    assert f"Scope: {team}" in one

    assert client.get(base + "/").json()["digest"].endswith("/digest.md")
    for view in ("teams", "scoring", "dtw"):
        r = client.get(f"{base}/analytics_{view}.csv")
        assert r.status_code == 200 and r.text.strip(), view

    # Visible, not buried: the season home, the season Export page and the
    # site Export page all link to the digest.
    home = client.get(f"/stats/college/{sid}/").text
    assert f"{base}/digest.md" in home and "Share this season with an agent" in home
    page = client.get(f"/stats/college/{sid}/data").text
    assert "Share with an agent" in page and "digest.md" in page and "analytics_expected" in page
    assert f"{base}/digest.md" in client.get("/stats/export").text
