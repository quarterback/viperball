"""The nations editor: where each recruiting class comes from.

A mix gives every nation a percent of the whole class, with the United
States row as the domestic share. The editor from the main menu saves the
mix the next new dynasty starts with; the commissioner editor changes a
running dynasty's future classes. Overseas cohorts are drawn country by
country from the mix.
"""

import html
import os
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("VIPERBALL_DB_PATH", os.path.join(tempfile.mkdtemp(), "nations.db"))

from engine import nationality_mix as nm
from engine.international_recruiting import overseas_rows, validate_prospect
from scripts.feeder_markets import COUNTRY_BY_CODE, COUNTRY_WEIGHTS, FEEDER_MARKETS

ROOT = Path(__file__).resolve().parent.parent
# Regions added with the editor, each with its own name pools.
NEW_REGIONS = {"melanesian", "cook_islands_niue", "kenyan", "ugandan", "ghanaian",
               "nigerian", "maltese", "hong_kong"}


def test_default_mix_is_sixty_forty_and_covers_every_country():
    mix = nm.default_mix()
    assert abs(sum(mix.values()) - 100) < 0.05
    assert abs(nm.overseas_share(mix) - 0.40) < 1e-6
    assert len(mix) - 1 == len(COUNTRY_WEIGHTS) == sum(len(v) for v in FEEDER_MARKETS.values())
    keys = {n["key"] for n in nm.nations()}
    assert keys == set(mix)


def test_every_nation_has_a_flag_and_name_pools():
    import json
    pools = {name: json.loads((ROOT / "data/name_pools" / name).read_text())
             for name in ("first_names.json", "male_first_names.json", "surnames.json")}
    from scripts.generate_names import REGION_TO_ORIGIN
    for n in nm.nations():
        assert (ROOT / "stats_site/static/flags" / f"{n['flag']}.svg").exists(), n
        if n["region"] in NEW_REGIONS:
            origin = REGION_TO_ORIGIN[n["region"]][0]
            for name, pool in pools.items():
                assert origin in pool, (n["region"], name)
    assert (ROOT / "stats_site/static/flags/LICENSE.md").exists()


def test_clean_scales_to_100_and_keeps_a_domestic_floor():
    out = nm.clean({"domestic": 30, "australian:AUS": 30})
    assert out == {"domestic": 50.0, "australian:AUS": 50.0}
    with pytest.raises(ValueError, match="at least 25"):
        nm.clean({"domestic": 10, "australian:AUS": 90})
    with pytest.raises(ValueError, match="Unknown nation"):
        nm.clean({"domestic": 60, "atlantis:ATL": 40})
    with pytest.raises(ValueError):
        nm.clean({"domestic": 60, "australian:AUS": -1})
    assert nm.is_default(nm.default_mix())
    assert not nm.is_default({"domestic": 50, "melanesian:PNG": 50})


def test_overseas_cohort_follows_the_mix_country_by_country():
    mix = nm.clean({"domestic": 50, "melanesian:PNG": 30, "kenyan:KEN": 15, "maltese:MLT": 5})
    rows, new = overseas_rows(2026, "9th", 200, None, 0.40, mix)
    assert len(rows) == len(new) == 200  # 50 percent overseas beside 200 domestic
    by_country = Counter(p.recruit.hometown.rsplit(",", 1)[-1].strip() for p in rows)
    assert by_country == {"PNG": 120, "KEN": 60, "MLT": 20}
    for p in rows:
        validate_prospect(p, 2026, "9th")
        code = p.recruit.hometown.rsplit(",", 1)[-1].strip()
        assert COUNTRY_BY_CODE[code][0] in ("Papua New Guinea", "Kenya", "Malta")
        assert p.recruit.high_school.endswith("youth football")
    # The same class drawn twice is the same class.
    again, _ = overseas_rows(2026, "9th", 200, None, 0.40, mix)
    assert [p.recruit.recruit_id + p.recruit.hometown for p in again] == \
           [p.recruit.recruit_id + p.recruit.hometown for p in rows]


def test_share_still_wins_when_no_mix_is_given():
    rows, _ = overseas_rows(2026, "10th", 150, None, 0.0)
    assert rows == []
    rows, _ = overseas_rows(2026, "10th", 150, None, 0.40)
    assert len(rows) == 100


def test_per_class_matches_the_draw():
    mix = nm.default_mix()
    counts = nm.per_class(mix, 300)
    rows, _ = overseas_rows(2026, "11th", 300, None, 0.40, mix)
    drawn = Counter(nm.key_for(p.recruit.region, p.recruit.hometown.rsplit(",", 1)[-1].strip()) for p in rows)
    assert {k: v for k, v in counts.items() if k != nm.DOMESTIC and v} == dict(drawn)


def _fields(page):
    return {html.unescape(k): html.unescape(v) for k, v in re.findall(r'name="(conf__[^"]+)" value="([^"]+)"', page)}


def _form(view, **pct):
    data = {}
    for n in view["nations"]:
        value = pct.get(n["key"], n["percent"] if not pct else 0)
        data["pct__" + n["key"]] = str(value)
        if value:
            data["on__" + n["key"]] = "1"
    return data


def test_menu_editor_sets_the_next_dynasty_and_the_hub_editor_changes_it(monkeypatch):
    from fastapi.testclient import TestClient
    import api.main as api
    import engine.college_feeder as feeder
    import main
    monkeypatch.setattr(feeder, "build_college_feeder_in_background", lambda *a, **kw: None)
    c = TestClient(main.fastapi_app)
    try:
        assert "/stats/editor/" in c.get("/stats/").text
        page = c.get("/stats/editor/").text
        assert "flags/ca-qc.svg" in page and "flags/pg.svg" in page
        view = c.get("/editor/nationality-mix").json()
        r = c.post("/stats/editor/nationalities", follow_redirects=False,
                   data=_form(view, **{"domestic": 60, "melanesian:PNG": 25, "hong_kong:HKG": 15}))
        assert r.status_code == 303 and "ok=" in r.headers["location"]
        assert "using your nations" in c.get("/stats/dynasty/new").text

        page = c.get("/stats/dynasty/new").text
        r = c.post("/stats/dynasty/new", data={**_fields(page), "coach_team": "Florida A&M", "coach_name": "Ron",
                                                "bowls": "1", "starting_year": "1989"}, follow_redirects=False)
        sid = r.headers["location"].split("/")[3]
        dyn = api.sessions[sid]["dynasty"]
        assert dyn.nationality_mix == {"domestic": 60.0, "melanesian:PNG": 25.0, "hong_kong:HKG": 15.0}

        hub = c.get(f"/stats/dynasty/{sid}/?view=editor").text
        assert "Commissioner editor" in hub and 'name="pct__melanesian:PNG"' in hub
        view = c.get(f"/sessions/{sid}/dynasty/nationality-mix").json()
        assert view["takes_effect_year"] == dyn.current_year + 1
        r = c.post(f"/stats/dynasty/{sid}/nationalities", follow_redirects=False,
                   data=_form(view, **{"domestic": 70, "kenyan:KEN": 30}))
        assert r.status_code == 303 and "ok=" in r.headers["location"], r.headers["location"]
        assert dyn.nationality_mix == {"domestic": 70.0, "kenyan:KEN": 30.0}
        bad = c.post(f"/stats/dynasty/{sid}/nationalities", follow_redirects=False,
                     data=_form(view, **{"domestic": 10, "kenyan:KEN": 90}))
        assert "err=" in bad.headers["location"]
        assert dyn.nationality_mix == {"domestic": 70.0, "kenyan:KEN": 30.0}

        # The mix is saved with the dynasty.
        from engine.db import load_dynasty, save_dynasty
        save_dynasty(dyn, save_key="nations-roundtrip")
        assert load_dynasty("nations-roundtrip").nationality_mix == dyn.nationality_mix
    finally:
        c.post("/editor/nationality-mix", json={"reset": True})
