"""Faces built in code: same id, same face; team colors on the shirt;
teammates look different; the route serves a cached PNG."""
import io

from PIL import Image

from stats_site import face_gen as fg

RED = ["#9d1c2b", "#f3e9d2"]
BLUE = ["#1d3a8a", "#f2c230"]


def _img(png):
    return Image.open(io.BytesIO(png)).convert("RGBA")


def _colors(png):
    return {p[:3] for p in _img(png).getdata() if p[3]}


def test_same_id_same_face():
    a = fg.draw_player("CVL-1", RED).png()
    b = fg.draw_player("CVL-1", RED).png()
    assert a == b
    assert fg.draw_coach("coach_x", RED, "female", 50).png() == fg.draw_coach("coach_x", RED, "female", 50).png()
    assert fg.draw_referee("ref_x", "m", 40).png() == fg.draw_referee("ref_x", "m", 40).png()


def test_faces_are_32_square_with_transparent_corners():
    im = _img(fg.draw_player("CVL-2", RED).png())
    assert im.size == (32, 32)
    assert im.getpixel((0, 0))[3] == 0


def test_team_colors_on_the_jersey_and_only_colors_change_on_transfer():
    red = fg.draw_player("CVL-3", RED)
    blue = fg.draw_player("CVL-3", BLUE)
    assert fg._hex(RED[0]) in _colors(red.png())
    assert fg._hex(BLUE[0]) in _colors(blue.png())
    assert fg._hex(BLUE[0]) not in _colors(red.png())
    # Above the shoulders nothing changes when she changes teams, unless a
    # headband takes a team color.
    t = fg.player_traits("CVL-3")
    if t["band"] in ("none", "white"):
        assert [r[:] for r in red.px[:24]] == [r[:] for r in blue.px[:24]]


def test_referee_wears_stripes():
    cols = _colors(fg.draw_referee("ref_y").png())
    assert (240, 240, 240) in cols and (25, 25, 25) in cols


def test_distinct_within_a_roster():
    ids = [f"CVL-OPEN-2026-{i:04d}" for i in range(45)]
    salts = fg.roster_salts(ids)
    sigs = {fg._signature(fg.player_traits(i, salts[i])) for i in ids}
    assert len(sigs) == len(ids)
    pngs = {fg.draw_player(i, RED, salts[i]).png() for i in ids}
    assert len(pngs) == len(ids)
    # The order players are listed in does not matter.
    assert fg.roster_salts(list(reversed(ids))) == salts


def test_many_combinations():
    counts = fg.combination_counts()
    assert counts["player"] >= 10_000
    assert counts["coach"] >= 10_000
    assert counts["referee"] >= 10_000


def test_coach_hair_grays_with_age():
    young = sum(fg.coach_traits(f"c{i}", "male", 30)["gray"] for i in range(60))
    old = sum(fg.coach_traits(f"c{i}", "male", 68)["gray"] for i in range(60))
    assert old > young


def test_every_team_file_has_colors():
    import glob
    import json
    from stats_site.router import _COLOR_HEX
    for path in glob.glob("data/teams/*.json") + glob.glob("data/*_teams/**/*.json", recursive=True):
        with open(path) as f:
            ti = json.load(f).get("team_info") or {}
        if not ti:
            continue
        for name in ti.get("colors") or []:
            assert name.lower() in _COLOR_HEX, (path, name)
        assert fg.team_hex(ti["school_name"], _COLOR_HEX), path
    # Unknown teams still get a fixed pair of colors.
    assert fg.team_hex("Nowhere High", _COLOR_HEX) == fg.team_hex("Nowhere High", _COLOR_HEX)
    assert len(fg.team_hex("USA", _COLOR_HEX)) == 2


def test_helpers_and_route_return_png():
    from fastapi.testclient import TestClient
    from api.main import app
    from stats_site.router import _face_url_for, _coach_face_url_for, _ref_face_url_for
    c = TestClient(app)
    for url in (_face_url_for("CVL-9", "Air Force"),
                _coach_face_url_for("coach_y", "male", "Alabama", 61),
                _ref_face_url_for("ref_z", "Mary", 12)):
        assert url.startswith("/stats/face/")
        r = c.get(url)
        assert r.status_code == 200
        assert r.headers["content-type"] == "image/png"
        assert "immutable" in r.headers["cache-control"]
        assert _img(r.content).size == (32, 32)
    assert c.get("/stats/face/x/abc.png").status_code == 404


def test_faces_page_shows_generated_faces_only():
    from fastapi.testclient import TestClient
    from api.main import app
    r = TestClient(app).get("/stats/faces")
    assert r.status_code == 200
    assert "/stats/face/p/" in r.text and "/stats/face/c/" in r.text and "/stats/face/r/" in r.text
    assert "static/faces/" not in r.text and "PIXELLAB" not in r.text



def test_server_installs_pillow():
    """Faces are drawn with Pillow; the server image installs requirements.txt only."""
    from pathlib import Path
    req = (Path(__file__).resolve().parents[1] / "requirements.txt").read_text().lower()
    assert "pillow" in req
    proj = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text().lower()
    assert "pillow" in proj
