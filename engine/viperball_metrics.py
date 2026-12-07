"""
VIPERBALL ANALYTICS ENGINE
Fan-friendly metrics modeled after real sports analytics concepts.

Metrics fans already know, adapted for Viperball:
  - WPA  (Win Probability Added) — from baseball/NFL. How much did each
    play shift the win probability? Calculated in epa.py.
  - WAR  (Wins Above Replacement) — from baseball. How valuable is this
    player compared to a replacement-level player at their position?
  - ZBR  (Zeroback Rating) — like QBR for quarterbacks. Composite rating
    for the Zeroback based on lateral accuracy, yards, TDs, turnovers.
  - VPR  (Viper Rating) — position-specific composite for the Viper.
  - PPD  (Points Per Drive) — scoring efficiency. How many points does
    this team score per offensive possession?
  - TO+/- (Turnover Margin) — turnovers forced minus turnovers lost.
  - Lateral % — lateral chain completion rate.
  - Conversion % — 3rd-or-later down conversion rate.
  - Team Rating — composite 0-100 rating, like ESPN's SP+ or Madden ratings.
"""

import math
import random
from typing import List, Dict, Optional


# ═══════════════════════════════════════════════════════════════
# TEAM-LEVEL METRICS
# ═══════════════════════════════════════════════════════════════

def calculate_ppd(drives: List[Dict], team: str) -> float:
    """Actual points scored during own offensive possessions per drive.

    Prefer audited offensive points from the play ledger, excluding bells,
    safeties and return touchdowns. Older exports with post-drive score
    snapshots use the previous possession-based approximation.
    Older archived drives with no score snapshots retain the historical
    approximate fallback and should not be interpreted as exact.
    """
    team_drives = [d for d in drives if d.get("team") == team]
    if not team_drives:
        return 0.0
    if all(d.get("offensive_points") is not None for d in team_drives):
        return round(sum(d["offensive_points"] for d in team_drives) / len(team_drives), 2)
    if all(d.get("home_score_after") is not None and
           d.get("away_score_after") is not None for d in drives):
        prev = {"home": 0.0, "away": 0.0}
        points = 0.0
        for drive in drives:
            cur = {side: float(drive[side + "_score_after"])
                   for side in ("home", "away")}
            if drive.get("team") == team:
                # Bells on a defensive play are not offensive PPD.
                points += max(0.0, cur[team] - prev[team])
            prev = cur
        return round(points / len(team_drives), 2)

    # Historical exports lack drive scoreboard snapshots.
    tds = sum(d.get("result") == "touchdown" for d in team_drives)
    kicks = sum(d.get("result") == "successful_kick" for d in team_drives)
    pindowns = sum(d.get("result") == "pindown" for d in team_drives)
    safeties = sum(d.get("result") == "safety" for d in team_drives)
    return round((9 * tds + 4.2 * kicks + pindowns + 2 * safeties) /
                 len(team_drives), 2)


def calculate_conversion_pct(plays: List[Dict], team: str) -> float:
    """Conversion % on 3rd-or-later downs.

    A fan says: "They converted 55% of their pressure downs."
    Like 3rd-down conversion % in football — everyone understands this.

    Elite: 55%+  |  Good: 45-55%  |  Average: 35-45%  |  Poor: <35%
    """
    team_plays = [p for p in plays if p.get("possession") == team]
    pressure_plays = [p for p in team_plays if p.get("down", 1) >= 3]

    if not pressure_plays:
        return 50.0

    conversions = sum(
        1 for p in pressure_plays
        if p.get("result") in ["first_down", "touchdown", "successful_kick", "punt_return_td"]
    )

    return round((conversions / len(pressure_plays)) * 100, 1)


def calculate_conversion_by_field_zone(plays: List[Dict], team: str) -> Dict:
    """Late-down conversion rates split by field position zone.

    This is the missing analytical layer: two teams can both convert 53%
    on 5th down, but one does it from midfield and the other from their
    own 15. Those are fundamentally different performances.

    Zones (from the team's own perspective):
      - 'own_deep'  (1-25):  backed up, hostile territory
      - 'own_half'  (26-50): own side, manageable
      - 'opp_half'  (51-75): opponent's side (Opp 49-25), scoring range approaches
      - 'opp_deep'  (76-99): red zone / scoring position (Opp 24-1)

    Returns per-zone conversion rates for downs 4, 5, and 6.
    """
    team_plays = [p for p in plays if p.get("possession") == team]

    zones = {
        "own_deep": (1, 25),
        "own_half": (26, 50),
        "opp_half": (51, 75),
        "opp_deep": (76, 99),
    }

    results = {}
    for zone_name, (lo, hi) in zones.items():
        zone_results = {}
        for down in (4, 5, 6):
            attempts = [
                p for p in team_plays
                if p.get("down") == down
                and lo <= p.get("field_position", 0) <= hi
            ]
            conversions = sum(
                1 for p in attempts
                if p.get("result") in [
                    "first_down", "touchdown", "successful_kick",
                    "punt_return_td",
                ]
            )
            att_count = len(attempts)
            pct = round((conversions / att_count) * 100, 1) if att_count else 0.0
            zone_results[f"d{down}_att"] = att_count
            zone_results[f"d{down}_conv"] = conversions
            zone_results[f"d{down}_pct"] = pct
        results[zone_name] = zone_results

    return results


def calculate_delta_profile(plays: List[Dict], drives: List[Dict],
                            team: str, game_stats: Optional[Dict] = None) -> Dict:
    """Report the restart field-position cost, not the teams' yardage gap.

    Positive Delta Yards means a team was pushed backwards by the
    score-dependent restart. Negative means it received an advantage.
    Only drives with an observed restart delta enter PK/PP buckets;
    no restart after the last score can be assigned to an unplayed drive.
    """
    team_drives = [d for d in drives if d.get("team") == team]
    opp_drives = [d for d in drives if d.get("team") != team]
    delta = (game_stats or {}).get("delta_yards")
    if delta is None:
        delta = sum(d.get("delta_cost", 0) for d in team_drives)
    pk = [d for d in team_drives if d.get("delta_cost", 0) > 0]
    pp = [d for d in team_drives if d.get("delta_cost", 0) < 0]
    neutral = [d for d in team_drives if d.get("delta_cost", 0) == 0]
    def rates(ds):
        total = len(ds)
        scores = sum(d.get("result") in ("touchdown", "successful_kick")
                     for d in ds)
        kills = sum(d.get("result") in ("turnover_on_downs", "punt")
                    and (d.get("yards") or 0) <= 5 for d in ds)
        return {"drives": total, "scores": scores, "kills": kills,
                "score_rate": round(100 * scores / total, 1) if total else None}
    return {
        "delta_yds": delta,  # legacy name, now correct definition
        "delta_yards": delta,
        "net_yards_advantage": sum(p.get("yards") or 0 for p in plays
                                    if (p.get("snap_possession") or p.get("possession")) == team)
                                - sum(p.get("yards") or 0 for p in plays
                                      if (p.get("snap_possession") or p.get("possession")) != team),
        "delta_drives": len(team_drives) - len(opp_drives),
        "delta_scores": rates(team_drives)["scores"] - rates(opp_drives)["scores"],
        "penalty_kill": rates(pk),
        "power_play": rates(pp),
        "neutral": rates(neutral),
        "team_kill_pct": round(100 * rates(team_drives)["kills"] / len(team_drives), 1) if team_drives else 0.0,
        "opp_kill_pct": round(100 * rates(opp_drives)["kills"] / len(opp_drives), 1) if opp_drives else 0.0,
        "team_drives": len(team_drives), "opp_drives": len(opp_drives),
    }


def calculate_lateral_pct(plays: List[Dict], team: str) -> float:
    """Lateral chain completion rate (Lateral %).

    A fan says: "They completed 78% of their lateral chains."
    Viperball-specific, but expressed the same way as completion % in football.

    Elite: 80%+  |  Good: 65-80%  |  Average: 50-65%  |  Poor: <50%
    """
    team_plays = [p for p in plays
                  if (p.get("snap_possession") or p.get("possession")) == team]
    lateral_plays = [p for p in team_plays if (p.get("laterals") or 0) > 0]

    if not lateral_plays:
        return 0.0

    # Same definition as the box score's Lateral Efficiency.
    successful = sum(
        1 for p in lateral_plays
        if not p.get("fumble")
        and p.get("result") not in ("lateral_intercepted", "int_return_td",
                                    "interception_mark")
    )

    return round((successful / len(lateral_plays)) * 100, 1)


def calculate_explosive_plays(plays: List[Dict], team: str) -> int:
    """Count of plays gaining 15+ yards (Explosive Plays).

    A fan says: "They had 8 explosive plays."
    Universal concept — ESPN uses this exact stat.
    """
    team_plays = [p for p in plays if p.get("possession") == team]
    return sum(1 for p in team_plays if (p.get("yards", p.get("yards_gained", 0)) or 0) >= 15)


def calculate_to_margin(plays: List[Dict], team: str) -> int:
    """Turnovers forced minus lost, attributed to the team at the snap.

    Kick-pass and lateral interceptions, including discounts and marks, count once.
    Safeties are points, not turnovers in this measure.
    """
    results = {
        "fumble", "turnover_on_downs", "kick_pass_intercepted",
        "lateral_intercepted", "int_return_td", "interception_mark",
    }
    lost = 0
    forced = 0
    for play in plays:
        if play.get("result") not in results:
            continue
        offense = play.get("snap_possession") or play.get("possession")
        if offense == team:
            lost += 1
        elif offense in ("home", "away"):
            forced += 1
    return forced - lost


def calculate_avg_start(plays: List[Dict], team: str) -> float:
    """Average starting field position (yard line).

    A fan says: "They started drives at their own 32 on average."
    """
    team_plays = [p for p in plays if p.get("possession") == team]
    if not team_plays:
        return 25.0

    # Use first play of each drive sequence
    drive_starts = []
    prev_poss = None
    for p in plays:
        if p.get("possession") == team and prev_poss != team:
            drive_starts.append(p.get("field_position", 25))
        prev_poss = p.get("possession")

    if not drive_starts:
        return 25.0

    return round(sum(drive_starts) / len(drive_starts), 1)


def calculate_kick_stats(plays: List[Dict], team: str) -> Dict:
    """Kicking game breakdown.

    Returns DK% (drop kick success rate), PK% (place kick success rate),
    and punt average. All concepts fans understand from football.
    """
    team_plays = [p for p in plays if p.get("possession") == team]
    kick_plays = [
        p for p in team_plays
        if p.get("play_type") in ["punt", "drop_kick", "place_kick"]
    ]

    dk_plays = [p for p in kick_plays if p.get("play_type") == "drop_kick"]
    pk_plays = [p for p in kick_plays if p.get("play_type") == "place_kick"]
    punts = [p for p in kick_plays if p.get("play_type") == "punt"]

    dk_made = sum(1 for p in dk_plays if p.get("result") == "successful_kick")
    pk_made = sum(1 for p in pk_plays if p.get("result") == "successful_kick")
    punt_avg = sum(abs(p.get("yards", p.get("yards_gained", 0))) for p in punts) / max(1, len(punts))

    return {
        "dk_att": len(dk_plays),
        "dk_made": dk_made,
        "dk_pct": round((dk_made / len(dk_plays) * 100) if dk_plays else 0.0, 1),
        "pk_att": len(pk_plays),
        "pk_made": pk_made,
        "pk_pct": round((pk_made / len(pk_plays) * 100) if pk_plays else 0.0, 1),
        "punt_avg": round(punt_avg, 1),
        "punts": len(punts),
    }


# ═══════════════════════════════════════════════════════════════
# TEAM RATING — Composite 0-100 (like SP+, FPI, or Madden rating)
# ═══════════════════════════════════════════════════════════════

def calculate_team_rating(metrics: Dict) -> float:
    """Team Rating: 0-100 composite score.

    Like ESPN's SP+, College Football Playoff rankings, or a Madden
    team overall. Single number capturing total team quality.

    Built from the fan-friendly sub-metrics, weighted by importance:
      - PPD (scoring) is king: 25%
      - Conversion % matters: 15%
      - TO margin is huge: 20%
      - Lateral game (Viperball's signature): 10%
      - Explosive plays: 10%
      - Kicking game: 10%
      - Field position: 10%
    """
    # Normalize each metric to a 0-100 contribution

    # PPD: 0-10 scale -> 0-100
    ppd_score = min(100, metrics.get("ppd", 3.0) * 10)

    # Conversion %: already 0-100
    conv_score = min(100, max(0, metrics.get("conversion_pct", 40.0)))

    # TO margin: typically -5 to +5 -> map to 0-100 (0 net = 50)
    to_margin = metrics.get("to_margin", 0)
    to_score = min(100, max(0, 50 + to_margin * 10))

    # Lateral %: already 0-100
    lat_score = min(100, max(0, metrics.get("lateral_pct", 50.0)))

    # Explosive plays: typically 0-15 per game -> normalize
    # 8 explosive plays = ~70 score, 12+ = ~100
    explosive = metrics.get("explosive_plays", 4)
    explosive_score = min(100, max(0, explosive * 8.5))

    # Kick game: composite of DK%, PK%, punt avg
    kick = metrics.get("kick_stats", {})
    dk_pct = kick.get("dk_pct", 50.0)
    pk_pct = kick.get("pk_pct", 50.0)
    punt_avg = kick.get("punt_avg", 35.0)
    # Punt avg 40+ is good, 30 is bad -> normalize
    punt_score = min(100, max(0, (punt_avg - 20) * 3.3))
    kick_score = (dk_pct * 0.4 + pk_pct * 0.3 + punt_score * 0.3)

    # Avg starting field position: own 20 = bad, own 40 = great
    avg_start = metrics.get("avg_start", 25.0)
    fp_score = min(100, max(0, (avg_start - 10) * 2.5))

    # Weighted composite
    team_rating = (
        ppd_score * 0.25 +
        conv_score * 0.15 +
        to_score * 0.20 +
        lat_score * 0.10 +
        explosive_score * 0.10 +
        kick_score * 0.10 +
        fp_score * 0.10
    )

    return round(team_rating, 1)


# ═══════════════════════════════════════════════════════════════
# SCORING PROFILE — How is this team scoring their points?
# ═══════════════════════════════════════════════════════════════

def calculate_scoring_profile(plays: List[Dict], drives: List[Dict],
                              team: str, game_stats: Optional[Dict] = None) -> Dict:
    """Score methods from the official post-play scoreboard.

    Bonus-possession conversions are a separate annotation: their points
    are already counted in TDs or scoring kicks. Unclassified points and
    score gaps stay visible instead of being attributed to invented plays.
    Historical games without score snapshots use a limited legacy fallback.
    """
    from .box_score_ledger import scoring_ledger

    team_plays = [p for p in plays if p.get("possession") == team]
    bonus_drives = [d for d in drives
                    if d.get("team") == team and d.get("bonus_drive")]
    bonus_scores = sum(1 for d in bonus_drives
                       if d.get("result") in ("touchdown", "successful_kick"))
    if game_stats:
        bonus_scores = game_stats.get("bonus_possession_scores", bonus_scores)

    # Score deltas include defensive points even when possession belongs
    # to the opposing team. They also handle bells awarded with TD returns.
    ledger = scoring_ledger(
        plays, {team: game_stats.get("official_score")}
        if game_stats and game_stats.get("official_score") is not None else None)
    if ledger is not None:
        row = ledger[team]
        count, points = row["counts"], row["points"]
        total = (game_stats or {}).get("official_score", row["score_from_plays"])
        total = float(total)
        def pct(value):
            return round(value / total * 100, 1) if total else 0.0
        return {
            "rush_tds": count["rush_td"], "lateral_tds": count["lateral_td"],
            "kp_tds": count["kp_td"], "return_tds": count["return_td"],
            "discounts": count["discount"], "free_kicks_made": count["free_kick"],
            "dk_made": count["dk"], "pk_made": count["pk"],
            "safeties": count["safety"], "pindowns": count["pindown"],
            "bells": count["bell"], "bonus_scores": bonus_scores,
            "rush_td_pts": points["rush_td"], "lateral_td_pts": points["lateral_td"],
            "kp_td_pts": points["kp_td"], "return_td_pts": points["return_td"],
            "discount_pts": points["discount"], "free_kick_pts": points["free_kick"],
            "dk_pts": points["dk"], "pk_pts": points["pk"],
            "safety_pts": points["safety"], "pindown_pts": points["pindown"],
            "bell_pts": points["bell"], "other_pts": points["other"],
            "other_scores": count["other"],
            "unrecorded_pts": row["unrecorded_points"],
            "score_consistent": row["score_consistent"],
            "total_pts": total,
            "rush_pct": pct(points["rush_td"]), "lateral_pct": pct(points["lateral_td"]),
            "kp_pct": pct(points["kp_td"]), "return_pct": pct(points["return_td"]),
            "discount_pct": pct(points["discount"]), "free_kick_pct": pct(points["free_kick"]),
            "dk_pct": pct(points["dk"]), "pk_pct": pct(points["pk"]),
            "snapkick_pct": pct(points["dk"] + points["pk"]),
            "safety_pct": pct(points["safety"]), "pindown_pct": pct(points["pindown"]),
            "bell_pct": pct(points["bell"]), "other_pct": pct(points["other"]),
            "bonus_pts": 0, "bonus_pct": 0,
            "return_kinds": dict(row.get("return_kinds", {})),
        }

    # Historical analytics fixtures may lack after-score snapshots.
    # Preserve their original scoring classes without treating a bonus
    # drive as an additional score.
    rush_tds = sum(1 for p in team_plays if p.get("result") == "touchdown"
                   and not p.get("laterals") and p.get("play_type") != "kick_pass")
    lateral_tds = sum(1 for p in team_plays if p.get("result") == "touchdown"
                      and p.get("laterals"))
    kp_tds = sum(1 for p in team_plays if p.get("result") == "touchdown"
                 and p.get("play_type") == "kick_pass")
    dk_made = sum(1 for p in team_plays if p.get("play_type") == "drop_kick"
                  and p.get("result") == "successful_kick")
    pk_made = sum(1 for p in team_plays if p.get("play_type") == "place_kick"
                  and p.get("result") == "successful_kick")
    return_tds = sum(1 for p in team_plays if p.get("result") in (
        "punt_return_td", "kick_return_td", "missed_dk_return_td"))
    discounts = sum(1 for p in team_plays if p.get("result") == "int_return_td")
    total = (9 * (rush_tds + lateral_tds + kp_tds + return_tds) + 6 * discounts
             + 5 * dk_made + 3 * pk_made)
    def pct(value):
        return round(value / total * 100, 1) if total else 0.0
    return {
        "rush_tds": rush_tds, "lateral_tds": lateral_tds, "kp_tds": kp_tds,
        "return_tds": return_tds, "dk_made": dk_made, "pk_made": pk_made,
        "discounts": discounts, "discount_pts": 6 * discounts,
        "discount_pct": pct(6 * discounts),
        "free_kicks_made": 0, "free_kick_pts": 0, "free_kick_pct": 0,
        "rush_td_pts": 9 * rush_tds, "lateral_td_pts": 9 * lateral_tds,
        "kp_td_pts": 9 * kp_tds, "return_td_pts": 9 * return_tds,
        "dk_pts": 5 * dk_made, "pk_pts": 3 * pk_made,
        "rush_pct": pct(9 * rush_tds), "lateral_pct": pct(9 * lateral_tds),
        "kp_pct": pct(9 * kp_tds), "return_pct": pct(9 * return_tds),
        "dk_pct": pct(5 * dk_made), "pk_pct": pct(3 * pk_made),
        "snapkick_pct": pct(5 * dk_made + 3 * pk_made),
        "bonus_scores": bonus_scores, "bonus_pts": 0, "bonus_pct": 0,
        "total_pts": total, "score_consistent": None,
        "unrecorded_pts": None, "other_pts": 0, "other_scores": 0,
        "safeties": 0, "pindowns": 0, "bells": 0,
        "safety_pct": 0, "pindown_pct": 0, "bell_pct": 0, "other_pct": 0,
    }


# ═══════════════════════════════════════════════════════════════
# DEFENSIVE IMPACT — The defense winning you extra offense
# ═══════════════════════════════════════════════════════════════

def calculate_defensive_impact(plays: List[Dict], drives: List[Dict],
                               team: str, game_stats: Optional[Dict] = None) -> Dict:
    """Defensive Impact — how much the defense generates for the offense.

    Viperball is the first sport where the defense can win you extra
    offense. An interception gives you a BONUS POSSESSION on top of
    the normal change of possession. This stat measures that impact.

    A fan says: "Their defense created 3 bonus possessions and they
    converted 2 of them — that's 14 points from the defense."

    Returns:
      - Bonus possessions earned (interceptions that triggered bonus)
      - Bonus conversion rate (% of bonus possessions that scored)
      - Bonus points (points scored on bonus drives)
      - Turnovers forced (total: fumbles + TOD + INTs)
      - Defensive stops (drives held without scoring)
    """
    # Bonus possession data from drives
    bonus_drives = [d for d in drives
                    if d.get("team") == team and d.get("bonus_drive")]
    bonus_count = len(bonus_drives)
    bonus_scores = sum(1 for d in bonus_drives
                       if d.get("result") in ("touchdown", "successful_kick"))
    bonus_yards = sum(d.get("yards", 0) for d in bonus_drives)
    bonus_conv_rate = round(bonus_scores / max(1, bonus_count) * 100, 1) if bonus_count else 0.0

    # Override with game_stats if available (more accurate)
    if game_stats:
        bonus_count = game_stats.get("bonus_possessions", bonus_count)
        bonus_scores = game_stats.get("bonus_possession_scores", bonus_scores)
        bonus_yards = game_stats.get("bonus_possession_yards", bonus_yards)
        bonus_conv_rate = round(bonus_scores / max(1, bonus_count) * 100, 1) if bonus_count else 0.0

    # There is no independently scored 7-point bonus. Actual points are
    # already credited to the TD, place-kick or snap-kick scoring event.
    bonus_pts = 0

    # Turnovers forced (opponent plays that resulted in turnovers)
    opponent_plays = [p for p in plays
                      if (p.get("snap_possession") or p.get("possession")) != team]
    fumbles_forced = sum(1 for p in opponent_plays if p.get("result") == "fumble")
    tod_forced = sum(1 for p in opponent_plays if p.get("result") == "turnover_on_downs")
    ints_forced = sum(1 for p in opponent_plays
                      if p.get("result") in ("kick_pass_intercepted", "lateral_intercepted",
                                             "int_return_td", "interception_mark"))
    total_turnovers_forced = fumbles_forced + tod_forced + ints_forced

    # Defensive stops: opponent drives that did NOT score
    opponent_drives = [d for d in drives if d.get("team") != team]
    opponent_scoring_drives = sum(1 for d in opponent_drives
                                  if d.get("result") in ("touchdown", "successful_kick"))
    defensive_stops = len(opponent_drives) - opponent_scoring_drives
    stop_rate = round(defensive_stops / max(1, len(opponent_drives)) * 100, 1)

    return {
        "bonus_possessions": bonus_count,
        "bonus_scores": bonus_scores,
        "bonus_yards": bonus_yards,
        "bonus_pts": bonus_pts,
        "bonus_conv_rate": bonus_conv_rate,
        "turnovers_forced": total_turnovers_forced,
        "fumbles_forced": fumbles_forced,
        "tod_forced": tod_forced,
        "ints_forced": ints_forced,
        "defensive_stops": defensive_stops,
        "stop_rate": stop_rate,
        "opponent_drives": len(opponent_drives),
    }


# ═══════════════════════════════════════════════════════════════
# COMPREHENSIVE GAME METRICS — replaces calculate_comprehensive_rating
# ═══════════════════════════════════════════════════════════════

def calculate_comprehensive_rating(plays: List[Dict], drives: List[Dict], team: str,
                                   game_stats: Optional[Dict] = None) -> Dict:
    """Calculate all fan-friendly metrics for one team in a game.

    Returns a dict with the new metric names. Also includes legacy
    key aliases so existing code doesn't break during migration.
    """
    ppd = calculate_ppd(drives, team)
    conv_pct = calculate_conversion_pct(plays, team)
    lat_pct = calculate_lateral_pct(plays, team)
    explosive = calculate_explosive_plays(plays, team)
    to_margin = calculate_to_margin(plays, team)
    avg_start = calculate_avg_start(plays, team)
    kick = calculate_kick_stats(plays, team)
    scoring = calculate_scoring_profile(plays, drives, team, game_stats)
    defense = calculate_defensive_impact(plays, drives, team, game_stats)

    # Field-position-conditioned conversion rates
    conv_by_zone = calculate_conversion_by_field_zone(plays, team)
    delta = calculate_delta_profile(plays, drives, team, game_stats)

    # Quarter-by-quarter scoring (tennis set analogy)
    quarter_scoring = calculate_quarter_scoring(plays, team)

    metrics = {
        # New fan-friendly metrics
        "ppd": ppd,
        "conversion_pct": conv_pct,
        "lateral_pct": lat_pct,
        "explosive_plays": explosive,
        "to_margin": to_margin,
        "avg_start": avg_start,
        "kick_stats": kick,
        # Scoring profile — how this team scores
        "scoring_profile": scoring,
        # Defensive impact — defense winning extra offense
        "defensive_impact": defense,
        # Field-position-conditioned conversion (the missing layer)
        "conversion_by_zone": conv_by_zone,
        # Delta profile — operating environment
        "delta_profile": delta,
        # Quarter scoring — tennis-style set analysis
        "quarter_scoring": quarter_scoring,
        # Legacy aliases for backward compat during migration
        "territory_rating": avg_start * 2.0,  # rough 0-100 proxy
        "pressure_index": conv_pct,            # same concept
        "chaos_factor": lat_pct * 0.7 + min(100, explosive * 8.5) * 0.3,
        "kicking_efficiency": (kick["dk_pct"] * 0.4 + kick["pk_pct"] * 0.3 +
                               min(100, max(0, (kick["punt_avg"] - 20) * 3.3)) * 0.3),
        "drive_quality": ppd,                  # same concept, same scale
        "turnover_impact": min(100, max(0, 50 + to_margin * 10)),
    }

    return metrics


def calculate_quarter_scoring(plays: List[Dict], team: str) -> Dict:
    """Quarter-by-quarter scoring breakdown — the tennis set analogy.

    In tennis, you can win more total points but lose the match because
    you win your sets 6-0 and lose the close ones 5-7.  In Viperball,
    the same thing happens: a team can dominate Q1 and Q3 but lose
    the close quarters, and the DYE system amplifies the effect.

    Returns:
      quarters:      dict of Q1-Q4 with team/opponent points per quarter
      quarters_won:  count of quarters where team outscored opponent
      quarters_lost: count of quarters where opponent outscored team
      set_efficiency: % of quarters won (tennis "set win rate")
      blowout_quarters: quarters won by 10+ points (wasted dominance)
      clutch_quarters:  quarters won by < 5 points (winning the close ones)
      point_spread_by_quarter: per-Q point differential
    """
    # Accumulate scoring by quarter
    q_team = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0}
    q_opp = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0}

    # Track last known score at end of each quarter
    prev_home = 0.0
    prev_away = 0.0
    last_q = 0

    for play in plays:
        q = play.get("quarter", 0)
        if q < 1 or q > 4:
            continue
        hs = play.get("home_score", prev_home)
        aws = play.get("away_score", prev_away)

        # When quarter changes, record the delta
        if q != last_q and last_q > 0 and last_q <= 4:
            if play.get("possession") == team or team == "home":
                q_team[last_q] = hs - (prev_home if last_q == 1 else q_team.get("_base_h", 0))
                q_opp[last_q] = aws - (prev_away if last_q == 1 else q_team.get("_base_a", 0))

        prev_home = hs
        prev_away = aws
        last_q = q

    # Simpler approach: derive from play-by-play score tracking
    # Find score at end of each quarter
    q_end_scores = {}
    for play in plays:
        q = play.get("quarter", 0)
        if 1 <= q <= 4:
            q_end_scores[q] = (play.get("home_score", 0), play.get("away_score", 0))

    is_home = (team == "home")
    quarters = {}
    prev_team_score = 0.0
    prev_opp_score = 0.0

    for q in range(1, 5):
        if q not in q_end_scores:
            quarters[q] = {"team_pts": 0.0, "opp_pts": 0.0, "diff": 0.0}
            continue
        hs, aws = q_end_scores[q]
        team_score = hs if is_home else aws
        opp_score = aws if is_home else hs
        team_q_pts = team_score - prev_team_score
        opp_q_pts = opp_score - prev_opp_score
        quarters[q] = {
            "team_pts": team_q_pts,
            "opp_pts": opp_q_pts,
            "diff": team_q_pts - opp_q_pts,
        }
        prev_team_score = team_score
        prev_opp_score = opp_score

    # Tennis-style analysis
    quarters_won = sum(1 for q in quarters.values() if q["diff"] > 0)
    quarters_lost = sum(1 for q in quarters.values() if q["diff"] < 0)
    set_efficiency = round(quarters_won / 4 * 100, 1)

    blowout_quarters = sum(1 for q in quarters.values() if q["diff"] >= 10)
    clutch_quarters = sum(1 for q in quarters.values()
                         if 0 < q["diff"] < 5)

    return {
        "quarters": quarters,
        "quarters_won": quarters_won,
        "quarters_lost": quarters_lost,
        "set_efficiency": set_efficiency,
        "blowout_quarters": blowout_quarters,
        "clutch_quarters": clutch_quarters,
    }


def calculate_overall_performance_index(metrics: Dict) -> float:
    """Calculate Team Rating from metrics dict.

    This function name is kept for backward compat — internally it
    now computes the new Team Rating.
    """
    return calculate_team_rating(metrics)


def calculate_viperball_metrics(game_result: Dict, team: str) -> Dict:
    """Calculate all Viperball analytics for a team from a game result.

    Main entry point used by season.py and UI code.
    Returns dict with all metrics plus the composite Team Rating
    stored under both 'team_rating' and legacy 'opi' keys.
    """
    plays = game_result.get('play_by_play', [])
    drives = game_result.get('drives', [])

    if not drives:
        drives = game_result.get('drive_summary', [])

    # Pass game_stats so scoring profile and defensive impact
    # can access bonus possession data
    game_stats = game_result.get('stats', {}).get(team, {})

    metrics = calculate_comprehensive_rating(plays, drives, team, game_stats)
    team_rating = calculate_team_rating(metrics)
    metrics['team_rating'] = team_rating
    metrics['opi'] = team_rating  # legacy alias

    return metrics


# ═══════════════════════════════════════════════════════════════
# PLAYER-LEVEL METRICS
# ═══════════════════════════════════════════════════════════════

# ── WAR (Wins Above Replacement) ──
# Like baseball WAR — how valuable is this player vs. a replacement?
# Built from YAR (yards above replacement) scaled to wins.

# How this is set (December 7, 2026 rebalance, measured on 960 simulated
# college games, 160 team seasons):
#
# * Points per win comes from the league's own scoring. Across team seasons,
#   win percentage rises 0.0225 for every point a game of scoring margin,
#   which is 4 x points per team game / 2.7. So a win costs about 44 points
#   of season margin when teams score 30 a game. The old value was 6, which
#   made every number about seven times too big.
# * Points per yard is the league's points divided by its yards from
#   scrimmage (0.093). A game by game fit of points on yards gives 0.096.
# * A completed kick pass is one set of yards with two players behind it.
#   The passer and the receiver each get half. Before, the passer got all of
#   the passing yards and the receiver all of the receiving yards, so every
#   completion counted twice and the Zeroback, who throws 300 to 400 a
#   season, ran away with the leaderboard.
# * Replacement is 80 percent of the league average at the position, for
#   touches, and 80 percent of the league average per kick pass for passers.
#   That sits near the 20th percentile of regulars at every position.
# * Turnovers cost two average drives of points (2 x 2.9), measured against
#   the league's turnover rate on the same touches and throws. A thrown
#   interception is charged in full to the passer. A fumble is charged at
#   the league's lost rate, since about half of fumbles are recovered.
# * There is no volume multiplier. The old log factor doubled the value of a
#   400 touch player on top of counting every touch, which is what made
#   high usage players look like they won 40 games.
#
# WAR still only sees the ball: rushing, laterals, receiving, passing and
# ball security. Blocking, coverage and tackling are not in it, so
# linemen, Concierges, Keepers, Rovers and Wide Monitors sit near zero.

_WAR_PYTHAG_EXP = 2.7
_WAR_REPLACEMENT_SHARE = 0.80
_WAR_RECEIVING_SHARE = 0.5
_WAR_TURNOVER_DRIVES = 2.0
_WAR_MIN_POSITION_TOUCHES = 300

# League values from the 960 game sample, used when a page has no league
# to measure (a single game, an old export).
_WAR_DEFAULTS = {
    "points_per_game": 30.05,
    "points_per_yard": 0.093,
    "points_per_drive": 2.9,
    "fumble_lost_rate": 0.53,
    "fumble_rate": 0.020,
    "int_rate": 0.041,
    "pass_avg": 7.54,
    "touch_avg": {
        "Halfback": 2.91, "Slotback": 2.99, "Wingback": 3.22, "Viper": 3.50,
        "Split End": 3.86, "Upback": 3.37, "Zeroback": 2.00, "Keeper": 3.22,
        "Rover": 3.58, "Defensive Line": 3.59, "Offensive Line": 3.60,
        "Concierge": 0.0,
    },
    "touch_avg_all": 3.02,
}

# Kept for callers that import it: replacement yards per touch at the
# default league values.
_REPLACEMENT_LEVEL = {pos: round(v * _WAR_REPLACEMENT_SHARE, 2)
                      for pos, v in _WAR_DEFAULTS["touch_avg"].items()}
_PASSING_REPLACEMENT_YPA = round(_WAR_DEFAULTS["pass_avg"] * _WAR_REPLACEMENT_SHARE, 2)


def _war_parts(player_stats: Dict) -> Dict[str, float]:
    """Split one player's line into touches, credited yards, passing and turnovers."""
    g = lambda k: player_stats.get(k, 0) or 0
    thrown = g("kick_passes_thrown")
    receptions = g("kick_pass_receptions")
    receiving = g("kick_pass_receiving_yards")
    # ``touches`` counts a touch for every kick pass thrown and every catch.
    touches = max(0, g("touches") - thrown)
    # ``yards`` already holds receiving yards; half of them belong to the passer.
    credited = g("yards") - receiving + _WAR_RECEIVING_SHARE * receiving
    passing = player_stats.get("kick_pass_passing_yards")
    if passing is None:
        passing = g("kick_pass_yards")
    return {"touches": touches, "credited": credited, "receptions": receptions,
            "thrown": thrown, "passing": passing,
            "ints": g("kick_pass_interceptions_thrown"), "fumbles": g("fumbles")}


def war_league_context(players: List[Dict], team_lines: List[Dict]) -> Dict:
    """League values WAR measures against, from one season's numbers.

    ``players`` are season lines (touches, yards, kick pass fields, position).
    ``team_lines`` hold one entry per team per game with ``points``,
    ``total_yards`` and ``fumbles_lost``.
    """
    ctx = dict(_WAR_DEFAULTS)
    ctx["touch_avg"] = dict(_WAR_DEFAULTS["touch_avg"])
    pts = sum(t.get("points", 0) or 0 for t in team_lines)
    yds = sum(t.get("total_yards", 0) or 0 for t in team_lines)
    if team_lines and pts > 0:
        ctx["points_per_game"] = pts / len(team_lines)
    if pts > 0 and yds > 0:
        ctx["points_per_yard"] = pts / yds
    by_pos: Dict[str, List[float]] = {}
    all_t = all_c = thrown = passing = fumbles = ints = 0.0
    for p in players:
        w = _war_parts(p)
        tc = by_pos.setdefault(p.get("position", ""), [0.0, 0.0])
        tc[0] += w["touches"]; tc[1] += w["credited"]
        all_t += w["touches"]; all_c += w["credited"]
        thrown += w["thrown"]; passing += w["passing"]; fumbles += w["fumbles"]
        ints += w["ints"]
    if all_t >= _WAR_MIN_POSITION_TOUCHES:
        ctx["touch_avg_all"] = all_c / all_t
    for pos, (t, c) in by_pos.items():
        if t >= _WAR_MIN_POSITION_TOUCHES:
            ctx["touch_avg"][pos] = c / t
    if thrown >= _WAR_MIN_POSITION_TOUCHES:
        ctx["pass_avg"] = passing / thrown
        # A season saved before passers' interceptions were added up has
        # none at all; then nobody is credited or charged for them.
        ctx["int_rate"] = ints / thrown
    if all_t >= _WAR_MIN_POSITION_TOUCHES:
        ctx["fumble_rate"] = fumbles / all_t
    lost = sum(t.get("fumbles_lost", 0) or 0 for t in team_lines)
    if fumbles >= 50 and lost:
        ctx["fumble_lost_rate"] = min(1.0, lost / fumbles)
    return ctx


def war_points_per_win(ctx: Optional[Dict] = None) -> float:
    ctx = ctx or _WAR_DEFAULTS
    return 4 * ctx["points_per_game"] / _WAR_PYTHAG_EXP


def calculate_war(player_stats: Dict, position: str = "",
                  league: Optional[Dict] = None) -> float:
    """Wins Above Replacement (WAR).

    Yards a player produced beyond what a replacement at her position would
    produce on the same touches, plus her share of kick pass yards beyond a
    replacement passer, less turnovers, turned into points and then wins.
    ``league`` comes from ``war_league_context``; without it the 960 game
    sample values are used. Positive is above replacement.
    """
    ctx = league or _WAR_DEFAULTS
    w = _war_parts(player_stats)
    ppy = ctx["points_per_yard"]
    yards_above = 0.0
    if w["touches"]:
        avg = ctx["touch_avg"].get(position, ctx["touch_avg_all"])
        yards_above += w["credited"] - _WAR_REPLACEMENT_SHARE * avg * w["touches"]
    elif w["credited"]:
        yards_above += w["credited"]
    if w["thrown"]:
        repl = _WAR_REPLACEMENT_SHARE * ctx["pass_avg"]
        yards_above += (1 - _WAR_RECEIVING_SHARE) * (w["passing"] - repl * w["thrown"])
    points = yards_above * ppy
    turnover_points = _WAR_TURNOVER_DRIVES * ctx["points_per_drive"]
    # Turnovers count against what an average ball handler gives up on the
    # same touches and throws, so a sure handed player gains and a careless
    # one loses.
    # A line with no interception count (an older box) is not credited
    # for interceptions it may have thrown; the same for fumbles.
    ints_above = 0.0
    if "kick_pass_interceptions_thrown" in player_stats:
        ints_above = w["ints"] - ctx["int_rate"] * w["thrown"]
    fumbles_above = 0.0
    if "fumbles" in player_stats:
        fumbles_above = w["fumbles"] - ctx["fumble_rate"] * w["touches"]
    points -= turnover_points * (ints_above + ctx["fumble_lost_rate"] * fumbles_above)
    return round(points / war_points_per_win(ctx), 2)


# ── Defensive WAR ──
# Every defender earns yards saved against an average defender at her
# position on every contest she takes part in (engine/defense_credit.py, the
# engine's version of Outs Above Average). Those yards become points at the
# league's points per yard. On top of that, a replacement defender is worse
# than average, so each defensive snap carries the same small credit, sized
# so that defense holds its share of the league's wins above replacement:
# across 160 simulated team seasons, points allowed vary 42 percent as much
# as points scored and allowed together (variance 24 against 33), the way
# baseball's WAR splits its wins between hitters and pitchers.
_WAR_DEFENSE_SHARE = 0.42
# Linemen and Concierges have no touches, so their replacement level is
# per snap: a replacement blocker is taken to be as far below average on
# each snap as a replacement defender.
_WAR_BLOCKING_POSITIONS = ("Offensive Line", "Concierge")


def _above_position_average(players: List[Dict], field: str, snaps_field: str) -> List[float]:
    """Each line's ``field`` less the league's per snap rate at her position.

    The ball finds good players: the engine sends better run stoppers to
    make tackles and better blockers face the rush, so the players in
    contests are better than the snap weighted averages they are measured
    against, and the league total runs above zero. Measuring against the
    league's rate per snap at the position puts average back at zero, the
    way Outs Above Average sums to zero.
    """
    pos: Dict[str, List[float]] = {}
    for r in players:
        acc = pos.setdefault(r.get("position", ""), [0.0, 0.0])
        acc[0] += r.get(field, 0) or 0
        acc[1] += r.get(snaps_field, 0) or 0
    out = []
    for r in players:
        n = r.get(snaps_field, 0) or 0
        tot, pos_n = pos.get(r.get("position", ""), (0.0, 0.0))
        out.append((r.get(field, 0) or 0) - (tot / pos_n * n if pos_n else 0.0))
    return out


def apply_war(players: List[Dict], league: Optional[Dict] = None) -> None:
    """Set owar, dwar and war (their sum) on every season line.

    ``owar`` is the ball-in-hand WAR from ``calculate_war`` plus blocking:
    ``block_yards`` (yards won against an average blocker at the position)
    and, for linemen and Concierges, a replacement credit per offensive
    snap. ``dwar`` is ``def_yards_saved`` (yards saved against an average
    defender at the position) and a replacement credit per defensive snap.
    """
    ctx = league or _WAR_DEFAULTS
    ppw = war_points_per_win(ctx)
    ppy = ctx["points_per_yard"]
    for r in players:
        r["owar"] = calculate_war(r, r.get("position", ""), ctx)
    off_points = sum(r["owar"] for r in players) * ppw
    snaps = sum(r.get("defensive_snaps", 0) or 0 for r in players)
    per_snap = 0.0
    if snaps and off_points > 0:
        per_snap = off_points * _WAR_DEFENSE_SHARE / (1 - _WAR_DEFENSE_SHARE) / snaps
    saved = _above_position_average(players, "def_yards_saved", "defensive_snaps")
    blocked = _above_position_average(players, "block_yards", "offensive_snaps")
    for r, sv, bk in zip(players, saved, blocked):
        r["def_yards_above_avg"] = round(sv, 1)
        r["block_yards_above_avg"] = round(bk, 1)
        d_points = sv * ppy + per_snap * (r.get("defensive_snaps", 0) or 0)
        b_points = bk * ppy
        if r.get("position") in _WAR_BLOCKING_POSITIONS:
            b_points += per_snap * (r.get("offensive_snaps", 0) or 0)
        r["bwar"] = round(b_points / ppw, 2)
        r["owar"] = round(r["owar"] + b_points / ppw, 2)
        r["dwar"] = round(d_points / ppw, 2)
        r["war"] = round(r["owar"] + r["dwar"], 2)


def calculate_yar(player_stats: Dict, position: str = "") -> float:
    """Yards Above Replacement: the yards half of WAR, before turnovers."""
    w = _war_parts(player_stats)
    yar = 0.0
    if w["touches"]:
        avg = _WAR_DEFAULTS["touch_avg"].get(position, _WAR_DEFAULTS["touch_avg_all"])
        yar += w["credited"] - _WAR_REPLACEMENT_SHARE * avg * w["touches"]
    if w["thrown"]:
        yar += (1 - _WAR_RECEIVING_SHARE) * (w["passing"] - _PASSING_REPLACEMENT_YPA * w["thrown"])
    return round(yar, 1)


def calculate_team_yar(player_stats_list: list) -> float:
    """Sum of individual YAR values for all players on a team."""
    return round(sum(
        calculate_yar(ps, ps.get("position", ""))
        for ps in player_stats_list
    ), 2)


# ── ZBR (Zeroback Rating) ──
# Like NFL passer rating for quarterbacks, adapted for the Zeroback.
# Uses the classic 0-158.3 scale fans instantly recognize.

# ZBR uses four components, each clamped 0.000 to 2.375, just like
# NFL passer rating. The four components are tuned for Viperball:
#   a) Yards Per Touch      (like yards/attempt in passer rating)
#   b) Touchdown Rate       (like TD% in passer rating)
#   c) Fumble Rate inverted (like INT% inverted in passer rating)
#   d) Lateral Accuracy     (like completion% in passer rating)
#
# ZBR = (a + b + c + d) / 6 * 100
# Perfect = (2.375 * 4) / 6 * 100 = 158.3

_ZBR_COMPONENT_MIN = 0.0
_ZBR_COMPONENT_MAX = 2.375


def _clamp_zbr(val: float) -> float:
    return max(_ZBR_COMPONENT_MIN, min(_ZBR_COMPONENT_MAX, val))


def calculate_zbr(player_stats: Dict) -> float:
    """Zeroback Rating (ZBR) — passer-rating-style scale for the Zeroback.

    Uses the 0-158.3 scale every football fan recognizes:
      158.3 = perfect game
      ~100  = great game
      ~85   = good/above average
      ~65   = average
      ~40   = below average / struggling
      <20   = terrible

    Four components (each 0-2.375, mirroring NFL passer rating):
      - Yards Per Touch (efficiency, like yards/attempt)
      - TD Rate (scoring, like TD%)
      - Fumble Rate inverted (ball security, like INT% inverted)
      - Lateral Accuracy (Viperball's completion%, unique to the sport)
    """
    touches = player_stats.get("touches", 0)
    if touches < 2:
        return 0.0

    yards = player_stats.get("yards", 0)
    tds = player_stats.get("tds", 0)
    fumbles = player_stats.get("fumbles", 0)
    laterals_thrown = player_stats.get("laterals_thrown", 0)
    lateral_assists = player_stats.get("lateral_assists", 0)

    ypt = yards / touches

    # Component a: Yards Per Touch
    # 3.0 YPT = 0, 10.0 YPT = 2.375 (maps similar to yards/att in passer rating)
    a = _clamp_zbr((ypt - 3.0) * 0.3393)

    # Component b: Touchdown Rate
    # 0 TDs = 0, 1 TD per 5 touches (20%) = 2.375
    td_rate = tds / touches
    b = _clamp_zbr(td_rate * 11.875)

    # Component c: Fumble Rate (inverted — fewer fumbles = higher)
    # 0 fumbles = 2.375, 1 fumble per 5 touches (20%) = 0
    fumble_rate = fumbles / touches
    c = _clamp_zbr(2.375 - fumble_rate * 11.875)

    # Component d: Lateral Accuracy
    # 0% success = 0, 100% success = 2.375
    # If no laterals thrown, treat as neutral (1.1875 = midpoint)
    if laterals_thrown > 0:
        lat_pct = lateral_assists / laterals_thrown
        d = _clamp_zbr(lat_pct * 2.375)
    else:
        d = 1.1875  # neutral — no data, don't penalize or reward

    # Composite: same formula as NFL passer rating
    zbr = (a + b + c + d) / 6.0 * 100.0

    return round(zbr, 1)


# ── VPR (Viper Rating) ──
# Position-specific composite for the Viper wild-card role.
# Same 0-158.3 passer-rating scale as ZBR for consistency.

def calculate_vpr(player_stats: Dict) -> float:
    """Viper Rating (VPR) — passer-rating-style scale for the Viper.

    Same 0-158.3 scale as ZBR so position ratings are directly
    comparable. The Viper is the wild card, so VPR emphasizes
    explosiveness and big-play ability.

    Four components (each 0-2.375):
      - Yards Per Touch (explosiveness — Vipers should be electric)
      - Touchdown Rate (scoring punch)
      - Fumble Rate inverted (ball security under chaos)
      - All-Purpose Efficiency (total yards per touch, all phases)
    """
    touches = player_stats.get("touches", 0)
    if touches < 2:
        return 0.0

    yards = player_stats.get("yards", 0)
    tds = player_stats.get("tds", 0)
    fumbles = player_stats.get("fumbles", 0)
    all_purpose = player_stats.get("all_purpose_yards", yards)

    ypt = yards / touches
    apy_per_touch = all_purpose / touches

    # Component a: Yards Per Touch (explosiveness)
    # Vipers should be more explosive than ZBs, so shift the curve:
    # 2.0 YPT = 0, 10.0 YPT = 2.375
    a = _clamp_zbr((ypt - 2.0) * 0.2969)

    # Component b: Touchdown Rate
    # Same scale as ZBR — 0 TDs = 0, 20% TD rate = 2.375
    td_rate = tds / touches
    b = _clamp_zbr(td_rate * 11.875)

    # Component c: Fumble Rate inverted
    # Same as ZBR — clean play rewarded
    fumble_rate = fumbles / touches
    c = _clamp_zbr(2.375 - fumble_rate * 11.875)

    # Component d: All-Purpose Efficiency
    # Vipers contribute in every phase — reward total production per touch
    # 3.0 APY/touch = 0, 12.0 APY/touch = 2.375
    d = _clamp_zbr((apy_per_touch - 3.0) * 0.2639)

    vpr = (a + b + c + d) / 6.0 * 100.0

    return round(vpr, 1)


# ═══════════════════════════════════════════════════════════════
# FPV — Field Position Value (internal use)
# ═══════════════════════════════════════════════════════════════

def calculate_fpv(yardline: int) -> float:
    """Field Position Value: 0-100 scale.

    Internal utility used by other systems. Converts a yard line
    to a 0-100 value emphasizing the red zone.
    """
    yardline = max(1, min(99, yardline))

    if yardline >= 80:
        base_fpv = 70 + (yardline - 80) * 1.5
    elif yardline >= 50:
        base_fpv = 50 + (yardline - 50) * 0.67
    else:
        base_fpv = yardline * 1.0

    return round(min(100, max(0, base_fpv)), 2)


# ═══════════════════════════════════════════════════════════════
# HEADLINE GENERATOR
# Composure-driven narrative templates.
# ═══════════════════════════════════════════════════════════════

_HEADLINE_TEMPLATES = {
    "blowout_win": [
        "{winner} DEMOLISHES {loser} {score}",
        "{winner} cruises past {loser} in blowout",
        "Dominant {winner} rolls over {loser} {score}",
    ],
    "close_win": [
        "{winner} holds on to edge {loser} {score}",
        "Thriller: {winner} survives {loser} scare {score}",
        "{winner} escapes with narrow win over {loser}",
    ],
    "upset": [
        "UPSET! {winner} stuns {loser} {score}",
        "Cinderella: {winner} topples {loser} {score}",
        "{winner} pulls off massive upset over {loser}",
    ],
    "tilt_collapse": [
        "{loser} COLLAPSES after tilt — {winner} wins {score}",
        "Composure meltdown: {loser} falls apart, {winner} capitalizes {score}",
        "{winner} pounces on tilted {loser} {score}",
    ],
    "comeback": [
        "COMEBACK! {winner} rallies from behind to beat {loser} {score}",
        "{winner} mounts furious comeback to stun {loser}",
        "Down but not out: {winner} storms back for {score} win",
    ],
    "defensive_battle": [
        "Defensive war: {winner} grinds out {score} win over {loser}",
        "Low-scoring affair as {winner} edges {loser} {score}",
    ],
}


def generate_headline(game_summary: Dict) -> str:
    """Generate a narrative headline from a game summary."""
    import random as _rng

    fs = game_summary.get("final_score", {})
    home_score = fs.get("home", {}).get("score", 0)
    away_score = fs.get("away", {}).get("score", 0)
    home_name = fs.get("home", {}).get("team", "Home")
    away_name = fs.get("away", {}).get("team", "Away")

    if home_score > away_score:
        winner, loser = home_name, away_name
        w_score, l_score = home_score, away_score
    else:
        winner, loser = away_name, home_name
        w_score, l_score = away_score, home_score

    margin = abs(w_score - l_score)
    score_str = f"{w_score}-{l_score}"

    v2 = game_summary.get("v2_engine", {})
    home_tilted = v2.get("home_tilted_at_end", False)
    away_tilted = v2.get("away_tilted_at_end", False)
    loser_tilted = (home_tilted and home_score < away_score) or \
                   (away_tilted and away_score < home_score)

    home_prestige = v2.get("home_prestige", 50)
    away_prestige = v2.get("away_prestige", 50)
    if home_score > away_score:
        winner_prestige, loser_prestige = home_prestige, away_prestige
    else:
        winner_prestige, loser_prestige = away_prestige, home_prestige

    is_upset = loser_prestige - winner_prestige > 15

    if loser_tilted and margin > 10:
        category = "tilt_collapse"
    elif is_upset:
        category = "upset"
    elif margin >= 20:
        category = "blowout_win"
    elif margin <= 5:
        category = "close_win"
    elif w_score + l_score < 40:
        category = "defensive_battle"
    else:
        category = "close_win"

    templates = _HEADLINE_TEMPLATES.get(category, _HEADLINE_TEMPLATES["close_win"])
    template = _rng.choice(templates)
    return template.format(winner=winner, loser=loser, score=score_str)
