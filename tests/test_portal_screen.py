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


def test_budget_on_by_default_and_rating_minimums():
    from stats_site.router import _portal_screen
    ents = _entries()
    for i, e in enumerate(ents):
        e["in_budget"] = i % 6 != 0
        e["speed"] = i
        e["decide_round"] = 1 + i % 4
    raw = SimpleNamespace(entries=[SimpleNamespace(offers=[]) for _ in range(60)])

    def run(qs):
        ctx = {"portal": {"entries": [dict(e) for e in ents], "round": 2, "rounds": 4}}
        _portal_screen(_req(qs), {"offseason": {"portal": raw}}, {"coach": {"team": "Us"}}, ctx)
        return ctx
    assert run("")["pt_shown"] == 50 and run("")["pt_over"] == 10
    assert run("budget=all")["pt_shown"] == 60
    assert run("budget=all&min_spd=50")["pt_shown"] == 10
    now = run("budget=all&show=now")
    assert now["pt_shown"] == 30 and all(r["decide_round"] <= 2 for r in now["portal"]["entries"])


def _fake_entry(name, ovr, offers=()):
    card = SimpleNamespace(hometown_state="TX", year="Junior")
    return SimpleNamespace(player_name=name, overall=ovr, origin_team="Old", position="Halfback",
                           player_card=card, offers=list(offers), nil_offers={}, committed_to=None,
                           withdrawn=False, prefers_prestige=0.4, prefers_nil=0.35, prefers_geography=0.25,
                           asking=0.0)


def test_decide_rounds_best_go_early_and_stay_put():
    from engine.transfer_portal import TransferPortal, assign_decide_rounds
    p = TransferPortal(year=2027)
    p.entries = [_fake_entry(f"P{i}", 99 - i) for i in range(80)]
    assign_decide_rounds(p, 2027)
    rounds = [e.decide_round for e in p.entries]
    assert set(rounds) <= {1, 2, 3, 4}
    assert sum(rounds[:20]) / 20 < sum(rounds[-20:]) / 20   # the best decide earlier
    p.entries[0].decide_round = 3
    assign_decide_rounds(p, 2027)
    assert p.entries[0].decide_round == 3                   # set once


def test_only_players_whose_round_it_is_decide():
    import random
    from engine.transfer_portal import TransferPortal
    p = TransferPortal(year=2027)
    a, b = _fake_entry("Early", 90, ["Us"]), _fake_entry("Late", 80, ["Us"])
    a.decide_round, b.decide_round = 1, 3
    p.entries = [a, b]
    p.resolve_all({"Us": 60}, {"Us": "south"}, rng=random.Random(1), ready=lambda e: e.decide_round <= 1)
    assert a.committed_to == "Us" and b.committed_to is None
