"""An unexpected error in an API call names itself.

The page that made the call shows "Something went wrong on the server
(KeyError: ...)" instead of a bare "Error 500", and /api/health keeps the
last few errors with where they happened, so they can be read in a browser.
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("VIPERBALL_DB_PATH", os.path.join(tempfile.mkdtemp(), "err.db"))


def test_unexpected_error_is_named_and_kept():
    from fastapi.testclient import TestClient
    import api.main as api
    import main

    def _boom():
        raise KeyError("missing_thing")

    api.app.add_api_route("/api/_test_boom", _boom, methods=["GET"])
    # Ahead of the catch all mounts, so the call reaches it.
    api.app.router.routes.insert(0, api.app.router.routes.pop())

    c = TestClient(api.app, raise_server_exceptions=False)
    r = c.get("/api/_test_boom")
    assert r.status_code == 500
    assert "KeyError" in r.json()["detail"] and "missing_thing" in r.json()["detail"]
    errs = c.get("/api/health").json()["recent_errors"]
    assert errs and errs[0]["call"] == "GET /api/_test_boom" and "KeyError" in errs[0]["error"]
    assert any("test_server_error_detail.py" in w for w in errs[0]["where"])
