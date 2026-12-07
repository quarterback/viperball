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
    a["ratings"] = {"power_play": 95, "penalty_kill": 25}
    before_pp, before_pk = ds.proficiency(a, "ppd"), ds.proficiency(a, "pkd")
    ds.learn(record, .5)
    # A power play specialist teaches her power play units faster.
    assert ds.proficiency(a, "ppd") == pytest.approx(before_pp + .75)
    assert ds.proficiency(a, "pkd") == pytest.approx(before_pk + .2)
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
    assert all(x["familiarity"] == pytest.approx(.25 * ds.execution(b, "ppo")) for x in p)
    # The coordinator's rating for the unit scales how her packages run.
    b["ratings"] = {"power_play": 95, "penalty_kill": 25}
    assert ds.execution(b, "ppo") == pytest.approx(1.15)
    assert ds.execution(b, "pko") == pytest.approx(.7)
    assert len(ds.overlay_packages([p[0]], b, "ppo", .5)) == len(p)
    assert not ds.installed_packages(b, "ppo", 0)


def test_tactical_concessions_are_explicit():
    assert dp.RUN["ppd_collapse_interior"]["dive_option"] < 0
    assert dp.RUN["ppd_collapse_interior"]["sweep_option"] > 0
    assert dp.KICK["ppd_contest_exits"]["quick_kick"] < 0
    assert dp.KICK["ppd_contest_exits"]["bomb"] > 0
    assert dp.RUN["pkd_deny_nine"]["power"] < 0


def test_four_assignments_reach_real_engine_callers():
    from pathlib import Path
    from engine.game_engine import ViperballEngine, load_team_from_json
    from engine.coaching import CoachCard
    from engine.team_installation import new_installation

    paths = sorted((Path(__file__).resolve().parents[1] / "data" / "teams").glob("*.json"))
    a, b = [load_team_from_json(str(p), fresh=False) for p in paths[:2]]

    def staff(side):
        return {role: CoachCard(coach_id=side+"-"+role, first_name="Delta",
                last_name=role, age=47, gender="female", role=role,
                classification="scheme_master", instincts=76, leadership=72,
                composure=70, rotations=65, development=65, recruiting=65)
                for role in ("oc", "dc", "stc")}

    hs, aws = staff("home"), staff("away")
    for team, coaches in ((a, hs), (b, aws)):
        team.defense_style = "fortress"
        team.installation = new_installation(team.name, coaches, "ground_control", "fortress", 2026)
        book = team.installation["delta_schemes"]
        for family, sid in {"ppo": "ppo_five_nine", "ppd": "ppd_territorial_lock",
                            "pko": "pko_escape", "pkd": "pkd_range_denial"}.items():
            ds.set_scheme(book, family, sid)
            book["proficiency"][family] = 100

    game = ViperballEngine(a, b, seed=20261206, home_coaching=hs,
        away_coaching=aws, style_overrides={a.name:"ground_control",b.name:"ground_control"},
        weather="clear", neutral_site=True)
    assert set(game._delta_books) == {"home", "away"}
    game.state.possession = "home"
    for bucket, off_family, def_family, field in (
        ("power_play", "ppo", "pkd", 65), ("penalty_kill", "pko", "ppd", 8)
    ):
        game._delta_playbook_context = {"delta_bucket": bucket, "delta_cost": -10 if bucket == "power_play" else 12}
        game.state.field_position = field
        context = ctx(delta_bucket=bucket, field_position=field, down=4,
                      delta_drop_success=.4, score_diff=-2 if bucket == "power_play" else 4)
        tactics = game._current_oc_tactics()
        selected, eligible, _ = choose_offensive_package(tactics, context, random.Random(1))
        assert eligible
        assert selected and selected["delta_scheme_id"].startswith(off_family+"_")
        game._defensive_package_rng["away"] = random.Random(1)
        selected = game._choose_defensive_package("away", game.away_dc_tactics,
                                                    set(), context)
        assert selected and selected["delta_scheme_id"].startswith(def_family+"_")
    game._delta_playbook_context = {"delta_bucket":"neutral", "delta_cost":0}
    assert "delta_book" not in game._current_oc_tactics()
