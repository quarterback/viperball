"""Regression tests for the composite ratings comparison grids.

The engine computes summary statistics from method_ranks. Both tables must
show exactly those inputs, including newly added ranking methods.
"""
from html.parser import HTMLParser
from pathlib import Path
from statistics import mean, median, pstdev

import pytest
from jinja2 import ChoiceLoader, DictLoader, Environment, FileSystemLoader, StrictUndefined

from engine.ranking_composite import METHOD_KEYS


class _GridParser(HTMLParser):
    """Read the actual rendered header keys, group widths and body cells."""

    def __init__(self):
        super().__init__()
        self.grids = []
        self.grid = None
        self.row = None
        self.cell = None
        self.body = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table" and "rt-grid" in a.get("class", "").split():
            self.grid = {"head": [], "rows": []}
            self.grids.append(self.grid)
            self.body = False
        if self.grid is None:
            return
        if tag == "tbody":
            self.body = True
        elif tag == "tr":
            self.row = []
            self.grid["rows" if self.body else "head"].append(self.row)
        elif tag in ("td", "th"):
            self.cell = {"text": "", "key": a.get("title"), "span": int(a.get("colspan", 1))}
            self.row.append(self.cell)
        elif tag == "a" and self.cell is not None and a.get("title"):
            self.cell["key"] = a["title"]
            self.cell["href"] = a.get("href", "")

    def handle_data(self, data):
        if self.cell is not None:
            self.cell["text"] += data

    def handle_endtag(self, tag):
        if tag in ("td", "th"):
            self.cell = None
        elif tag == "tr":
            self.row = None
        elif tag == "table":
            self.grid = None


def _render(keys):
    # Stub unrelated layout macros, but render the production ratings template.
    root = Path(__file__).resolve().parents[1] / "stats_site" / "templates"
    stubs = {
        "base.html": "{% block content %}{% endblock %}",
        "college/_season_kit.html": (
            "{% macro css() %}{% endmacro %}"
            "{% macro tabs(a,b) %}{% endmacro %}"
            "{% macro pills(a,b,c) %}{% endmacro %}"
            "{% macro finder(label) %}{% endmacro %}"
            "{% macro filter_js() %}{% endmacro %}"
        ),
        "_pager.html": (
            "{% macro conf_form(a,b) %}{% endmacro %}"
            "{% macro pager(a,b,c) %}{% endmacro %}"
        ),
    }
    env = Environment(
        loader=ChoiceLoader([DictLoader(stubs), FileSystemLoader(root)]),
        undefined=StrictUndefined,
        autoescape=True,
    )
    # Distinct ranks reveal swapped columns as well as omitted columns.
    ranks = dict(zip(keys, range(1, len(keys) + 1)))
    teams = [
        dict(team="Alpha", wins=3, losses=1, conference="East",
             mean_rank=round(mean(ranks.values()), 2),
             median_rank=median(ranks.values()), std_dev=pstdev(ranks.values()),
             sos=1, sos_w=1, sos_l=2, composite_rank=1, method_ranks=ranks),
    ]
    conferences = [
        dict(conference=conf, n_teams=2, composite_rank=i,
             mean_rank=float(i), method_ranks={key: i for key in keys})
        for i, conf in enumerate(("East", "West"), 1)
    ]
    html = env.get_template("college/ratings.html").render(
        composites=teams, all_composites=teams,
        conference_rankings=conferences, season_name="Test",
        session_id="test", conferences=["East", "West"], conference="",
        top=1, total_teams=1, sort="composite", sort_dir="desc",
        pager={"pages": 1, "offset": 0}, request=None,
        qs=lambda *a, **kw: "", conf_abbrev=lambda conf: conf,
        method_keys=list(METHOD_KEYS),
    )
    parser = _GridParser()
    parser.feed(html)
    return html, parser.grids, ranks


@pytest.mark.parametrize("keys", [
    list(METHOD_KEYS),
    [k for k in METHOD_KEYS if k not in {
        "off_eff", "def_eff", "fpi", "dye_index", "cvl_official",
    }],
    list(METHOD_KEYS) + ["future_ranking"],
], ids=["all-methods", "game-results-only", "new-method"])
def test_composite_grids_show_every_active_method(keys):
    html, grids, ranks = _render(keys)
    assert len(grids) == 2
    assert f"all {len(keys)} active ranking systems" in html

    team_grid, conference_grid = grids
    # Both grids show every active method exactly once, in the same order.
    team_headers = team_grid["head"][-1][4:]
    team_keys = [cell["key"] for cell in team_headers]
    conference_keys = [cell["key"] for cell in conference_grid["head"][-1][4:]]
    assert len(team_keys) == len(keys)
    assert set(team_keys) == set(keys)
    assert conference_keys == team_keys
    assert sum(cell["span"] for cell in team_grid["head"][0]) == 4 + len(keys)
    for cell in team_headers:
        assert f"sort={cell['key']}&" in cell["href"]

    team_row = team_grid["rows"][0]
    assert len(team_row) == 4 + len(keys)
    values = [int(cell["text"]) for cell in team_row[4:]]
    assert values == [ranks[key] for key in team_keys]
    assert float(team_row[3]["text"]) == pytest.approx(mean(values), abs=0.051)
    for i, row in enumerate(conference_grid["rows"], 1):
        assert len(row) == 4 + len(keys)
        values = [int(cell["text"]) for cell in row[4:]]
        assert values == [i] * len(keys)
        assert float(row[3]["text"]) == mean(values)
