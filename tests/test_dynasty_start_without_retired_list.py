"""A dynasty starts its season even when it has never retired a program.

The live server failed with "'Dynasty' object has no attribute
'retired_programs'" because the computer playbook step read the list
directly, and only a dynasty that had retired a program (or an older save)
had one. The list is now a field on Dynasty, and the step reads it safely.
"""

import html
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("VIPERBALL_DB_PATH", os.path.join(tempfile.mkdtemp(), "retired.db"))


def test_start_season_with_no_retired_list():
    from fastapi.testclient import TestClient
    import api.main as api
    import main
    c = TestClient(main.fastapi_app)
    page = c.get("/stats/dynasty/new").text
    fields = {html.unescape(k): html.unescape(v) for k, v in re.findall(r'name=\"(conf__[^\"]+)\" value=\"([^\"]+)\"', page)}
    r = c.post("/stats/dynasty/new", data={**fields, "coach_team": "Florida A&M", "coach_name": "Ron",
                                           "bowls": "1", "starting_year": "1989"}, follow_redirects=False)
    sid = r.headers["location"].split("/")[3]
    dyn = api.sessions[sid]["dynasty"]
    assert dyn.retired_programs == []
    # An older save made before the field existed.
    del dyn.__dict__["retired_programs"]
    r = c.post(f"/sessions/{sid}/dynasty/start-season", json={"computer_playbooks": True})
    assert r.status_code == 200, r.text
