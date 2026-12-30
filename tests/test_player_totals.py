"""Player production and workload across game, season and agent views."""
import json
from types import SimpleNamespace

from stats_site import league_data
from stats_site.agent_digest import _player_leaders
from stats_site.analytics_portal import player_compare
from stats_site.player_stats import add_box, finish_totals, new_totals, player_box


def test_two_way_box_counts_each_yard_and_interception_once():
    row = dict(rushing_yards=35, lateral_yards=16, kick_pass_receiving_yards=79,
               kick_pass_receiving_tds=2, kick_pass_receptions=4, punt_return_yards=12,
               kick_return_yards=8, conversions=3, stops=1, lateral_ints=1, kick_pass_ints=2,
               dk_made=1, pk_made=3, free_kicks_made=1, sacks=4, hurries=3)
    box = player_box(row)
    assert "series_plays" not in row
    assert box["all_purpose_yards"] == 134
    assert box["series_plays"] == 4
    assert box["def_ints"] == 3
    assert box["kicking_points"] == 19
    assert box["pressures"] == 7


def test_digest_shows_kick_passing_and_defense_even_without_scrimmage_yards():
    players = []
    for row in (
        dict(name="Summer Hart", tag="ZB", kick_passes_thrown=32, kick_passes_completed=16,
             kick_pass_yards=302, kick_pass_tds=4, kick_pass_interceptions_thrown=2),
        dict(name="Elsa Kerr", tag="DL", tackles=16, sacks=4, hurries=3),
    ):
        t = new_totals()
        add_box(t, player_box(row))
        finish_totals(t, 1)
        players.append(dict(t, name=row["name"], tag=row["tag"], games_played=1, team="Harvard"))
    digest = "\n".join(_player_leaders(players))
    assert "Summer Hart | Harvard | ZB | 1 | 302 | 16 | 32 | 50.0 | 9.4 | 4 | 2" in digest
    assert "Elsa Kerr | Harvard | DL | 1 | 4 | 3 | 7" in digest
    assert "#### Rushing" not in digest


def test_agent_uses_only_completed_weeks_and_never_averages_a_rate_twice():
    def game(week, yards, attempts):
        p = dict(player_id="1", name="A", position="Zeroback", kick_passes_thrown=attempts,
                 kick_pass_yards=yards, conversions=week)
        return SimpleNamespace(completed=True, week=week, home_team="X", away_team="Y",
                               full_result={"player_stats": {"home": [p]}})

    season = SimpleNamespace(schedule=[game(1, 40, 2), game(2, 60, 8)], playoff_bracket=[], bowl_games=[])
    assert league_data.season_totals(season, 1)["1"]["kick_pass_yards_per_attempt"] == 20
    assert league_data.leaders(season, "kick_pass_yards_per_attempt", per_game=True)[0]["value"] == 10
    leader = league_data.leaders(season, "series_plays", per_game=True)[0]
    assert leader["value"] == 1.5
    assert leader["season_stats"] == dict(series_plays=3, conversions=3, stops=0, series_plays_per_game=1.5)
    first = league_data.leaders(season, "kick_pass_yards", through_week=1)[0]
    assert first["season_stats"]["kick_passes_thrown"] == 2
    assert league_data.leaders(season, "yards_per_carry") == []


def test_peer_rates_require_attempts_and_count_ties_at_the_midpoint():
    players = [dict(name=str(i), position="Zeroback", team="X", games_played=1,
                    kick_passes_thrown=att, kick_pass_yards_per_attempt=avg)
               for i, (att, avg) in enumerate([(10, 6), (20, 6), (30, 6), (1, 55)])]
    selected = [json.dumps(["X", n], separators=(",", ":")) for n in ("0", "3")]
    rows = player_compare(players, selected)
    a, b = next(r["values"] for r in rows if r["metric"] == "Yards/attempt")
    assert a["percentile"] == 50 and a["peers"] == 3
    assert b["value"] is None and b["percentile"] is None
