"""Weekly honors from the week's completed box scores, not roster ratings."""
from collections import defaultdict

from engine.kick_pass_stats import with_split


def _prestige(season, name):
    # Use program reputation, never a roster-rating estimate.
    prestige = (getattr(season, "team_prestige", None) or {}).get(name)
    if prestige is None:
        prestige = getattr(season.teams.get(name), "prestige", 50)
    return max(0.0, min(100.0, float(prestige if prestige is not None else 50)))


def _player_performance(box):
    """Comparable impact points for ball carriers, kickers and defenders."""
    p = with_split(box)
    n = lambda k: p.get(k, 0) or 0
    interceptions = p.get("def_ints")
    if interceptions is None:
        interceptions = n("kick_pass_ints") + n("lateral_ints")
    kicking = (5 * n("dk_made") + 3 * n("pk_made") + 5 * n("free_kicks_made")
               if "dk_made" in p or "pk_made" in p else 4 * n("kick_made"))
    # Passing and receiving are different contributions. Scrimmage yards
    # already include receiving/lateral yards; don't add those twice.
    score = (
        n("yards") * .3 + n("tds") * 25
        + n("kick_pass_yards") * .25 + n("kick_pass_tds") * 20
        - n("kick_pass_interceptions_thrown") * 15 - n("fumbles") * 10
        + n("tackles") * 3 + n("sacks") * 12 + n("tfl") * 5
        + n("hurries") * 2 + n("run_stuffs") * 3 + interceptions * 18
        + n("kick_deflections") * 5 + n("keeper_bells") * 8
        + n("marks") * 4 + n("discounts") * 20
        + n("blocks") * 2 + n("pancakes") * 5
        + (n("kick_return_yards") + n("punt_return_yards")) * .3
        - n("muffs") * 8 + kicking * 3
        + n("conversions") * 12 + n("stops") * 20
    )
    line = []
    for value, label in (
        (n("yards"), "yds"), (n("tds"), "TD"), (n("kick_pass_yards"), "KP yds"),
        (n("kick_pass_tds"), "KP TD"), (kicking, "kicking pts"),
        (n("tackles"), "TKL"), (n("sacks"), "sacks"), (n("tfl"), "TFL"),
        (interceptions, "INT"), (n("run_stuffs"), "stuffs"),
        (n("keeper_bells"), "bells"), (n("kick_deflections"), "DEFL"),
        (n("blocks"), "BLK"), (n("pancakes"), "PAN"),
        (n("kick_return_yards") + n("punt_return_yards"), "return yds"),
        (n("discounts"), "discounts"), (n("conversions"), "conversions"),
        (n("stops"), "stops"),
    ):
        if value:
            line.append(f"{value:g} {label}")
    return score, ", ".join(line)


def weekly_honors(season, week, games):
    """Independent national and conference selections for a finished week.

    Actual game production dominates. A win and opponent reputation can
    break close calls; past awards never reduce a player's score.
    """
    players = defaultdict(lambda: [0.0, [], ""])
    coaches = []
    for game in games:
        if not game.completed:
            continue
        fr = game.full_result or {}
        for side, name, opp, pf, pa in (
            ("home", game.home_team, game.away_team, game.home_score, game.away_score),
            ("away", game.away_team, game.home_team, game.away_score, game.home_score),
        ):
            if name not in season.teams:
                continue
            # Total context adjustment is small: prestige +/-1.5% for the
            # program, opponent +/-2.5%, and a win +3%.
            context = ((.985 + .0003 * _prestige(season, name))
                       * (.975 + .0005 * _prestige(season, opp))
                       * (1.03 if pf > pa else 1.0))
            for p in fr.get("player_stats", {}).get(side, []):
                if not p.get("name"):
                    continue
                raw, line = _player_performance(p)
                row = players[(name, p["name"])]
                row[0] += raw * context
                if line:
                    row[1].append(line)
                row[2] = p.get("position") or row[2]
            if pf > pa:
                # Winning against a more prestigious opponent matters;
                # cap blowout credit so running up scores is not the goal.
                margin = pf - pa
                score = min(35, margin) + max(0, _prestige(season, opp) - _prestige(season, name)) * .5
                staff = (getattr(season, "coaching_staffs", None) or {}).get(name, {})
                coach = staff.get("head_coach")
                display = getattr(coach, "full_name", "") or name
                if display != name:
                    display = f"{display} ({name})"
                coaches.append((score, name, display, "Coach", f"W {pf:g}-{pa:g} vs {opp}"))
    candidates = [(v[0], team, name, v[2], "; ".join(v[1]))
                  for (team, name), v in players.items() if v[0] > 0 and v[1]]
    awards = []
    for kind, pool in (("Player", candidates), ("Coach", coaches)):
        ranked = sorted(pool, key=lambda x: (-x[0], x[1], x[2]))
        if not ranked:
            continue

        def add(prefix, row):
            _, team, name, position, line = row
            awards.append(dict(week=week, award=f"{prefix} {kind} of the Week",
                               player_name=name, team_name=team, position=position,
                               stat_line=line))

        add("National", ranked[0])
        winners = {}
        for row in ranked:
            conf = season.team_conferences.get(row[1], "")
            if conf and conf not in winners:
                winners[conf] = row
        for conf in sorted(winners):
            add(conf, winners[conf])
    return awards
