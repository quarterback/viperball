"""College player totals shared by the stats site, exports and MCP."""
from engine.front_ratings import disruption_score
from engine.kick_pass_stats import with_split

#: Box score fields summed into season totals.
SUM_FIELDS = ("touches", "rush_carries", "yards", "rushing_yards", "rushing_tds", "lateral_yards", "tds",
              "all_purpose_yards", "fumbles", "laterals_thrown", "lateral_receptions", "lateral_tds",
              "kick_att", "kick_made", "pk_att", "pk_made", "dk_att", "dk_made", "keeper_bells",
              "kick_returns", "kick_return_yards", "kick_return_tds", "punt_returns", "punt_return_yards",
              "punt_return_tds", "kick_passes_thrown", "kick_passes_completed", "kick_pass_yards",
              "kick_pass_tds", "kick_pass_receptions", "kick_pass_receiving_yards", "kick_pass_receiving_tds",
              "kick_pass_interceptions_thrown", "tackles", "tfl", "run_stuffs", "sacks", "hurries",
              "blocks", "pancakes", "def_ints", "kick_pass_ints", "lateral_ints", "int_return_tds",
              "discounts", "free_kicks_attempted", "free_kicks_made", "offensive_snaps",
              "defensive_snaps", "wpa", "vpa",
              "lateral_assists", "muffs", "st_tackles", "keeper_tackles", "kick_deflections",
              "coverage_snaps", "keeper_return_yards", "points_allowed_in_coverage",
              "completions_allowed_in_coverage", "plays_involved", "conversions", "stops",
              "marks", "def_yards_saved", "block_yards", "disruption", "pressures",
              "series_plays", "kicking_points")


def player_box(row):
    """Derive player totals once from the box score."""
    box = with_split(row)

    def count(key):
        return box.get(key) or 0

    box.setdefault("def_ints", count("kick_pass_ints") + count("lateral_ints"))
    # Lateral yards already count as rushing yards.
    box.setdefault("all_purpose_yards", count("rushing_yards") + count("kick_pass_receiving_yards")
                   + count("kick_return_yards") + count("punt_return_yards"))
    box["series_plays"] = count("conversions") + count("stops")
    box["pressures"] = count("sacks") + count("hurries")
    box["kicking_points"] = 5 * (count("dk_made") + count("free_kicks_made")) + 3 * count("pk_made")
    # Run stuffs and tackles for loss can overlap within a game.
    box["disruption"] = disruption_score(box)
    return box


def new_totals():
    return dict.fromkeys(SUM_FIELDS, 0)


def add_box(totals, box):
    for key in SUM_FIELDS:
        value = box.get(key)
        if type(value) in (int, float):
            totals[key] += value


def finish_totals(t, games):
    """Compute rates from season counts so shorter games count proportionally."""
    for key in ("yards", "rushing_yards", "lateral_yards", "kick_pass_yards", "kick_pass_receiving_yards",
                "kick_return_yards", "punt_return_yards", "keeper_return_yards", "all_purpose_yards"):
        t[key] = round(t[key])
    t["total_return_yards"] = t["kick_return_yards"] + t["punt_return_yards"]
    for key, numerator, denominator in (
        ("yards_per_carry", "rushing_yards", "rush_carries"),
        ("kick_pass_yards_per_attempt", "kick_pass_yards", "kick_passes_thrown"),
        ("yards_per_catch", "kick_pass_receiving_yards", "kick_pass_receptions"),
    ):
        t[key] = round(t[numerator] / t[denominator], 1) if t[denominator] else None
    t["yards_per_touch"] = round(t["yards"] / max(1, t["touches"]), 1)
    t["kick_pct"] = round(t["kick_made"] / max(1, t["kick_att"]) * 100, 1)
    t["kp_pct"] = round(t["kick_passes_completed"] / max(1, t["kick_passes_thrown"]) * 100, 1)
    t["kick_return_avg"] = round(t["kick_return_yards"] / max(1, t["kick_returns"]), 1)
    t["punt_return_avg"] = round(t["punt_return_yards"] / max(1, t["punt_returns"]), 1)
    t["wpa_per_play"] = round(t["wpa"] / max(1, t["plays_involved"]), 3)
    t["disruption_per_game"] = round(t["disruption"] / max(1, games), 1)
    t["series_plays_per_game"] = round(t["series_plays"] / max(1, games), 1)
    for key in ("def_yards_saved", "block_yards", "disruption"):
        t[key] = round(t[key], 1)
    for key in ("wpa", "vpa"):
        t[key] = round(t[key], 3)


# The first field sets the order in each digest table and analytics shortcut.
GROUPS = {
    "Rushing": [("rushing_yards", "Rush yds"), ("rush_carries", "Carries"),
                ("yards_per_carry", "Yds/carry"), ("rushing_tds", "Rush TD"), ("fumbles", "Fumbles")],
    "Receiving": [("kick_pass_receiving_yards", "Rec yds"), ("kick_pass_receptions", "Catches"),
                  ("yards_per_catch", "Yds/catch"), ("kick_pass_receiving_tds", "Rec TD")],
    "Kick passing": [("kick_pass_yards", "KP yds"), ("kick_passes_completed", "Comp"),
                     ("kick_passes_thrown", "Att"), ("kp_pct", "Comp %"),
                     ("kick_pass_yards_per_attempt", "Yds/att"), ("kick_pass_tds", "KP TD"),
                     ("kick_pass_interceptions_thrown", "KP INT")],
    "Kicking": [("kicking_points", "Kick pts"), ("dk_made", "Snap made"), ("dk_att", "Snap att"),
                ("pk_made", "Place made"), ("pk_att", "Place att"),
                ("free_kicks_made", "Free made"), ("free_kicks_attempted", "Free att")],
    "All purpose yards": [("all_purpose_yards", "APY"), ("rushing_yards", "Rush yds"),
                          ("kick_pass_receiving_yards", "Rec yds"), ("total_return_yards", "Return yds")],
    "Series plays": [("series_plays", "Series plays"), ("conversions", "Conversions"), ("stops", "Stops"),
                     ("series_plays_per_game", "Series plays/game")],
    "Tackles": [("tackles", "Tackles"), ("tfl", "TFL"), ("run_stuffs", "Stuffs"),
                ("stops", "Stops"), ("defensive_snaps", "Def snaps")],
    "Sacks": [("sacks", "Sacks"), ("hurries", "Hurries"), ("pressures", "Pressures"),
              ("defensive_snaps", "Def snaps")],
    "Interceptions": [("def_ints", "INT"), ("kick_pass_ints", "Kick pass INT"),
                      ("lateral_ints", "Lateral INT"), ("discounts", "Discounts")],
    "Disruption": [("disruption", "Disruption"), ("disruption_per_game", "Disruption/game"),
                   ("tackles", "Tackles"), ("tfl", "TFL"), ("run_stuffs", "Stuffs"),
                   ("sacks", "Sacks"), ("hurries", "Hurries"), ("def_ints", "INT"),
                   ("kick_deflections", "Deflections"), ("keeper_bells", "Bells")],
    "Blocking": [("blocks", "Blocks"), ("pancakes", "Pancakes"), ("offensive_snaps", "Off snaps"),
                 ("block_yards_above_avg", "Block yds")],
    "Returns": [("total_return_yards", "Return yds"), ("kick_returns", "KR"),
                ("kick_return_yards", "KR yds"), ("punt_returns", "PR"), ("punt_return_yards", "PR yds")],
}
PLAYER_COLUMNS = {"name": "Player", "team": "Team", "tag": "Pos", "games_played": "G"}
for fields in GROUPS.values():
    PLAYER_COLUMNS.update(fields)
PLAYER_COLUMNS.update({"def_yards_above_avg": "Yds saved", "touches": "Touches", "yards": "Yds",
                       "yards_per_touch": "Y/T", "tds": "TD", "kick_att": "Kick att", "kick_made": "Kick made"})
