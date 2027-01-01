"""What every open award weighs, in one place.

An open award is one any position or any class can win: the Persephone
Award, the outlets' players of the year, the defensive awards. These
numbers exist because of what the 2026 season showed (Ron, January 1, 2027).

1. Zerobacks won nearly everything. A kick-pass yard counted 0.35 to 0.45
   against 0.40 for a yard gained with the ball, so the player who
   distributes the ball out-scored the players who gain the yards. In a
   test season 24 of the top 25 player of the year candidates were
   Zerobacks. At 0.16 and 8 the top 25 was eight Slotbacks, six Zerobacks,
   four Halfbacks, four Wingbacks and three Vipers.
2. Series plays (conversions and stops) only broke ties. Six downs to make
   twenty yards is the heart of the game, so they now count in the score.
3. Freshmen were weighed the same as seniors. A freshman now has to be
   clearly better to win an open award, the way voters treat them.

Awards for one position or one class use their own scores and are not
changed by the kick-pass weights. A class factor applied to a field of
freshmen only changes nothing, since it is the same for all of them.
"""

# The awards are meant to disagree (Ron). Each one weighs the same season its
# own way, so they are not given one shared correction.
#
#   kp_yard, kp_td  a yard and a touchdown thrown by kick pass, against 0.40
#                   and 18 for ones made with the ball. They were 0.35 to
#                   0.45 and 14 to 15 everywhere.
#   series          points for each conversion or stop, per game
#   two_way         bonus for mattering on both sides of the ball
#   games_floor     a season shorter than this is scored as if it were this
#                   long, so nine hot games do not lap twelve good ones
VOTERS = {
    # The sport's own award: who moves the chains and plays both ways.
    "persephone": {"kp_yard": 0.16, "kp_td": 8, "series": 1.5, "two_way": 1.08, "games_floor": 10},
    # The traditional ballot. Still leans to the Zeroback and the box score,
    # and a player who caught fire for nine games can still win it.
    "ap": {"kp_yard": 0.24, "kp_td": 13, "series": 0.0, "two_way": 1.0, "games_floor": 0},
    # Numbers first, over a whole season.
    "upi": {"kp_yard": 0.18, "kp_td": 12, "series": 1.0, "two_way": 1.04, "games_floor": 10},
    # Drama: the postseason counts double there already, so no floor.
    "tsn": {"kp_yard": 0.16, "kp_td": 8, "series": 1.0, "two_way": 1.06, "games_floor": 0},
}

TWO_WAY_TACKLES = 25      # an offensive player with this many tackles (12 was three in ten of them)
TWO_WAY_YARDS = 150       # a defender with this many yards gained

# A yard a blocker moved the line, for the offensive line and the Concierge.
BLOCK_YARD = 0.4

# Every voter: a freshman needs to be about an eighth better than a junior.
CLASS_FACTOR = {"Freshman": 0.88, "Sophomore": 0.95}


def kp_yard(voter: str) -> float:
    return VOTERS[voter]["kp_yard"]


def kp_td(voter: str) -> float:
    return VOTERS[voter]["kp_td"]


def class_factor(stats: dict) -> float:
    return CLASS_FACTOR.get(str((stats or {}).get("year_in_school") or ""), 1.0)


def open_award(raw: float, stats: dict, voter: str = "persephone", defensive: bool = False) -> float:
    """A per-game score as one voter sees it: series plays, two-way play,
    a short season and class year."""
    v = VOTERS[voter]
    games = max(1, stats.get("games", 1) or 1)
    plays = (stats.get("conversions", 0) or 0) + (stats.get("stops", 0) or 0)
    score = raw + plays * v["series"] / games
    if defensive:
        both = (stats.get("yards", 0) or 0) >= TWO_WAY_YARDS
    else:
        both = (stats.get("tackles", 0) or 0) >= TWO_WAY_TACKLES
    if both:
        score *= v["two_way"]
    if v["games_floor"]:
        score *= games / max(v["games_floor"], games)
    return score * class_factor(stats)


def stamp_class_years(teams: dict, stats_by_team: dict) -> None:
    """Write each player's class year into her season stats, so a score can
    read it. `stats_by_team` is {team: {player name: stats}}."""
    for team_name, team in (teams or {}).items():
        rows = stats_by_team.get(team_name) or {}
        for p in getattr(team, "players", []) or []:
            st = rows.get(p.name)
            if st is not None:
                st["year_in_school"] = getattr(p, "year", "") or ""
