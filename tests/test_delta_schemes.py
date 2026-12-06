import random
from types import SimpleNamespace

import pytest

from engine import delta_schemes as ds
from engine import delta_playbook as dp
from engine.team_installation import choose_offensive_package
from engine.defensive_commitments import eligibility
from engine.playbook_catalog import get_package


def ctx(**kw):
    return dict({"delta_bucket": "penalty_kill", "field_position": 8, "down": 3,
                 "yards_to_go": 12, "score_diff": 4, "quarter": 4,
                 "time_remaining": 120, "delta_drop_success": .7,
                 "delta_rover": True, "delta_perimeter_speed": True,
                 "delta_opponent_scheme": "ppd_full_press",
                 "clinic_archetypes": ["dual_threat_zb"], "clinic_skill_count": 4,
                 "delta_live_kickers": 2, "recent_kick_rate": .4}, **kw)


def test_registry_and_assignments():
    assert ds.validate() == {"ppo": 8, "ppd": 7, "pko": 8, "pkd": 11}
    assert ds.family_for("power_play") == ds.PPO
    assert ds.family_for("power_play", True) == ds.PKD
    assert ds.family_for("penalty_kill") == ds.PKO
    assert ds.family_for("penalty_kill", True) == ds.PPD
    assert ds.family_for("neutral", True) is None


def test_books_are_independent_and_json_serializable():
    import json
    a, b = ds.new_book("one"), ds.new_book("one")
    assert a == b == json.loads(json.dumps(a))
    ds.set_scheme(a, "ppd", "ppd_full_press")
    assert a["ppo"] == b["ppo"]
    with pytest.raises(ValueError):
        ds.set_scheme(a, "ppd", "pko_escape")
    record = {"staff_ids": ["one"], "delta_schemes": a}
    before = ds.proficiency(a, "ppd")
    ds.learn(record, .5)
    assert ds.proficiency(a, "ppd") == before + .5
    assert b["proficiency"]["ppd"] == 50


def test_all_new_packages_have_live_states_and_no_neutral_calls():
    for pid in dp.NEW:
        c = ctx()
        if pid.startswith("pkd_"):
            c = ctx(delta_bucket="power_play", field_position=78, score_diff=-2)
        assert dp.weight(pid, c) > 0, pid
        assert dp.weight(pid, dict(c, delta_bucket="neutral")) == 0, pid
        if pid in dp.DEFENSE:
            assert eligibility(pid, set(), c, get_package(pid)["situation_tags"]) > 0
        else:
            p = dict(get_package(pid), familiarity=1)
            picked, eligible, _ = choose_offensive_package({"packages": [p], "authority": 1}, c, random.Random(1))
            assert pid in eligible and picked["package_id"] == pid


def test_hunting_and_kick_acceptance_use_defender_score_perspective():
    for pid in ("ppd_collapse_interior", "ppd_strip_exchange"):
        assert dp.weight(pid, ctx(score_diff=5)) > 0
        assert not dp.weight(pid, ctx(score_diff=5.5))
        assert not dp.weight(pid, ctx(score_diff=-2))
    assert ds.kick_acceptance(ctx(score_diff=-4))
    assert not ds.kick_acceptance(ctx(score_diff=-4.5))
    assert not ds.kick_acceptance(ctx(time_remaining=181))
    assert not ds.kick_acceptance(ctx(quarter=3))


def test_primary_requirements_and_supporting_fallbacks():
    b = ds.new_book("coach", {"ppo": "ppo_crossfire"})
    assert ds.package_multiplier(b, "ppo", "pp_double_threat", ctx()) == 2
    assert ds.package_multiplier(b, "ppo", "pp_double_threat", ctx(delta_live_kickers=1)) == 0
    assert ds.package_multiplier(b, "ppo", "pp_overload", ctx(delta_live_kickers=1)) > 1
    p = ds.installed_packages(b, "ppo", .5)
    assert len(p) == len({x["package_id"] for x in p})
    assert all(x["familiarity"] == .25 for x in p)
    assert len(ds.overlay_packages([p[0]], b, "ppo", .5)) == len(p)
    assert not ds.installed_packages(b, "ppo", 0)


def test_tactical_concessions_are_explicit():
    assert dp.RUN["ppd_collapse_interior"]["dive_option"] < 0
    assert dp.RUN["ppd_collapse_interior"]["sweep_option"] > 0
    assert dp.KICK["ppd_contest_exits"]["quick_kick"] < 0
    assert dp.KICK["ppd_contest_exits"]["bomb"] > 0
    assert dp.RUN["pkd_deny_nine"]["power"] < 0
