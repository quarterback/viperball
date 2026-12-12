"""The transfer portal list: filter, sort and 25 to a page."""
from types import SimpleNamespace

from starlette.requests import Request


def _req(qs=""):
    return Request({"type": "http", "method": "GET", "path": "/stats/dynasty/x/", "query_string": qs.encode(),
                    "headers": [], "server": ("t", 80), "scheme": "http", "root_path": ""})


def _entries(n=60):
    return [{"player_name": f"Player {i}", "position": "HB" if i % 2 else "KP", "overall": 50 + i % 40,
             "potential": 60, "origin_team": "Team A" if i < 30 else "Team B", "reason": "nil_opportunity" if i % 3 == 0 else "scheme_fit",
             "money_move": i % 3 == 0, "asking": 1000 * i, "offers_count": i % 4, "global_index": i,
             "outlook": "close to home, fits her, would start" if i % 5 == 0 else "far, would not start"} for i in range(n)]


def _run(qs):
    from stats_site.router import _portal_screen
    raw = SimpleNamespace(entries=[SimpleNamespace(offers=["Us"] if i == 7 else []) for i in range(60)])
    ctx = {"portal": {"entries": _entries()}}
    _portal_screen(_req(qs), {"offseason": {"portal": raw}}, {"coach": {"team": "Us"}}, ctx)
    return ctx


def test_pages_of_25_sorted_by_overall():
    ctx = _run("")
    rows = ctx["portal"]["entries"]
    assert len(rows) == 25 and ctx["pt_total"] == 60 and ctx["pt_pager"]["pages"] == 3
    assert [r["overall"] for r in rows] == sorted((r["overall"] for r in rows), reverse=True)
    assert rows[0]["reason_tag"] in ("Money", "Scheme")


def test_filters():
    assert all(r["position"] == "KP" for r in _run("pos=KP")["portal"]["entries"])
    starts = _run("show=starts")
    assert starts["pt_shown"] == 12 and all(r["starts"] for r in starts["portal"]["entries"])
    offered = _run("show=offered")
    assert [r["player_name"] for r in offered["portal"]["entries"]] == ["Player 7"] and offered["pt_offered"] == 1
    assert _run("q=team b")["pt_shown"] == 30
    assert _run("show=money")["pt_shown"] == 20


def test_sort_by_name_ascending():
    names = [r["player_name"] for r in _run("sort=name")["portal"]["entries"]]
    assert names == sorted(names, key=str.lower)
