"""
Viperball Media Awards — Postseason Edition

Seven named awards from four media outlets, generated AFTER the postseason
(unlike the regular-season-only institutional awards in awards.py).

─────────────────────────────────────────────────────────────────────
MEDIA OUTLETS & AWARDS
─────────────────────────────────────────────────────────────────────

  Associated Press (AP)
    · AP National Viperball Player of the Year

  United Press International (UPI)
    · UPI National Player of the Year
    · UPI Defensive Player of the Year

  The Lateral Magazine
    · The Lateral National Freshman of the Year

  The Sporting News (TSN)
    · TSN National Player of the Year
    · TSN Defensive Player of the Year
    · TSN Top Assistant Coach of the Year

─────────────────────────────────────────────────────────────────────
DESIGN PRINCIPLES
─────────────────────────────────────────────────────────────────────

  • None of these awards use WPA. They rely on raw stats, opponent
    quality, and narrative factors described per-award.
  • Divergence is the point — four outlets occasionally produce four
    different winners.  When they agree, the player was obviously best.
  • Games played floor: 60% of schedule (50% for Comeback).
  • Postseason performance is included for TSN awards.

Usage:
    from engine.media_awards import compute_media_awards
    media = compute_media_awards(season, year)
    # Returns list[dict], each with award_name, player_name, team_name, etc.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from engine import award_rules as _rules

from engine.season import Season


# ──────────────────────────────────────────────
# HELPERS
# ──────────────────────────────────────────────

from engine.awards import _pos_group, DEFENSIVE_GROUPS, _program_prestige


def _is_offensive(group: str) -> bool:
    return group in ("zeroback", "viper", "back", "upback", "split_end", "concierge", "off_line")


def _is_defensive(group: str) -> bool:
    return group in DEFENSIVE_GROUPS


_AGG_COUNTING_STATS = [
    "touches", "yards", "rushing_yards", "rush_carries",
    "tds", "rushing_tds", "fumbles", "lateral_yards",
    "laterals_thrown", "lateral_assists",
    "kick_att", "kick_made",
    "kick_passes_thrown", "kick_passes_completed",
    "kick_pass_yards", "kick_pass_tds",
    "kick_pass_receiving_yards", "kick_pass_receiving_tds",
    "kick_pass_interceptions",
    "tackles", "tfl", "sacks", "hurries",
    "keeper_bells", "kick_deflections",
    "kick_return_yards", "punt_return_yards",
    "plays_involved", "def_ints", "marks", "run_stuffs", "blocks", "pancakes",
    "kick_pass_interceptions_thrown", "conversions", "stops",
]


def _init_player_stats(p: dict) -> dict:
    d = {s: 0 for s in _AGG_COUNTING_STATS}
    d.update({
        "games": 0,
        "tag": p.get("tag", ""),
        "position": p.get("position", ""),
        "year_in_school": "",
    })
    return d


def _accumulate(a: dict, p: dict):
    from engine.kick_pass_stats import with_split
    p = with_split(p)
    if "def_ints" not in p:
        p["def_ints"] = (p.get("kick_pass_ints", 0) or 0) + (p.get("lateral_ints", 0) or 0)
    a["games"] += 1
    if not a["tag"]:
        a["tag"] = p.get("tag", "")
    if not a.get("position"):
        a["position"] = p.get("position", "")
    for stat in _AGG_COUNTING_STATS:
        a[stat] += p.get(stat, 0) or 0


# ──────────────────────────────────────────────
# STAT AGGREGATION (regular + postseason split)
# ──────────────────────────────────────────────

def _aggregate_stats(season, include_postseason: bool = True):
    """Aggregate player stats.

    Returns:
      full_agg  — {team: {player: stats}} across all included games
      vs_winning — {team: {player: stats}} only from games against above-.500 teams
      postseason_agg — {team: {player: stats}} from playoff games only
    """
    standings = season.standings

    # Determine winning-record teams
    winning_teams = set()
    for team_name, rec in standings.items():
        total = rec.wins + rec.losses
        if total > 0 and rec.wins / total > 0.500:
            winning_teams.add(team_name)

    full_agg: Dict[str, Dict[str, dict]] = {}
    vs_winning: Dict[str, Dict[str, dict]] = {}
    postseason_agg: Dict[str, Dict[str, dict]] = {}

    def _process_game(game, target, opponent_filter=None):
        if not game.completed or not getattr(game, "full_result", None):
            return
        fr = game.full_result
        ps = fr.get("player_stats", {})
        for side, team_name in [("home", game.home_team), ("away", game.away_team)]:
            opp = game.away_team if side == "home" else game.home_team
            if opponent_filter is not None and opp not in opponent_filter:
                continue
            if team_name not in target:
                target[team_name] = {}
            for p in ps.get(side, []):
                name = p.get("name", "")
                if not name:
                    continue
                if name not in target[team_name]:
                    target[team_name][name] = _init_player_stats(p)
                _accumulate(target[team_name][name], p)

    # Regular season
    for game in season.schedule:
        _process_game(game, full_agg)
        _process_game(game, vs_winning, opponent_filter=winning_teams)

    # Postseason
    if include_postseason:
        for game in list(getattr(season, 'playoff_bracket', [])) + [
                b.game for b in getattr(season, 'bowl_games', [])]:
            _process_game(game, full_agg)
            _process_game(game, postseason_agg)
            _process_game(game, vs_winning, opponent_filter=winning_teams)

    return full_agg, vs_winning, postseason_agg


def _get_team_schedule_len(season, team_name: str) -> int:
    """Count completed regular season games for a team."""
    n = 0
    for g in season.schedule:
        if g.completed and team_name in (g.home_team, g.away_team):
            n += 1
    return n


def _team_made_playoffs(season, team_name: str) -> bool:
    for g in getattr(season, 'playoff_bracket', []):
        if team_name in (g.home_team, g.away_team):
            return True
    return False


def _team_is_conf_champ(season, team_name: str) -> bool:
    conf_champs = season.get_conference_champions() if hasattr(season, 'get_conference_champions') else {}
    return team_name in set(conf_champs.values())


def _team_win_pct(team_name: str, standings: dict) -> float:
    rec = standings.get(team_name)
    if rec is None:
        return 0.5
    total = rec.wins + rec.losses
    return rec.wins / total if total > 0 else 0.5


def _team_wins(team_name: str, standings: dict) -> int:
    rec = standings.get(team_name)
    return rec.wins if rec else 0


def _count_winning_opponents_faced(season, team_name: str, standings: dict) -> int:
    """Count how many opponents with winning records this team played."""
    winning_teams = set()
    for tn, rec in standings.items():
        total = rec.wins + rec.losses
        if total > 0 and rec.wins / total > 0.500:
            winning_teams.add(tn)
    count = 0
    for g in season.schedule:
        if not g.completed:
            continue
        if g.home_team == team_name and g.away_team in winning_teams:
            count += 1
        elif g.away_team == team_name and g.home_team in winning_teams:
            count += 1
    return count


# ──────────────────────────────────────────────
# AWARD-SPECIFIC SCORING FUNCTIONS
# ──────────────────────────────────────────────

def _ap_score(stats: dict, group: str, team_wp: float) -> float:
    """AP Player of the Year scoring.

    Biased toward Zerobacks/Vipers. Rewards raw production and winning.
    Team record weighted heavily.
    """
    games = max(1, stats.get("games", 1))

    if group == "zeroback":
        kp_yds = stats.get("kick_pass_yards", 0)
        kp_tds = stats.get("kick_pass_tds", 0)
        kp_comp = stats.get("kick_passes_completed", 0)
        kp_att = max(1, stats.get("kick_passes_thrown", 1))
        rush_yds = stats.get("rushing_yards", 0)
        tds = stats.get("tds", 0)
        kp_pct = kp_comp / kp_att
        raw = (kp_yds * _rules.kp_yard("ap") + rush_yds * 0.25 + tds * 20
               + kp_tds * _rules.kp_td("ap") + kp_pct * 25) / games
        # Position bias: Zerobacks get AP love
        raw *= 1.10
    elif group == "viper":
        yds = stats.get("yards", 0)
        tds = stats.get("tds", 0)
        lat_yds = stats.get("lateral_yards", 0)
        kr_yds = stats.get("kick_return_yards", 0)
        pr_yds = stats.get("punt_return_yards", 0)
        raw = ((yds + kr_yds + pr_yds) * 0.35 + lat_yds * 0.2 + tds * 22) / games
        # Position bias: Vipers also get AP attention
        raw *= 1.05
    elif group in ("back", "upback", "split_end"):
        rush_yds = stats.get("rushing_yards", 0) + stats.get("kick_pass_receiving_yards", 0)
        tds = stats.get("tds", 0)
        carries = max(1, stats.get("rush_carries", 1))
        ypc = stats.get("rushing_yards", 0) / carries
        raw = (rush_yds * 0.4 + ypc * 10 + tds * 22) / games
    else:
        # Defensive players rarely win AP, but possible
        tackles = stats.get("tackles", 0)
        sacks = stats.get("sacks", 0)
        tfl = stats.get("tfl", 0)
        raw = (tackles * 2.5 + sacks * 14 + tfl * 7) / games
        # AP depresses defensive candidates
        raw *= 0.80

    # Team record multiplier — AP weights winning very heavily
    # Sub-.500 requires historically exceptional numbers
    team_mult = 0.5 + team_wp * 0.6
    team_mult = min(1.15, max(0.50, team_mult))

    raw = _rules.open_award(raw, stats, "ap", defensive=not _is_offensive(group))
    return round(raw * team_mult, 2)


def _upi_player_score(stats: dict, group: str, team_wp: float) -> float:
    """UPI Player of the Year scoring.

    More position-neutral. Lower team record threshold.
    Rewards conference-level dominance. Numbers-first.
    """
    games = max(1, stats.get("games", 1))

    if group == "zeroback":
        kp_yds = stats.get("kick_pass_yards", 0)
        kp_tds = stats.get("kick_pass_tds", 0)
        rush_yds = stats.get("rushing_yards", 0)
        tds = stats.get("tds", 0)
        raw = (kp_yds * _rules.kp_yard("upi") + rush_yds * 0.25 + tds * 18
               + kp_tds * _rules.kp_td("upi")) / games
    elif group == "viper":
        yds = stats.get("yards", 0)
        tds = stats.get("tds", 0)
        lat_yds = stats.get("lateral_yards", 0)
        raw = (yds * 0.35 + lat_yds * 0.25 + tds * 20) / games
    elif group in ("back", "upback", "split_end"):
        rush_yds = stats.get("rushing_yards", 0) + stats.get("kick_pass_receiving_yards", 0)
        tds = stats.get("tds", 0)
        carries = max(1, stats.get("rush_carries", 1))
        ypc = stats.get("rushing_yards", 0) / carries
        raw = (rush_yds * 0.4 + ypc * 8 + tds * 20) / games
    else:
        # UPI more willing to reward defensive players
        tackles = stats.get("tackles", 0)
        sacks = stats.get("sacks", 0)
        tfl = stats.get("tfl", 0)
        hurries = stats.get("hurries", 0)
        raw = (tackles * 2.5 + sacks * 13 + tfl * 7 + hurries * 3) / games
        # UPI only mildly depresses defensive candidates
        raw *= 0.92

    # Softer team record weight — 7-5 team can produce a winner
    team_mult = 0.65 + team_wp * 0.40
    team_mult = min(1.10, max(0.60, team_mult))

    raw = _rules.open_award(raw, stats, "upi", defensive=not _is_offensive(group))
    return round(raw * team_mult, 2)


def _upi_defense_score(stats: dict, team_wp: float) -> float:
    """UPI Defensive Player of the Year — co-equal award, not consolation."""
    games = max(1, stats.get("games", 1))
    tackles = stats.get("tackles", 0)
    sacks = stats.get("sacks", 0)
    tfl = stats.get("tfl", 0)
    hurries = stats.get("hurries", 0)
    bells = stats.get("keeper_bells", 0)
    deflections = stats.get("kick_deflections", 0)
    raw = (tackles * 2.5 + sacks * 14 + tfl * 7 + hurries * 4
           + bells * 5 + deflections * 6 + stats.get("def_ints", 0) * 15
           + stats.get("run_stuffs", 0) * 3 + stats.get("marks", 0) * 5) / games

    # UPI DPOY has minimal team record weight
    team_mult = 0.75 + team_wp * 0.30
    raw = _rules.open_award(raw, stats, "upi", defensive=True)
    return round(raw * min(1.10, max(0.70, team_mult)), 2)


def _lateral_freshman_score(stats: dict, group: str, team_wp: float,
                            team_impact: float) -> float:
    """The Lateral National Freshman of the Year.

    Analytical, contrarian. Rewards freshmen who changed what was
    possible for their team over freshmen who produced on already-good teams.
    """
    games = max(1, stats.get("games", 1))

    if group == "zeroback":
        kp_yds = stats.get("kick_pass_yards", 0)
        tds = stats.get("tds", 0)
        raw = (kp_yds * 0.35 + tds * 18) / games
    elif group == "viper":
        yds = stats.get("yards", 0)
        tds = stats.get("tds", 0)
        raw = (yds * 0.35 + tds * 20) / games
    elif group in ("back", "upback", "split_end"):
        rush_yds = stats.get("rushing_yards", 0) + stats.get("kick_pass_receiving_yards", 0)
        tds = stats.get("tds", 0)
        raw = (rush_yds * 0.4 + tds * 20) / games
    else:
        tackles = stats.get("tackles", 0)
        sacks = stats.get("sacks", 0)
        tfl = stats.get("tfl", 0)
        raw = (tackles * 2.5 + sacks * 14 + tfl * 7) / games

    # The Lateral weight: "did this player change what was possible?"
    # Penalize freshmen on teams that would have won anyway (high wp),
    # reward freshmen who stepped into big roles on middling teams
    # team_impact is touches / team_total_touches — how central was the freshman?
    narrative_mult = 1.0
    if team_wp > 0.75:
        # Great team — freshman was helpful but not transformative
        narrative_mult = 0.90
    elif team_wp < 0.45:
        # Bad team — freshman was there, team still lost
        narrative_mult = 0.85
    else:
        # Competitive team where freshman made the difference
        narrative_mult = 1.05 + team_impact * 0.3

    return round(raw * narrative_mult, 2)


def _tsn_player_score(stats: dict, group: str,
                      postseason_stats: Optional[dict],
                      made_playoffs: bool) -> float:
    """TSN Player of the Year.

    Drama and narrative. Postseason performance weighted 2x.
    Rewards the player whose season had the best story.
    """
    games = max(1, stats.get("games", 1))

    if group == "zeroback":
        kp_yds = stats.get("kick_pass_yards", 0)
        kp_tds = stats.get("kick_pass_tds", 0)
        rush_yds = stats.get("rushing_yards", 0)
        tds = stats.get("tds", 0)
        raw = (kp_yds * _rules.kp_yard("tsn") + rush_yds * 0.25 + tds * 18
               + kp_tds * _rules.kp_td("tsn")) / games
    elif group == "viper":
        yds = stats.get("yards", 0)
        tds = stats.get("tds", 0)
        lat_yds = stats.get("lateral_yards", 0)
        raw = (yds * 0.35 + lat_yds * 0.2 + tds * 20) / games
    elif group in ("back", "upback", "split_end"):
        rush_yds = stats.get("rushing_yards", 0) + stats.get("kick_pass_receiving_yards", 0)
        tds = stats.get("tds", 0)
        raw = (rush_yds * 0.4 + tds * 22) / games
    else:
        tackles = stats.get("tackles", 0)
        sacks = stats.get("sacks", 0)
        tfl = stats.get("tfl", 0)
        raw = (tackles * 2.5 + sacks * 13 + tfl * 7) / games
        # TSN weighs a defender level with an offensive player (it was 0.85).
        # It is the ballot a dominant defender can win: one more way the
        # awards disagree.

    # Postseason bonus — 2x weight on postseason production
    if postseason_stats and postseason_stats.get("games", 0) > 0:
        ps_games = postseason_stats["games"]
        if group == "zeroback":
            ps_raw = (postseason_stats.get("kick_pass_yards", 0) * _rules.kp_yard("tsn")
                      + postseason_stats.get("tds", 0) * 18) / ps_games
        elif group == "viper":
            ps_raw = (postseason_stats.get("yards", 0) * 0.35
                      + postseason_stats.get("tds", 0) * 20) / ps_games
        elif group in ("back", "upback", "split_end"):
            ps_raw = (postseason_stats.get("rushing_yards", 0) * 0.4
                      + postseason_stats.get("tds", 0) * 22) / ps_games
        else:
            ps_raw = (postseason_stats.get("tackles", 0) * 2.5
                      + postseason_stats.get("sacks", 0) * 13) / ps_games
        # Postseason counts 2x — blend with 2x weight
        total_games = games + ps_games
        raw = (raw * (games - ps_games) + ps_raw * 2 * ps_games) / total_games

    # The caller enforces playoff OR conference-title eligibility.
    return round(_rules.open_award(raw, stats, "tsn", defensive=not _is_offensive(group)), 2)


def _tsn_defense_score(stats: dict, vs_winning_stats: Optional[dict],
                       postseason_stats: Optional[dict],
                       winning_opps_faced: int) -> float:
    """TSN Defensive Player of the Year.

    Most prestigious defensive media honor. Rewards dominance against
    good teams. Prefers pass rushers over volume tacklers.
    """
    games = max(1, stats.get("games", 1))
    tackles = stats.get("tackles", 0)
    sacks = stats.get("sacks", 0)
    tfl = stats.get("tfl", 0)
    hurries = stats.get("hurries", 0)
    bells = stats.get("keeper_bells", 0)

    # TSN biases toward impact defenders: sacks and TFL weighted heavily
    raw = (tackles * 1.5 + sacks * 16 + tfl * 8 + hurries * 4 + bells * 5
           + stats.get("def_ints", 0) * 15 + stats.get("run_stuffs", 0) * 3
           + stats.get("marks", 0) * 5) / games

    # Performance against winning teams bonus
    if vs_winning_stats and vs_winning_stats.get("games", 0) > 0:
        vw_games = vs_winning_stats["games"]
        vw_raw = (vs_winning_stats.get("tackles", 0) * 1.5
                  + vs_winning_stats.get("sacks", 0) * 16
                  + vs_winning_stats.get("tfl", 0) * 8
                  + vs_winning_stats.get("hurries", 0) * 4) / vw_games
        # Blend: weight vs-winning performance at 40%
        raw = raw * 0.6 + vw_raw * 0.4

    # Must have faced at least 6 winning opponents
    if winning_opps_faced < 6:
        raw *= 0.70

    # Postseason bonus
    if postseason_stats and postseason_stats.get("games", 0) > 0:
        ps_games = postseason_stats["games"]
        ps_raw = (postseason_stats.get("tackles", 0) * 1.5
                  + postseason_stats.get("sacks", 0) * 16
                  + postseason_stats.get("tfl", 0) * 8) / ps_games
        raw = raw * 0.8 + ps_raw * 0.2

    return round(raw, 2)


# ──────────────────────────────────────────────
# STAT LINE BUILDERS
# ──────────────────────────────────────────────

def _build_stat_line(stats: dict, group: str) -> str:
    parts = [f"{stats.get('games', 0)} GP"]
    if group == "zeroback":
        kp_comp = stats.get("kick_passes_completed", 0)
        kp_att = stats.get("kick_passes_thrown", 0)
        parts.append(f"{kp_comp}/{kp_att} KP")
        parts.append(f"{stats.get('kick_pass_yards', 0)} KP yds")
        parts.append(f"{stats.get('kick_pass_tds', 0)} KP TD")
        parts.append(f"{stats.get('tds', 0)} total TD")
    elif group == "viper":
        parts.append(f"{stats.get('yards', 0)} yds")
        parts.append(f"{stats.get('lateral_yards', 0)} lat yds")
        parts.append(f"{stats.get('tds', 0)} TD")
    elif group in ("back", "upback", "split_end"):
        parts.append(f"{stats.get('rushing_yards', 0)} rush yds")
        parts.append(f"{stats.get('rush_carries', 0)} car")
        parts.append(f"{stats.get('tds', 0)} TD")
    else:
        parts.append(f"{stats.get('tackles', 0)} TKL")
        parts.append(f"{stats.get('sacks', 0)} sacks")
        parts.append(f"{stats.get('tfl', 0)} TFL")
    return " | ".join(parts)


def _build_stats_dict(stats: dict, group: str) -> dict:
    d = {"games": stats.get("games", 0)}
    if group == "zeroback":
        d["kick_passes_completed"] = stats.get("kick_passes_completed", 0)
        d["kick_passes_thrown"] = stats.get("kick_passes_thrown", 0)
        d["kick_pass_yards"] = stats.get("kick_pass_yards", 0)
        d["kick_pass_tds"] = stats.get("kick_pass_tds", 0)
        d["yards"] = stats.get("yards", 0)
        d["tds"] = stats.get("tds", 0)
    elif group == "viper":
        d["yards"] = stats.get("yards", 0)
        d["lateral_yards"] = stats.get("lateral_yards", 0)
        d["tds"] = stats.get("tds", 0)
    elif group in ("back", "upback", "split_end"):
        d["rushing_yards"] = stats.get("rushing_yards", 0)
        d["rush_carries"] = stats.get("rush_carries", 0)
        d["tds"] = stats.get("tds", 0)
    else:
        d["tackles"] = stats.get("tackles", 0)
        d["sacks"] = stats.get("sacks", 0)
        d["tfl"] = stats.get("tfl", 0)
        d["hurries"] = stats.get("hurries", 0)
    return d


# ──────────────────────────────────────────────
# MAIN ENTRY POINT
# ──────────────────────────────────────────────

def compute_media_awards(
    season: Season,
    year: int,
    conferences: Optional[Dict[str, list]] = None,
) -> List[dict]:
    """Compute all 7 media awards after the postseason.

    Args:
        season: The completed season object with standings, schedule,
                playoff_bracket, and team rosters.
        year: The season year.
        conferences: {conf_name: [team_names]} for conference context.

    Returns:
        List of award dicts, each with:
          award_name, outlet, player_name, team_name, position,
          year_in_school, overall_rating, reason, season_stats
          (or for coach awards: coach_name, role, team_name, etc.)
    """
    standings = season.standings
    if not standings:
        return []

    teams = getattr(season, 'teams', {})
    if not teams:
        return []

    # Aggregate stats with regular+postseason and opponent-quality splits
    full_agg, vs_winning_agg, postseason_agg = _aggregate_stats(season, include_postseason=True)
    # A score reads the class year off the stats (engine/award_rules.py).
    _rules.stamp_class_years(teams, full_agg)

    # Also need regular-season-only agg for games-played floor
    reg_agg, _, _ = _aggregate_stats(season, include_postseason=False)

    results: List[dict] = []


    def _make_award(award_name: str, outlet: str, player, team_name: str,
                    stats: dict, group: str, reason: str = "") -> dict:
        return {
            "award_name": award_name,
            "outlet": outlet,
            "player_name": player.name,
            "team_name": team_name,
            "position": player.position,
            "year_in_school": getattr(player, "year", ""),
            "overall_rating": player.overall,
            "reason": reason if reason else _build_stat_line(stats, group),
            "season_stats": _build_stats_dict(stats, group),
        }

    # ── 1. AP National Viperball Player of the Year ──────────────
    # Winning record required. Biased toward ZB/Viper. Raw production.
    best_ap = None
    best_ap_score = -1.0
    for t_name, team in teams.items():
        wp = _team_win_pct(t_name, standings)
        if wp < 0.500:
            continue
        schedule_len = _get_team_schedule_len(season, t_name)
        for p in team.players:
            group = _pos_group(p.position)
            stats = full_agg.get(t_name, {}).get(p.name)
            if not stats or stats.get("games", 0) == 0:
                continue
            # 60% games played floor
            if stats["games"] < schedule_len * 0.60:
                continue
            # AP tiebreaker: conference play success (use team wp)
            s = _ap_score(stats, group, wp)
            # Bonus for opponents: production vs winning teams
            vw_stats = vs_winning_agg.get(t_name, {}).get(p.name)
            if vw_stats and vw_stats.get("games", 0) > 0:
                vw_games = vw_stats["games"]
                vw_yds = vw_stats.get("yards", 0) + vw_stats.get("kick_pass_yards", 0)
                vw_tds = vw_stats.get("tds", 0)
                s += (vw_yds * 0.05 + vw_tds * 3) / vw_games
            s *= 0.985 + _program_prestige(team) * 0.0003
            if s > 0 and s > best_ap_score:
                best_ap_score = s
                best_ap = (p, t_name, stats, group)

    if best_ap:
        p, t_name, stats, group = best_ap
        results.append(_make_award(
            "AP National Viperball Player of the Year", "Associated Press",
            p, t_name, stats, group))


    # ── 2. UPI National Player of the Year ──────────────────────
    # More position-neutral. Lower team threshold. Numbers-first.
    best_upi = None
    best_upi_score = -1.0
    for t_name, team in teams.items():
        wp = _team_win_pct(t_name, standings)
        schedule_len = _get_team_schedule_len(season, t_name)
        for p in team.players:
            group = _pos_group(p.position)
            stats = full_agg.get(t_name, {}).get(p.name)
            if not stats or stats.get("games", 0) == 0:
                continue
            if stats["games"] < schedule_len * 0.60:
                continue
            s = _upi_player_score(stats, group, wp)
            # UPI tiebreaker: yards and TDs per game vs above-.500
            vw_stats = vs_winning_agg.get(t_name, {}).get(p.name)
            if vw_stats and vw_stats.get("games", 0) > 0:
                vw_games = vw_stats["games"]
                vw_ypg = (vw_stats.get("yards", 0) + vw_stats.get("kick_pass_yards", 0)) / vw_games
                vw_tpg = vw_stats.get("tds", 0) / vw_games
                s += vw_ypg * 0.03 + vw_tpg * 2
            s *= 0.985 + _program_prestige(team) * 0.0003
            if s > 0 and s > best_upi_score:
                best_upi_score = s
                best_upi = (p, t_name, stats, group)

    if best_upi:
        p, t_name, stats, group = best_upi
        results.append(_make_award(
            "UPI National Player of the Year", "United Press International",
            p, t_name, stats, group))


    # ── 3. UPI Defensive Player of the Year ─────────────────────
    # Co-equal award. Numbers-first for defensive players.
    best_upi_def = None
    best_upi_def_score = -1.0
    for t_name, team in teams.items():
        wp = _team_win_pct(t_name, standings)
        schedule_len = _get_team_schedule_len(season, t_name)
        for p in team.players:
            group = _pos_group(p.position)
            if not _is_defensive(group):
                continue
            stats = full_agg.get(t_name, {}).get(p.name)
            if not stats or stats.get("games", 0) == 0:
                continue
            if stats["games"] < schedule_len * 0.60:
                continue
            s = _upi_defense_score(stats, wp)
            s *= 0.985 + _program_prestige(team) * 0.0003
            if s > 0 and s > best_upi_def_score:
                best_upi_def_score = s
                best_upi_def = (p, t_name, stats, group)

    if best_upi_def:
        p, t_name, stats, group = best_upi_def
        results.append(_make_award(
            "UPI Defensive Player of the Year", "United Press International",
            p, t_name, stats, group))


    # ── 4. The Lateral National Freshman of the Year ────────────
    # Freshmen only. Analytical, contrarian. Narrative factor.
    best_freshman = None
    best_freshman_score = -1.0
    for t_name, team in teams.items():
        wp = _team_win_pct(t_name, standings)
        schedule_len = _get_team_schedule_len(season, t_name)
        # Calculate team total touches for impact ratio
        team_total_touches = 0
        for pn, ps in full_agg.get(t_name, {}).items():
            team_total_touches += ps.get("touches", 0)
        team_total_touches = max(1, team_total_touches)

        for p in team.players:
            year_str = getattr(p, "year", "")
            if year_str != "Freshman":
                continue
            group = _pos_group(p.position)
            stats = full_agg.get(t_name, {}).get(p.name)
            if not stats or stats.get("games", 0) == 0:
                continue
            # 8 games minimum
            if stats["games"] < 8:
                continue
            # Team impact: how central was this freshman?
            player_touches = stats.get("touches", 0)
            impact = player_touches / team_total_touches
            s = _lateral_freshman_score(stats, group, wp, impact)
            s *= 0.985 + _program_prestige(team) * 0.0003
            if s > 0 and s > best_freshman_score:
                best_freshman_score = s
                best_freshman = (p, t_name, stats, group)

    if best_freshman:
        p, t_name, stats, group = best_freshman
        results.append(_make_award(
            "The Lateral National Freshman of the Year", "The Lateral Magazine",
            p, t_name, stats, group))


    # ── 5. TSN National Player of the Year ──────────────────────
    # Drama and narrative. Postseason weighted 2x.
    # Must have made playoffs or won conference.
    best_tsn = None
    best_tsn_score = -1.0
    for t_name, team in teams.items():
        wp = _team_win_pct(t_name, standings)
        if wp < 0.500:
            continue
        made_playoffs = _team_made_playoffs(season, t_name)
        is_conf_champ = _team_is_conf_champ(season, t_name)
        if not made_playoffs and not is_conf_champ:
            continue
        schedule_len = _get_team_schedule_len(season, t_name)
        for p in team.players:
            group = _pos_group(p.position)
            stats = full_agg.get(t_name, {}).get(p.name)
            if not stats or stats.get("games", 0) == 0:
                continue
            if stats["games"] < schedule_len * 0.60:
                continue
            ps_stats = postseason_agg.get(t_name, {}).get(p.name)
            s = _tsn_player_score(stats, group, ps_stats, made_playoffs)
            s *= 0.985 + _program_prestige(team) * 0.0003
            if s > 0 and s > best_tsn_score:
                best_tsn_score = s
                best_tsn = (p, t_name, stats, group)

    if best_tsn:
        p, t_name, stats, group = best_tsn
        results.append(_make_award(
            "TSN National Player of the Year", "The Sporting News",
            p, t_name, stats, group))


    # ── 6. TSN Defensive Player of the Year ─────────────────────
    # Most prestigious defensive media honor. Dominance against good teams.
    # Prefers pass rushers over volume tacklers. Postseason included.
    best_tsn_def = None
    best_tsn_def_score = -1.0
    for t_name, team in teams.items():
        schedule_len = _get_team_schedule_len(season, t_name)
        winning_opps = _count_winning_opponents_faced(season, t_name, standings)
        for p in team.players:
            group = _pos_group(p.position)
            if not _is_defensive(group):
                continue
            stats = full_agg.get(t_name, {}).get(p.name)
            if not stats or stats.get("games", 0) == 0:
                continue
            if stats["games"] < schedule_len * 0.60:
                continue
            vw_stats = vs_winning_agg.get(t_name, {}).get(p.name)
            ps_stats = postseason_agg.get(t_name, {}).get(p.name)
            s = _tsn_defense_score(stats, vw_stats, ps_stats, winning_opps)
            s *= 0.985 + _program_prestige(team) * 0.0003
            if s > 0 and s > best_tsn_def_score:
                best_tsn_def_score = s
                best_tsn_def = (p, t_name, stats, group)

    if best_tsn_def:
        p, t_name, stats, group = best_tsn_def
        results.append(_make_award(
            "TSN Defensive Player of the Year", "The Sporting News",
            p, t_name, stats, group))


    # ── 7. TSN Top Assistant Coach of the Year ─────────────────
    # The coordinator whose unit was most dominant this season.
    # OC: scored by team offensive production (yards, TDs, scoring).
    # DC: scored by team defensive dominance (PPG against, stop rate, TOs forced).
    # STC: scored by special teams impact (return yards, field position).
    # Winning record required. TSN bias: the coordinator who "made" the identity.
    coaching_staffs = getattr(season, 'coaching_staffs', {})
    if coaching_staffs:
        best_asst = None
        best_asst_score = -1.0

        for t_name, staff in coaching_staffs.items():
            rec = standings.get(t_name)
            if not rec:
                continue
            wp = _team_win_pct(t_name, standings)
            if wp < 0.500:
                continue  # winning record required
            games = max(1, rec.games_played)

            for role in ("oc", "dc", "stc"):
                card = staff.get(role)
                if card is None:
                    continue

                if role == "oc":
                    # OC: offensive production
                    ypg = rec.total_yards / games if hasattr(rec, 'total_yards') else 0
                    tpg = rec.total_touchdowns / games if hasattr(rec, 'total_touchdowns') else 0
                    ppg = rec.points_for / games
                    kp_ypg = rec.total_kick_pass_yards / games if hasattr(rec, 'total_kick_pass_yards') else 0
                    raw = ypg * 0.3 + tpg * 15 + ppg * 2 + kp_ypg * 0.15
                    reason_str = f"OC — {int(ypg)} ypg, {ppg:.1f} ppg"
                elif role == "dc":
                    # DC: defensive dominance
                    ppg_against = rec.points_against / games
                    stop_rate = rec.stop_rate if hasattr(rec, 'stop_rate') else 0
                    to_forced = rec.avg_turnovers_forced if hasattr(rec, 'avg_turnovers_forced') else 0
                    # Lower PPG against is better → invert
                    raw = (50 - ppg_against) * 3 + stop_rate * 0.8 + to_forced * 12
                    reason_str = f"DC — {ppg_against:.1f} ppg allowed, {stop_rate:.0f}% stop rate"
                else:  # stc
                    # STC: special teams impact (return production, field position)
                    # Use total return yards from player aggregation
                    team_kr_yds = 0
                    team_pr_yds = 0
                    for pn, ps in full_agg.get(t_name, {}).items():
                        team_kr_yds += ps.get("kick_return_yards", 0)
                        team_pr_yds += ps.get("punt_return_yards", 0)
                    ret_ypg = (team_kr_yds + team_pr_yds) / games
                    raw = ret_ypg * 1.5
                    reason_str = f"STC — {int(ret_ypg)} return ypg"

                # Unit results are the only basis for the award. No coach skill bonus.

                # Playoff bonus for TSN
                if _team_made_playoffs(season, t_name):
                    raw *= 1.10

                if raw > best_asst_score:
                    best_asst_score = raw
                    best_asst = (card, t_name, role, reason_str)

        if best_asst:
            card, t_name, role, reason_str = best_asst
            role_label = {"oc": "Offensive Coordinator",
                          "dc": "Defensive Coordinator",
                          "stc": "Special Teams Coordinator"}.get(role, role.upper())
            results.append({
                "award_name": "TSN Top Assistant Coach of the Year",
                "outlet": "The Sporting News",
                "player_name": card.full_name if hasattr(card, 'full_name') else str(card),
                "team_name": t_name,
                "position": role_label,
                "year_in_school": "",
                "overall_rating": card.overall if hasattr(card, 'overall') else 0,
                "reason": reason_str,
                "season_stats": {
                    "role": role,
                    "classification": getattr(card, 'classification', ''),
                    "team_wins": _team_wins(t_name, standings),
                },
                "is_coach_award": True,
            })

    return results
