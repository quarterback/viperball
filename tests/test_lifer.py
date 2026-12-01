from types import SimpleNamespace as N

from engine import lifer


def _hc(years, team="A", start=2000):
    hist = [N(team_name=team, role="head_coach", year_start=start, year_end=start + years - 1)]
    return N(role="head_coach", team_name=team, career_history=hist, coach_id="c1", year_signed=0)


def test_no_lift_before_ten_seasons():
    assert lifer.lift(_hc(9), "game_day", 2009, "A") == 0.0


def test_lift_starts_at_floor_and_compounds_to_cap():
    assert abs(lifer.lift(_hc(10), "development", 2010, "A") - lifer.LIFER_FLOOR) < 1e-9
    assert lifer.ceiling(15) > lifer.ceiling(12) > lifer.ceiling(10)
    assert lifer.ceiling(40) == lifer.LIFER_CAP
    for t in range(10, 40):
        for area in lifer.AREAS:
            v = lifer.lift(_hc(t), area, 2000 + t, "A")
            assert lifer.LIFER_FLOOR - 1e-9 <= v <= lifer.LIFER_CAP + 1e-9


def test_lift_is_repeatable_and_belongs_to_the_program():
    hc = _hc(18)
    assert lifer.lift(hc, "retention", 2018, "A") == lifer.lift(hc, "retention", 2018, "A")
    assert lifer.lift(hc, "retention", 2018, "B") == 0.0
    moved = _hc(18)
    moved.career_history.append(N(team_name="B", role="head_coach", year_start=2018, year_end=2018))
    moved.team_name = "B"
    assert lifer.tenure(moved, "B") == 1


def test_assistants_never_get_it():
    hc = _hc(20)
    hc.role = "oc"
    assert lifer.lift(hc, "game_day", 2020, "A") == 0.0
