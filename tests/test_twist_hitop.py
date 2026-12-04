"""The Twist offense and the Hi-Top Fade defense (engine/twist_hitop.py)."""
import random
from copy import deepcopy
from types import SimpleNamespace

import pytest

from engine import twist_hitop as TW
from engine.custom_playbooks import house_books, package_group
from engine.defensive_commitments import COVER_PACKAGES, eligibility as dc_eligibility
from engine.playbook_catalog import get_package, get_scheme_family


def player(**ratings):
    # Current rating scale: about 33 is an average player.
    base = dict(speed=33, agility=33, awareness=33, hands=33, tackling=40, game_energy=100)
    base.update(ratings)
    return SimpleNamespace(**base)


def looks():
    """A grid of looks across fronts, blitzes, shows, field zones, downs
    and distances (downs 1 to 6 through the down and distance keys)."""
    out = []
    for align in ("stacked", "aggressive", "balanced", "spread"):
        for blitz in (True, False):
            for bite in (True, False):
                for down, ytg in ((1, 20), (2, 14), (3, 9), (4, 4), (5, 2), (6, 12)):
                    for fp in (8, 40, 62, 90):
                        out.append({"alignment": align, "blitz_seen": blitz, "bite": bite,
                                    "down": down, "ytg": ytg, "fp": fp, "wide": "right",
                                    "weak": "left", "lateral_lane": "left",
                                    "pressed": {"left": False, "right": blitz and bite},
                                    "counts": {"left": 2, "right": 3, "box": 5 if align == "stacked" else 4},
                                    "commit": bite, "offense_energy": 60 if blitz else 90,
                                    "support": "Viper" if bite else "Halfback"})
    return out


# ── Catalog and books ──

def test_calls_are_in_the_catalog_and_their_schools():
    for pid in TW.OFFENSE:
        assert get_package(pid)["side"] == "offense"
        assert package_group(pid) == "twist"
    for pid in TW.DEFENSE:
        assert get_package(pid)["side"] == "defense"
        assert package_group(pid) == "hitop"
        assert pid in COVER_PACKAGES
    assert "tw_dive_cut" in get_scheme_family("offense", "ground_control")["packages"]
    assert "tw_kick_pass" in get_scheme_family("offense", "slick_n_slide")["packages"]
    assert "tw_snap_kick" in get_scheme_family("offense", "six_shooter")["packages"]
    assert "tw_offload" in get_scheme_family("offense", "ball_control")["packages"]
    assert "ht_hitop_fade" in get_scheme_family("defense", "drift")["packages"]
    assert "ht_hitop_lid" in get_scheme_family("defense", "lockdown")["packages"]
    books = {b["id"]: b for b in house_books()}
    assert books["house:offense:ground_control:twist:1"]["group_label"] == "The Twist"
    assert books["house:defense:drift:hitop:1"]["preferred"].startswith("ht_")


def test_every_branch_family_is_one_the_package_lists():
    for pid in TW.OFFENSE:
        pkg = get_package(pid)
        tags, subs = set(pkg["play_family_tags"]), set(pkg["kick_pass_tags"])
        for look in looks():
            out = TW.design(pid, dict(look))
            assert out["branch"] and out["book"] == "twist"
            if out.get("family"):
                assert out["family"] in tags, (pid, out)
            if out.get("kick_pass"):
                assert out["kick_pass"] in subs, (pid, out)


def test_ball_security_never_more_than_one_lateral():
    for pid in TW.OFFENSE:
        for look in looks():
            out = TW.design(pid, dict(look))
            if out.get("family") == "lateral_spread":
                # A two man chain is one lateral.
                assert len(out["chain"]) == 2 and out["chain"][0] == "Zeroback", (pid, out)
            else:
                assert "chain" not in out


# ── The Twist reads ──

def test_twist_dive_cuts_back_against_an_over_shift():
    base = {"alignment": "balanced", "wide": "right", "weak": "left", "ytg": 8,
            "pressed": {}, "counts": {"box": 4}}
    held = TW.design(TW.TW_DIVE_CUT, dict(base))
    assert held["branch"] == "twist_dive" and held["family"] == "dive_option"
    bit = TW.design(TW.TW_DIVE_CUT, {**base, "bite": True})
    assert bit == {"branch": "counter_cut", "family": "counter", "lane": "left",
                   "carrier": "Halfback", "show": "right", "book": "twist"}
    loaded = TW.design(TW.TW_DIVE_CUT, {**base, "pressed": {"right": True}})
    assert loaded["branch"] == "counter_cut"
    pressing = TW.design(TW.TW_DIVE_CUT, {**base, "alignment": "aggressive"})
    assert pressing["branch"] == "counter_cut"
    short = TW.design(TW.TW_DIVE_CUT, {**base, "alignment": "stacked", "ytg": 2})
    assert short["branch"] == "downhill" and short["family"] == "power"
    long = TW.design(TW.TW_DIVE_CUT, {**base, "alignment": "stacked", "ytg": 12})
    assert long["branch"] == "bounce" and long["lane"] == "left"


def test_twist_kick_goes_to_the_open_grass_when_the_coverage_turns():
    base = {"alignment": "balanced", "wide": "right", "ytg": 16, "fp": 35, "pressed": {}}
    far = TW.design(TW.TW_KICK_PASS, {**base, "bite": True})
    assert far["branch"] == "open_grass" and far["kick_pass"] == "territory" and far["lane"] == "left"
    near = TW.design(TW.TW_KICK_PASS, {**base, "bite": True, "ytg": 6})
    assert near["branch"] == "corridor" and near["kick_pass"] == "quick_kick"
    deep = TW.design(TW.TW_KICK_PASS, {**base, "bite": True, "fp": 70})
    assert deep["branch"] == "corridor"
    blitz = TW.design(TW.TW_KICK_PASS, {**base, "blitz_seen": True})
    assert blitz["branch"] == "pressure_outlet"
    held = TW.design(TW.TW_KICK_PASS, dict(base))
    assert held["branch"] == "held_dive" and held["family"] == "dive_option"


def test_twist_shot_works_only_in_range():
    base = {"alignment": "balanced", "wide": "right", "pressed": {}}
    assert TW.design(TW.TW_SNAP_KICK, {**base, "fp": 40})["branch"] == "out_of_range"
    assert TW.design(TW.TW_SNAP_KICK, {**base, "fp": 60})["branch"] == "set_the_angle"
    assert TW.design(TW.TW_SNAP_KICK, {**base, "fp": 60, "bite": True})["branch"] == "freeze_cut"
    away = TW.design(TW.TW_SNAP_KICK, {**base, "fp": 60, "blitz_seen": True})
    assert away["branch"] == "offload_away" and away["lane"] == "left"


def test_twist_offload_reads_the_tackler_and_the_legs():
    base = {"alignment": "balanced", "wide": "right", "lateral_lane": "left", "offense_energy": 90}
    keep = TW.design(TW.TW_OFFLOAD, dict(base))
    assert keep["branch"] == "keep" and keep["carrier"] == "Zeroback"
    give = TW.design(TW.TW_OFFLOAD, {**base, "commit": True, "support": "Viper"})
    assert give["branch"] == "offload" and give["chain"] == ["Zeroback", "Viper"]
    tired = TW.design(TW.TW_OFFLOAD, {**base, "commit": True, "offense_energy": 55})
    assert tired["branch"] == "tired_keep"


def test_the_show_twists_both_ways():
    assert TW.show_side({"wide": "right"}) == "right"
    assert TW.show_side({"wide": "right", "memory": [{"lane": "right"}]}) == "left"
    assert TW.show_side({"wide": "right", "memory": [{"lane": "left"}]}) == "right"


# ── Coordinator weighting ──

def ctx(**kw):
    base = {"down": 1, "yards_to_go": 20, "field_position": 40, "score_diff": 0, "quarter": 1}
    base.update(kw)
    return base


def test_weights_follow_down_and_distance_to_the_20():
    # 6th and 2 is a third of a yard a down; 1st and 20 is about 3.3.
    short, long = ctx(down=6, yards_to_go=2), ctx(down=5, yards_to_go=18)
    assert TW.weight(TW.TW_DIVE_CUT, short) > TW.weight(TW.TW_DIVE_CUT, long)
    assert TW.weight(TW.TW_KICK_PASS, long) > TW.weight(TW.TW_KICK_PASS, short)
    for down in range(1, 7):
        for pid in TW.OFFENSE:
            assert 0.0 <= TW.weight(pid, ctx(down=down, yards_to_go=10)) <= 2.5
    assert TW.weight("gp_heavy_push", short) == 1.0


def test_weights_follow_field_zone():
    assert TW.weight(TW.TW_SNAP_KICK, ctx(field_position=40)) == 0.0
    assert TW.weight(TW.TW_SNAP_KICK, ctx(field_position=65, down=5, yards_to_go=8)) > \
        TW.weight(TW.TW_SNAP_KICK, ctx(field_position=65, down=2, yards_to_go=8))
    assert TW.weight(TW.TW_OFFLOAD, ctx(field_position=5)) < TW.weight(TW.TW_OFFLOAD, ctx(field_position=40))
    assert TW.weight(TW.TW_DIVE_CUT, ctx(field_position=90)) > TW.weight(TW.TW_DIVE_CUT, ctx(field_position=40))


@pytest.mark.parametrize("archetype,best", [
    ("running_zb", TW.TW_DIVE_CUT), ("kicking_zb", TW.TW_SNAP_KICK),
    ("distributor_zb", TW.TW_KICK_PASS), ("dual_threat_zb", TW.TW_DIVE_CUT)])
def test_weights_follow_the_zeroback(archetype, best):
    c = ctx(field_position=65, down=5, yards_to_go=8, clinic_archetypes=(archetype,))
    plain = ctx(field_position=65, down=5, yards_to_go=8)
    assert TW.weight(best, c) >= TW.weight(best, plain)
    if archetype != "dual_threat_zb":
        others = [pid for pid in TW.OFFENSE if pid != best]
        assert all(TW.weight(best, c) / TW.weight(best, plain) > TW.weight(o, c) / TW.weight(o, plain)
                   for o in others)


def test_weights_follow_the_viper():
    plain = ctx(yards_to_go=12, down=2)
    assert TW.weight(TW.TW_KICK_PASS, {**plain, "clinic_archetypes": ("receiving_viper",)}) > TW.weight(TW.TW_KICK_PASS, plain)
    assert TW.weight(TW.TW_DIVE_CUT, {**plain, "clinic_archetypes": ("power_viper",)}) > TW.weight(TW.TW_DIVE_CUT, plain)
    assert TW.weight(TW.TW_OFFLOAD, {**plain, "clinic_archetypes": ("hybrid_viper",)}) > TW.weight(TW.TW_OFFLOAD, plain)


def test_weights_follow_fatigue():
    plain = ctx(yards_to_go=12, down=2)
    tired_off = {**plain, "offense_energy": 60}
    tired_def = {**plain, "defense_energy": 65}
    assert TW.weight(TW.TW_OFFLOAD, tired_off) < TW.weight(TW.TW_OFFLOAD, plain)
    assert TW.weight(TW.TW_OFFLOAD, tired_def) > TW.weight(TW.TW_OFFLOAD, plain)
    assert TW.weight(TW.TW_DIVE_CUT, tired_def) > TW.weight(TW.TW_DIVE_CUT, plain)


def test_twist_shot_moves_the_kick_gate_only_for_a_kicker_in_range():
    tactics = {"authority": 1.0, "packages": [{"package_id": TW.TW_SNAP_KICK, "familiarity": 1.0}]}
    in_range = {"down": 5, "field_position": 65}
    assert TW.snap_kick_shift(tactics, in_range, "kicking_zb") == 1.5
    assert TW.snap_kick_shift(tactics, in_range, "running_zb") == 0.0
    assert TW.snap_kick_shift(tactics, {"down": 3, "field_position": 65}, "kicking_zb") == 0.0
    assert TW.snap_kick_shift(tactics, {"down": 5, "field_position": 40}, "kicking_zb") == 0.0
    assert TW.snap_kick_shift({"packages": []}, in_range, "kicking_zb") == 0.0


# ── Contests ──

def rate(fn, n=4000, seed=3):
    rng = random.Random(seed)
    return sum(fn(rng) for _ in range(n)) / n


def test_shows_bite_pressing_fronts_and_the_fade_holds():
    d, z = player(), player()
    aggressive = rate(lambda r: TW.feint_bites("aggressive", d, z, 0.0, r))
    spread = rate(lambda r: TW.feint_bites("spread", d, z, 0.0, r))
    fade = rate(lambda r: TW.feint_bites("aggressive", d, z, 1.0, r))
    assert aggressive > spread
    assert fade < aggressive - 0.2
    quick = rate(lambda r: TW.feint_bites("balanced", d, player(agility=70), 0.0, r))
    assert quick > rate(lambda r: TW.feint_bites("balanced", d, z, 0.0, r))


def test_frozen_rushers_hurry_the_kick_less_and_the_lid_holds_them():
    z, rushers = player(agility=55), [player(), player()]
    loose = rate(lambda r: TW.freeze_rushers(z, rushers, 0.0, r)["frozen"])
    held = rate(lambda r: TW.freeze_rushers(z, rushers, 1.0, r)["frozen"])
    assert loose > held + 0.2
    assert TW.frozen_pressure(0.10, 1.0) == pytest.approx(0.045)
    assert TW.frozen_pressure(0.10, 0.0) == pytest.approx(0.10)
    assert TW.freeze_rushers(z, [], 0.0)["frozen"] is False


# ── Hi-Top Fade ──

def test_hitop_triggers():
    early_kicking = {"down": 2, "recent_kick_rate": .40, "field_position": 30}
    early_running = {"down": 2, "recent_kick_rate": .05, "recent_deep_rate": 0, "field_position": 30,
                     "defense_energy": 90}
    assert TW.eligibility(TW.HT_FADE, ["early_down"], early_kicking) == 1.0
    assert TW.eligibility(TW.HT_FADE, ["early_down"], early_running) == 0.0
    assert TW.eligibility(TW.HT_FADE, ["early_down"], {**early_running, "defense_energy": 66}) == 1.0
    assert TW.eligibility(TW.HT_LID, ["kick_range"], {"down": 4, "field_position": 62}) == 1.0
    assert TW.eligibility(TW.HT_LID, ["late_downs"], {"down": 4, "field_position": 48}) == .45
    assert TW.eligibility(TW.HT_LID, ["early_down"], {"down": 1, "field_position": 20}) == 0.0
    assert TW.eligibility("dx_stagger", [], {}) is None
    # The shared defensive contract uses the same triggers.
    assert dc_eligibility(TW.HT_LID, ["kick_range"], {"down": 5, "field_position": 70}, []) == 1.0
    assert dc_eligibility(TW.HT_FADE, ["early_down"], early_running, ["early_down"]) == 0.0


def test_hitop_trades_the_high_ball_for_the_downhill_run():
    for pid in TW.DEFENSE:
        run, kick = TW.hitop_deltas(pid, {"yards_to_go": 12})
        assert run["power"] > 0 and run["dive_option"] > 0
        assert run["counter"] < 0 and run["sweep_option"] < 0 and run["lateral_spread"] < 0
        assert kick["bomb"] < 0 and kick["territory"] < 0 and kick["quick_kick"] >= 0
        short, _ = TW.hitop_deltas(pid, {"yards_to_go": 2})
        assert short["power"] > run["power"] and short["dive_option"] > run["dive_option"]
        assert TW.intercept_factor(pid, "bomb", 1.0) > 1.2
        assert TW.intercept_factor(pid, "quick_kick", 1.0) == 1.0
        assert TW.EXPLOSIVE[pid] < 0
    assert TW.fade_drain(1.2, 1.0) == pytest.approx(0.9)
    assert TW.fade_drain(1.2, 0.0) == pytest.approx(1.2)
    # The lid stands higher: more for the inside run, a tighter lid on top.
    assert TW.RUN[TW.HT_LID]["power"] > TW.RUN[TW.HT_FADE]["power"]
    assert TW.KICK[TW.HT_LID]["bomb"] < TW.KICK[TW.HT_FADE]["bomb"]


# ── In a full game ──

def _game(offense, defense_pkgs, style, defense, seed):
    from engine.game_engine import ViperballEngine, load_team_from_json
    from engine.team_installation import new_installation
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    from benchmark_defensive_coaches import coach, dc_variant
    # Fresh rosters are drawn from the global generator: seed it first so
    # the game does not depend on which tests ran before this one.
    random.seed(seed)
    home = load_team_from_json("data/teams/alabama.json", fresh=True)
    away = load_team_from_json("data/teams/duke.json", fresh=True)
    staff = {"head_coach": coach("t-hc", "head_coach"), "oc": coach("t-oc", "oc")}
    opp = {"head_coach": coach("t-away-hc", "head_coach"), "dc": dc_variant("selective_pressure")}
    rec = new_installation(home.name, staff, style, "swarm", 2026)
    rec["offense"].update(familiarity=1.0, family_familiarity=1.0,
                          packages=[{"package_id": p, "familiarity": 1.0} for p in offense])
    home.installation = rec
    arec = new_installation(away.name, opp, "ghost", defense, 2026)
    arec["defense"].update(familiarity=1.0, family_familiarity=1.0,
                           packages=[{"package_id": p, "familiarity": 1.0} for p in defense_pkgs])
    away.installation = arec
    random.seed(seed)
    return ViperballEngine(home, away, seed=seed, neutral_site=True, weather="clear",
                           home_coaching=deepcopy(staff), away_coaching=deepcopy(opp),
                           style_overrides={home.name: style, away.name + "_defense": defense}).simulate_game()


def test_twist_runs_in_a_full_game_and_plays_what_it_designed():
    seen, offloads = {}, []
    # Three games: a snap kick in range does not come up in every game.
    for seed in (7, 8, 9):
        game = _game(sorted(TW.OFFENSE), [], "ground_control", "drift", seed)
        for pid, branches in game["cross_code"]["home"]["offense"].items():
            for b, n in branches.items():
                seen.setdefault(pid, {}).setdefault(b, 0)
                seen[pid][b] += n
        for play in game["play_by_play"]:
            call = play.get("offensive_call") or {}
            design = call.get("design") or {}
            if call.get("package_id") not in TW.OFFENSE or not design.get("family"):
                continue
            if play["play_type"] in ("run", "kick_pass", "lateral_chain") and not play.get("penalty"):
                assert play["play_family"] == design["family"], (call["cross"], play["play_family"])
            if play["play_type"] == "lateral_chain":
                offloads.append(play.get("laterals"))
    assert TW.OFFENSE <= set(seen)
    # The Twist Shot's show is rolled on snap kicks in range.
    shot = seen[TW.TW_SNAP_KICK]
    assert shot.get("rushers_frozen", 0) + shot.get("rush_read_the_show", 0) > 0
    assert sum(seen[TW.TW_DIVE_CUT].values()) > 5
    assert offloads and all(n == 1 for n in offloads)


def test_hitop_holds_on_the_show_and_contains_the_kick_lane():
    held = bit = contained = 0
    for seed in (7, 8, 9):
        game = _game(sorted(TW.OFFENSE), [TW.HT_FADE, TW.HT_LID], "ground_control", "drift", seed)
        d = game["cross_code"]["away"]["defense"]
        for pid in TW.DEFENSE:
            held += d.get(pid, {}).get("held_on_show", 0)
            bit += d.get(pid, {}).get("bit_on_show", 0)
            contained += d.get(pid, {}).get("kick_lane_contained", 0)
    assert held > bit and contained > 0


def test_the_fade_saves_tacklers_legs():
    from engine.game_engine import ViperballEngine, load_team_from_json
    home = load_team_from_json("data/teams/alabama.json", fresh=True)
    away = load_team_from_json("data/teams/duke.json", fresh=True)
    eng = ViperballEngine(home, away, seed=1, neutral_site=True, weather="clear")
    defending = "away" if eng.state.possession == "home" else "home"
    tackler = (away if defending == "away" else home).players[0]

    def drain(call):
        eng._active_defensive_call = call
        tackler.game_energy = 100.0
        eng.drain_player_energy(tackler, "tackler")
        return 100.0 - tackler.game_energy

    plain = drain(None)
    fade = drain({"defending_side": defending, "package_id": TW.HT_FADE, "package_strength": 1.0})
    assert fade == pytest.approx(plain * (1 - TW.FADE_SAVE))


# ── Editor and computer coaches ──

def test_editor_lists_and_groups_the_calls(tmp_path, monkeypatch):
    from pathlib import Path
    from fastapi.testclient import TestClient
    from api import main
    from engine import db
    monkeypatch.setattr(main, "sessions", {})
    monkeypatch.setattr(db, "_db_path", tmp_path / "editor.db")
    db.init_db()
    page = TestClient(main.app).get("/stats/playbooks")
    assert page.status_code == 200
    for pid in TW.OFFENSE | TW.DEFENSE:
        assert f'"{pid}"' in page.text, pid
    js = Path("stats_site/static/playbook_cookbook.js").read_text()
    # Each set reads under its own heading instead of the base packages.
    assert 'tw: "twist", ht: "hitop"' in js
    assert 'twist: "The Twist"' in js and 'hitop: "Hi-Top Fade"' in js
    assert '"twist", "hitop", "base"' in js
    for pid in TW.OFFENSE | TW.DEFENSE:
        assert f"    {pid}: (" in js, pid
    for pid in TW.OFFENSE:
        assert f"    {pid}: [[" in js, pid


def test_the_shot_appeals_to_kicking_schools():
    assert TW.install_bonus(TW.TW_SNAP_KICK, "six_shooter") > TW.install_bonus(TW.TW_SNAP_KICK, "ball_control") \
        > TW.install_bonus(TW.TW_SNAP_KICK, "ground_control") > 0
    assert TW.install_bonus(TW.TW_DIVE_CUT, "six_shooter") == 0.0


def test_computer_coaches_install_the_twist_and_the_hitop():
    from engine.team_installation import sync_installation
    from tests.test_team_installation import STATS, card, staff
    installed = {}
    for school, defense in (("six_shooter", "lockdown"), ("ground_control", "drift"),
                            ("slick_n_slide", "rotation"), ("stampede", "keeper_hunt")):
        for i in range(40):
            recs = {}
            s = staff(card(f"oc-{school}-{i}", "oc"), dc=card(f"dc-{school}-{i}", "dc"))
            rec = sync_installation(recs, f"T{i}", s, school, defense, team_stats=STATS.copy(), year=2026)
            for side in ("offense", "defense"):
                for p in rec[side]["packages"]:
                    installed[p["package_id"]] = installed.get(p["package_id"], 0) + 1
    for pid in TW.OFFENSE | TW.DEFENSE:
        assert installed.get(pid, 0) > 0, (pid, {k: v for k, v in installed.items() if k[:3] in ("tw_", "ht_")})
