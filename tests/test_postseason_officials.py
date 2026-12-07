"""Postseason officiating assignments (README, Officials): an official works
at most one postseason game a season, never two in a week, and the title
game gets the best crew."""
import random
from collections import Counter

from engine.referee_card import RefereePool
from engine.season import Season


def _pool(n=120):
    pool = RefereePool(seed=7)
    pool.generate(n)
    return pool


def _postseason(pool, bowls=12, playoff=8):
    season = Season.__new__(Season)
    season._ref_playoff_size = playoff
    season._playoff_size = 0
    rng = random.Random(1)
    crews = {}
    for i in range(bowls):
        w = 1001 + i
        crews[("bowl", i)] = pool.assign_crew(rng, True, w, season._ref_reserve(w))
    season._playoff_size = playoff
    games = {998: playoff // 2, 999: playoff // 4, 1000: 1}
    for w, n in games.items():
        for g in range(n):
            crews[(w, g)] = pool.assign_crew(rng, True, w, season._ref_reserve(w))
    return crews


def test_no_official_works_more_than_one_postseason_game():
    pool = _pool()
    crews = _postseason(pool)
    worked = Counter(n for crew in crews.values() for n in crew)
    assert worked and max(worked.values()) == 1


def test_title_game_gets_the_best_crew():
    pool = _pool()
    crews = _postseason(pool)
    best = [c.full_name for c in pool.ranked()[:3]]
    assert crews[(1000, 0)] == best


def test_later_rounds_get_better_officials_than_bowls():
    pool = _pool()
    crews = _postseason(pool)
    rank = {c.full_name: i for i, c in enumerate(pool.ranked())}
    avg = lambda crew: sum(rank[n] for n in crew) / 3
    semis = [avg(crews[(999, g)]) for g in range(2)]
    bowls = [avg(c) for k, c in crews.items() if k[0] == "bowl"]
    assert max(semis) < min(bowls)


def test_small_pool_still_fills_every_game():
    pool = _pool(30)
    crews = _postseason(pool, bowls=12, playoff=8)
    assert all(len(c) == 3 for c in crews.values())


def test_a_crew_works_one_game_a_week():
    pool = _pool(120)
    rng = random.Random(3)
    for week in range(1, 4):
        crews = [tuple(pool.assign_crew(rng, False, week)) for _ in range(30)]
        worked = Counter(n for c in crews for n in c)
        assert max(worked.values()) == 1, week


def test_bowls_are_one_slate():
    assert RefereePool.slate(1001) == RefereePool.slate(1012) == "bowls"
    assert RefereePool.slate(998) == 998
