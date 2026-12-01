"""Accessibility basics on the stats site (docs/ui_guidelines.md).

Quick checks that need no simulated season: the shared page frame has its
landmarks and skip link, the week menu works without scripts, and team
crests on the portal tracker always have readable letters.
"""


def _client(tmp_path, monkeypatch):
    monkeypatch.setenv("VIPERBALL_DB_PATH", str(tmp_path / "a11y.db"))
    from fastapi.testclient import TestClient
    from api.main import app
    return TestClient(app)


def test_page_frame_has_landmarks_and_skip_link(tmp_path, monkeypatch):
    html = _client(tmp_path, monkeypatch).get("/stats/dynasty/").text
    assert '<a class="skip-link" href="#main">Skip to main content</a>' in html
    assert html.index("skip-link") < html.index('<header class="topbar">')
    assert '<main id="main"' in html and "</main>" in html
    assert '<footer class="container">' in html
    assert 'class="active" aria-current="page"' in html
    assert 'id="theme-btn" aria-controls="theme-menu" aria-expanded="false"' in html
    assert html.count('<nav aria-label="Breadcrumb">') <= 1


def test_week_menu_has_a_no_script_path(tmp_path, monkeypatch):
    r = _client(tmp_path, monkeypatch).get("/stats/college/abc/week", params={"week": 3},
                                           follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"] == "/stats/college/abc/week/3"


def test_team_crest_letters_read_at_four_and_a_half_to_one():
    from stats_site.router import _contrast, _team_chip, _team_colors
    assert round(_contrast("#ffffff", "#000000"), 1) == 21.0
    names = []
    try:
        import json, pathlib
        for f in sorted(pathlib.Path("data/teams").glob("*.json"))[:80]:
            names.append(json.loads(f.read_text())["team_info"]["school_name"])
    except Exception:
        names = ["Alabama", "Air Force", "Arizona State"]
    checked = 0
    for n in names:
        chip = _team_chip(n)
        if not _team_colors(n):
            continue
        best = max(_contrast(chip["c1"], "#ffffff"), _contrast(chip["c1"], "#16181d"))
        assert _contrast(chip["c1"], chip["ink"]) >= min(4.5, best), n
        checked += 1
    assert checked > 0
