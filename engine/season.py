"""
Season Simulation for Viperball Dynasty Mode

Handles:
- Schedule generation (round-robin, conference play, configurable game count)
- Season-long standings
- Weekly poll/rankings
- Playoff brackets
- Season metrics and statistics
- Championship resolution
"""

import json
import random
import math
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, field
from pathlib import Path

from engine.game_engine import ViperballEngine, Team, load_team_from_json
from engine.weather import generate_game_weather_full, describe_conditions, get_climate_zone, pick_overseas_classics
from engine.viperball_metrics import calculate_viperball_metrics
from engine.dtw import calculate_game_dtw
from engine.stable_hash import stable_hash
from engine.kick_pass_stats import split_kick_pass


FCS_PREFIXES = [
    "North", "South", "East", "West", "Central", "Upper", "Lower",
    "Greater", "New", "Old", "Fort", "Lake", "Mount", "River",
    "Saint", "Grand", "Little", "Big", "Prairie", "Desert",
]
FCS_ROOTS = [
    "Valley", "Ridge", "Creek", "Springs", "Falls", "Plains",
    "Bluff", "Hollow", "Crossing", "Harbor", "Haven", "Grove",
    "Meadow", "Summit", "Pines", "Oaks", "Willows", "Brook",
    "Field", "Dale", "Glen", "Hill", "Landing", "Bend",
]
FCS_SUFFIXES = [
    "State", "A&M", "Tech", "College", "University", "Institute",
    "Polytechnic", "Seminary", "Academy",
]
FCS_MASCOTS = [
    "Wolves", "Hawks", "Bears", "Wildcats", "Panthers", "Eagles",
    "Stallions", "Coyotes", "Owls", "Foxes", "Ravens", "Jaguars",
    "Rams", "Falcons", "Bobcats", "Bison", "Hornets", "Badgers",
    "Cougars", "Mustangs", "Lynx", "Otters", "Scorpions", "Herons",
]

_fcs_used_names: set = set()


def generate_fcs_team_name() -> Tuple[str, str]:
    """Generate a unique fictional FCS/lower-division school name and mascot."""
    for _ in range(200):
        style = random.choice(["prefix_root", "root_suffix", "prefix_root_suffix"])
        if style == "prefix_root":
            name = f"{random.choice(FCS_PREFIXES)} {random.choice(FCS_ROOTS)}"
        elif style == "root_suffix":
            name = f"{random.choice(FCS_ROOTS)} {random.choice(FCS_SUFFIXES)}"
        else:
            name = f"{random.choice(FCS_PREFIXES)} {random.choice(FCS_ROOTS)} {random.choice(FCS_SUFFIXES)}"
        if name not in _fcs_used_names:
            _fcs_used_names.add(name)
            mascot = random.choice(FCS_MASCOTS)
            return name, mascot
    num = random.randint(100, 999)
    name = f"Division II School #{num}"
    return name, "Generals"


def generate_fcs_team(name: str, mascot: str) -> Team:
    """Generate a weak FCS/lower-division Team object for schedule-fill games.

    These are throwaway teams with low ratings — the CVL team should win
    comfortably, just like real FBS vs FCS matchups.
    """
    from engine.game_engine import Player, derive_halo

    positions = [
        ("Viper", True), ("Viper", False), ("Viper", False),
        ("Zeroback", False), ("Zeroback", False), ("Zeroback", False),
        ("Halfback", False), ("Halfback", False), ("Halfback", False), ("Halfback", False),
        ("Wingback", False), ("Wingback", False), ("Wingback", False), ("Wingback", False),
        ("Slotback", False), ("Slotback", False), ("Slotback", False), ("Slotback", False),
        ("Keeper", False), ("Keeper", False), ("Keeper", False),
        ("Offensive Line", False), ("Offensive Line", False), ("Offensive Line", False),
        ("Offensive Line", False), ("Offensive Line", False), ("Offensive Line", False),
        ("Offensive Line", False), ("Offensive Line", False),
        ("Defensive Line", False), ("Defensive Line", False), ("Defensive Line", False),
        ("Defensive Line", False), ("Defensive Line", False), ("Defensive Line", False),
        ("Defensive Line", False),
    ]
    from engine.thirteen import ROSTER_SLOTS
    positions += [(pos, False) for pos in ROSTER_SLOTS]

    first_names = [
        "Anna", "Beth", "Clara", "Diana", "Elena", "Fiona", "Grace", "Holly",
        "Iris", "Julia", "Kate", "Lily", "Maya", "Nina", "Olivia", "Paige",
        "Quinn", "Rosa", "Sara", "Tina", "Uma", "Val", "Wendy", "Xena",
        "Yara", "Zoe", "Amber", "Brooke", "Celia", "Dawn", "Eve", "Faith",
        "Gwen", "Hope", "Ivy",
    ]
    last_names = [
        "Smith", "Jones", "Brown", "Davis", "Miller", "Wilson", "Moore", "Taylor",
        "Anderson", "Thomas", "Jackson", "White", "Harris", "Martin", "Garcia",
        "Clark", "Lewis", "Lee", "Walker", "Hall", "Allen", "Young", "King",
        "Wright", "Lopez", "Hill", "Scott", "Green", "Adams", "Baker",
        "Nelson", "Carter", "Mitchell", "Perez", "Roberts",
    ]

    is_upset_team = random.randint(1, 100) == 1
    if is_upset_team:
        stat_low, stat_high = 45, 70
    else:
        stat_low, stat_high = 10, 30

    players = []
    used_nums: set = set()
    for i, (pos, is_viper) in enumerate(positions):
        num = 1 if is_viper and i == 0 else None
        while num is None or num in used_nums:
            num = random.randint(2, 99)
        used_nums.add(num)

        base = random.randint(stat_low, stat_high)
        p_name = f"{random.choice(first_names)} {random.choice(last_names)}"
        year = random.choice(["Freshman", "Sophomore", "Junior", "Senior"])

        players.append(Player(
            number=num,
            name=p_name,
            position=pos,
            speed=base + random.randint(-5, 10),
            stamina=base + random.randint(-5, 10),
            kicking=base + random.randint(-10, 5),
            lateral_skill=base + random.randint(-5, 5),
            tackling=base + random.randint(-5, 10),
            agility=base + random.randint(-5, 5),
            power=base + random.randint(-5, 5),
            awareness=base + random.randint(-5, 5),
            hands=base + random.randint(-5, 5),
            kick_power=base + random.randint(-10, 5),
            kick_accuracy=base + random.randint(-10, 5),
            archetype="",
            year=year,
        ))

    abbrev = "".join(w[0] for w in name.split()[:3]).upper()
    avg_speed = sum(p.speed for p in players) // len(players)
    avg_stamina = sum(p.stamina for p in players) // len(players)
    kicking = sum(p.kicking for p in players) // len(players)
    lateral = sum(p.lateral_skill for p in players) // len(players)
    defense = sum(p.tackling for p in players) // len(players)

    prestige = random.randint(30, 55) if is_upset_team else random.randint(5, 15)

    team = Team(
        name=name,
        abbreviation=abbrev,
        mascot=mascot,
        players=players,
        avg_speed=avg_speed,
        avg_stamina=avg_stamina,
        kicking_strength=kicking,
        lateral_proficiency=lateral,
        defensive_strength=defense,
        offense_style="balanced",
        defense_style="base_defense",
        st_scheme="aces",
        prestige=prestige,
    )
    h_off, h_def = derive_halo(prestige)
    team.halo_offense = h_off
    team.halo_defense = h_def
    return team


@dataclass
class TeamRecord:
    """Season record for a single team"""
    team_name: str
    wins: int = 0
    losses: int = 0
    ties: int = 0
    points_for: float = 0.0
    points_against: float = 0.0
    conference: str = ""

    # Fan-friendly analytics accumulators
    total_team_rating: float = 0.0   # Team Rating (0-100, like SP+/Madden)
    total_ppd: float = 0.0           # Points Per Drive
    total_conversion_pct: float = 0.0  # 3rd+ down conversion %
    total_lateral_pct: float = 0.0   # Lateral chain completion %
    total_explosive: float = 0.0     # Explosive plays (15+ yards)
    total_to_margin: float = 0.0     # Turnover margin
    total_avg_start: float = 0.0     # Avg starting field position
    games_played: int = 0

    # Series (engine/native_stats.py): sets of six downs, how many gained
    # the 20 yards or scored, and the downs it took. Old saves start at 0.
    total_series: int = 0
    total_series_converted: int = 0
    total_conversion_downs: int = 0
    total_sixth_down_plays: int = 0
    total_sixth_down_went: int = 0
    total_sixth_down_converted: int = 0

    # Defensive impact season accumulators
    total_bonus_possessions: int = 0
    total_bonus_scores: int = 0
    total_turnovers_forced_all: int = 0  # all TOs (fumbles + TOD + INTs)
    total_defensive_stops: int = 0
    total_opponent_drives: int = 0

    # Legacy accumulators (kept for backward compat with saved data)
    total_opi: float = 0.0
    total_territory: float = 0.0
    total_pressure: float = 0.0
    total_chaos: float = 0.0
    total_kicking: float = 0.0
    total_drive_quality: float = 0.0
    total_turnover_impact: float = 0.0

    conf_wins: int = 0
    conf_losses: int = 0
    conf_ties: int = 0

    offense_style: str = "balanced"
    defense_style: str = "swarm"

    # V2.4: Defensive prestige tracking
    # Tracks INTs forced per game (rolling window) for No-Fly Zone status
    defensive_ints_history: list = field(default_factory=list)
    no_fly_zone: bool = False  # True if team earned "No-Fly Zone" status

    # V2.5: Additional defensive prestige tiers
    # Brick Wall: hold opponents under 200 rushing yards 3 consecutive games
    rushing_yards_allowed_history: list = field(default_factory=list)
    brick_wall: bool = False

    # Turnover Machine: force 4+ turnovers in 3 consecutive games
    turnovers_forced_history: list = field(default_factory=list)
    turnover_machine: bool = False

    # DYE (Delta Yards Efficiency) season accumulators
    dye_penalized_drives: int = 0
    dye_penalized_yards: int = 0
    dye_penalized_scores: int = 0
    dye_boosted_drives: int = 0
    dye_boosted_yards: int = 0
    dye_boosted_scores: int = 0
    dye_neutral_drives: int = 0
    dye_neutral_yards: int = 0
    dye_neutral_scores: int = 0
    dye_total_delta_yards: int = 0
    dye_opponent_boosted_scores: int = 0
    dye_wins_despite_penalty: int = 0
    bonus_poss_total: int = 0
    bonus_poss_scores: int = 0
    bonus_poss_yards: int = 0
    opponent_bonus_poss_scores: int = 0

    # Conversion-by-zone season accumulators (4D/5D/6D × 4 zones)
    conv_zone_own_deep_4d_att: int = 0
    conv_zone_own_deep_4d_conv: int = 0
    conv_zone_own_deep_5d_att: int = 0
    conv_zone_own_deep_5d_conv: int = 0
    conv_zone_own_deep_6d_att: int = 0
    conv_zone_own_deep_6d_conv: int = 0
    conv_zone_own_half_4d_att: int = 0
    conv_zone_own_half_4d_conv: int = 0
    conv_zone_own_half_5d_att: int = 0
    conv_zone_own_half_5d_conv: int = 0
    conv_zone_own_half_6d_att: int = 0
    conv_zone_own_half_6d_conv: int = 0
    conv_zone_opp_half_4d_att: int = 0
    conv_zone_opp_half_4d_conv: int = 0
    conv_zone_opp_half_5d_att: int = 0
    conv_zone_opp_half_5d_conv: int = 0
    conv_zone_opp_half_6d_att: int = 0
    conv_zone_opp_half_6d_conv: int = 0
    conv_zone_opp_deep_4d_att: int = 0
    conv_zone_opp_deep_4d_conv: int = 0
    conv_zone_opp_deep_5d_att: int = 0
    conv_zone_opp_deep_5d_conv: int = 0
    conv_zone_opp_deep_6d_att: int = 0
    conv_zone_opp_deep_6d_conv: int = 0

    # KenPom-style efficiency accumulators (raw per-game stats summed)
    # Populated from game_stats dict passed through add_game_result
    kp_own_drives: int = 0           # Total offensive drives
    kp_total_plays: int = 0          # Total offensive plays
    kp_rushing_yards: int = 0        # Total rushing yards
    kp_rushing_carries: int = 0      # Total rushing carries
    kp_kick_pass_att: int = 0        # Kick pass attempts
    kp_kick_pass_comp: int = 0       # Kick pass completions
    kp_kick_pass_yards: int = 0      # Kick pass yards
    kp_dk_att: int = 0               # Drop kick attempts
    kp_dk_made: int = 0              # Drop kicks made
    kp_pk_att: int = 0               # Place kick attempts
    kp_pk_made: int = 0              # Place kicks made
    kp_turnovers_committed: int = 0  # Own turnovers (fumbles + INTs)
    kp_lateral_chains: int = 0       # Lateral chain attempts
    kp_lateral_success: int = 0      # Successful lateral chains
    kp_penalties_against: int = 0    # Penalties on this team (opponent's free yards)
    kp_penalty_yards_against: int = 0  # Penalty yards benefiting opponent
    kp_opp_points: float = 0.0      # Points allowed (same as points_against, kept for clarity)
    kp_opp_plays: int = 0           # Opponent total plays
    kp_opp_dk_att: int = 0          # Opponent drop kick attempts
    kp_opp_dk_made: int = 0         # Opponent drop kicks made
    kp_opp_pk_att: int = 0          # Opponent place kick attempts
    kp_opp_pk_made: int = 0         # Opponent place kicks made
    kp_opp_rushing_yards: int = 0   # Opponent rushing yards
    kp_opp_kick_pass_comp: int = 0  # Opponent kick pass completions
    kp_opp_kick_pass_att: int = 0   # Opponent kick pass attempts

    # Delta profile season accumulators
    total_delta_yds: float = 0.0
    total_team_kill_drives: int = 0
    total_team_drives_for_kill: int = 0
    total_opp_kill_drives: int = 0
    total_opp_drives_for_kill: int = 0

    # DTW (Deserve to Win) season accumulators
    dtw_expected_wins: float = 0.0     # Sum of DTW% across all games
    dtw_lucky_wins: int = 0            # Won when DTW < 50%
    dtw_unlucky_losses: int = 0        # Lost when DTW > 50%
    dtw_total_pk_efficiency: float = 0.0  # Sum of penalty-kill efficiency
    dtw_total_mess_rate: float = 0.0   # Sum of mess rates
    dtw_game_log: list = field(default_factory=list)  # Per-game DTW entries

    # Streak tracking (for dynamic prestige)
    win_streak: int = 0
    loss_streak: int = 0

    def add_game_result(self, won: Optional[bool], points_for: float, points_against: float,
                        metrics: Dict, is_conference_game: bool = False,
                        defensive_ints: int = 0,
                        rushing_yards_allowed: int = 0,
                        turnovers_forced: int = 0,
                        dye_data: Optional[Dict] = None,
                        opponent_dye_data: Optional[Dict] = None,
                        bonus_data: Optional[Dict] = None,
                        opponent_bonus_data: Optional[Dict] = None,
                        game_stats: Optional[Dict] = None,
                        opp_game_stats: Optional[Dict] = None,
                        dtw_pct: Optional[float] = None,
                        dtw_dye_breakdown: Optional[Dict] = None,
                        opponent_name: str = ""):
        if won is None:
            self.ties += 1
            self.win_streak = 0
            self.loss_streak = 0
            if is_conference_game:
                self.conf_ties += 1
        elif won:
            self.wins += 1
            self.win_streak += 1
            self.loss_streak = 0
            if is_conference_game:
                self.conf_wins += 1
        else:
            self.losses += 1
            self.loss_streak += 1
            self.win_streak = 0
            if is_conference_game:
                self.conf_losses += 1

        self.points_for += points_for
        self.points_against += points_against

        # Accumulate fan-friendly metrics
        self.total_team_rating += metrics.get('team_rating', metrics.get('opi', 0.0))
        self.total_ppd += metrics.get('ppd', metrics.get('drive_quality', 0.0))
        self.total_conversion_pct += metrics.get('conversion_pct', metrics.get('pressure_index', 0.0))
        self.total_lateral_pct += metrics.get('lateral_pct', 0.0)
        self.total_explosive += metrics.get('explosive_plays', 0.0)
        self.total_to_margin += metrics.get('to_margin', 0.0)
        self.total_avg_start += metrics.get('avg_start', 25.0)

        # Defensive impact accumulators
        def_impact = metrics.get('defensive_impact', {})
        self.total_bonus_possessions += def_impact.get('bonus_possessions', 0)
        self.total_bonus_scores += def_impact.get('bonus_scores', 0)
        self.total_turnovers_forced_all += def_impact.get('turnovers_forced', 0)
        self.total_defensive_stops += def_impact.get('defensive_stops', 0)
        self.total_opponent_drives += def_impact.get('opponent_drives', 0)

        # Legacy accumulators (for backward compat)
        self.total_opi += metrics.get('team_rating', metrics.get('opi', 0.0))
        self.total_territory += metrics.get('territory_rating', 0.0)
        self.total_pressure += metrics.get('pressure_index', 0.0)
        self.total_chaos += metrics.get('chaos_factor', 0.0)
        self.total_kicking += metrics.get('kicking_efficiency', 0.0)
        self.total_drive_quality += metrics.get('drive_quality', 0.0)
        self.total_turnover_impact += metrics.get('turnover_impact', 0.0)
        self.games_played += 1

        # V2.4: Defensive prestige — track INTs forced and check for No-Fly Zone
        if defensive_ints > 0 or self.defensive_ints_history:
            self.defensive_ints_history.append(defensive_ints)
            self._check_no_fly_zone()

        # V2.5: Track additional defensive prestige tiers
        self.rushing_yards_allowed_history.append(rushing_yards_allowed)
        self._check_brick_wall()
        self.turnovers_forced_history.append(turnovers_forced)
        self._check_turnover_machine()

        if dye_data:
            pen = dye_data.get("penalty_kill", {})
            bst = dye_data.get("power_play", {})
            neu = dye_data.get("neutral", {})
            self.dye_penalized_drives += pen.get("count", 0)
            self.dye_penalized_yards += pen.get("total_yards", 0)
            self.dye_penalized_scores += pen.get("scores", 0)
            self.dye_boosted_drives += bst.get("count", 0)
            self.dye_boosted_yards += bst.get("total_yards", 0)
            self.dye_boosted_scores += bst.get("scores", 0)
            self.dye_neutral_drives += neu.get("count", 0)
            self.dye_neutral_yards += neu.get("total_yards", 0)
            self.dye_neutral_scores += neu.get("scores", 0)

        if opponent_dye_data:
            opp_bst = opponent_dye_data.get("power_play", {})
            self.dye_opponent_boosted_scores += opp_bst.get("scores", 0)

        if dye_data and won:
            pen = dye_data.get("penalty_kill", {})
            if pen.get("count", 0) > 0:
                self.dye_wins_despite_penalty += 1

        self.dye_total_delta_yards += metrics.get("delta_yards_raw", 0)

        # Conversion-by-zone accumulators
        conv_zones = metrics.get('conversion_by_zone', {})
        for zone_key in ('own_deep', 'own_half', 'opp_half', 'opp_deep'):
            zd = conv_zones.get(zone_key, {})
            for down in (4, 5, 6):
                att_key = f"d{down}_att"
                conv_key = f"d{down}_conv"
                field_att = f"conv_zone_{zone_key}_{down}d_att"
                field_conv = f"conv_zone_{zone_key}_{down}d_conv"
                setattr(self, field_att, getattr(self, field_att, 0) + zd.get(att_key, 0))
                setattr(self, field_conv, getattr(self, field_conv, 0) + zd.get(conv_key, 0))

        # Delta profile accumulators
        delta = metrics.get('delta_profile', {})
        self.total_delta_yds += delta.get('delta_yds', 0)
        team_drives_count = delta.get('team_drives', 0)
        opp_drives_count = delta.get('opp_drives', 0)
        team_kill_pct = delta.get('team_kill_pct', 0)
        opp_kill_pct = delta.get('opp_kill_pct', 0)
        # Convert % back to raw counts for accurate season totals
        if team_drives_count > 0:
            self.total_team_kill_drives += round(team_kill_pct / 100 * team_drives_count)
            self.total_team_drives_for_kill += team_drives_count
        if opp_drives_count > 0:
            self.total_opp_kill_drives += round(opp_kill_pct / 100 * opp_drives_count)
            self.total_opp_drives_for_kill += opp_drives_count

        if bonus_data:
            self.bonus_poss_total += bonus_data.get("count", 0)
            self.bonus_poss_scores += bonus_data.get("scores", 0)
            self.bonus_poss_yards += bonus_data.get("yards", 0)
        if opponent_bonus_data:
            self.opponent_bonus_poss_scores += opponent_bonus_data.get("scores", 0)

        # ── KenPom-style raw stat accumulation ──
        gs = game_stats or {}
        ogs = opp_game_stats or {}
        nat = gs.get("native") or {}
        if nat:
            self.total_series = getattr(self, "total_series", 0) + nat.get("series", 0)
            self.total_series_converted = getattr(self, "total_series_converted", 0) + nat.get("series_converted", 0)
            self.total_conversion_downs = getattr(self, "total_conversion_downs", 0) + round(
                nat.get("downs_per_conversion", 0) * nat.get("series_converted", 0))
            six = nat.get("sixth_down") or {}
            self.total_sixth_down_plays = getattr(self, "total_sixth_down_plays", 0) + six.get("plays", 0)
            self.total_sixth_down_went = getattr(self, "total_sixth_down_went", 0) + six.get("went_for_it", 0)
            self.total_sixth_down_converted = getattr(self, "total_sixth_down_converted", 0) + six.get("converted", 0)
        self.kp_total_plays += gs.get("total_plays", 0)
        self.kp_rushing_yards += gs.get("rushing_yards", 0)
        self.kp_rushing_carries += gs.get("rushing_carries", 0)
        self.kp_kick_pass_att += gs.get("kick_passes_attempted", 0)
        self.kp_kick_pass_comp += gs.get("kick_passes_completed", 0)
        self.kp_kick_pass_yards += gs.get("kick_pass_yards", 0)
        self.kp_dk_att += gs.get("drop_kicks_attempted", 0)
        self.kp_dk_made += gs.get("drop_kicks_made", 0)
        self.kp_pk_att += gs.get("place_kicks_attempted", 0)
        self.kp_pk_made += gs.get("place_kicks_made", 0)
        self.kp_turnovers_committed += (gs.get("fumbles_lost", 0)
                                        + gs.get("kick_pass_interceptions", 0)
                                        + gs.get("lateral_interceptions", 0))
        self.kp_lateral_chains += gs.get("lateral_chains", 0)
        self.kp_lateral_success += gs.get("successful_laterals", 0)
        self.kp_penalties_against += gs.get("penalties", 0)
        self.kp_penalty_yards_against += gs.get("penalty_yards", 0)

        # Use recorded offensive drives, including an explicit zero.
        # Older payloads without a drive count retain the legacy estimate.
        own_drives = delta.get("team_drives")
        if own_drives is None:
            own_drives = max(def_impact.get("opponent_drives", 0), gs.get("total_plays", 0) // 6)
        self.kp_own_drives += own_drives

        # Opponent stats
        self.kp_opp_points += points_against
        self.kp_opp_plays += ogs.get("total_plays", 0)
        self.kp_opp_dk_att += ogs.get("drop_kicks_attempted", 0)
        self.kp_opp_dk_made += ogs.get("drop_kicks_made", 0)
        self.kp_opp_pk_att += ogs.get("place_kicks_attempted", 0)
        self.kp_opp_pk_made += ogs.get("place_kicks_made", 0)
        self.kp_opp_rushing_yards += ogs.get("rushing_yards", 0)
        self.kp_opp_kick_pass_comp += ogs.get("kick_passes_completed", 0)
        self.kp_opp_kick_pass_att += ogs.get("kick_passes_attempted", 0)

        # ── DTW (Deserve to Win) accumulation ──
        if dtw_pct is not None:
            self.dtw_expected_wins += dtw_pct
            if won and dtw_pct < 0.50:
                self.dtw_lucky_wins += 1
            if not won and won is not None and dtw_pct > 0.50:
                self.dtw_unlucky_losses += 1
            if dtw_dye_breakdown:
                self.dtw_total_pk_efficiency += dtw_dye_breakdown.get("pk_efficiency", 1.0)
                self.dtw_total_mess_rate += dtw_dye_breakdown.get("mess_rate", 0.0)
            self.dtw_game_log.append({
                "opponent": opponent_name,
                "dtw_pct": round(dtw_pct, 4),
                "won": bool(won) if won is not None else False,
                "pf": points_for,
                "pa": points_against,
                "lucky_win": bool(won) and dtw_pct < 0.50,
                "unlucky_loss": (won is not None and not won and dtw_pct > 0.50),
            })

    # ── DTW season properties ──

    @property
    def dtw_luck_differential(self) -> float:
        """Actual wins minus expected wins. Positive = lucky."""
        return round(self.wins - self.dtw_expected_wins, 1)

    @property
    def dtw_expected_win_pct(self) -> float:
        """Expected win percentage based on DTW model."""
        return round(self.dtw_expected_wins / self.games_played, 3) if self.games_played > 0 else 0.0

    @property
    def dtw_avg_pk_efficiency(self) -> float:
        """Average penalty-kill efficiency (>1.0 = elite under delta pressure)."""
        return round(self.dtw_total_pk_efficiency / self.games_played, 2) if self.games_played > 0 else 1.0

    @property
    def dtw_avg_mess_rate(self) -> float:
        """Average mess rate (lower = more consistent across delta contexts)."""
        return round(self.dtw_total_mess_rate / self.games_played, 1) if self.games_played > 0 else 0.0

    @property
    def dtw_record(self) -> str:
        """Expected record string like '8.3-4.7'."""
        xw = self.dtw_expected_wins
        gp = self.games_played
        return f"{xw:.1f}-{gp - xw:.1f}" if gp > 0 else "0.0-0.0"

    # ── Fan-friendly metric averages ──

    @property
    def avg_team_rating(self) -> float:
        return self.total_team_rating / self.games_played if self.games_played > 0 else 0.0

    @property
    def avg_ppd(self) -> float:
        return self.total_ppd / self.games_played if self.games_played > 0 else 0.0

    @property
    def avg_conversion_pct(self) -> float:
        return self.total_conversion_pct / self.games_played if self.games_played > 0 else 0.0

    @property
    def avg_lateral_pct(self) -> float:
        return self.total_lateral_pct / self.games_played if self.games_played > 0 else 0.0

    @property
    def avg_explosive(self) -> float:
        return self.total_explosive / self.games_played if self.games_played > 0 else 0.0

    @property
    def avg_to_margin(self) -> float:
        return self.total_to_margin / self.games_played if self.games_played > 0 else 0.0

    @property
    def avg_start_position(self) -> float:
        return self.total_avg_start / self.games_played if self.games_played > 0 else 25.0

    # ── Defensive impact season averages ──

    @property
    def avg_bonus_possessions(self) -> float:
        return self.total_bonus_possessions / self.games_played if self.games_played > 0 else 0.0

    @property
    def bonus_conv_rate(self) -> float:
        return round(self.total_bonus_scores / max(1, self.total_bonus_possessions) * 100, 1) if self.total_bonus_possessions else 0.0

    @property
    def avg_turnovers_forced(self) -> float:
        return self.total_turnovers_forced_all / self.games_played if self.games_played > 0 else 0.0

    @property
    def stop_rate(self) -> float:
        return round(self.total_defensive_stops / max(1, self.total_opponent_drives) * 100, 1) if self.total_opponent_drives else 0.0

    # ── Conversion by field zone (season-level) ──

    @property
    def season_conversion_by_zone(self) -> Dict:
        """Season-aggregate conversion rates by field zone and down."""
        zones = {}
        for zone_key in ('own_deep', 'own_half', 'opp_half', 'opp_deep'):
            zone = {}
            for down in (4, 5, 6):
                att = getattr(self, f"conv_zone_{zone_key}_{down}d_att", 0)
                conv = getattr(self, f"conv_zone_{zone_key}_{down}d_conv", 0)
                pct = round(conv / att * 100, 1) if att > 0 else 0.0
                zone[f"d{down}_att"] = att
                zone[f"d{down}_conv"] = conv
                zone[f"d{down}_pct"] = pct
            zones[zone_key] = zone
        return zones

    @property
    def season_series_pct(self) -> float:
        """Share of sets of six downs that gained the 20 yards or scored."""
        n = getattr(self, "total_series", 0)
        return round(100.0 * getattr(self, "total_series_converted", 0) / n, 1) if n else 0.0

    @property
    def season_downs_per_conversion(self) -> float:
        """The average down a converted set was gained on."""
        c = getattr(self, "total_series_converted", 0)
        return round(getattr(self, "total_conversion_downs", 0) / c, 2) if c else 0.0

    @property
    def season_5d_pct(self) -> float:
        """Overall 5th-down conversion rate across all zones."""
        total_att = sum(getattr(self, f"conv_zone_{z}_5d_att", 0)
                        for z in ('own_deep', 'own_half', 'opp_half', 'opp_deep'))
        total_conv = sum(getattr(self, f"conv_zone_{z}_5d_conv", 0)
                         for z in ('own_deep', 'own_half', 'opp_half', 'opp_deep'))
        return round(total_conv / total_att * 100, 1) if total_att > 0 else 0.0

    @property
    def season_5d_own_deep_pct(self) -> float:
        """5th-down conversion rate from own deep (1-25) — the survival metric."""
        att = self.conv_zone_own_deep_5d_att
        conv = self.conv_zone_own_deep_5d_conv
        return round(conv / att * 100, 1) if att > 0 else 0.0

    @property
    def season_kill_pct(self) -> float:
        """Season KILL% — drives ending in total failure."""
        return round(self.total_team_kill_drives / max(1, self.total_team_drives_for_kill) * 100, 1)

    @property
    def season_opp_kill_pct(self) -> float:
        """Season opponent KILL%."""
        return round(self.total_opp_kill_drives / max(1, self.total_opp_drives_for_kill) * 100, 1)

    @property
    def avg_delta_yds(self) -> float:
        """Net yards per game (team yards minus opponent yards). Displayed as 'Net YPG'."""
        return round(self.total_delta_yds / self.games_played, 1) if self.games_played > 0 else 0.0

    # ── Legacy property aliases (backward compat) ──

    @property
    def avg_opi(self) -> float:
        return self.avg_team_rating

    @property
    def avg_territory(self) -> float:
        return self.total_territory / self.games_played if self.games_played > 0 else 0.0

    @property
    def avg_pressure(self) -> float:
        return self.total_pressure / self.games_played if self.games_played > 0 else 0.0

    @property
    def avg_chaos(self) -> float:
        return self.total_chaos / self.games_played if self.games_played > 0 else 0.0

    @property
    def avg_kicking(self) -> float:
        return self.total_kicking / self.games_played if self.games_played > 0 else 0.0

    @property
    def avg_drive_quality(self) -> float:
        return self.total_drive_quality / self.games_played if self.games_played > 0 else 0.0

    @property
    def avg_turnover_impact(self) -> float:
        return self.total_turnover_impact / self.games_played if self.games_played > 0 else 0.0

    @property
    def dye_season_summary(self) -> Dict:
        pen_ypd = round(self.dye_penalized_yards / max(1, self.dye_penalized_drives), 1) if self.dye_penalized_drives else 0.0
        bst_ypd = round(self.dye_boosted_yards / max(1, self.dye_boosted_drives), 1) if self.dye_boosted_drives else 0.0
        neu_ypd = round(self.dye_neutral_yards / max(1, self.dye_neutral_drives), 1) if self.dye_neutral_drives else 0.0
        pen_score_rate = round(self.dye_penalized_scores / max(1, self.dye_penalized_drives) * 100, 1) if self.dye_penalized_drives else 0.0
        bst_score_rate = round(self.dye_boosted_scores / max(1, self.dye_boosted_drives) * 100, 1) if self.dye_boosted_drives else 0.0
        neu_score_rate = round(self.dye_neutral_scores / max(1, self.dye_neutral_drives) * 100, 1) if self.dye_neutral_drives else 0.0

        baseline = neu_ypd if neu_ypd > 0 else pen_ypd
        dye_pen = round(pen_ypd / baseline, 2) if baseline > 0 and self.dye_penalized_drives > 0 else None
        dye_bst = round(bst_ypd / baseline, 2) if baseline > 0 and self.dye_boosted_drives > 0 else None

        net_impact = 0
        if neu_ypd > 0:
            net_impact += (pen_ypd - neu_ypd) * self.dye_penalized_drives
            net_impact += (bst_ypd - neu_ypd) * self.dye_boosted_drives
        net_impact = round(net_impact, 0)

        # Season Mess Rate: PP% - Kill Rate
        if self.dye_boosted_drives > 0 and self.dye_penalized_drives > 0:
            season_mess_rate = round(bst_score_rate - pen_score_rate, 1)
        else:
            season_mess_rate = None

        return {
            "penalty_kill": {"drives": self.dye_penalized_drives, "yards": self.dye_penalized_yards,
                             "scores": self.dye_penalized_scores, "ypd": pen_ypd, "score_rate": pen_score_rate},
            "power_play": {"drives": self.dye_boosted_drives, "yards": self.dye_boosted_yards,
                           "scores": self.dye_boosted_scores, "ypd": bst_ypd, "score_rate": bst_score_rate},
            "neutral": {"drives": self.dye_neutral_drives, "yards": self.dye_neutral_yards,
                        "scores": self.dye_neutral_scores, "ypd": neu_ypd, "score_rate": neu_score_rate},
            "pk_efficiency": dye_pen,
            "pp_efficiency": dye_bst,
            "mess_rate": season_mess_rate,
            "net_yard_impact": net_impact,
            "total_delta_yards": self.dye_total_delta_yards,
            "opponent_power_play_scores": self.dye_opponent_boosted_scores,
            "wins_despite_penalty": self.dye_wins_despite_penalty,
            "bonus_poss": {"total": self.bonus_poss_total, "scores": self.bonus_poss_scores, "yards": self.bonus_poss_yards},
            "opponent_bonus_scores": self.opponent_bonus_poss_scores,
        }

    @property
    def win_percentage(self) -> float:
        total_games = self.wins + self.losses + self.ties
        return (self.wins + 0.5 * self.ties) / total_games if total_games > 0 else 0.0

    @property
    def conf_win_percentage(self) -> float:
        total = self.conf_wins + self.conf_losses + self.conf_ties
        return (self.conf_wins + 0.5 * self.conf_ties) / total if total > 0 else 0.0

    @property
    def point_differential(self) -> float:
        total_games = self.wins + self.losses + self.ties
        return (self.points_for - self.points_against) / total_games if total_games > 0 else 0.0

    @property
    def record_str(self) -> str:
        if self.ties:
            return f"{self.wins}-{self.losses}-{self.ties}"
        return f"{self.wins}-{self.losses}"

    @property
    def conf_record_str(self) -> str:
        if self.conf_ties:
            return f"{self.conf_wins}-{self.conf_losses}-{self.conf_ties}"
        return f"{self.conf_wins}-{self.conf_losses}"

    # ── KenPom-style efficiency metrics ──

    def kenpom_metrics(self) -> Dict:
        """Compute KenPom-style efficiency breakout from season accumulators.

        Returns a dict with all KenPom columns mapped to Viperball equivalents.
        Not opponent-adjusted (that requires league-wide context).
        """
        gp = max(1, self.games_played)
        own_drives = max(1, self.kp_own_drives)
        opp_drives = max(1, self.total_opponent_drives)

        # ── Offense ──
        # Raw O: points per drive × 10 (KenPom uses per-100-possessions)
        raw_o = round(self.points_for / own_drives * 10, 1)
        # Raw D: opponent points per drive × 10
        raw_d = round(self.kp_opp_points / opp_drives * 10, 1)

        # Effective Kick% (EK%): kick success weighted by value
        # DK worth 5/3 of PK (5pts vs 3pts), so weight DK makes by 5/3
        total_kick_att = max(1, self.kp_dk_att + self.kp_pk_att)
        ek_pct = round((self.kp_dk_made * (5/3) + self.kp_pk_made) /
                       total_kick_att * 100, 1)
        # Opponent EK%
        opp_kick_att = max(1, self.kp_opp_dk_att + self.kp_opp_pk_att)
        opp_ek_pct = round((self.kp_opp_dk_made * (5/3) + self.kp_opp_pk_made) /
                          opp_kick_att * 100, 1)

        # TO% (turnover rate per drive)
        to_pct = round(self.kp_turnovers_committed / own_drives * 100, 1)
        # TOD% (forced turnover rate per opponent drive)
        tod_pct = round(self.total_turnovers_forced_all / opp_drives * 100, 1)

        # Lateral Recovery% (successful laterals / attempted)
        lr_pct = round(self.kp_lateral_success / max(1, self.kp_lateral_chains) * 100, 1)

        # Free Down Rate (penalty first downs per play — like FTR)
        # This is penalties drawn AGAINST the opponent per own play
        total_plays = max(1, self.kp_total_plays)
        fdr = round(self.kp_penalties_against / total_plays * 100, 1)

        # Rush/Lateral Efficiency: yards per carry
        rle = round(self.kp_rushing_yards / max(1, self.kp_rushing_carries), 1)
        # Opponent R/L Efficiency
        opp_rle = round(self.kp_opp_rushing_yards / max(1, gp * 15), 1)  # rough: ~15 carries/game

        # Kick Pass%: completion rate
        kp_pct = round(self.kp_kick_pass_comp / max(1, self.kp_kick_pass_att) * 100, 1)
        # Opponent KP%
        opp_kp_pct = round(self.kp_opp_kick_pass_comp / max(1, self.kp_opp_kick_pass_att) * 100, 1)

        # Adjusted Tempo: plays per game
        adj_tempo = round(self.kp_total_plays / gp, 0)

        # ── Net Efficiency (the single most important KenPom number) ──
        net_rating = round(raw_o - raw_d, 1)

        # ── Pythagorean Win% ──
        # Expected record from scoring margin (PF^2 / (PF^2 + PA^2))
        pf = max(0.1, self.points_for)
        pa = max(0.1, self.points_against)
        pythag_wp = round(pf ** 2 / (pf ** 2 + pa ** 2), 3)
        pythag_wins = round(pythag_wp * gp, 1)
        # Luck = actual wins - pythagorean wins
        luck = round(self.wins - pythag_wins, 1)

        # ── Scoring margin per game ──
        scoring_margin = round((self.points_for - self.points_against) / gp, 1)

        # ── Kick Pass Yards per Attempt (like yards per 3PA) ──
        kp_ypa = round(self.kp_kick_pass_yards / max(1, self.kp_kick_pass_att), 1)

        # ── Defensive efficiency breakdown ──
        # Stop rate: opponent drives held without scoring
        stop_rate = round(self.total_defensive_stops / max(1, self.total_opponent_drives) * 100, 1)
        # Bonus conversion rate: defense-created drives that result in scores
        bonus_conv = round(self.total_bonus_scores / max(1, self.total_bonus_possessions) * 100, 1)

        # ── DTW-derived metrics ──
        dtw_xwins = round(self.dtw_expected_wins, 1)
        dtw_luck = round(self.wins - self.dtw_expected_wins, 1)

        return {
            # Core efficiency (the KenPom "big 4")
            "raw_o": raw_o,            # Offensive efficiency (pts per 10 drives)
            "raw_d": raw_d,            # Defensive efficiency (opp pts per 10 drives)
            "net_rating": net_rating,  # Net efficiency (raw_o - raw_d) ← KEY
            "adj_tempo": adj_tempo,    # Plays per game

            # Four Factors (Viperball equivalents)
            "ek_pct": ek_pct,          # Effective Kick% (like eFG%)
            "opp_ek_pct": opp_ek_pct,  # Opponent EK% (like eFGD)
            "to_pct": to_pct,          # Turnover% per drive
            "tod_pct": tod_pct,        # Forced TO% per opponent drive
            "lr_pct": lr_pct,          # Lateral Recovery% (like OR%)
            "fdr": fdr,                # Free Down Rate (like FTR)

            # Skill breakdown
            "rle": rle,                # Rush/Lateral yards per carry
            "opp_rle": opp_rle,        # Opponent rush efficiency
            "kp_pct": kp_pct,          # Kick Pass completion %
            "opp_kp_pct": opp_kp_pct,  # Opponent KP%
            "kp_ypa": kp_ypa,          # Kick Pass yards per attempt

            # Defense
            "stop_rate": stop_rate,    # % of opponent drives stopped
            "bonus_conv": bonus_conv,  # % of bonus possessions converted

            # Record & luck
            "pythag_wp": pythag_wp,    # Pythagorean expected win%
            "pythag_wins": pythag_wins,  # Expected wins from scoring margin
            "luck": luck,              # Actual wins - pythagorean wins
            "scoring_margin": scoring_margin,  # Points per game margin

            # DTW luck (delta-adjusted — more sophisticated than Pythagorean)
            "dtw_xwins": dtw_xwins,    # Expected wins from DTW model
            "dtw_luck": dtw_luck,      # Actual - DTW expected
        }

    def _check_no_fly_zone(self):
        """V2.4: Check if team has earned No-Fly Zone defensive prestige.

        If a team records 2+ interceptions in 3 consecutive games, they earn
        the "No-Fly Zone" status for the rest of the season.

        Effect: Opposing Zerobacks get a "Rattled" modifier (-5% accuracy)
        when attempting deep kick passes against this defense.

        Once earned, No-Fly Zone is permanent for the season — dominance
        doesn't expire.
        """
        if self.no_fly_zone:
            return  # Already earned, permanent

        history = self.defensive_ints_history
        if len(history) < 3:
            return

        # Check the last 3 games
        last_three = history[-3:]
        if all(ints >= 2 for ints in last_three):
            self.no_fly_zone = True

    def _check_brick_wall(self):
        """V2.5: Check if team has earned Brick Wall defensive prestige.

        If a team holds opponents under 200 rushing yards in 3 consecutive
        games, they earn "Brick Wall" status for the rest of the season.

        Effect: Opposing run plays get -8% yardage center (applied in engine
        as a multiplicative modifier on run-family plays).
        """
        if self.brick_wall:
            return

        history = self.rushing_yards_allowed_history
        if len(history) < 3:
            return

        last_three = history[-3:]
        if all(yards < 200 for yards in last_three):
            self.brick_wall = True

    def _check_turnover_machine(self):
        """V2.5: Check if team has earned Turnover Machine defensive prestige.

        If a team forces 4+ turnovers in 3 consecutive games, they earn
        "Turnover Machine" status for the rest of the season.

        Effect: +3% fumble probability on all opposing ball carriers and
        +2% interception chance on kick passes.
        """
        if self.turnover_machine:
            return

        history = self.turnovers_forced_history
        if len(history) < 3:
            return

        last_three = history[-3:]
        if all(to >= 4 for to in last_three):
            self.turnover_machine = True


@dataclass
class PollRanking:
    """A single team's poll ranking for a given week"""
    rank: int
    team_name: str
    record: str
    conference: str
    poll_score: float
    prev_rank: Optional[int] = None
    power_index: float = 0.0
    quality_wins: float = 0.0
    sos_rank: int = 0
    bid_type: str = ""

    @property
    def rank_change(self) -> Optional[int]:
        if self.prev_rank is None:
            return None
        return self.prev_rank - self.rank


@dataclass
class WeeklyPoll:
    """Complete poll for a single week"""
    week: int
    rankings: List[PollRanking] = field(default_factory=list)
    full_ranking_map: Dict[str, int] = field(default_factory=dict)
    regional_rankings: Dict[str, List[Dict]] = field(default_factory=dict)


@dataclass
class Game:
    """Single game in the season"""
    week: int
    home_team: str
    away_team: str
    home_score: Optional[float] = None
    away_score: Optional[float] = None
    completed: bool = False
    is_conference_game: bool = False
    is_rivalry_game: bool = False
    is_fcs_game: bool = False
    is_overseas_classic: bool = False
    neutral_site_location: Optional[str] = None

    home_metrics: Optional[Dict] = None
    away_metrics: Optional[Dict] = None
    full_result: Optional[Dict] = None

    # DTW (Deserve to Win) — per-game probability based on delta-adjusted
    # performance quality.  Populated after each game by calculate_game_dtw().
    home_dtw: Optional[float] = None   # 0.0-1.0
    away_dtw: Optional[float] = None   # 0.0-1.0
    dtw_result: Optional[Dict] = None  # Full DTW breakdown

    def has_full_result(self) -> bool:
        """Whether this game has a box score, without reading one that is
        still in the database."""
        value = self.__dict__.get("full_result")
        return isinstance(value, StoredBoxScore) or bool(value)


class StoredBoxScore:
    """A box score left in the database when a save is reopened.

    Reopening a season used to read every game's full result, hundreds of
    megabytes of JSON, before any page could show. Now each game keeps this
    marker and reads its own result the first time something asks for it.
    """
    __slots__ = ("session_id", "suffix")

    def __init__(self, session_id: str, suffix: str):
        self.session_id = session_id
        self.suffix = suffix

    def load(self) -> Optional[Dict]:
        from engine import db as vdb
        return vdb.load_blob(vdb._BOX_SCORE_TYPE, self.session_id + self.suffix)


def _game_full_result(self) -> Optional[Dict]:
    value = self.__dict__.get("full_result")
    if isinstance(value, StoredBoxScore):
        value = value.load()
        self.__dict__["full_result"] = value
    return value


def _set_game_full_result(self, value) -> None:
    self.__dict__["full_result"] = value


# Set after the dataclass is built so its __init__ keeps the None default.
Game.full_result = property(_game_full_result, _set_game_full_result)


BOWL_NAMES_BY_TIER = {
    1: [  # Premier
        "Rose Bowl", "Sugar Bowl", "Orange Bowl", "Cotton Bowl Classic",
        "Fiesta Bowl", "Peach Bowl",
    ],
    2: [  # Major
        "Citrus Bowl", "Alamo Bowl", "Holiday Bowl", "Sun Bowl",
        "Gator Bowl", "Music City Bowl", "Liberty Bowl", "Las Vegas Bowl",
        "Texas Bowl", "Duke's Mayo Bowl",
    ],
    3: [  # Standard
        "Pop-Tarts Bowl", "Cheez-It Bowl", "Pinstripe Bowl", "Fenway Bowl",
        "Potato Bowl", "Gasparilla Bowl", "Cure Bowl", "Boca Raton Bowl",
        "Camellia Bowl", "Myrtle Beach Bowl", "Independence Bowl",
        "Birmingham Bowl", "Military Bowl", "Quick Lane Bowl",
        "Hawaii Bowl", "First Responder Bowl", "Armed Forces Bowl",
        "Guaranteed Rate Bowl", "LA Bowl", "Frisco Bowl",
    ],
}


def generate_bowl_names(count: int, tiers: Optional[List[int]] = None) -> List[str]:
    """Select bowl names from real bowl game pools, shuffled per tier."""
    used = set()
    names = []
    # Build per-tier shuffled pools
    pools = {}
    for t in (1, 2, 3):
        pool = list(BOWL_NAMES_BY_TIER[t])
        random.shuffle(pool)
        pools[t] = pool

    for i in range(count):
        tier = tiers[i] if tiers and i < len(tiers) else 3
        # Try the target tier first, then fall back to other tiers
        for try_tier in [tier] + [t for t in (1, 2, 3) if t != tier]:
            pool = pools[try_tier]
            picked = False
            for name in pool:
                if name not in used:
                    used.add(name)
                    names.append(name)
                    picked = True
                    break
            if picked:
                break
        else:
            names.append(f"Bowl Game {i + 1}")

    return names


BOWL_TIERS = {1: "Premier", 2: "Major", 3: "Standard"}


def get_recommended_bowl_count(league_size: int, playoff_size: int) -> int:
    if league_size <= 15:
        return 0
    remaining = league_size - playoff_size
    if remaining < 4:
        return 0
    table = {
        (24, 4): 4, (24, 8): 2, (24, 12): 1, (24, 16): 0,
        (40, 4): 6, (40, 8): 4, (40, 12): 3, (40, 16): 2, (40, 32): 1,
        (60, 4): 8, (60, 8): 6, (60, 12): 5, (60, 16): 4, (60, 32): 3,
        (80, 4): 10, (80, 8): 8, (80, 12): 6, (80, 16): 5, (80, 32): 4,
        (100, 4): 12, (100, 8): 10, (100, 12): 8, (100, 16): 6, (100, 32): 5,
        (130, 4): 16, (130, 8): 14, (130, 12): 12, (130, 16): 10, (130, 32): 8,
    }
    best = 2
    for (sz, ps), bc in sorted(table.items()):
        if league_size <= sz and playoff_size <= ps:
            best = bc
            break
    return min(best, remaining // 2)


MAX_CONFERENCE_GAMES = 8  # hard cap on conference games per team per season
MIN_CONFERENCE_SIZE = 8   # the smallest conference the owner allows; 8 teams play 7 conference games


def get_non_conference_slots(
    games_per_team: int,
    conference_size: int,
) -> int:
    """Calculate how many non-conference game slots a team has.

    Conference games are capped at MAX_CONFERENCE_GAMES (9). If the conference
    round-robin is smaller than that cap, conference games = conf_size - 1.
    All remaining game slots are non-conference.

    Args:
        games_per_team: Total regular-season games each team plays.
        conference_size: Number of teams in the team's conference (including itself).

    Returns:
        Number of non-conference game slots available.
    """
    if games_per_team <= 0:
        return 0
    conf_opponents = conference_size - 1
    conf_games = min(conf_opponents, MAX_CONFERENCE_GAMES)
    return max(0, games_per_team - conf_games)


# Prestige tier thresholds for non-conference matchup display
PRESTIGE_TIERS = {
    "elite": 80,      # 80-99: top-tier programs
    "strong": 60,      # 60-79: solid programs
    "mid": 40,         # 40-59: mid-tier
    "low": 20,         # 20-39: lower programs
    "cupcake": 0,       # 0-19: cupcake / buy-game territory
}


def classify_prestige_tier(prestige: int) -> str:
    """Return a label for the prestige tier."""
    if prestige >= PRESTIGE_TIERS["elite"]:
        return "elite"
    elif prestige >= PRESTIGE_TIERS["strong"]:
        return "strong"
    elif prestige >= PRESTIGE_TIERS["mid"]:
        return "mid"
    elif prestige >= PRESTIGE_TIERS["low"]:
        return "low"
    return "cupcake"


def prestige_from_archetype(archetype_key: str) -> int:
    """Return a representative prestige value for a program archetype.

    Uses the midpoint of the archetype's prestige_range.
    """
    try:
        from scripts.generate_rosters import PROGRAM_ARCHETYPES
        arch = PROGRAM_ARCHETYPES.get(archetype_key)
        if arch:
            lo, hi = arch["prestige_range"]
            return (lo + hi) // 2
    except ImportError:
        pass
    return 50


def estimate_team_prestige_from_roster(team: "Team") -> int:
    """Estimate a rough prestige score from average player overall.

    Used in single-season mode where no dynasty history exists.
    Maps average team overall (full 10-100 range) to a 10-99 prestige scale.
    """
    if not team.players:
        return 50
    avg_ovr = sum(p.overall for p in team.players) / len(team.players)
    # V3.3: current rating scale (team average 18 / 35 / 59 -> 18 / 50 / 96).
    prestige = int(50 + (avg_ovr - 35) * 1.9)
    return max(10, min(99, prestige))


STATE_TO_REGION = {
    "CT": "Northeast", "DE": "Northeast", "MA": "Northeast", "MD": "Northeast",
    "ME": "Northeast", "NH": "Northeast", "NJ": "Northeast", "NY": "Northeast",
    "PA": "Northeast", "RI": "Northeast", "VT": "Northeast", "DC": "Northeast",
    "AL": "Southeast", "AR": "Southeast", "FL": "Southeast", "GA": "Southeast",
    "KY": "Southeast", "LA": "Southeast", "MS": "Southeast", "NC": "Southeast",
    "SC": "Southeast", "TN": "Southeast", "VA": "Southeast", "WV": "Southeast",
    "IA": "Midwest", "IL": "Midwest", "IN": "Midwest", "KS": "Midwest",
    "MI": "Midwest", "MN": "Midwest", "MO": "Midwest", "NE": "Midwest",
    "ND": "Midwest", "OH": "Midwest", "OK": "Midwest", "SD": "Midwest", "WI": "Midwest",
    "AZ": "West", "CA": "West", "CO": "West", "HI": "West", "ID": "West",
    "MT": "West", "NM": "West", "NV": "West", "OR": "West", "UT": "West",
    "WA": "West", "WY": "West",
    "TX": "Texas",
    "AK": "West",
    "AB": "Canada", "BC": "Canada", "MB": "Canada", "ON": "Canada",
    "QC": "Canada", "SK": "Canada", "NS": "Canada", "NB": "Canada",
    "PE": "Canada", "NL": "Canada",
}


def get_available_non_conference_opponents(
    team_name: str,
    all_teams: Dict[str, "Team"],
    conferences: Dict[str, List[str]],
    team_conferences: Dict[str, str],
    team_prestige: Optional[Dict[str, int]] = None,
    team_states: Optional[Dict[str, str]] = None,
) -> List[Dict]:
    """Get a list of available non-conference opponents for a team.

    Returns a list of dicts with keys: name, conference, prestige, tier, overall, state, region.
    Sorted by prestige descending (best opponents first).
    """
    my_conf = team_conferences.get(team_name, "")
    opponents = []
    for opp_name, opp_team in all_teams.items():
        if opp_name == team_name:
            continue
        opp_conf = team_conferences.get(opp_name, "")
        if opp_conf and opp_conf == my_conf:
            continue  # Same conference — skip
        if team_prestige and opp_name in team_prestige:
            prestige = team_prestige[opp_name]
        else:
            prestige = estimate_team_prestige_from_roster(opp_team)
        opp_state = (team_states or {}).get(opp_name, "")
        opp_region = STATE_TO_REGION.get(opp_state, "Other")
        opponents.append({
            "name": opp_name,
            "conference": opp_conf,
            "prestige": prestige,
            "tier": classify_prestige_tier(prestige),
            "overall": round(sum(p.overall for p in opp_team.players) / max(1, len(opp_team.players))),
            "state": opp_state,
            "region": opp_region,
        })
    opponents.sort(key=lambda x: x["prestige"], reverse=True)
    return opponents


# NIL bonus for buy games (low-prestige team plays at a high-prestige team)
BUY_GAME_NIL_BONUS = 50_000  # flat NIL pool bonus for playing a buy game


def is_buy_game(team_prestige: int, opponent_prestige: int) -> bool:
    """A buy game is when a lower-tier team plays a much higher-prestige team."""
    return (opponent_prestige - team_prestige) >= 25


@dataclass
class BowlGame:
    name: str
    tier: int
    game: Game
    team_1_seed: int = 0
    team_2_seed: int = 0
    team_1_record: str = ""
    team_2_record: str = ""


@dataclass
class Season:
    """Complete season simulation"""
    name: str
    teams: Dict[str, Team]
    schedule: List[Game] = field(default_factory=list)
    standings: Dict[str, TeamRecord] = field(default_factory=dict)

    style_configs: Dict[str, Dict[str, str]] = field(default_factory=dict)

    conferences: Dict[str, List[str]] = field(default_factory=dict)
    team_conferences: Dict[str, str] = field(default_factory=dict)

    # Optional: map team name -> US state for geo-aware weather generation
    team_states: Dict[str, str] = field(default_factory=dict)

    weekly_polls: List[WeeklyPoll] = field(default_factory=list)
    weekly_awards: List[Dict] = field(default_factory=list)

    playoff_bracket: List[Game] = field(default_factory=list)
    playoff_seeds: Dict[str, int] = field(default_factory=dict)  # team_name -> seed number
    champion: Optional[str] = None
    bowl_games: List[BowlGame] = field(default_factory=list)

    rivalries: Dict[str, Dict[str, Optional[str]]] = field(default_factory=dict)

    # Coaching staffs: team_name -> { role -> CoachCard }
    coaching_staffs: Dict[str, dict] = field(default_factory=dict)

    # Strength and conditioning coaches: team_name -> front office S&C card.
    # The game engine's line coach (engine/game_management.py).
    sc_coaches: Dict[str, dict] = field(default_factory=dict)

    # CCH-04 team installations: team_name -> installation record. A dynasty
    # attaches its own dict so records carry from season to season.
    team_installations: Dict[str, dict] = field(default_factory=dict)
    playbook_assignments: Dict[str, dict] = field(default_factory=dict)

    # FCS/lower-division teams generated for schedule fill (name -> mascot)
    fcs_teams: Dict[str, str] = field(default_factory=dict)

    # Injury tracker — when set, injuries affect game simulation
    injury_tracker: Optional[object] = None

    # Human-controlled teams
    human_teams: List[str] = field(default_factory=list)

    # Keep full play by play for every game, not only human teams' games.
    keep_play_by_play: bool = False

    # Bonus possessions after an interception. Off by default.
    bonus_possessions: bool = False
    # 7th down flags, two a game. Off by default.
    seventh_down_flags: bool = False
    elects: bool = False

    # Live prestige — updated after every game via adjust_prestige_postgame.
    # Set by Dynasty at season start; None means prestige tracking is off.
    team_prestige: Optional[Dict[str, int]] = None

    # Referee pool — manages named refs with cards and game logs.
    # Created lazily on first game simulation.
    referee_pool: Optional[object] = None
    # The calendar year the season starts in (engine/season_calendar.py).
    calendar_year: Optional[int] = None

    def __post_init__(self):
        for team_name, team in self.teams.items():
            style_config = self.style_configs.get(team_name, {})
            offense_style = style_config.get('offense_style', 'balanced')
            defense_style = style_config.get('defense_style', 'swarm')
            conf = self.team_conferences.get(team_name, "")

            self.standings[team_name] = TeamRecord(
                team_name=team_name,
                offense_style=offense_style,
                defense_style=defense_style,
                conference=conf
            )

    def generate_schedule(
        self,
        games_per_team: int = 0,
        conference_weight: float = 0.6,
        non_conf_weeks: int = 3,
        pinned_matchups: Optional[List[Tuple[str, str]]] = None,
        dynasty_year: Optional[int] = None,
    ):
        """
        Generate a season schedule with configurable game count.

        Args:
            games_per_team: Number of games each team plays. 0 = full round-robin.
            conference_weight: Proportion of games that should be conference games (0.0-1.0).
                             Only applies when conferences exist and games_per_team > 0.
            non_conf_weeks: Number of early weeks reserved for non-conference games (1-4).
            pinned_matchups: Optional list of (home, away) tuples for user-selected
                           non-conference games. These are guaranteed to appear in the schedule.
            dynasty_year: If set, home/away for recurring matchups flips deterministically
                         each year so opponents alternate venues.
        """
        if dynasty_year:
            self.calendar_year = int(dynasty_year)
        team_names = list(self.teams.keys())
        num_teams = len(team_names)

        if games_per_team <= 0 or games_per_team >= num_teams - 1:
            self._generate_round_robin(team_names, dynasty_year=dynasty_year)
        else:
            self._generate_partial_schedule(
                team_names, games_per_team, conference_weight,
                pinned_matchups=pinned_matchups or [],
                dynasty_year=dynasty_year,
            )

        self._assign_weeks_by_type(non_conf_weeks)
        self._mark_rivalry_games()
        self._designate_overseas_classics()

    @staticmethod
    def _round_robin_rounds(team_list: List[str]) -> List[List[Tuple[str, str]]]:
        """Generate complete round-robin rounds using the circle method.

        Returns a list of rounds, where each round is a list of (team_a, team_b)
        pairs.  Every team plays exactly once per round (with a bye round for
        odd-sized conferences).
        """
        teams = list(team_list)
        n = len(teams)
        if n < 2:
            return []
        use_bye = n % 2 == 1
        if use_bye:
            teams.append("__BYE__")
            n += 1

        fixed = teams[0]
        rotating = teams[1:]
        rounds = []
        for r in range(n - 1):
            round_pairs = []
            current = [fixed] + rotating
            for i in range(n // 2):
                t1, t2 = current[i], current[n - 1 - i]
                if t1 != "__BYE__" and t2 != "__BYE__":
                    round_pairs.append(tuple(sorted([t1, t2])))
            rounds.append(round_pairs)
            rotating = [rotating[-1]] + rotating[:-1]
        return rounds

    @staticmethod
    def _balanced_conference_pairs(
        team_list: List[str],
        target_per_team: int,
        already_scheduled: set,
        existing_conf_counts: dict,
    ) -> List[Tuple[str, str]]:
        """Build a balanced set of conference pairs using the round-dropping method.

        Algorithm (works for any conference size N, target K):
          1. Generate a full round-robin (circle method, ghost team for odd N).
             This produces N-1 (even) or N (odd) rounds.
          2. If K >= opponents, use full round-robin.
          3. Otherwise, keep exactly K rounds and drop the rest.
             Dropping full rounds guarantees every team loses exactly one
             opponent per dropped round, preserving perfect balance.
          4. For odd N, one team has a bye each round. Keeping K rounds means
             each team plays in K or K-1 of them (depending on whether their
             bye round was kept). A greedy patch fills any 1-game shortfalls.
        """
        needed = {}
        for t in team_list:
            already = existing_conf_counts.get(t, 0)
            needed[t] = max(0, target_per_team - already)

        if max(needed.values(), default=0) == 0:
            return []

        n = len(team_list)
        if n - 1 <= target_per_team:
            result = []
            for i in range(n):
                for j in range(i + 1, n):
                    pair = tuple(sorted([team_list[i], team_list[j]]))
                    if pair not in already_scheduled:
                        result.append(pair)
            return result

        rounds = Season._round_robin_rounds(team_list)
        rounds_to_keep = max(needed.values())

        best_selected: List[Tuple[str, str]] = []
        best_deficit = n * target_per_team

        for _attempt in range(10):
            random.shuffle(rounds)
            kept_rounds = rounds[:rounds_to_keep]

            selected: List[Tuple[str, str]] = []
            selected_set: set = set()
            counts = {t: 0 for t in team_list}

            for rnd in kept_rounds:
                for pair in rnd:
                    if pair in already_scheduled:
                        continue
                    h, a = pair
                    selected.append(pair)
                    selected_set.add(pair)
                    counts[h] += 1
                    counts[a] += 1

            deficit = sum(max(0, needed[t] - counts[t]) for t in team_list)
            if deficit == 0:
                return selected

            short_teams = [t for t in team_list if counts[t] < needed[t]]
            patch_pairs = []
            for i in range(len(short_teams)):
                for j in range(i + 1, len(short_teams)):
                    pair = tuple(sorted([short_teams[i], short_teams[j]]))
                    if pair not in already_scheduled and pair not in selected_set:
                        patch_pairs.append(pair)
            random.shuffle(patch_pairs)
            for pair in patch_pairs:
                h, a = pair
                if counts[h] < needed[h] and counts[a] < needed[a]:
                    selected.append(pair)
                    selected_set.add(pair)
                    counts[h] += 1
                    counts[a] += 1

            deficit = sum(max(0, needed[t] - counts[t]) for t in team_list)
            if deficit == 0:
                return selected
            if deficit < best_deficit:
                best_deficit = deficit
                best_selected = list(selected)

        return best_selected

    @staticmethod
    def _rivalry_list(val) -> List[str]:
        """Normalise a rivalry value to a list of team names."""
        if not val:
            return []
        if isinstance(val, str):
            return [val]
        return list(val)

    def _mark_rivalry_games(self):
        """Mark games involving rivalry pairs with is_rivalry_game flag."""
        rivalry_pairs = set()
        for team, rivals in self.rivalries.items():
            for r in self._rivalry_list(rivals.get("conference")):
                rivalry_pairs.add(tuple(sorted([team, r])))
            for r in self._rivalry_list(rivals.get("non_conference")):
                rivalry_pairs.add(tuple(sorted([team, r])))
        for game in self.schedule:
            pair = tuple(sorted([game.home_team, game.away_team]))
            if pair in rivalry_pairs:
                game.is_rivalry_game = True

    def _designate_overseas_classics(self, max_classics: int = 5):
        """Mark up to *max_classics* Week 1 games as overseas classic neutral-site games.

        Eligibility: Week 1 non-conference, non-FCS games involving at least
        one high-prestige team (prestige >= 65).  Games are played at a random
        international location and treated as neutral sites.
        """
        week1_candidates = [
            g for g in self.schedule
            if g.week == 1 and not g.is_conference_game and not g.is_fcs_game
        ]
        if not week1_candidates:
            return

        # Score by combined prestige of both teams (higher = more likely)
        def _prestige_score(g: Game) -> int:
            h = self.teams.get(g.home_team)
            a = self.teams.get(g.away_team)
            hp = getattr(h, 'prestige', 50) if h else 50
            ap = getattr(a, 'prestige', 50) if a else 50
            return hp + ap

        # Filter: at least one team with prestige >= 65
        eligible = [
            g for g in week1_candidates
            if max(
                getattr(self.teams.get(g.home_team), 'prestige', 0),
                getattr(self.teams.get(g.away_team), 'prestige', 0),
            ) >= 65
        ]
        if not eligible:
            return

        eligible.sort(key=_prestige_score, reverse=True)
        selected = eligible[:max_classics]
        locations = pick_overseas_classics(len(selected))

        for game, loc in zip(selected, locations):
            game.is_overseas_classic = True
            game.neutral_site_location = f"{loc['city']}, {loc['country']}"

    def _assign_weeks_by_type(self, non_conf_weeks: int = 3):
        """Assign week numbers with natural bye weeks, like real college football.

        Non-conference games fill early weeks (1..non_conf_weeks), conference
        games fill later weeks.  Each game goes into the earliest eligible week
        where neither team already has a game.  The schedule stretches as many
        weeks as needed — teams naturally get byes when they aren't scheduled
        in a given week, just like Army-Navy being the only game in its week.
        """
        if not self.schedule:
            return

        non_conf = [g for g in self.schedule if not g.is_conference_game]
        conf = [g for g in self.schedule if g.is_conference_game]
        random.shuffle(non_conf)
        random.shuffle(conf)

        week_teams: dict[int, set] = {}

        def _assign(game, min_week):
            week = min_week
            while True:
                if week not in week_teams:
                    week_teams[week] = set()
                slot = week_teams[week]
                if game.home_team not in slot and game.away_team not in slot:
                    game.week = week
                    slot.add(game.home_team)
                    slot.add(game.away_team)
                    return
                week += 1

        for game in non_conf:
            _assign(game, 1)

        conf_start = non_conf_weeks + 1
        for game in conf:
            _assign(game, conf_start)

        self.schedule = sorted(non_conf + conf, key=lambda g: g.week)

    def _generate_round_robin(self, team_names: List[str], dynasty_year: Optional[int] = None):
        """Full round-robin: each team plays each other once"""
        games = []
        for i in range(len(team_names)):
            for j in range(i + 1, len(team_names)):
                home = team_names[i]
                away = team_names[j]
                if dynasty_year is not None:
                    # Deterministic flip: same pair alternates home/away each year
                    pair_key = tuple(sorted([home, away]))
                    if (stable_hash(pair_key) + dynasty_year) % 2 == 1:
                        home, away = away, home
                elif random.random() < 0.5:
                    home, away = away, home

                is_conf = (self.team_conferences.get(home, "") == self.team_conferences.get(away, "")
                           and self.team_conferences.get(home, "") != "")
                games.append(Game(week=0, home_team=home, away_team=away, is_conference_game=is_conf))

        self.schedule = games

    def _consolidate_small_conferences(self):
        """Merge conferences with fewer than MIN_CONFERENCE_SIZE teams.

        Repeatedly merges the smallest conference into the next-smallest
        until all conferences meet the minimum size.  Updates both
        ``self.conferences`` and ``self.team_conferences``.
        """
        if len(self.conferences) < 2:
            return

        changed = True
        while changed:
            changed = False
            small = [
                (name, teams)
                for name, teams in self.conferences.items()
                if len(teams) < MIN_CONFERENCE_SIZE
            ]
            if not small:
                break
            # Sort so smallest conference is first
            small.sort(key=lambda x: len(x[1]))
            src_name, src_teams = small[0]
            # Find the next-smallest conference to merge into
            candidates = sorted(
                ((n, t) for n, t in self.conferences.items() if n != src_name),
                key=lambda x: len(x[1]),
            )
            if not candidates:
                break
            dst_name, dst_teams = candidates[0]
            # Merge src into dst
            dst_teams.extend(src_teams)
            for t in src_teams:
                self.team_conferences[t] = dst_name
            del self.conferences[src_name]
            changed = True

    def _generate_partial_schedule(
        self,
        team_names: List[str],
        games_per_team: int,
        conference_weight: float,
        pinned_matchups: Optional[List[Tuple[str, str]]] = None,
        dynasty_year: Optional[int] = None,
    ):
        """Generate a schedule: conference round-robin first, then non-conference fill.

        Conference games are capped at MAX_CONFERENCE_GAMES (9) per team. If the
        conference round-robin is smaller than that, each team plays all conference
        opponents. All remaining game slots are non-conference.

        Pinned matchups (user-selected non-conference games) are added first and
        guaranteed to appear in the schedule. AI teams' remaining non-conference
        slots are auto-filled.
        """
        # Consolidate conferences under the 8 team minimum
        self._consolidate_small_conferences()

        game_counts = {name: 0 for name in team_names}
        conf_game_counts = {name: 0 for name in team_names}
        scheduled_pairs = set()
        games = []

        has_conferences = bool(self.conferences) and len(self.conferences) > 1

        def _add_game(home, away, is_conf, preserve_home_away=False):
            if not preserve_home_away:
                if dynasty_year is not None:
                    # Deterministic flip: same pair alternates home/away each year
                    pair_key = tuple(sorted([home, away]))
                    if (stable_hash(pair_key) + dynasty_year) % 2 == 1:
                        home, away = away, home
                elif random.random() < 0.5:
                    home, away = away, home
            games.append(Game(week=0, home_team=home, away_team=away, is_conference_game=is_conf))
            scheduled_pairs.add(tuple(sorted([home, away])))
            game_counts[home] += 1
            game_counts[away] += 1
            if is_conf:
                conf_game_counts[home] += 1
                conf_game_counts[away] += 1

        # ── Step 1: Add pinned non-conference matchups (user selections) ──
        for home, away in (pinned_matchups or []):
            if home == away or home not in self.teams or away not in self.teams:
                continue
            pair = tuple(sorted([home, away]))
            if pair in scheduled_pairs:
                continue
            if game_counts[home] >= games_per_team or game_counts[away] >= games_per_team:
                continue
            _add_game(home, away, False, preserve_home_away=True)

        # ── Step 1b: Add rivalry matchups ──
        for team, rivals in self.rivalries.items():
            if team not in self.teams:
                continue
            for conf_rival in self._rivalry_list(rivals.get("conference")):
                if conf_rival in self.teams:
                    pair = tuple(sorted([team, conf_rival]))
                    if pair not in scheduled_pairs:
                        if game_counts[team] < games_per_team and game_counts[conf_rival] < games_per_team:
                            _add_game(team, conf_rival, True)
            for nc_rival in self._rivalry_list(rivals.get("non_conference")):
                if nc_rival in self.teams:
                    pair = tuple(sorted([team, nc_rival]))
                    if pair not in scheduled_pairs:
                        if game_counts[team] < games_per_team and game_counts[nc_rival] < games_per_team:
                            _add_game(team, nc_rival, False)

        # ── Step 2: Conference games (capped at MAX_CONFERENCE_GAMES per team) ──
        if has_conferences:
            for conf_name, conf_teams_list in self.conferences.items():
                conf_team_list = [t for t in conf_teams_list if t in self.teams]
                if len(conf_team_list) < 2:
                    continue

                conf_opponents = len(conf_team_list) - 1
                max_conf = min(conf_opponents, MAX_CONFERENCE_GAMES)

                available_pairs = []
                for i in range(len(conf_team_list)):
                    for j in range(i + 1, len(conf_team_list)):
                        pair = tuple(sorted([conf_team_list[i], conf_team_list[j]]))
                        if pair not in scheduled_pairs:
                            available_pairs.append(pair)

                if conf_opponents <= MAX_CONFERENCE_GAMES:
                    for h, a in available_pairs:
                        if game_counts[h] < games_per_team and game_counts[a] < games_per_team:
                            _add_game(h, a, True)
                else:
                    selected = self._balanced_conference_pairs(
                        conf_team_list, max_conf, scheduled_pairs, conf_game_counts,
                    )
                    for h, a in selected:
                        if game_counts[h] < games_per_team and game_counts[a] < games_per_team:
                            _add_game(h, a, True)

            # ── Step 3: Fill remaining non-conference slots (AI auto-fill) ──
            nonconf_matchups = []
            for i in range(len(team_names)):
                for j in range(i + 1, len(team_names)):
                    t1, t2 = team_names[i], team_names[j]
                    c1 = self.team_conferences.get(t1, "")
                    c2 = self.team_conferences.get(t2, "")
                    if c1 != c2 or c1 == "":
                        nonconf_matchups.append((t1, t2))
            random.shuffle(nonconf_matchups)

            for _pass in range(3):
                nonconf_matchups.sort(
                    key=lambda p: (games_per_team - game_counts[p[0]]) + (games_per_team - game_counts[p[1]]),
                    reverse=True,
                )
                for home, away in nonconf_matchups:
                    if game_counts[home] >= games_per_team or game_counts[away] >= games_per_team:
                        continue
                    pair = tuple(sorted([home, away]))
                    if pair in scheduled_pairs:
                        continue
                    _add_game(home, away, False)

        else:
            single_conf = len(self.conferences) == 1
            all_matchups = []
            for i in range(len(team_names)):
                for j in range(i + 1, len(team_names)):
                    all_matchups.append((team_names[i], team_names[j]))
            random.shuffle(all_matchups)

            for home, away in all_matchups:
                if game_counts[home] >= games_per_team or game_counts[away] >= games_per_team:
                    continue
                pair = tuple(sorted([home, away]))
                if pair in scheduled_pairs:
                    continue
                is_conf = single_conf or (
                    self.team_conferences.get(home, "") == self.team_conferences.get(away, "")
                    and self.team_conferences.get(home, "") != ""
                )
                _add_game(home, away, is_conf)

        # Greedy filling can strand deficits even when an exact schedule is
        # feasible. Add a missing edge directly, or replace one unprotected
        # edge (u, v) with two edges (a, u), (b, v), where a and b
        # have free slots. This preserves u/v quotas, rivalry and pinned
        # games, and conference counts. a == b is legal for a two-slot deficit.
        protected = {tuple(sorted(pair)) for pair in (pinned_matchups or [])}
        for team, rivals in self.rivalries.items():
            for kind in ("conference", "non_conference"):
                for rival in self._rivalry_list(rivals.get(kind)):
                    protected.add(tuple(sorted((team, rival))))

        def _same_conference(a, b):
            return bool(self.team_conferences.get(a)) and (
                self.team_conferences.get(a) == self.team_conferences.get(b))

        def _can_add(a, b):
            return (a != b and tuple(sorted((a, b))) not in scheduled_pairs
                    and (not has_conferences or not _same_conference(a, b)))

        while True:
            short = sorted(
                (t for t in team_names if game_counts[t] < games_per_team),
                key=lambda t: (game_counts[t], t),
            )
            if not short:
                break
            repaired = False
            for i, a in enumerate(short):
                for b in short[i + 1:]:
                    if _can_add(a, b):
                        _add_game(a, b, _same_conference(a, b))
                        repaired = True
                        break
                if repaired:
                    break
            if repaired:
                continue
            for i, a in enumerate(short):
                partners = short[i + 1:]
                if games_per_team - game_counts[a] >= 2:
                    partners = [a] + partners
                for b in partners:
                    for old in games:
                        u, v = old.home_team, old.away_team
                        old_pair = tuple(sorted((u, v)))
                        if (old_pair in protected or
                                (has_conferences and old.is_conference_game) or
                                a in (u, v) or b in (u, v)):
                            continue
                        for x, y in ((u, v), (v, u)):
                            if not (_can_add(a, x) and _can_add(b, y)):
                                continue
                            games.remove(old)
                            scheduled_pairs.remove(old_pair)
                            game_counts[u] -= 1
                            game_counts[v] -= 1
                            if old.is_conference_game:
                                conf_game_counts[u] -= 1
                                conf_game_counts[v] -= 1
                            _add_game(a, x, _same_conference(a, x))
                            _add_game(b, y, _same_conference(b, y))
                            repaired = True
                            break
                        if repaired:
                            break
                    if repaired:
                        break
                if repaired:
                    break
            if not repaired and has_conferences:
                # A conference-heavy greedy allocation can leave both deficits
                # on one side. Permit a missing in-conference edge below the
                # cap, or exchange an unprotected conference edge in a large
                # conference for two cross-conference games. Preserve small
                # conference round robins and every protected matchup.
                for j, a in enumerate(short):
                    for b in short[j+1:]:
                        if (_same_conference(a,b) and tuple(sorted((a,b))) not in scheduled_pairs
                                and conf_game_counts[a]<MAX_CONFERENCE_GAMES and conf_game_counts[b]<MAX_CONFERENCE_GAMES):
                            _add_game(a,b,True)
                            repaired=True
                            break
                    if repaired:
                        break
                if not repaired:
                    for j,a in enumerate(short):
                        partners=short[j+1:]
                        if games_per_team-game_counts[a]>=2:
                            partners=[a]+partners
                        for b in partners:
                            for old in games:
                                u,v=old.home_team,old.away_team
                                pair=tuple(sorted((u,v)))
                                if (not old.is_conference_game or pair in protected or a in (u,v) or b in (u,v)
                                        or len(self.conferences.get(self.team_conferences.get(u),[]))<=MAX_CONFERENCE_GAMES+1
                                        or min(conf_game_counts[u],conf_game_counts[v])<=MAX_CONFERENCE_GAMES-1):
                                    continue
                                for x,y in ((u,v),(v,u)):
                                    if not (_can_add(a,x) and _can_add(b,y)):
                                        continue
                                    games.remove(old)
                                    scheduled_pairs.remove(pair)
                                    for t in (u,v):
                                        game_counts[t]-=1
                                        conf_game_counts[t]-=1
                                    _add_game(a,x,False)
                                    _add_game(b,y,False)
                                    repaired=True
                                    break
                                if repaired: break
                            if repaired: break
                        if repaired: break
            if not repaired:
                break

        deficits = {t: games_per_team - game_counts[t] for t in team_names
                    if game_counts[t] < games_per_team}
        if deficits:
            # An odd total degree, protected matchups, or the conference
            # policy can make exact fulfillment impossible. Never silently
            # exceed a quota or invent opponents to conceal the shortfall.
            import warnings
            warnings.warn(
                f"Schedule shortfall (requested {games_per_team} per team): {deficits}",
                RuntimeWarning,
                stacklevel=2,
            )
        self.schedule = games

    def generate_round_robin_schedule(self):
        """Legacy method - generates full round-robin"""
        self.generate_schedule(games_per_team=0)

    def _is_human_game(self, game: Game) -> bool:
        """Check if either team in this game is human-controlled."""
        if not self.human_teams:
            return False
        return game.home_team in self.human_teams or game.away_team in self.human_teams

    def simulate_game(self, game: Game, verbose: bool = False,
                      dq_team_boosts: Optional[Dict[str, Dict[str, float]]] = None) -> Dict:
        """Simulate a single game with the full engine and update standings.

        Args:
            game: The Game to simulate.
            verbose: Enable verbose output.
            dq_team_boosts: DraftyQueenz team boosts.
        """
        # Lazily create referee pool on first game simulation
        if self.referee_pool is None:
            from engine.referee_card import RefereePool
            # Scale pool to league size: need ~(team_count/2) crews per week
            ref_count = max(120, len(self.teams) * 2)
            # Round up to nearest multiple of 3 (crew size)
            ref_count = ((ref_count + 2) // 3) * 3
            self.referee_pool = RefereePool(seed=stable_hash(self.name) % (2**31))
            self.referee_pool.generate(ref_count)

        fcs_side = None
        if game.is_fcs_game:
            if game.home_team in self.fcs_teams:
                fcs_side = "home"
                mascot = self.fcs_teams[game.home_team]
                fcs_team_obj = generate_fcs_team(game.home_team, mascot)
                home_team = fcs_team_obj
                away_team = self.teams[game.away_team]
            else:
                fcs_side = "away"
                mascot = self.fcs_teams[game.away_team]
                fcs_team_obj = generate_fcs_team(game.away_team, mascot)
                home_team = self.teams[game.home_team]
                away_team = fcs_team_obj
        else:
            home_team = self.teams[game.home_team]
            away_team = self.teams[game.away_team]

        # Geo-aware weather: use home team's state if available
        home_state = self.team_states.get(game.home_team)
        total_weeks = max((g.week for g in self.schedule), default=18)

        is_neutral = game.week >= 900 or game.is_overseas_classic
        is_postseason = game.week >= 900

        # Playoff neutral sites after first round use warm/dome locations.
        # First round week varies by bracket size (997 for 12/16, 996 for 24/32).
        # Weeks 998-1000 (quarters/semis/finals) are always warm neutral sites.
        playoff_size = getattr(self, '_playoff_size', 4)
        _warm_neutral_states = ['FL', 'TX', 'AZ', 'CA', 'LA']
        if is_postseason and game.week >= 998 and playoff_size >= 12:
            home_state = random.choice(_warm_neutral_states)
        elif is_postseason and game.week == 1000:
            home_state = random.choice(_warm_neutral_states)

        # Overseas classic: use the international location's climate zone
        overseas_climate = None
        if game.is_overseas_classic and game.neutral_site_location:
            from engine.weather import OVERSEAS_CLASSIC_LOCATIONS
            city = game.neutral_site_location.split(",")[0].strip()
            for loc in OVERSEAS_CLASSIC_LOCATIONS:
                if loc["city"] == city:
                    overseas_climate = loc["climate_zone"]
                    break

        # WEA-02: readings for every period at the real venue. Neutral sites
        # (overseas classics, later playoff rounds) use the site's place.
        from engine.weather import weather_for_team
        _home_obj = home_team
        _team_state = self.team_states.get(game.home_team)
        if overseas_climate or (is_postseason and home_state != _team_state):
            season_weather = weather_for_team(
                _home_obj, week=game.week, total_weeks=total_weeks, league="college",
                neutral_state=home_state if not overseas_climate else None,
                neutral_city=(game.neutral_site_location or "").split(",")[0].strip() or None,
                climate_zone=overseas_climate)
        else:
            if home_state and not getattr(_home_obj, "state", ""):
                _home_obj.state = home_state
            season_weather = weather_for_team(_home_obj, week=game.week,
                                              total_weeks=total_weeks, league="college")
        game_temp = season_weather.reading(1).temp_f

        # ── Full Engine Path ──
        home_style_config = self.style_configs.get(game.home_team, {})
        away_style_config = self.style_configs.get(game.away_team, {})

        style_overrides = {
            home_team.name: home_style_config.get('offense_style', 'balanced'),
            f"{home_team.name}_defense": home_style_config.get('defense_style', 'swarm'),
            f"{home_team.name}_st": home_style_config.get('st_scheme', 'aces'),
            away_team.name: away_style_config.get('offense_style', 'balanced'),
            f"{away_team.name}_defense": away_style_config.get('defense_style', 'swarm'),
            f"{away_team.name}_st": away_style_config.get('st_scheme', 'aces'),
        }

        injury_kwargs = {}
        if self.injury_tracker is not None:
            fcs_teams_set = set(getattr(self, 'fcs_teams', {}).keys())
            home_is_fcs = game.home_team in fcs_teams_set
            away_is_fcs = game.away_team in fcs_teams_set
            injury_kwargs["injury_tracker"] = self.injury_tracker
            injury_kwargs["game_week"] = game.week
            injury_kwargs["unavailable_home"] = (
                [] if home_is_fcs else
                self.injury_tracker.get_unavailable_names(game.home_team, game.week))
            injury_kwargs["unavailable_away"] = (
                [] if away_is_fcs else
                self.injury_tracker.get_unavailable_names(game.away_team, game.week))
            injury_kwargs["dtd_home"] = (
                [] if home_is_fcs else
                self.injury_tracker.get_dtd_names(game.home_team, game.week))
            injury_kwargs["dtd_away"] = (
                [] if away_is_fcs else
                self.injury_tracker.get_dtd_names(game.away_team, game.week))

        dq_kwargs = {}
        if dq_team_boosts:
            dq_kwargs["home_dq_boosts"] = dq_team_boosts.get(game.home_team, {})
            dq_kwargs["away_dq_boosts"] = dq_team_boosts.get(game.away_team, {})

        coaching_kwargs = {}
        if self.coaching_staffs:
            home_staff = self.coaching_staffs.get(game.home_team)
            away_staff = self.coaching_staffs.get(game.away_team)
            if home_staff:
                coaching_kwargs["home_coaching"] = home_staff
            if away_staff:
                coaching_kwargs["away_coaching"] = away_staff
            if "game_week" not in injury_kwargs:
                coaching_kwargs["game_week"] = game.week
        _sc = getattr(self, "sc_coaches", None) or {}
        if _sc.get(game.home_team):
            coaching_kwargs["home_sc"] = _sc[game.home_team]
        if _sc.get(game.away_team):
            coaching_kwargs["away_sc"] = _sc[game.away_team]

        # CCH-04: bring each team's installation in line with its staff and
        # books, then hand it to the engine on the team object.
        from engine import team_installation as _ti
        if getattr(self, "_roster_profiles", None) is None:
            self._roster_profiles = _ti.league_roster_profiles(self.teams)
        _installs = []
        for _tname, _tobj, _cfg in ((game.home_team, home_team, home_style_config),
                                    (game.away_team, away_team, away_style_config)):
            _staff = self.coaching_staffs.get(_tname) if self.coaching_staffs else None
            _rec = _ti.sync_installation(
                self.team_installations, _tname, _staff,
                _cfg.get("offense_style", getattr(_tobj, "offense_style", "balanced")),
                _cfg.get("defense_style", getattr(_tobj, "defense_style", "swarm")),
                team_stats=self._roster_profiles.get(_tname),
                year=getattr(self, "dynasty_year", None),
                books=self.playbook_assignments.get(_tname))
            if _rec and any(k.startswith("delta_") for k in _cfg):
                from engine.delta_schemes import apply_program_choices
                apply_program_choices(_rec, _cfg)
            _tobj.installation = _rec
            _installs.append(_rec)

        nfz_kwargs = {}
        home_record = self.standings.get(game.home_team)
        away_record = self.standings.get(game.away_team)
        if home_record and home_record.no_fly_zone:
            nfz_kwargs["home_no_fly_zone"] = True
        if away_record and away_record.no_fly_zone:
            nfz_kwargs["away_no_fly_zone"] = True
        if home_record and home_record.brick_wall:
            nfz_kwargs["home_brick_wall"] = True
        if away_record and away_record.brick_wall:
            nfz_kwargs["away_brick_wall"] = True
        if home_record and home_record.turnover_machine:
            nfz_kwargs["home_turnover_machine"] = True
        if away_record and away_record.turnover_machine:
            nfz_kwargs["away_turnover_machine"] = True

        # ── Referee crew assignment from pool ──
        ref_crew_obj = None
        ref_crew_names = []
        if self.referee_pool is not None:
            _ref_rng = random.Random(random.randint(0, 2**31))
            ref_crew_names = self.referee_pool.assign_crew(_ref_rng, is_playoff=is_postseason,
                                                           week=game.week,
                                                           reserve=self._ref_reserve(game.week))
            if ref_crew_names:
                from engine.game_engine import RefereeCrew
                avg_acc = self.referee_pool.get_crew_accuracy(ref_crew_names)
                avg_favor = self.referee_pool.get_crew_home_favor(ref_crew_names)
                avg_con = self.referee_pool.get_crew_consistency(ref_crew_names)
                inaccuracy = 1.0 - avg_acc
                ref_crew_obj = RefereeCrew(
                    name=", ".join(ref_crew_names),
                    accuracy=avg_acc,
                    home_favor=avg_favor,
                    consistency=avg_con,
                    phantom_flag_rate=round(0.0005 + inaccuracy * 0.01, 5),
                    swallowed_whistle_rate=round(0.0008 + inaccuracy * 0.01, 5),
                    spot_error_rate=round(0.001 + inaccuracy * 0.015, 5),
                )

        from engine.coach_career import pregame_probability
        coach_expectation_home = pregame_probability(home_team,away_team,is_neutral)
        engine = ViperballEngine(
            home_team,
            away_team,
            seed=random.randint(1, 1000000),
            style_overrides=style_overrides,
            weather=season_weather,
            game_temp=game_temp,
            is_rivalry=game.is_rivalry_game,
            neutral_site=is_neutral,
            is_playoff=is_postseason,
            referee_crew=ref_crew_obj,
            bonus_possessions=bool(getattr(self, "bonus_possessions", False)),
            seventh_down_flags="stack" if getattr(self, "seventh_down_flags", False) else "",
            elects=bool(getattr(self, "elects", False)),
            **injury_kwargs,
            **dq_kwargs,
            **coaching_kwargs,
            **nfz_kwargs,
        )
        result = engine.simulate_game()
        result["coach_expectation_home"] = coach_expectation_home
        for _rec in _installs:
            _ti.record_game(_rec)
        result["is_rivalry_game"] = game.is_rivalry_game
        _carry_workload(home_team, engine.home_team)
        _carry_workload(away_team, engine.away_team)

        # Record game in referee pool for game log tracking
        if self.referee_pool is not None and ref_crew_names:
            result["week"] = game.week
            result["is_postseason"] = bool(is_postseason)
            self.referee_pool.record_game(ref_crew_names, result, year=0)

        if fcs_side != "home":
            for p in home_team.players:
                p.season_games_played = getattr(p, 'season_games_played', 0) + 1
        if fcs_side != "away":
            for p in away_team.players:
                p.season_games_played = getattr(p, 'season_games_played', 0) + 1

        game.home_score = result['final_score']['home']['score']
        game.away_score = result['final_score']['away']['score']
        game.completed = True

        home_metrics = calculate_viperball_metrics(result, 'home')
        away_metrics = calculate_viperball_metrics(result, 'away')

        game.home_metrics = home_metrics
        game.away_metrics = away_metrics
        # Full play by play only for human teams' games, unless the season
        # keeps it for every game. Every game keeps the compact tape
        # (engine/play_log.py).
        from engine.play_log import keep
        game.full_result = keep(self, game, result)

        # Compute DTW (Deserve to Win)
        dtw = calculate_game_dtw(result, home_metrics, away_metrics)
        game.home_dtw = dtw["home_dtw"]
        game.away_dtw = dtw["away_dtw"]
        game.dtw_result = dtw

        self._update_standings(game, result, home_metrics, away_metrics, fcs_side)
        return result

    def _update_standings(self, game: Game, result: Dict,
                          home_metrics: Dict, away_metrics: Dict,
                          fcs_side: Optional[str]):
        """Update standings for both teams after a game."""
        is_tie = game.home_score == game.away_score
        home_won = None if is_tie else (game.home_score > game.away_score)
        away_won = None if is_tie else (game.away_score > game.home_score)

        away_stats = result.get("final_score", {}).get("away", {}).get("stats", {})
        home_stats = result.get("final_score", {}).get("home", {}).get("stats", {})
        home_def_ints = (away_stats.get("kick_pass_interceptions", 0)
                         + away_stats.get("lateral_interceptions", 0))
        away_def_ints = (home_stats.get("kick_pass_interceptions", 0)
                         + home_stats.get("lateral_interceptions", 0))

        home_def_rush_allowed = away_stats.get("rushing_yards", 0)
        away_def_rush_allowed = home_stats.get("rushing_yards", 0)
        home_def_turnovers = (home_def_ints
                              + away_stats.get("fumbles_lost", 0)
                              + away_stats.get("turnovers_on_downs", 0))
        away_def_turnovers = (away_def_ints
                              + home_stats.get("fumbles_lost", 0)
                              + home_stats.get("turnovers_on_downs", 0))

        game_stats = result.get("stats", {})
        home_game_stats = game_stats.get("home", {})
        away_game_stats = game_stats.get("away", {})
        home_dye = home_game_stats.get("dye")
        away_dye = away_game_stats.get("dye")
        home_bonus = {"count": home_game_stats.get("bonus_possessions", 0),
                      "scores": home_game_stats.get("bonus_possession_scores", 0),
                      "yards": home_game_stats.get("bonus_possession_yards", 0)}
        away_bonus = {"count": away_game_stats.get("bonus_possessions", 0),
                      "scores": away_game_stats.get("bonus_possession_scores", 0),
                      "yards": away_game_stats.get("bonus_possession_yards", 0)}

        home_metrics["delta_yards_raw"] = home_game_stats.get("delta_yards", 0)
        away_metrics["delta_yards_raw"] = away_game_stats.get("delta_yards", 0)

        # Extract DTW data for standings accumulation
        dtw = getattr(game, 'dtw_result', None) or {}
        home_dtw_pct = dtw.get("home_dtw")
        away_dtw_pct = dtw.get("away_dtw")
        dtw_dye = dtw.get("dye_breakdown", {})

        if fcs_side != "home" and game.home_team in self.standings:
            self.standings[game.home_team].add_game_result(
                won=home_won,
                points_for=game.home_score,
                points_against=game.away_score,
                metrics=home_metrics,
                is_conference_game=game.is_conference_game,
                defensive_ints=home_def_ints,
                rushing_yards_allowed=home_def_rush_allowed,
                turnovers_forced=home_def_turnovers,
                dye_data=home_dye,
                opponent_dye_data=away_dye,
                bonus_data=home_bonus,
                opponent_bonus_data=away_bonus,
                game_stats=home_game_stats,
                opp_game_stats=away_game_stats,
                dtw_pct=home_dtw_pct,
                dtw_dye_breakdown=dtw_dye.get("home"),
                opponent_name=game.away_team,
            )

        if fcs_side != "away" and game.away_team in self.standings:
            self.standings[game.away_team].add_game_result(
                won=away_won,
                points_for=game.away_score,
                points_against=game.home_score,
                metrics=away_metrics,
                is_conference_game=game.is_conference_game,
                defensive_ints=away_def_ints,
                rushing_yards_allowed=away_def_rush_allowed,
                turnovers_forced=away_def_turnovers,
                dye_data=away_dye,
                opponent_dye_data=home_dye,
                bonus_data=away_bonus,
                opponent_bonus_data=home_bonus,
                game_stats=away_game_stats,
                opp_game_stats=home_game_stats,
                dtw_pct=away_dtw_pct,
                dtw_dye_breakdown=dtw_dye.get("away"),
                opponent_name=game.home_team,
            )

        # ── Dynamic prestige: update after every game ──
        if self.team_prestige is not None and not is_tie:
            from engine.nil_system import adjust_prestige_postgame

            home_record = self.standings.get(game.home_team)
            away_record = self.standings.get(game.away_team)

            if fcs_side != "home" and game.home_team in self.team_prestige:
                h_win_streak = getattr(home_record, 'win_streak', 0) if home_record else 0
                h_loss_streak = getattr(home_record, 'loss_streak', 0) if home_record else 0
                self.team_prestige[game.home_team] = adjust_prestige_postgame(
                    current_prestige=self.team_prestige[game.home_team],
                    won=(home_won is True),
                    opponent_prestige=self.team_prestige.get(game.away_team, 50),
                    win_streak=h_win_streak,
                    loss_streak=h_loss_streak,
                )

            if fcs_side != "away" and game.away_team in self.team_prestige:
                a_win_streak = getattr(away_record, 'win_streak', 0) if away_record else 0
                a_loss_streak = getattr(away_record, 'loss_streak', 0) if away_record else 0
                self.team_prestige[game.away_team] = adjust_prestige_postgame(
                    current_prestige=self.team_prestige[game.away_team],
                    won=(away_won is True),
                    opponent_prestige=self.team_prestige.get(game.home_team, 50),
                    win_streak=a_win_streak,
                    loss_streak=a_loss_streak,
                )

    def _weekly_award_prior_wins(self, award_category: str):
        """Count prior weekly award wins per recipient for diversification.

        Returns a dict mapping (player_name, team_name) -> win_count.
        ``award_category`` should be ``"Player"`` or ``"Coach"`` – it is
        matched against the award name substring so national and conference
        awards both contribute to the same history.
        """
        counts: Dict[str, int] = {}
        for a in self.weekly_awards:
            if award_category in a.get("award", ""):
                key = (a["player_name"], a["team_name"])
                counts[key] = counts.get(key, 0) + 1
        return counts

    @staticmethod
    def _apply_repeat_penalty(raw_score: float, prior_wins: int) -> float:
        """Discount a weekly-award score for prior winners to encourage diversity.

        Each previous win applies a 10% cumulative penalty (compounding).
        A one-time winner is scored at 90% of raw, two-time at 81%, etc.
        This means a repeat candidate must be meaningfully better than
        alternatives to win again, but a truly elite performance still can.
        """
        if prior_wins <= 0:
            return raw_score
        return raw_score * (0.90 ** prior_wins)

    def _compute_weekly_awards(self, week: int, week_games: List[Game]):
        """Compute Player of the Week awards after a week's games."""

        # Build prior-win counts for diversification (players & coaches)
        player_prior = self._weekly_award_prior_wins("Player")
        coach_prior = self._weekly_award_prior_wins("Coach")

        # Collect all player performances this week
        performances = []  # (player_name, team_name, position, score, stat_line)
        for game in week_games:
            if not game.completed or not getattr(game, "full_result", None):
                continue
            fr = game.full_result
            ps = fr.get("player_stats", {})
            for side, team_name in [("home", game.home_team), ("away", game.away_team)]:
                for p in ps.get(side, []):
                    name = p.get("name", "")
                    if not name:
                        continue
                    pos = p.get("position", "")
                    pos_lower = pos.lower()
                    # Score based on actual game performance
                    yards = p.get("yards", 0)
                    tds = p.get("tds", 0)
                    kp = split_kick_pass(p)
                    kp_yds = kp["kick_pass_yards"]
                    kp_tds = kp["kick_pass_tds"]
                    tackles = p.get("tackles", 0)
                    sacks = p.get("sacks", 0)
                    tfl = p.get("tfl", 0)
                    # Series plays replaced WPA: conversions (touches that
                    # gained the 20 yards or scored) and stops (plays that
                    # ended the other team's set and won the ball).
                    conv = p.get("conversions", 0) or 0
                    stops = p.get("stops", 0) or 0
                    # Offensive score
                    off_score = yards * 0.3 + tds * 25 + kp_yds * 0.25 + kp_tds * 20 + conv * 12
                    # Defensive score
                    def_score = tackles * 3 + sacks * 15 + tfl * 8 + stops * 20
                    # Use whichever is higher (position-agnostic)
                    if any(k in pos_lower for k in ["line", "safety", "keeper", "wedge"]):
                        score = def_score
                        stat_parts = [f"{tackles} TKL"]
                        if sacks:
                            stat_parts.append(f"{sacks} sacks")
                        if tfl:
                            stat_parts.append(f"{tfl} TFL")
                    else:
                        score = off_score
                        stat_parts = [f"{int(round(yards))} yds"]
                        if tds:
                            stat_parts.append(f"{tds} TD")
                        if kp_yds:
                            stat_parts.append(f"{int(round(kp_yds))} KP yds")
                        if kp_tds:
                            stat_parts.append(f"{kp_tds} KP TD")
                    stat_line = ", ".join(stat_parts)
                    performances.append((name, team_name, pos, score, stat_line))

        if not performances:
            return

        # National Player of the Week – apply repeat-winner penalty for ranking
        performances.sort(
            key=lambda x: self._apply_repeat_penalty(
                x[3], player_prior.get((x[0], x[1]), 0)
            ),
            reverse=True,
        )
        best = performances[0]
        self.weekly_awards.append({
            "week": week,
            "award": "National Player of the Week",
            "player_name": best[0],
            "team_name": best[1],
            "position": best[2],
            "stat_line": best[4],
        })

        # Conference Players of the Week – also penalise repeats
        conf_best: Dict[str, tuple] = {}
        for name, team_name, pos, score, stat_line in performances:
            conf = self.team_conferences.get(team_name, "")
            if not conf:
                continue
            adj = self._apply_repeat_penalty(
                score, player_prior.get((name, team_name), 0)
            )
            if conf not in conf_best or adj > conf_best[conf][5]:
                conf_best[conf] = (name, team_name, pos, score, stat_line, adj)

        for conf, (name, team_name, pos, _, stat_line, _adj) in conf_best.items():
            # Don't duplicate if same as national winner
            if name == best[0] and team_name == best[1]:
                continue
            self.weekly_awards.append({
                "week": week,
                "award": f"{conf} Player of the Week",
                "player_name": name,
                "team_name": team_name,
                "position": pos,
                "stat_line": stat_line,
            })

        # ── Coach of the Week ──
        # Score winning coaches by margin of victory + upset bonus
        coach_performances = []  # (coach_display, team_name, score, stat_line)
        for game in week_games:
            if not game.completed:
                continue
            if game.home_score == game.away_score:
                continue  # ties — no coach of the week for ties
            if game.home_score > game.away_score:
                win_team, lose_team = game.home_team, game.away_team
                margin = game.home_score - game.away_score
            else:
                win_team, lose_team = game.away_team, game.home_team
                margin = game.away_score - game.home_score
            # Get prestige for upset bonus
            win_prestige = getattr(self.teams.get(win_team), "prestige", 50) if win_team in self.teams else 50
            lose_prestige = getattr(self.teams.get(lose_team), "prestige", 50) if lose_team in self.teams else 50
            upset_bonus = max(0, (lose_prestige - win_prestige) * 0.5)
            coach_score = margin + upset_bonus
            # Look up head coach name
            coach_display = win_team
            staff = self.coaching_staffs.get(win_team, {})
            hc = staff.get("head_coach")
            if hc:
                first = getattr(hc, "first_name", "") or ""
                last = getattr(hc, "last_name", "") or ""
                cname = f"{first} {last}".strip()
                if cname:
                    coach_display = f"{cname} ({win_team})"
            # Build stat line
            rec = self.standings.get(win_team)
            rec_str = rec.record_str if rec else ""
            stat_line = f"W by {margin:.1f}" if margin != int(margin) else f"W by {int(margin)}"
            if rec_str:
                stat_line += f", {rec_str}"
            coach_performances.append((coach_display, win_team, coach_score, stat_line))

        if coach_performances:
            # Apply repeat-winner penalty for coach ranking
            coach_performances.sort(
                key=lambda x: self._apply_repeat_penalty(
                    x[2], coach_prior.get((x[0], x[1]), 0)
                ),
                reverse=True,
            )
            best_coach = coach_performances[0]
            self.weekly_awards.append({
                "week": week,
                "award": "National Coach of the Week",
                "player_name": best_coach[0],
                "team_name": best_coach[1],
                "position": "Coach",
                "stat_line": best_coach[3],
            })
            # Conference Coach of the Week – also penalise repeats
            conf_best_coach: Dict[str, tuple] = {}
            for coach_display, team_name, score, stat_line in coach_performances:
                conf = self.team_conferences.get(team_name, "")
                if not conf:
                    continue
                adj = self._apply_repeat_penalty(
                    score, coach_prior.get((coach_display, team_name), 0)
                )
                if conf not in conf_best_coach or adj > conf_best_coach[conf][4]:
                    conf_best_coach[conf] = (coach_display, team_name, score, stat_line, adj)
            for conf, (coach_display, team_name, _, stat_line, _adj) in conf_best_coach.items():
                if coach_display == best_coach[0] and team_name == best_coach[1]:
                    continue
                self.weekly_awards.append({
                    "week": week,
                    "award": f"{conf} Coach of the Week",
                    "player_name": coach_display,
                    "team_name": team_name,
                    "position": "Coach",
                    "stat_line": stat_line,
                })

    def simulate_week(self, week: Optional[int] = None, verbose: bool = False,
                      generate_polls: bool = True, rng=None,
                      dq_team_boosts: Optional[Dict[str, Dict[str, float]]] = None) -> List[Game]:
        """Simulate a single week of games. Returns list of games played.

        Args:
            week: Specific week number to simulate. If None, simulates the next
                  unplayed week.
            generate_polls: Whether to generate a poll after this week.
            verbose: Enable verbose output.
            dq_team_boosts: Optional dict of team_name -> boost_type -> boost_amount.

        Returns:
            List of Game objects that were simulated this week, or empty list
            if no games remain.
        """
        if week is None:
            week = self.get_next_unplayed_week()
            if week is None:
                return []

        if self.injury_tracker is not None:
            self.injury_tracker.resolve_week(week)
            self.injury_tracker.process_week(week, self.teams, self.standings)

        week_games = [g for g in self.schedule if g.week == week and not g.completed]

        # Bye week recovery: teams not playing this week get enhanced healing.
        # Identifies bye teams and gives them an extra resolve pass (double
        # recovery chance) plus no new practice injuries.
        playing_teams = set()
        for g in week_games:
            playing_teams.add(g.home_team)
            playing_teams.add(g.away_team)
        if self.injury_tracker is not None:
            bye_teams = [name for name in self.teams if name not in playing_teams]
            for team_name in bye_teams:
                # Extra recovery pass — bye week rest accelerates healing
                self.injury_tracker.resolve_week_bye(week, team_name)

        for game in week_games:
            self.simulate_game(game, verbose=verbose, dq_team_boosts=dq_team_boosts)

        if week_games:
            self._compute_weekly_awards(week, week_games)

        if generate_polls and week_games:
            self._generate_weekly_poll(week)

        return week_games

    def simulate_through_week(self, target_week: int, verbose: bool = False,
                              generate_polls: bool = True) -> List[Game]:
        """Simulate all unplayed weeks up to and including target_week.

        Returns all games simulated across those weeks.
        """
        all_games = []
        while True:
            next_week = self.get_next_unplayed_week()
            if next_week is None or next_week > target_week:
                break
            games = self.simulate_week(next_week, verbose=verbose,
                                       generate_polls=generate_polls)
            all_games.extend(games)
        return all_games

    def get_next_unplayed_week(self) -> Optional[int]:
        """Return the earliest week number with unplayed games, or None if all done."""
        unplayed_weeks = sorted(set(g.week for g in self.schedule if not g.completed))
        return unplayed_weeks[0] if unplayed_weeks else None

    def get_last_completed_week(self) -> int:
        """Return the highest week number that has been fully completed, or 0."""
        completed_weeks = set()
        all_weeks = set()
        for g in self.schedule:
            all_weeks.add(g.week)
            if g.completed:
                completed_weeks.add(g.week)

        last = 0
        for w in sorted(all_weeks):
            week_games = [g for g in self.schedule if g.week == w]
            if all(g.completed for g in week_games):
                last = w
            else:
                break
        return last

    def is_regular_season_complete(self) -> bool:
        """Return True if all scheduled regular-season games have been played."""
        return all(g.completed for g in self.schedule)

    def simulate_season(self, verbose: bool = False, generate_polls: bool = True):
        """Simulate all remaining regular season games, optionally generating weekly polls.

        Args:
        """
        while True:
            games = self.simulate_week(verbose=verbose, generate_polls=generate_polls)
            if not games:
                break

    def _win_pct_excluding(self, team_name: str, exclude_team: str) -> float:
        """Win percentage for team_name excluding all games against exclude_team.

        This prevents circular dependencies in SOS: an undefeated team no longer
        drags down its own opponents' records (and thus its own SOS).
        """
        wins = 0
        total = 0
        for game in self.schedule:
            if not game.completed:
                continue
            # Skip head-to-head games against the excluded team
            if game.home_team == team_name and game.away_team == exclude_team:
                continue
            if game.away_team == team_name and game.home_team == exclude_team:
                continue
            if game.home_team == team_name:
                total += 1
                if (game.home_score or 0) > (game.away_score or 0):
                    wins += 1
            elif game.away_team == team_name:
                total += 1
                if (game.away_score or 0) > (game.home_score or 0):
                    wins += 1
        return wins / total if total > 0 else 0.5

    def _calculate_sos(self, team_name: str) -> float:
        """Calculate strength of schedule based on opponent win pcts and opponent-opponent win pcts.

        Uses adjusted win percentages that exclude head-to-head games against
        the team being evaluated (standard RPI approach) so that dominant teams
        don't artificially deflate their own SOS.
        """
        opponents = set()
        for game in self.schedule:
            if game.completed:
                if game.home_team == team_name:
                    opponents.add(game.away_team)
                elif game.away_team == team_name:
                    opponents.add(game.home_team)

        if not opponents:
            return 0.5

        opp_win_pcts = []
        opp_opp_win_pcts = []
        for opp in opponents:
            if opp in self.standings:
                opp_wp = self._win_pct_excluding(opp, team_name)
                opp_win_pcts.append(opp_wp)
                opp_opps = set()
                for g in self.schedule:
                    if g.completed:
                        if g.home_team == opp and g.away_team != team_name:
                            opp_opps.add(g.away_team)
                        elif g.away_team == opp and g.home_team != team_name:
                            opp_opps.add(g.home_team)
                for oo in opp_opps:
                    if oo in self.standings:
                        opp_opp_win_pcts.append(self._win_pct_excluding(oo, team_name))

        direct = sum(opp_win_pcts) / len(opp_win_pcts) if opp_win_pcts else 0.5
        indirect = sum(opp_opp_win_pcts) / len(opp_opp_win_pcts) if opp_opp_win_pcts else 0.5
        return direct * 0.667 + indirect * 0.333

    def _get_current_rankings(self) -> Dict[str, int]:
        """Get current team rankings from latest poll, or by win pct if no poll exists"""
        if self.weekly_polls:
            latest = self.weekly_polls[-1]
            if latest.full_ranking_map:
                return latest.full_ranking_map
            return {r.team_name: r.rank for r in latest.rankings}
        return self._rankings_by_record()

    def _rankings_by_record(self) -> Dict[str, int]:
        """Fallback rankings based on win pct and point differential"""
        ranked = sorted(
            [(n, r) for n, r in self.standings.items() if r.games_played > 0],
            key=lambda x: (x[1].win_percentage, x[1].point_differential),
            reverse=True
        )
        return {name: i + 1 for i, (name, _) in enumerate(ranked)}

    def _get_rankings_at_week(self, week: int) -> Dict[str, int]:
        """Get team rankings from the most recent poll on or before the given week.

        Uses the poll closest to (but not after) the game week so that quality
        wins reflect opponent strength at the time of the matchup, not
        retroactively.
        """
        best_poll = None
        for poll in self.weekly_polls:
            if poll.week <= week:
                best_poll = poll
            else:
                break
        if best_poll is not None:
            if best_poll.full_ranking_map:
                return best_poll.full_ranking_map
            return {r.team_name: r.rank for r in best_poll.rankings}
        return self._rankings_by_record()

    def _count_quality_wins(self, team_name: str, rankings: Dict[str, int]) -> int:
        """Count wins against teams ranked in top 100 at time of the game."""
        quality = 0
        for game in self.schedule:
            if not game.completed:
                continue
            if game.home_team == team_name and (game.home_score or 0) > (game.away_score or 0):
                opp = game.away_team
            elif game.away_team == team_name and (game.away_score or 0) > (game.home_score or 0):
                opp = game.home_team
            else:
                continue
            week_rankings = self._get_rankings_at_week(game.week)
            if opp in week_rankings and week_rankings[opp] <= 100:
                quality += 1
        return quality

    def _quality_win_score(self, team_name: str, rankings: Dict[str, int]) -> float:
        """Score for wins against ranked teams, weighted by opponent rank tier at time of game.

        Uses the poll from the week the game was played (not retroactive rankings)
        so teams are rewarded for beating opponents who were strong when they
        actually played them.

        Tiers (expanded to top-100):
          Top 5:   10 pts   — elite wins rewarded heavily
          Top 10:   5 pts   — marquee wins
          Top 25:   3 pts   — strong wins
          Top 50:   2 pts   — solid wins
          Top 100:  1 pt    — respectable wins
        """
        score = 0.0
        for game in self.schedule:
            if not game.completed:
                continue
            if game.home_team == team_name and (game.home_score or 0) > (game.away_score or 0):
                opp = game.away_team
            elif game.away_team == team_name and (game.away_score or 0) > (game.home_score or 0):
                opp = game.home_team
            else:
                continue
            week_rankings = self._get_rankings_at_week(game.week)
            if opp in week_rankings and week_rankings[opp] <= 100:
                rank = week_rankings[opp]
                if rank <= 5:
                    score += 10.0
                elif rank <= 10:
                    score += 5.0
                elif rank <= 25:
                    score += 3.0
                elif rank <= 50:
                    score += 2.0
                else:
                    score += 1.0
        return score

    def _loss_quality_score(self, team_name: str, rankings: Dict[str, int]) -> float:
        """Losses to top-10 teams penalized less; losses to unranked/weak teams penalized heavily.

        Uses rankings at time of game, not retroactive.
        """
        penalty = 0.0
        for game in self.schedule:
            if not game.completed:
                continue
            if game.home_team == team_name and (game.home_score or 0) < (game.away_score or 0):
                opp = game.away_team
            elif game.away_team == team_name and (game.away_score or 0) < (game.home_score or 0):
                opp = game.home_team
            else:
                continue
            week_rankings = self._get_rankings_at_week(game.week)
            if opp in week_rankings:
                rank = week_rankings[opp]
                if rank <= 5:
                    penalty += 0.5
                elif rank <= 10:
                    penalty += 1.0
                elif rank <= 25:
                    penalty += 2.0
                elif rank <= 50:
                    penalty += 3.0
                else:
                    penalty += 4.0
            else:
                penalty += 4.5
        return penalty

    def _non_conference_record(self, team_name: str) -> Tuple[int, int, int]:
        """Get non-conference wins, losses, and ties"""
        nc_wins = 0
        nc_losses = 0
        nc_ties = 0
        for game in self.schedule:
            if not game.completed or game.is_conference_game:
                continue
            if game.home_team == team_name:
                hs, aws = (game.home_score or 0), (game.away_score or 0)
                if hs > aws:
                    nc_wins += 1
                elif aws > hs:
                    nc_losses += 1
                else:
                    nc_ties += 1
            elif game.away_team == team_name:
                hs, aws = (game.home_score or 0), (game.away_score or 0)
                if aws > hs:
                    nc_wins += 1
                elif hs > aws:
                    nc_losses += 1
                else:
                    nc_ties += 1
        return nc_wins, nc_losses, nc_ties

    def _conference_strength(self, conference: str) -> float:
        """Calculate conference strength based on non-conference performance of all members"""
        conf_teams = self.conferences.get(conference, [])
        if not conf_teams:
            return 0.5
        total_nc_wins = 0
        total_nc_games = 0
        for team in conf_teams:
            nc_w, nc_l, nc_t = self._non_conference_record(team)
            total_nc_wins += nc_w
            total_nc_games += nc_w + nc_l + nc_t
        return total_nc_wins / total_nc_games if total_nc_games > 0 else 0.5

    def calculate_power_index(self, team_name: str) -> float:
        """Calculate comprehensive Power Index for a team.

        Components (100-point scale):
        - Win percentage:       40 pts  (primary driver — winning matters most)
        - Strength of schedule: 15 pts
        - Quality wins:         20 pts max (weighted by opponent rank tier, expanded to top-100)
        - Loss quality:        -penalty (bad losses hurt more)
        - Non-conf record:      10 pts
        - Conference strength:   5 pts  (reduced — being in a good league ≠ being good)
        - Point differential:   10 pts
        """
        record = self.standings.get(team_name)
        if not record or record.games_played == 0:
            return 0.0

        rankings = self._get_current_rankings()

        win_component = record.win_percentage * 40.0

        sos = self._calculate_sos(team_name)
        sos_component = sos * 15.0

        qw_score = self._quality_win_score(team_name, rankings)
        qw_component = min(20.0, qw_score)

        loss_penalty = self._loss_quality_score(team_name, rankings)

        nc_w, nc_l, nc_t = self._non_conference_record(team_name)
        nc_total = nc_w + nc_l + nc_t
        nc_component = (nc_w / nc_total * 10.0) if nc_total > 0 else 5.0

        conf = self.team_conferences.get(team_name, "")
        conf_str = self._conference_strength(conf) if conf else 0.5
        conf_component = conf_str * 5.0

        ppg = record.points_for / max(1, record.games_played)
        ppg_against = record.points_against / max(1, record.games_played)
        diff = ppg - ppg_against
        diff_component = min(10.0, max(0.0, (diff + 20) * 0.25))

        power = (win_component + sos_component + qw_component + nc_component +
                 conf_component + diff_component - loss_penalty)
        return max(0.0, round(power, 2))

    def get_all_power_rankings(self) -> List[Tuple[str, float, float]]:
        """Get all teams sorted by power index. Returns [(team_name, power_index, quality_win_score)]"""
        rankings = self._get_current_rankings()
        results = []
        for team_name, record in self.standings.items():
            if record.games_played > 0:
                pi = self.calculate_power_index(team_name)
                qw = self._quality_win_score(team_name, rankings)
                results.append((team_name, pi, qw))
        results.sort(key=lambda x: x[1], reverse=True)
        return results

    def get_conference_champions(self) -> Dict[str, str]:
        """Determine conference champion for each conference (best conf record, then overall)"""
        champions = {}
        for conf_name in self.conferences:
            conf_standings = self.get_conference_standings(conf_name)
            if conf_standings:
                champions[conf_name] = conf_standings[0].team_name
        return champions

    def _calculate_poll_score(self, record: TeamRecord) -> float:
        """Calculate poll ranking score using Power Index"""
        if record.games_played == 0:
            return 0.0
        return self.calculate_power_index(record.team_name)

    def _generate_weekly_poll(self, week: int):
        """Generate rankings after a week using Power Index"""
        prev_poll = self.weekly_polls[-1] if self.weekly_polls else None
        prev_ranks = {}
        if prev_poll:
            for r in prev_poll.rankings:
                prev_ranks[r.team_name] = r.rank

        power_rankings = self.get_all_power_rankings()
        current_rankings = self._get_current_rankings()

        sos_list = []
        for team_name, record in self.standings.items():
            if record.games_played > 0:
                sos_list.append((team_name, self._calculate_sos(team_name)))
        sos_list.sort(key=lambda x: x[1], reverse=True)
        sos_rank_map = {name: i + 1 for i, (name, _) in enumerate(sos_list)}

        rankings = []
        for i, (team_name, pi, qw) in enumerate(power_rankings[:25], 1):
            record = self.standings[team_name]
            rankings.append(PollRanking(
                rank=i,
                team_name=team_name,
                record=record.record_str,
                conference=record.conference,
                poll_score=round(pi, 2),
                prev_rank=prev_ranks.get(team_name),
                power_index=round(pi, 2),
                quality_wins=qw,
                sos_rank=sos_rank_map.get(team_name, 0),
            ))

        full_rank_map = {name: i + 1 for i, (name, _, _) in enumerate(power_rankings)}
        from .regional_polls import build_regional_polls
        regional = build_regional_polls(
            week, self.team_states, self.standings, self.schedule,
            power_rankings, getattr(prev_poll, "regional_rankings", {}),
            full_rank_map, self.weekly_polls,
        )
        self.weekly_polls.append(WeeklyPoll(week=week, rankings=rankings,
                                            full_ranking_map=full_rank_map,
                                            regional_rankings=regional))

    def get_standings_sorted(self) -> List[TeamRecord]:
        """Get standings sorted by win percentage, then point differential"""
        return sorted(
            self.standings.values(),
            key=lambda r: (r.win_percentage, r.point_differential),
            reverse=True
        )

    def get_conference_standings(self, conference_name: str) -> List[TeamRecord]:
        """Get standings filtered to a specific conference, sorted by conf record then overall"""
        conf_teams = self.conferences.get(conference_name, [])
        conf_records = [
            self.standings[t] for t in conf_teams
            if t in self.standings
        ]
        return sorted(
            conf_records,
            key=lambda r: (r.conf_win_percentage, r.win_percentage, r.point_differential),
            reverse=True
        )

    def _count_bad_losses(self, team_name: str, rankings: Dict[str, int]) -> int:
        """Count losses to teams ranked outside the top 50 (or unranked)."""
        bad = 0
        for game in self.schedule:
            if not game.completed:
                continue
            if game.home_team == team_name and (game.home_score or 0) < (game.away_score or 0):
                opp = game.away_team
            elif game.away_team == team_name and (game.away_score or 0) < (game.home_score or 0):
                opp = game.home_team
            else:
                continue
            opp_rank = rankings.get(opp, 999)
            if opp_rank > 50:
                bad += 1
        return bad

    def get_playoff_teams(self, num_teams: int = 4) -> List[TeamRecord]:
        """Select playoff teams: qualified conference champions get auto-bids, remaining spots
        filled by power index with a bad-loss gate for at-large teams.

        Auto-bid requirements: conference champion must be at or above .500.
        Champions below .500 forfeit their auto-bid; that slot converts to at-large.

        At-large gate: teams with 3+ losses to opponents ranked outside the top 50
        are ineligible for at-large selection (too many bad losses).
        """
        # The announced field is final; later poll requests and bowl results
        # must not reseed it or change the bid types.
        if getattr(self, "_postseason_announced", False):
            return [self.standings[n] for n in self._playoff_field]

        champions = self.get_conference_champions()
        num_conferences = len(champions)
        rankings = self._get_current_rankings()

        # Separate qualified and disqualified auto-bids
        auto_bid_teams = set()
        self._playoff_bid_types = {}

        if num_conferences > 0 and num_teams >= num_conferences:
            for conf, champ in champions.items():
                rec = self.standings.get(champ)
                if rec and rec.win_percentage >= 0.5:
                    auto_bid_teams.add(champ)
                    self._playoff_bid_types[champ] = "auto"
                # else: sub-.500 champion forfeits auto-bid → slot becomes at-large

            at_large_spots = num_teams - len(auto_bid_teams)

            power_ranked = self.get_all_power_rankings()
            at_large = []
            for team_name, pi, qw in power_ranked:
                if team_name not in auto_bid_teams:
                    if len(at_large) >= at_large_spots:
                        break
                    bad_losses = self._count_bad_losses(team_name, rankings)
                    if bad_losses >= 3:
                        continue  # Too many bad losses — skip
                    at_large.append(team_name)
                    self._playoff_bid_types[team_name] = "at-large"

            all_playoff_names = list(auto_bid_teams) + at_large

            pi_map = {name: pi for name, pi, _ in power_ranked}
            all_playoff_names.sort(key=lambda n: pi_map.get(n, 0), reverse=True)

            return [self.standings[n] for n in all_playoff_names if n in self.standings]
        else:
            power_ranked = self.get_all_power_rankings()
            result = []
            for team_name, pi, qw in power_ranked[:num_teams]:
                self._playoff_bid_types[team_name] = "at-large"
                result.append(self.standings[team_name])
            return result

    def get_playoff_bid_type(self, team_name: str) -> str:
        """Get whether a team earned an 'auto' or 'at-large' bid"""
        return getattr(self, '_playoff_bid_types', {}).get(team_name, "")

    def get_bracketology(self, num_teams: int = 8) -> dict:
        """Generate projected playoff bracket without simulating games.

        Returns a dict with field, bracket matchups, and bubble teams.
        """
        # Get projected field (reuses conference champion + at-large logic)
        playoff_teams = self.get_playoff_teams(num_teams)
        seeds = [t.team_name for t in playoff_teams]
        effective = len(seeds)

        if effective < 2:
            return {"field": [], "bracket": [], "bubble_in": [], "bubble_out": [], "num_teams": 0}

        # Compute SOS ranks for all teams
        sos_list = []
        for team_name, record in self.standings.items():
            if record.games_played > 0:
                sos_list.append((team_name, self._calculate_sos(team_name)))
        sos_list.sort(key=lambda x: x[1], reverse=True)
        sos_rank_map = {name: i + 1 for i, (name, _) in enumerate(sos_list)}

        # Build field list
        field = []
        for i, team_name in enumerate(seeds):
            rec = self.standings[team_name]
            field.append({
                "seed": i + 1,
                "team_name": team_name,
                "record": rec.record_str,
                "conference": self.team_conferences.get(team_name, ""),
                "bid_type": self.get_playoff_bid_type(team_name),
                "power_index": round(self.calculate_power_index(team_name), 2),
                "quality_wins": self._count_quality_wins(team_name, self._get_current_rankings()),
                "sos_rank": sos_rank_map.get(team_name, 0),
            })

        # Build projected bracket matchups (no simulation)
        bracket = self._build_bracket_matchups(seeds, effective)

        # Bubble teams
        power_ranked = self.get_all_power_rankings()
        field_set = set(seeds)
        bubble_in = field[-4:] if len(field) >= 4 else field[:]
        bubble_out = []
        for team_name, pi, qw in power_ranked:
            if team_name not in field_set:
                rec = self.standings[team_name]
                bubble_out.append({
                    "team_name": team_name,
                    "record": rec.record_str,
                    "conference": self.team_conferences.get(team_name, ""),
                    "power_index": round(pi, 2),
                    "quality_wins": qw,
                    "sos_rank": sos_rank_map.get(team_name, 0),
                })
                if len(bubble_out) >= 4:
                    break

        return {
            "field": field,
            "bracket": bracket,
            "bubble_in": bubble_in,
            "bubble_out": bubble_out,
            "num_teams": effective,
        }

    def _build_bracket_matchups(self, seeds: list, num_teams: int) -> list:
        """Build bracket matchup structure without simulating games."""
        rounds = []

        if num_teams <= 4:
            rounds.append({
                "round_label": "National Semifinals", "week": 999,
                "matchups": [
                    {"home_seed": 1, "home_team": seeds[0], "away_seed": num_teams, "away_team": seeds[num_teams - 1]},
                    {"home_seed": 2, "home_team": seeds[1], "away_seed": num_teams - 1, "away_team": seeds[num_teams - 2]},
                ] if num_teams >= 4 else [
                    {"home_seed": 1, "home_team": seeds[0], "away_seed": 2, "away_team": seeds[1]},
                ],
            })
            rounds.append({
                "round_label": "National Championship", "week": 1000,
                "matchups": [{"home_seed": None, "home_team": "TBD", "away_seed": None, "away_team": "TBD"}],
            })

        elif num_teams == 8:
            rounds.append({
                "round_label": "Quarterfinals", "week": 998,
                "matchups": [{"home_seed": i + 1, "home_team": seeds[i], "away_seed": 8 - i, "away_team": seeds[7 - i]} for i in range(4)],
            })
            rounds.append({"round_label": "National Semifinals", "week": 999, "matchups": [
                {"home_seed": None, "home_team": "TBD", "away_seed": None, "away_team": "TBD"},
                {"home_seed": None, "home_team": "TBD", "away_seed": None, "away_team": "TBD"},
            ]})
            rounds.append({"round_label": "National Championship", "week": 1000, "matchups": [
                {"home_seed": None, "home_team": "TBD", "away_seed": None, "away_team": "TBD"},
            ]})

        elif num_teams == 12:
            rounds.append({
                "round_label": "First Round", "week": 997,
                "matchups": [{"home_seed": 5 + i, "home_team": seeds[4 + i], "away_seed": 12 - i, "away_team": seeds[11 - i]} for i in range(4)],
            })
            rounds.append({
                "round_label": "Quarterfinals", "week": 998,
                "matchups": [
                    {"home_seed": 1, "home_team": seeds[0], "away_seed": None, "away_team": "Winner 8/9"},
                    {"home_seed": 2, "home_team": seeds[1], "away_seed": None, "away_team": "Winner 7/10"},
                    {"home_seed": 3, "home_team": seeds[2], "away_seed": None, "away_team": "Winner 6/11"},
                    {"home_seed": 4, "home_team": seeds[3], "away_seed": None, "away_team": "Winner 5/12"},
                ],
            })
            rounds.append({"round_label": "National Semifinals", "week": 999, "matchups": [
                {"home_seed": None, "home_team": "TBD", "away_seed": None, "away_team": "TBD"},
                {"home_seed": None, "home_team": "TBD", "away_seed": None, "away_team": "TBD"},
            ]})
            rounds.append({"round_label": "National Championship", "week": 1000, "matchups": [
                {"home_seed": None, "home_team": "TBD", "away_seed": None, "away_team": "TBD"},
            ]})

        elif num_teams == 16:
            rounds.append({
                "round_label": "Octofinals", "week": 997,
                "matchups": [{"home_seed": i + 1, "home_team": seeds[i], "away_seed": 16 - i, "away_team": seeds[15 - i]} for i in range(8)],
            })
            rounds.append({"round_label": "Quarterfinals", "week": 998, "matchups": [
                {"home_seed": None, "home_team": "TBD", "away_seed": None, "away_team": "TBD"} for _ in range(4)
            ]})
            rounds.append({"round_label": "National Semifinals", "week": 999, "matchups": [
                {"home_seed": None, "home_team": "TBD", "away_seed": None, "away_team": "TBD"} for _ in range(2)
            ]})
            rounds.append({"round_label": "National Championship", "week": 1000, "matchups": [
                {"home_seed": None, "home_team": "TBD", "away_seed": None, "away_team": "TBD"},
            ]})

        elif num_teams == 24:
            rounds.append({
                "round_label": "First Round", "week": 996,
                "matchups": [{"home_seed": 9 + i, "home_team": seeds[8 + i], "away_seed": 24 - i, "away_team": seeds[23 - i]} for i in range(8)],
            })
            rounds.append({
                "round_label": "Octofinals", "week": 997,
                "matchups": [
                    {"home_seed": i + 1, "home_team": seeds[i], "away_seed": None, "away_team": f"Winner {9 + (7 - i)}/{24 - (7 - i)}"} for i in range(8)
                ],
            })
            rounds.append({"round_label": "Quarterfinals", "week": 998, "matchups": [
                {"home_seed": None, "home_team": "TBD", "away_seed": None, "away_team": "TBD"} for _ in range(4)
            ]})
            rounds.append({"round_label": "National Semifinals", "week": 999, "matchups": [
                {"home_seed": None, "home_team": "TBD", "away_seed": None, "away_team": "TBD"} for _ in range(2)
            ]})
            rounds.append({"round_label": "National Championship", "week": 1000, "matchups": [
                {"home_seed": None, "home_team": "TBD", "away_seed": None, "away_team": "TBD"},
            ]})

        elif num_teams == 32:
            rounds.append({
                "round_label": "First Round", "week": 996,
                "matchups": [{"home_seed": i + 1, "home_team": seeds[i], "away_seed": 32 - i, "away_team": seeds[31 - i]} for i in range(16)],
            })
            rounds.append({"round_label": "Octofinals", "week": 997, "matchups": [
                {"home_seed": None, "home_team": "TBD", "away_seed": None, "away_team": "TBD"} for _ in range(8)
            ]})
            rounds.append({"round_label": "Quarterfinals", "week": 998, "matchups": [
                {"home_seed": None, "home_team": "TBD", "away_seed": None, "away_team": "TBD"} for _ in range(4)
            ]})
            rounds.append({"round_label": "National Semifinals", "week": 999, "matchups": [
                {"home_seed": None, "home_team": "TBD", "away_seed": None, "away_team": "TBD"} for _ in range(2)
            ]})
            rounds.append({"round_label": "National Championship", "week": 1000, "matchups": [
                {"home_seed": None, "home_team": "TBD", "away_seed": None, "away_team": "TBD"},
            ]})

        return rounds

    def get_latest_poll(self) -> Optional[WeeklyPoll]:
        return self.weekly_polls[-1] if self.weekly_polls else None

    def get_total_weeks(self) -> int:
        if not self.schedule:
            return 0
        return max(g.week for g in self.schedule)

    def _get_winner(self, game: Game) -> str:
        return game.home_team if (game.home_score or 0) > (game.away_score or 0) else game.away_team

    @staticmethod
    def _pick_game_mvp(game: Game) -> Optional[Tuple[str, str, str]]:
        """Pick MVP from a completed game. Returns (player_name, team_name, reason) or None."""
        fr = getattr(game, "full_result", None)
        if not fr:
            return None
        ps = fr.get("player_stats", {})
        best_score = -1.0
        best = None
        for side, team_name in [("home", game.home_team), ("away", game.away_team)]:
            for p in ps.get(side, []):
                name = p.get("name", "")
                if not name:
                    continue
                yards = p.get("yards", 0)
                tds = p.get("tds", 0)
                kp = split_kick_pass(p)
                kp_yds = kp["kick_pass_yards"]
                kp_tds = kp["kick_pass_tds"]
                tackles = p.get("tackles", 0)
                sacks = p.get("sacks", 0)
                conv = p.get("conversions", 0) or 0
                stops = p.get("stops", 0) or 0
                score = (yards * 0.3 + tds * 25 + kp_yds * 0.25 + kp_tds * 20 + tackles * 3 + sacks * 15
                         + conv * 12 + stops * 20)
                if score > best_score:
                    best_score = score
                    parts = []
                    if yards:
                        parts.append(f"{yards} yds")
                    if tds:
                        parts.append(f"{tds} TD")
                    if kp_yds:
                        parts.append(f"{kp_yds} KP yds")
                    if tackles:
                        parts.append(f"{tackles} TKL")
                    best = (name, team_name, ", ".join(parts) if parts else "")
        return best

    def _play_round(self, matchups: list, week: int, verbose: bool = False) -> list:
        games = []
        existing = {(g.home_team, g.away_team): g
                    for g in self.playoff_bracket if g.week == week}
        for home, away in matchups:
            game = existing.get((home, away))
            if game is None:
                game = Game(week=week, home_team=home, away_team=away)
                self.playoff_bracket.append(game)
            games.append(game)
        for game in games:
            if game.completed:
                continue
            self.simulate_game(game, verbose=verbose)
            mvp = self._pick_game_mvp(game)
            if mvp:
                game.mvp_name = mvp[0]
                game.mvp_team = mvp[1]
                game.mvp_reason = mvp[2]
        return games

    def _ref_reserve(self, week: int) -> int:
        """How many of the best eligible officials to hold back for the
        playoff games still to come after this one's round: three per game.
        Bowls come before the playoff, so they hold back the whole bracket."""
        size = int(getattr(self, "_playoff_size", 0) or getattr(self, "_ref_playoff_size", 0) or 0)
        if week < 900 or size < 2:
            return 0
        if week >= 1001:
            later = size - 1
        elif week >= 1000:
            later = 0
        else:
            later = min(size - 1, 2 ** max(0, 1000 - week) - 1)
        return 3 * later

    def _lock_playoff_field(self, num_teams: int) -> list:
        """Select and retain the playoff teams, including for old saves."""
        if getattr(self, "_postseason_announced", False):
            return list(self._playoff_field)
        self._playoff_size = num_teams
        kept = [n for n in (getattr(self, "_playoff_field", None) or []) if n in self.standings]
        if len(kept) == num_teams:
            playoff_teams = [self.standings[n] for n in kept]
        else:
            playoff_teams = self.get_playoff_teams(num_teams)
        # Never a team that played a bowl.
        bowl_teams = {n for bg in (getattr(self, "bowl_games", None) or [])
                      for n in (bg.game.home_team, bg.game.away_team)}
        if bowl_teams & {t.team_name for t in playoff_teams}:
            ranked = [self.standings[n] for n, _pi, _qw in self.get_all_power_rankings()
                      if n in self.standings and n not in bowl_teams]
            keep = [t for t in playoff_teams if t.team_name not in bowl_teams]
            for t in ranked:
                if len(keep) >= num_teams:
                    break
                if t not in keep:
                    keep.append(t)
            playoff_teams = keep
        seeds = [t.team_name for t in playoff_teams]
        self._playoff_field = seeds
        self.playoff_seeds = {name: i + 1 for i, name in enumerate(seeds)}
        return seeds

    def announce_postseason(self, playoff_size: int, bowl_count: int,
                            bowl_names: Optional[List[str]] = None):
        """Publish the field and fixtures without playing any games.

        Zero bowls here means none (the API's bowls-off setting). Selection
        is idempotent so reopening a save or playing a bowl cannot change it.
        """
        if getattr(self, "_postseason_announced", False):
            return
        seeds = self._lock_playoff_field(playoff_size)
        self._ref_playoff_size = playoff_size
        self._postseason_field = [
            {"seed": i + 1, "team_name": name,
             "record": self.standings[name].record_str,
             "conference": self.team_conferences.get(name, ""),
             "bid_type": self.get_playoff_bid_type(name)}
            for i, name in enumerate(seeds)
        ]
        # Publish actual opening-round fixtures. Future rounds depend on
        # results and are shown as bracket slots, not fictitious games.
        if not self.playoff_bracket and len(seeds) in (4, 8, 12, 16, 24, 32):
            opening = self._build_bracket_matchups(seeds, len(seeds))[0]
            for m in opening["matchups"]:
                self.playoff_bracket.append(Game(
                    week=opening["week"], home_team=m["home_team"],
                    away_team=m["away_team"]))
        if bowl_count > 0 and not self.bowl_games:
            self._schedule_bowls(bowl_count, playoff_size, bowl_names)
        # Mark the final poll only, leaving historical weekly polls intact.
        if self.weekly_polls:
            for row in self.weekly_polls[-1].rankings:
                row.bid_type = self.get_playoff_bid_type(row.team_name)
        self._postseason_announced = True

    def postseason_field(self) -> list:
        """Selection-day seeds and records; old completed saves retain seeds."""
        field = getattr(self, "_postseason_field", None)
        if field is not None:
            return field
        return [
            {"seed": seed, "team_name": name, "record": "",
             "conference": self.team_conferences.get(name, ""),
             "bid_type": self.get_playoff_bid_type(name)}
            for name, seed in sorted((getattr(self, "playoff_seeds", {}) or {}).items(),
                                     key=lambda item: item[1])
        ]

    def simulate_playoff(self, num_teams: int = 4, verbose: bool = False):
        seeds = self._lock_playoff_field(num_teams)
        num_teams = len(seeds)
        if num_teams not in (4, 8, 12, 16, 24, 32):
            raise ValueError("Not enough eligible teams for a supported playoff field")
        self._playoff_size = num_teams

        if num_teams == 4:
            semis = self._play_round(
                [(seeds[0], seeds[3]), (seeds[1], seeds[2])], week=999, verbose=verbose
            )
            final_matchup = [(self._get_winner(semis[0]), self._get_winner(semis[1]))]
            finals = self._play_round(final_matchup, week=1000, verbose=verbose)
            self.champion = self._get_winner(finals[0])

        elif num_teams == 8:
            quarters = self._play_round(
                [(seeds[i], seeds[7 - i]) for i in range(4)], week=998, verbose=verbose
            )
            qw = [self._get_winner(g) for g in quarters]
            semis = self._play_round(
                [(qw[0], qw[3]), (qw[1], qw[2])], week=999, verbose=verbose
            )
            finals = self._play_round(
                [(self._get_winner(semis[0]), self._get_winner(semis[1]))], week=1000, verbose=verbose
            )
            self.champion = self._get_winner(finals[0])

        elif num_teams == 12:
            byes = seeds[:4]
            first_round = self._play_round(
                [(seeds[4 + i], seeds[11 - i]) for i in range(4)], week=997, verbose=verbose
            )
            frw = [self._get_winner(g) for g in first_round]
            quarter_matchups = [
                (byes[0], frw[3]),
                (byes[1], frw[2]),
                (byes[2], frw[1]),
                (byes[3], frw[0]),
            ]
            quarters = self._play_round(quarter_matchups, week=998, verbose=verbose)
            qw = [self._get_winner(g) for g in quarters]
            semis = self._play_round(
                [(qw[0], qw[3]), (qw[1], qw[2])], week=999, verbose=verbose
            )
            finals = self._play_round(
                [(self._get_winner(semis[0]), self._get_winner(semis[1]))], week=1000, verbose=verbose
            )
            self.champion = self._get_winner(finals[0])

        elif num_teams == 16:
            first_round = self._play_round(
                [(seeds[i], seeds[15 - i]) for i in range(8)], week=997, verbose=verbose
            )
            frw = [self._get_winner(g) for g in first_round]
            quarters = self._play_round(
                [(frw[i], frw[7 - i]) for i in range(4)], week=998, verbose=verbose
            )
            qw = [self._get_winner(g) for g in quarters]
            semis = self._play_round(
                [(qw[0], qw[3]), (qw[1], qw[2])], week=999, verbose=verbose
            )
            finals = self._play_round(
                [(self._get_winner(semis[0]), self._get_winner(semis[1]))], week=1000, verbose=verbose
            )
            self.champion = self._get_winner(finals[0])

        elif num_teams == 24:
            byes = seeds[:8]
            first_round = self._play_round(
                [(seeds[8 + i], seeds[23 - i]) for i in range(8)], week=996, verbose=verbose
            )
            frw = [self._get_winner(g) for g in first_round]
            second_matchups = [
                (byes[0], frw[7]),
                (byes[1], frw[6]),
                (byes[2], frw[5]),
                (byes[3], frw[4]),
                (byes[4], frw[3]),
                (byes[5], frw[2]),
                (byes[6], frw[1]),
                (byes[7], frw[0]),
            ]
            second_round = self._play_round(second_matchups, week=997, verbose=verbose)
            srw = [self._get_winner(g) for g in second_round]
            quarters = self._play_round(
                [(srw[i], srw[7 - i]) for i in range(4)], week=998, verbose=verbose
            )
            qw = [self._get_winner(g) for g in quarters]
            semis = self._play_round(
                [(qw[0], qw[3]), (qw[1], qw[2])], week=999, verbose=verbose
            )
            finals = self._play_round(
                [(self._get_winner(semis[0]), self._get_winner(semis[1]))], week=1000, verbose=verbose
            )
            self.champion = self._get_winner(finals[0])

        elif num_teams == 32:
            first_round = self._play_round(
                [(seeds[i], seeds[31 - i]) for i in range(16)], week=996, verbose=verbose
            )
            frw = [self._get_winner(g) for g in first_round]
            second_round = self._play_round(
                [(frw[i], frw[15 - i]) for i in range(8)], week=997, verbose=verbose
            )
            srw = [self._get_winner(g) for g in second_round]
            quarters = self._play_round(
                [(srw[i], srw[7 - i]) for i in range(4)], week=998, verbose=verbose
            )
            qw = [self._get_winner(g) for g in quarters]
            semis = self._play_round(
                [(qw[0], qw[3]), (qw[1], qw[2])], week=999, verbose=verbose
            )
            finals = self._play_round(
                [(self._get_winner(semis[0]), self._get_winner(semis[1]))], week=1000, verbose=verbose
            )
            self.champion = self._get_winner(finals[0])

    def simulate_bowls(self, bowl_count: int = 0, playoff_size: int = 4,
                       bowl_names: Optional[List[str]] = None, verbose: bool = False):
        """Play the announced bowls, retaining the legacy direct-call auto count."""
        if not getattr(self, "_postseason_announced", False):
            if bowl_count <= 0:
                bowl_count = get_recommended_bowl_count(len(self.standings), playoff_size)
            self.announce_postseason(playoff_size, bowl_count, bowl_names)
        for bowl in self.bowl_games:
            if bowl.game.completed:
                continue
            self.simulate_game(bowl.game, verbose=verbose)
            mvp = self._pick_game_mvp(bowl.game)
            if mvp:
                bowl.mvp_name, bowl.mvp_team, bowl.mvp_reason = mvp

    def _schedule_bowls(self, bowl_count: int, playoff_size: int,
                        bowl_names: Optional[List[str]] = None):
        """Assign bowls to non-playoff teams without simulating them."""
        standings = self.get_standings_sorted()
        playoff_team_names = set(self._playoff_field)

        non_playoff = [t for t in standings if t.team_name not in playoff_team_names]

        total_games = max((t.wins + t.losses + t.ties) for t in standings) if standings else 0
        threshold = total_games / 2 if total_games > 0 else 0

        eligible = [t for t in non_playoff if t.wins >= threshold]
        sub_500 = [t for t in non_playoff if t.wins < threshold]

        teams_needed = bowl_count * 2
        pool = list(eligible)
        if len(pool) < teams_needed:
            for t in sub_500:
                if len(pool) >= teams_needed:
                    break
                pool.append(t)

        if len(pool) < 2:
            return
        bowl_count = min(bowl_count, len(pool) // 2)

        tier_list = [1 if i < 2 else (2 if i < 4 else 3) for i in range(bowl_count)]
        if bowl_names:
            names = list(bowl_names)
            while len(names) < bowl_count:
                names.append(f"Bowl Game {len(names) + 1}")
        else:
            names = generate_bowl_names(bowl_count, tier_list)

        max_win_diff = 3
        used = set()
        matchups = []

        for i in range(bowl_count):
            best_pair = None
            best_diff = 999

            for a_idx in range(len(pool)):
                if a_idx in used:
                    continue
                for b_idx in range(a_idx + 1, len(pool)):
                    if b_idx in used:
                        continue
                    a, b = pool[a_idx], pool[b_idx]
                    win_diff = abs(a.wins - b.wins)
                    same_conf = (a.conference == b.conference and a.conference != "")
                    penalty = 2 if same_conf else 0
                    score = win_diff + penalty
                    if score < best_diff:
                        best_diff = score
                        best_pair = (a_idx, b_idx)

            if best_pair is None:
                break

            ai, bi = best_pair
            used.add(ai)
            used.add(bi)
            matchups.append((pool[ai], pool[bi]))

        for i, (team_a, team_b) in enumerate(matchups):
            tier = 1 if i < 2 else (2 if i < 4 else 3)
            game = Game(
                week=1001 + i,
                home_team=team_a.team_name,
                away_team=team_b.team_name,
            )
            a_seed = next((idx + 1 for idx, t in enumerate(standings) if t.team_name == team_a.team_name), 0)
            b_seed = next((idx + 1 for idx, t in enumerate(standings) if t.team_name == team_b.team_name), 0)

            bowl = BowlGame(
                name=names[i],
                tier=tier,
                game=game,
                team_1_seed=a_seed,
                team_2_seed=b_seed,
                team_1_record=team_a.record_str,
                team_2_record=team_b.record_str,
            )
            self.bowl_games.append(bowl)


def _pick_ai_archetype(conference: str = "", team_name: str = "") -> str:
    """Pick an archetype for an AI team.

    A pinned school (scripts/generate_rosters.PINNED_ARCHETYPES) always gets
    its level. Otherwise the roll uses its conference tier's mix, or the
    league wide mix for a conference without a tier.
    """
    from scripts.generate_rosters import PINNED_ARCHETYPES, archetype_weights_for
    if team_name in PINNED_ARCHETYPES:
        return PINNED_ARCHETYPES[team_name]
    mix = archetype_weights_for(conference)
    keys = list(mix.keys())
    weights = [mix[k] for k in keys]
    return random.choices(keys, weights=weights)[0]


def load_teams_from_directory(
    directory: str,
    fresh: bool = False,
    team_archetypes: Optional[Dict[str, str]] = None,
) -> Dict[str, Team]:
    """Load all teams from a directory.

    Args:
        directory: Path to team JSON directory.
        fresh: If True, generate brand-new rosters for every team (new season/dynasty).
               If False, load stored rosters from JSON files (saved game).
        team_archetypes: Optional dict of team_name -> program archetype key.
                        Only used when fresh=True. Teams not in the dict get
                        a random archetype from a weighted distribution.
    """
    from scripts.generate_rosters import CONFERENCE_FLOORS

    teams = {}
    team_dir = Path(directory)
    archetypes = team_archetypes or {}

    for team_file in sorted(team_dir.glob("*.json")):
        # We need the team name to look up archetype, but load_team_from_json
        # extracts it internally. Do a quick peek at the JSON for the name.
        import json as _json
        with open(team_file) as f:
            raw = _json.load(f)
        team_name = raw.get("team_info", {}).get("school") or raw.get("team_info", {}).get("school_name", "")
        conference = raw.get("team_info", {}).get("conference", "")
        conf_floor = CONFERENCE_FLOORS.get(conference, 0)
        arch = archetypes.get(team_name)
        if arch is None and fresh:
            arch = _pick_ai_archetype(conference, team_name)
        team = load_team_from_json(str(team_file), fresh=fresh,
                                   program_archetype=arch, conference_floor=conf_floor)
        teams[team.name] = team

    return teams


def load_teams_with_states(
    directory: str,
    fresh: bool = False,
    team_archetypes: Optional[Dict[str, str]] = None,
) -> tuple:
    """
    Load all teams from a directory and also return a state map for weather.

    Args:
        directory: Path to team JSON directory.
        fresh: If True, generate brand-new rosters for every team.
        team_archetypes: Optional dict of team_name -> program archetype key.
                        Teams not in the dict get a random archetype when fresh.

    Returns:
        (teams_dict, team_states_dict) where team_states maps team_name -> state
    """
    import json as _json
    from scripts.generate_rosters import CONFERENCE_FLOORS

    teams = {}
    team_states = {}
    team_dir = Path(directory)
    archetypes = team_archetypes or {}

    for team_file in sorted(team_dir.glob("*.json")):
        with open(team_file) as f:
            raw = _json.load(f)
        state = raw.get("team_info", {}).get("state", "")
        team_name = raw.get("team_info", {}).get("school") or raw.get("team_info", {}).get("school_name", "")
        conference = raw.get("team_info", {}).get("conference", "")
        conf_floor = CONFERENCE_FLOORS.get(conference, 0)
        arch = archetypes.get(team_name)
        if arch is None and fresh:
            arch = _pick_ai_archetype(conference, team_name)
        team = load_team_from_json(str(team_file), fresh=fresh,
                                   program_archetype=arch, conference_floor=conf_floor)
        teams[team.name] = team
        if state:
            team_states[team.name] = state

    return teams, team_states


def load_coaching_staffs_from_directory(directory: str) -> Dict[str, dict]:
    """Load coaching staffs from team JSON files.

    Returns dict of team_name -> { role -> CoachCard }.
    """
    import json as _json
    from engine.coaching import CoachCard
    staffs = {}
    team_dir = Path(directory)
    for team_file in sorted(team_dir.glob("*.json")):
        with open(team_file) as f:
            raw = _json.load(f)
        team_name = raw.get("team_info", {}).get("school") or raw.get("team_info", {}).get("school_name", "")
        cs = raw.get("coaching_staff")
        if cs and team_name:
            staff = {}
            for role, card_data in cs.items():
                if isinstance(card_data, dict) and "coach_id" in card_data:
                    staff[role] = CoachCard.from_dict(card_data)
            if staff:
                staffs[team_name] = staff
    return staffs


# ── V3.5: fatigue carried between games ──
# Part of how tired a player ends a game carries into the next one (lower
# starting energy). High stamina recovers more of it during the week, and
# carried fatigue from earlier games decays. Same idea as the O27 baseball
# game's workload debt (o27/config.py FATIGUE_DEBT_*).
WORKLOAD_CARRY_SHARE = 0.30   # share of end-of-game fatigue that carries
WORKLOAD_KEEP = 0.35          # share of older carried fatigue kept each week
WORKLOAD_MAX = 20.0


def _carry_workload(season_team, game_team):
    from engine.game_engine import scale_rating
    played = {p.name: p for p in game_team.players}
    for p in season_team.players:
        g = played.get(p.name)
        stam = scale_rating(getattr(p, "stamina", 35))
        recover = max(0.4, min(1.2, 1.6 - stam / 100.0))  # 70 -> 0.9, 95 -> 0.65
        spent = (100.0 - g.game_energy) if (g and g.game_field_snaps > 0) else 0.0
        new = spent * WORKLOAD_CARRY_SHARE * recover
        old = getattr(p, "fatigue_carry", 0.0) * WORKLOAD_KEEP * recover
        p.fatigue_carry = round(min(WORKLOAD_MAX, old + new), 1)


def create_season(
    name: str,
    teams: Dict[str, Team],
    style_configs: Optional[Dict[str, Dict[str, str]]] = None,
    conferences: Optional[Dict[str, List[str]]] = None,
    games_per_team: int = 0,
    team_states: Optional[Dict[str, str]] = None,
    pinned_matchups: Optional[List[Tuple[str, str]]] = None,
    rivalries: Optional[Dict[str, Dict[str, Optional[str]]]] = None,
    coaching_staffs: Optional[Dict[str, dict]] = None,
    dynasty_year: Optional[int] = None,
) -> Season:
    """
    Create a season with teams and optional style configurations

    Args:
        name: Season name
        teams: Dictionary of team_name -> Team
        style_configs: Optional dictionary of team_name -> {'offense_style': ..., 'defense_style': ...}
        conferences: Optional dictionary of conference_name -> [team_names]
        games_per_team: Games per team (0 = full round-robin)
        team_states: Optional dict of team_name -> US state abbreviation for geo-aware weather
        pinned_matchups: Optional list of (home, away) tuples for user-selected
                        non-conference games that are locked into the schedule.
        dynasty_year: If set, home/away flips deterministically each year for dynasty mode.

    Returns:
        Season object ready for simulation
    """
    conf_map = conferences or {}
    team_conf_map = {}
    for conf_name, conf_teams in conf_map.items():
        for t in conf_teams:
            team_conf_map[t] = conf_name

    season = Season(
        name=name,
        teams=teams,
        style_configs=style_configs or {},
        conferences=conf_map,
        team_conferences=team_conf_map,
        team_states=team_states or {},
        coaching_staffs=coaching_staffs or {},
    )

    if rivalries:
        season.rivalries = rivalries
    elif conf_map:
        season.rivalries = auto_assign_rivalries(conf_map, team_states or {})
    else:
        season.rivalries = {}

    season.generate_schedule(
        games_per_team=games_per_team,
        pinned_matchups=pinned_matchups,
        dynasty_year=dynasty_year,
    )

    return season


STATE_NEIGHBORS: Dict[str, List[str]] = {
    "AL": ["FL","GA","MS","TN"],
    "AK": [],
    "AZ": ["CA","CO","NM","NV","UT"],
    "AR": ["LA","MO","MS","OK","TN","TX"],
    "CA": ["AZ","NV","OR"],
    "CO": ["AZ","KS","NE","NM","OK","UT","WY"],
    "CT": ["MA","NY","RI"],
    "DE": ["MD","NJ","PA"],
    "FL": ["AL","GA"],
    "GA": ["AL","FL","NC","SC","TN"],
    "HI": [],
    "ID": ["MT","NV","OR","UT","WA","WY"],
    "IL": ["IN","IA","KY","MO","WI"],
    "IN": ["IL","KY","MI","OH"],
    "IA": ["IL","MN","MO","NE","SD","WI"],
    "KS": ["CO","MO","NE","OK"],
    "KY": ["IL","IN","MO","OH","TN","VA","WV"],
    "LA": ["AR","MS","TX"],
    "ME": ["NH"],
    "MD": ["DE","PA","VA","WV","DC"],
    "MA": ["CT","NH","NY","RI","VT"],
    "MI": ["IN","OH","WI"],
    "MN": ["IA","ND","SD","WI"],
    "MS": ["AL","AR","LA","TN"],
    "MO": ["AR","IL","IA","KS","KY","NE","OK","TN"],
    "MT": ["ID","ND","SD","WY"],
    "NE": ["CO","IA","KS","MO","SD","WY"],
    "NV": ["AZ","CA","ID","OR","UT"],
    "NH": ["MA","ME","VT"],
    "NJ": ["DE","NY","PA"],
    "NM": ["AZ","CO","OK","TX","UT"],
    "NY": ["CT","MA","NJ","PA","VT"],
    "NC": ["GA","SC","TN","VA"],
    "ND": ["MN","MT","SD"],
    "OH": ["IN","KY","MI","PA","WV"],
    "OK": ["AR","CO","KS","MO","NM","TX"],
    "OR": ["CA","ID","NV","WA"],
    "PA": ["DE","MD","NJ","NY","OH","WV"],
    "RI": ["CT","MA"],
    "SC": ["GA","NC"],
    "SD": ["IA","MN","MT","ND","NE","WY"],
    "TN": ["AL","AR","GA","KY","MO","MS","NC","VA"],
    "TX": ["AR","LA","NM","OK"],
    "UT": ["AZ","CO","ID","NM","NV","WY"],
    "VT": ["MA","NH","NY"],
    "VA": ["KY","MD","NC","TN","WV","DC"],
    "WA": ["ID","OR"],
    "WV": ["KY","MD","OH","PA","VA"],
    "WI": ["IA","IL","MI","MN"],
    "WY": ["CO","ID","MT","NE","SD","UT"],
    "DC": ["MD","VA"],
    "BC": ["AB","WA"],
    "AB": ["BC","SK"],
    "SK": ["AB","MB"],
    "MB": ["SK","ON"],
    "ON": ["MB","QC","NY"],
    "QC": ["ON","NB","VT","ME","NH","NY"],
    "NB": ["QC","NS","ME"],
    "NS": ["NB"],
}


def _state_distance(s1: str, s2: str) -> int:
    if s1 == s2:
        return 0
    if s2 in STATE_NEIGHBORS.get(s1, []):
        return 1
    visited = {s1}
    frontier = [s1]
    depth = 0
    while frontier and depth < 8:
        depth += 1
        next_frontier = []
        for st in frontier:
            for nb in STATE_NEIGHBORS.get(st, []):
                if nb == s2:
                    return depth
                if nb not in visited:
                    visited.add(nb)
                    next_frontier.append(nb)
        frontier = next_frontier
    return 99


def _load_protected_rivalries() -> Dict[str, Dict[str, List[str]]]:
    """Load protected rivalries from data/rivalries.json.

    These are permanent rivalry games that are always scheduled.
    Each team maps to {"conference": [rivals], "non_conference": [rivals]}.
    """
    import pathlib
    rivalries_path = pathlib.Path(__file__).resolve().parent.parent / "data" / "rivalries.json"
    if not rivalries_path.exists():
        return {}
    import json as _json
    with open(rivalries_path) as f:
        data = _json.load(f)
    result: Dict[str, Dict[str, List[str]]] = {}
    for entry in data.get("protected_rivalries", []):
        team_a = entry["team_a"]
        team_b = entry["team_b"]
        rtype = entry.get("type", "non_conference")
        result.setdefault(team_a, {"conference": [], "non_conference": []})
        result.setdefault(team_b, {"conference": [], "non_conference": []})
        if team_b not in result[team_a][rtype]:
            result[team_a][rtype].append(team_b)
        if team_a not in result[team_b][rtype]:
            result[team_b][rtype].append(team_a)
    return result


def _ensure_rivalry_lists(entry: dict) -> Dict[str, List[str]]:
    """Normalise a rivalry entry so both slots are always lists."""
    for key in ("conference", "non_conference"):
        val = entry.get(key)
        if val is None:
            entry[key] = []
        elif isinstance(val, str):
            entry[key] = [val]
    return entry


def auto_assign_rivalries(
    conferences: Dict[str, List[str]],
    team_states: Dict[str, str],
    human_team: Optional[str] = None,
    existing_rivalries: Optional[Dict[str, Dict[str, List[str]]]] = None,
) -> Dict[str, Dict[str, List[str]]]:
    """Auto-assign conference and non-conference rivals for AI teams.

    Uses state-based geographic proximity. Human team rivalries are preserved
    from existing_rivalries (not overwritten). Protected rivalries from
    data/rivalries.json are always included.

    Returns dict of team_name -> {"conference": [rivals], "non_conference": [rivals]}
    """
    rivalries: Dict[str, Dict[str, List[str]]] = {}

    # Load protected rivalries first (always scheduled)
    protected = _load_protected_rivalries()
    for t, r in protected.items():
        rivalries.setdefault(t, {"conference": [], "non_conference": []})
        for key in ("conference", "non_conference"):
            for rival in r.get(key, []):
                if rival not in rivalries[t][key]:
                    rivalries[t][key].append(rival)

    if existing_rivalries:
        for t, r in existing_rivalries.items():
            rivalries.setdefault(t, {"conference": [], "non_conference": []})
            _ensure_rivalry_lists(rivalries[t])
            r = _ensure_rivalry_lists(dict(r))
            for key in ("conference", "non_conference"):
                for rival in r.get(key, []):
                    if rival not in rivalries[t][key]:
                        rivalries[t][key].append(rival)

    team_conf: Dict[str, str] = {}
    for conf_name, members in conferences.items():
        for t in members:
            team_conf[t] = conf_name

    all_teams = list(team_conf.keys())
    claimed_conf: Dict[str, set] = {}
    claimed_nc: Dict[str, set] = {}
    for conf_name in conferences:
        claimed_conf[conf_name] = set()
    for t in all_teams:
        claimed_nc.setdefault(t, set())

    for t, r in rivalries.items():
        conf = team_conf.get(t, "")
        for cr in r.get("conference", []):
            if conf:
                claimed_conf.setdefault(conf, set()).add(cr)
                claimed_conf.setdefault(conf, set()).add(t)
        for nr in r.get("non_conference", []):
            claimed_nc.setdefault(t, set()).add(nr)
            claimed_nc.setdefault(nr, set()).add(t)

    for team in all_teams:
        if team == human_team:
            continue
        if team in rivalries and rivalries[team].get("conference"):
            continue

        conf = team_conf.get(team, "")
        if not conf:
            continue
        conf_members = [t for t in conferences.get(conf, []) if t != team]
        if not conf_members:
            continue

        team_state = team_states.get(team, "")
        best_rival = None
        best_dist = 999
        for candidate in conf_members:
            if candidate == human_team:
                continue
            if candidate in claimed_conf.get(conf, set()):
                continue
            cand_state = team_states.get(candidate, "")
            if team_state and cand_state:
                dist = _state_distance(team_state, cand_state)
            else:
                dist = 50
            if dist < best_dist:
                best_dist = dist
                best_rival = candidate

        if best_rival:
            rivalries.setdefault(team, {"conference": [], "non_conference": []})
            rivalries[team]["conference"].append(best_rival)
            claimed_conf.setdefault(conf, set()).add(team)
            claimed_conf[conf].add(best_rival)
            rivalries.setdefault(best_rival, {"conference": [], "non_conference": []})
            if team not in rivalries[best_rival]["conference"]:
                rivalries[best_rival]["conference"].append(team)

    for team in all_teams:
        if team == human_team:
            continue
        if team in rivalries and rivalries[team].get("non_conference"):
            continue

        conf = team_conf.get(team, "")
        team_state = team_states.get(team, "")
        non_conf_teams = [t for t in all_teams if team_conf.get(t, "") != conf and t != team]
        if not non_conf_teams:
            continue

        best_rival = None
        best_dist = 999
        for candidate in non_conf_teams:
            if candidate == human_team:
                continue
            if candidate in claimed_nc.get(team, set()):
                continue
            if candidate in rivalries and rivalries[candidate].get("non_conference"):
                continue
            cand_state = team_states.get(candidate, "")
            if team_state and cand_state:
                dist = _state_distance(team_state, cand_state)
            else:
                dist = 50
            if dist < best_dist:
                best_dist = dist
                best_rival = candidate

        if best_rival:
            rivalries.setdefault(team, {"conference": [], "non_conference": []})
            rivalries[team]["non_conference"].append(best_rival)
            claimed_nc.setdefault(team, set()).add(best_rival)
            claimed_nc.setdefault(best_rival, set()).add(team)
            rivalries.setdefault(best_rival, {"conference": [], "non_conference": []})
            if team not in rivalries[best_rival]["non_conference"]:
                rivalries[best_rival]["non_conference"].append(team)

    return rivalries


# ── History Seasons ──────────────────────────────────────────────────
# Back history for a new season or dynasty.  Every game runs on the full
# engine (about three minutes a history year for the 205 team league); only
# records, champions and the final four are kept.

def history_season(
    teams: Dict[str, Team],
    conferences: Dict[str, List[str]],
    games_per_team: int,
    rng: random.Random,
    playoff_size: int = 8,
) -> dict:
    """Play an entire history season on the full engine (records only are kept).

    Returns dict with keys: champion, runner_up, final_four, standings (list of dicts).
    """
    team_names = list(teams.keys())

    records: Dict[str, dict] = {
        name: {"wins": 0, "losses": 0, "pf": 0.0, "pa": 0.0,
               "conf_wins": 0, "conf_losses": 0}
        for name in team_names
    }

    team_conf = {}
    for conf, members in conferences.items():
        for m in members:
            team_conf[m] = conf

    schedule = _history_schedule(team_names, conferences, games_per_team, rng)

    for home, away, is_conf in schedule:
        winner, h_score, a_score = _history_game(home, away, teams, rng)
        records[home]["pf"] += h_score
        records[home]["pa"] += a_score
        records[away]["pf"] += a_score
        records[away]["pa"] += h_score
        if winner == home:
            records[home]["wins"] += 1
            records[away]["losses"] += 1
            if is_conf:
                records[home]["conf_wins"] += 1
                records[away]["conf_losses"] += 1
        else:
            records[away]["wins"] += 1
            records[home]["losses"] += 1
            if is_conf:
                records[away]["conf_wins"] += 1
                records[home]["conf_losses"] += 1

    conf_champs = {}
    for conf, members in conferences.items():
        valid = [m for m in members if m in records]
        if valid:
            valid.sort(key=lambda n: (
                records[n]["conf_wins"],
                records[n]["wins"],
                records[n]["pf"] - records[n]["pa"],
            ), reverse=True)
            conf_champs[conf] = valid[0]

    ranked = sorted(
        team_names,
        key=lambda n: (records[n]["wins"], records[n]["pf"] - records[n]["pa"]),
        reverse=True,
    )

    playoff_pool = set(conf_champs.values())
    for name in ranked:
        if len(playoff_pool) >= playoff_size:
            break
        playoff_pool.add(name)
    playoff_list = sorted(playoff_pool, key=lambda n: ranked.index(n))[:playoff_size]

    champion, runner_up, final_four = _history_bracket(playoff_list, teams, rng)

    return {
        "champion": champion,
        "runner_up": runner_up,
        "final_four": final_four,
        "_records": records,
        "_playoff_teams": set(playoff_list),
        "_conf_champs": set(conf_champs.values()),
    }


def _history_schedule(
    team_names: list,
    conferences: Dict[str, List[str]],
    games_per_team: int,
    rng: random.Random,
) -> List[tuple]:
    """Build a simplified schedule: (home, away, is_conference_game).

    Uses round-robin within conferences (capped) + random non-conf fill.
    A simple round robin plus random fill; no balancing needed for history.
    """
    games = []
    team_game_counts: Dict[str, int] = {n: 0 for n in team_names}
    team_conf = {}
    for conf, members in conferences.items():
        for m in members:
            team_conf[m] = conf

    conf_games_target = min(8, games_per_team)

    for conf, members in conferences.items():
        members = [m for m in members if m in team_game_counts]
        if len(members) < 2:
            continue
        pairs = []
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                pairs.append((members[i], members[j]))
        rng.shuffle(pairs)
        for a, b in pairs:
            if team_game_counts[a] >= conf_games_target:
                continue
            if team_game_counts[b] >= conf_games_target:
                continue
            home, away = (a, b) if rng.random() < 0.5 else (b, a)
            games.append((home, away, True))
            team_game_counts[a] += 1
            team_game_counts[b] += 1

    need_games = [n for n in team_names if team_game_counts[n] < games_per_team]
    rng.shuffle(need_games)
    attempts = 0
    max_attempts = len(team_names) * games_per_team
    while need_games and attempts < max_attempts:
        attempts += 1
        rng.shuffle(need_games)
        paired = set()
        for i in range(0, len(need_games) - 1, 2):
            a, b = need_games[i], need_games[i + 1]
            if a in paired or b in paired:
                continue
            home, away = (a, b) if rng.random() < 0.5 else (b, a)
            games.append((home, away, False))
            team_game_counts[a] += 1
            team_game_counts[b] += 1
            paired.add(a)
            paired.add(b)
        need_games = [n for n in team_names if team_game_counts[n] < games_per_team]

    return games


def _history_game(
    home: str, away: str,
    teams: Dict[str, Team],
    rng: random.Random,
    is_playoff: bool = False,
) -> tuple:
    """Play one history game on the full engine.

    Returns (winner_name, home_score, away_score).
    """
    from engine.weather import weather_for_team
    wx = weather_for_team(teams[home], week=16 if is_playoff else rng.randint(1, 13),
                          total_weeks=18, league="college", rng=rng)
    result = ViperballEngine(teams[home], teams[away], seed=rng.randint(1, 1_000_000),
                             weather=wx,
                             neutral_site=is_playoff, is_playoff=is_playoff).simulate_game()
    h_score = result["final_score"]["home"]["score"]
    a_score = result["final_score"]["away"]["score"]
    if h_score == a_score:
        winner = home if rng.random() < 0.5 else away
    else:
        winner = home if h_score > a_score else away
    return winner, h_score, a_score


def _history_bracket(
    bracket_teams: list,
    teams: Dict[str, Team],
    rng: random.Random,
) -> tuple:
    """Single-elimination bracket simulation.

    Returns (champion, runner_up, final_four) tuple.
    final_four is ordered: [champion, runner_up, semi1_loser, semi2_loser].
    """
    if not bracket_teams:
        return "N/A", "N/A", []
    if len(bracket_teams) == 1:
        return bracket_teams[0], "N/A", [bracket_teams[0]]
    bracket = list(bracket_teams)
    semifinalists = []
    runner_up = "N/A"
    while len(bracket) > 1:
        next_round = []
        losers = []
        # Capture the Final Four: the 4 teams entering the semifinal round
        if len(bracket) == 4:
            semifinalists = list(bracket)
        for i in range(0, len(bracket) - 1, 2):
            winner, _, _ = _history_game(bracket[i], bracket[i + 1], teams, rng, is_playoff=True)
            loser = bracket[i + 1] if winner == bracket[i] else bracket[i]
            next_round.append(winner)
            losers.append(loser)
        if len(bracket) % 2 == 1:
            next_round.append(bracket[-1])
        bracket = next_round
        # The last loser when bracket reaches the final is the runner-up
        if len(bracket) == 1:
            runner_up = losers[-1] if losers else "N/A"
    champion = bracket[0]
    # Build final_four list ordered: champion, runner_up, then the two semi losers
    if semifinalists:
        semi_losers = [t for t in semifinalists if t != champion and t != runner_up]
        final_four = [champion, runner_up] + semi_losers
    else:
        # Bracket had fewer than 4 teams
        final_four = [champion, runner_up]
    return champion, runner_up, final_four


def generate_history(
    teams: Dict[str, Team],
    conferences: Dict[str, List[str]],
    num_years: int,
    games_per_team: int = 12,
    playoff_size: int = 8,
    base_seed: int = 42,
) -> list:
    """Generate num_years of history, every game on the full engine.

    Returns list of dicts: [{year, champion, runner_up, final_four}, ...]
    """
    rng = random.Random(base_seed)
    results = []
    for y in range(num_years):
        year = 2026 - num_years + y
        year_result = history_season(
            teams, conferences, games_per_team, rng, playoff_size,
        )
        year_result["year"] = year
        results.append(year_result)
    return results
