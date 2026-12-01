"""The shared list pager (stats_site/router.py _paginate, templates/_pager.html).

Quick checks with no simulated season: pages cut the full sorted list, the
links keep every other filter, bad page numbers fall back to a real page,
and the macros render accessible markup.
"""
from starlette.requests import Request


def _req(query: str = "") -> Request:
    return Request({"type": "http", "method": "GET", "path": "/stats/x", "headers": [],
                    "query_string": query.encode()})


def test_pages_cut_the_whole_sorted_list_and_keep_filters():
    from stats_site.router import _paginate, _sort_rows
    rows = _sort_rows([{"n": i, "v": i * 1.5} for i in range(120)], "v", desc=True)
    chunk, pg = _paginate(rows, _req("conference=Big+12&sort=v&page=2"))
    assert [r["n"] for r in chunk][:2] == [69, 68]
    assert (pg["page"], pg["pages"], pg["total"], pg["first"], pg["last"]) == (2, 3, 120, 51, 100)
    assert pg["offset"] == 50
    assert "conference=Big+12" in pg["next_url"] and "sort=v" in pg["next_url"] and "page=3" in pg["next_url"]
    assert "page=" not in pg["prev_url"] and "conference=Big+12" in pg["prev_url"]


def test_bad_page_numbers_fall_back_to_a_real_page():
    from stats_site.router import _paginate
    assert _paginate(range(10), _req("page=x"))[1]["page"] == 1
    assert _paginate(range(10), _req("page=99"))[1]["page"] == 1
    _, pg = _paginate(range(130), _req("page=99"))
    assert pg["page"] == 3 and pg["next_url"] == "" and pg["last"] == 130
    _, pg = _paginate([], _req())
    assert (pg["pages"], pg["first"], pg["last"]) == (1, 0, 0)


def test_independents_and_conference_filter():
    from stats_site.router import _conf_rows
    rows = [{"conference": "SEC"}, {"conference": "ACC"}, {"conference": ""}, {"conference": "Independent"}]
    sec, has_ind = _conf_rows(rows, "SEC", ["SEC", "ACC"])
    assert sec == [{"conference": "SEC"}] and has_ind
    ind, _ = _conf_rows(rows, "Independent", ["SEC", "ACC"])
    assert len(ind) == 2


def test_pager_and_sort_header_markup():
    from stats_site.router import templates, _paginate
    req = _req("sort=yards&conference=SEC&page=2")
    _, pg = _paginate(range(240), req)
    tpl = templates.env.from_string(
        '{% import "_pager.html" as p with context %}'
        "{{ p.pager(pager, 'Players') }}{{ p.th('YDS', 'yards', 'yards', 'desc') }}"
        "{{ p.conf_form(['ACC', 'SEC'], 'SEC', independents=True) }}")
    html = tpl.render(request=req, pager=pg)
    assert '<nav class="vb-pager" aria-label="Pages">' in html
    assert "Players 51 to 100 of 240, page 2 of 5" in html
    assert 'rel="prev"' in html and 'rel="next"' in html
    assert 'aria-sort="descending"' in html and "dir=asc" in html and "conference=SEC" in html
    assert '<option value="SEC" selected>' in html and "Independents" in html
    assert "<noscript><button" in html
    # The filter form drops the page number so a new filter starts on page 1.
    assert 'name="page"' not in html
