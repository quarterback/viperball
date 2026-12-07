"""Fixes found in an 11 a side season's exported data (December 2, 2026)."""


def test_zeroback_war_counts_passing_not_empty_touches():
    from engine.viperball_metrics import calculate_war
    zb = {"touches": 420, "yards": 223, "kick_passes_thrown": 401,
          "kick_pass_passing_yards": 4188}
    assert calculate_war(zb, "Zeroback") > 1
    poor = {"touches": 300, "yards": 0, "kick_passes_thrown": 300, "kick_pass_yards": 1200}
    assert calculate_war(poor, "Zeroback") < 0
    # A runner's WAR is unchanged by the passing term.
    hb = {"touches": 400, "yards": 2700}
    assert calculate_war(hb, "Halfback") == calculate_war({**hb, "kick_passes_thrown": 0}, "Halfback")


def test_trimmed_play_log_keeps_laterals_and_analytics_state():
    from engine.play_log import trim
    fr = {"play_by_play": [{"play_type": "lateral_chain", "laterals": 3, "result": "touchdown",
                            "analytics_before": {"possession": "home"}, "description": "x"}]}
    p = trim(fr)["play_by_play"][0]
    assert p["laterals"] == 3 and p["analytics_before"] == {"possession": "home"}
    assert "description" not in p


def test_lateral_touchdowns_survive_trimming():
    from engine.box_score_ledger import scoring_ledger
    from engine.play_log import trim
    plays = [{"possession": "home", "snap_possession": "home", "play_type": "lateral_chain",
              "result": "touchdown", "laterals": 2, "home_score": 9, "away_score": 0}]
    full = scoring_ledger(plays, {"home": 9, "away": 0})
    trimmed = scoring_ledger(trim({"play_by_play": plays})["play_by_play"], {"home": 9, "away": 0})
    assert full["home"]["points"]["lateral_td"] == trimmed["home"]["points"]["lateral_td"] == 9


def test_offensive_linemen_are_not_defensive_award_candidates():
    from engine import awards
    assert awards._pos_group("Offensive Line") == "off_line"
    assert awards._pos_group("Defensive Line") == "lineman"
    assert "off_line" not in awards.DEFENSIVE_GROUPS
    # A blocker with a handful of snaps used to score as a star defender.
    ol = {"games": 12, "blocks": 60, "pancakes": 4, "offensive_snaps": 3, "tackles": 7}
    dl = {"games": 12, "tackles": 160, "sacks": 20, "tfl": 20, "hurries": 30}
    assert awards._stat_score_for_group(dl, "lineman") > 50
    assert "TKL" in awards._format_stat_line(dl, "lineman")
    assert "BLK" in awards._format_stat_line(ol, "off_line")


def test_best_kicker_line_shows_kicks():
    from engine import awards
    stats = {"games": 10, "kick_made": 30, "kick_att": 40, "kick_passes_thrown": 150}
    assert "30/40 kicks" in awards._format_stat_line(stats, "kicker")
    import inspect
    assert 'group="kicker"' in inspect.getsource(awards)


def test_award_badges_cover_every_group():
    from jinja2 import Environment, FileSystemLoader
    env = Environment(loader=FileSystemLoader("stats_site/templates"))
    src = env.loader.get_source(env, "college/awards.html")[0]
    for key in ("keeper_tackles", "kick_deflections", "kpr", "kick_att", "blocks",
                "def_ints", "marks", "kick_pass_receiving_yards"):
        assert f"ss.get('{key}')" in src, key


def test_delta_headers_are_not_escaped_entities():
    src = open("stats_site/templates/college/team_stats.html").read()
    assert "pg.th('&Delta;" not in src and "pg.th('Δ YDS'" in src


def test_keepers_carry_no_wpa():
    import random
    from pathlib import Path
    from engine.game_engine import ViperballEngine, load_team_from_json
    paths = sorted(Path("data/teams").glob("*.json"))[:2]
    random.seed(4)
    home = load_team_from_json(str(paths[0]), fresh=True)
    away = load_team_from_json(str(paths[1]), fresh=True)
    r = ViperballEngine(home, away, seed=9).simulate_game()
    keepers = [p for side in ("home", "away") for p in r["player_stats"][side]
               if p.get("position") == "Keeper"]
    assert keepers and all(abs(p.get("wpa", 0)) < 1e-9 for p in keepers)
    others = [p for side in ("home", "away") for p in r["player_stats"][side]
              if p.get("position") != "Keeper" and p.get("wpa")]
    assert others


def test_keeper_awards_use_kpr_and_era_only():
    from engine import awards
    base = {"games": 10, "coverage_snaps": 400, "keeper_tackles": 30}
    assert (awards._stat_score_for_group({**base, "wpa": -20}, "keeper_def")
            == awards._stat_score_for_group({**base, "wpa": 20}, "keeper_def"))


def test_best_lateral_specialist_is_retired():
    import inspect
    from engine import awards
    assert '"Best Lateral Specialist"' not in inspect.getsource(awards)


def test_wide_monitors_carry_no_wpa_either():
    from types import SimpleNamespace
    from engine.game_engine import NO_WPA_POSITIONS, _no_wpa
    assert set(NO_WPA_POSITIONS) == {"Keeper", "Wide Monitor"}
    assert _no_wpa(SimpleNamespace(position="Wide Monitor"))
    assert not _no_wpa(SimpleNamespace(position="Rover"))


def test_keeper_coverage_stat_is_called_pac():
    import inspect
    from engine import awards
    stats = {"games": 10, "coverage_snaps": 400, "points_allowed_in_coverage": 60}
    assert awards._compute_keeper_pac(stats) == 1.35
    assert "PAC" in awards._format_stat_line(stats, "keeper_def")
    assert "ERA" not in awards._format_stat_line(stats, "keeper_def")
    assert "keeper_pac" in awards._build_season_stats_dict(stats, "keeper_def")
    for path in ("stats_site/templates/college/player.html", "stats_site/templates/pro/player.html",
                 "stats_site/templates/college/awards.html"):
        assert "ERA" not in open(path).read(), path
