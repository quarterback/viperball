"""
Collegiate Viperball Simulation Engine
Core game simulation logic for CVL games

V2 Architecture: Halo Model, Power Ratios, Composure, Star Designation,
Hero Ball, Fatigue Tiers, R/E/C Archetypes, Prestige-Driven Decision Matrix.
"""

import re
import math
import random
import json
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, field
from enum import Enum
from copy import deepcopy
from engine.offensive_concepts import CORNER_CHASE
from engine import field_width as FW
from engine import punting as PUNT
from engine import cross_code as _XC
from engine import defensive_personnel as _DP
from engine.rating_scale import current_to_legacy as _old
from engine.weather import GameWeather
# _old(rating): a current scale rating as its 60 to 100 equivalent, for
# fixed cutoffs written on the old scale (SCALE-01).


# ═══════════════════════════════════════════════════════════════
# V2 ENGINE CONFIGURATION
# Feature flags for A/B testing during migration.
# Set V2_ENGINE_CONFIG before constructing ViperballEngine to
# control which systems are active.
# ═══════════════════════════════════════════════════════════════

V2_ENGINE_CONFIG = {
    # Contest resolution: "v1_sigmoid" (legacy) or "v2_power_ratio" (spec)
    "contest_model": "v2_power_ratio",
    # Halo model: use team-level prestige halo for non-star plays
    "halo_enabled": True,
    # Fatigue tiers: Elite/Standard/Low based on talent rating
    "fatigue_tiers_enabled": True,
    # R/E/C variance archetypes: Reliable, Explosive, Clutch
    "rec_archetypes_enabled": True,
    # Star override: designated stars get performance floor
    "star_override_enabled": True,
    # Hero Ball: force-feed star players, defensive keying counter
    "hero_ball_enabled": True,
    # Composure: dynamic per-game composure with tilt/surge
    "composure_enabled": True,
    # Prestige decision matrix: prestige-driven play-calling
    "prestige_decisions_enabled": True,
    # Prestige decay: per-game asymmetric adjustments
    "prestige_decay_enabled": True,
    # Narrative generation: YAR, headlines, composure graph
    "narrative_enabled": True,
    # Power ratio exponent: higher = bigger talent gap advantage
    "power_ratio_exponent": 2.2,
    # V2.4: Starting yard line for drives (20 = standard, 15 = tighter field)
    "starting_yard_line": 20,
    # V2.4: Minimum combined suppression multiplier — prevents degenerate 0-yard drives
    # No matter how cold the DC + weather + coaching stack, offense retains at least 65% yardage
    "min_yardage_multiplier": 0.65,
    # V2.4: Play-family adaptation — DC "solves" repetitive play-calling mid-game
    "play_family_adaptation_enabled": True,
    # CCH-02: independent coach-owned tactical decisions for paired tests.
    "coach_tactics_enabled": True,
    # CCH-03: independent defensive-coordinator decisions and ablation.
    "defensive_coach_tactics_enabled": True,
    # CCH-04: team familiarity and installed package decisions.
    "team_installation_enabled": True,
    "offensive_packages_enabled": True,
    "paired_drive_plans_enabled": True,
    # Defenses shade toward the side an offense keeps attacking (field_width.py).
    "side_learning_enabled": True,
    "opening_scripts_enabled": True,
    # Snap kick misses (execution, weather, pressure)
    # Snap kicks are three pointers: about one in three on average.
    "snap_kick_point_blank": 0.36,
    # Kick skill of a typical starting kicker; the kick curves are set for her.
    "kick_reference_skill": 80,
    # Gaelic H posts (wider uprights, lower crossbar) change kick accuracy.
    "gaelic_posts": True,
    "snap_kick_drop_near": 0.006,
    "snap_kick_drop_far": 0.0128,
    # Coaches' snap kick bars, as a share of the bars they used when a snap
    # kick went in about 85% of the time.
    "snap_kick_bar_scale": 0.40,
    "snap_kick_base_pressure": 0.03,
    "snap_kick_pressured_live": 0.30,
    # Rule study: a missed snap kick on any down turns the ball over, as it
    # does on 6th down today. Off by default; the current rule keeps the
    # ball on downs 1 through 5.
    "missed_snap_kick_turnover": False,
    # When the turnover rule is on, coaches price the miss in: 4th and 5th
    # down snap kicks need a surer kick.
    "missed_snap_kick_turnover_coaches_adapt": True,
    "midgame_calls_enabled": True,
    # CCH-05: installed defensive package calls, independently ablatable.
    "defensive_packages_enabled": True,
    # DEL-01: counterfactual neutral-field restarts for paired calibration.
    "delta_restarts_enabled": True,
    # DEF-08: explicit control for matched attribution study.
    "rush_credit_model": "weighted",
    # Independently switch the two missing defensive layers off for paired benchmarks.
    "defensive_reads_enabled": True,
    "defense_scheme_effects_enabled": True,
    # Measure scheme tables against the league's average scheme instead of
    # against 1.0 (see _defense_scheme_means).
    "defense_scheme_centered": True,
    # V2.4: Time-of-possession model — play clock varies by offensive style
    "top_model_enabled": True,
    # V2.5: Base yards multiplier — primary lever for total yardage per game.
    # 5.5 (original) → high-scoring, ~900 combined yards.
    # 4.2 → tighter but sustainable drives. Escalation system adds late-game ramp.
    # 2.3 (V2.9) → forces more 4th-6th down situations; teams must grind.
    "base_yards_multiplier": 2.3,
    # V3.3: Field compression. As the offense nears the goal line the defense
    # has less ground to cover, so gains shrink. Yards on a play are scaled
    # from 1.0 at field_compression_start down to (1 - field_compression) at
    # the goal line. 0.0 turns it off. This is what makes drives stall inside
    # kicking range and brings snap kicks into the game.
    "field_compression": 0.55,
    "field_compression_start": 50,
    # V3.3: Old goal line rule gave a touchdown on 20-55% of plays that
    # ended at the 1 to 5 yard line without crossing. False = the ball has
    # to cross the goal line.
    "goal_line_bonus_td": False,
    # V3.3: Kick skill rescale. The kick range formulas were written when
    # kickers were rated 60-100. The March 2026 talent rebalance dropped
    # ratings by about 30 points (a median team's best kicker is now ~51),
    # which shrank the median snap kick range to 23 yards and left the
    # weakest teams unable to make any kick. This maps the current rating
    # scale back onto the scale the formulas expect:
    #   effective = 60 + (rating - 15) * 0.5   (25 -> 65, 51 -> 78, 85 -> 95)
    "kick_skill_rescale": True,
    # V3.3: Rating rescale for the rest of the engine, same map as the kick
    # one: scale_rating(raw) = 60 + (raw - 15) * 0.5. Each group of formulas
    # can be switched separately (see docs/rating_scale_inventory_2026-11-22.md).
    "rating_scale_slope": 0.45,
    "rescale_contest": True,       # A: carrier vs tackler, kick pass, late-down clamp
    "rescale_speed": True,         # C: pursuit, reads, returns, carrier bonus
    "rescale_breakaway": True,     # C: breakaway chance from team speed
    # Team speed (60-100 scale) at which the breakaway chance gets no bonus
    # or penalty. Higher = fewer breakaways. The main dial for long touchdowns.
    "breakaway_speed_baseline": 92,
    "rescale_turnovers": True,     # D: lateral interceptions and fumbles
    "rescale_yac": True,           # E: yards after catch, kick pass distance, returns
    # V3.3: How far from a first down a team must be before it takes a snap
    # kick in range. Lower = coaches shoot sooner = more snap kicks.
    "kick_4th_down_min_ytg": 4,
    "kick_5th_down_min_ytg": 1,
    # V3.5: Game day variance, after the O27 baseball game (o27/config.py
    # LOCKED_FORM_*, o27v2 HOME_ADVANTAGE_SKILL = 0).
    # Home field: the flat ratings boost for every home player is off. A home
    # edge now has to come from things that happen: the away team's travel
    # (starting energy), the referee crew's lean, and fatigue.
    "home_field_boost": False,
    # Team form: one roll per team per game (its day) times one roll per half
    # (hot or cold spell). The mean of the game roll leans with the team's
    # best player, so teams with a star run hot more often. The result
    # multiplies every contest rating for that team, so a good day lifts the
    # run game, the kick game and the defense together instead of averaging
    # out over 90 plays. 0 sigma = off.
    "form_game_sigma": 0.05,
    "form_half_sigma": 0.03,
    "form_star_weight": 0.003,   # per rating point of best player vs league typical
    "form_star_pivot": 88.0,     # typical best player, on the engine's 60-100 scale
    "form_min": 0.85,
    "form_max": 1.18,
    # Work rate: every player on the field spends energy every snap, as in
    # Australian rules, Gaelic football and rugby, scaled by stamina
    # (60-100 scale: 70 -> 0.9x, 95 -> 0.65x, 45 -> 1.15x). Players on the
    # bench recover a little each snap. Change of possession refunds less.
    "work_rate_enabled": True,
    "work_rate_per_snap": 1.0,
    "bench_recovery_per_snap": 0.5,
    "drive_change_recovery_off": 0.5,   # was 5
    "drive_change_recovery_def": 0.0,   # was 3
    # Energy a team gets back from a timeout or other stoppage (was 10-15,
    # eight timeouts a game refilled players completely). Halftime stays 30.
    "stoppage_recovery": 4.0,
    "fatigue_curve_linear": True,
    "fatigue_curve_slope": 0.004,
    # V3.6: Shift rotation. Viperball has unlimited substitution at any dead
    # ball, so coaches rotate by position group, the way hockey changes
    # lines and basketball subs individuals: a player comes off when her
    # energy drops to her group's "out" mark and goes back on once rested to
    # its "back" mark. Out marks move with each player's work rate (a high
    # work rate player is left on longer) and with the game (coaches ride
    # starters in a close fourth quarter). Thresholds differ player to player,
    # so a group never leaves all at once. A tired player only comes off if a
    # fresh backup would play nearly as well as she does right now; "rest" is
    # how much worse the coach accepts to save her for later. "load" scales
    # how hard the group works per snap.
    "shift_rotation_enabled": True,
    "rotation_profiles": {
        "Zeroback":        {"side": "offense", "slots": 1, "out": 46, "back": 72, "rest": 0.02,  "max_swaps": 1, "load": 0.8},
        "Viper":           {"side": "offense", "slots": 1, "out": 58, "back": 80, "rest": 0.05,  "max_swaps": 1, "load": 1.0},
        "Halfback":        {"side": "offense", "slots": 1, "out": 66, "back": 86, "rest": 0.07, "max_swaps": 1, "load": 1.1},
        "Wingback":        {"side": "offense", "slots": 1, "out": 66, "back": 86, "rest": 0.07, "max_swaps": 1, "load": 1.1},
        "Slotback":        {"side": "offense", "slots": 1, "out": 66, "back": 86, "rest": 0.07, "max_swaps": 1, "load": 1.1},
        "Offensive Line":  {"side": "offense", "slots": 5, "out": 66, "back": 86, "rest": 0.07, "max_swaps": 2, "load": 1.3},
        "Defensive Line":  {"side": "defense", "slots": 5, "out": 76, "back": 90, "rest": 0.1, "max_swaps": 2, "load": 1.7},
        "Keeper":          {"side": "defense", "slots": 2, "out": 52, "back": 76, "rest": 0.03,  "max_swaps": 1, "load": 0.85},
        # Two-way: the best tacklers among Vipers and flankers also play
        # defensive back (README, Two-Way Play).
        "two_way":         {"side": "defense", "slots": 4, "out": 64, "back": 84, "rest": 0.07, "max_swaps": 2, "load": 1.0},
    },
    # Lacrosse style midfield lines: the Viper and four flankers play as
    # one two-way line. Lines change together, any time, including during
    # live play. A team changing as the ball turns over live can be caught.
    "midfield_lines_enabled": True,
    # Each line has its own shift length: the top line stays on longer.
    "midfield_line": {"out": [74, 80, 86], "back": 90, "rest": 0.10, "load": 1.6, "lines": 3},
    "specialist_live_change_rate": 0.5,  # coach sends the specialist on during a live turnover
    "defensive_specialist_edge": 0.08,   # tackle score edge needed to sub in
    "defensive_specialist_on": 80, "defensive_specialist_off": 55,
    "live_change_tired_margin": 3,       # in a live turnover, change only if this far past the mark
    "live_change_caught_rate": 0.35,
    "fast_break_boost": 1.06,
    "rotation_close_game_ride": 10,   # out mark drops this much: Q4, within 9
    "rotation_work_rate_weight": 0.5, # out mark drops per work rate point above 75
    # Work rate: how much tiredness costs a player. On the 60-100 scale,
    # 95 feels it at 0.5x, 75 at 1x, 60 at 1.4x. Stamina sets how fast
    # energy drains and recovers; work rate sets how much it hurts.
    "work_rate_effect_enabled": True,
    # Travel: starting energy the away team loses, by distance.
    "travel_fatigue": {"same_state": 0, "same_region": 2, "same_zone": 4,
                       "next_zone": 6, "cross_country": 9},
    # V3.4: Seconds between plays for the slowest (tempo 0) and fastest
    # (tempo 1) offenses. Football cadence was 38 and 18. Lower = more plays,
    # more possessions, more scoring.
    "play_clock_slow": 28,
    "play_clock_fast": 13,
    # V3.4: Field goals. A placed ball off a tee carries farther than a drop
    # kick: the place kick's comfortable range is this many yards beyond the
    # snap kick's, and attempts are possible out to place_kick_max_distance
    # (README: about 71 yards).
    "kick_4th_down_fg_min_ytg": 10,
    "kick_5th_down_fg_min_ytg": 4,
    "kick_fg_min_success": 0.60,
    "place_kick_range_bonus": 15,
    "place_kick_max_distance": 71,
    # V2.8: Play clock limit (seconds).  If a team's computed play clock
    # exceeds this, the coach risks a delay-of-game penalty (5 yards,
    # replay the down).  Higher clock_management coaches snap in time.
    "play_clock_limit": 40,
    # Penalty level.  1.0 gave about 14 accepted flags and 135 yards per team
    # per game, more than twice the NCAA's 6 (Action Network, 2020 to 2024).
    "penalty_rate_scale": 1.0,
    # Share of the rush contest's pressure that ends in a sack (see the kick
    # pass rush check).  Pressure itself is unchanged.
    "sack_rate_scale": 0.55,
    "penalty_bad_weather_scale": 1.2,
    "penalty_heat_scale": 1.1,
}


class VarianceArchetype(Enum):
    """R/E/C variance model — orthogonal to position archetypes.

    Every player has BOTH a position archetype (what they do: kicking_zb,
    speed_flanker, etc.) AND a variance archetype (how consistently they
    do it: Reliable, Explosive, or Clutch).
    """
    RELIABLE = "reliable"      # Clamp roll to rating ± 10
    EXPLOSIVE = "explosive"    # Full 0-100 roll range, no floor
    CLUTCH = "clutch"          # Standard variance + 15% boost in pressure


class FatigueTier(Enum):
    """Talent-based fatigue classification."""
    ELITE = "elite"        # 0.8x drain, 0.5 stat loss per fatigue point
    STANDARD = "standard"  # 1.0x drain, 1.0 stat loss per fatigue point
    LOW = "low"            # 1.5x drain, 1.5 stat loss per fatigue point


# ═══════════════════════════════════════════════════════════════
# HALO MODEL — Prestige-to-Engine Derivation Table
# Maps prestige (0-99) to team halo offense/defense ratings.
# The halo is the baseline for 90% of plays; individual player
# ratings only matter for Star-designated players at CCPs.
# ═══════════════════════════════════════════════════════════════

PRESTIGE_TO_HALO = {
    # prestige_floor: (halo_offense, halo_defense)
    # Higher prestige = higher baseline halo
    90: (88, 86),   # Elite programs
    80: (83, 81),   # Strong programs
    70: (78, 76),   # Above average
    60: (73, 72),   # Mid-tier
    50: (68, 67),   # Below average
    40: (63, 62),   # Weak
    30: (58, 57),   # Rebuilding
    20: (53, 52),   # Bottom tier
    10: (48, 47),   # Doormat
    0:  (43, 42),   # Absolute bottom
}


def scale_rating(raw, group: str = "") -> float:
    """Convert a current-scale rating (about 15-96) to the 60-100 scale the
    engine formulas were written for. Pass a group name to make it depend on
    that group's V2_ENGINE_CONFIG switch."""
    if group and not V2_ENGINE_CONFIG.get(group, False):
        return raw
    # A median player (35) maps to 70. The slope sets how much a rating gap
    # counts: 0.5 is the full conversion; lower values pull teams closer
    # together and are the main dial for blowouts.
    slope = V2_ENGINE_CONFIG.get("rating_scale_slope", 0.5)
    return max(40.0, min(100.0, 70.0 + (raw - 35.0) * slope))


def derive_halo(prestige: int) -> Tuple[float, float]:
    """Derive team halo (offense, defense) from prestige rating.

    Uses linear interpolation between prestige tier breakpoints.
    Returns (halo_offense, halo_defense) as floats in 0-100 range.
    """
    prestige = max(0, min(99, prestige))

    # Find the two closest breakpoints
    tiers = sorted(PRESTIGE_TO_HALO.keys())
    lower_tier = 0
    upper_tier = tiers[-1]
    for t in tiers:
        if t <= prestige:
            lower_tier = t
        if t > prestige:
            upper_tier = t
            break
    else:
        upper_tier = lower_tier

    if lower_tier == upper_tier:
        return PRESTIGE_TO_HALO[lower_tier]

    lo_off, lo_def = PRESTIGE_TO_HALO[lower_tier]
    hi_off, hi_def = PRESTIGE_TO_HALO[upper_tier]
    frac = (prestige - lower_tier) / max(1, upper_tier - lower_tier)
    return (
        lo_off + (hi_off - lo_off) * frac,
        lo_def + (hi_def - lo_def) * frac,
    )


# ═══════════════════════════════════════════════════════════════
# COMPOSURE SYSTEM — Dynamic per-game composure
# ═══════════════════════════════════════════════════════════════

COMPOSURE_EVENTS = {
    "turnover_committed": -8,
    "turnover_forced": +5,
    "touchdown_scored": +6,
    "touchdown_allowed": -4,
    "failed_conversion": -10,
    "successful_conversion_late": +8,
    "sack": -3,
    "big_play_allowed": -5,     # 20+ yard play allowed
    "big_play_scored": +4,      # 20+ yard play scored
    "penalty_committed": -2,
    "blocked_kick": -6,
}

COMPOSURE_PREGAME = {
    "rivalry": 0.15,        # +15% variance (both teams)
    "playoff": 0.08,        # Reduced variance — playoffs reward consistency
    "trap_game_favorite": -0.15,   # Favorite starts lower composure
    "trap_game_underdog": +0.15,   # Underdog gets composure boost
}

COMPOSURE_TILT_THRESHOLD = 70      # Below this: team is tilted
COMPOSURE_TILT_EXIT = 75           # Must recover above this to exit tilt (hysteresis)
COMPOSURE_BASE = 100               # Starting composure (range 60-140)
COMPOSURE_MIN = 60
COMPOSURE_MAX = 140



class PlayType(Enum):
    RUN = "run"
    LATERAL_CHAIN = "lateral_chain"
    KICK_PASS = "kick_pass"
    TRICK_PLAY = "trick_play"
    PUNT = "punt"
    DROP_KICK = "drop_kick"
    PLACE_KICK = "place_kick"
    KNEEL = "kneel"


def _coach_name(card):
    return f"{getattr(card, 'first_name', '')} {getattr(card, 'last_name', '')}".strip()


class PlayFamily(Enum):
    DIVE_OPTION = "dive_option"
    SPEED_OPTION = "speed_option"
    SWEEP_OPTION = "sweep_option"
    LATERAL_SPREAD = "lateral_spread"
    KICK_PASS = "kick_pass"
    TRICK_PLAY = "trick_play"
    TERRITORY_KICK = "territory_kick"  # deprecated — resolves to PUNT
    POWER = "power"
    COUNTER = "counter"
    DRAW = "draw"
    VIPER_JET = "viper_jet"
    SNAP_KICK = "snap_kick"
    FIELD_GOAL = "field_goal"
    PUNT = "punt"
    KNEEL = "kneel"


class KickPassSubFamily(Enum):
    QUICK_KICK = "quick_kick"
    TERRITORY = "territory"
    BOMB = "bomb"
    KICK_LATERAL = "kick_lateral"


class FormationShell(Enum):
    TIGHT = "tight"
    SPLIT = "split"
    SPREAD = "spread"
    HEAVY = "heavy"


# Plays that end with the officials spotting the ball, and the yardage
# counters a bad spot changes.
SPOT_PLAY_TYPES = {"run", "lateral_chain", "kick_pass", "trick_play"}
SPOT_YARD_COUNTERS = ("game_yards", "game_rushing_yards", "game_lateral_yards",
                      "game_kick_pass_yards")

# Kicks the receiving team caught and ran back.
KICK_RETURNED_RESULTS = {"punt", "punt_return_td", "missed_dk_returned", "missed_dk_return_td"}
KICK_RETURN_TD_RESULTS = {"punt_return_td", "missed_dk_return_td"}
# Blocking fouls a receiving team commits during its own return.
RETURN_TEAM_FOULS = {"Illegal Block in Back", "Clipping", "Targeting"}
# game_* counters that track fatigue, role or participation rather than
# production.  A play wiped out by a penalty was still physically run,
# so these stay.
PLAY_STATE_COUNTERS = {
    "game_energy", "game_energy_start", "game_recv_rank",
    "game_offensive_snaps", "game_defensive_snaps", "game_field_snaps",
    "game_shifts", "game_coverage_snaps",
}

LIVE_TURNOVER_RESULTS = {
    "fumble", "muffed_punt", "blocked_kick", "blocked_punt", "chaos_recovery",
    "missed_dk_returned", "kick_pass_intercepted", "lateral_intercepted",
}


COVER_FOR = {"Defensive Line", "Keeper"}
COVER_RATING = 0.9   # a player covering another group plays at 90% of her rating
MIDFIELD_GROUPS = {"Viper", "Halfback", "Wingback", "Slotback", "two_way"}


class PlayResult(Enum):
    GAIN = "gain"
    FIRST_DOWN = "first_down"
    TOUCHDOWN = "touchdown"
    FUMBLE = "fumble"
    TURNOVER_ON_DOWNS = "turnover_on_downs"
    SUCCESSFUL_KICK = "successful_kick"
    MISSED_KICK = "missed_kick"
    SAFETY = "safety"
    PINDOWN = "pindown"
    PUNT_RETURN_TD = "punt_return_td"
    CHAOS_RECOVERY = "chaos_recovery"
    BLOCKED_PUNT = "blocked_punt"
    MUFFED_PUNT = "muffed_punt"
    BLOCKED_KICK = "blocked_kick"
    SNAP_KICK_RECOVERY = "snap_kick_recovery"
    MISSED_SNAP_KICK_RETAINED = "missed_snap_kick_retained"
    MISSED_DK_RETURNED = "missed_dk_returned"
    MISSED_DK_RETURN_TD = "missed_dk_return_td"
    KICK_PASS_COMPLETE = "kick_pass_complete"
    KICK_PASS_INCOMPLETE = "kick_pass_incomplete"
    KICK_PASS_INTERCEPTED = "kick_pass_intercepted"
    INT_RETURN_TD = "int_return_td"
    LATERAL_INTERCEPTED = "lateral_intercepted"


PLAY_FAMILY_TO_TYPE = {
    PlayFamily.DIVE_OPTION: PlayType.RUN,
    PlayFamily.SPEED_OPTION: PlayType.RUN,
    PlayFamily.SWEEP_OPTION: PlayType.RUN,
    PlayFamily.POWER: PlayType.RUN,
    PlayFamily.COUNTER: PlayType.RUN,
    PlayFamily.DRAW: PlayType.RUN,
    PlayFamily.VIPER_JET: PlayType.RUN,
    PlayFamily.LATERAL_SPREAD: PlayType.LATERAL_CHAIN,
    PlayFamily.KICK_PASS: PlayType.KICK_PASS,
    PlayFamily.TRICK_PLAY: PlayType.TRICK_PLAY,
    PlayFamily.TERRITORY_KICK: PlayType.PUNT,  # deprecated
    PlayFamily.SNAP_KICK: PlayType.DROP_KICK,
    PlayFamily.FIELD_GOAL: PlayType.PLACE_KICK,
    PlayFamily.PUNT: PlayType.PUNT,
    PlayFamily.KNEEL: PlayType.KNEEL,
}

# Map PlayFamily → DC gameplan play type category for suppression lookups.
# Kicking families (punt, field_goal, snap_kick) are not suppressed by DC gameplan.
PLAY_FAMILY_TO_DC_TYPE = {
    PlayFamily.DIVE_OPTION:    "run",
    PlayFamily.SPEED_OPTION:   "run",
    PlayFamily.SWEEP_OPTION:   "run",
    PlayFamily.POWER:          "run",
    PlayFamily.COUNTER:        "run",
    PlayFamily.DRAW:           "run",
    PlayFamily.VIPER_JET:      "run",
    PlayFamily.LATERAL_SPREAD: "lateral",
    PlayFamily.KICK_PASS:      "kick_pass",
    PlayFamily.TRICK_PLAY:     "trick",
}

DEFAULT_KICK_PASS_WEIGHTS = {
    "quick_kick": 0.35, "territory": 0.35, "bomb": 0.15, "kick_lateral": 0.15,
}

# ── Formation Shell Modifiers ──
# Each shell adjusts run yardage, kick pass completion, lateral yards, and sack rate.
# Values are at 50% strength (calibration starting point — scale up after batch validation).
FORMATION_MODIFIERS = {
    "tight": {
        # Run bonuses — extra blockers at the point of attack
        "dive_option_yards":      +0.4,
        "power_yards":            +0.5,
        "counter_yards":          +0.25,
        # Edge runs suffer — no one deployed wide
        "sweep_option_yards":     -0.25,
        "speed_option_yards":     -0.4,
        "viper_jet_yards":         0.0,
        # Kick pass — play-action helps short, kills deep
        "quick_kick_completion":  +0.015,
        "territory_completion":   -0.02,
        "bomb_completion":        -0.04,
        # Lateral chains — bunched alignment
        "lateral_yards":          -0.2,
        # Protection — extra blockers
        "sack_modifier":          -0.015,
        # DC read — moderate tell
        "dc_read_penalty":         0.0,
    },
    "split": {
        # Baseline formation — all modifiers neutral
        "dive_option_yards":       0.0,
        "power_yards":             0.0,
        "counter_yards":           0.0,
        "sweep_option_yards":      0.0,
        "speed_option_yards":      0.0,
        "viper_jet_yards":         0.0,
        "quick_kick_completion":   0.0,
        "territory_completion":    0.0,
        "bomb_completion":         0.0,
        "lateral_yards":           0.0,
        "sack_modifier":           0.0,
        # Hardest to read — DC penalty
        "dc_read_penalty":        -0.015,
    },
    "spread": {
        # Inside runs suffer — no lead blocker
        "dive_option_yards":      -0.5,
        "power_yards":            -0.4,
        "counter_yards":           0.0,
        # Edge runs thrive — defensive spacing
        "sweep_option_yards":     +0.4,
        "speed_option_yards":     +0.5,
        "viper_jet_yards":        +0.25,
        # Kick pass — 4 targets in space
        "quick_kick_completion":  +0.01,
        "territory_completion":   +0.025,
        "bomb_completion":        +0.03,
        # Lateral chains — horizontal spacing
        "lateral_yards":          +0.3,
        # ZB exposed — SB is split out
        "sack_modifier":          +0.025,
        # Easier to read (clearly pass/outside)
        "dc_read_penalty":        +0.01,
    },
    "heavy": {
        # Maximum run blocking
        "dive_option_yards":      +0.6,
        "power_yards":            +0.75,
        "counter_yards":          +0.5,
        # Perimeter dead
        "sweep_option_yards":     -0.5,
        "speed_option_yards":     -0.6,
        "viper_jet_yards":        -0.25,
        # Kick pass terrible — everyone bunched
        "quick_kick_completion":  -0.01,
        "territory_completion":   -0.03,
        "bomb_completion":        -0.05,
        # Laterals impossible
        "lateral_yards":          -0.4,
        # Maximum protection
        "sack_modifier":          -0.025,
        # Easiest to read — obviously a run
        "dc_read_penalty":        +0.02,
    },
}

DEFAULT_FORMATION_WEIGHTS = {
    "tight": 0.20, "split": 0.35, "spread": 0.25, "heavy": 0.20,
}

RUN_PLAY_CONFIG = {
    PlayFamily.DIVE_OPTION: {
        'base_yards': (2.0, 3.5),
        'variance': 1.2,
        'fumble_rate': 0.018,
        'primary_positions': ['HB', 'SB', 'ZB'],
        'carrier_weights': [0.45, 0.35, 0.20],
        'archetype_bonus': {'power_flanker': 1.3, 'reliable_flanker': 1.2},
        'action': 'dive',
    },
    PlayFamily.POWER: {
        'base_yards': (2.0, 3.5),
        'variance': 1.2,
        'fumble_rate': 0.020,
        'primary_positions': ['HB', 'SB'],
        'carrier_weights': [0.60, 0.40],
        'archetype_bonus': {'power_flanker': 1.4},
        'action': 'power',
    },
    PlayFamily.SWEEP_OPTION: {
        'base_yards': (2.0, 4.0),
        'variance': 1.4,
        'fumble_rate': 0.024,
        'primary_positions': ['WB', 'HB', 'SB'],
        'carrier_weights': [0.40, 0.35, 0.25],
        'archetype_bonus': {'speed_flanker': 1.4, 'elusive_flanker': 1.3},
        'action': 'sweep',
    },
    PlayFamily.SPEED_OPTION: {
        'base_yards': (2.0, 4.0),
        'variance': 1.4,
        'fumble_rate': 0.024,
        'primary_positions': ['ZB', 'WB', 'SB'],
        'carrier_weights': [0.35, 0.35, 0.30],
        'archetype_bonus': {'running_zb': 1.3, 'dual_threat_zb': 1.2},
        'action': 'pitch',
    },
    PlayFamily.COUNTER: {
        'base_yards': (2.0, 4.0),
        'variance': 1.4,
        'fumble_rate': 0.022,
        'primary_positions': ['WB', 'HB', 'VP'],
        'carrier_weights': [0.35, 0.35, 0.30],
        'archetype_bonus': {'elusive_flanker': 1.3, 'hybrid_viper': 1.2},
        'action': 'counter',
    },
    PlayFamily.DRAW: {
        'base_yards': (2.0, 3.5),
        'variance': 1.2,
        'fumble_rate': 0.020,
        'primary_positions': ['HB', 'ZB'],
        'carrier_weights': [0.55, 0.45],
        'archetype_bonus': {'running_zb': 1.2},
        'action': 'draw',
    },
    PlayFamily.VIPER_JET: {
        'base_yards': (2.5, 4.5),
        'variance': 1.5,
        'fumble_rate': 0.030,
        'primary_positions': ['VP'],
        'carrier_weights': [1.0],
        'archetype_bonus': {'receiving_viper': 1.3, 'hybrid_viper': 1.4},
        'action': 'jet',
    },
}

DEFENSE_ALIGNMENT_MAP = {
    "Swarm Defense": "spread",
    "Blitz Pack": "aggressive",
    "Shadow Defense": "balanced",
    "Fortress": "stacked",
    "Predator Defense": "aggressive",
    "Drift Defense": "spread",
    "Chaos Defense": "aggressive",
    "Lockdown": "spread",
    "Keeper Hunt": "aggressive",
    "Rotation Defense": "balanced",
    # Legacy mappings (backward compatibility)
    "Base Defense": "balanced",
    "Pressure Defense": "aggressive",
    "Contain Defense": "spread",
    "Run-Stop Defense": "stacked",
    "Coverage Defense": "spread",
}

PLAY_DIRECTION = {
    "dive_option": "center",
    "power": "strong",
    "sweep_option": "edge",
    "speed_option": "edge",
    "counter": "weak",
    "draw": "center",
    "viper_jet": "edge",
    "trick_play": "weak",
}

ALIGNMENT_VS_PLAY = {
    ('spread', 'dive_option'): 0.20,
    ('spread', 'power'): 0.15,
    ('spread', 'sweep_option'): -0.08,
    ('spread', 'speed_option'): -0.05,
    ('spread', 'counter'): 0.05,
    ('spread', 'draw'): 0.08,
    ('spread', 'viper_jet'): -0.03,
    ('spread', 'lateral_spread'): -0.12,
    ('stacked', 'dive_option'): -0.18,
    ('stacked', 'power'): -0.12,
    ('stacked', 'sweep_option'): 0.18,
    ('stacked', 'speed_option'): 0.12,
    ('stacked', 'counter'): 0.10,
    ('stacked', 'draw'): 0.05,
    ('stacked', 'viper_jet'): 0.15,
    ('stacked', 'lateral_spread'): 0.20,
    ('aggressive', 'dive_option'): 0.05,
    ('aggressive', 'power'): 0.05,
    ('aggressive', 'sweep_option'): 0.10,
    ('aggressive', 'speed_option'): 0.10,
    ('aggressive', 'counter'): 0.25,
    ('aggressive', 'draw'): 0.30,
    ('aggressive', 'viper_jet'): 0.10,
    ('aggressive', 'lateral_spread'): 0.05,
    ('balanced', 'dive_option'): 0.0,
    ('balanced', 'power'): 0.0,
    ('balanced', 'sweep_option'): 0.0,
    ('balanced', 'speed_option'): 0.0,
    ('balanced', 'counter'): 0.0,
    ('balanced', 'draw'): 0.0,
    ('balanced', 'viper_jet'): 0.0,
    ('balanced', 'lateral_spread'): 0.0,
    ('spread', 'trick_play'): 0.10,
    ('stacked', 'trick_play'): 0.20,
    ('aggressive', 'trick_play'): 0.15,
    ('balanced', 'trick_play'): 0.08,
}

EXPLOSIVE_CHANCE = {
    'dive_option': 0.14,
    'power': 0.16,
    'sweep_option': 0.24,
    'speed_option': 0.22,
    'counter': 0.26,
    'draw': 0.18,
    'viper_jet': 0.30,
    'lateral_spread': 0.26,
    'trick_play': 0.32,
    'kick_pass': 0.22,
}

VIPER_ALIGNMENT_BONUS = {
    ('left', 'right'): 0.18,
    ('right', 'left'): 0.18,
    ('left', 'center'): 0.05,
    ('right', 'center'): 0.05,
    ('center', 'left'): 0.12,
    ('center', 'right'): 0.12,
    ('left', 'left'): -0.05,
    ('right', 'right'): -0.05,
    ('center', 'center'): -0.03,
}

POSITION_TAGS = {
    "Zeroback": "ZB",
    "Viper": "VP",
    "Seagull": "SG",
    "Halfback": "HB",
    "Wingback": "WB",
    "Slotback": "SB",
    "Keeper": "KP",
    "Offensive Line": "OL",
    "Defensive Line": "DL",
}

WEATHER_CONDITIONS = {
    "clear": {
        "label": "Clear",
        "description": "",
        "fumble_modifier": 0.0,
        "kick_accuracy_modifier": 0.0,
        "stamina_drain_modifier": 0.0,
        "muff_modifier": 0.0,
        "lateral_fumble_modifier": 0.0,
        "punt_distance_modifier": 0.0,
        "speed_modifier": 0.0,
    },
    "rain": {
        "label": "Rain",
        "description": "",
        "fumble_modifier": 0.025,
        "kick_accuracy_modifier": -0.08,
        "stamina_drain_modifier": 0.10,
        "muff_modifier": 0.03,
        "lateral_fumble_modifier": 0.015,
        "punt_distance_modifier": -0.05,
        "speed_modifier": -0.03,
    },
    "snow": {
        "label": "Snow",
        "description": "",
        "fumble_modifier": 0.020,
        "kick_accuracy_modifier": -0.12,
        "stamina_drain_modifier": 0.15,
        "muff_modifier": 0.025,
        "lateral_fumble_modifier": 0.020,
        "punt_distance_modifier": -0.10,
        "speed_modifier": -0.05,
    },
    "sleet": {
        "label": "Sleet",
        "description": "",
        "fumble_modifier": 0.035,
        "kick_accuracy_modifier": -0.15,
        "stamina_drain_modifier": 0.20,
        "muff_modifier": 0.04,
        "lateral_fumble_modifier": 0.025,
        "punt_distance_modifier": -0.12,
        "speed_modifier": -0.06,
    },
    "heat": {
        "label": "Hot",
        "description": "",
        "fumble_modifier": 0.010,
        "kick_accuracy_modifier": -0.02,
        "stamina_drain_modifier": 0.30,
        "muff_modifier": 0.015,
        "lateral_fumble_modifier": 0.010,
        "punt_distance_modifier": 0.0,
        "speed_modifier": -0.02,
    },
    "wind": {
        "label": "Windy",
        "description": "",
        "fumble_modifier": 0.005,
        "kick_accuracy_modifier": -0.10,
        "stamina_drain_modifier": 0.05,
        "muff_modifier": 0.02,
        "lateral_fumble_modifier": 0.005,
        "punt_distance_modifier": 0.08,
        "speed_modifier": -0.01,
    },
}

POSITION_ARCHETYPES = {
    "zeroback": {
        "kicking_zb": {
            "label": "Kicking ZB",
            "description": "Snapkick threat from anywhere past midfield",
            "kick_accuracy_bonus": 0.12,
            "run_yards_modifier": 0.90,
            "lateral_throw_bonus": 0.05,
            "snapkick_trigger_boost": 0.25,
            "td_rate_modifier": 0.85,
            "touches_target": (12, 16),
        },
        "running_zb": {
            "label": "Running ZB",
            "description": "Elusive runner, TD machine, forces box-stacking",
            "kick_accuracy_bonus": -0.05,
            "run_yards_modifier": 1.20,
            "lateral_throw_bonus": -0.05,
            "snapkick_trigger_boost": -0.15,
            "td_rate_modifier": 1.25,
            "touches_target": (18, 25),
        },
        "distributor_zb": {
            "label": "Distributor ZB",
            "description": "Gets playmakers the ball in space via lateral chains",
            "kick_accuracy_bonus": 0.0,
            "run_yards_modifier": 0.85,
            "lateral_throw_bonus": 0.15,
            "snapkick_trigger_boost": -0.10,
            "td_rate_modifier": 0.80,
            "touches_target": (8, 12),
        },
        "dual_threat_zb": {
            "label": "Dual-Threat ZB",
            "description": "Balanced run/kick — no clear defensive answer",
            "kick_accuracy_bonus": 0.06,
            "run_yards_modifier": 1.05,
            "lateral_throw_bonus": 0.05,
            "snapkick_trigger_boost": 0.10,
            "td_rate_modifier": 1.05,
            "touches_target": (14, 18),
        },
    },
    "viper": {
        "receiving_viper": {
            "label": "Receiving Viper",
            "description": "Chain target in space — mismatches against slower defenders",
            "yards_per_touch_modifier": 1.20,
            "chain_target_bonus": 0.20,
            "run_yards_modifier": 0.90,
            "td_rate_modifier": 1.15,
            "decoy_rate": 0.20,
        },
        "power_viper": {
            "label": "Power Viper",
            "description": "Short-yardage conversions, lead blocking battering ram",
            "yards_per_touch_modifier": 0.85,
            "chain_target_bonus": -0.10,
            "run_yards_modifier": 1.15,
            "td_rate_modifier": 1.10,
            "decoy_rate": 0.12,
            "short_yardage_bonus": 0.25,
        },
        "decoy_viper": {
            "label": "Decoy Viper",
            "description": "Draws coverage, creates space for others",
            "yards_per_touch_modifier": 1.30,
            "chain_target_bonus": -0.15,
            "run_yards_modifier": 0.85,
            "td_rate_modifier": 0.80,
            "decoy_rate": 0.55,
            "team_yards_bonus": 0.08,
        },
        "hybrid_viper": {
            "label": "Hybrid Viper",
            "description": "B+ at everything, defensive nightmare",
            "yards_per_touch_modifier": 1.05,
            "chain_target_bonus": 0.05,
            "run_yards_modifier": 1.05,
            "td_rate_modifier": 1.05,
            "decoy_rate": 0.30,
        },
    },
    "flanker": {
        "speed_flanker": {
            "label": "Speed Flanker",
            "description": "Breakaway threat on perimeter plays",
            "yards_per_touch_modifier": 1.25,
            "breakaway_bonus": 0.10,
            "fumble_modifier": 1.10,
            "td_rate_modifier": 1.15,
            "touches_target": (5, 8),
        },
        "power_flanker": {
            "label": "Power Flanker",
            "description": "Yards after contact, inside runs and chain extensions",
            "yards_per_touch_modifier": 0.90,
            "breakaway_bonus": 0.0,
            "fumble_modifier": 0.80,
            "td_rate_modifier": 1.0,
            "touches_target": (6, 10),
            "yac_bonus": 0.15,
        },
        "elusive_flanker": {
            "label": "Elusive Flanker",
            "description": "Missed tackle generator in open field",
            "yards_per_touch_modifier": 1.30,
            "breakaway_bonus": 0.08,
            "fumble_modifier": 1.15,
            "td_rate_modifier": 1.20,
            "touches_target": (5, 8),
        },
        "reliable_flanker": {
            "label": "Reliable Flanker",
            "description": "Low fumble rate, high-volume clock control",
            "yards_per_touch_modifier": 0.90,
            "breakaway_bonus": 0.0,
            "fumble_modifier": 0.60,
            "td_rate_modifier": 0.85,
            "touches_target": (8, 12),
        },
        "diving_wing": {
            "label": "Diving Wing",
            "description": "Kick-block specialist — dives at the kicker's release point like a cover corner",
            "yards_per_touch_modifier": 0.80,
            "breakaway_bonus": 0.0,
            "fumble_modifier": 0.90,
            "td_rate_modifier": 0.75,
            "touches_target": (3, 6),
            "dk_block_bonus_base": 0.004,
        },
    },
    "keeper": {
        "return_keeper": {
            "label": "Return Keeper",
            "description": "Speed, open-field running — missed FGs become scoring chances",
            "return_yards_modifier": 1.30,
            "deflection_bonus": 0.0,
            "tackle_bonus": 0.0,
            "muff_rate": 0.15,
        },
        "sure_hands_keeper": {
            "label": "Sure-Hands Keeper",
            "description": "No mistakes, secures possession reliably",
            "return_yards_modifier": 0.85,
            "deflection_bonus": 0.05,
            "tackle_bonus": 0.0,
            "muff_rate": 0.03,
        },
        "tackle_keeper": {
            "label": "Tackle Keeper",
            "description": "Closing speed, last-ditch stops on breakaways",
            "return_yards_modifier": 1.0,
            "deflection_bonus": 0.08,
            "tackle_bonus": 0.15,
            "muff_rate": 0.12,
        },
    },
}


def assign_archetype(player) -> str:
    pos = player.position
    # Cutoffs below are old scale numbers (SCALE-01).
    spd = _old(player.speed)
    kick = _old(player.kicking)
    lat = _old(player.lateral_skill)
    stam = _old(player.stamina)
    tck = _old(player.tackling)

    if "Zeroback" in pos:
        if kick >= 80 and kick >= spd:
            return "kicking_zb"
        elif spd >= 90 and spd > kick + 5:
            return "running_zb"
        elif lat >= 85 and lat >= spd and lat >= kick:
            return "distributor_zb"
        else:
            return "dual_threat_zb"
    elif "Viper" in pos:
        if lat >= 90 and spd >= 90:
            return "receiving_viper"
        elif tck >= 80 and stam >= 85:
            return "power_viper"
        elif spd >= 93 and lat < 85:
            return "decoy_viper"
        else:
            return "hybrid_viper"
    elif any(p in pos for p in ["Halfback", "Wingback", "Slotback"]):
        if spd >= 93:
            return "speed_flanker"
        elif tck >= 80 and stam >= 88:
            return "power_flanker"
        elif lat >= 88 and spd >= 85:
            return "elusive_flanker"
        elif tck >= 72 and spd >= 80 and kick >= 45:
            return "diving_wing"
        else:
            return "reliable_flanker"
    elif "Keeper" in pos:
        if spd >= 90 and spd > tck:
            return "return_keeper"
        elif lat >= 85 and stam >= 85:
            return "sure_hands_keeper"
        else:
            return "tackle_keeper"
    return "none"


def assign_variance_archetype(player) -> str:
    """Assign R/E/C variance archetype based on player attributes.

    This is ORTHOGONAL to position archetypes.  A speed_flanker can be
    Reliable (consistent gains), Explosive (boom/bust), or Clutch
    (elevates in pressure).

    Heuristic:
    - High awareness + high stamina → Reliable (consistency)
    - High speed + low awareness → Explosive (raw athleticism, volatile)
    - High power + high awareness → Clutch (rises under pressure)
    """
    # Old scale equivalents: the (100 - awareness) term assumes 60 to 100 (SCALE-01).
    awareness = _old(getattr(player, 'awareness', 35))
    stamina = _old(player.stamina)
    speed = _old(player.speed)
    power = _old(getattr(player, 'power', 35))

    # Score each archetype
    reliable_score = awareness * 0.5 + stamina * 0.3 + power * 0.2
    explosive_score = speed * 0.5 + _old(getattr(player, 'agility', 35)) * 0.3 + (100 - awareness) * 0.2
    clutch_score = power * 0.3 + awareness * 0.4 + stamina * 0.3

    # Highest score wins
    scores = {
        "reliable": reliable_score,
        "explosive": explosive_score,
        "clutch": clutch_score,
    }
    return max(scores, key=scores.get)


def designate_stars(players: List, max_stars: int = 3) -> List[str]:
    """Pregame star designation — pick up to max_stars best players.

    Stars get performance floor (max(roll, rating - 10)) and are
    eligible for Hero Ball force-feeding.  Explosive players keep
    full variance even when starred.

    Returns list of player names designated as stars.
    """
    # Sort by overall descending, take top max_stars
    eligible = sorted(players, key=lambda p: p.overall, reverse=True)
    stars = []
    for p in eligible[:max_stars]:
        if _old(p.overall) >= 75:  # Minimum threshold to be a star (old scale)
            p.star_designated = True
            stars.append(p.name)
    return stars


STARTER_FIRST_LOOK = {
    "ground_control":   {"run_starter_pct": 0.82, "recv_starter_pct": 0.64, "starter_ceiling": 38, "rotation_ceiling": 7},
    "ball_control":   {"run_starter_pct": 0.76, "recv_starter_pct": 0.62, "starter_ceiling": 35, "rotation_ceiling": 7},
    "balanced":       {"run_starter_pct": 0.70, "recv_starter_pct": 0.60, "starter_ceiling": 30, "rotation_ceiling": 8},
    "slick_n_slide":  {"run_starter_pct": 0.70, "recv_starter_pct": 0.64, "starter_ceiling": 30, "rotation_ceiling": 8},
    "ghost":          {"run_starter_pct": 0.60, "recv_starter_pct": 0.56, "starter_ceiling": 28, "rotation_ceiling": 9},
    "lateral_spread": {"run_starter_pct": 0.56, "recv_starter_pct": 0.54, "starter_ceiling": 26, "rotation_ceiling": 9},
    "chain_gang":     {"run_starter_pct": 0.52, "recv_starter_pct": 0.52, "starter_ceiling": 24, "rotation_ceiling": 10},
    "boot_raid":      {"run_starter_pct": 0.66, "recv_starter_pct": 0.68, "starter_ceiling": 28, "rotation_ceiling": 8},
    "stampede":       {"run_starter_pct": 0.74, "recv_starter_pct": 0.60, "starter_ceiling": 34, "rotation_ceiling": 8},
}


ZB_STYLE_MAP = {
    "kicking_zb": "kick_dominant",
    "running_zb": "run_dominant",
    "distributor_zb": "distributor",
    "dual_threat_zb": "dual_threat",
}


def _rush_score(p, forced=None) -> float:
    """How strongly a coach wants this player carrying the ball. The best
    at each position starts (see assign_game_roles)."""
    forced = forced or {}
    spd = p.speed
    pwr = getattr(p, 'power', 75)
    agi = getattr(p, 'agility', 75)
    stam = p.stamina
    aware = getattr(p, 'awareness', 75)
    base = spd * 1.2 + pwr * 1.0 + agi * 1.1 + stam * 0.7 + aware * 0.5
    arch_mult = 1.0
    if p.archetype in ("running_zb", "power_flanker"):
        arch_mult = 1.10
    elif p.archetype in ("speed_flanker", "elusive_flanker"):
        arch_mult = 1.08
    elif p.archetype in ("dual_threat_zb", "reliable_flanker", "hybrid_viper"):
        arch_mult = 1.04
    score = base * arch_mult
    # Depth-chart override: massive boost so designated starter wins selection
    if forced.get(p.position) == p.name:
        score *= 10.0
    return score


def _tackle_score(p) -> float:
    return p.tackling * 1.3 + p.speed * 0.9 + p.awareness * 0.8


def build_midfield_lines(players, depth_key, n_lines: int = 3):
    """Midfield lines of five: a Viper, a Halfback, a Wingback, a Slotback
    and the best remaining flanker, best players on line one."""
    pools = {}
    for pos in ("Viper", "Halfback", "Wingback", "Slotback"):
        pools[pos] = sorted((p for p in players if p.position == pos),
                            key=lambda p: depth_key(p, pos), reverse=True)
    lines = []
    for _ in range(n_lines):
        line = []
        for pos in ("Viper", "Halfback", "Wingback", "Slotback"):
            if pools[pos]:
                line.append(pools[pos].pop(0))
        while len(line) < 5:
            left = [p for pos in ("Halfback", "Wingback", "Slotback", "Viper") for p in pools[pos]]
            if not left:
                break
            b = max(left, key=lambda p: p.overall)
            pools[b.position].remove(b)
            line.append(b)
        if line:
            lines.append(line)
    return lines


def preview_midfield_lines(team, unavailable=()) -> dict:
    """The lines a team would start its next game with, for roster pages.
    Returns {player name: {"line": 1-3, "def_specialist": bool}}."""
    unavailable = set(unavailable or ())
    forced = getattr(team, "forced_starters", {}) or {}
    avail = [p for p in team.players if p.name not in unavailable]
    starters = set()
    for pos in ("Viper", "Halfback", "Wingback", "Slotback"):
        group = [p for p in avail if p.position == pos]
        if group:
            starters.add(max(group, key=lambda p: _rush_score(p, forced)).name)
    n = V2_ENGINE_CONFIG.get("midfield_line", {}).get("lines", 3)
    lines = build_midfield_lines(
        avail, lambda p, pos: (1000 if p.name in starters else 0) + p.overall, n)
    spec = None
    if len(lines) > 1:
        d = sorted(lines[0], key=_tackle_score, reverse=True)[:4]
        bench = [p for l in lines[1:] for p in l]
        if d and bench:
            b = max(bench, key=_tackle_score)
            edge = V2_ENGINE_CONFIG.get("defensive_specialist_edge", 0.08)
            if _tackle_score(b) >= _tackle_score(d[-1]) * (1.0 + edge):
                spec = b.name
    return {p.name: {"line": i + 1, "def_specialist": p.name == spec}
            for i, l in enumerate(lines) for p in l}


def assign_game_roles(team, offense_style: str = "balanced") -> dict:
    """Assign starter/rotation roles for offense, defense, and special teams.

    Starter-based system applied to ALL three phases:

    OFFENSE:
    1. ZB Style: Classifies each Zeroback as kick_dominant, run_dominant,
       dual_threat, or distributor based on archetype.
    2. Rush Starters: Top player at each position group (HB1, WB1, SB1,
       VP1, and run-capable ZBs) become STARTER for rushing.
    3. Receiving Starters: Top receivers by hands/speed become STARTER
       for kick pass targets.

    DEFENSE:
    4. Defensive Starters: Top 2 Keepers and top 3 DL by tackle_score
       become STARTER. Starters get first-look at tackles/sacks.

    SPECIAL TEAMS:
    5. Return Specialist: Best returner by return_score becomes STARTER.
       Gets strong first-look on kick/punt returns (~80% of touches).
    6. Coverage Specialist: Best coverage tackler becomes ST STARTER.

    Returns dict mapping player names to roles for logging.
    """
    injured = set()
    for p in team.players:
        if getattr(p, 'injured_in_game', False):
            injured.add(p.name)

    # Depth-chart overrides: position → player_name of designated starter
    forced = getattr(team, 'forced_starters', {})

    # ── OFFENSE ──────────────────────────────────────────────────────
    skill = [p for p in team.players
             if p.position in ("Zeroback", "Halfback", "Wingback", "Slotback", "Viper")
             and p.name not in injured]

    if len(skill) < 2:
        for p in skill:
            p.game_role = "STARTER"
            p.game_role_recv = "STARTER"
        return {p.name: "STARTER" for p in skill}

    zbs = [p for p in skill if p.position == "Zeroback"]
    flankers_vipers = [p for p in skill if p.position != "Zeroback"]

    for zb in zbs:
        zb.game_zb_style = ZB_STYLE_MAP.get(zb.archetype, "dual_threat")

    def rush_score(p):
        return _rush_score(p, forced)

    def recv_score(p):
        hands = getattr(p, 'hands', 75)
        spd = p.speed
        lat = p.lateral_skill
        base = hands * 1.3 + spd * 1.0 + lat * 0.8
        arch_mult = 1.0
        if p.archetype in ("receiving_viper", "hybrid_viper"):
            arch_mult = 1.12
        elif p.archetype in ("speed_flanker", "elusive_flanker"):
            arch_mult = 1.08
        elif p.archetype in ("reliable_flanker",):
            arch_mult = 1.04
        score = base * arch_mult
        if forced.get(p.position) == p.name:
            score *= 10.0
        return score

    for p in skill:
        p.game_role = "ROTATION"
        p.game_role_recv = "ROTATION"

    pos_groups = {}
    for p in flankers_vipers:
        pos_groups.setdefault(p.position, []).append(p)
    for pos, players in pos_groups.items():
        best = max(players, key=rush_score)
        best.game_role = "STARTER"

    for zb in zbs:
        if zb.game_zb_style in ("run_dominant",):
            zb.game_role = "STARTER"
        elif zb.game_zb_style == "dual_threat":
            best_zb = max(zbs, key=rush_score)
            if zb == best_zb:
                zb.game_role = "STARTER"

    # ── Lead Back Designation ──────────────────────────────────────
    # Three-role backfield hierarchy:
    #   LEAD        — workhorse, gets bulk of carries
    #   COMPLEMENT  — 1-2 punch partner (if close in rush_score to LEAD)
    #   CHANGE_OF_PACE — speed specialist for designed sprint plays
    #                    (speed_option, sweep_option, viper_jet)
    #
    # LEAD/COMPLEMENT ranked by rush_score (power/agility weighted).
    # CHANGE_OF_PACE ranked by pure speed among remaining skill players
    # who aren't already LEAD/COMPLEMENT. Can be a rotation player —
    # that's the whole point (depth guys earn carries on speed plays).
    # Kick-dominant ZBs are excluded from all rushing ranks.
    rush_capable = [p for p in skill
                    if getattr(p, 'game_zb_style', '') != "kick_dominant"]
    rush_starters = [p for p in rush_capable if p.game_role == "STARTER"]
    for p in skill:
        p.game_rush_rank = ""

    if rush_starters:
        rush_starters_ranked = sorted(rush_starters, key=rush_score, reverse=True)
        rush_starters_ranked[0].game_rush_rank = "LEAD"
        if len(rush_starters_ranked) >= 2:
            top_score = rush_score(rush_starters_ranked[0])
            second_score = rush_score(rush_starters_ranked[1])
            if top_score > 0 and second_score / top_score >= 0.88:
                rush_starters_ranked[1].game_rush_rank = "COMPLEMENT"

    # Change-of-pace: fastest rush-capable player NOT already LEAD/COMPLEMENT.
    # Must have speed >= 82 to qualify (needs to be genuinely fast).
    cop_candidates = [p for p in rush_capable
                      if p.game_rush_rank == "" and _old(p.speed) >= 82]
    if cop_candidates:
        fastest = max(cop_candidates, key=lambda p: p.speed + getattr(p, 'agility', 75) * 0.3)
        fastest.game_rush_rank = "CHANGE_OF_PACE"

    receivers_ranked = sorted(skill, key=recv_score, reverse=True)
    starter_recv_count = min(5, max(2, len(skill) // 3))
    for rank_idx, p in enumerate(receivers_ranked[:starter_recv_count]):
        p.game_role_recv = "STARTER"
        p.game_recv_rank = rank_idx + 1
    for p in receivers_ranked[starter_recv_count:]:
        p.game_recv_rank = 0

    # ── DEFENSE ──────────────────────────────────────────────────────
    def tackle_score(p):
        tck = p.tackling
        spd = p.speed
        aware = getattr(p, 'awareness', 75)
        pwr = getattr(p, 'power', 75)
        base = tck * 1.3 + spd * 0.9 + aware * 0.8 + pwr * 0.5
        if p.position == "Keeper" and p.archetype == "tackle_keeper":
            base *= 1.15
        return base

    defenders = [p for p in team.players
                 if p.position in ("Keeper", "Defensive Line")
                 and p.name not in injured]

    for p in defenders:
        p.game_def_role = "ROTATION"

    keepers = sorted([p for p in defenders if p.position == "Keeper"],
                     key=tackle_score, reverse=True)
    dl = sorted([p for p in defenders if p.position == "Defensive Line"],
                key=tackle_score, reverse=True)

    for p in keepers[:2]:
        p.game_def_role = "STARTER"
    for p in dl[:3]:
        p.game_def_role = "STARTER"

    # ── SPECIAL TEAMS ────────────────────────────────────────────────
    # Philosophy: ST is where backups and depth players earn field time.
    # Offensive starters should NOT be returning kicks — that's for your
    # 3rd-string wingback or backup viper with elite speed. Defensive
    # rotation players get coverage duty. return_keeper archetype is
    # the exception — that's literally their job.

    def return_score(p):
        spd = p.speed
        agi = getattr(p, 'agility', 75)
        hands = getattr(p, 'hands', 75)
        base = spd * 1.4 + agi * 1.0 + hands * 0.6
        if p.position == "Keeper" and p.archetype == "return_keeper":
            base *= 1.50
        elif p.archetype in ("speed_flanker", "elusive_flanker"):
            base *= 1.12
        if p.game_role == "STARTER":
            base *= 0.40
        elif p.game_role_recv == "STARTER" and p.game_role != "STARTER":
            base *= 0.65
        return base

    def coverage_score(p):
        tck = p.tackling
        spd = p.speed
        aware = getattr(p, 'awareness', 75)
        base = tck * 1.2 + spd * 1.0 + aware * 0.8
        if p.position == "Keeper" and p.archetype == "tackle_keeper":
            base *= 1.20
        if getattr(p, 'game_def_role', 'ROTATION') == "ROTATION":
            base *= 1.25
        return base

    st_eligible = [p for p in team.players
                   if p.position in ("Halfback", "Wingback", "Slotback", "Viper", "Keeper")
                   and p.name not in injured]

    for p in st_eligible:
        p.game_st_role = "ROTATION"

    if st_eligible:
        returners_ranked = sorted(st_eligible, key=return_score, reverse=True)
        st_starter_count = min(3, max(1, len(returners_ranked) // 3))
        for p in returners_ranked[:st_starter_count]:
            p.game_st_role = "STARTER"

    coverage_eligible = [p for p in team.players
                         if p.position in ("Keeper", "Defensive Line")
                         and p.name not in injured]
    if coverage_eligible:
        coverage_ranked = sorted(coverage_eligible, key=coverage_score, reverse=True)
        cov_count = min(2, len(coverage_ranked))
        for p in coverage_ranked[:cov_count]:
            p.game_st_role = "STARTER"

    # ── Build role map ───────────────────────────────────────────────
    role_map = {}
    for p in skill:
        zb_tag = f" [{p.game_zb_style}]" if p.game_zb_style else ""
        rank_tag = f" {p.game_rush_rank}" if p.game_rush_rank else ""
        role_map[p.name] = f"{p.game_role}/{p.game_role_recv}{zb_tag}{rank_tag}"
    for p in defenders:
        def_tag = f"DEF:{p.game_def_role}"
        if p.name in role_map:
            role_map[p.name] += f" {def_tag}"
        else:
            role_map[p.name] = def_tag
    for p in st_eligible + coverage_eligible:
        if p.game_st_role == "STARTER" and p.name not in [n for n, r in role_map.items() if "ST:STARTER" in r]:
            st_tag = "ST:STARTER"
            if p.name in role_map:
                role_map[p.name] += f" {st_tag}"
            else:
                role_map[p.name] = st_tag

    return role_map


def get_archetype_info(archetype: str) -> dict:
    for category, archetypes in POSITION_ARCHETYPES.items():
        if archetype in archetypes:
            return archetypes[archetype]
    return {}


def _plays_as(player) -> str:
    """The position a player plays on this snap: a Seagull in the Viper
    jersey plays as the Viper and otherwise as a Seagull (SG)."""
    return getattr(player, "playing_as", None) or player.position


def player_tag(player) -> str:
    pos = _plays_as(player)
    tag = POSITION_TAGS.get(pos, pos[:2].upper())
    return f"{tag}{player.number}"


def player_label(player) -> str:
    tag = player_tag(player)
    return f"{tag} {player.name}"


@dataclass
class GameState:
    quarter: int = 1
    time_remaining: int = 600  # 10-minute quarters (40-min game)
    home_score: float = 0.0
    away_score: float = 0.0
    possession: str = "home"
    field_position: int = 20
    # Yards across the field from the offense's left sideline (field_width.py).
    ball_x: float = 80 / 3
    down: int = 1
    yards_to_go: int = 20
    play_number: int = 0
    home_stamina: float = 100.0
    away_stamina: float = 100.0
    home_delta_yards: int = 0
    away_delta_yards: int = 0
    home_delta_drives: int = 0
    away_delta_drives: int = 0
    home_delta_scores: int = 0
    away_delta_scores: int = 0
    # Timeout tracking: 4 per half per team (6-down system = longer drives,
    # so teams need more timeouts than 4-down football)
    home_timeouts: int = 4
    away_timeouts: int = 4
    # 3-minute warning: auto-stop once per half when clock crosses 180s
    three_min_warning_triggered: bool = False
    # 4th Down Movement: when True, team has elected kick mode (snap kick specialist)
    kick_mode: bool = False

    # Defensive Bonus Possession (pesäpallo-inspired):
    # When a team throws an interception (kick pass or lateral), the
    # intercepting team gets their drive, then the original team gets
    # the ball back as a bonus possession — unless the intercepting
    # team's drive also ends in an interception (cancels the bonus)
    # or the half ends.
    bonus_possession_team: str = ""  # team that will receive bonus possession ("home"/"away"/"")

    # --- V2: Composure System ---
    home_composure: float = 100.0    # Dynamic: 60-140 range
    away_composure: float = 100.0
    home_is_tilted: bool = False     # Tilt state with hysteresis
    away_is_tilted: bool = False

    # --- V2: Hero Ball tracking ---
    home_hero_ball_target: str = ""       # Player name of hero ball target
    away_hero_ball_target: str = ""
    home_consecutive_star_touches: int = 0
    away_consecutive_star_touches: int = 0

    # --- V2: Star designations (set pregame, max 3 per team) ---
    home_stars: List[str] = field(default_factory=list)
    away_stars: List[str] = field(default_factory=list)

    # --- Coach challenge system (3 per game total) ---
    home_challenges: int = 3
    away_challenges: int = 3

    # --- V2: Composure timeline for post-game narrative ---
    home_composure_timeline: List[float] = field(default_factory=list)
    away_composure_timeline: List[float] = field(default_factory=list)


@dataclass
class Player:
    # --- Core identity ---
    number: int
    name: str
    position: str

    # --- Core gameplay stats (0-100) ---
    speed: int
    stamina: int
    kicking: int
    lateral_skill: int
    tackling: int

    # --- Extended gameplay attributes (0-100, default 75) ---
    agility: int = 75        # quickness / change of direction
    power: int = 75          # strength in contact situations
    awareness: int = 75      # football IQ, reading plays
    hands: int = 75          # catching, lateral security
    kick_power: int = 75     # kick distance potential
    kick_accuracy: int = 75  # kick precision

    # --- Bio (populated by generator) ---
    player_id: str = ""
    nationality: str = "American"
    hometown_city: str = ""
    hometown_state: str = ""
    hometown_country: str = "USA"
    high_school: str = ""
    height: str = "5-10"
    weight: int = 170
    year: str = "Sophomore"

    # --- Dynasty attributes ---
    potential: int = 3        # 1–5 stars
    development: str = "normal"  # normal / quick / slow / late_bloomer
    redshirt: bool = False       # if True, player doesn't advance class year this season
    redshirt_used: bool = False  # if True, player has already used their one-time redshirt
    season_games_played: int = 0 # games played this season (for redshirt eligibility)

    # --- V2: Variance archetype (R/E/C) — orthogonal to position archetype ---
    variance_archetype: str = "reliable"  # "reliable" | "explosive" | "clutch"

    # --- V2: Star designation (pregame, max 3 per team) ---
    star_designated: bool = False

    # --- Fatigue / game state ---
    current_stamina: float = 100.0
    archetype: str = "none"
    injured_in_game: bool = False     # set True if injured during this game
    is_dtd: bool = False              # day-to-day: playing through minor injury

    # --- Role-based usage (assigned pregame, reset each game) ---
    game_role: str = "ROTATION"       # "STARTER" | "ROTATION" (offense rushing)
    game_role_recv: str = "ROTATION"  # receiving role (can differ from rushing role)
    game_rush_rank: str = ""          # "LEAD" | "COMPLEMENT" | "" — feature back designation
    game_recv_rank: int = 0           # ordinal receiver preference (1=primary, 2=secondary, 0=unranked)
    game_zb_style: str = ""           # "kick_dominant" | "run_dominant" | "dual_threat" | "distributor" (ZBs only)
    game_def_role: str = "ROTATION"   # "STARTER" | "ROTATION" (defense)
    game_st_role: str = "ROTATION"    # "STARTER" | "ROTATION" (special teams)

    # ─── Team Chemistry — Phase 1: stable attributes (25-95) ───
    # Slow movers; drift over a season. These are the attributes that
    # _drive_ team chemistry math (composition phase). Variable layer
    # (drama_current/head_current/fit_current) lands in Phase 3.
    voice: int = 50           # willingness/ability to set the team standard publicly
    glue: int = 50            # ability to absorb friction, keep teammates connected
    pull: int = 50            # how much a player's words/behavior carry weight
    reach: int = 60           # receptiveness to coaching; mediates HC influence
    drama_baseline: int = 35  # stable component of drama (defaults low)
    fit: int = 50             # match between current usage and ideal usage

    # Innate ranges — visible in v1, eventual scouting fog later
    voice_range: Tuple[int, int] = (25, 95)
    glue_range: Tuple[int, int] = (25, 95)
    pull_range: Tuple[int, int] = (25, 95)
    reach_range: Tuple[int, int] = (25, 95)
    drama_baseline_range: Tuple[int, int] = (25, 95)
    fit_range: Tuple[int, int] = (25, 95)

    # Permanent flags — earned, sticky, hard or impossible to lose.
    # Awarded by season-end checks (Phase 2). Default False on every
    # generated player; only veteran imports may seed them.
    franchise: bool = False   # earned via tenure + major awards; halves drama, amplifies pull
    big_stage: bool = False   # earned via major award on stacked roster; suppresses voice saturation
    baggage: bool = False     # earned via repeated incidents/short tenure; floors drama

    # ─── Team Chemistry — Phase 3: variable per-game values ───
    # Stable baselines hold; current values move per game with situation.
    # `drama_current` is what the chemistry math actually consumes after
    # `compute_pregame_variables` runs. drama_baseline is the season-stable
    # number shown on the player card.
    drama_current: int = 0   # 0 = unset; pregame call populates from baseline
    head_current: int = 50   # game-day mental state (multiplier on output)
    fit_current: int = 50    # match between actual usage and ideal usage

    # ─── Team Chemistry — Phase 2: drift accumulator + career flags ───
    # Per-game drift signals appended during games; consolidated season-end.
    # Each entry: {"attr": "voice|glue|pull|reach|drama_baseline", "delta": float, "weight": float}
    chemistry_drift_log: List[Dict] = field(default_factory=list)
    # Sticky path-event tags accumulated over a career (used for flag awards).
    chemistry_career_events: List[str] = field(default_factory=list)
    # Tenure tracking — used by franchise eligibility check.
    seasons_with_team: int = 0
    seasons_in_career: int = 0
    teams_played_for: List[str] = field(default_factory=list)
    # Major awards earned this career — list of dicts with at minimum
    # {"type": str, "year": int, "team": str, "stacked_roster": bool}
    chemistry_major_awards: List[Dict] = field(default_factory=list)
    # Number of recent low-drama seasons under a players_coach (baggage recovery).
    low_drama_seasons_for_baggage_recovery: int = 0
    # Cumulative incident count (baggage trigger).
    locker_room_incidents: int = 0
    # ─── Phase 5: rolling drift indicators ───
    # Per-attribute trailing 10-game drift sum (rolling window). Surfaced as
    # rising / stable / declining on the player card.
    chemistry_recent_drift: Dict[str, float] = field(default_factory=dict)

    # --- Per-game stat counters (reset each game) ---
    game_touches: int = 0
    game_rush_carries: int = 0
    game_yards: int = 0
    game_rushing_yards: int = 0
    game_lateral_yards: int = 0
    game_tds: int = 0
    game_rushing_tds: int = 0
    game_fumbles: int = 0
    game_laterals_thrown: int = 0
    game_kick_attempts: int = 0
    game_kick_makes: int = 0
    game_pk_attempts: int = 0
    game_pk_makes: int = 0
    game_dk_attempts: int = 0
    game_dk_makes: int = 0
    game_kick_deflections: int = 0
    game_keeper_bells: int = 0
    game_coverage_snaps: int = 0
    game_fake_td_allowed: int = 0
    game_keeper_tackles: int = 0
    game_keeper_return_yards: int = 0
    # ERA tracking — points/completions allowed while in coverage
    game_points_allowed_in_coverage: float = 0.0
    game_completions_allowed_in_coverage: int = 0
    # Snap counts
    game_offensive_snaps: int = 0
    game_defensive_snaps: int = 0
    game_lateral_receptions: int = 0
    game_lateral_assists: int = 0
    game_lateral_tds: int = 0
    game_kick_passes_thrown: int = 0
    game_kick_passes_completed: int = 0
    game_kick_pass_yards: int = 0
    game_kick_pass_tds: int = 0
    game_kick_pass_receptions: int = 0
    game_kick_pass_interceptions: int = 0
    # Per-sub-family kick pass stats
    game_quick_kicks_thrown: int = 0
    game_quick_kicks_completed: int = 0
    game_territory_kicks_thrown: int = 0
    game_territory_kicks_completed: int = 0
    game_bombs_thrown: int = 0
    game_bombs_completed: int = 0
    game_kick_laterals_thrown: int = 0
    game_kick_laterals_completed: int = 0
    game_lateral_interceptions: int = 0
    game_int_return_tds: int = 0
    game_kick_returns: int = 0
    game_kick_return_yards: int = 0
    game_kick_return_tds: int = 0
    game_punt_returns: int = 0
    game_punt_return_yards: int = 0
    game_punt_return_tds: int = 0
    game_muffs: int = 0
    game_st_tackles: int = 0
    game_tackles: int = 0
    game_tfl: int = 0
    game_sacks: int = 0
    game_hurries: int = 0
    game_blocks: int = 0
    game_pancakes: int = 0
    game_kick_pass_ints: int = 0
    # WPA (Win Probability Added) attribution — formerly VPA
    game_wpa: float = 0.0             # total WPA attributed to this player
    game_vpa: float = 0.0             # legacy alias (kept for compat)
    game_plays_involved: int = 0      # number of plays this player was involved in
    # Per-player in-game fatigue: starts at 100, drains with usage
    game_energy: float = 100.0
    # Fatigue carried in from earlier games (energy points), set by Season.
    fatigue_carry: float = 0.0
    game_energy_start: float = 100.0
    game_field_snaps: int = 0
    game_shifts: int = 0
    # Work rate rating (current rating scale). 0 = not set; derived below.
    work_rate: int = 0
    # Rhythm tracking: plays since last touch (for ball hunger/cold penalty)
    plays_since_last_touch: int = 0
    # Hot streak: consecutive successful contests (positive yards or completions)
    consecutive_successes: int = 0

    @property
    def overall(self) -> int:
        """Weighted overall rating based on all core and extended attributes."""
        return int((
            self.speed * 1.2 + self.stamina * 1.0 + self.kicking * 0.8 +
            self.lateral_skill * 1.1 + self.tackling * 0.9 +
            self.agility * 1.0 + self.power * 0.8 + self.awareness * 1.1 +
            self.hands * 0.9 + self.kick_power * 0.6 + self.kick_accuracy * 0.6
        ) / 10.0)

    # ── V2: Canonical 4-stat derivation ──
    # The 6 extended stats feed into the 4 canonical ratings used by
    # power-ratio contest resolution.  Granularity preserved for
    # recruiting/development; contest resolution stays clean.

    @property
    def canon_speed(self) -> float:
        """Canonical Speed: speed (60%) + agility (40%)."""
        return self.speed * 0.6 + self.agility * 0.4

    @property
    def canon_kicking(self) -> float:
        """Canonical Kicking: kick_power (45%) + kick_accuracy (45%) + kicking (10%)."""
        return self.kick_power * 0.45 + self.kick_accuracy * 0.45 + self.kicking * 0.10

    @property
    def canon_lateral(self) -> float:
        """Canonical Lateral: lateral_skill (50%) + hands (30%) + awareness (20%)."""
        return self.lateral_skill * 0.50 + self.hands * 0.30 + self.awareness * 0.20

    @property
    def canon_tackling(self) -> float:
        """Canonical Tackling: tackling (50%) + power (25%) + awareness (25%)."""
        return self.tackling * 0.50 + self.power * 0.25 + self.awareness * 0.25

    @property
    def work_rate_rating(self) -> int:
        """How much load a player can carry: how long a coach can leave her
        on and how much tiredness costs her. Related to stamina but not the
        same thing. Players created before work rate existed get a stable
        value from stamina plus a per-player offset."""
        if getattr(self, "work_rate", 0):
            return int(self.work_rate)
        import zlib
        offset = zlib.crc32(self.name.encode("utf-8")) % 25 - 12
        return int(max(10, min(95, round(self.stamina * 0.6 + 16 + offset))))

    @property
    def fatigue_tier(self) -> str:
        """Derive fatigue tier from overall talent.
        Elite (overall >= 82): 0.8x drain, 0.5 stat loss/point
        Standard (62-81): 1.0x drain, 1.0 stat loss/point
        Low (< 62): 1.5x drain, 1.5 stat loss/point
        """
        # Thresholds are on the engine's 60-100 scale; read the current
        # rating scale through scale_rating() (V3.5).
        ovr = scale_rating(self.overall)
        if ovr >= 82:
            return FatigueTier.ELITE.value
        elif ovr >= 62:
            return FatigueTier.STANDARD.value
        return FatigueTier.LOW.value

    @property
    def first_name(self) -> str:
        parts = self.name.split()
        return parts[0] if parts else self.name

    @property
    def last_name(self) -> str:
        parts = self.name.split()
        return parts[-1] if len(parts) > 1 else self.name


@dataclass
class TeamChemistryState:
    """Roster-level chemistry snapshot.

    Phase 1: tone/fabric/drag/tilt/franchise_count from composition.
    Phase 4: spine — resilience pool initialized at game start, depletes on
             adversity draws. High spine boosts adversity responses; low spine
             is the opposite, and high tilt actively crumbles in adversity.
    Phase 5: pipeline — succession health (rising young voices).
    """
    tone: float = 0.0            # 0-100; team-level voice yield (saturation curve)
    fabric: float = 0.0          # 0-100; cohesion (glue × pull, franchise-amplified)
    drag: float = 0.0            # 0-100; drama load (HC archetype mediated)
    tilt: float = 0.0            # 0-100; tilt risk (high pull × high drama, less fabric)
    franchise_count: int = 0     # # of franchise-flag players on roster
    spine: float = 0.0           # 0-100; resilience pool (Phase 4)
    pipeline: float = 0.0        # 0-100; succession health (Phase 5)


@dataclass
class Team:
    name: str
    abbreviation: str
    mascot: str
    players: List[Player]
    avg_speed: int
    avg_stamina: int
    kicking_strength: int
    lateral_proficiency: int
    defensive_strength: int
    offense_style: str = "balanced"
    defense_style: str = "swarm"
    st_scheme: str = "aces"
    city: str = ""
    state: str = ""
    # --- V2: Prestige and Halo ---
    prestige: int = 50               # 0-99, drives halo derivation
    halo_offense: float = 68.0       # Derived from prestige via derive_halo()
    halo_defense: float = 67.0       # Derived from prestige via derive_halo()
    # --- Team Chemistry (Phase 1) ---
    chemistry: TeamChemistryState = field(default_factory=TeamChemistryState)


@dataclass
class Penalty:
    name: str
    yards: int
    on_team: str
    player: str = ""
    declined: bool = False
    phase: str = "pre_snap"
    blown_call: bool = False  # True if this penalty was a referee error
    # Catalog flags carried from the definition that was rolled, so
    # enforcement never has to look the name up again (names repeat
    # across catalogs with different flags).
    auto_first: bool = False
    loss_of_down: bool = False
    # How the foul was enforced: "previous_spot" (play wiped out),
    # "end_of_play" (play stands, yardage added) or "succeeding_spot"
    # (dead ball foul after the play).  Empty when declined.
    enforcement: str = ""
    nullified: bool = False
    player_name: str = ""
    player_id: str = ""
    misconduct_count: int = 0
    ejection: bool = False
    ejection_reason: str = ""
    substitute: str = ""
    discipline_recorded: bool = False


# ═══════════════════════════════════════════════════════════════
# REFEREE BIAS SYSTEM
# Models the human element of officiating.  Calibrated so that
# across a full season (~120 games), 0.5-3% of total calls are
# wrong — meaning most games are clean, and maybe 1-3 games per
# season have a blown call that meaningfully shifts the outcome.
#
# Referee attributes (visible in code, not exposed in UI):
#   accuracy     — 0.91-0.98.  How often the ref gets calls right.
#                  Elite refs (0.97+) rarely miss.  Below-average
#                  refs (0.91-0.92) miss noticeably more.
#   home_favor   — -0.5 to +0.5.  Positive = slight lean toward
#                  home team on 50/50 calls.  Most refs are near 0.
#   consistency  — 0.87-0.97.  How stable the ref's zone/calls are
#                  within a game.  Lower = more erratic.
#
# Three blown-call types:
#   1. Phantom flag     — penalty called when no infraction occurred
#   2. Swallowed whistle — clear infraction goes uncalled
#   3. Spot error       — ball spotted 1-3 yards from correct position
#
# Coach challenge system:
#   Each team gets 2 challenges per half (reset on correct challenge).
#   ~75% of challenged blown calls are overturned, leaving a small
#   residual human element (~0.5-1% of calls across a season).
# ═══════════════════════════════════════════════════════════════

@dataclass
class RefereeCrew:
    """A game's officiating crew — named ref with attributes.

    Attributes (visible in code for understanding, not exposed in UI):
        accuracy:     0.91-0.98 — how often the ref gets calls right
        home_favor:   -0.5 to +0.5 — lean toward home on close calls
        consistency:  0.87-0.97 — stability of calls within a game
    """
    name: str = "Unknown"
    accuracy: float = 0.95
    home_favor: float = 0.0
    consistency: float = 0.94
    # Per-play blown call rates — calibrated LOW so season-wide
    # error rate lands at 0.5-3% of total penalty situations.
    # With ~60 plays/game and ~10% involving a penalty check,
    # that's ~6 penalty-eligible plays/game.  A 0.1% phantom rate
    # means ~0.006 phantom flags per game — roughly 1 per 150 games.
    phantom_flag_rate: float = 0.001
    swallowed_whistle_rate: float = 0.0015
    spot_error_rate: float = 0.002
    blown_calls: int = 0
    blown_call_log: list = field(default_factory=list)
    challenged_calls: int = 0       # Total challenges attempted
    overturned_calls: int = 0       # Challenges that succeeded


# ── Named Referee Pool ──────────────────────────────────────────
# Generated dynamically using the name generator so the pool can
# be expanded at any time.  Each referee gets hidden attributes
# (accuracy, home favor, consistency) that the user never sees.
#
# Distribution target (per 30 refs):
#   ~3  elite        (97-98% accuracy)
#   ~10 good         (95-97%)
#   ~10 solid        (93-95%)
#   ~5  average      (92-93%)
#   ~2  below-avg    (91-92%) — the controversial ones
#
# To regenerate or expand: call generate_referee_pool(n, seed).

# Accuracy/consistency tiers for assigning hidden attributes
_REF_TIERS = [
    # (weight, accuracy_lo, accuracy_hi, consistency_lo, consistency_hi)
    (0.10, 0.97, 0.98, 0.95, 0.97),   # elite
    (0.33, 0.95, 0.97, 0.93, 0.96),   # good
    (0.33, 0.93, 0.95, 0.91, 0.94),   # solid
    (0.17, 0.92, 0.93, 0.89, 0.92),   # average
    (0.07, 0.905, 0.92, 0.87, 0.90),  # below-average
]

_REFEREE_POOL_CACHE: Optional[List[Dict]] = None


def generate_referee_pool(n: int = 360, seed: int = 12345) -> List[Dict]:
    """Generate a pool of named referees using the name generator.

    Each ref gets a name from the player name generator and hidden
    attributes drawn from the tier distribution.  The pool is cached
    so it stays stable across a season.
    """
    global _REFEREE_POOL_CACHE
    if _REFEREE_POOL_CACHE is not None and len(_REFEREE_POOL_CACHE) >= n:
        return _REFEREE_POOL_CACHE

    rng = random.Random(seed)
    pool = []
    # The name generator draws from global random. Isolate it so first-game
    # referee pool construction does not move the global sim random stream.
    _global_state = random.getstate()
    random.seed(seed)

    # Try to use the name generator for diverse, realistic names
    try:
        from scripts.generate_names import generate_player_name
        use_generator = True
    except (ImportError, FileNotFoundError):
        use_generator = False

    # Build tier boundaries for weighted selection
    tier_cumulative = []
    cumsum = 0.0
    for weight, *_ in _REF_TIERS:
        cumsum += weight
        tier_cumulative.append(cumsum)

    used_names: set = set()
    for _ in range(n):
        # Generate a unique name
        if use_generator:
            for _attempt in range(10):
                # Mix of genders for the officiating pool
                gender = rng.choice(["female", "male"])
                name_data = generate_player_name(gender=gender)
                full_name = name_data["full_name"]
                if full_name not in used_names:
                    used_names.add(full_name)
                    break
        else:
            full_name = f"Referee #{len(pool) + 1}"

        # Assign tier
        roll = rng.random()
        tier_idx = 0
        for i, boundary in enumerate(tier_cumulative):
            if roll <= boundary:
                tier_idx = i
                break

        _, acc_lo, acc_hi, con_lo, con_hi = _REF_TIERS[tier_idx]
        accuracy = rng.uniform(acc_lo, acc_hi)
        consistency = rng.uniform(con_lo, con_hi)
        # Home favor: slight home lean on average, wider spread for worse refs
        favor_spread = 0.04 + (1.0 - accuracy) * 0.8
        home_favor = rng.gauss(0.03, favor_spread)
        home_favor = max(-0.5, min(0.5, home_favor))

        pool.append({
            "name": full_name,
            "accuracy": round(accuracy, 4),
            "home_favor": round(home_favor, 3),
            "consistency": round(consistency, 4),
        })

    random.setstate(_global_state)
    _REFEREE_POOL_CACHE = pool
    return pool


def build_referee_crews(pool: List[Dict], rng: random.Random) -> List[Dict]:
    """Group a referee pool into 3-person crews.

    Each crew has a head referee (highest accuracy in the trio),
    an umpire, and a side judge.  The crew's effective accuracy
    is the average of the three members.
    """
    shuffled = list(pool)
    rng.shuffle(shuffled)
    crews = []
    for i in range(0, len(shuffled) - 2, 3):
        trio = shuffled[i:i+3]
        # Head ref is the most accurate in the crew
        trio.sort(key=lambda r: r["accuracy"], reverse=True)
        avg_acc = sum(r["accuracy"] for r in trio) / 3
        avg_favor = sum(r["home_favor"] for r in trio) / 3
        avg_con = sum(r["consistency"] for r in trio) / 3
        crew_name = f"{trio[0]['name']}, {trio[1]['name']}, {trio[2]['name']}"
        crews.append({
            "name": crew_name,
            "head_ref": trio[0]["name"],
            "members": [r["name"] for r in trio],
            "accuracy": round(avg_acc, 4),
            "home_favor": round(avg_favor, 3),
            "consistency": round(avg_con, 4),
        })
    return crews


def assign_referee(rng: random.Random, is_playoff: bool = False,
                   conference: str = "") -> RefereeCrew:
    """Assign a 3-person referee crew to a game.

    For playoff games, picks from the top-rated crews.
    For regular season, any crew can be assigned.
    Conference assignment is noted but not yet enforced
    (future: refs assigned to conferences like teams).
    """
    pool = generate_referee_pool()
    crews = build_referee_crews(pool, random.Random(rng.randint(0, 2**31)))

    if not crews:
        return RefereeCrew()

    if is_playoff:
        # Playoffs get the best crews — top third by accuracy
        crews.sort(key=lambda c: c["accuracy"], reverse=True)
        top_crews = crews[:max(1, len(crews) // 3)]
        crew = rng.choice(top_crews)
    else:
        crew = rng.choice(crews)

    accuracy = crew["accuracy"]
    inaccuracy = 1.0 - accuracy

    # Calibrated LOW: season-wide 0.5-3% error rate across all games.
    # Most games will be completely clean.
    phantom_flag_rate = 0.0005 + inaccuracy * 0.01
    swallowed_whistle_rate = 0.0008 + inaccuracy * 0.01
    spot_error_rate = 0.001 + inaccuracy * 0.015

    return RefereeCrew(
        name=crew["name"],
        accuracy=accuracy,
        home_favor=crew["home_favor"],
        consistency=crew["consistency"],
        phantom_flag_rate=round(phantom_flag_rate, 5),
        swallowed_whistle_rate=round(swallowed_whistle_rate, 5),
        spot_error_rate=round(spot_error_rate, 5),
    )


PENALTY_CATALOG = {
    # ── PRE-SNAP ─────────────────────────────────────────────────────
    "pre_snap": [
        {"name": "False Start", "yards": 5, "on": "offense", "prob": 0.014},
        {"name": "Offsides", "yards": 5, "on": "defense", "prob": 0.012},
        {"name": "Delay of Game", "yards": 5, "on": "offense", "prob": 0.0},  # V2.8: mechanically driven by play clock
        {"name": "Delay of Game (Defense)", "yards": 5, "on": "defense", "prob": 0.001},
        {"name": "Illegal Formation", "yards": 5, "on": "offense", "prob": 0.004},
        {"name": "Encroachment", "yards": 5, "on": "defense", "prob": 0.005},
        {"name": "Too Many Men on Field", "yards": 5, "on": "either", "prob": 0.004},
        {"name": "Illegal Substitution", "yards": 5, "on": "either", "prob": 0.002},
        {"name": "Illegal Motion", "yards": 5, "on": "offense", "prob": 0.003},
        {"name": "Illegal Snap", "yards": 5, "on": "offense", "prob": 0.001},
        {"name": "Missing Viper Jersey", "yards": 5, "on": "offense", "prob": 0.001},
        {"name": "Illegal Shift", "yards": 5, "on": "offense", "prob": 0.003},
        {"name": "Disconcerting Signals", "yards": 5, "on": "defense", "prob": 0.002},
        {"name": "Player Out of Bounds at Snap", "yards": 5, "on": "either", "prob": 0.001},
        {"name": "Illegal Viper Substitution", "yards": 5, "on": "offense", "prob": 0.001},
    ],
    # ── DURING PLAY: RUN ─────────────────────────────────────────────
    "during_play_run": [
        {"name": "Holding", "yards": 10, "on": "offense", "prob": 0.018},
        {"name": "Illegal Block", "yards": 10, "on": "offense", "prob": 0.005},
        {"name": "Clipping", "yards": 15, "on": "offense", "prob": 0.003},
        {"name": "Chop Block", "yards": 15, "on": "offense", "prob": 0.002},
        {"name": "Defensive Holding", "yards": 5, "on": "defense", "prob": 0.008, "auto_first": True},
        {"name": "Facemask", "yards": 15, "on": "defense", "prob": 0.005, "auto_first": True},
        {"name": "Unnecessary Roughness", "yards": 15, "on": "either", "prob": 0.004},
        {"name": "Horse Collar", "yards": 15, "on": "defense", "prob": 0.003, "auto_first": True},
        {"name": "Personal Foul", "yards": 15, "on": "either", "prob": 0.003},
        {"name": "Tripping", "yards": 10, "on": "either", "prob": 0.002},
        {"name": "Targeting", "yards": 15, "on": "either", "prob": 0.002},
        {"name": "Blindside Block", "yards": 15, "on": "offense", "prob": 0.002},
        {"name": "Illegal Use of Hands", "yards": 10, "on": "offense", "prob": 0.004},
        {"name": "Lowering the Helmet", "yards": 15, "on": "either", "prob": 0.002},
        {"name": "Illegal Block in Back", "yards": 10, "on": "offense", "prob": 0.003},
        {"name": "Blocking Below the Waist", "yards": 15, "on": "offense", "prob": 0.002},
        {"name": "Hurdling", "yards": 15, "on": "either", "prob": 0.002},
        {"name": "Hands to the Face", "yards": 15, "on": "either", "prob": 0.003},
        {"name": "Interlocked Interference", "yards": 5, "on": "offense", "prob": 0.002},
        {"name": "Fouling Out of Play", "yards": 15, "on": "either", "prob": 0.001},
        {"name": "Too Many Men on Field", "yards": 5, "on": "either", "prob": 0.002},
        {"name": "Striking", "yards": 15, "on": "either", "prob": 0.001},
        {"name": "Piling On", "yards": 15, "on": "defense", "prob": 0.002},
        {"name": "Assisting the Runner", "yards": 5, "on": "offense", "prob": 0.002},
        {"name": "Roughing the Zeroback", "yards": 15, "on": "defense", "prob": 0.003, "auto_first": True},
        {"name": "Illegal Participation", "yards": 5, "on": "either", "prob": 0.001},
    ],
    # ── DURING PLAY: LATERAL CHAIN ───────────────────────────────────
    "during_play_lateral": [
        {"name": "Holding", "yards": 10, "on": "offense", "prob": 0.016},
        {"name": "Illegal Forward Lateral", "yards": 5, "on": "offense", "prob": 0.007, "loss_of_down": True},
        {"name": "Illegal Block in Back", "yards": 10, "on": "offense", "prob": 0.005},
        {"name": "Lateral Interference", "yards": 10, "on": "defense", "prob": 0.007, "auto_first": True},
        {"name": "Illegal Contact", "yards": 5, "on": "defense", "prob": 0.005, "auto_first": True},
        {"name": "Defensive Holding", "yards": 5, "on": "defense", "prob": 0.008, "auto_first": True},
        {"name": "Facemask", "yards": 15, "on": "defense", "prob": 0.004, "auto_first": True},
        {"name": "Clipping", "yards": 15, "on": "offense", "prob": 0.003},
        {"name": "Illegal Screen", "yards": 10, "on": "offense", "prob": 0.003},
        {"name": "Illegal Viper Contact", "yards": 10, "on": "defense", "prob": 0.004, "auto_first": True},
        {"name": "Unnecessary Roughness", "yards": 15, "on": "either", "prob": 0.003},
        {"name": "Personal Foul", "yards": 15, "on": "either", "prob": 0.003},
        {"name": "Wedge Formation", "yards": 15, "on": "offense", "prob": 0.002},
        {"name": "Double Forward Lateral", "yards": 10, "on": "offense", "prob": 0.003, "loss_of_down": True},
        {"name": "Blindside Block", "yards": 15, "on": "offense", "prob": 0.002},
        {"name": "Targeting", "yards": 15, "on": "either", "prob": 0.002},
        {"name": "Illegal Viper Handoff", "yards": 10, "on": "offense", "prob": 0.002},
        {"name": "Lowering the Helmet", "yards": 15, "on": "either", "prob": 0.001},
        {"name": "Illegal Lateral Beyond Scrimmage", "yards": 5, "on": "offense", "prob": 0.003},
        {"name": "Concealing the Ball", "yards": 15, "on": "offense", "prob": 0.001},
        {"name": "Illegal Use of Hands", "yards": 10, "on": "offense", "prob": 0.003},
        {"name": "Blocking Below the Waist", "yards": 15, "on": "offense", "prob": 0.002},
        {"name": "Hurdling", "yards": 15, "on": "either", "prob": 0.001},
        {"name": "Interlocked Interference", "yards": 5, "on": "offense", "prob": 0.002},
        {"name": "Hands to the Face", "yards": 15, "on": "either", "prob": 0.002},
        {"name": "Horse Collar", "yards": 15, "on": "defense", "prob": 0.002, "auto_first": True},
        {"name": "Tripping", "yards": 10, "on": "either", "prob": 0.002},
        {"name": "Illegal Lateral Formation", "yards": 10, "on": "offense", "prob": 0.002},
        # Viperball-specific lateral physicality rules (§25 Player Safety)
        {"name": "Contact Before Lateral Arrives", "yards": 10, "on": "defense", "prob": 0.005, "auto_first": True},
        {"name": "Excessive Contact on Lateral Receiver", "yards": 15, "on": "defense", "prob": 0.003, "auto_first": True},
        {"name": "Too Many Men on Field", "yards": 5, "on": "either", "prob": 0.002},
        {"name": "Illegal Participation", "yards": 5, "on": "either", "prob": 0.001},
        {"name": "Piling On", "yards": 15, "on": "defense", "prob": 0.001},
        {"name": "Striking", "yards": 15, "on": "either", "prob": 0.001},
    ],
    # ── DURING PLAY: KICK PASS (Viperball signature mechanic) ────────
    "during_play_kick_pass": [
        # Contact rules — Viperball protects kickpass receivers like defenseless players
        {"name": "Contact on Kickpass Receiver", "yards": 15, "on": "defense", "prob": 0.008, "auto_first": True},
        {"name": "Roughing the Kickpasser", "yards": 15, "on": "defense", "prob": 0.006, "auto_first": True},
        {"name": "Hit on Defenseless Kickpass Receiver", "yards": 15, "on": "defense", "prob": 0.004, "auto_first": True},
        {"name": "Kickpass Interference", "yards": 15, "on": "defense", "prob": 0.006, "auto_first": True},
        {"name": "Offensive Kickpass Interference", "yards": 10, "on": "offense", "prob": 0.003},
        # Formation / mechanics
        {"name": "Illegal Kickpass Formation", "yards": 5, "on": "offense", "prob": 0.003},
        {"name": "Illegal Double Kickpass", "yards": 10, "on": "offense", "prob": 0.002, "loss_of_down": True},
        {"name": "Kickpass Out of Bounds", "yards": 5, "on": "offense", "prob": 0.004, "loss_of_down": True},
        {"name": "Shielding the Kickpass", "yards": 10, "on": "offense", "prob": 0.003},
        {"name": "Illegal Kickpass Touch", "yards": 5, "on": "offense", "prob": 0.002},
        # Standard penalties that also apply during kickpass plays
        {"name": "Holding", "yards": 10, "on": "offense", "prob": 0.014},
        {"name": "Defensive Holding", "yards": 5, "on": "defense", "prob": 0.007, "auto_first": True},
        {"name": "Facemask", "yards": 15, "on": "defense", "prob": 0.004, "auto_first": True},
        {"name": "Illegal Block in Back", "yards": 10, "on": "offense", "prob": 0.004},
        {"name": "Illegal Use of Hands", "yards": 10, "on": "offense", "prob": 0.003},
        {"name": "Blindside Block", "yards": 15, "on": "offense", "prob": 0.002},
        {"name": "Targeting", "yards": 15, "on": "either", "prob": 0.002},
        {"name": "Lowering the Helmet", "yards": 15, "on": "either", "prob": 0.001},
        {"name": "Unnecessary Roughness", "yards": 15, "on": "either", "prob": 0.003},
        {"name": "Personal Foul", "yards": 15, "on": "either", "prob": 0.003},
        {"name": "Horse Collar", "yards": 15, "on": "defense", "prob": 0.002, "auto_first": True},
        {"name": "Illegal Viper Contact", "yards": 10, "on": "defense", "prob": 0.003, "auto_first": True},
        {"name": "Too Many Men on Field", "yards": 5, "on": "either", "prob": 0.001},
        {"name": "Illegal Bat", "yards": 10, "on": "either", "prob": 0.002},
    ],
    # ── DURING PLAY: PUNT / DROP KICK / PLACE KICK ───────────────────
    "during_play_kick": [
        {"name": "Roughing the Kicker", "yards": 15, "on": "defense", "prob": 0.008, "auto_first": True},
        {"name": "Running Into Kicker", "yards": 5, "on": "defense", "prob": 0.010},
        # Interfering with the returner's chance to catch is a foul by the
        # kicking team, and only a punt has a returner to interfere with.
        {"name": "Fair Catch Interference", "yards": 15, "on": "offense", "prob": 0.004, "punt_only": True},
        {"name": "Kick Catch Interference", "yards": 15, "on": "offense", "prob": 0.003, "punt_only": True},
        {"name": "Illegal Kick", "yards": 10, "on": "offense", "prob": 0.002},
        {"name": "Holding", "yards": 10, "on": "offense", "prob": 0.010},
        {"name": "Illegal Block in Back", "yards": 10, "on": "either", "prob": 0.005},
        {"name": "Illegal Wedge Formation", "yards": 15, "on": "offense", "prob": 0.003},
        {"name": "Leverage", "yards": 15, "on": "defense", "prob": 0.002},
        {"name": "Illegal Bat", "yards": 10, "on": "either", "prob": 0.002},
        {"name": "Targeting", "yards": 15, "on": "either", "prob": 0.001},
        {"name": "Offside on Kick", "yards": 5, "on": "offense", "prob": 0.004},
        {"name": "Illegal Touch", "yards": 5, "on": "offense", "prob": 0.003},
        {"name": "Illegal Free Kick Formation", "yards": 5, "on": "offense", "prob": 0.002},
        {"name": "Player Out of Bounds During Kick", "yards": 5, "on": "offense", "prob": 0.002},
        {"name": "Kicker Simulating Being Roughed", "yards": 15, "on": "offense", "prob": 0.001},
        {"name": "Clipping", "yards": 15, "on": "either", "prob": 0.002},
        {"name": "Defensive Holding", "yards": 5, "on": "defense", "prob": 0.004, "auto_first": True},
        {"name": "Facemask", "yards": 15, "on": "defense", "prob": 0.002, "auto_first": True},
        {"name": "Blindside Block", "yards": 15, "on": "offense", "prob": 0.002},
        {"name": "Too Many Men on Field", "yards": 5, "on": "either", "prob": 0.002},
        {"name": "Unnecessary Roughness", "yards": 15, "on": "either", "prob": 0.002},
        {"name": "Blocking Below the Waist", "yards": 15, "on": "offense", "prob": 0.001},
        {"name": "Free Kick Out of Bounds", "yards": 5, "on": "offense", "prob": 0.003},
        # Rulebook v2.2: the defense has no illegal alignment in open play.
        # Against a kick formation (a punt or field goal) it may not line up
        # over the snapper or put more than six on the line on one side of
        # her, and may not contact her for one second. A snap kick from open
        # play has no kick formation, so neither foul applies to it.
        {"name": "Illegal Defensive Formation", "yards": 5, "on": "defense", "prob": 0.006, "kick_formation_only": True},
        {"name": "Illegal Contact Against Snapper", "yards": 15, "on": "defense", "prob": 0.004, "auto_first": True, "kick_formation_only": True},
    ],
    # ── POST-PLAY ────────────────────────────────────────────────────
    "post_play": [
        {"name": "Taunting", "yards": 15, "on": "either", "prob": 0.004},
        {"name": "Unsportsmanlike Conduct", "yards": 15, "on": "either", "prob": 0.003},
        {"name": "Late Hit", "yards": 15, "on": "defense", "prob": 0.004},
        {"name": "Late Hit Out of Bounds", "yards": 15, "on": "defense", "prob": 0.002},
        {"name": "Excessive Celebration", "yards": 15, "on": "offense", "prob": 0.002},
        {"name": "Sideline Interference", "yards": 15, "on": "either", "prob": 0.001},
        {"name": "Throwing Punch", "yards": 15, "on": "either", "prob": 0.001},
        {"name": "Helmet-to-Helmet Contact", "yards": 15, "on": "either", "prob": 0.002},
        {"name": "Bench Area Violation", "yards": 15, "on": "either", "prob": 0.001},
        {"name": "Persons Illegally on Field", "yards": 15, "on": "either", "prob": 0.001},
        {"name": "Player Not Returning Ball", "yards": 15, "on": "either", "prob": 0.001},
        {"name": "Continued Play Without Helmet", "yards": 15, "on": "either", "prob": 0.001},
        {"name": "Provoking Ill Will", "yards": 15, "on": "either", "prob": 0.001},
        {"name": "Obscene Language", "yards": 15, "on": "either", "prob": 0.001},
        {"name": "Removal of Helmet", "yards": 15, "on": "either", "prob": 0.001},
        {"name": "Spiking the Ball", "yards": 15, "on": "either", "prob": 0.001},
        {"name": "Piling On", "yards": 15, "on": "defense", "prob": 0.001},
        {"name": "Fighting", "yards": 15, "on": "either", "prob": 0.001},
    ],
}


@dataclass
class Play:
    play_number: int
    quarter: int
    time: int
    possession: str
    field_position: int
    down: int
    yards_to_go: int
    play_type: str
    play_family: str
    players_involved: List[str]
    yards_gained: int
    result: str
    description: str
    fatigue: float = 100.0
    laterals: int = 0
    fumble: bool = False
    penalty: Optional[Penalty] = None
    play_signature: str = ""
    kick_pass_subfamily: str = ""
    formation: str = ""
    home_score_after: float = 0.0
    away_score_after: float = 0.0


OFFENSE_STYLES = {
    "ground_control": {
        "label": "Ground Control",
        "description": ("Touchdown first, gridiron style. Run the ball, use short kick passes to "
                        "keep the defense honest, go for it on short late downs, and kick only "
                        "when a drive is truly stalled or the clock says take the points."),
        "weights": {
            "dive_option": 0.14,
            "power": 0.13,
            "sweep_option": 0.08,
            "speed_option": 0.04,
            "counter": 0.04,
            "draw": 0.03,
            "viper_jet": 0.03,
            "lateral_spread": 0.08,
            "kick_pass": 0.22,
            "trick_play": 0.04,
            "snap_kick": 0.0,
            "field_goal": 0.0,
            "punt": 0.04,
        },
        "tempo": 0.4,
        "lateral_risk": 0.6,
        "kick_rate": 0.12,
        "option_rate": 0.45,
        "run_bonus": 0.06,
        "fatigue_resistance": 0.08,
        "kick_accuracy_bonus": 0.0,
        "explosive_lateral_bonus": 0.0,
        "option_read_bonus": 0.0,
        "broken_play_bonus": 0.0,
        "pindown_bonus": 0.0,
        "run_vs_lateral": 0.70,
        "early_down_aggression": 0.6,
        "early_down_run_rate": 0.65,
        "red_zone_run_pct": 0.85,
        "kick_mode_aggression": 0.10,
        "go_for_it": 0.70,
        "kick_pass_weights": {
            "quick_kick": 0.65, "territory": 0.25, "bomb": 0.05, "kick_lateral": 0.05,
        },
        "formation_weights": {"tight": 0.30, "split": 0.25, "spread": 0.05, "heavy": 0.40},
    },
    "lateral_spread": {
        "label": "Lateral Spread",
        "description": "Stretch the defense horizontally with 2-4 lateral chains. High-variance, big-play offense.",
        "weights": {
            "dive_option": 0.02,
            "power": 0.02,
            "sweep_option": 0.03,
            "speed_option": 0.03,
            "counter": 0.03,
            "draw": 0.02,
            "viper_jet": 0.03,
            "lateral_spread": 0.30,
            "kick_pass": 0.28,
            "trick_play": 0.04,
            "snap_kick": 0.10,
            "field_goal": 0.06,
            "punt": 0.04,
        },
        "tempo": 0.7,
        "lateral_risk": 1.4,
        "kick_rate": 0.22,
        "option_rate": 0.25,
        "run_bonus": 0.0,
        "fatigue_resistance": 0.0,
        "kick_accuracy_bonus": 0.0,
        "explosive_lateral_bonus": 0.14,
        "option_read_bonus": 0.0,
        "broken_play_bonus": 0.0,
        "pindown_bonus": 0.0,
        "lateral_success_bonus": 0.08,
        "tired_def_yardage_bonus": 0.05,
        "run_vs_lateral": 0.30,
        "early_down_aggression": 0.85,
        "red_zone_run_pct": 0.55,
        "kick_pass_bonus": 0.06,
        "kick_mode_aggression": 0.35,
        "kick_pass_weights": {
            "quick_kick": 0.15, "territory": 0.30, "bomb": 0.10, "kick_lateral": 0.45,
        },
        "formation_weights": {"tight": 0.05, "split": 0.20, "spread": 0.65, "heavy": 0.10},
    },
    "boot_raid": {
        "label": "Boot Raid",
        "description": "Air Raid with the foot. Get to the Launch Pad (opp 40-45), then fire snap kicks.",
        "weights": {
            "dive_option": 0.04,
            "power": 0.03,
            "sweep_option": 0.03,
            "speed_option": 0.03,
            "counter": 0.02,
            "draw": 0.02,
            "viper_jet": 0.02,
            "lateral_spread": 0.06,
            "kick_pass": 0.30,
            "trick_play": 0.03,
            "snap_kick": 0.28,
            "field_goal": 0.10,
            "punt": 0.02,
        },
        "weights_attack": {
            "kick_pass": 0.30,
            "snap_kick": 0.35,
            "field_goal": 0.08,
            "lateral_spread": 0.08,
            "speed_option": 0.10,
            "dive_option": 0.04,
        },
        "tempo": 0.6,
        "lateral_risk": 0.9,
        "kick_rate": 0.55,
        "option_rate": 0.30,
        "run_bonus": 0.0,
        "fatigue_resistance": 0.0,
        "kick_accuracy_bonus": 0.08,
        "explosive_lateral_bonus": 0.0,
        "option_read_bonus": 0.0,
        "broken_play_bonus": 0.0,
        "pindown_bonus": 0.10,
        "snap_kick_aggression": 1.5,
        "launch_pad_threshold": 55,
        "kick_pass_bonus": 0.08,
        "kick_mode_aggression": 0.80,
        "kick_pass_weights": {
            "quick_kick": 0.35, "territory": 0.40, "bomb": 0.10, "kick_lateral": 0.15,
        },
        "kick_pass_weights_attack": {
            "quick_kick": 0.50, "territory": 0.25, "bomb": 0.0, "kick_lateral": 0.25,
        },
        "formation_weights": {"tight": 0.15, "split": 0.35, "spread": 0.40, "heavy": 0.10},
    },
    "ball_control": {
        "label": "Ball Control",
        "description": "Conservative, mistake-free football. Take the points when available. Win 24-21.",
        "weights": {
            "dive_option": 0.12,
            "power": 0.10,
            "sweep_option": 0.07,
            "speed_option": 0.04,
            "counter": 0.03,
            "draw": 0.03,
            "viper_jet": 0.02,
            "lateral_spread": 0.06,
            "kick_pass": 0.25,
            "trick_play": 0.03,
            "snap_kick": 0.14,
            "field_goal": 0.10,
            "punt": 0.04,
        },
        "tempo": 0.3,
        "lateral_risk": 0.5,
        "kick_rate": 0.20,
        "option_rate": 0.30,
        "run_bonus": 0.04,
        "fatigue_resistance": 0.05,
        "kick_accuracy_bonus": 0.05,
        "explosive_lateral_bonus": 0.0,
        "option_read_bonus": 0.0,
        "broken_play_bonus": 0.0,
        "pindown_bonus": 0.08,
        "snap_kick_aggression": 1.3,
        "run_vs_lateral": 0.75,
        "early_down_aggression": 0.50,
        "clock_burn_multiplier": 1.3,
        "kick_mode_aggression": 0.60,
        "kick_pass_weights": {
            "quick_kick": 0.70, "territory": 0.25, "bomb": 0.0, "kick_lateral": 0.05,
        },
        "formation_weights": {"tight": 0.25, "split": 0.35, "spread": 0.10, "heavy": 0.30},
    },
    "ghost": {
        "label": "Ghost Formation",
        "description": "Viper chaos and pre-snap confusion. The defense never knows where the playmaker is.",
        "weights": {
            "dive_option": 0.03,
            "power": 0.02,
            "sweep_option": 0.04,
            "speed_option": 0.03,
            "counter": 0.05,
            "draw": 0.03,
            "viper_jet": 0.05,
            "lateral_spread": 0.12,
            "kick_pass": 0.28,
            "trick_play": 0.08,
            "snap_kick": 0.14,
            "field_goal": 0.06,
            "punt": 0.04,
        },
        "tempo": 0.65,
        "lateral_risk": 1.1,
        "kick_rate": 0.20,
        "option_rate": 0.40,
        "run_bonus": 0.0,
        "fatigue_resistance": 0.0,
        "kick_accuracy_bonus": 0.0,
        "explosive_lateral_bonus": 0.08,
        "option_read_bonus": 0.05,
        "broken_play_bonus": 0.10,
        "pindown_bonus": 0.0,
        "viper_touch_rate": 0.35,
        "pre_snap_motion": 0.80,
        "misdirection_bonus": 1.3,
        "kick_pass_bonus": 0.06,
        "kick_mode_aggression": 0.40,
        "kick_pass_weights": {
            "quick_kick": 0.25, "territory": 0.25, "bomb": 0.35, "kick_lateral": 0.15,
        },
        "formation_weights": {"tight": 0.20, "split": 0.30, "spread": 0.30, "heavy": 0.20},
    },
    "stampede": {
        "label": "Stampede",
        "description": "High-tempo speed run offense. Stretch the defense outside with sweeps and speed options, exploit tired defenders.",
        "weights": {
            "dive_option": 0.06,
            "power": 0.05,
            "sweep_option": 0.14,
            "speed_option": 0.14,
            "counter": 0.08,
            "draw": 0.05,
            "viper_jet": 0.06,
            "lateral_spread": 0.06,
            "kick_pass": 0.18,
            "trick_play": 0.03,
            "snap_kick": 0.08,
            "field_goal": 0.04,
            "punt": 0.03,
        },
        "tempo": 0.85,
        "lateral_risk": 0.8,
        "kick_rate": 0.15,
        "option_rate": 0.60,
        "run_bonus": 0.05,
        "fatigue_resistance": 0.03,
        "kick_accuracy_bonus": 0.0,
        "explosive_lateral_bonus": 0.05,
        "option_read_bonus": 0.06,
        "broken_play_bonus": 0.04,
        "pindown_bonus": 0.0,
        "run_vs_lateral": 0.65,
        "early_down_aggression": 0.80,
        "red_zone_run_pct": 0.80,
        "fatigue_exploit_bonus": 0.10,
        "kick_mode_aggression": 0.25,
        "kick_pass_weights": {
            "quick_kick": 0.50, "territory": 0.25, "bomb": 0.05, "kick_lateral": 0.20,
        },
        "formation_weights": {"tight": 0.10, "split": 0.30, "spread": 0.50, "heavy": 0.10},
    },
    "chain_gang": {
        "label": "Chain Gang",
        "description": "Maximum laterals, maximum chaos. Every play is a 4-5 lateral chain. Showtime Viperball.",
        "weights": {
            "dive_option": 0.02,
            "power": 0.02,
            "sweep_option": 0.02,
            "speed_option": 0.02,
            "counter": 0.02,
            "draw": 0.02,
            "viper_jet": 0.02,
            "lateral_spread": 0.30,
            "kick_pass": 0.24,
            "trick_play": 0.04,
            "snap_kick": 0.12,
            "field_goal": 0.06,
            "punt": 0.04,
        },
        "tempo": 0.8,
        "lateral_risk": 1.6,
        "kick_rate": 0.16,
        "option_rate": 0.25,
        "run_bonus": 0.0,
        "fatigue_resistance": 0.0,
        "kick_accuracy_bonus": 0.0,
        "explosive_lateral_bonus": 0.18,
        "option_read_bonus": 0.0,
        "broken_play_bonus": 0.10,
        "pindown_bonus": 0.0,
        "lateral_success_bonus": 0.10,
        "run_vs_lateral": 0.15,
        "chain_length_preference": 4,
        "risk_tolerance": 0.90,
        "kick_pass_bonus": 0.06,
        "kick_mode_aggression": 0.30,
        "kick_pass_weights": {
            "quick_kick": 0.10, "territory": 0.15, "bomb": 0.15, "kick_lateral": 0.60,
        },
        "formation_weights": {"tight": 0.05, "split": 0.15, "spread": 0.70, "heavy": 0.10},
    },
    "slick_n_slide": {
        "label": "Slick 'n Slide",
        "description": "Go-Go inspired 2-back attack. Zone reads + run-kick pass options. Reads the defense, adapts to any roster.",
        "weights": {
            "dive_option": 0.12,
            "power": 0.08,
            "sweep_option": 0.08,
            "speed_option": 0.08,
            "counter": 0.07,
            "draw": 0.05,
            "viper_jet": 0.04,
            "lateral_spread": 0.05,
            "kick_pass": 0.24,
            "trick_play": 0.04,
            "snap_kick": 0.08,
            "field_goal": 0.04,
            "punt": 0.03,
        },
        "tempo": 0.55,
        "lateral_risk": 0.7,
        "kick_rate": 0.20,
        "option_rate": 0.55,
        "run_bonus": 0.04,
        "fatigue_resistance": 0.04,
        "kick_accuracy_bonus": 0.0,
        "explosive_lateral_bonus": 0.03,
        "option_read_bonus": 0.08,
        "broken_play_bonus": 0.03,
        "pindown_bonus": 0.0,
        "run_vs_lateral": 0.60,
        "early_down_aggression": 0.70,
        "red_zone_run_pct": 0.75,
        "rkpo_rate": 0.30,
        "lead_back_bonus": 0.15,
        "kick_pass_bonus": 0.06,
        "kick_mode_aggression": 0.35,
        "kick_pass_weights": {
            "quick_kick": 0.40, "territory": 0.35, "bomb": 0.05, "kick_lateral": 0.20,
        },
        "formation_weights": {"tight": 0.15, "split": 0.40, "spread": 0.30, "heavy": 0.15},
    },
    "balanced": {
        "label": "Balanced",
        "description": "No strong tendency, adapts to situation. Multiple threats, adaptable gameplan.",
        "weights": {
            "dive_option": 0.05,
            "speed_option": 0.04,
            "sweep_option": 0.04,
            "power": 0.05,
            "counter": 0.04,
            "draw": 0.04,
            "viper_jet": 0.03,
            "lateral_spread": 0.08,
            "kick_pass": 0.28,
            "trick_play": 0.05,
            "snap_kick": 0.14,
            "field_goal": 0.08,
            "punt": 0.04,
        },
        "tempo": 0.5,
        "lateral_risk": 1.0,
        "kick_rate": 0.35,
        "option_rate": 0.40,
        "run_bonus": 0.03,
        "fatigue_resistance": 0.025,
        "kick_accuracy_bonus": 0.05,
        "explosive_lateral_bonus": 0.05,
        "option_read_bonus": 0.05,
        "broken_play_bonus": 0.05,
        "pindown_bonus": 0.05,
        "snap_kick_aggression": 1.1,
        "kick_mode_aggression": 0.50,
        "kick_pass_weights": {
            "quick_kick": 0.30, "territory": 0.35, "bomb": 0.15, "kick_lateral": 0.20,
        },
        "formation_weights": {"tight": 0.20, "split": 0.35, "spread": 0.25, "heavy": 0.20},
    },
    "east_coast": {
        "label": "East Coast",
        "description": "Short kick passes, chain-moving possession offense. Death by a thousand completions.",
        "weights": {
            "dive_option": 0.12,
            "power": 0.08,
            "sweep_option": 0.06,
            "speed_option": 0.04,
            "counter": 0.03,
            "draw": 0.05,
            "viper_jet": 0.02,
            "lateral_spread": 0.06,
            "kick_pass": 0.42,
            "trick_play": 0.02,
            "snap_kick": 0.04,
            "field_goal": 0.03,
            "punt": 0.02,
        },
        "tempo": 0.65,
        "lateral_risk": 0.70,
        "kick_rate": 0.20,
        "option_rate": 0.35,
        "run_bonus": 0.02,
        "fatigue_resistance": 0.04,
        "kick_accuracy_bonus": 0.03,
        "explosive_lateral_bonus": 0.0,
        "option_read_bonus": 0.04,
        "broken_play_bonus": 0.02,
        "pindown_bonus": 0.02,
        "run_vs_lateral": 0.55,
        "early_down_aggression": 0.70,
        "red_zone_run_pct": 0.55,
        "kick_mode_aggression": 0.55,
        "kick_pass_weights": {
            "quick_kick": 0.55, "territory": 0.30, "bomb": 0.05, "kick_lateral": 0.10,
        },
        "possession_drive_bonus": 0.08,
        "yac_bonus": 0.06,
        "rhythm_escalation": True,
        "clock_burn_multiplier": 1.15,
        "weights_attack": {
            "dive_option": 0.22, "power": 0.18, "sweep_option": 0.05,
            "speed_option": 0.03, "counter": 0.02, "draw": 0.05,
            "viper_jet": 0.02, "lateral_spread": 0.03, "kick_pass": 0.28,
            "trick_play": 0.02, "snap_kick": 0.04, "field_goal": 0.04, "punt": 0.01,
        },
        "weights_attack_threshold": 80,
        "kick_pass_weights_attack": {
            "quick_kick": 0.75, "territory": 0.15, "bomb": 0.0, "kick_lateral": 0.10,
        },
        "weights_siege": {
            "dive_option": 0.20, "power": 0.15, "sweep_option": 0.08,
            "speed_option": 0.05, "counter": 0.02, "draw": 0.08,
            "viper_jet": 0.0, "lateral_spread": 0.02, "kick_pass": 0.32,
            "trick_play": 0.01, "snap_kick": 0.0, "field_goal": 0.0, "punt": 0.06,
        },
        "kick_pass_weights_siege": {
            "quick_kick": 0.80, "territory": 0.15, "bomb": 0.05, "kick_lateral": 0.0,
        },
        "weights_chase": {
            "dive_option": 0.05, "power": 0.03, "sweep_option": 0.05,
            "speed_option": 0.05, "counter": 0.03, "draw": 0.04,
            "viper_jet": 0.03, "lateral_spread": 0.10, "kick_pass": 0.45,
            "trick_play": 0.04, "snap_kick": 0.06, "field_goal": 0.03, "punt": 0.02,
        },
        "kick_pass_weights_chase": {
            "quick_kick": 0.25, "territory": 0.40, "bomb": 0.20, "kick_lateral": 0.15,
        },
        "chase_tempo_override": 0.80,
        "formation_weights": {"tight": 0.10, "split": 0.40, "spread": 0.40, "heavy": 0.10},
    },
    "shock_and_awe": {
        "label": "Shock & Awe",
        "description": "Vertical kick pass bombs at maximum tempo. Feast or famine, no middle ground.",
        "weights": {
            "dive_option": 0.06,
            "power": 0.04,
            "sweep_option": 0.05,
            "speed_option": 0.06,
            "counter": 0.02,
            "draw": 0.08,
            "viper_jet": 0.03,
            "lateral_spread": 0.08,
            "kick_pass": 0.38,
            "trick_play": 0.05,
            "snap_kick": 0.06,
            "field_goal": 0.04,
            "punt": 0.03,
        },
        "tempo": 0.85,
        "lateral_risk": 1.10,
        "kick_rate": 0.30,
        "option_rate": 0.30,
        "run_bonus": 0.0,
        "fatigue_resistance": 0.0,
        "kick_accuracy_bonus": 0.06,
        "explosive_lateral_bonus": 0.08,
        "option_read_bonus": 0.02,
        "broken_play_bonus": 0.08,
        "pindown_bonus": 0.0,
        "run_vs_lateral": 0.35,
        "early_down_aggression": 0.85,
        "red_zone_run_pct": 0.60,
        "kick_mode_aggression": 0.70,
        "kick_pass_weights": {
            "quick_kick": 0.15, "territory": 0.25, "bomb": 0.45, "kick_lateral": 0.15,
        },
        "deep_shot_bonus": 0.08,
        "volume_shooting": True,
        "sack_vulnerability": 0.06,
        "tempo_fatigue_export": 0.08,
        "garbage_time_amplifier": 1.2,
        "weights_attack": {
            "dive_option": 0.08, "power": 0.05, "sweep_option": 0.06,
            "speed_option": 0.06, "counter": 0.03, "draw": 0.06,
            "viper_jet": 0.04, "lateral_spread": 0.10, "kick_pass": 0.28,
            "trick_play": 0.04, "snap_kick": 0.10, "field_goal": 0.06, "punt": 0.02,
        },
        "weights_attack_threshold": 65,
        "kick_pass_weights_attack": {
            "quick_kick": 0.30, "territory": 0.40, "bomb": 0.10, "kick_lateral": 0.20,
        },
        "weights_siege": {
            "dive_option": 0.08, "power": 0.05, "sweep_option": 0.05,
            "speed_option": 0.05, "counter": 0.02, "draw": 0.10,
            "viper_jet": 0.02, "lateral_spread": 0.03, "kick_pass": 0.40,
            "trick_play": 0.05, "snap_kick": 0.0, "field_goal": 0.0, "punt": 0.13,
        },
        "kick_pass_weights_siege": {
            "quick_kick": 0.15, "territory": 0.20, "bomb": 0.55, "kick_lateral": 0.10,
        },
        "weights_chase": {
            "dive_option": 0.03, "power": 0.02, "sweep_option": 0.04,
            "speed_option": 0.05, "counter": 0.02, "draw": 0.06,
            "viper_jet": 0.03, "lateral_spread": 0.10, "kick_pass": 0.42,
            "trick_play": 0.06, "snap_kick": 0.08, "field_goal": 0.03, "punt": 0.03,
        },
        "kick_pass_weights_chase": {
            "quick_kick": 0.10, "territory": 0.20, "bomb": 0.55, "kick_lateral": 0.15,
        },
        "chase_tempo_override": 0.90,
        "formation_weights": {"tight": 0.05, "split": 0.15, "spread": 0.70, "heavy": 0.10},
    },
    "six_shooter": {
        "label": "Six Shooter",
        "description": "Phase offense built around the 6-down structure. Run-heavy setup on downs 1-4, then pull the trigger in Kick Mode.",
        "weights": {
            "dive_option": 0.13,
            "power": 0.11,
            "sweep_option": 0.06,
            "speed_option": 0.04,
            "counter": 0.05,
            "draw": 0.05,
            "viper_jet": 0.03,
            "lateral_spread": 0.04,
            "kick_pass": 0.20,
            "trick_play": 0.03,
            "snap_kick": 0.13,
            "field_goal": 0.08,
            "punt": 0.04,
        },
        "weights_kick_mode": {
            "dive_option": 0.08, "power": 0.06, "sweep_option": 0.01,
            "speed_option": 0.04, "counter": 0.02, "draw": 0.05,
            "viper_jet": 0.02, "lateral_spread": 0.02, "kick_pass": 0.15,
            "trick_play": 0.02, "snap_kick": 0.35, "field_goal": 0.20, "punt": 0.02,
        },
        "tempo": 0.50,
        "lateral_risk": 0.6,
        "kick_rate": 0.25,
        "option_rate": 0.45,
        "run_bonus": 0.05,
        "fatigue_resistance": 0.06,
        "kick_accuracy_bonus": 0.06,
        "explosive_lateral_bonus": 0.0,
        "option_read_bonus": 0.04,
        "broken_play_bonus": 0.0,
        "pindown_bonus": 0.04,
        "run_vs_lateral": 0.70,
        "early_down_aggression": 0.75,
        "early_down_run_rate": 0.80,
        "red_zone_run_pct": 0.80,
        "kick_mode_aggression": 0.85,
        "snap_kick_aggression": 1.6,
        "phase_shift": True,
        "kick_pass_weights": {
            "quick_kick": 0.50, "territory": 0.30, "bomb": 0.05, "kick_lateral": 0.15,
        },
        "kick_pass_weights_kick_mode": {
            "quick_kick": 0.60, "territory": 0.20, "bomb": 0.0, "kick_lateral": 0.20,
        },
        "formation_weights": {"tight": 0.25, "split": 0.30, "spread": 0.20, "heavy": 0.25},
    },
    "quick_strike": {
        "label": "Quick Strike",
        "description": "Transition offense. Score in 2-4 plays off turnovers and bonus possessions. Fast, vertical, ruthless.",
        "weights": {
            "dive_option": 0.04,
            "power": 0.03,
            "sweep_option": 0.06,
            "speed_option": 0.08,
            "counter": 0.04,
            "draw": 0.05,
            "viper_jet": 0.06,
            "lateral_spread": 0.10,
            "kick_pass": 0.32,
            "trick_play": 0.05,
            "snap_kick": 0.08,
            "field_goal": 0.04,
            "punt": 0.03,
        },
        "tempo": 0.75,
        "lateral_risk": 1.0,
        "kick_rate": 0.25,
        "option_rate": 0.35,
        "run_bonus": 0.0,
        "fatigue_resistance": 0.0,
        "kick_accuracy_bonus": 0.0,
        "explosive_lateral_bonus": 0.06,
        "option_read_bonus": 0.03,
        "broken_play_bonus": 0.06,
        "pindown_bonus": 0.0,
        "run_vs_lateral": 0.40,
        "early_down_aggression": 0.90,
        "red_zone_run_pct": 0.55,
        "kick_mode_aggression": 0.45,
        "transition_yards_bonus": 0.12,
        "bonus_possession_aggression": 1.4,
        "short_drive_efficiency": 0.08,
        "kick_pass_weights": {
            "quick_kick": 0.20, "territory": 0.35, "bomb": 0.30, "kick_lateral": 0.15,
        },
        "formation_weights": {"tight": 0.10, "split": 0.25, "spread": 0.55, "heavy": 0.10},
    },
    "mousetrap": {
        "label": "Mousetrap",
        "description": "Bait and switch. Feed the DC predictable looks, let them solve it, then punish the over-adjustment.",
        "weights": {
            "dive_option": 0.06,
            "power": 0.05,
            "sweep_option": 0.06,
            "speed_option": 0.06,
            "counter": 0.08,
            "draw": 0.07,
            "viper_jet": 0.04,
            "lateral_spread": 0.10,
            "kick_pass": 0.26,
            "trick_play": 0.06,
            "snap_kick": 0.08,
            "field_goal": 0.04,
            "punt": 0.03,
        },
        "weights_bait": {
            "dive_option": 0.18, "power": 0.16, "sweep_option": 0.08,
            "speed_option": 0.04, "counter": 0.03, "draw": 0.03,
            "viper_jet": 0.02, "lateral_spread": 0.04, "kick_pass": 0.20,
            "trick_play": 0.02, "snap_kick": 0.10, "field_goal": 0.06, "punt": 0.04,
        },
        "tempo": 0.55,
        "lateral_risk": 0.9,
        "kick_rate": 0.20,
        "option_rate": 0.40,
        "run_bonus": 0.03,
        "fatigue_resistance": 0.03,
        "kick_accuracy_bonus": 0.03,
        "explosive_lateral_bonus": 0.05,
        "option_read_bonus": 0.06,
        "broken_play_bonus": 0.06,
        "pindown_bonus": 0.02,
        "run_vs_lateral": 0.50,
        "early_down_aggression": 0.65,
        "red_zone_run_pct": 0.65,
        "kick_mode_aggression": 0.45,
        "bait_phase": True,
        "bait_phase_plays": 8,
        "adaptation_exploit_bonus": 0.10,
        "counter_tendency_bonus": 0.08,
        "kick_pass_weights": {
            "quick_kick": 0.30, "territory": 0.35, "bomb": 0.15, "kick_lateral": 0.20,
        },
        "kick_pass_weights_bait": {
            "quick_kick": 0.75, "territory": 0.20, "bomb": 0.0, "kick_lateral": 0.05,
        },
        "formation_weights": {"tight": 0.20, "split": 0.35, "spread": 0.25, "heavy": 0.20},
    },
    "mismatch": {
        "label": "Mismatch",
        "description": "Matchup hunting. Read the defense, find the weak link, attack it relentlessly with the Viper.",
        "weights": {
            "dive_option": 0.06,
            "power": 0.04,
            "sweep_option": 0.08,
            "speed_option": 0.07,
            "counter": 0.05,
            "draw": 0.04,
            "viper_jet": 0.10,
            "lateral_spread": 0.08,
            "kick_pass": 0.30,
            "trick_play": 0.04,
            "snap_kick": 0.06,
            "field_goal": 0.04,
            "punt": 0.03,
        },
        "tempo": 0.60,
        "lateral_risk": 0.9,
        "kick_rate": 0.22,
        "option_rate": 0.50,
        "run_bonus": 0.02,
        "fatigue_resistance": 0.02,
        "kick_accuracy_bonus": 0.0,
        "explosive_lateral_bonus": 0.04,
        "option_read_bonus": 0.08,
        "broken_play_bonus": 0.04,
        "pindown_bonus": 0.0,
        "run_vs_lateral": 0.45,
        "early_down_aggression": 0.75,
        "red_zone_run_pct": 0.65,
        "kick_mode_aggression": 0.40,
        "viper_touch_rate": 0.40,
        "matchup_exploit_bonus": 0.10,
        "pre_snap_read_bonus": 0.08,
        "personnel_grouping_shifts": True,
        "kick_pass_weights": {
            "quick_kick": 0.25, "territory": 0.40, "bomb": 0.10, "kick_lateral": 0.25,
        },
        "formation_weights": {"tight": 0.15, "split": 0.35, "spread": 0.40, "heavy": 0.10},
    },
    "ironclad": {
        "label": "Ironclad",
        "description": "Iowa football as Viperball. Suffocating grind, maximum clock burn, win 15-12. Boring and beautiful.",
        "weights": {
            "dive_option": 0.16,
            "power": 0.15,
            "sweep_option": 0.05,
            "speed_option": 0.02,
            "counter": 0.03,
            "draw": 0.04,
            "viper_jet": 0.01,
            "lateral_spread": 0.02,
            "kick_pass": 0.16,
            "trick_play": 0.01,
            "snap_kick": 0.12,
            "field_goal": 0.14,
            "punt": 0.08,
        },
        "tempo": 0.15,
        "lateral_risk": 0.4,
        "kick_rate": 0.15,
        "option_rate": 0.25,
        "run_bonus": 0.08,
        "fatigue_resistance": 0.10,
        "kick_accuracy_bonus": 0.06,
        "explosive_lateral_bonus": 0.0,
        "option_read_bonus": 0.0,
        "broken_play_bonus": 0.0,
        "pindown_bonus": 0.06,
        "run_vs_lateral": 0.90,
        "early_down_aggression": 0.40,
        "red_zone_run_pct": 0.90,
        "kick_mode_aggression": 0.70,
        "snap_kick_aggression": 1.4,
        "clock_burn_multiplier": 1.44,
        "punt_aggression": 1.3,
        "field_position_priority": 0.90,
        "turnover_aversion": 0.95,
        "kick_pass_weights": {
            "quick_kick": 0.85, "territory": 0.15, "bomb": 0.0, "kick_lateral": 0.0,
        },
        "formation_weights": {"tight": 0.35, "split": 0.15, "spread": 0.05, "heavy": 0.45},
    },
}

# OFF-PHIL-01: how willing each offense is to go for it on late downs
# (0.5 is the shared default). Ground Control sets its own above.
_STYLE_GO_FOR_IT = {
    "chain_gang": 0.75, "stampede": 0.65, "shock_and_awe": 0.65, "quick_strike": 0.6,
    "lateral_spread": 0.6, "slick_n_slide": 0.6, "mismatch": 0.55, "ghost": 0.55,
    "east_coast": 0.5, "balanced": 0.5, "mousetrap": 0.5,
    "ball_control": 0.35, "six_shooter": 0.35, "boot_raid": 0.3, "ironclad": 0.2,
}
for _name, _g in _STYLE_GO_FOR_IT.items():
    if _name in OFFENSE_STYLES:
        OFFENSE_STYLES[_name].setdefault("go_for_it", _g)


STYLE_MIGRATION = {
    "power_option": "ground_control",
    "ground_pound": "ground_control",
    "territorial": "boot_raid",
    "option_spread": "ghost",
    "rouge_hunt": "stampede",
    "triple_threat": "slick_n_slide",
}

# Migration map: old 5 defense styles → new 8 schemes
DEFENSE_STYLE_MIGRATION = {
    "base_defense": "swarm",
    "pressure_defense": "blitz_pack",
    "contain_defense": "shadow",
    "run_stop_defense": "fortress",
    "coverage_defense": "lockdown",
}

# ========================================
# OFFENSE vs DEFENSE MATCHUP MATRIX
# ========================================
# Each entry is a multiplier applied to overall defensive effectiveness.
# < 1.0 = defense has advantage (reduces offensive output)
# > 1.0 = offense has advantage (boosts offensive output)
# 1.0 = neutral matchup
#
# This creates rock/paper/scissors dynamics — no single defense is best,
# and a smart DC can exploit an opponent's offensive tendencies.
OFFENSE_VS_DEFENSE_MATCHUP = {
    # ── CALIBRATION: flat multipliers reduced to 50% of original deviation ──
    # Personnel weights now carry the style-specific differentiation at full
    # strength, so these matchup multipliers are halved toward 1.0:
    #   new_value = 1.0 + (old_value - 1.0) * 0.5
    #
    # Swarm crushes lateral-heavy offenses but kick pass carves its zones
    ("ground_control", "swarm"): 0.975,
    ("lateral_spread", "swarm"): 0.91,
    ("boot_raid", "swarm"): 1.06,
    ("ball_control", "swarm"): 0.99,
    ("ghost", "swarm"): 0.95,
    ("stampede", "swarm"): 0.94,
    ("chain_gang", "swarm"): 0.89,
    ("slick_n_slide", "swarm"): 0.975,
    ("balanced", "swarm"): 0.975,
    # Blitz Pack pressures everything but counters/draws exploit vacated gaps
    ("ground_control", "blitz_pack"): 0.94,
    ("lateral_spread", "blitz_pack"): 1.04,
    ("boot_raid", "blitz_pack"): 0.95,
    ("ball_control", "blitz_pack"): 0.925,
    ("ghost", "blitz_pack"): 1.075,
    ("stampede", "blitz_pack"): 1.025,
    ("chain_gang", "blitz_pack"): 1.05,
    ("slick_n_slide", "blitz_pack"): 1.05,
    ("balanced", "blitz_pack"): 1.00,
    # Shadow shuts down viper-based schemes but power run eats it alive
    ("ground_control", "shadow"): 1.06,
    ("lateral_spread", "shadow"): 0.95,
    ("boot_raid", "shadow"): 0.975,
    ("ball_control", "shadow"): 1.04,
    ("ghost", "shadow"): 0.90,
    ("stampede", "shadow"): 1.05,
    ("chain_gang", "shadow"): 0.94,
    ("slick_n_slide", "shadow"): 0.96,
    ("balanced", "shadow"): 0.99,
    # Fortress walls off the run game but lateral/kick pass go around
    ("ground_control", "fortress"): 0.89,
    ("lateral_spread", "fortress"): 1.075,
    ("boot_raid", "fortress"): 1.09,
    ("ball_control", "fortress"): 0.91,
    ("ghost", "fortress"): 1.025,
    ("stampede", "fortress"): 0.925,
    ("chain_gang", "fortress"): 1.10,
    ("slick_n_slide", "fortress"): 1.00,
    ("balanced", "fortress"): 1.01,
    # Predator gambles — great vs predictable offenses, burned by chaos
    ("ground_control", "predator"): 0.95,
    ("lateral_spread", "predator"): 0.975,
    ("boot_raid", "predator"): 0.94,
    ("ball_control", "predator"): 0.925,
    ("ghost", "predator"): 1.05,
    ("stampede", "predator"): 1.04,
    ("chain_gang", "predator"): 1.025,
    ("slick_n_slide", "predator"): 1.025,
    ("balanced", "predator"): 0.975,
    # Drift bends but doesn't break — dies to patient ball control
    ("ground_control", "drift"): 1.025,
    ("lateral_spread", "drift"): 0.96,
    ("boot_raid", "drift"): 0.94,
    ("ball_control", "drift"): 1.075,
    ("ghost", "drift"): 0.975,
    ("stampede", "drift"): 1.05,
    ("chain_gang", "drift"): 0.95,
    ("slick_n_slide", "drift"): 0.975,
    ("balanced", "drift"): 0.99,
    # Chaos wrecks predictable teams, but experienced/balanced offenses adapt
    ("ground_control", "chaos"): 0.94,
    ("lateral_spread", "chaos"): 0.975,
    ("boot_raid", "chaos"): 0.95,
    ("ball_control", "chaos"): 0.96,
    ("ghost", "chaos"): 1.025,
    ("stampede", "chaos"): 0.96,
    ("chain_gang", "chaos"): 0.99,
    ("slick_n_slide", "chaos"): 1.01,
    ("balanced", "chaos"): 1.04,
    # Lockdown denies kick pass but ground game bulldozes the light box
    ("ground_control", "lockdown"): 1.075,
    ("lateral_spread", "lockdown"): 0.96,
    ("boot_raid", "lockdown"): 0.90,
    ("ball_control", "lockdown"): 1.05,
    ("ghost", "lockdown"): 0.975,
    ("stampede", "lockdown"): 1.06,
    ("chain_gang", "lockdown"): 0.95,
    ("slick_n_slide", "lockdown"): 0.95,
    ("balanced", "lockdown"): 0.975,
    # East Coast — rhythm passing eats zone but blitz pressure kills it
    ("east_coast", "swarm"): 1.04,
    ("east_coast", "blitz_pack"): 0.91,    # HARD COUNTER (was 0.82)
    ("east_coast", "shadow"): 1.025,
    ("east_coast", "fortress"): 1.075,
    ("east_coast", "predator"): 0.925,
    ("east_coast", "drift"): 1.05,
    ("east_coast", "chaos"): 0.96,
    ("east_coast", "lockdown"): 0.95,
    # Shock & Awe — volume bombing shreds soft coverage, lockdown smothers it
    ("shock_and_awe", "swarm"): 1.025,
    ("shock_and_awe", "blitz_pack"): 1.06,
    ("shock_and_awe", "shadow"): 0.925,
    ("shock_and_awe", "fortress"): 1.09,
    ("shock_and_awe", "predator"): 1.025,
    ("shock_and_awe", "drift"): 0.94,
    ("shock_and_awe", "chaos"): 0.975,
    ("shock_and_awe", "lockdown"): 0.89,    # HARD COUNTER (was 0.78)
    # Six Shooter — patient phase game; fortress stops the run, drift lets phases develop
    ("six_shooter", "swarm"): 0.975,
    ("six_shooter", "blitz_pack"): 0.95,
    ("six_shooter", "shadow"): 1.025,
    ("six_shooter", "fortress"): 0.925,
    ("six_shooter", "predator"): 0.94,
    ("six_shooter", "drift"): 1.05,
    ("six_shooter", "chaos"): 0.96,
    ("six_shooter", "lockdown"): 1.06,    # coverage wasted early, snap kicks late
    # Quick Strike — explosive transition scoring; drift/lockdown deny the big play
    ("quick_strike", "swarm"): 1.025,
    ("quick_strike", "blitz_pack"): 1.06,
    ("quick_strike", "shadow"): 0.95,
    ("quick_strike", "fortress"): 1.04,
    ("quick_strike", "predator"): 0.96,
    ("quick_strike", "drift"): 0.925,
    ("quick_strike", "chaos"): 1.025,
    ("quick_strike", "lockdown"): 0.91,    # HARD COUNTER — coverage smothers quick passing
    # Mousetrap — exploits defenses that commit; drift/chaos don't bite on bait
    ("mousetrap", "swarm"): 1.025,
    ("mousetrap", "blitz_pack"): 0.975,
    ("mousetrap", "shadow"): 1.04,
    ("mousetrap", "fortress"): 0.96,
    ("mousetrap", "predator"): 1.06,     # predator gambles hard, gets trapped
    ("mousetrap", "drift"): 0.95,
    ("mousetrap", "chaos"): 0.975,
    ("mousetrap", "lockdown"): 1.025,
    # Mismatch — hunts weak links; shadow man-coverage negates matchup hunting
    ("mismatch", "swarm"): 1.04,
    ("mismatch", "blitz_pack"): 1.025,
    ("mismatch", "shadow"): 0.90,         # HARD COUNTER — man coverage = no mismatch
    ("mismatch", "fortress"): 1.05,
    ("mismatch", "predator"): 1.025,
    ("mismatch", "drift"): 0.96,
    ("mismatch", "chaos"): 1.00,
    ("mismatch", "lockdown"): 0.94,
    # Ironclad — Iowa grind; fortress is built for this, lockdown wastes coverage on a run team
    ("ironclad", "swarm"): 0.96,
    ("ironclad", "blitz_pack"): 0.96,
    ("ironclad", "shadow"): 1.05,
    ("ironclad", "fortress"): 0.90,       # HARD COUNTER — fortress built to stop the grind
    ("ironclad", "predator"): 0.94,
    ("ironclad", "drift"): 1.06,
    ("ironclad", "chaos"): 0.95,
    ("ironclad", "lockdown"): 1.08,       # coverage completely wasted
}

# ── Formation × Defense Matchup Matrix ──
# Multiplicative layer that stacks with OFFENSE_VS_DEFENSE_MATCHUP.
# > 1.0 = formation has advantage, < 1.0 = defense has advantage.
# DEF-12: the two new schemes. Keeper Hunt is a little better than its
# numbers against the kick first offenses; Rotation is neutral.
for _off in OFFENSE_STYLES:
    OFFENSE_VS_DEFENSE_MATCHUP.setdefault(
        (_off, "keeper_hunt"),
        0.95 if _off in ("boot_raid", "six_shooter", "ball_control", "ironclad") else 1.0)
    OFFENSE_VS_DEFENSE_MATCHUP.setdefault((_off, "rotation"), 1.0)

FORMATION_VS_DEFENSE = {
    # --- Tight: power interior, weak to pressure/blitz ---
    ("tight", "swarm"):       1.00,
    ("tight", "blitz_pack"):  0.92,  # Pressure into condensed space
    ("tight", "shadow"):      1.02,  # Shadow plays edges, Tight works inside
    ("tight", "fortress"):    0.94,  # Fortress built for exactly this
    ("tight", "predator"):    0.96,  # Predator gambles, Tight is sturdy
    ("tight", "drift"):       1.05,  # Drift bends, Tight pushes
    ("tight", "chaos"):       0.98,  # Chaos causes confusion in tight spaces
    ("tight", "lockdown"):    1.10,  # Coverage is wasted — nobody is running routes
    # --- Split: neutral baseline ---
    ("split", "swarm"):       1.00,
    ("split", "blitz_pack"):  1.00,
    ("split", "shadow"):      1.00,
    ("split", "fortress"):    1.02,  # Split can go either way
    ("split", "predator"):    1.00,
    ("split", "drift"):       1.00,
    ("split", "chaos"):       0.98,  # Slight chaos disadvantage
    ("split", "lockdown"):    0.98,  # Slight coverage advantage
    # --- Spread: aerial advantage, sack vulnerability ---
    ("spread", "swarm"):      1.03,  # Swarm can't cover everything
    ("spread", "blitz_pack"): 1.08,  # Pressure leaves receivers open (but sacks go up)
    ("spread", "shadow"):     0.95,  # Shadow tracks man-to-man in space
    ("spread", "fortress"):   1.12,  # Fortress defending ghosts in Spread
    ("spread", "predator"):   1.05,  # Predator gambles, Spread punishes
    ("spread", "drift"):      0.92,  # Drift sits in zones, reads the Spread
    ("spread", "chaos"):      1.02,  # Chaos struggles with 4-wide
    ("spread", "lockdown"):   0.85,  # Coverage blankets all 4 receivers
    # --- Heavy: smashmouth, terrible at passing ---
    ("heavy", "swarm"):       1.02,  # Physical mismatch
    ("heavy", "blitz_pack"):  0.95,  # Pressure gets blown up by extra blockers
    ("heavy", "shadow"):      1.05,  # Shadow can't handle the interior push
    ("heavy", "fortress"):    0.92,  # Fortress is ready for this
    ("heavy", "predator"):    1.08,  # Predator out-physicaled
    ("heavy", "drift"):       1.05,  # Drift bends to the power
    ("heavy", "chaos"):       1.00,  # Even matchup
    ("heavy", "lockdown"):    1.12,  # Coverage is useless — no one to cover
}

for _form in sorted({f for f, _ in FORMATION_VS_DEFENSE}):
    FORMATION_VS_DEFENSE.setdefault((_form, "keeper_hunt"), 1.00)
    FORMATION_VS_DEFENSE.setdefault((_form, "rotation"), 1.00)

# ========================================
# DEFENSIVE ARCHETYPES
# ========================================
# Each defensive style modifies play outcomes through:
# - Run yardage multipliers
# - Lateral success rates
# - Fumble probability
# - Explosive play suppression
# - Kick accuracy effects
# - Turnover generation

DEFENSE_STYLES = {
    # ================================================================
    # SWARM DEFENSE — Tampa 2 analog
    # Everyone flows to the ball. Zone responsibility, rally to contact.
    # Elite vs laterals (multiple defenders converge on each handoff).
    # Vulnerable to kick pass down the seam (gaps between zone drops).
    # ================================================================
    "swarm": {
        "label": "Swarm Defense",
        "description": "Zone-based rally defense. Everyone flows to the ball — elite vs laterals, vulnerable to kick pass seams.",
        "play_family_modifiers": {
            "dive_option": 0.88,
            "speed_option": 0.85,
            "sweep_option": 0.82,
            "power": 0.90,
            "counter": 0.80,
            "draw": 0.90,
            "viper_jet": 0.78,
            "lateral_spread": 0.55,
            "kick_pass": 1.15,
            "trick_play": 0.75,
        },
        "read_success_rate": 0.40,
        "pressure_factor": 0.35,
        "turnover_bonus": 0.15,
        "explosive_suppression": 0.70,
        "kick_suppression": 0.95,
        "kick_pass_coverage": 0.06,
        "pindown_defense": 0.95,
        "fatigue_resistance": 0.06,
        "gameplan_bias": {
            "dive_option": 0.03,
            "speed_option": 0.05,
            "sweep_option": 0.05,
            "power": 0.03,
            "counter": 0.06,
            "draw": 0.03,
            "viper_jet": 0.08,
            "lateral_spread": 0.12,
            "kick_pass": 0.02,
            "trick_play": 0.08,
        },
        "personnel_weights": {
            "tackling": 0.30, "speed": 0.30, "awareness": 0.25, "agility": 0.15,
        },
        "situational": {
            "red_zone_read_boost": 0.10,
            "short_yardage_modifier": 0.90,
            "long_yardage_modifier": 1.10,
            "trailing_aggression": 0.05,
            "leading_conserve": 0.08,
        },
    },

    # ================================================================
    # BLITZ PACK — 46 Defense analog
    # Relentless pressure. Send extra rushers on every play.
    # Great at TFLs and forcing fumbles in the backfield.
    # Burned by counters, draws, and trick plays that exploit vacated gaps.
    # ================================================================
    "blitz_pack": {
        "label": "Blitz Pack",
        "description": "Relentless pressure — extra rushers every play. Elite TFLs, but counters and draws carve empty gaps.",
        "play_family_modifiers": {
            "dive_option": 0.80,
            "speed_option": 0.70,
            "sweep_option": 0.78,
            "power": 0.75,
            "counter": 1.20,
            "draw": 1.25,
            "viper_jet": 0.72,
            "lateral_spread": 1.15,
            "kick_pass": 0.82,
            "trick_play": 1.20,
        },
        "read_success_rate": 0.45,
        "pressure_factor": 1.10,
        "turnover_bonus": 0.25,
        "explosive_suppression": 1.15,
        "kick_suppression": 1.05,
        "kick_pass_coverage": 0.04,
        "pindown_defense": 0.90,
        "fatigue_resistance": -0.06,
        "gameplan_bias": {
            "dive_option": 0.06,
            "speed_option": 0.10,
            "sweep_option": 0.06,
            "power": 0.06,
            "counter": 0.02,
            "draw": 0.01,
            "viper_jet": 0.08,
            "lateral_spread": 0.08,
            "kick_pass": 0.05,
            "trick_play": 0.02,
        },
        "personnel_weights": {
            "speed": 0.35, "tackling": 0.30, "power": 0.25, "agility": 0.10,
        },
        "situational": {
            "red_zone_read_boost": 0.08,
            "short_yardage_modifier": 0.80,
            "long_yardage_modifier": 1.20,
            "trailing_aggression": 0.12,
            "leading_conserve": 0.00,
        },
    },

    # ================================================================
    # SHADOW DEFENSE — Spy / Mirror analog
    # Assigns a defender to shadow the Viper at all times.
    # Shuts down viper_jet and ghost-style misdirection.
    # Vulnerable to straight-ahead power run game (one less box defender).
    # ================================================================
    "shadow": {
        "label": "Shadow Defense",
        "description": "Assigns a defender to mirror the Viper. Shuts down jet sweeps and ghost schemes, but power runs exploit the undermanned box.",
        "play_family_modifiers": {
            "dive_option": 1.10,
            "speed_option": 0.85,
            "sweep_option": 0.95,
            "power": 1.12,
            "counter": 0.80,
            "draw": 1.00,
            "viper_jet": 0.55,
            "lateral_spread": 0.85,
            "kick_pass": 0.90,
            "trick_play": 0.65,
        },
        "read_success_rate": 0.42,
        "pressure_factor": 0.40,
        "turnover_bonus": 0.18,
        "explosive_suppression": 0.72,
        "kick_suppression": 0.95,
        "kick_pass_coverage": 0.12,
        "pindown_defense": 1.00,
        "fatigue_resistance": 0.02,
        "gameplan_bias": {
            "dive_option": 0.02,
            "speed_option": 0.05,
            "sweep_option": 0.03,
            "power": 0.02,
            "counter": 0.06,
            "draw": 0.03,
            "viper_jet": 0.15,
            "lateral_spread": 0.06,
            "kick_pass": 0.05,
            "trick_play": 0.10,
        },
        "personnel_weights": {
            "awareness": 0.35, "speed": 0.30, "agility": 0.20, "tackling": 0.15,
        },
        "situational": {
            "red_zone_read_boost": 0.06,
            "short_yardage_modifier": 1.08,
            "long_yardage_modifier": 0.92,
            "trailing_aggression": 0.04,
            "leading_conserve": 0.06,
        },
    },

    # ================================================================
    # FORTRESS — Goal Line / Box-Stacking analog
    # Loads the box with bodies. Dominates inside runs and short yardage.
    # Gets carved by kick pass and laterals that stretch outside.
    # ================================================================
    "fortress": {
        "label": "Fortress",
        "description": "Stack the box, own the line of scrimmage. Dominates inside runs — but kick pass and laterals stretch the vacated edges.",
        "play_family_modifiers": {
            "dive_option": 0.58,
            "speed_option": 0.72,
            "sweep_option": 0.68,
            "power": 0.62,
            "counter": 0.75,
            "draw": 0.78,
            "viper_jet": 0.80,
            "lateral_spread": 1.18,
            "kick_pass": 1.20,
            "trick_play": 1.25,
        },
        "read_success_rate": 0.45,
        "pressure_factor": 0.35,
        "turnover_bonus": 0.12,
        "explosive_suppression": 0.75,
        "kick_suppression": 1.00,
        "kick_pass_coverage": 0.03,
        "pindown_defense": 1.00,
        "fatigue_resistance": 0.03,
        "gameplan_bias": {
            "dive_option": 0.12,
            "speed_option": 0.10,
            "sweep_option": 0.10,
            "power": 0.10,
            "counter": 0.06,
            "draw": 0.05,
            "viper_jet": 0.05,
            "lateral_spread": 0.00,
            "kick_pass": 0.00,
            "trick_play": 0.00,
        },
        "personnel_weights": {
            "tackling": 0.35, "power": 0.30, "awareness": 0.20, "speed": 0.15,
        },
        "situational": {
            "red_zone_read_boost": 0.12,
            "short_yardage_modifier": 0.70,
            "long_yardage_modifier": 1.25,
            "trailing_aggression": 0.02,
            "leading_conserve": 0.10,
        },
    },

    # ================================================================
    # PREDATOR — Aggressive man coverage / Turnover-hunting analog
    # Gambles for interceptions on kick pass. Creates turnovers constantly.
    # High risk: when the gamble fails, gives up explosives.
    # ================================================================
    "predator": {
        "label": "Predator Defense",
        "description": "Gamble for turnovers — jump kick pass routes, force fumbles. When you guess right, it's a takeaway. When wrong, it's a touchdown.",
        "play_family_modifiers": {
            "dive_option": 0.92,
            "speed_option": 0.88,
            "sweep_option": 0.90,
            "power": 0.95,
            "counter": 1.08,
            "draw": 1.05,
            "viper_jet": 0.85,
            "lateral_spread": 0.92,
            "kick_pass": 0.78,
            "trick_play": 0.80,
        },
        "read_success_rate": 0.48,
        "pressure_factor": 0.60,
        "turnover_bonus": 0.28,
        "explosive_suppression": 1.20,
        "kick_suppression": 0.88,
        "kick_pass_coverage": 0.18,
        "pindown_defense": 0.90,
        "fatigue_resistance": 0.00,
        "gameplan_bias": {
            "dive_option": 0.04,
            "speed_option": 0.06,
            "sweep_option": 0.04,
            "power": 0.03,
            "counter": 0.03,
            "draw": 0.03,
            "viper_jet": 0.06,
            "lateral_spread": 0.06,
            "kick_pass": 0.10,
            "trick_play": 0.08,
        },
        "personnel_weights": {
            "awareness": 0.35, "speed": 0.25, "hands": 0.25, "agility": 0.15,
        },
        "situational": {
            "red_zone_read_boost": 0.05,
            "short_yardage_modifier": 0.95,
            "long_yardage_modifier": 0.90,
            "trailing_aggression": 0.10,
            "leading_conserve": 0.05,
        },
    },

    # ================================================================
    # DRIFT — Cover 3 / Soft Zone analog
    # Prevent explosives at all costs. Bend but don't break.
    # Gives up short yardage consistently — death by a thousand cuts.
    # ================================================================
    "drift": {
        "label": "Drift Defense",
        "description": "Soft zone — bend don't break. Prevents explosives and big plays, but gives up 4-5 yards on every carry. Death by paper cuts.",
        "play_family_modifiers": {
            "dive_option": 1.05,
            "speed_option": 1.00,
            "sweep_option": 1.02,
            "power": 1.05,
            "counter": 1.00,
            "draw": 1.00,
            "viper_jet": 0.95,
            "lateral_spread": 0.88,
            "kick_pass": 0.82,
            "trick_play": 0.90,
        },
        "read_success_rate": 0.38,
        "pressure_factor": 0.20,
        "turnover_bonus": 0.08,
        "explosive_suppression": 0.55,
        "kick_suppression": 0.90,
        "kick_pass_coverage": 0.14,
        "pindown_defense": 0.85,
        "fatigue_resistance": 0.08,
        "gameplan_bias": {
            "dive_option": 0.02,
            "speed_option": 0.02,
            "sweep_option": 0.02,
            "power": 0.02,
            "counter": 0.03,
            "draw": 0.03,
            "viper_jet": 0.04,
            "lateral_spread": 0.05,
            "kick_pass": 0.06,
            "trick_play": 0.04,
        },
        "personnel_weights": {
            "awareness": 0.30, "tackling": 0.25, "speed": 0.25, "agility": 0.20,
        },
        "situational": {
            "red_zone_read_boost": 0.08,
            "short_yardage_modifier": 1.10,
            "long_yardage_modifier": 0.80,
            "trailing_aggression": 0.00,
            "leading_conserve": 0.12,
        },
    },

    # ================================================================
    # CHAOS DEFENSE — Go-Go / Disguise analog
    # Stunts, line shifts, pre-snap disguises every play.
    # Messes up the offense's blocking assignments and pre-snap reads.
    # High variance: sometimes dominates, sometimes gives up huge plays.
    # ================================================================
    "chaos": {
        "label": "Chaos Defense",
        "description": "Stunts, disguises, and line shifts every snap. Wrecks blocking assignments — but when the offense adjusts, it's wide open.",
        "play_family_modifiers": {
            "dive_option": 0.82,
            "speed_option": 0.80,
            "sweep_option": 0.78,
            "power": 0.85,
            "counter": 0.88,
            "draw": 1.10,
            "viper_jet": 0.80,
            "lateral_spread": 0.90,
            "kick_pass": 0.90,
            "trick_play": 0.85,
        },
        "read_success_rate": 0.42,
        "pressure_factor": 0.70,
        "turnover_bonus": 0.18,
        "explosive_suppression": 1.10,
        "kick_suppression": 1.00,
        "kick_pass_coverage": 0.08,
        "pindown_defense": 0.95,
        "fatigue_resistance": -0.03,
        "gameplan_bias": {
            "dive_option": 0.05,
            "speed_option": 0.06,
            "sweep_option": 0.06,
            "power": 0.05,
            "counter": 0.04,
            "draw": 0.02,
            "viper_jet": 0.06,
            "lateral_spread": 0.06,
            "kick_pass": 0.05,
            "trick_play": 0.06,
        },
        "personnel_weights": {
            "agility": 0.30, "speed": 0.30, "awareness": 0.25, "tackling": 0.15,
        },
        "situational": {
            "red_zone_read_boost": 0.06,
            "short_yardage_modifier": 0.85,
            "long_yardage_modifier": 1.05,
            "trailing_aggression": 0.15,
            "leading_conserve": 0.00,
        },
    },

    # ================================================================
    # LOCKDOWN — Shutdown Coverage analog
    # Best kick pass defense in the game. Blankets receivers, denies completions.
    # Worst vs power run game — light boxes get bulldozed.
    # Forces the offense to grind on the ground.
    # ================================================================
    "lockdown": {
        "label": "Lockdown",
        "description": "Shutdown kick pass coverage — blankets receivers and denies completions. Forces you to grind on the ground through heavy boxes.",
        "play_family_modifiers": {
            "dive_option": 1.10,
            "speed_option": 1.05,
            "sweep_option": 1.05,
            "power": 1.15,
            "counter": 1.08,
            "draw": 1.05,
            "viper_jet": 0.88,
            "lateral_spread": 0.85,
            "kick_pass": 0.60,
            "trick_play": 0.85,
        },
        "read_success_rate": 0.38,
        "pressure_factor": 0.30,
        "turnover_bonus": 0.22,
        "explosive_suppression": 0.78,
        "kick_suppression": 0.80,
        "kick_pass_coverage": 0.22,
        "pindown_defense": 0.80,
        "fatigue_resistance": 0.04,
        "gameplan_bias": {
            "dive_option": 0.00,
            "speed_option": 0.00,
            "sweep_option": 0.00,
            "power": 0.00,
            "counter": 0.02,
            "draw": 0.02,
            "viper_jet": 0.04,
            "lateral_spread": 0.04,
            "kick_pass": 0.12,
            "trick_play": 0.04,
        },
        "personnel_weights": {
            "awareness": 0.30, "speed": 0.30, "hands": 0.20, "tackling": 0.20,
        },
        "situational": {
            "red_zone_read_boost": 0.10,
            "short_yardage_modifier": 1.12,
            "long_yardage_modifier": 0.85,
            "trailing_aggression": 0.02,
            "leading_conserve": 0.10,
        },
    },

    # ================================================================
    # KEEPER HUNT — kick pressure (DEF-12)
    # Built against kick first teams. Sends rushers at every snap kick
    # and place kick: more blocks, rushed and deflected kicks, bells off
    # loose balls. Commits rushers, so it gives up conversions and draws
    # roughing fouls; "take the five" stops being automatic.
    # ================================================================
    "keeper_hunt": {
        "label": "Keeper Hunt",
        "description": "Pressure every kick: more blocks, rushed kicks and loose ball bells. The rushers it commits give up conversions and draw fouls.",
        "play_family_modifiers": {
            "dive_option": 0.91,
            "speed_option": 0.86,
            "sweep_option": 0.87,
            "power": 0.92,
            "counter": 0.95,
            "draw": 1.02,
            "viper_jet": 0.79,
            "lateral_spread": 0.91,
            "kick_pass": 0.90,
            "trick_play": 0.91,
        },
        "read_success_rate": 0.38,
        "pressure_factor": 0.90,
        "turnover_bonus": 0.20,
        "explosive_suppression": 1.02,
        "kick_suppression": 0.80,
        "kick_pass_coverage": 0.06,
        "pindown_defense": 0.95,
        "fatigue_resistance": 0.04,
        "gameplan_bias": {
            "dive_option": 0.02, "speed_option": 0.02, "sweep_option": 0.02,
            "power": 0.02, "counter": 0.02, "draw": 0.02, "viper_jet": 0.02,
            "lateral_spread": 0.02, "kick_pass": 0.04, "trick_play": 0.02,
        },
        "personnel_weights": {
            "speed": 0.35, "agility": 0.25, "tackling": 0.20, "awareness": 0.20,
        },
        "situational": {
            "red_zone_read_boost": 0.06,
            "short_yardage_modifier": 1.12,
            "long_yardage_modifier": 0.95,
            "trailing_aggression": 0.08,
            "leading_conserve": 0.04,
        },
    },

    # ================================================================
    # ROTATION — tempo counter (DEF-12)
    # Substitutes aggressively. Defenders stay fresh, so tempo offenses
    # and long drives wear it down less and it holds up late. The price is
    # continuity: no one star plays every snap, so it is a little softer
    # play to play.
    # ================================================================
    "rotation": {
        "label": "Rotation Defense",
        "description": "Substitute aggressively to stay fresh. Blunts tempo and late game collapse, but rotating bodies costs a little on every snap.",
        "play_family_modifiers": {
            "dive_option": 0.89,
            "speed_option": 0.84,
            "sweep_option": 0.85,
            "power": 0.90,
            "counter": 0.93,
            "draw": 1.00,
            "viper_jet": 0.77,
            "lateral_spread": 0.89,
            "kick_pass": 0.88,
            "trick_play": 0.89,
        },
        "read_success_rate": 0.36,
        "pressure_factor": 0.40,
        "turnover_bonus": 0.12,
        "explosive_suppression": 0.95,
        "kick_suppression": 1.00,
        "kick_pass_coverage": 0.06,
        "pindown_defense": 0.95,
        "fatigue_resistance": 0.60,
        "gameplan_bias": {
            "dive_option": 0.02, "speed_option": 0.02, "sweep_option": 0.02,
            "power": 0.02, "counter": 0.02, "draw": 0.02, "viper_jet": 0.02,
            "lateral_spread": 0.02, "kick_pass": 0.02, "trick_play": 0.02,
        },
        "personnel_weights": {
            "stamina": 0.35, "tackling": 0.25, "speed": 0.20, "awareness": 0.20,
        },
        "situational": {
            "red_zone_read_boost": 0.06,
            "short_yardage_modifier": 1.00,
            "long_yardage_modifier": 1.00,
            "trailing_aggression": 0.04,
            "leading_conserve": 0.06,
        },
    },
}

# ── Defensive Style → Personnel Category Mapping ──────────────────
# Maps the 8 engine defense schemes to the 5 personnel categories
# used by DEFENSE_PERSONNEL_WEIGHTS for per-surface defender selection.
DEFENSE_SCHEME_TO_CATEGORY = {
    "swarm":      "base",
    "blitz_pack": "pressure",
    "shadow":     "contain",
    "fortress":   "run_stop",
    "predator":   "coverage",
    "drift":      "coverage",
    "chaos":      "pressure",
    "lockdown":   "contain",
    "keeper_hunt": "pressure",
    "rotation":   "base",
}

# ── Per-Surface Defensive Personnel Weights ───────────────────────
# Each category defines per-surface attribute weights for defender
# selection and skill computation.  These weights are at FULL STRENGTH
# per calibration note (flat multipliers reduced to 50% to compensate).
#
# 4 contest surfaces:
#   run_tackler    — who meets the ball carrier at the point of attack
#   kick_pass_cov  — who covers the receiver on kick passes
#   sack_rush      — pass rush skill composition
#   lateral_pursuit — who closes on lateral chain ball carriers
#
# Each surface maps attribute names → weight.  Weights must sum to 1.0.
DEFENSE_PERSONNEL_WEIGHTS = {
    "base": {
        "run_tackler":     {"tackling": 0.35, "speed": 0.25, "awareness": 0.25, "power": 0.15},
        "kick_pass_cov":   {"awareness": 0.30, "speed": 0.30, "hands": 0.20, "agility": 0.20},
        "sack_rush":       {"power": 0.30, "speed": 0.30, "tackling": 0.25, "agility": 0.15},
        "lateral_pursuit": {"speed": 0.35, "tackling": 0.25, "awareness": 0.25, "agility": 0.15},
    },
    "pressure": {
        "run_tackler":     {"tackling": 0.30, "power": 0.30, "speed": 0.25, "awareness": 0.15},
        "kick_pass_cov":   {"speed": 0.30, "awareness": 0.25, "agility": 0.25, "hands": 0.20},
        "sack_rush":       {"power": 0.35, "speed": 0.35, "tackling": 0.20, "agility": 0.10},
        "lateral_pursuit": {"speed": 0.30, "tackling": 0.30, "power": 0.25, "awareness": 0.15},
    },
    "contain": {
        "run_tackler":     {"awareness": 0.30, "tackling": 0.30, "speed": 0.25, "agility": 0.15},
        "kick_pass_cov":   {"awareness": 0.35, "speed": 0.30, "hands": 0.20, "agility": 0.15},
        "sack_rush":       {"awareness": 0.30, "speed": 0.25, "power": 0.25, "tackling": 0.20},
        "lateral_pursuit": {"awareness": 0.30, "speed": 0.30, "tackling": 0.25, "agility": 0.15},
    },
    "run_stop": {
        "run_tackler":     {"tackling": 0.35, "power": 0.35, "awareness": 0.20, "speed": 0.10},
        "kick_pass_cov":   {"awareness": 0.30, "tackling": 0.25, "speed": 0.25, "hands": 0.20},
        "sack_rush":       {"power": 0.40, "tackling": 0.25, "speed": 0.20, "awareness": 0.15},
        "lateral_pursuit": {"tackling": 0.30, "power": 0.30, "speed": 0.25, "awareness": 0.15},
    },
    "coverage": {
        "run_tackler":     {"awareness": 0.30, "speed": 0.25, "tackling": 0.25, "hands": 0.20},
        "kick_pass_cov":   {"awareness": 0.35, "speed": 0.25, "hands": 0.25, "agility": 0.15},
        "sack_rush":       {"speed": 0.30, "awareness": 0.30, "power": 0.20, "tackling": 0.20},
        "lateral_pursuit": {"awareness": 0.35, "speed": 0.30, "agility": 0.20, "tackling": 0.15},
    },
}

# ── Formation → Sack Protection Values ───────────────────────────
# Used by compute_sack_probability to model formation-specific protection.
# Higher = better protection (more blockers, tighter pocket).
FORMATION_PROTECTION = {
    "tight":  0.85,   # Extra blockers in close = excellent protection
    "split":  1.00,   # Baseline
    "spread": 1.15,   # Split-out receivers leave kicker exposed
    "heavy":  0.80,   # Maximum protection — extra linemen
}

# ── Style → Blitz Chance (rush_count boost) ───────────────────────
# Some defense styles send extra rushers on a probabilistic basis.
# This stacks with the sack probability model.
STYLE_BLITZ_CHANCE = {
    "swarm":      0.10,
    "blitz_pack": 0.45,
    "shadow":     0.08,
    "fortress":   0.15,
    "predator":   0.25,
    "drift":      0.05,
    "chaos":      0.30,
    "lockdown":   0.10,
    "keeper_hunt": 0.20,
    "rotation":   0.08,
}

# ========================================
# SPECIAL TEAMS CHAOS PROBABILITIES
# ========================================
# Base probabilities for blocked/muffed kicks
# These are modulated by offensive and defensive styles

BASE_BLOCK_PUNT = 0.03   # 3% base chance of blocked punt
BASE_BLOCK_KICK = 0.04   # 4% base chance of blocked FG/place kick
BASE_BLOCK_DK = 0.025    # 2.5% base chance of blocked drop kick
BASE_MUFF_PUNT = 0.05    # 5% base chance of muffed punt return

# Offensive style modifiers for blocks (lower = better special teams)
OFFENSE_BLOCK_MODIFIERS = {
    "boot_raid": 0.8,
    "ball_control": 0.85,
    "stampede": 1.0,
    "balanced": 1.0,
    "slick_n_slide": 1.05,
    "ground_control": 1.1,
    "ghost": 1.15,
    "lateral_spread": 1.2,
    "chain_gang": 1.2,
    "east_coast": 0.90,       # Pro-style protection — decent blocking
    "shock_and_awe": 1.15,    # Quick releases mean less protection
}

# Defensive style modifiers for blocks/muffs (higher = better special teams pressure)
DEFENSE_BLOCK_MODIFIERS = {
    "blitz_pack": 1.5,         # Elite at blocking kicks — extra rushers
    "chaos": 1.3,              # Stunts create confusion on kick protection
    "predator": 1.2,           # Aggressive — gets after kicks
    "fortress": 1.1,           # Big bodies push the pocket
    "swarm": 1.0,              # Average
    "shadow": 1.0,             # Average
    "drift": 0.9,              # Soft zone = less rush
    "lockdown": 0.8,           # Drops back, doesn't rush kicks
    "keeper_hunt": 1.0,        # Kick rush comes from its signature (kick_rush)
    "rotation": 0.95,
    # Legacy (backward compatibility)
    "pressure_defense": 1.5,
    "coverage_defense": 1.0,
    "contain_defense": 1.0,
    "run_stop_defense": 1.0,
    "base_defense": 1.0,
}

DEFENSE_MUFF_MODIFIERS = {
    "lockdown": 1.35,          # Best coverage = best gunners on punt team
    "keeper_hunt": 1.10,
    "rotation": 1.00,
    "predator": 1.25,          # Aggressive coverage, forces mistakes
    "swarm": 1.15,             # Flows to ball — good special teams
    "chaos": 1.10,             # Unpredictable coverage
    "blitz_pack": 1.05,        # Aggressive
    "shadow": 1.00,            # Average
    "drift": 0.95,             # Soft coverage, less pressure on returner
    "fortress": 0.90,          # Slow to get downfield
    # Legacy (backward compatibility)
    "coverage_defense": 1.3,
    "pressure_defense": 1.1,
    "contain_defense": 1.0,
    "run_stop_defense": 1.0,
    "base_defense": 1.0,
}

# ── Special Teams Schemes ────────────────────────────────────────────────
# The third strategic dimension. Offense → Defense → Special Teams.
# Each team selects an ST philosophy that governs coverage, returns,
# kick blocking, and trick-play tendencies on punts and kicks.

ST_SCHEMES = {
    "iron_curtain": {
        "label": "Iron Curtain",
        "description": "Elite coverage unit. Best gunners force muffs and pin returners. "
                       "Your own return game is conservative — secure the ball, take the field position.",
        "coverage_modifier": 1.35,       # Opponents get far fewer return yards
        "muff_bonus": 1.30,              # Gunners force muffs
        "return_yards_modifier": 0.70,   # Your returns are short, safe
        "return_td_modifier": 0.50,      # Rarely break one
        "block_rush_modifier": 0.90,     # Don't rush kicks much
        "fake_play_rate": 0.01,          # Almost never fake
        "returner_muff_rate": 0.80,      # Your returner rarely muffs (safe hands focus)
    },
    "lightning_returns": {
        "label": "Lightning Returns",
        "description": "Built around explosive returners. Keeper and Viper get maximum return touches. "
                       "Accept thin coverage for game-breaking return yardage.",
        "coverage_modifier": 0.80,       # Opponents get more return yards
        "muff_bonus": 0.85,              # Less pressure on returners
        "return_yards_modifier": 1.40,   # Your returns go further
        "return_td_modifier": 1.60,      # Much higher return TD chance
        "block_rush_modifier": 0.90,     # Normal
        "fake_play_rate": 0.02,          # Occasional fake
        "returner_muff_rate": 1.10,      # Slightly higher muff risk (aggressive catches)
    },
    "block_party": {
        "label": "Block Party",
        "description": "Rush the kicker every time. Highest block rate in the game. "
                       "But the coverage behind is thin — if the kick gets off, you're exposed.",
        "coverage_modifier": 0.70,       # Worst coverage — everyone rushed
        "muff_bonus": 0.75,              # No gunners downfield
        "return_yards_modifier": 1.00,   # Normal returns
        "return_td_modifier": 1.00,      # Normal
        "block_rush_modifier": 1.50,     # Elite block rate
        "fake_play_rate": 0.01,          # Disciplined
        "returner_muff_rate": 1.00,      # Normal
    },
    "chaos_unit": {
        "label": "Chaos Unit",
        "description": "Fake punts, trick returns, surprise plays. The opponent never knows what's coming. "
                       "High variance — sometimes genius, sometimes disaster.",
        "coverage_modifier": 1.00,       # Normal coverage
        "muff_bonus": 1.05,              # Slight confusion factor
        "return_yards_modifier": 1.15,   # Slightly better (creative returns)
        "return_td_modifier": 1.25,      # Better (trick return schemes)
        "block_rush_modifier": 1.15,     # Some rush disguises
        "fake_play_rate": 0.12,          # 12% of punts are fakes!
        "returner_muff_rate": 1.15,      # More aggressive = more risk
    },
    "aces": {
        "label": "Aces",
        "description": "Well-rounded special teams. Slight bonus across the board, no weakness. "
                       "The safe pick for teams without a special teams identity.",
        "coverage_modifier": 1.10,       # Slightly better coverage
        "muff_bonus": 1.10,              # Slightly better gunners
        "return_yards_modifier": 1.10,   # Slightly better returns
        "return_td_modifier": 1.10,      # Slightly better
        "block_rush_modifier": 1.10,     # Slightly better
        "fake_play_rate": 0.03,          # Occasional fake
        "returner_muff_rate": 0.95,      # Slightly safer
    },
}

ST_SCHEME_MIGRATION = {
    "base": "aces",
}



_DEFENSE_SCHEME_MEANS = None


# COACH-FP-01: how far a head coach's fingerprint slider can move a style
# setting, at slider 0 or 100. A touchdown first coach lowers the style's
# kick eagerness; a late down gambler raises its go-for-it appetite.
_FINGERPRINT_SHIFTS = {
    "kick_mode_aggression": ("touchdown_finish", -0.20),
    "go_for_it": ("late_down_aggression", 0.20),
    "turnover_aversion": ("turnover_caution", 0.30),
}

# DEF-12: each defense's signature, the specific outcomes it changes. Every
# defense also loses to something (its play_family_modifiers above). 1.0 is
# no change.
#   kp_int       kick pass interception chance
#   lateral_int  lateral interception chance
#   strip        run fumble chance (forced fumbles)
#   kick_rush    blocked kick chance and, past 1.0, rushed snap kicks
DEFENSE_SIGNATURES = {
    "swarm":       {"lateral_int": 1.45, "strip": 1.05},
    "blitz_pack":  {"strip": 1.25, "kick_rush": 1.20},
    "shadow":      {},
    "fortress":    {"strip": 1.10},
    "predator":    {"kp_int": 1.40, "lateral_int": 1.25, "strip": 1.20},
    "drift":       {"kp_int": 0.85},
    "chaos":       {"kp_int": 1.10, "lateral_int": 1.15, "kick_rush": 1.15},
    "lockdown":    {"kp_int": 1.15},
    "keeper_hunt": {"kick_rush": 3.0},
    "rotation":    {},
}


# DEF-13: the defense a coach leans toward against each offense in the
# weekly game plan. Chosen from the defense by offense matrix (points
# allowed), not from the scheme descriptions.
COUNTER_DEFENSE = {
    "ground_control": "fortress", "ironclad": "fortress", "stampede": "fortress",
    "ball_control": "fortress", "six_shooter": "fortress", "slick_n_slide": "fortress",
    "shock_and_awe": "lockdown", "boot_raid": "lockdown", "quick_strike": "lockdown",
    "east_coast": "drift",
    "chain_gang": "predator", "lateral_spread": "predator",
    "ghost": "shadow", "mismatch": "shadow",
}


def blend_defense(base: Dict, counter: Dict, w: float) -> Dict:
    """A base defense moved part of the way toward a counter scheme. The
    base keeps its name, label, alignment and signature; only its numbers
    move, so a stubborn coach's defense still looks like his own."""
    out = dict(base)
    for k, v in base.items():
        cv = counter.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and isinstance(cv, (int, float)):
            out[k] = v * (1.0 - w) + cv * w
    fam = dict(base.get("play_family_modifiers", {}))
    for k, cv in counter.get("play_family_modifiers", {}).items():
        fam[k] = fam.get(k, 1.0) * (1.0 - w) + cv * w
    out["play_family_modifiers"] = fam
    return out


def _defense_scheme_means() -> dict:
    """League means of the defensive scheme tables, used to center them."""
    global _DEFENSE_SCHEME_MEANS
    if _DEFENSE_SCHEME_MEANS is None:
        schemes = list(DEFENSE_STYLES.values())
        families = {}
        for d in schemes:
            for k, v in d.get("play_family_modifiers", {}).items():
                families.setdefault(k, []).append(v)
        _DEFENSE_SCHEME_MEANS = {
            "matchup": sum(OFFENSE_VS_DEFENSE_MATCHUP.values()) / max(1, len(OFFENSE_VS_DEFENSE_MATCHUP)),
            # A scheme without an entry plays the family at 1.0.
            "family": {k: (sum(v) + (len(schemes) - len(v))) / len(schemes) for k, v in families.items()},
            "explosive": sum(d.get("explosive_suppression", 1.0) for d in schemes) / len(schemes),
            "coverage": sum(d.get("kick_pass_coverage", 0.0) for d in schemes) / len(schemes),
        }
    return _DEFENSE_SCHEME_MEANS

class ViperballEngine:

    # Calm defaults for engines built without __init__ (unit test stubs).
    weather = "clear"
    weather_info: Dict = {}

    RIVALRY_UNDERDOG_BOOST = {
        10: 2,
        20: 5,
        30: 7,
        999: 9,
    }

    def __init__(self, home_team: Team, away_team: Team, seed: Optional[int] = None,
                 style_overrides: Optional[Dict[str, str]] = None,
                 weather: str = "clear",
                 game_temp: Optional[int] = None,
                 is_rivalry: bool = False,
                 neutral_site: bool = False,
                 injury_tracker=None,
                 game_week: int = 1,
                 unavailable_home: Optional[set] = None,
                 unavailable_away: Optional[set] = None,
                 dtd_home: Optional[set] = None,
                 dtd_away: Optional[set] = None,
                 home_dq_boosts: Optional[Dict] = None,
                 away_dq_boosts: Optional[Dict] = None,
                 home_coaching: Optional[Dict] = None,
                 away_coaching: Optional[Dict] = None,
                 # V2: Prestige and game context
                 home_prestige: Optional[int] = None,
                 away_prestige: Optional[int] = None,
                 is_playoff: bool = False,
                 is_trap_game: bool = False,
                 # V2.4: Defensive prestige — No-Fly Zone
                 home_no_fly_zone: bool = False,
                 away_no_fly_zone: bool = False,
                 # V2.5: Additional defensive prestige tiers
                 home_brick_wall: bool = False,
                 away_brick_wall: bool = False,
                 home_turnover_machine: bool = False,
                 away_turnover_machine: bool = False,
                 referee_crew: Optional["RefereeCrew"] = None,
                 officiating_level: str = "college"):
        # Seed before ALL pregame player/archetype/variance rolls, not only
        # after they have already consumed global RNG. Matched coach-only
        # benchmarks rely on the no-coach-tactics control being identical.
        if seed is not None:
            random.seed(seed)
        self.home_team = deepcopy(home_team)
        self.away_team = deepcopy(away_team)
        self.is_rivalry = is_rivalry
        self.neutral_site = neutral_site
        self.home_dq_boosts = home_dq_boosts or {}
        self.away_dq_boosts = away_dq_boosts or {}
        # V2.4: Defensive prestige — "No-Fly Zone" reduces opponent kick pass accuracy
        self.home_no_fly_zone = home_no_fly_zone
        self.away_no_fly_zone = away_no_fly_zone
        # V2.5: Brick Wall — opposing run plays get -8% yardage center
        self.home_brick_wall = home_brick_wall
        self.away_brick_wall = away_brick_wall
        # V2.5: Turnover Machine — +3% fumble rate, +2% INT chance
        self.home_turnover_machine = home_turnover_machine
        self.away_turnover_machine = away_turnover_machine
        self.state = GameState()
        self.play_log: List[Play] = []
        self.drive_log: List[Dict] = []
        self.timeout_log: List[Dict] = []  # Every timeout event for post-game visibility
        self.viper_position = "free"

        # ── Referee crew: human element of officiating ──
        # If a pre-built RefereeCrew is passed in (from RefereePool via
        # season.py), use it.  Otherwise generate one for standalone games.
        if referee_crew is not None:
            self.referee_crew = referee_crew
        else:
            _ref_rng = random.Random(seed if seed is not None else random.randint(0, 2**31))
            self.referee_crew = assign_referee(_ref_rng)
        # College, pro and high school crews differ in accuracy and spread
        # (engine/officiating.py LEVELS).
        from engine.officiating import apply_level as _apply_officiating_level
        _apply_officiating_level(self.referee_crew, officiating_level)
        # Rulebook v2.1: line minimum by level, backfield motion, the Viper
        # jersey and the Seagull (engine/presnap.py).
        from engine.presnap import LINE_MINIMUM as _LINE_MINIMUM
        self.officiating_level = officiating_level
        self.line_minimum = _LINE_MINIMUM.get(officiating_level, 5)
        self._seagulls = {}            # side -> {name: groups}, listed pregame
        self._seagull_roles = {"home": {"offense": None, "defense": None},
                               "away": {"offense": None, "defense": None}}
        self._seagull_snaps = {"home": {}, "away": {}}
        self._seagull_jersey_key = {"home": None, "away": None}
        self._short_line = {"home": (), "away": ()}
        self._presnap_ctx = None
        self._last_snap_offense = None
        self.seagull_log = []
        self.seed = seed
        # Credit assignment does not consume the physical contest RNG.
        self._rush_credit_rng = random.Random(
            f"rush-credit:{seed}" if seed is not None else None)
        self.drive_play_count = 0
        self._drive_chain_positive = 0
        self._drive_yards = 0  # Track drive yards for timeout decisions
        self._drive_consecutive_negative = 0  # Consecutive negative/zero yard plays
        self._drive_consecutive_completions = 0  # Consecutive kick pass completions (for rhythm_escalation)
        self._current_formation = "split"  # Current snap formation shell
        # Timeout-related tracking
        self._consecutive_opponent_scores = {"home": 0, "away": 0}  # Consecutive scoring drives by opponent
        self._last_play_yards = 0  # Yards gained on last play (for scheme reset logic)
        # Game clock state: True = stopped (after score, penalty, incomplete)
        self._game_clock_stopped = False
        self._current_drive_delta = False
        self._current_drive_delta_cost = 0
        self._bonus_recipient = ""  # Defensive bonus possession recipient
        self._bonus_drives_remaining = -1  # Countdown: -1 = inactive, 0 = trigger next, 1 = one drive left

        # V2.5: Film Study Escalation — offenses earn yard bonuses as the game
        # progresses, gated by dice roll, ball carrier ability, and play diversity.
        # Tracks per-team drive count and the current escalation multiplier.
        self._home_drive_count = 0
        self._away_drive_count = 0
        self._home_escalation = 1.0  # Current drive escalation multiplier
        self._away_escalation = 1.0

        # WEA-02: weather is a set of readings per period. A plain label
        # (tools, matched studies) becomes fixed conditions for the game.
        if isinstance(weather, GameWeather):
            self.game_weather = weather
            if game_temp is None:
                game_temp = weather.reading(1).temp_f
        else:
            label = weather if weather in WEATHER_CONDITIONS else "clear"
            self.game_weather = GameWeather.from_label(label, game_temp)
        self.game_temp = game_temp
        self._weather_quarter = 0
        self._apply_weather_period(1)

        # --- Injury / substitution state ---
        self.injury_tracker = injury_tracker
        self.game_week = game_week
        self.in_game_injuries: List = []       # InGameInjuryEvent objects
        self._home_injured_in_game: set = set()
        self._away_injured_in_game: set = set()
        self._ejected = {"home": set(), "away": set()}
        self._discipline = {"home": {}, "away": {}}
        self.ejection_log = []

        # --- Coaching substitution state ---
        # Benched players are temporarily removed from play selection
        # (like injured, but reversible). Maps player_name -> reason string.
        self._home_benched: dict = {}   # {name: reason}
        self._away_benched: dict = {}
        self._substitution_log: List = []  # list of substitution event dicts

        # Filter out unavailable players (weekly injuries) and mark DTD
        _unavailable_home = unavailable_home or set()
        _unavailable_away = unavailable_away or set()
        _dtd_home = dtd_home or set()
        _dtd_away = dtd_away or set()

        if _unavailable_home:
            self.home_team.players = [p for p in self.home_team.players
                                      if p.name not in _unavailable_home]
        if _unavailable_away:
            self.away_team.players = [p for p in self.away_team.players
                                      if p.name not in _unavailable_away]
        for p in self.home_team.players:
            if p.name in _dtd_home:
                p.is_dtd = True
        for p in self.away_team.players:
            if p.name in _dtd_away:
                p.is_dtd = True

        for p in self.home_team.players:
            p.archetype = assign_archetype(p)
        for p in self.away_team.players:
            p.archetype = assign_archetype(p)

        # ── V2: Assign variance archetypes (R/E/C) ──
        if V2_ENGINE_CONFIG.get("rec_archetypes_enabled", False):
            for p in self.home_team.players:
                p.variance_archetype = assign_variance_archetype(p)
            for p in self.away_team.players:
                p.variance_archetype = assign_variance_archetype(p)

        # ── V2: Wire prestige into engine ──
        # No value passed = keep the team's own prestige. The old default of
        # 50 overwrote every team's prestige on its first game, because
        # Season never passes one, so the underdog and trap game logic
        # never saw a favorite.
        if home_prestige is None:
            home_prestige = getattr(self.home_team, "prestige", 50)
        if away_prestige is None:
            away_prestige = getattr(self.away_team, "prestige", 50)
        self.home_team.prestige = home_prestige
        self.away_team.prestige = away_prestige
        self._is_playoff = is_playoff
        self._is_trap_game = is_trap_game

        # ── V2: Derive halo from prestige ──
        if V2_ENGINE_CONFIG.get("halo_enabled", False):
            h_off, h_def = derive_halo(home_prestige)
            self.home_team.halo_offense = h_off
            self.home_team.halo_defense = h_def
            a_off, a_def = derive_halo(away_prestige)
            self.away_team.halo_offense = a_off
            self.away_team.halo_defense = a_def

        # ── V2: Pregame star designation (max 3 per team) ──
        if V2_ENGINE_CONFIG.get("star_override_enabled", False):
            self.state.home_stars = designate_stars(self.home_team.players, max_stars=3)
            self.state.away_stars = designate_stars(self.away_team.players, max_stars=3)

        if style_overrides:
            for team_key, style in style_overrides.items():
                # Check if this is a defense style override (e.g., "gonzaga_defense")
                is_defense = "_defense" in team_key.lower() or "_def" in team_key.lower()
                base_key = team_key.lower().replace("_defense", "").replace("_def", "")

                if is_defense:
                    style = DEFENSE_STYLE_MIGRATION.get(style, style)
                    if style not in DEFENSE_STYLES:
                        continue
                    # Apply defensive style
                    if base_key in [self.home_team.name.lower(), self.home_team.abbreviation.lower()]:
                        self.home_team.defense_style = style
                    elif base_key in [self.away_team.name.lower(), self.away_team.abbreviation.lower()]:
                        self.away_team.defense_style = style
                    else:
                        for t in [self.home_team, self.away_team]:
                            clean_key = base_key.replace(" ", "_").replace("-", "_")
                            clean_name = t.name.lower().replace(" ", "_").replace("-", "_")
                            if clean_key in clean_name or clean_name in clean_key:
                                t.defense_style = style
                                break
                elif "_st" in team_key.lower() and style in ST_SCHEMES:
                    # Apply special teams scheme (e.g., "gonzaga_st")
                    st_base = base_key.replace("_st", "")
                    if st_base in [self.home_team.name.lower(), self.home_team.abbreviation.lower()]:
                        self.home_team.st_scheme = style
                    elif st_base in [self.away_team.name.lower(), self.away_team.abbreviation.lower()]:
                        self.away_team.st_scheme = style
                    else:
                        for t in [self.home_team, self.away_team]:
                            clean_key = st_base.replace(" ", "_").replace("-", "_")
                            clean_name = t.name.lower().replace(" ", "_").replace("-", "_")
                            if clean_key in clean_name or clean_name in clean_key:
                                t.st_scheme = style
                                break
                elif style in OFFENSE_STYLES:
                    # Apply offensive style (existing logic)
                    if team_key.lower() in [self.home_team.name.lower(), self.home_team.abbreviation.lower()]:
                        self.home_team.offense_style = style
                    elif team_key.lower() in [self.away_team.name.lower(), self.away_team.abbreviation.lower()]:
                        self.away_team.offense_style = style
                    else:
                        for t in [self.home_team, self.away_team]:
                            clean_key = team_key.lower().replace(" ", "_").replace("-", "_")
                            clean_name = t.name.lower().replace(" ", "_").replace("-", "_")
                            if clean_key in clean_name or clean_name in clean_key:
                                t.offense_style = style
                                break

        home_off = STYLE_MIGRATION.get(self.home_team.offense_style, self.home_team.offense_style)
        away_off = STYLE_MIGRATION.get(self.away_team.offense_style, self.away_team.offense_style)
        self.home_team.offense_style = home_off
        self.away_team.offense_style = away_off
        self.home_style = OFFENSE_STYLES.get(home_off, OFFENSE_STYLES["balanced"])
        self.away_style = OFFENSE_STYLES.get(away_off, OFFENSE_STYLES["balanced"])
        # Migrate old defense style names to new scheme names
        home_def = DEFENSE_STYLE_MIGRATION.get(self.home_team.defense_style, self.home_team.defense_style)
        away_def = DEFENSE_STYLE_MIGRATION.get(self.away_team.defense_style, self.away_team.defense_style)
        home_def = home_def if home_def in DEFENSE_STYLES else "swarm"
        away_def = away_def if away_def in DEFENSE_STYLES else "swarm"
        self.home_team.defense_style = home_def
        self.away_team.defense_style = away_def
        self.home_defense = DEFENSE_STYLES.get(home_def, DEFENSE_STYLES["swarm"])
        self.away_defense = DEFENSE_STYLES.get(away_def, DEFENSE_STYLES["swarm"])
        # Migrate and load special teams schemes
        home_st = ST_SCHEME_MIGRATION.get(self.home_team.st_scheme, self.home_team.st_scheme)
        away_st = ST_SCHEME_MIGRATION.get(self.away_team.st_scheme, self.away_team.st_scheme)
        self.home_team.st_scheme = home_st
        self.away_team.st_scheme = away_st
        self.home_st = ST_SCHEMES.get(home_st, ST_SCHEMES["aces"])
        self.away_st = ST_SCHEMES.get(away_st, ST_SCHEMES["aces"])
        from .coach_tactics import resolve_special_teams_tactics
        self._st_tactics = {
            side: resolve_special_teams_tactics(staff)
            if V2_ENGINE_CONFIG.get("special_teams_tactics_enabled", True) else {}
            for side, staff in (("home", home_coaching), ("away", away_coaching))
        }
        self._st_calls = {"home": {}, "away": {}}
        self._st_event = None

        # ROST-02: game roles must use the FINAL offense style after
        # caller overrides and migration, not an earlier default.
        assign_game_roles(self.home_team, home_off)
        assign_game_roles(self.away_team, away_off)

        # CCH-02: the coordinator's stable profile changes decision weights,
        # not yards or player ratings. No OC means no new tactical overlay.
        from .coach_tactics import resolve_offensive_tactics
        self.home_oc_tactics = (resolve_offensive_tactics(home_coaching)
                                if V2_ENGINE_CONFIG.get("coach_tactics_enabled", True)
                                else {})
        self.away_oc_tactics = (resolve_offensive_tactics(away_coaching)
                                if V2_ENGINE_CONFIG.get("coach_tactics_enabled", True)
                                else {})
        # CCH-04: new OC signature strength is limited by what the team
        # has learned; old OC habits and relevant catalog packages linger.
        if V2_ENGINE_CONFIG.get("team_installation_enabled", True):
            from .team_installation import apply_installation_to_offense
            self.home_oc_tactics = apply_installation_to_offense(
                self.home_oc_tactics, getattr(self.home_team, "installation", None))
            self.away_oc_tactics = apply_installation_to_offense(
                self.away_oc_tactics, getattr(self.away_team, "installation", None))
        self._coach_tactics_usage = {
            "home": {"formation": {}, "family": {}, "kick_pass": {},
                     "featured_rushes": 0, "featured_targets": 0},
            "away": {"formation": {}, "family": {}, "kick_pass": {},
                     "featured_rushes": 0, "featured_targets": 0},
        }

        self._offensive_package_rng = {side: random.Random(f"offensive-packages:{seed}:{side}")
                                       for side in ("home", "away")}
        self._active_offensive_plan = None
        self._offensive_plan_event = None

        # CCH-03 uses the same saved CoachCard but does not alter packages
        # or the offense resolver. Separate toggle for controlled tests.
        from .coach_tactics import resolve_defensive_tactics
        dc_enabled = V2_ENGINE_CONFIG.get("defensive_coach_tactics_enabled", True)
        self.home_dc_tactics = resolve_defensive_tactics(home_coaching) if dc_enabled else {}
        self.away_dc_tactics = resolve_defensive_tactics(away_coaching) if dc_enabled else {}
        # CCH-03 + CCH-04: a new DC can only express as much of her
        # tactical signature as the team has installed. The existing base
        # scheme, HC gameplan and personnel contests still run normally.
        if dc_enabled and V2_ENGINE_CONFIG.get("team_installation_enabled", True):
            from .team_installation import defense_execution_factor
            for _tactics, _team in (
                (self.home_dc_tactics, self.home_team),
                (self.away_dc_tactics, self.away_team),
            ):
                if not _tactics:
                    continue
                _installation = getattr(_team, "installation", None)
                _unit = (_installation or {}).get("defense", {})
                # A stale team record cannot silence a newly hired DC.
                if _unit.get("coach_id") and _unit["coach_id"] != _tactics["coach_id"]:
                    continue
                _factor = defense_execution_factor(_installation)
                _tactics["installation_execution_factor"] = _factor
                _tactics["authority"] = round(_tactics["authority"] * _factor, 3)
        self._dc_tactics_usage = {
            side: {"calls": 0, "alignments": {}, "blitz_calls": 0,
                   "read_attempts": {}, "read_successes": {}}
            for side in ("home", "away")
        }
        self._active_defensive_call = None
        self._rush_event = None
        self._pending_delay_of_game = None
        self._rush_plan = None
        self._next_drive_origin = "opening"
        self._drive_origin = "opening"
        self._offensive_setup = {}
        # Cross code concepts (engine/cross_code.py): what each call saw on
        # earlier snaps this possession, switches the defense made this game,
        # the families each offense ran after each other, and usage counts.
        self._cross_memory = {}
        self._exchange_log = {"home": [], "away": []}
        self._family_transitions = {"home": {}, "away": {}}
        self._last_family = {"home": None, "away": None}
        self._cross_usage = {side: {"offense": {}, "defense": {}} for side in ("home", "away")}
        self._drive_probe = None
        self._drive_plan_trace = None
        self._possession_snap_count = 0
        self._recent_defensive_plays = {"home": [], "away": []}
        self._defensive_commitment_rng = {side: random.Random(f"defensive-commitment:{seed}:{side}") for side in ("home", "away")}
        self._defensive_package_usage = {side: {"eligible": {}, "selected": {}, "secondary_selected": {}}
                                         for side in ("home", "away")}
        self._defensive_package_rng = {
            side: random.Random(f"defensive-packages:{seed}:{side}")
            for side in ("home", "away")
        }
        self._home_dc_tactics_rng = random.Random(f"defense-tactics:{seed}:home")
        self._away_dc_tactics_rng = random.Random(f"defense-tactics:{seed}:away")

        # ── Coaching staff modifiers (must init before rhythm) ──
        self.home_coaching_mods: Dict = {}
        self.away_coaching_mods: Dict = {}
        # Store raw coaching staffs for halftime DC re-roll
        self._home_coaching_staff = home_coaching
        self._away_coaching_staff = away_coaching
        from .program_policy import game_objective
        self._program_objectives = {
            "home": game_objective(home_coaching, self.home_team.offense_style, self.away_team.offense_style),
            "away": game_objective(away_coaching, self.away_team.offense_style, self.home_team.offense_style),
        }
        self._program_objective_counts = {"home": {}, "away": {}}
        # DC gameplan: per-game defensive suppression roll (empty = no effect)
        self.home_dc_gameplan: Dict[str, float] = {}
        self.away_dc_gameplan: Dict[str, float] = {}
        # The existing modifier/gameplan functions create OS-seeded local
        # Random objects unless provided an RNG. Give each side a persistent
        # game-seeded stream for reproducible coordinator effects, including
        # halftime re-rolls. Unseeded games keep the old behavior.
        self._home_coaching_rng = (random.Random(f"coach:{seed}:home")
                                   if seed is not None else None)
        self._away_coaching_rng = (random.Random(f"coach:{seed}:away")
                                   if seed is not None else None)
        if home_coaching or away_coaching:
            from engine.coaching import compute_gameday_modifiers, roll_dc_gameplan
            home_off_style = getattr(self.home_team, 'offense_style', 'balanced') if self.home_team else 'balanced'
            away_off_style = getattr(self.away_team, 'offense_style', 'balanced') if self.away_team else 'balanced'
            if home_coaching:
                self.home_coaching_mods = compute_gameday_modifiers(
                    home_coaching, rng=self._home_coaching_rng,
                    offense_style=home_off_style)
                self.home_dc_gameplan = roll_dc_gameplan(
                    home_coaching, rng=self._home_coaching_rng)
            if away_coaching:
                self.away_coaching_mods = compute_gameday_modifiers(
                    away_coaching, rng=self._away_coaching_rng,
                    offense_style=away_off_style)
                self.away_dc_gameplan = roll_dc_gameplan(
                    away_coaching, rng=self._away_coaching_rng)

        # ── DEF-13: weekly game plan ──
        # Each defensive staff leans part of the way toward a counter for the
        # opponent's offense. How far depends on the head coach: adaptable
        # coaches move more, stubborn ones barely move. No coaching staff
        # means an average coach.
        self.game_plans = {}
        for side, mods in (("home", self.home_coaching_mods), ("away", self.away_coaching_mods)):
            opp_off = (self.away_team if side == "home" else self.home_team).offense_style
            base_name = (self.home_team if side == "home" else self.away_team).defense_style
            counter = COUNTER_DEFENSE.get(opp_off)
            pf = (mods or {}).get("personality_factors", {})
            w = 0.35 * pf.get("adaptability", 1.0) * (2.0 - pf.get("stubbornness", 1.0))
            w = max(0.0, min(0.6, w)) * V2_ENGINE_CONFIG.get("weekly_game_plan_scale", 1.0)
            if counter and counter != base_name and w > 0:
                base = self.home_defense if side == "home" else self.away_defense
                blended = blend_defense(base, DEFENSE_STYLES[counter], w)
                if side == "home":
                    self.home_defense = blended
                else:
                    self.away_defense = blended
                self.game_plans[side] = {"base": base_name, "lean": counter,
                                         "weight": round(w, 2), "against": opp_off}
            else:
                self.game_plans[side] = {"base": base_name, "lean": None, "weight": 0.0,
                                         "against": opp_off}

        # V2.7: Lead management profiles — countermeasure tendencies + sensitivity
        from engine.coaching import _default_lead_profile
        self.home_lead_mgmt = self.home_coaching_mods.get("lead_management", _default_lead_profile())
        self.away_lead_mgmt = self.away_coaching_mods.get("lead_management", _default_lead_profile())

        self.home_game_rhythm = random.gauss(1.0, 0.15)
        self.away_game_rhythm = random.gauss(1.0, 0.15)
        self.home_game_rhythm = max(0.65, min(1.35, self.home_game_rhythm))
        self.away_game_rhythm = max(0.65, min(1.35, self.away_game_rhythm))
        self.home_def_intensity = random.gauss(1.0, 0.12)
        self.away_def_intensity = random.gauss(1.0, 0.12)
        self.home_def_intensity = max(0.70, min(1.30, self.home_def_intensity))
        self.away_def_intensity = max(0.70, min(1.30, self.away_def_intensity))

        # ── V2.4: Play-family adaptation tracking ──
        # Tracks how often each team runs each play family, per drive and per half.
        # When frequency exceeds the DC's threshold, additional suppression is applied.
        # "solved_families" maps play_family_name → suppression multiplier (permanent until reset)
        self._home_family_freq_drive: Dict[str, int] = {}  # offense running against away DC
        self._away_family_freq_drive: Dict[str, int] = {}
        self._home_family_freq_half: Dict[str, int] = {}
        self._away_family_freq_half: Dict[str, int] = {}
        self._home_solved_families: Dict[str, float] = {}  # away DC solved these vs home offense
        self._away_solved_families: Dict[str, float] = {}  # home DC solved these vs away offense
        # Narrative log for adaptation events
        self._adaptation_log: List[str] = []
        # Counts by defending side; exposed in the game result for validation.
        self._defense_read_counts = {"home": {"attempts": 0, "reads": 0},
                                     "away": {"attempts": 0, "reads": 0}}
        # Consecutive non-solved plays (for decay tracking)
        self._home_consecutive_non_solved: int = 0
        self._away_consecutive_non_solved: int = 0

        # Coaching: leadership narrows rhythm variance toward 1.0 (prevents bad games)
        home_lead = self.home_coaching_mods.get("leadership_factor", 0.0)
        away_lead = self.away_coaching_mods.get("leadership_factor", 0.0)
        if home_lead > 0:
            self.home_game_rhythm = 1.0 + (self.home_game_rhythm - 1.0) * (1.0 - home_lead * 0.3)
        if away_lead > 0:
            self.away_game_rhythm = 1.0 + (self.away_game_rhythm - 1.0) * (1.0 - away_lead * 0.3)

        self._home_halftime_score = 0
        self._away_halftime_score = 0

        for side_label, mods in [("home", self.home_coaching_mods), ("away", self.away_coaching_mods)]:
            if mods.get("hc_classification") == "motivator":
                cls_fx = mods.get("classification_effects", {})
                comp_amp = cls_fx.get("composure_amplification", 1.0)
                if comp_amp > 1.0:
                    if side_label == "home":
                        self.home_game_rhythm = 1.0 + (self.home_game_rhythm - 1.0) / comp_amp
                    else:
                        self.away_game_rhythm = 1.0 + (self.away_game_rhythm - 1.0) / comp_amp

        # ── Team Chemistry composition pass (Phase 1) ──
        # Replaces the players_coach-only chemistry_bonus_per_game lever with
        # a roster-wide composition read. Chemistry is a small modifier in
        # normal play; Phase 4 spine becomes a major lever in adversity.
        from engine.chemistry import (
            compute_chemistry, apply_chemistry_to_rhythm, initialize_spine,
            compute_pregame_variables,
        )
        for side_label, team, staff in [
            ("home", self.home_team, self._home_coaching_staff),
            ("away", self.away_team, self._away_coaching_staff),
        ]:
            if not team:
                continue
            hc = staff.get("head_coach") if staff else None
            # Phase 3: populate variable per-game values for every player
            # before chemistry composition reads them. Most situational
            # context (contract year, streaks, off-field noise) lives in
            # the dynasty layer; the engine populates with neutral defaults
            # so the simulation runs correctly when that context isn't set
            # via player attrs first.
            for p in team.players:
                compute_pregame_variables(
                    p,
                    contract_year=getattr(p, "contract_year", False),
                    team_losing_streak=getattr(team, "losing_streak", 0),
                    team_winning_streak=getattr(team, "winning_streak", 0),
                    recent_demotion=getattr(p, "recent_demotion", False),
                    recent_personal_achievement=getattr(p, "recent_personal_achievement", False),
                    off_field_noise=getattr(p, "off_field_noise", 0),
                    recent_strong_performance=getattr(p, "recent_strong_performance", False),
                    scheme_change_recency=getattr(team, "scheme_change_recency", 99),
                    snap_share_actual=0.5,
                    snap_share_ideal=0.5,
                )
            chem_state = compute_chemistry(team, hc)
            initialize_spine(team, hc)  # Phase 4: stamp spine for the game
            if side_label == "home":
                self.home_game_rhythm = apply_chemistry_to_rhythm(
                    self.home_game_rhythm, chem_state)
            else:
                self.away_game_rhythm = apply_chemistry_to_rhythm(
                    self.away_game_rhythm, chem_state)

        self._home_momentum_plays = 0
        self._away_momentum_plays = 0

        if not self.neutral_site and V2_ENGINE_CONFIG.get("home_field_boost", False):
            self._apply_home_field_boost()

        self._set_starting_energy()
        self._roll_game_form()

        if self.is_rivalry:
            self._apply_rivalry_boost()

        self._apply_dq_boosts()

    def _program_objective(self, side):
        from .program_policy import live_objective
        plan = getattr(self, "_program_objectives", {}).get(side)
        if not plan:
            return {}
        diff = self.state.home_score - self.state.away_score
        return live_objective(plan, diff if side == "home" else -diff,
                              self.state.quarter, self.state.time_remaining)

    def _program_choice_bias(self, side, unit, weights=None):
        from .program_policy import objective_bias
        plan = self._program_objective(side)
        bias = objective_bias(plan,unit)
        if bias and weights is not None:
            counts = self._program_objective_counts[side]
            key = unit + ":" + plan["active_objective"]
            counts[key] = counts.get(key,0)+1
            return {k:v*(1+bias.get(k,0)) if v>0 else v for k,v in weights.items()}
        return bias if weights is None else weights

    def _current_oc_tactics(self) -> Dict:
        """Only the attacking coordinator's saved signature shapes this call."""
        if self.state.possession == "home":
            return getattr(self, "home_oc_tactics", {})
        return getattr(self, "away_oc_tactics", {})

    def _begin_offensive_plan(self, action=None):
        """Select one installed package before formation and play selection."""
        self._active_offensive_plan = None
        self._offensive_plan_event = None
        tactics = self._current_oc_tactics()
        if not tactics.get("packages") or not V2_ENGINE_CONFIG.get("offensive_packages_enabled", True):
            return
        if action == "punt" and not any(p["package_id"] == CORNER_CHASE for p in tactics["packages"]):
            return
        from .team_installation import choose_offensive_package
        st = self.state
        diff = st.home_score - st.away_score
        context = self._package_context(diff if st.possession == "home" else -diff)
        if action:
            context["action"] = action
        from .clinic_playbook import CONCEPTS
        from .delta_playbook import OFFENSE
        if any(p["package_id"] in CONCEPTS or p["package_id"] in OFFENSE for p in tactics["packages"]):
            offense = self.get_offensive_team()
            skill = self._offense_skill(offense)
            context["clinic_skill_count"] = len(skill)
            context["clinic_archetypes"] = tuple(
                p.archetype for p in skill if p.position in ("Zeroback", "Viper"))
            context["clinic_defense_school"] = self._current_defense_name()
            context["clinic_bonus_pending"] = context["pending_bonus"]
        pairs = tactics.get("installation", {}).get("same_look_pairs", []) if (
            not action and V2_ENGINE_CONFIG.get("paired_drive_plans_enabled", True)) else []
        probe = self._current_drive_probe() if pairs else None
        reason = self._drive_plan_interruption() if pairs else None
        followup = probe["target"] if probe and probe["crowded"] and not reason else None
        rng = self._offensive_package_rng[st.possession]
        if followup:
            picked, eligible, live = choose_offensive_package(tactics, context, rng, followup=followup)
        else:
            picked, eligible, live = choose_offensive_package(tactics, context, rng)
        if probe:
            if reason:
                status = reason
            elif not followup:
                status = "held_width"
            elif followup not in eligible:
                status = "package_ineligible"
            else:
                status = "counter" if picked else "ordinary_call"
            self._drive_plan_trace = {**probe, "status": status, "eligible": eligible}
        if not eligible:
            return
        self._active_offensive_plan = picked
        self._offensive_plan_event = {
            "offense_side": st.possession,
            "play_caller_id": tactics.get("coach_id"),
            "eligible": eligible,
            "package_id": picked["package_id"] if picked else None,
            "situations": live,
            "choices": {},
        }
        if context.get("delta_bucket") in ("power_play", "penalty_kill"):
            self._offensive_plan_event["delta_bucket"] = context.get("delta_bucket")
            self._offensive_plan_event["delta_cost"] = context.get("delta_cost")
        if picked:
            self._offensive_plan_event["familiarity"] = picked.get("familiarity", 0.0)
            self._prepare_offensive_concept(picked)
            if pairs and not reason and not followup:
                from .coach_drive import pair_for

                pair = pair_for(pairs, picked["package_id"])
                if pair:
                    formation, target = pair
                    self._drive_plan_trace = {"status": "probe", "formation": formation,
                                              "target": target, "eligible": eligible}

    def _current_drive_probe(self, side=None):
        probe = getattr(self, "_drive_probe", None)
        if (probe and probe["side"] == (side or self.state.possession)
                and self._possession_snap_count <= probe["deadline"]):
            return probe
        return None

    def _drive_plan_interruption(self):
        from .coach_drive import interrupt_reason

        st = self.state
        return interrupt_reason(st.down, st.yards_to_go, st.quarter, st.time_remaining,
                                self._get_score_diff(), st.kick_mode)

    def _live_paired_call(self):
        trace = getattr(self, "_drive_plan_trace", None)
        if trace and trace["status"] in ("probe", "counter"):
            return trace
        return None

    def _paired_action(self, category, weights):
        from .coach_drive import paired_options

        trace = self._live_paired_call()
        if not trace or self._current_formation != trace["formation"]:
            return None
        previous = trace.get("action") if trace["status"] == "counter" else None
        options = paired_options(self._active_offensive_plan, category, weights, previous)
        trace[f"available_{category}"] = list(options)
        if options:
            return random.choices(list(options), weights=list(options.values()), k=1)[0]
        return None

    def _paired_pace(self, family, subtype=None):
        """Choose pace from the prepared call and the completed probe."""
        trace = self._live_paired_call()
        if not trace or trace["status"] != "counter":
            return
        package = self._active_offensive_plan
        if (self._current_formation != trace["formation"] or (family.value, subtype) == trace["action"]
                or family.value not in package["play_family_tags"]
                or (subtype and subtype not in package["kick_pass_tags"])):
            return
        tactics = self._current_oc_tactics()
        reason = "caller_pace"
        if (self._game_clock_stopped or not trace["gained"]
                or self._possession_snap_count != trace["snap"] + 1):
            reason = "previous_result"
        elif self.state.down >= 4:
            reason = "down_and_distance"
        else:
            team = self.get_offensive_team()
            unavailable = self._unavailable_in_game(team)
            ready = any(p.position == "Zeroback" and p.name not in unavailable and p.game_energy >= 55
                        for p in self._on_field(team, unavailable, "offense"))
            if not ready:
                reason = "personnel_readiness"
        quick = reason == "caller_pace" and tactics.get("tempo_preference", 0.5) >= 0.60
        trace["pace"] = {"choice": "quick" if quick else "normal", "reason": reason}

    def _finish_drive_plan(self, play):
        from .coach_drive import FOCUS_FRONTS, FOLLOWUP_WINDOW, POLICY_VERSION

        trace = self._drive_plan_trace
        probe = self._current_drive_probe(play.snap_possession)
        if trace is None:
            if not probe:
                return
            reason = "penalty" if play.play_type == "penalty" else self._drive_plan_priority or "game_action"
            trace = {**probe, "status": reason, "eligible": []}
        event = getattr(play, "offensive_call", None)
        if event is None:
            event = {"offense_side": play.snap_possession, "package_id": None, "choices": {},
                     "eligible": [], "situations": []}
            play.offensive_call = event
        tactics = self.home_oc_tactics if play.snap_possession == "home" else self.away_oc_tactics
        event["play_caller_id"] = tactics.get("coach_id")
        trace["policy_version"] = POLICY_VERSION
        trace["book_revision"] = tactics.get("installation", {}).get("book_revision")
        event["sequence"] = trace

        if play.penalty and (play.play_type == "penalty" or play.penalty.nullified):
            if probe:
                probe["deadline"] += 1  # An erased down does not use up the window.
            trace["status"] = "penalty"
            return
        if trace["status"] not in ("probe", "counter"):
            return
        choices = event["choices"]
        action = (choices.get("family"), choices.get("kick_pass"))
        matched = (event.get("family_matched") and all(event.get("matches", {}).values())
                   and choices.get("formation") == trace["formation"] and action != trace.get("action"))
        if not matched:
            trace["status"] = "action_unavailable"
            return
        if trace["status"] == "counter":
            self._drive_probe = None
            return
        front = (self._active_defensive_call or {}).get("alignment")
        trace["front"] = front
        if front and play.snap_possession == self.state.possession and play.result not in (
                "touchdown", "turnover_on_downs", "safety"):
            self._drive_probe = {
                "side": play.snap_possession, "snap": self._possession_snap_count,
                "deadline": self._possession_snap_count + FOLLOWUP_WINDOW,
                "target": trace["target"], "formation": trace["formation"],
                "front": front, "crowded": front in FOCUS_FRONTS, "action": action,
                "gained": play.result == "first_down" or play.yards_gained >= 5,
            }

    def _prepare_offensive_concept(self, package):
        from .offensive_concepts import KICK_AND_FOLLOW, PROTECT_BONUS, SEQUENCES, sequence_call

        pid = package["package_id"]
        if pid in SEQUENCES:
            # Boundary Switch and Carry, Carry, Release work the short side
            # first so the switch lands on the wide side. Cape Cod runs its
            # setup chain where it has room, toward the wide side.
            from .offensive_concepts import CAPE_COD
            x = FW.snap_spot(getattr(self.state, "ball_x", FW.MIDDLE))
            left, right = FW.room(x, "left"), FW.room(x, "right")
            short = "left" if left < right else ("right" if right < left else random.choice(("left", "right")))
            wide = {"left": "right", "right": "left"}.get(short)
            design = sequence_call(pid, self._offensive_setup.get(pid, ()),
                                   default_lane=wide if pid == CAPE_COD else short)
        elif pid == KICK_AND_FOLLOW:
            design = {"family": "kick_pass", "kick_pass": "kick_lateral"}
        elif pid in _XC.OFFENSE:
            # The call itself is made after the defense sets (_read_cross_concept).
            design = {"phase": "look", "cross_read": True}
        elif pid == PROTECT_BONUS:
            if self.state.yards_to_go <= 4:
                design = {"family": "power"}
            elif self.state.down in (2, 3) and self.state.yards_to_go >= 12:
                design = {"family": "kick_pass", "kick_pass": "quick_kick"}
            else:
                design = {"family": "dive_option"}
        else:
            return
        design["formation"] = package["formation_tags"][0]
        self._offensive_plan_event["design"] = design

    # ── Cross code concepts (engine/cross_code.py) ──
    def _cross_role(self, position, pool):
        """The player on the field for a role in a call, by position."""
        if position == "Offensive Line":
            team = self.get_offensive_team()
            line = [p for p, role in self._lineup(team, self._unavailable_in_game(team), "offense")
                    if role == "Offensive Line"]
            # The lineman with the best hands is the one who releases.
            return max(line, key=lambda p: (getattr(p, "hands", 40), getattr(p, "agility", 50)), default=None)
        matches = [p for p in pool if p.position == position or _plays_as(p) == position]
        return max(matches, key=lambda p: (p.game_energy, p.name), default=None)

    def _channel_defenders(self, side):
        """Defenders the field width split put on one side this snap."""
        team = self.get_defensive_team()
        by_id = self._width_channels_now()["by_id"]
        lineup = [p for p, _r in (self._lineup(team, self._unavailable_in_game(team), "defense") or [])]
        lineup += self._get_defenders_by_group(team)["all"]
        seen, out = set(), []
        for p in lineup:
            if id(p) not in seen and by_id.get(id(p)) == side:
                seen.add(id(p))
                out.append(p)
        return out

    def _take_out_of_play(self, defender, mult=0.3):
        """A defender who followed the wrong man or a decoy. He is no longer
        counted on his side, and rarely makes the play."""
        if defender is None:
            return
        channels = self._width_channels_now()
        side = channels["by_id"].get(id(defender))
        if side in ("left", "right"):
            x0 = getattr(self, "_width_x0", FW.MIDDLE)
            channels["by_id"][id(defender)] = "out"
            channels["counts"][side] -= 1
            channels["value"][side] = round(FW.room_mod(x0, side) + FW.NUMBERS_EFFECT * (
                channels["fair"][side] - channels["counts"][side]), 4)
        self._snap_weight_mod[id(defender)] = mult
        self._snap_trailing.add(id(defender))

    def _cross_call(self, family_value=None):
        """The active cross code call's extra instructions, if this snap's
        family is the one the call designed."""
        event = getattr(self, "_offensive_plan_event", None) or {}
        design = event.get("design") or {}
        cross = design.get("cross")
        if not cross:
            return {}
        if family_value is not None and design.get("family") != family_value:
            return {}
        return cross

    def _cross_count(self, side, unit, key, branch):
        usage = self.__dict__.setdefault(
            "_cross_usage", {s: {"offense": {}, "defense": {}} for s in ("home", "away")})
        bucket = usage[side][unit].setdefault(key, {})
        bucket[branch] = bucket.get(branch, 0) + 1

    def _read_cross_concept(self):
        """Make a cross code call from what the offense sees once the
        defense has set, and resolve the post snap read it depends on."""
        event = getattr(self, "_offensive_plan_event", None)
        if not event:
            return
        design = event.get("design") or {}
        if not design.get("cross_read"):
            return
        pid = event["package_id"]
        team = self.get_offensive_team()
        pool = self._offense_skill(team)
        role = lambda pos: self._cross_role(pos, pool)
        call = self._active_dc_call()
        alignment = call.get("alignment") or self._determine_defense_alignment()
        z = role("Zeroback")
        x0 = getattr(self, "_width_x0", FW.MIDDLE)
        channels = self._width_channels_now()
        counts, fair = channels["counts"], channels["fair"]
        left, right = FW.room(x0, "left"), FW.room(x0, "right")
        short = "left" if left < right - 0.5 else ("right" if right < left - 0.5 else None)
        weak = _XC.weak_side(counts, fair)
        wide = _XC.other(short) if short else _XC.other(weak)
        st = self.state
        off_side = st.possession
        diff = st.home_score - st.away_score
        look = {
            "alignment": alignment,
            "blitz_seen": _XC.perceive_blitz(bool(call.get("blitz")),
                                             _old(getattr(z, "awareness", 35)) if z else 50),
            "down": st.down, "ytg": st.yards_to_go, "fp": st.field_position,
            "score_diff": diff if off_side == "home" else -diff,
            "pending_bonus": (not getattr(self, "_is_bonus_drive", False)
                              and self._bonus_recipient == off_side and self._bonus_drives_remaining > 0),
            "weak": weak, "short": short, "wide": wide,
            "at_hash": FW.hash_label(x0) != "middle",
            "counts": dict(counts), "fair": dict(fair),
            "pressed": {s: FW.pressed(channels, s) for s in ("left", "right")},
            "z_runs": bool(z and getattr(z, "game_zb_style", "") in ("run_dominant", "dual_threat")),
            "has_viper": role("Viper") is not None,
            "personnel": (getattr(self, "_def_personnel", None) or {}).get(
                "away" if off_side == "home" else "home", _DP.BASE),
            # A lateral chain needs room before the sideline: the weak side
            # when it has it, otherwise the wide side.
            "lateral_lane": weak if FW.room(x0, weak) >= 18 else wide,
            "memory": list(self.__dict__.setdefault("_cross_memory", {}).get(pid, ())),
        }
        exch = call.get("package_strength", 0.0) if call.get("package_id") == _XC.D_EXCHANGE else 0.0
        trail = []
        if pid in _XC.CROSSING:
            a, b = (("Wingback", "Slotback") if pid == _XC.FM_SWITCHBACK else ("Viper", "Slotback"))
            attackers = [p for p in (role(a), role(b)) if p is not None]
            defenders = self._channel_defenders(weak)[:2]
            ex = _XC.exchange(attackers, defenders, exch)
            look["exchange"] = ex
            if call.get("package_id") == _XC.D_EXCHANGE:
                self._cross_count(call["defending_side"], "defense", _XC.D_EXCHANGE,
                                  "switched" if ex["switched"] else "missed")
            if ex["switched"] and len(attackers) == 2 and len(defenders) == 2:
                # After the switch each defender has the other man. Record
                # how much faster the man he picked up is (scouting for CF04).
                for d, a_ in ((defenders[0], attackers[1]), (defenders[1], attackers[0])):
                    self._exchange_log[off_side].append({
                        "defender": d.name, "attacker_position": a_.position,
                        "edge": round(_old(a_.speed) - _old(d.speed), 1)})
                del self._exchange_log[off_side][:-12]
            if ex["trailing"] is not None:
                trail.append(ex["trailing"])
        elif pid == _XC.FM_TWIN_TRIGGER:
            h = role("Halfback")
            look["h_ready"] = h is not None and z is not None
            if look["h_ready"]:
                look["bad_snap"] = _XC.bad_snap(h)
        elif pid == _XC.RL_WALL_RETURN:
            near = self._channel_defenders(look["lateral_lane"])
            look["commit"] = _XC.commits(alignment, near[0] if near else None)
            if look["commit"] and near:
                # He jumped the Halfback; the return goes behind him.
                trail.append(near[0])
        elif pid == _XC.CF_PIVOT_TURN:
            edge = self._channel_defenders(wide)
            look["edge_to_z"] = _XC.edge_steps_to_zeroback(alignment, edge[0] if edge else None, z)
            if look["edge_to_z"] and edge:
                # He took the Zeroback; the pitch goes past him.
                trail.append(edge[0])
        elif pid == _XC.CF_DOUBLE_CLEAR:
            dl, dr = self._channel_defenders("left"), self._channel_defenders("right")
            drawn = _XC.decoys_draw([p for p in (role("Wingback"), role("Slotback")) if p is not None],
                                    [dl[0] if dl else None, dr[0] if dr else None])
            look["drawn"] = [d.name for d in drawn]
            if drawn:
                side_of = channels["by_id"].get(id(drawn[0]))
                look["seam"] = side_of if side_of in ("left", "right") else weak
            trail.extend(drawn)
        elif pid == _XC.CF_HANDOFF_PUNISH:
            on = {p.name: p for p in self._channel_defenders("left") + self._channel_defenders("right")}
            best = max((e for e in self._exchange_log[off_side] if e["edge"] >= 6 and e["defender"] in on),
                       key=lambda e: e["edge"], default=None)
            if best and role(best["attacker_position"]) is not None:
                look["mismatch"] = {"attacker_position": best["attacker_position"],
                                    "defender": best["defender"], "edge": best["edge"]}
        elif pid == _XC.RL_SAFE_OUTLET:
            h = role("Halfback")
            look["z_accuracy"] = _old(getattr(z, "kick_accuracy", 35)) if z else 50
            look["outlet_hands"] = _old(getattr(h, "hands", 35)) if h else 40
        out = _XC.design(pid, look)
        for d in trail:
            self._take_out_of_play(d)
        lane = out.get("lane")
        if (call.get("package_id") == _XC.D_EXCHANGE and pid in _XC.FAKES
                and out.get("family") and lane in ("left", "right")):
            # An exchange defense trades men on what it sees. On a fake it
            # trades onto the decoy and leaves the real side a man short.
            if random.random() < 0.35 + 0.40 * exch:
                bit = self._channel_defenders(lane)
                if bit:
                    self._take_out_of_play(bit[0])
                    self._cross_count(call["defending_side"], "defense", _XC.D_EXCHANGE, "bit_on_fake")
        new = {"phase": out["branch"], "formation": design.get("formation")}
        for key in ("family", "kick_pass", "lane"):
            if out.get(key):
                new[key] = out[key]
        if out.get("family"):
            new["cross"] = {k: v for k, v in out.items() if k not in ("family", "kick_pass", "lane")}
            if out.get("mark"):
                self._snap_mark = out["mark"]
        event["design"] = new
        event["cross"] = {
            "book": out.get("book"), "branch": out["branch"], "lane": lane,
            "look": {"alignment": alignment, "blitz_seen": look["blitz_seen"], "weak": weak,
                     "short": short, "counts": look["counts"]},
            "exchange": ({k: v for k, v in look["exchange"].items() if k != "trailing"}
                         if "exchange" in look else None),
            "out_of_play": [d.name for d in trail],
            # What a call that remembers keeps: the side it attacked (the
            # flood side for Mirror Flood) and whether the defense loaded it.
            "memory_lane": out.get("flood", lane),
            "pressed_lane": bool(out.get("flood", lane) in ("left", "right")
                                 and look["pressed"].get(out.get("flood", lane))),
        }
        self._cross_count(off_side, "offense", pid, out["branch"])

    def _slide_and_replace(self, carrier, tackler, yards, family):
        """D04: when a run gets past the first defender, the next one slides
        over to take the ball path. If he makes the stop he gets the tackle
        in place of the beaten defender; either way the slide costs him."""
        call = self._active_dc_call()
        if call.get("package_id") != _XC.D_SLIDE_REPLACE or yards < 10:
            return yards
        def_team = self.get_defensive_team()
        helper = None
        for _ in range(4):
            cand, _label = self.select_run_tackler(def_team, play_family=family)
            if cand is not tackler:
                helper = cand
                break
        if helper is None:
            return yards
        self.drain_player_energy(helper, "tackler")
        side = call["defending_side"]
        if _XC.help_tackle(helper, carrier, call.get("package_strength", 0.0)):
            tackler.game_tackles = max(0, tackler.game_tackles - 1)
            helper.game_tackles += 1
            self._credit_defender(helper)
            self._cross_count(side, "defense", _XC.D_SLIDE_REPLACE, "help_stop")
            return min(yards, random.randint(6, 10))
        self._cross_count(side, "defense", _XC.D_SLIDE_REPLACE, "help_missed")
        return yards

    def _transition_net(self, side):
        """D06 strength for a team: its installed familiarity with Transition
        Net, a standing assignment on live turnovers rather than a snap call."""
        if not (V2_ENGINE_CONFIG.get("team_installation_enabled", True)
                and V2_ENGINE_CONFIG.get("defensive_packages_enabled", True)):
            return 0.0
        team = self.home_team if side == "home" else self.away_team
        unit = (getattr(team, "installation", None) or {}).get("defense", {})
        if team.defense_style not in ("rotation", "drift"):
            return 0.0
        for p in unit.get("packages", ()):
            if p.get("package_id") == _XC.D_TRANSITION_NET:
                tactics = getattr(self, "home_dc_tactics" if side == "home" else "away_dc_tactics", {}) or {}
                fam = max(0.0, min(1.0, float(p.get("familiarity", 0.0))))
                return fam * tactics.get("installation_execution_factor", 1.0)
        return 0.0

    def _turnover_return(self, yards):
        """A live interception return. The team that lost the ball tackles
        with its nearest players when it runs Transition Net; a team that
        runs it holds some of its own blockers back on its takeaways."""
        returning = self.state.possession
        losing = "away" if returning == "home" else "home"
        lose_net, own_net = self._transition_net(losing), self._transition_net(returning)
        if lose_net:
            self._cross_count(losing, "defense", _XC.D_TRANSITION_NET, "live_return_covered")
        if own_net:
            self._cross_count(returning, "defense", _XC.D_TRANSITION_NET, "own_return_held_back")
        call = self._active_dc_call()
        blanket = 0.0
        if call.get("package_id") == _DP.BLANKET and call.get("defending_side") == returning:
            # Blanket: set deep, the takeaway team counterattacks.
            blanket = call.get("package_strength", 0.0)
            self._scheme_count(returning, _DP.BLANKET, "counterattack_return")
        if not (lose_net or own_net or blanket):
            return yards
        return max(0, int(round(yards * (1 - 0.30 * lose_net) * (1 - 0.10 * own_net)
                                * (1 + _DP.BLANKET_RETURN * blanket))))

    def _cross_code_names(self):
        from .playbook_catalog import get_package
        names = {}
        for units in getattr(self, "_cross_usage", {}).values():
            for rows in units.values():
                for pid in rows:
                    try:
                        names[pid] = get_package(pid)["name"]
                    except KeyError:
                        names[pid] = pid
        return names

    def _record_cross_memory(self, play):
        """Calls that remember a response keep this snap's branch and side."""
        event = getattr(self, "_offensive_plan_event", None) or {}
        pid = event.get("package_id")
        info = event.get("cross")
        if pid not in _XC.REMEMBERS or not info:
            return
        if (play.penalty and play.penalty.nullified) or play.snap_possession != self.state.possession:
            return
        memory = self.__dict__.setdefault("_cross_memory", {}).setdefault(pid, [])
        memory.append({"branch": info["branch"], "lane": info.get("memory_lane"),
                       "pressed": info.get("pressed_lane", False)})
        del memory[:-2]

    def _miss_turnover_margin(self):
        """Extra kick success a coach wants on 4th and 5th down when a miss
        would give the ball away (rule study only)."""
        if (V2_ENGINE_CONFIG.get("missed_snap_kick_turnover", False)
                and V2_ENGINE_CONFIG.get("missed_snap_kick_turnover_coaches_adapt", True)):
            return 0.15
        return 0.0

    def _planned_choice(self, category):
        design = (getattr(self, "_offensive_plan_event", None) or {}).get("design")
        if design:
            return design.get(category)
        # An opening script call, or a staff suggestion the caller took,
        # steers the same selectors when no package design is active.
        call = getattr(self, "_script_call", None) or getattr(self, "_suggested_call", None) or {}
        return call.get(category)

    # ── Mid-game caller changes and suggestions (casebook case 10) ──
    def _midgame(self):
        return self.__dict__.setdefault("_midgame_log", {
            "home": {"caller_changes": [], "suggestions": []},
            "away": {"caller_changes": [], "suggestions": []},
            "pending": {}})

    def _halftime_caller_change(self):
        if not (V2_ENGINE_CONFIG.get("midgame_calls_enabled", True)
                and V2_ENGINE_CONFIG.get("coach_tactics_enabled", True)):
            return
        from .coach_handoff import halftime_change, tactics_for
        log = self._midgame()
        for side in ("home", "away"):
            staff = self._home_coaching_staff if side == "home" else self._away_coaching_staff
            own = self.state.home_score if side == "home" else self.state.away_score
            opp = self.state.away_score if side == "home" else self.state.home_score
            rng = random.Random(f"midgame:{self.seed}:{side}")
            change = halftime_change(staff, own, opp, rng)
            if not change:
                continue
            tactics = tactics_for(staff, change["to"])
            if V2_ENGINE_CONFIG.get("team_installation_enabled", True):
                from .team_installation import apply_installation_to_offense
                team = self.home_team if side == "home" else self.away_team
                tactics = apply_installation_to_offense(tactics, getattr(team, "installation", None))
            if side == "home":
                self.home_oc_tactics = tactics
            else:
                self.away_oc_tactics = tactics
            log[side]["caller_changes"].append({
                "quarter": 3, "from_id": change["from"].coach_id, "to_id": change["to"].coach_id,
                "from_name": _coach_name(change["from"]), "to_name": _coach_name(change["to"]),
                "direction": change["direction"], "reason": change["reason"],
                "score": [own, opp]})

    def _between_series(self):
        if not V2_ENGINE_CONFIG.get("midgame_calls_enabled", True) or not self.drive_log:
            return
        drive = self.drive_log[-1]
        side = drive.get("team")
        if side not in ("home", "away") or drive.get("result") in ("touchdown", "successful_kick"):
            return
        staff = (self._home_coaching_staff if side == "home" else self._away_coaching_staff) or {}
        tactics = self.home_oc_tactics if side == "home" else self.away_oc_tactics
        hc, oc = staff.get("head_coach"), staff.get("oc")
        if hc is None or oc is None or not tactics:
            return
        calling = hc if tactics.get("coach_id") == hc.coach_id else oc
        adviser = oc if calling is hc else hc
        from .coach_handoff import accepts, suggestion
        plays = [(p.play_family, p.yards_gained) for p in self.play_log
                 if getattr(p, "snap_possession", p.possession) == side
                 and p.play_type in ("run", "kick_pass", "lateral_chain")
                 and not (p.penalty and getattr(p.penalty, "nullified", False))]
        idea = suggestion(plays)
        if not idea:
            return
        log = self._midgame()
        rng = random.Random(f"suggest:{self.seed}:{side}:{len(self.drive_log)}")
        taken = accepts(calling, rng)
        entry = {"quarter": self.state.quarter, "by_id": adviser.coach_id,
                 "by_name": _coach_name(adviser), "caller_id": calling.coach_id,
                 **idea, "accepted": taken, "used": False, "yards": None}
        log[side]["suggestions"].append(entry)
        if taken:
            log["pending"][side] = entry

    def _next_suggested_call(self):
        side = self.state.possession
        entry = self._midgame()["pending"].get(side)
        if not entry or self._possession_snap_count != 1:
            return None
        from .coach_script import interrupt_reason
        st = self.state
        if interrupt_reason(st.down, st.yards_to_go, st.quarter, st.time_remaining,
                            self._get_score_diff(), st.kick_mode, st.field_position):
            return None
        return {"family": entry["family"], "entry": entry}

    def _finish_suggested_call(self, play):
        call = getattr(self, "_suggested_call", None)
        if not call:
            return
        if play.penalty and (play.play_type == "penalty" or play.penalty.nullified):
            return
        entry = call["entry"]
        self._midgame()["pending"].pop(play.snap_possession, None)
        if play.play_family == entry["family"]:
            entry["used"], entry["yards"] = True, play.yards_gained
            play.suggested_call = {k: entry[k] for k in ("by_name", "family", "yards")}

    def _midgame_summary(self):
        from .coach_handoff import POLICY_VERSION
        log = self.__dict__.get("_midgame_log")
        if not log:
            return {}
        return {side: {"policy_version": POLICY_VERSION, **log[side]} for side in ("home", "away")}

    # ── Opening scripts (casebook case 3) ──
    def _opening_script(self, side):
        scripts = self.__dict__.setdefault("_scripts", {})
        if side not in scripts:
            from .coach_script import build_script
            tactics = self.home_oc_tactics if side == "home" else self.away_oc_tactics
            style = self.home_style if side == "home" else self.away_style
            calls = build_script((tactics or {}).get("coach_id"), style.get("weights", {}),
                                 style.get("formation_weights", {}))
            scripts[side] = {"calls": calls, "next": 0, "used": [], "skipped": {},
                             "observations": [], "answers": {}, "answer_uses": 0,
                             "answered_drive": None}
        return scripts[side]

    def _next_script_call(self):
        """The scripted call for this snap, an answer call, or None."""
        from .coach_script import interrupt_reason
        st = self.state
        if st.quarter > 2 or not V2_ENGINE_CONFIG.get("opening_scripts_enabled", True):
            return None
        script = self._opening_script(st.possession)
        if not script["calls"]:
            return None
        reason = interrupt_reason(st.down, st.yards_to_go, st.quarter, st.time_remaining,
                                  self._get_score_diff(), st.kick_mode, st.field_position)
        if script["next"] < len(script["calls"]):
            call = dict(script["calls"][script["next"]])
            call.update(kind="script", index=script["next"])
            if reason:
                script["skipped"][reason] = script["skipped"].get(reason, 0) + 1
                self._script_trace = {**call, "status": reason}
                return None
            self._script_trace = {**call, "status": "scripted"}
            return call
        # Script done: on a drive's first snap, go to the call that beat the
        # front this defense showed last.
        front = self.__dict__.get("_last_front_seen", {}).get(st.possession)
        answer = script["answers"].get(front)
        drive_id = getattr(self, "_analytics_possession_id", None)
        if (answer and not reason and self._possession_snap_count == 1
                and script["answered_drive"] != drive_id):
            script["answered_drive"] = drive_id
            call = {**answer, "kind": "answer", "front": front}
            self._script_trace = {**call, "status": "answer"}
            return call
        self._script_trace = None
        return None

    def _finish_script(self, play):
        call = getattr(self, "_script_call", None)
        trace = getattr(self, "_script_trace", None)
        self._script_trace = None
        dc = getattr(play, "defensive_call", None) or {}
        side = play.snap_possession
        if dc.get("alignment") and play.play_type not in ("penalty", "kneel"):
            self.__dict__.setdefault("_last_front_seen", {})[side] = dc["alignment"]
        if trace is None:
            return
        script = self._opening_script(side)
        if call is None:
            play.script = trace
            return
        if play.penalty and (play.play_type == "penalty" or play.penalty.nullified):
            play.script = {**trace, "status": "penalty"}
            return
        ran = (play.play_family == call["family"]
               and (call["family"] != "kick_pass"
                    or getattr(play, "kick_pass_subfamily", None) in (None, call.get("kick_pass"))))
        if not ran:
            # The engine made a different call (a kick or an unavailable
            # action). The scripted call stays next in line.
            script["skipped"]["game_action"] = script["skipped"].get("game_action", 0) + 1
            play.script = {**trace, "status": "game_action"}
            return
        if call["kind"] == "script":
            obs = {**{k: call[k] for k in ("probe", "family", "formation", "kick_pass") if k in call},
                   "front": dc.get("alignment"), "yards": play.yards_gained, "result": play.result}
            script["observations"].append(obs)
            script["used"].append(call["probe"])
            script["next"] += 1
            if script["next"] >= len(script["calls"]):
                from .coach_script import best_answer
                script["answers"] = best_answer(script["observations"])
            play.script = {**trace, "front": obs["front"], "yards": play.yards_gained}
        else:
            script["answer_uses"] += 1
            play.script = {**trace, "yards": play.yards_gained}

    def _script_summary(self):
        from .coach_script import POLICY_VERSION
        out = {}
        for side, script in (self.__dict__.get("_scripts") or {}).items():
            out[side] = {"policy_version": POLICY_VERSION,
                         "calls": [c["probe"] for c in script["calls"]],
                         "used": script["used"], "skipped": script["skipped"],
                         "observations": script["observations"],
                         "answers": {k: v["probe"] for k, v in script["answers"].items()},
                         "answer_uses": script["answer_uses"]}
        return out

    def _record_offensive_setup(self, play):
        from .offensive_concepts import SEQUENCES

        event = self._offensive_plan_event or {}
        pid = event.get("package_id")
        if pid not in SEQUENCES or play.play_type not in ("run", "kick_pass", "lateral_chain"):
            return
        if (play.penalty and play.penalty.nullified) or play.snap_possession != self.state.possession:
            return
        design = event["design"]
        if any(event["choices"].get(key) != design[key]
               for key in ("formation", "family", "kick_pass") if key in design):
            return
        if design["phase"] != "setup":
            self._offensive_setup.pop(pid, None)
            return
        call = self._active_defensive_call or {}
        alignment = call.get("alignment") or self._determine_defense_alignment()
        # Pressed means the defense loaded the setup side with more than
        # its share of players (field_width.py), or sent a blitz.
        pressed = FW.pressed(self._width_channels_now(), design["lane"]) or bool(call.get("blitz"))
        history = self._offensive_setup.setdefault(pid, [])
        history.append({"lane": design["lane"], "pressed": pressed,
                        "alignment": alignment, "blitz": bool(call.get("blitz"))})
        del history[:-2]
        event["setup_response"] = "pressed" if pressed else "held_width"

    def _oc_bias(self, key: str) -> Dict:
        """Use the same optional plan throughout this snap's three choices."""
        from .team_installation import offensive_plan_bias
        package = getattr(self, "_active_offensive_plan", None)
        bias = offensive_plan_bias(self._current_oc_tactics(), key, package)
        if key == "family_bias" and V2_ENGINE_CONFIG.get("defensive_personnel_enabled", True):
            # The play caller sees the defense's personnel at the dead ball
            # (engine/defensive_personnel.py); a sharper one leans harder.
            def_sk = "away" if self.state.possession == "home" else "home"
            pers = (getattr(self, "_def_personnel", None) or {}).get(def_sk, _DP.BASE)
            if pers != _DP.BASE:
                oc_q = self._coaching_mods().get("instincts_factor", 0.5)
                for family, delta in _DP.offense_response(pers).items():
                    bias[family] = bias.get(family, 0.0) + delta * (0.5 + oc_q)
        if key == "family_bias" and package:
            from .clinic_playbook import clinic_read
            read, changes = clinic_read(package, self._active_dc_call().get("alignment"))
            if read is None:
                from .delta_playbook import read as delta_read
                read, changes = delta_read(package["package_id"], self._active_dc_call().get("alignment"))
            for family, delta in changes.items():
                bias[family] = bias.get(family, 0.0) + delta
            if read and self._offensive_plan_event is not None:
                self._offensive_plan_event["clinic_read"] = read
        return bias

    def _finish_offensive_plan(self, play):
        event = self._offensive_plan_event
        if event is None:
            return
        from .team_installation import offensive_plan_matches
        usage = self._coach_tactics_usage[event["offense_side"]]
        eligible = usage.setdefault("packages_eligible", {})
        for pid in event["eligible"]:
            eligible[pid] = eligible.get(pid, 0) + 1
        pkg = self._active_offensive_plan
        if pkg:
            pid = pkg["package_id"]
            selected = usage.setdefault("packages", {})
            selected[pid] = selected.get(pid, 0) + 1
            matches = offensive_plan_matches(pkg, event["choices"])
            event["matches"] = matches
            event["family_matched"] = matches.get("family", False)
            if event["family_matched"]:
                family_counts = usage.setdefault("packages_family_matched", {})
                family_counts[pid] = family_counts.get(pid, 0) + 1
            if matches and all(matches.values()) and event["family_matched"]:
                complete = usage.setdefault("packages_all_matched", {})
                complete[pid] = complete.get(pid, 0) + 1
        play.offensive_call = event
        design = event.get("design", {})
        if (getattr(play, "special_teams_event", None) or {}).get("placement") == "corner":
            play.description = f"PINDOWN CHASE · {play.description}"
        if event.get("family_matched") and design.get("lane") and play.play_type in ("run", "kick_pass"):
            lane = design["lane"]
            phase = design["phase"]
            play.description = f"{phase.upper()} {lane.upper()} · {play.description}"

    def _package_context(self, score_diff):
        st = self.state
        team = self.get_defensive_team()
        on_field = self._on_field(team, self._unavailable_in_game(team), "defense")
        energy = (sum(p.game_energy for p in on_field) / len(on_field)
                  if on_field else None)
        self._snap_defense_energy = energy
        offense = self.get_offensive_team()
        offense_on = self._on_field(offense, self._unavailable_in_game(offense), "offense")
        offense_energy = sum(p.game_energy for p in offense_on)/len(offense_on) if offense_on else None
        side = "away" if st.possession == "home" else "home"
        recent = self._recent_defensive_plays[side]
        n = max(8, len(recent))  # do not overreact to one early play
        delta = dict(getattr(self, "_delta_playbook_context", {}) or {})
        if delta.get("delta_bucket") in ("power_play", "penalty_kill"):
            candidates = self._kicker_candidates(offense)
            kicker = max(candidates, key=lambda p: p.kicking) if candidates else None
            delta["delta_drop_success"] = self._drop_kick_success(110-st.field_position, self._kick_skill(kicker.kicking)) if kicker else 0.0
            delta["delta_retained_miss"] = getattr(self, "_delta_retained_miss", False)
            delta["delta_defense_school"] = self._current_defense_name()
        off = st.possession
        predicted, confidence, _samples = _XC.predict_next(
            self.__dict__.setdefault("_family_transitions", {"home": {}, "away": {}})[off],
            self.__dict__.setdefault("_last_family", {"home": None, "away": None})[off])
        return {**delta, "recent_kick_rate": sum(x[0] for x in recent)/n,
                "recent_cross_rate": sum(x[5] for x in recent if len(x) > 5)/n,
                "recent_second_runner_rate": sum(x[6] for x in recent if len(x) > 6)/n,
                "recent_cutback_rate": sum(x[7] for x in recent if len(x) > 7)/n,
                "set_breaker_predicted": predicted, "set_breaker_confidence": confidence,
                "recent_star_rate": sum(x[9] for x in recent if len(x) > 9)/n,
                "field_position": st.field_position, "quarter": st.quarter,
                "at_hash": FW.hash_label(getattr(self, "_width_x0", FW.MIDDLE)) != "middle",
                "recent_deep_rate": sum(x[1] for x in recent)/n,
                "recent_explosive_rate": sum(x[2] for x in recent)/n,
                "recent_perimeter_rate": sum(x[3] for x in recent)/n,
                "recent_lateral_rate": sum(x[4] for x in recent)/n,
                "offense_energy": offense_energy,
                "down": st.down, "yards_to_go": st.yards_to_go,
                "field_position": st.field_position, "quarter": st.quarter,
                "time_remaining": st.time_remaining, "score_diff": score_diff,
                "drive_play_index": self._possession_snap_count,
                "drive_start": self._drive_origin, "defense_energy": energy,
                "pending_bonus": (not getattr(self, "_is_bonus_drive", False)
                                  and self._bonus_recipient == st.possession
                                  and self._bonus_drives_remaining > 0)}

    def _record_oc_choice(self, category: str, value: str):
        """Track choices by offensive side, independent of resulting turnovers."""
        if not self._current_oc_tactics():
            return
        bucket = self._coach_tactics_usage[self.state.possession][category]
        bucket[value] = bucket.get(value, 0) + 1
        event = getattr(self, "_offensive_plan_event", None)
        if event is not None:
            event["choices"][category] = value

    def _coach_tactics_summary(self, side: str) -> Dict:
        tactics = self.home_oc_tactics if side == "home" else self.away_oc_tactics
        if not tactics:
            return {}
        return {
            "oc_id": tactics["coach_id"],
            "play_caller_id": tactics["coach_id"],
            "employed_oc_id": getattr(((self._home_coaching_staff if side == "home" else self._away_coaching_staff) or {}).get("oc"),"coach_id",None),
            "signature": tactics["signature"],
            "authority": tactics["authority"],
            "featured_position": tactics["featured_position"],
            "selected": dict(self._coach_tactics_usage[side]),
            "installation": tactics.get("installation", {}),
        }

    def _current_dc_tactics(self) -> Dict:
        """The current defending side's persistent coordinator profile."""
        if self.state.possession == "home":
            return getattr(self, "away_dc_tactics", {})
        return getattr(self, "home_dc_tactics", {})

    def _begin_defensive_call(self, formation: str):
        """Choose ONE defensive posture from known pre-snap information.

        The DC sees the offense's formation, down and distance. She does
        NOT see which play family the offense will select. Pressure and
        alignment have existing contest/risk consequences in this engine.
        """
        tactics = self._current_dc_tactics()
        self._active_defensive_call = None
        if not tactics:
            return
        from .coach_tactics import defensive_alignment_weights, defensive_blitz_probability
        def_side = "away" if self.state.possession == "home" else "home"
        scheme = self._current_defense()
        original_alignment = DEFENSE_ALIGNMENT_MAP.get(
            scheme.get("label", "Base Defense"), "balanced")
        weights = defensive_alignment_weights(
            original_alignment, tactics, formation=formation,
            yards_to_go=self.state.yards_to_go)
        rng = (self._away_dc_tactics_rng if def_side == "away"
               else self._home_dc_tactics_rng)
        # Only installed packages need eligibility evaluated. Evaluate even
        # when package execution is disabled, for matched benchmark controls.
        team = self.home_team if def_side == "home" else self.away_team
        unit = (getattr(team, "installation", None) or {}).get("defense", {})
        situations = set()
        context = {}
        if unit.get("packages") or hasattr(self, "_defensive_commitment_rng"):
            from .team_installation import active_situations
            diff = self.state.home_score - self.state.away_score
            context = self._package_context(diff if def_side == "home" else -diff)
            context["formation_seen"] = formation
            situations = active_situations(context)
        package = self._choose_defensive_package(def_side, tactics, situations, context)
        if package:
            # Blend toward an existing posture; never add a second contest.
            strength = package["strength"]
            target = package["alignment"]
            total = sum(weights.values())
            weights = {a: w * (1.0 - 0.85 * strength) for a, w in weights.items()}
            weights[target] += total * 0.85 * strength
        weights = self._program_choice_bias(def_side, "defense", weights)
        alignment = rng.choices(list(weights), weights=list(weights.values()), k=1)[0]
        blitz_chance = defensive_blitz_probability(
            STYLE_BLITZ_CHANCE.get(self._current_defense_name(), 0.10),
            tactics, alignment)
        if package:
            blitz_chance = max(0.02, min(0.65, blitz_chance +
                package["blitz_shift"] * package["strength"]))
        blitz = rng.random() < blitz_chance
        call = {"defending_side": def_side, "play_caller_id": tactics.get("coach_id"),
                "formation_seen": formation, "alignment": alignment, "blitz": blitz,
                "situations": sorted(situations)}
        if hasattr(self, "_defensive_commitment_rng"):
            from .defensive_commitments import rush_commitment
            intended = rush_commitment(self._defensive_commitment_rng[def_side],
                self._current_defense_name(), blitz, package, tactics, context, formation)
            call["intended_rushers"] = intended
            call["blitz"] = blitz = intended >= 3
            call["tactical_context"] = context
        if package:
            call["package_id"] = package["package_id"]
            if package["package_id"].startswith("pk_"):
                call["delta_bucket"] = context.get("delta_bucket")
                call["delta_cost"] = context.get("delta_cost")
            call["package_strength"] = package["strength"]
            call["package_eligibility"] = package["eligibility"]
            if package["package_id"] == _DP.TRIANGLE_TWO:
                self._assign_marks(call)
            call["package_familiarity"] = package["familiarity"]
            call["package_focus"] = package["focus"]
            if package["package_id"] == _XC.D_SET_BREAKER:
                # Commit to the family this offense has run after its last
                # one; it does not see the call, only the pattern so far.
                run, kick = _XC.set_breaker_deltas(package.get("predicted"))
                call["set_breaker_predicted"] = package.get("predicted")
                call["dynamic_run_deltas"] = run
                call["dynamic_kick_deltas"] = kick
        self._active_defensive_call = call
        counters = self._dc_tactics_usage[def_side]
        counters["calls"] += 1
        counters["alignments"][alignment] = counters["alignments"].get(alignment, 0) + 1
        counters["blitz_calls"] += int(blitz)

    _DEFENSIVE_PACKAGE_POSTURES = {
        "fortress_goal_line_stand": ("stacked", -0.04, ["dive_option", "power"]),
        "fortress_short_yardage_wall": ("stacked", -0.04, ["dive_option", "power"]),
        "lockdown_kick_range_shell": ("spread", -0.06, ["kick_pass"]),
        "lockdown_long_yardage_bracket": ("spread", -0.06, ["kick_pass"]),
        "drift_prevent": ("spread", -0.08, ["kick_pass", "lateral_spread"]),
        "blitz_short_yardage_pressure": ("aggressive", 0.10, ["dive_option", "power", "sweep_option"]),
        "rugby_rush_line": ("aggressive", 0.06, ["sweep_option", "speed_option", "lateral_spread"]),
        "afl_kick_in_press": ("aggressive", 0.06, ["kick_pass"]),
        "lax_ride": ("aggressive", 0.08, ["speed_option", "viper_jet", "kick_pass"]),
        "swarm_containment": ("spread", -.06, ["sweep_option", "speed_option", "viper_jet"]),
        "shadow_robber": ("spread", -.05, ["kick_pass"]),
        "chaos_lateral_trap": ("spread", -.04, ["lateral_spread"]),
        "cape_cod_trap": ("spread", -.03, ["lateral_spread", "sweep_option", "speed_option"]),
        "predator_exhaustion_press": ("aggressive", .14, ["kick_pass", "speed_option"]),
    }

    def _choose_defensive_package(self, side: str, tactics: Dict, situations=None, context=None):
        """Choose at most one installed package before the play family is known."""
        if not (V2_ENGINE_CONFIG.get("team_installation_enabled", True)
                and V2_ENGINE_CONFIG.get("defensive_packages_enabled", True)):
            return None
        team = self.home_team if side == "home" else self.away_team
        unit = (getattr(team, "installation", None) or {}).get("defense", {})
        if unit.get("coach_id") != tactics.get("coach_id") or unit.get("family") != team.defense_style:
            return None
        from .team_installation import active_situations
        from .playbook_catalog import get_package
        # The installation record was roster-filtered by sync_installation using
        # league-normalized personnel profiles. Do not compare raw fresh ratings
        # with the catalog's file-scale thresholds here.
        if context is None:
            st = self.state
            diff = st.home_score - st.away_score
            context = self._package_context(diff if side == "home" else -diff)
        if situations is None:
            situations = active_situations(context)
        from .defensive_commitments import eligibility, execution_strength, PRESS_PACKAGES, COVER_PACKAGES
        # Existing alignments have real run-direction costs. The focus is a
        # finite read allocation, not a universal defense multiplier.
        from .delta_playbook import POSTURES, PK, weight as delta_weight
        effects = {**self._DEFENSIVE_PACKAGE_POSTURES, **POSTURES, **_XC.POSTURES, **_DP.POSTURES}
        # Drive-specific packages have primary and lower-frequency secondary triggers.
        choices = []
        counts = self._defensive_package_usage[side]
        for installed in sorted(unit.get("packages", []), key=lambda p: p.get("package_id", "")):
            pid = installed.get("package_id")
            if pid not in effects:
                continue
            pkg = get_package(pid)
            tier = eligibility(pid, situations, context, pkg["situation_tags"])
            if not tier or team.defense_style not in pkg["compatible_families"]:
                continue
            familiarity = max(0.0, min(1.0, float(installed.get("familiarity", 0.0))))
            familiarity *= tactics.get("installation_execution_factor", 1.0)
            if familiarity <= 0:
                continue
            counts["eligible"][pid] = counts["eligible"].get(pid, 0) + 1
            alignment, shift, focus = effects[pid]
            if pid == _XC.D_SET_BREAKER:
                alignment = _XC.set_breaker_alignment(context.get("set_breaker_predicted"))
            strength = execution_strength(familiarity, context.get("defense_energy"), tactics.get("authority", .65))
            pressure = tactics.get("pressure_bias", 0.0)
            preference = 1 + (3*pressure if pid in PRESS_PACKAGES else -3*pressure if pid in COVER_PACKAGES else 2*tactics.get("run_support_bias",0.0))
            if pid in PK:
                preference *= delta_weight(pid, context)
            choices.append({"package_id": pid, "familiarity": familiarity, "strength": strength,
                            "eligibility": tier, "weight": familiarity*tier*max(.5, preference),
                            "alignment": alignment, "blitz_shift": shift, "focus": focus,
                            "predicted": context.get("set_breaker_predicted") if pid == _XC.D_SET_BREAKER else None})
        if not choices:
            return None
        rng = self._defensive_package_rng[side]
        # Keep the base call available even at full installation. Competition
        # between packages does not inflate the overall activation probability.
        if rng.random() >= 0.90 * max(p["familiarity"]*p["eligibility"] for p in choices):
            return None
        preferred = (unit.get("custom_book") or {}).get("preferred")
        selected = next((p for p in choices if p["package_id"] == preferred), None)
        if selected is None:
            selected = rng.choices(choices, weights=[p["weight"] for p in choices], k=1)[0]
        pid = selected["package_id"]
        counts["selected"][pid] = counts["selected"].get(pid, 0) + 1
        if selected["eligibility"] < 1:
            counts["secondary_selected"][pid] = counts["secondary_selected"].get(pid, 0) + 1
        return selected

    # Package effects redistribute existing contest strength. Positive run
    # deltas concede yards; positive kick deltas concede completion chance.
    # The trade-off is explicit even if the opponent avoids the favored play.
    _PACKAGE_RUN_DELTAS = {
        "fortress_goal_line_stand": {"dive_option": -.40, "power": -.38, "sweep_option": .32, "speed_option": .28, "lateral_spread": .32},
        "fortress_short_yardage_wall": {"dive_option": -.35, "power": -.33, "sweep_option": .28, "speed_option": .24, "counter": .28, "lateral_spread": .25},
        "lockdown_kick_range_shell": {"dive_option": .24, "power": .26},
        "lockdown_long_yardage_bracket": {"dive_option": .26, "power": .28, "draw": .22},
        "drift_prevent": {"dive_option": .22, "power": .22, "draw": .20, "lateral_spread": -.12},
        "blitz_short_yardage_pressure": {"dive_option": -.34, "power": -.32, "sweep_option": -.18, "counter": .38, "draw": .40},
        "rugby_rush_line": {"sweep_option": -.32, "speed_option": -.32, "lateral_spread": -.35, "counter": .26},
        "afl_kick_in_press": {"counter": .26, "draw": .24},
        "lax_ride": {"speed_option": -.26, "viper_jet": -.26, "counter": .30, "draw": .30},
        "swarm_containment": {"sweep_option": -.35, "speed_option": -.30, "viper_jet": -.30, "power": .25, "dive_option": .25},
        "shadow_robber": {"power": .22, "dive_option": .20},
        "chaos_lateral_trap": {"lateral_spread": -.15, "power": .25, "dive_option": .24},
        # Cape Cod: the sideline and the cutback lane are closed; the deep
        # far side defender leaves the middle thinner.
        "cape_cod_trap": {"lateral_spread": -.20, "sweep_option": -.28, "speed_option": -.26,
                          "counter": -.22, "power": .28, "dive_option": .26, "draw": .22},
        "predator_exhaustion_press": {"speed_option": -.22, "power": .24, "dive_option": .20, "draw": .32},
    }
    _PACKAGE_KICK_DELTAS = {
        "fortress_goal_line_stand": {"quick_kick": .12, "kick_lateral": .10},
        "fortress_short_yardage_wall": {"quick_kick": .10, "kick_lateral": .08},
        "lockdown_kick_range_shell": {"territory": -.15, "bomb": -.16, "quick_kick": .045},
        "lockdown_long_yardage_bracket": {"territory": -.12, "bomb": -.20, "quick_kick": -.045},
        "drift_prevent": {"bomb": -.18, "territory": -.08, "quick_kick": .10, "kick_lateral": .08},
        "blitz_short_yardage_pressure": {"quick_kick": .09, "bomb": .12},
        "rugby_rush_line": {"quick_kick": .14, "kick_lateral": .08},
        "afl_kick_in_press": {"quick_kick": -.14, "territory": -.10, "bomb": .16},
        "lax_ride": {"quick_kick": -.08, "territory": -.05, "bomb": .14},
        "shadow_robber": {"territory": -.18, "quick_kick": -.05, "bomb": .16},
        "chaos_lateral_trap": {"quick_kick": .13, "kick_lateral": .06},
        "cape_cod_trap": {"quick_kick": .12, "territory": -.08},
        "predator_exhaustion_press": {"quick_kick": -.12, "territory": -.09, "bomb": .18},
    }
    _PACKAGE_EXPLOSIVE_DELTA = {"drift_prevent": -.45, "lockdown_long_yardage_bracket": -.15,
        "blitz_short_yardage_pressure": .28, "afl_kick_in_press": .24, "lax_ride": .20,
        "predator_exhaustion_press": .30}

    def _called_run_delta(self, family):
        call = self._active_dc_call()
        if not call:
            return 0.0
        baseline = ALIGNMENT_VS_PLAY.get((call["alignment"], family.value), 0.0)
        if call.get("package_id"):
            from .delta_playbook import RUN
            table = call.get("dynamic_run_deltas") or {**self._PACKAGE_RUN_DELTAS, **RUN, **_XC.RUN, **_DP.RUN}.get(call["package_id"], {})
            target = table.get(family.value, baseline)
            strength = call.get("package_strength", call["package_familiarity"])
            delta = baseline + strength * (target - baseline)
            call["run_alignment_delta"] = baseline
            call["run_tactical_delta"] = delta
            return delta
        return baseline

    def _called_kick_delta(self, subfamily):
        call = self._active_dc_call()
        if not call or not call.get("package_id"):
            return 0.0
        from .delta_playbook import KICK
        table = call.get("dynamic_kick_deltas") or {**self._PACKAGE_KICK_DELTAS, **KICK, **_XC.KICK, **_DP.KICK}.get(call["package_id"], {})
        delta = table.get(subfamily.value, 0.0)
        delta *= call.get("package_strength", call["package_familiarity"])
        call["kick_tactical_delta"] = delta
        return delta

    def _active_dc_call(self) -> Dict:
        """Do not apply a past snap's call after a change of possession."""
        call = getattr(self, "_active_defensive_call", None)
        expected = "away" if self.state.possession == "home" else "home"
        if call and call.get("defending_side") == expected:
            return call
        return {}

    def _rush_summary(self, side: str) -> Dict:
        """Game totals from resolved kick-pass attempts, not all called blitzes."""
        out = {"attempts": 0, "pressures": 0, "hurries": 0, "sacks": 0,
               "rushers_committed": 0, "by_count": {}, "by_player": {}}
        for play in self.play_log:
            event = getattr(play, "rush_event", None)
            if not event or event["defending_side"] != side or "outcome" not in event:
                continue
            out["attempts"] += 1
            out["pressures"] += int(event["pressure"])
            out["hurries"] += int(event["outcome"] == "hurry")
            out["sacks"] += int(event["outcome"] == "sack")
            out["rushers_committed"] += event["rusher_count"]
            bucket = out["by_count"].setdefault(str(event["rusher_count"]),
                {"attempts": 0, "pressures": 0, "hurries": 0, "sacks": 0, "completions": 0})
            bucket["attempts"] += 1
            bucket["pressures"] += int(event["pressure"])
            bucket["hurries"] += int(event["outcome"] == "hurry")
            bucket["sacks"] += int(event["outcome"] == "sack")
            bucket["completions"] += int(event["completed"])
            for label in event["rushers"]:
                player = out["by_player"].setdefault(label, {"rush_snaps": 0, "lead_hurries": 0, "sacks": 0})
                player["rush_snaps"] += 1
                if label == event["rusher"]:
                    player["lead_hurries"] += int(event["outcome"] == "hurry")
                    player["sacks"] += int(event["outcome"] == "sack")
        return out

    def _dc_tactics_summary(self, side: str) -> Dict:
        tactics = (getattr(self, "home_dc_tactics", {}) if side == "home"
                   else getattr(self, "away_dc_tactics", {}))
        if not tactics:
            return {}
        used = self._dc_tactics_usage[side]
        return {
            "dc_id": tactics["coach_id"], "signature": tactics["signature"],
            "play_caller_id": tactics["coach_id"],
            "employed_dc_id": getattr(((self._home_coaching_staff if side == "home" else self._away_coaching_staff) or {}).get("dc"),"coach_id",None),
            "authority": tactics["authority"],
            "installation_execution_factor": tactics.get("installation_execution_factor", 1.0),
            "coverage_focus": tactics["coverage_focus"],
            "read_focus": list(tactics["read_focus"]), "calls": used["calls"],
            "alignments": dict(used["alignments"]),
            "blitz_calls": used["blitz_calls"],
            "packages": self._defensive_package_usage[side],
            "read_attempts": dict(used["read_attempts"]),
            "read_successes": dict(used["read_successes"]),
        }

    def _coaching_mods(self) -> Dict:
        """Return coaching modifiers for the team currently on offense."""
        if self.state.possession == "home":
            return self.home_coaching_mods
        return self.away_coaching_mods

    def _def_coaching_mods(self) -> Dict:
        """Return coaching modifiers for the team currently on defense."""
        if self.state.possession == "home":
            return self.away_coaching_mods
        return self.home_coaching_mods

    def _def_dc_gameplan(self) -> Dict[str, float]:
        """Return the DC gameplan for the team currently on defense."""
        if self.state.possession == "home":
            return self.away_dc_gameplan
        return self.home_dc_gameplan

    def _get_play_family_adaptation(self, play_family) -> float:
        """V2.4: Play-family adaptation — the "Solved Puzzle" mechanic.

        When an offense repeats the same play family too often (same DC category),
        the defensive coordinator's instincts kick in and suppress that family.

        Thresholds:
          - 3+ times in a single drive  → adaptation roll
          - 8+ times in a half          → adaptation roll (if not already solved)

        DC instincts determine how fast the puzzle is solved:
          - instincts 90+ → "solves" in 2 plays (threshold reduced)
          - instincts 50  → standard threshold (3 drive / 8 half)
          - instincts 30  → needs 4+ per drive to trigger

        Once solved, that family gets +15% yardage suppression for the game.
        Counter: if the offense switches to a completely different family for
        3+ consecutive plays, one solved family begins to decay (loses suppression).

        Returns a multiplier (1.0 = no effect, 0.85 = 15% suppression).
        """
        if play_family is None:
            return 1.0

        # Map the play family to DC category
        dc_type = PLAY_FAMILY_TO_DC_TYPE.get(play_family)
        if not dc_type:
            return 1.0

        # Get the right tracking dicts based on who's on offense
        if self.state.possession == "home":
            freq_drive = self._home_family_freq_drive
            freq_half = self._home_family_freq_half
            solved = self._home_solved_families   # away DC solved these vs home offense
        else:
            freq_drive = self._away_family_freq_drive
            freq_half = self._away_family_freq_half
            solved = self._away_solved_families   # home DC solved these vs away offense

        # If already solved, return the suppression
        if dc_type in solved:
            return solved[dc_type]

        # Get DC instincts
        def_mods = self._def_coaching_mods()
        dc_instincts = def_mods.get("instincts_factor", 0.0)  # 0.0 - 1.0

        # Instincts modify thresholds: elite DCs solve faster
        # instincts 1.0 → drive threshold 2, half threshold 6
        # instincts 0.5 → drive threshold 3, half threshold 8
        # instincts 0.0 → drive threshold 4, half threshold 10
        drive_threshold = max(2, int(4 - dc_instincts * 2))
        half_threshold = max(6, int(10 - dc_instincts * 4))

        drive_count = freq_drive.get(dc_type, 0)
        half_count = freq_half.get(dc_type, 0)

        triggered = False
        if drive_count >= drive_threshold:
            triggered = True
        elif half_count >= half_threshold:
            triggered = True

        if not triggered:
            return 1.0

        # Adaptation roll: DC instincts + frequency bonus vs OC deception
        # Higher instincts = more likely to solve
        frequency_bonus = min(0.3, (drive_count - drive_threshold + 1) * 0.1)
        solve_chance = 0.20 + dc_instincts * 0.40 + frequency_bonus
        # Cap at 80% — even elite DCs can fail
        solve_chance = min(0.80, solve_chance)

        # OC deception factor (from offensive coaching mods)
        off_mods = self._coaching_mods()
        off_pf = off_mods.get("personality_factors", {})
        deception = off_pf.get("deception", 0.0)  # 0.0 - 1.0 if present
        solve_chance -= deception * 0.15

        if random.random() < solve_chance:
            # Solved! Apply 15% suppression
            suppression = 0.85
            solved[dc_type] = suppression

            # Build narrative
            dc_type_labels = {
                "run": "the running game",
                "lateral": "the lateral chains",
                "kick_pass": "the kick pass attack",
                "trick": "the trick plays",
                "quick_kick": "the quick kick game",
                "territory": "the territory kick passes",
                "bomb": "the deep bomb kicks",
                "kick_lateral": "the kick-lateral chains",
            }
            family_label = dc_type_labels.get(dc_type, dc_type)
            self._adaptation_log.append(
                f"DEFENSIVE INSIGHT: DC has solved {family_label}! "
                f"(+15% suppression applied)"
            )
            return suppression

        return 1.0

    def _decay_solved_families(self, off_team: str, current_dc_type: str):
        """V2.4: If the offense switches away from solved families, decay suppression.

        When the offense runs 3+ consecutive plays from a different family than
        a solved one, the solved suppression starts to decay (0.85 → 0.90 → 0.95 → 1.0).
        This rewards the OC for adapting their scheme mid-game.
        """
        if off_team == "home":
            solved = self._home_solved_families
        else:
            solved = self._away_solved_families

        if not solved:
            return

        # Get consecutive plays NOT in any solved family
        consecutive_other = getattr(self, f'_{off_team}_consecutive_non_solved', 0)
        if current_dc_type and current_dc_type not in solved:
            consecutive_other += 1
        else:
            consecutive_other = 0
        setattr(self, f'_{off_team}_consecutive_non_solved', consecutive_other)

        # After 3 consecutive non-solved plays, decay the oldest solved family
        if consecutive_other >= 3:
            # Decay the most suppressive (lowest multiplier) solved family
            if solved:
                worst_family = min(solved, key=solved.get)
                solved[worst_family] = min(1.0, solved[worst_family] + 0.05)
                if solved[worst_family] >= 1.0:
                    del solved[worst_family]
                    self._adaptation_log.append(
                        f"TENDENCY BROKEN: Offense has reset the DC's read on "
                        f"{worst_family}."
                    )
            setattr(self, f'_{off_team}_consecutive_non_solved', 0)

    def _roll_drive_escalation(self):
        """V2.5: Film Study Escalation — offenses get better as the game progresses.

        Three layered checks determine a per-drive yard multiplier:

        1. **Quarter dice roll** — Later quarters have higher trigger chance.
           Q1: 10%, Q2: 25%, Q3: 40%, Q4: 55%.
           If the roll fails, escalation stays at 1.0 for this drive.

        2. **Ball carrier ability** — When triggered, the bonus magnitude scales
           with the ball carrier's raw talent. Elite runners unlock bigger bonuses.
           A carrier with 90 speed + 85 agility gets more than a 60/60 grinder.

        3. **Play diversity (Offensive Puzzle)** — If the offense has used 3+
           different DC categories this half, they get extra escalation.
           Diverse play-calling = the defense can't key on one look.
           This is the strategic layer: teams that show multiple formations
           and play types earn more yardage on later drives.

        The combined escalation is capped at 1.35 (35% max boost) to prevent
        runaway scoring. Stored per-team and applied in _contest_run_yards.
        """
        possession = self.state.possession
        quarter = self.state.quarter

        # Step 1: Quarter-gated dice roll
        trigger_chance = {1: 0.10, 2: 0.25, 3: 0.40, 4: 0.55}.get(quarter, 0.30)
        if random.random() > trigger_chance:
            # No escalation this drive
            if possession == "home":
                self._home_escalation = 1.0
            else:
                self._away_escalation = 1.0
            return

        # Step 2: Ball carrier ability check
        # Sample the team's top ball carriers (speed + agility)
        team = self.get_offensive_team()
        skill_pool = self._offense_skill(team)
        if not skill_pool:
            return
        # Use the best available carrier — represents the OC scheming to feature talent
        top_carriers = sorted(skill_pool, key=lambda p: p.speed + getattr(p, 'agility', 70), reverse=True)[:3]
        best = top_carriers[0]
        carrier_talent = (best.speed + getattr(best, 'agility', 70)) / 2.0
        # Normalize: 60 = baseline (no bonus), 90 = max bonus
        carrier_bonus = max(0.0, (scale_rating(carrier_talent, "rescale_speed") - 60) / 30.0) * 0.15  # 0.0 to 0.15

        # Step 3: Play diversity (Offensive Puzzle)
        # Count distinct DC categories used this half
        if possession == "home":
            freq_half = self._home_family_freq_half
        else:
            freq_half = self._away_family_freq_half
        categories_used = len([k for k, v in freq_half.items() if v >= 1])
        # 1-2 categories: no diversity bonus
        # 3 categories: +0.05
        # 4 categories: +0.10
        diversity_bonus = max(0.0, (categories_used - 2) * 0.05)

        # Step 4: Drive number ramp — more drives = offense has more film
        drive_count = self._home_drive_count if possession == "home" else self._away_drive_count
        # Gentle ramp: 0.01 per drive after drive 3, capped at 0.08
        drive_ramp = max(0.0, min(0.08, (drive_count - 3) * 0.01))

        # Combined escalation
        escalation = 1.0 + carrier_bonus + diversity_bonus + drive_ramp
        escalation = min(1.35, escalation)  # Hard cap

        if possession == "home":
            self._home_escalation = escalation
        else:
            self._away_escalation = escalation

    def _apply_dq_boosts(self):
        for boosts, team in [(self.home_dq_boosts, self.home_team),
                             (self.away_dq_boosts, self.away_team)]:
            if not boosts:
                continue
            dev_boost = boosts.get("development", 0)
            facilities_boost = boosts.get("facilities", 0)
            combined = int((dev_boost + facilities_boost) / 4)
            if combined > 0:
                for p in team.players:
                    p.awareness = min(99, p.awareness + min(combined, 3))
                    p.stamina = min(99, p.stamina + min(combined, 2))

    # ── V3.5: travel, carried fatigue, team form ──

    _TRAVEL_ZONES = {
        "Pacific West": "west", "Mountain West": "west",
        "Great Plains": "central", "Texas & South Central": "central",
        "Great Lakes": "central", "Upper Midwest": "central",
        "Southeast": "east", "Deep South": "east", "Mid-Atlantic": "east",
        "Capital Region": "east", "New England": "east",
    }

    def _travel_cost(self) -> float:
        if self.neutral_site:
            return 0.0
        try:
            from engine.geography import STATE_TO_BASE_REGION
        except Exception:
            return 0.0
        costs = V2_ENGINE_CONFIG.get("travel_fatigue", {})
        hs, as_ = getattr(self.home_team, "state", ""), getattr(self.away_team, "state", "")
        if not hs or not as_:
            return 0.0
        if hs == as_:
            return costs.get("same_state", 0)
        hr, ar = STATE_TO_BASE_REGION.get(hs), STATE_TO_BASE_REGION.get(as_)
        if hr and hr == ar:
            return costs.get("same_region", 2)
        hz, az = self._TRAVEL_ZONES.get(hr), self._TRAVEL_ZONES.get(ar)
        if not hz or not az:
            return costs.get("same_zone", 4)
        if hz == az:
            return costs.get("same_zone", 4)
        if {hz, az} == {"west", "east"}:
            return costs.get("cross_country", 9)
        return costs.get("next_zone", 6)

    def _set_starting_energy(self):
        """Every player starts at 100 energy, less fatigue carried from earlier
        games; the away team also loses energy to travel."""
        self.travel_cost = self._travel_cost()
        for side, team in (("home", self.home_team), ("away", self.away_team)):
            travel = self.travel_cost if side == "away" else 0.0
            for p in team.players:
                start = 100.0 - min(30.0, getattr(p, "fatigue_carry", 0.0)) - travel
                p.game_energy = max(50.0, start)
                p.game_energy_start = p.game_energy

    def _roll_game_form(self):
        """One roll per team for the day, leaning with the team's best player."""
        sigma = V2_ENGINE_CONFIG.get("form_game_sigma", 0.0)
        self.game_form = {"home": 1.0, "away": 1.0}
        self.half_form = {"home": [1.0, 1.0], "away": [1.0, 1.0]}
        self.team_form = {"home": 1.0, "away": 1.0}
        # WVL owner investment (0 to 8 team strength points, set by
        # WVLDynasty) lifts the day's form.
        inv_w = V2_ENGINE_CONFIG.get("investment_form_per_point", 0.006)
        for side, team in (("home", self.home_team), ("away", self.away_team)):
            inv = getattr(team, "investment_modifier", 0.0) or 0.0
            self.game_form[side] = self.team_form[side] = 1.0 + inv * inv_w
        if not sigma or sigma <= 0:
            return
        pivot = V2_ENGINE_CONFIG.get("form_star_pivot", 88.0)
        w = V2_ENGINE_CONFIG.get("form_star_weight", 0.003)
        for side, team in (("home", self.home_team), ("away", self.away_team)):
            best = max((scale_rating(p.overall) for p in team.players), default=pivot)
            mean = 1.0 + (best - pivot) * w
            inv = getattr(team, "investment_modifier", 0.0) or 0.0
            self.game_form[side] = random.gauss(mean + inv * inv_w, sigma)

    def _roll_half_form(self, half_index: int):
        """Hot or cold spell for a half, on top of the day's form."""
        sigma = V2_ENGINE_CONFIG.get("form_half_sigma", 0.0)
        lo = V2_ENGINE_CONFIG.get("form_min", 0.85)
        hi = V2_ENGINE_CONFIG.get("form_max", 1.18)
        for side in ("home", "away"):
            h = random.gauss(1.0, sigma) if sigma and sigma > 0 else 1.0
            self.half_form[side][half_index] = h
            self.team_form[side] = max(lo, min(hi, self.game_form[side] * h))

    def _off_form(self) -> float:
        f = getattr(self, "team_form", {}).get(self.state.possession, 1.0)
        if getattr(self, "_fast_break", None) == self.state.possession:
            f *= V2_ENGINE_CONFIG.get("fast_break_boost", 1.0)
        return f

    def _def_form(self) -> float:
        side = "away" if self.state.possession == "home" else "home"
        return getattr(self, "team_form", {}).get(side, 1.0)

    def _apply_home_field_boost(self):
        """Temporary ratings boost for the home team.

        Represents crowd energy, field familiarity, comfort of home.
        Inverse scaling: lower-rated players get a bigger boost.
        A 45-rated player gets +6, a 75→+3, 85+→+1.
        This helps bad/average teams playing at home compete.
        """
        for p in self.home_team.players:
            for attr in ('speed', 'power', 'stamina', 'awareness', 'agility', 'tackling'):
                val = getattr(p, attr, 60)
                # Inverse scale: lower ratings get bigger boosts, 85+ gets +1
                boost = max(1, min(6, 6 - (val - 40) // 10))
                setattr(p, attr, min(99, val + boost))

    def _apply_rivalry_boost(self):
        home_avg = sum(p.overall for p in self.home_team.players) / max(1, len(self.home_team.players))
        away_avg = sum(p.overall for p in self.away_team.players) / max(1, len(self.away_team.players))
        gap = abs(home_avg - away_avg)

        underdog_boost = 2
        for threshold, boost in sorted(self.RIVALRY_UNDERDOG_BOOST.items()):
            if gap <= threshold:
                underdog_boost = boost
                break

        intensity_boost = 2
        underdog_team = self.away_team if home_avg > away_avg else self.home_team
        favorite_team = self.home_team if home_avg > away_avg else self.away_team

        for p in favorite_team.players:
            p.speed = min(99, p.speed + intensity_boost)
            p.stamina = min(99, p.stamina + intensity_boost)
            p.awareness = min(99, p.awareness + intensity_boost)

        total_boost = intensity_boost + underdog_boost
        for p in underdog_team.players:
            p.speed = min(99, p.speed + total_boost)
            p.stamina = min(99, p.stamina + total_boost)
            p.awareness = min(99, p.awareness + total_boost)
            p.tackling = min(99, p.tackling + intensity_boost)

    def _injured_in_game(self, team) -> set:
        """Return set of player names injured during this game."""
        if team == self.home_team:
            return self._home_injured_in_game
        return self._away_injured_in_game

    def _ejected_names(self, team) -> set:
        return self._ejected[self._side_key(team)]

    def _hard_out(self, team) -> set:
        return self._injured_in_game(team) | self._ejected_names(team)

    def _unavailable_in_game(self, team) -> set:
        """Return set of player names unavailable (injured, benched, or
        resting between shifts)."""
        return (self._hard_out(team) | self._benched_names(team)
                | self._shift_resting(team))

    def _shift_resting(self, team) -> set:
        rest = getattr(self, "_shift_rest", None)
        if not rest:
            return set()
        return rest.get("home" if team is self.home_team else "away", set())

    def _offense_skill(self, team):
        """Return offensive skill-position players (ball carriers, receivers).

        Excludes players injured or benched during this game so backups step in.
        """
        unavailable = self._unavailable_in_game(team)
        if V2_ENGINE_CONFIG.get("shift_rotation_enabled", False):
            on = [p for p in self._on_field(team, unavailable, "offense")
                  if p.position != "Offensive Line"]
            if on:
                return on
        skill = [p for p in team.players if p.position in
                 ("Zeroback", "Halfback", "Wingback", "Slotback", "Viper")
                 and p.name not in unavailable]
        if skill:
            return skill
        # Fallback: any available players
        fallback = [p for p in team.players if p.name not in unavailable]
        return fallback[:8] if fallback else [p for p in team.players if p.name not in self._ejected_names(team)][:8]

    def _offense_all(self, team):
        """Return all offensive players including OL."""
        unavailable = self._unavailable_in_game(team)
        if V2_ENGINE_CONFIG.get("shift_rotation_enabled", False):
            on = self._on_field(team, unavailable, "offense")
            if on:
                return on
        off = [p for p in team.players if p.position not in ("Defensive Line", "Keeper")
               and p.name not in unavailable]
        if off:
            return off
        # Fallback: any available player (avoids returning injured/benched)
        fallback = [p for p in team.players if p.name not in unavailable]
        return fallback[:8] if fallback else [p for p in team.players if p.name not in self._ejected_names(team)][:8]

    def _credit_snap_counts(self):
        """Credit offensive and defensive snap counts to all on-field players."""
        off_team = self.get_offensive_team()
        def_team = self.get_defensive_team()
        off_unavail = self._unavailable_in_game(off_team)
        def_unavail = self._unavailable_in_game(def_team)
        if V2_ENGINE_CONFIG.get("shift_rotation_enabled", False):
            off_on = self._on_field(off_team, off_unavail, "offense")
            def_on = self._on_field(def_team, def_unavail, "defense")
        else:
            off_on = [p for p in off_team.players if p.name not in off_unavail]
            def_on = [p for p in def_team.players if p.name not in def_unavail]
        self._snap_lineup = {"offense_side":self.state.possession,
            "offense":[player_label(p) for p in off_on],
            "defense":[player_label(p) for p in def_on]}
        for p in off_on:
            p.game_offensive_snaps += 1
        for p in def_on:
            p.game_defensive_snaps += 1
            # Keepers get coverage snap credit on every defensive snap
            if p.position in ("Keeper",):
                p.game_coverage_snaps += 1
        if V2_ENGINE_CONFIG.get("work_rate_enabled", False):
            self._apply_work_rate(off_team, off_unavail, def_team, def_unavail)

    def _depth_score(self, p, group: str) -> float:
        """Depth chart order inside a position group: starters first, then
        by overall."""
        if group == "two_way":
            return _tackle_score(p)
        if group in ("Defensive Line", "Keeper"):
            starter = 1 if getattr(p, "game_def_role", "") == "STARTER" else 0
        elif group == "Offensive Line":
            starter = 0
            return p.power * 0.6 + p.awareness * 0.4 + p.overall * 0.2
        else:
            starter = 1 if getattr(p, "game_role", "") == "STARTER" else 0
        return starter * 1000 + p.overall

    def _group_members(self, team, group: str):
        if group == "two_way":
            return [p for p in team.players
                    if p.position in ("Viper", "Halfback", "Wingback", "Slotback")]
        return [p for p in team.players if p.position == group]

    def _lineup(self, team, unavail, side: str):
        """Players on the field for one side: for each position group, the
        top of its depth chart among players who are available (not injured,
        benched, or resting between shifts)."""
        cache = getattr(self, "_lineup_cache", None)
        if cache is None:
            cache = self._lineup_cache = {}
        unavail = set(unavail) | self._ejected_names(team)
        sk_ = self._side_key(team)
        sg_role = (getattr(self, "_seagull_roles", None) or {}).get(sk_, {}).get(side)
        short_names = (getattr(self, "_short_line", None) or {}).get(sk_, ()) if side == "offense" else ()
        # Defensive personnel for this snap (engine/defensive_personnel.py).
        pers = ((getattr(self, "_def_personnel", None) or {}).get(sk_, _DP.BASE)
                if side == "defense" else _DP.BASE)
        key = (id(team), side, frozenset(unavail), sg_role, short_names, pers)
        if key in cache:
            return cache[key]
        profiles = V2_ENGINE_CONFIG.get("rotation_profiles", {})
        lines_on = V2_ENGINE_CONFIG.get("midfield_lines_enabled", False)
        on = []
        taken = set()
        for group, prof in profiles.items():
            if prof.get("side") != side:
                continue
            if lines_on and group in MIDFIELD_GROUPS:
                continue
            pool = [p for p in self._group_members(team, group)
                    if p.name not in unavail and p.name not in taken]
            pool.sort(key=lambda p: self._depth_score(p, group), reverse=True)
            for p in pool[:prof.get("slots", 1)]:
                on.append((p, group))
                taken.add(p.name)
            short = prof.get("slots", 1) - min(len(pool), prof.get("slots", 1))
            if short > 0 and group in COVER_FOR:
                for p in self._cover_pool(team, unavail, group, taken)[:short]:
                    on.append((p, group))
                    taken.add(p.name)
        if lines_on:
            for p in self._midfield_on(team, unavail, side):
                if p.name not in taken and p.name not in unavail:
                    on.append((p, "Midfield"))
                    taken.add(p.name)
        # Fill depleted positional slots only after normal assignments. An
        # emergency player occupies a real role and cannot occupy two slots.
        slots = {g: prof.get("slots",1) for g,prof in profiles.items()
                 if prof.get("side") == side and not (lines_on and g in MIDFIELD_GROUPS)}
        if lines_on:
            slots["Midfield"] = 5 if side == "offense" else 4
        for group, count in slots.items():
            missing = count - sum(role == group for _,role in on)
            if missing <= 0:
                continue
            pool = [p for p in team.players if p.name not in unavail and p.name not in taken]
            score_group = "two_way" if group == "Midfield" else group
            pool.sort(key=lambda p:self._depth_score(p,score_group),reverse=True)
            for p in pool[:missing]:
                on.append((p,group))
                taken.add(p.name)
        if sg_role:
            on = self._apply_seagull(team, on, side, sg_role, unavail)
        if short_names:
            on = self._apply_short_line(team, on, short_names, unavail)
        if pers != _DP.BASE:
            on = self._apply_personnel(team, on, pers, unavail)
        cache[key] = on
        return on

    def _apply_personnel(self, team, on, name, unavail):
        """Swap players on and off for a defensive personnel group: linemen,
        backs and Keepers to the group's counts, still eleven on the field.
        An extra back is the rest of the midfield line first, then a listed
        Seagull, then the best fit on the bench (engine/position_fit.py)."""
        from .position_fit import fit
        want_l, want_b, want_k = _DP.counts(name)
        on = list(on)
        taken = {p.name for p, _ in on}
        out = set(unavail) | self._ejected_names(team)
        bench = [p for p in team.players if p.name not in taken and p.name not in out]

        def trim(role, n, key):
            group = [(i, p) for i, (p, g) in enumerate(on) if g == role]
            if len(group) <= n:
                return
            drop = sorted(group, key=lambda ip: key(ip[1]))[:len(group) - n]
            for i, p in sorted(drop, reverse=True):
                on.pop(i)
                taken.discard(p.name)
                bench.append(p)

        def add(role, n, candidates):
            have = sum(1 for _, g in on if g == role)
            for p in candidates:
                if have >= n:
                    break
                if p.name in taken or p.name in out:
                    continue
                on.append((p, role))
                taken.add(p.name)
                have += 1

        trim("Defensive Line", want_l, lambda p: self._depth_score(p, "Defensive Line"))
        trim("Keeper", want_k, lambda p: self._depth_score(p, "Keeper"))
        trim("Midfield", want_b, _tackle_score)
        bench = [p for p in bench if p.name not in taken]
        line_pool = sorted((p for p in bench if p.position == "Defensive Line"),
                           key=lambda p: self._depth_score(p, "Defensive Line"), reverse=True)
        add("Defensive Line", want_l, line_pool + self._cover_pool(team, unavail, "Defensive Line", taken))
        keeper_pool = sorted((p for p in bench if p.position == "Keeper"),
                             key=lambda p: self._depth_score(p, "Keeper"), reverse=True)
        add("Keeper", want_k, keeper_pool + sorted((p for p in bench if p.position != "Zeroback"),
                                                   key=lambda p: fit(p, "Keeper"), reverse=True))
        # Backs: the rest of the line on the field, then a Seagull, then the
        # best fit from the other lines and the bench.
        lines = self._midfield_lines(team, unavail)
        idx = min(self._mid_state()["line"][self._side_key(team)], len(lines) - 1) if lines else 0
        line_rest = sorted((p for p in (lines[idx] if lines else []) if p.name not in taken),
                           key=_tackle_score, reverse=True)
        seagulls = [self._seagull_player(team, n) for n in self._seagull_listing(team)]
        seagulls = [p for p in seagulls if p is not None]
        fits = sorted((p for p in team.players if p.name not in taken and p.name not in out
                       and p.position not in ("Zeroback", "Offensive Line")),
                      key=lambda p: fit(p, "defensive back"), reverse=True)
        add("Midfield", want_b, line_rest + seagulls + fits)
        return on

    def _cover_pool(self, team, unavail, group, taken=()):
        """Bench players from another group who can fill in: spare
        offensive linemen on the defensive line, bench midfielders at
        Keeper. Best fit first."""
        if group == "Defensive Line":
            off_ol = {p.name for p, g in self._lineup(team, unavail, "offense")
                      if g == "Offensive Line"}
            pool = [p for p in team.players if p.position == "Offensive Line"
                    and p.name not in unavail and p.name not in off_ol and p.name not in taken]
            pool.sort(key=lambda p: self._depth_score(p, "Offensive Line"), reverse=True)
            return pool
        if group == "Keeper" and V2_ENGINE_CONFIG.get("midfield_lines_enabled", False):
            on = {p.name for p in self._midfield_on(team, unavail, "offense")}
            on |= {p.name for p in self._midfield_on(team, unavail, "defense")}
            pool = [p for l in self._midfield_lines(team, unavail) for p in l
                    if p.name not in on and p.name not in unavail and p.name not in taken]
            pool.sort(key=lambda p: self._depth_score(p, "two_way"), reverse=True)
            return pool
        return []

    def _side_key(self, team) -> str:
        return "home" if team is self.home_team else "away"

    def _midfield_lines(self, team, unavail):
        """Three lines of five: a Viper, a Halfback, a Wingback, a Slotback
        and the best remaining flanker, best players on line one."""
        cache = getattr(self, "_mid_lines_cache", None)
        if cache is None:
            cache = self._mid_lines_cache = {}
        hard = frozenset(n for n in unavail if n not in self._shift_resting(team)) | frozenset(self._ejected_names(team))
        key = (id(team), hard)
        if key in cache:
            return cache[key]
        n_lines = V2_ENGINE_CONFIG.get("midfield_line", {}).get("lines", 3)
        # A Seagull belongs to no midfield line.
        seagulls = self._seagull_listing(team)
        lines = build_midfield_lines([p for p in team.players if p.name not in hard
                                      and p.name not in seagulls],
                                     self._depth_score, n_lines)
        cache[key] = lines
        return lines

    # ── Seagull (rulebook v2.1, sections 11 and 13) ──────────────────

    def _seagull_listing(self, team) -> dict:
        """The team's listed Seagulls for this game: {name: [groups]}.
        Seagulls are a college rule. The coach lists them the first time
        the lineup is built, using position fit (engine/position_fit.py)."""
        if not V2_ENGINE_CONFIG.get("seagull_enabled", True):
            return {}
        if getattr(self, "officiating_level", "college") != "college":
            return {}
        listed = getattr(self, "_seagulls", None)
        if listed is None:
            listed = self._seagulls = {}
        sk = self._side_key(team)
        if sk in listed:
            return listed[sk]
        from engine.presnap import list_seagulls
        from engine.position_fit import fit
        out = self._hard_out(team) | self._ejected_names(team)
        avail = [p for p in team.players if p.name not in out]
        n_lines = V2_ENGINE_CONFIG.get("midfield_line", {}).get("lines", 3)
        lines = build_midfield_lines(avail, self._depth_score, n_lines)
        top = lines[0] if lines else []

        def starters(position, n):
            pool = sorted((p for p in avail if p.position == position),
                          key=lambda p: self._depth_score(p, position), reverse=True)
            return pool[:n]

        # The bar in each group is the player a Seagull would replace there.
        # In the midfield it is the second line, which plays about as much
        # as the Seagull would.
        bars = {}
        mid = lines[1] if len(lines) > 1 else top
        vipers = [p for p in mid if p.position == "Viper"]
        if vipers:
            bars["Viper"] = fit(vipers[0], "Viper")
        flankers = [p for p in mid if p.position != "Viper"]
        if flankers:
            bars["flanker"] = min(fit(p, "flanker") for p in flankers)
        if mid:
            dbs = sorted((fit(p, "defensive back") for p in mid), reverse=True)[:4]
            bars["defensive back"] = dbs[-1]
        for group, position, n in (("Keeper", "Keeper", 2), ("Offensive Line", "Offensive Line", 5),
                                   ("Defensive Line", "Defensive Line", 5)):
            st = starters(position, n)
            if st:
                bars[group] = min(fit(p, group) for p in st)
        zeroback = starters("Zeroback", 1)
        top_names = {p.name for p in top} | {p.name for p in zeroback}
        candidates = [p for p in avail if p.name not in top_names and p.position != "Zeroback"]
        # Seagulls are optional: the coaches decide whether to list any.
        policy = self._seagull_policy(team)
        picks = list_seagulls(candidates, bars, max_listed=policy["max_listed"],
                              min_ratio=policy["min_ratio"])
        listed[sk] = {s["name"]: s["groups"] for s in picks}
        self._seagull_snaps.setdefault(sk, {})
        for s in picks:
            self._seagull_snaps[sk][s["name"]] = {"viper": 0, "line": 0, "defensive_back": 0,
                                                  "keeper": 0, "defensive_line": 0}
        return listed[sk]

    def _seagull_policy(self, team) -> dict:
        """The coaching staff's Seagull policy for this game (presnap.py)."""
        cache = getattr(self, "_seagull_policies", None)
        if cache is None:
            cache = self._seagull_policies = {}
        sk = self._side_key(team)
        if sk not in cache:
            from engine.presnap import seagull_policy
            staff = dict(getattr(self, "_home_coaching_staff" if sk == "home" else "_away_coaching_staff", None) or {})
            # A coordinator's preference counts only while his tactics are on,
            # so switching coordinator tactics off still replays a seeded game.
            if not V2_ENGINE_CONFIG.get("coach_tactics_enabled", True):
                staff.pop("oc", None)
            if not V2_ENGINE_CONFIG.get("defensive_coach_tactics_enabled", True):
                staff.pop("dc", None)
            cache[sk] = seagull_policy(staff)
        return cache[sk]

    def _seagull_player(self, team, name):
        return next((p for p in team.players if p.name == name), None)

    def _apply_seagull(self, team, on, side, roles, unavail):
        """Put each Seagull into the slot her role takes for this snap."""
        on = list(on)
        for name, kind in roles:
            sg = self._seagull_player(team, name)
            if sg is None or name in unavail or any(p.name == name for p, _ in on):
                continue
            idx, new_role = None, None
            if side == "offense" and kind == "viper":
                idx = next((i for i, (p, g) in enumerate(on) if g == "Midfield" and p.position == "Viper"), None)
                new_role = "Midfield"
            elif side == "offense" and kind == "line":
                ol = [(i, p) for i, (p, g) in enumerate(on) if g == "Offensive Line"]
                if ol:
                    idx = min(ol, key=lambda x: x[1].power * 0.5 + x[1].awareness * 0.3 + x[1].agility * 0.2)[0]
                new_role = "Seagull"
            elif side == "defense" and kind == "defensive_back":
                dbs = [(i, p) for i, (p, g) in enumerate(on) if g == "Midfield"]
                if dbs:
                    idx = min(dbs, key=lambda x: _tackle_score(x[1]))[0]
                new_role = "Midfield"
            elif side == "defense" and kind == "keeper":
                ks = [(i, p) for i, (p, g) in enumerate(on) if g == "Keeper"]
                if ks:
                    idx = min(ks, key=lambda x: x[1].game_energy)[0]
                new_role = "Keeper"
            elif side == "defense" and kind == "defensive_line":
                dl = [(i, p) for i, (p, g) in enumerate(on) if g == "Defensive Line"]
                if dl:
                    idx = min(dl, key=lambda x: x[1].game_energy)[0]
                new_role = "Defensive Line"
            if idx is not None:
                on[idx] = (sg, new_role)
        return on

    def _apply_short_line(self, team, on, names, unavail):
        """High school short line: bench midfielders replace linemen and line
        up in the backfield, leaving at least the minimum on the line."""
        on = list(on)
        for name in names:
            p = self._seagull_player(team, name)
            if p is None or name in unavail or any(q.name == name for q, _ in on):
                continue
            ol = [(i, q) for i, (q, g) in enumerate(on) if g == "Offensive Line"]
            if len(ol) <= getattr(self, "line_minimum", 5):
                break
            idx = min(ol, key=lambda x: x[1].power * 0.5 + x[1].awareness * 0.3 + x[1].agility * 0.2)[0]
            on[idx] = (p, "Backfield")
        return on

    def _set_seagull_roles(self, off_team, def_team):
        """Coach decisions for this snap: whether Seagulls take the Viper
        jersey or line spots on offense, or a defensive back, Keeper or
        defensive line spot on defense. Returns (jersey_report, Seagulls on
        the line)."""
        for team in (off_team, def_team):
            for name in self._seagull_listing(team):
                p = self._seagull_player(team, name)
                if p is not None:
                    p.playing_as = None
        if not V2_ENGINE_CONFIG.get("seagull_enabled", True):
            return False, []
        from engine.position_fit import fit
        off_sk, def_sk = self._side_key(off_team), self._side_key(def_team)
        roles = self._seagull_roles
        fat = self.player_fatigue_modifier
        jersey_report, line_sgs = False, []

        # ── Offense ──
        listed = self._seagull_listing(off_team)
        unavail = self._unavailable_in_game(off_team)
        avail = [p for p in (self._seagull_player(off_team, n) for n in listed)
                 if p is not None and p.name not in unavail]
        cur = roles[off_sk]["offense"] or ()
        held = next((r for r in cur if r[1] == "viper"), None)
        # The jersey returns to the line's Viper at a change of possession
        # or a timeout; a Seagull who wants it back reports again.
        jersey_key = (self.state.home_timeouts, self.state.away_timeouts)
        if self._last_snap_offense != off_sk or self._seagull_jersey_key[off_sk] != jersey_key:
            held = None
        roles[off_sk]["offense"] = None
        self._lineup_cache = {}
        base = self._lineup(off_team, unavail, "offense") if avail else []
        line_viper = next((p for p, g in base if g == "Midfield" and p.position == "Viper"), None)
        new = []
        for sg in avail:
            if "Viper" not in listed[sg.name] or line_viper is None:
                continue
            mine = fit(sg, "Viper") * fat(sg)
            theirs = fit(line_viper, "Viper") * fat(line_viper)
            holding = held is not None and held[0] == sg.name
            edge = self._seagull_policy(off_team)["jersey_edge"]
            if (holding and sg.game_energy >= 50 and mine >= theirs * 0.98) or \
               (sg.game_energy >= 65 and mine >= theirs * edge):
                new.append((sg.name, "viper"))
                jersey_report = not holding
                break
        late = self.state.down >= 5 or self.state.kick_mode
        in_jersey = {n for n, _ in new}
        if avail and not late:
            from engine.presnap import SEAGULL_LINE_RATE, SEAGULL_LINE_RATE_DEFAULT, SECOND_SEAGULL_RATE
            style = self._current_style_name()
            rate = self._style_knob("seagull_line_rate",
                                    SEAGULL_LINE_RATE.get(style, SEAGULL_LINE_RATE_DEFAULT))
            rate *= self._seagull_policy(off_team)["line_scale"]
            fresh = sorted((p for p in avail if p.game_energy >= 55 and p.name not in in_jersey),
                           key=lambda p: (p.speed, p.name), reverse=True)
            if fresh and random.random() < rate:
                line_sgs.append(fresh[0])
                if len(fresh) > 1 and random.random() < SECOND_SEAGULL_RATE:
                    line_sgs.append(fresh[1])
                new += [(p.name, "line") for p in line_sgs]
        roles[off_sk]["offense"] = tuple(new) or None
        self._seagull_jersey_key[off_sk] = jersey_key

        # ── Defense ──
        listed_d = self._seagull_listing(def_team)
        d_unavail = self._unavailable_in_game(def_team)
        d_avail = [p for p in (self._seagull_player(def_team, n) for n in listed_d)
                   if p is not None and p.name not in d_unavail]
        d_cur = roles[def_sk]["defense"] or ()
        roles[def_sk]["defense"] = None
        self._lineup_cache = {}
        d_new = None
        if d_avail:
            d_base = self._lineup(def_team, d_unavail, "defense")
            on_names = {p.name for p, _ in d_base}
            by_role = {g: [p for p, r in d_base if r == role]
                       for g, role in (("Keeper", "Keeper"), ("defensive back", "Midfield"),
                                       ("Defensive Line", "Defensive Line"))}
            for sg in d_avail:
                if sg.name in on_names:
                    continue  # already on in her own group
                groups = listed_d[sg.name]
                kept = next((r for r in d_cur if r[0] == sg.name), None)
                if kept and sg.game_energy >= 50:
                    d_new = kept
                    break
                if sg.game_energy < 70:
                    continue
                keepers = by_role["Keeper"]
                if "Keeper" in groups and keepers and min(k.game_energy for k in keepers) < 62:
                    d_new = (sg.name, "keeper")
                    break
                for group, kind in (("defensive back", "defensive_back"),
                                    ("Defensive Line", "defensive_line")):
                    there = by_role[group]
                    if group not in groups or not there:
                        continue
                    weakest = min(there, key=lambda p: fit(p, group) * fat(p))
                    d_edge = self._seagull_policy(def_team)["defense_edge"]
                    if fit(sg, group) * fat(sg) >= fit(weakest, group) * fat(weakest) * d_edge:
                        d_new = (sg.name, kind)
                        break
                if d_new:
                    break
        roles[def_sk]["defense"] = (d_new,) if d_new else None
        self._lineup_cache = {}

        # What she plays as on this snap: the Viper in the jersey, otherwise SG.
        for sk, team, rs in ((off_sk, off_team, new), (def_sk, def_team, [d_new] if d_new else [])):
            for name, kind in rs:
                p = self._seagull_player(team, name)
                if p is not None:
                    p.playing_as = "Viper" if kind == "viper" else "Seagull"
                row = self._seagull_snaps.get(sk, {}).get(name)
                if row is not None:
                    row[kind] = row.get(kind, 0) + 1
        if jersey_report:
            sg = self._seagull_player(off_team, new[0][0])
            self.seagull_log.append({
                "team": off_team.name, "side": off_sk, "player": sg.name,
                "player_id": sg.player_id, "tag": f"SG{sg.number}",
                "replaced": player_label(line_viper) if line_viper else None,
                "quarter": self.state.quarter, "time_remaining": self.state.time_remaining,
                "play_number": self.state.play_number})
        return jersey_report, line_sgs

    def _set_short_line(self, off_team):
        """High school only: whether the offense lines up short this snap,
        and which bench midfielders replace the linemen who step off."""
        sk = self._side_key(off_team)
        self._short_line[sk] = ()
        if getattr(self, "officiating_level", "college") != "high_school":
            return ()
        if self.state.down >= 5 or self.state.kick_mode:
            return ()
        from engine.presnap import SHORT_LINE_RATE, SHORT_LINE_RATE_DEFAULT, SHORT_LINE_TWO
        style = self._current_style_name()
        rate = self._style_knob("short_line_rate", SHORT_LINE_RATE.get(style, SHORT_LINE_RATE_DEFAULT))
        if random.random() >= rate:
            return ()
        unavail = self._unavailable_in_game(off_team)
        self._lineup_cache = {}
        on = {p.name for p, _ in self._lineup(off_team, unavail, "offense")}
        bench = sorted((p for p in off_team.players
                        if p.position in ("Halfback", "Wingback", "Slotback", "Viper")
                        and p.name not in on and p.name not in unavail and p.game_energy >= 60),
                       key=lambda p: (p.speed + getattr(p, "lateral_skill", 35), p.name), reverse=True)
        room = 5 - getattr(self, "line_minimum", 5)
        n = min(room, len(bench), 2 if random.random() < SHORT_LINE_TWO else 1)
        names = tuple(p.name for p in bench[:n])
        self._short_line[sk] = names
        self._lineup_cache = {}
        return names

    def _set_defensive_personnel(self):
        """The defensive coordinator's personnel call at the dead ball
        (engine/defensive_personnel.py). A team still changing on the fly
        after a live turnover plays its base group."""
        def_team = self.get_defensive_team()
        sk = self._side_key(def_team)
        current = self.__dict__.setdefault("_def_personnel", {"home": _DP.BASE, "away": _DP.BASE})
        usage = self.__dict__.setdefault("_personnel_usage", {"home": {}, "away": {}})
        prev = current[sk]
        tactics = self._current_dc_tactics()
        self._edge_rush = False
        shadow = V2_ENGINE_CONFIG.get("defensive_personnel_shadow", False)
        if not ((V2_ENGINE_CONFIG.get("defensive_personnel_enabled", True) or shadow)
                and V2_ENGINE_CONFIG.get("defensive_coach_tactics_enabled", True) and tactics):
            name, reason = _DP.BASE, "no_call"
        elif getattr(self, "_transition_side", None) == sk:
            name, reason = _DP.BASE, "changing_on_fly"
        else:
            st = self.state
            rng = self.__dict__.get("_personnel_rng")
            if rng is None:
                rng = self._personnel_rng = random.Random(f"personnel:{self.seed}")
            recent = self._recent_defensive_plays.get(sk, [])
            n = max(8, len(recent))
            diff = st.home_score - st.away_score
            ctx = {"down": st.down, "ytg": st.yards_to_go, "fp": st.field_position,
                   "quarter": st.quarter, "time_remaining": st.time_remaining,
                   "lead": diff if sk == "home" else -diff,
                   "offense_style": self.get_offensive_team().offense_style,
                   "kick_distance": (100 - st.field_position) + 10,
                   "pressure": float(tactics.get("aggression", 0.5)),
                   "recent_kick_rate": sum(x[0] for x in recent) / n,
                   "recent_deep_rate": sum(x[1] for x in recent) / n,
                   "recent_lateral_rate": sum(x[4] for x in recent) / n,
                   "recent_inside_rate": sum(x[8] for x in recent if len(x) > 8) / n}
            name, reason = _DP.situation(ctx)
            if name != _DP.BASE and rng.random() >= _DP.use_chance(tactics):
                name, reason = _DP.BASE, "kept_base"
            if name == "three_four":
                # The two edge backs rush or drop; the offense sees only
                # three linemen either way.
                self._edge_rush = rng.random() < 0.40 + 0.40 * float(tactics.get("aggression", 0.5))
        # Shadow mode (studies only): decide the call and record it, but keep
        # the base group on the field, so the same situations can be compared.
        self._personnel_planned = name
        if shadow and not V2_ENGINE_CONFIG.get("defensive_personnel_enabled", True):
            name, self._edge_rush = _DP.BASE, False
        current[sk] = name
        self._personnel_changed = name != prev
        self._personnel_reason = reason
        row = usage[sk].setdefault(name, {"snaps": 0, "changes": 0})
        row["snaps"] += 1
        row["changes"] += int(self._personnel_changed)
        self._lineup_cache = {}

    def _set_pre_snap(self):
        """Seagull roles, the high school short line and backfield motion
        for this snap (rulebook v2.1, section 12). Sets self._presnap_ctx for
        play resolution and the before the snap fouls."""
        off_team, def_team = self.get_offensive_team(), self.get_defensive_team()
        off_sk = self._side_key(off_team)
        jersey_report, line_sgs = self._set_seagull_roles(off_team, def_team)
        short = self._set_short_line(off_team)
        self._last_snap_offense = off_sk
        lineup = self._lineup(off_team, self._unavailable_in_game(off_team), "offense")
        on_line = sum(1 for _, g in lineup if g in ("Offensive Line", "Seagull"))
        ctx = {"movers": 0, "mover_names": [], "viper_motion": False,
               "viper_align": random.choice(["left", "right", "center"]),
               "seagull_line": None, "seagull_line_all": [p.name for p in line_sgs],
               "seagull_slide": False, "jersey_report": jersey_report,
               "seagull_viper": None, "seagull_on_offense": False, "offenders": {},
               "short_line": list(short), "on_line": on_line,
               "defense_seagull": None,
               "defense_personnel_change": bool(getattr(self, "_personnel_changed", False))}
        d_role = self._seagull_roles[self._side_key(def_team)]["defense"] or ()
        if d_role:
            ctx["defense_seagull"] = {"name": d_role[0][0], "role": d_role[0][1]}
        roles = self._seagull_roles[off_sk]["offense"] or ()
        if roles:
            ctx["seagull_on_offense"] = True
            ctx["seagull_viper"] = next((n for n, k in roles if k == "viper"), None)
        if V2_ENGINE_CONFIG.get("backfield_motion_enabled", True):
            from engine.presnap import (motion_chance, MOTION_DEFAULT_PREF,
                                        MOTION_DECOY_VIPER, SEAGULL_SLIDE_RATE)
            pool = [p for p, g in lineup if g in ("Midfield", "Backfield") and p.position != "Zeroback"]
            late = self.state.down >= 5 or self.state.kick_mode
            chance = motion_chance(self._style_knob("pre_snap_motion", MOTION_DEFAULT_PREF), late)
            movers = []
            for p in pool:
                c = chance
                if _plays_as(p) == "Viper" and getattr(p, "archetype", "") == "decoy_viper":
                    c = min(0.9, c * MOTION_DECOY_VIPER)
                if random.random() < c:
                    movers.append(p)
            ctx["movers"] = len(movers)
            ctx["mover_names"] = [p.name for p in movers]
            ctx["viper_motion"] = any(_plays_as(p) == "Viper" for p in movers)
            if movers:
                ctx["offenders"]["Illegal Motion"] = random.choice(movers)
                ctx["offenders"]["Illegal Shift"] = random.choice(movers)
            if line_sgs:
                # Only one Seagull on the line may move; the offense picks.
                slider = random.choice(line_sgs)
                ctx["seagull_line"] = slider.name
                if random.random() < SEAGULL_SLIDE_RATE:
                    ctx["seagull_slide"] = True
                    ctx["offenders"]["False Start"] = slider
                    ctx["offenders"].setdefault("Illegal Motion", slider)
        elif line_sgs:
            ctx["seagull_line"] = line_sgs[0].name
        if roles:
            sg = self._seagull_player(off_team, roles[0][0])
            if sg is not None:
                ctx["offenders"]["Illegal Viper Substitution"] = sg
                if ctx["seagull_viper"]:
                    ctx["offenders"]["Missing Viper Jersey"] = self._seagull_player(off_team, ctx["seagull_viper"])
        self._presnap_ctx = ctx
        return ctx

    def _seagull_summary(self):
        from engine.position_fit import fit
        out = {}
        for sk, team in (("home", self.home_team), ("away", self.away_team)):
            rows = []
            for name, groups in (getattr(self, "_seagulls", {}) or {}).get(sk, {}).items():
                p = self._seagull_player(team, name)
                if p is None:
                    continue
                p.playing_as = None
                rows.append({"name": name, "player_id": p.player_id, "tag": f"SG{p.number}",
                             "position": p.position, "groups": list(groups),
                             "fits": {g: fit(p, g) for g in groups},
                             "snaps": dict(self._seagull_snaps.get(sk, {}).get(name, {}))})
            out[sk] = rows
        return out

    def _motion_summary(self):
        ctx = getattr(self, "_presnap_ctx", None)
        if not ctx:
            return None
        return {"movers": ctx["movers"], "in_motion": list(ctx["mover_names"]),
                "viper_motion": ctx["viper_motion"], "viper_align": ctx["viper_align"],
                "seagull_line": ctx["seagull_line"], "seagull_line_all": list(ctx.get("seagull_line_all", [])),
                "seagull_slide": ctx["seagull_slide"],
                "short_line": list(ctx.get("short_line", [])), "on_line": ctx.get("on_line"),
                "defense_seagull": ctx.get("defense_seagull"),
                "seagull_viper": ctx["seagull_viper"], "jersey_report": ctx["jersey_report"],
                "defense_adjusted": bool(ctx.get("defense_adjusted"))}

    def _running_start(self, carrier, family, yards):
        """A carrier who was in motion at the snap hits the line at speed."""
        ctx = getattr(self, "_presnap_ctx", None)
        if not ctx or yards <= 0 or carrier is None:
            return yards
        moving = carrier.name in ctx["mover_names"] or (
            ctx["seagull_slide"] and carrier.name == ctx["seagull_line"])
        if not moving:
            return yards
        edge = family.value in ("sweep_option", "speed_option", "viper_jet", "counter",
                                "lateral_spread", "trick_play")
        bonus = V2_ENGINE_CONFIG.get("motion_running_start", 0.06) * (1.0 if edge else 0.5)
        return int(round(yards * (1.0 + bonus)))

    def _midfield_on(self, team, unavail, side: str):
        lines = self._midfield_lines(team, unavail)
        if not lines:
            return []
        sk = self._side_key(team)
        state = self._mid_state()
        idx = min(state["line"][sk], len(lines) - 1)
        line = lines[idx]
        if side == "offense":
            return list(line)
        # Defense: the line's four best tacklers play defensive back, unless
        # a defensive specialist has come on for one of them.
        tack = lambda p: self._depth_score(p, "two_way")
        d = sorted(line, key=tack, reverse=True)[:4]
        spec = state["spec"][sk]
        live = getattr(self, "_transition_side", None) == sk
        if spec and d and (not live or state["live_spec"][sk]):
            sp = next((p for l in lines for p in l if p.name == spec and p not in line), None)
            if sp is not None:
                d[-1] = sp
        return d

    def _mid_state(self):
        st_ = getattr(self, "_mid_line_state", None)
        if st_ is None:
            st_ = self._mid_line_state = {"line": {"home": 0, "away": 0},
                                          "spec": {"home": None, "away": None},
                                          "changes": {"home": 0, "away": 0},
                                          "live_spec": {"home": False, "away": False},
                                          "spec_snaps": {"home": 0, "away": 0},
                                          "caught": {"home": 0, "away": 0}}
        return st_

    def _caught_roll(self, sk, state):
        """A change made while the ball is live can leave a team short."""
        if getattr(self, "_fast_break", None):
            return
        rate = V2_ENGINE_CONFIG.get("live_change_caught_rate", 0.0)
        if getattr(self, "_transition_side", None) == sk:
            # Transition Net: players who lost the ball recover depth in an
            # order they practiced, so a live change is caught less often.
            rate *= 1 - 0.5 * self._transition_net(sk)
        if random.random() < rate:
            self._fast_break = "away" if sk == "home" else "home"
            state["caught"][sk] += 1

    def _line_strength(self, line):
        return sum(scale_rating(p.overall) * self.player_fatigue_modifier(p)
                   for p in line) / max(1, len(line))

    def _rotation_preference(self, team, unit):
        """Bounded rest preference from HC and relevant coordinator, neutral without staff."""
        staff = getattr(self, "_home_coaching_staff" if team is self.home_team else "_away_coaching_staff", None) or {}
        hc = staff.get("head_coach")
        coordinator = staff.get("oc" if unit == "offense" else "dc")
        if unit == "midfield":
            cards = [c for c in (staff.get("oc"), staff.get("dc")) if c is not None]
            coord = sum(getattr(c, "rotations", 60) for c in cards) / len(cards) if cards else 60
        else:
            coord = getattr(coordinator, "rotations", 60)
        rotation = .6 * getattr(hc, "rotations", 60) + .4 * coord
        return max(-1., min(1., (rotation - 60.) / 35.))

    def _rotate_midfield(self, team, hard_out, ride):
        """Coach's line changes for one team. Lines change together and can
        change at any time, including during a live turnover."""
        cfg = V2_ENGINE_CONFIG.get("midfield_line", {})
        wr_w = V2_ENGINE_CONFIG.get("rotation_work_rate_weight", 0.5)
        sk = self._side_key(team)
        state = self._mid_state()
        lines = self._midfield_lines(team, hard_out)
        if not lines:
            return
        cur = min(state["line"][sk], len(lines) - 1)
        state["line"][sk] = cur
        line = lines[cur]
        outs = cfg.get("out", [74, 80, 86])
        if not isinstance(outs, (list, tuple)):
            outs = [outs]
        back = cfg.get("back", 90)
        energy = lambda l: sum(p.game_energy for p in l) / max(1, len(l))
        wr = sum(scale_rating(p.work_rate_rating) for p in line) / max(1, len(line))
        preference = self._rotation_preference(team, "midfield")
        out_mark = outs[min(cur, len(outs) - 1)] - ride - (wr - 75.0) * wr_w + 6 * preference
        in_transition = getattr(self, "_transition_side", None) == sk
        if in_transition:
            out_mark -= V2_ENGINE_CONFIG.get("live_change_tired_margin", 3)
        state["live_spec"][sk] = False
        new = cur
        if cur != 0 and energy(lines[0]) >= back and not in_transition:
            new = 0   # top line rested: send it back out
        elif energy(line) < out_mark:
            # Roll to the next line in order that is rested and good enough
            # to play about as well as the tired line does right now.
            accept = self._line_strength(line) * (1.0 - max(0., cfg.get("rest", 0.10) + .04 * preference))
            order = [(cur + k) % len(lines) for k in range(1, len(lines))]
            for i in order:
                cand = lines[i]
                if (energy(cand) >= max(back - 12, energy(line) + 8)
                        and self._line_strength(cand) >= accept):
                    new = i
                    break
        if new != cur:
            for p in line:
                p.game_shifts += 1
            state["line"][sk] = new
            state["changes"][sk] += 1
            self._lineup_cache = {}
            if in_transition:
                self._caught_roll(sk, state)
        # Defensive specialist: the best tackler not on the line comes on
        # for defensive possessions while she is fresh.
        cur_line = lines[state["line"][sk]]
        tack = lambda p: self._depth_score(p, "two_way")
        spec = state["spec"][sk]
        sp = next((p for l in lines for p in l if p.name == spec), None) if spec else None
        if sp is not None and (sp in cur_line or sp.game_energy < V2_ENGINE_CONFIG.get("defensive_specialist_off", 55)):
            state["spec"][sk] = None
            sp = None
        if sp is not None and in_transition and random.random() < V2_ENGINE_CONFIG.get("specialist_live_change_rate", 0.0):
            # The coach sends her on while the ball is live.
            state["live_spec"][sk] = True
            self._lineup_cache = {}
            self._caught_roll(sk, state)
        if sp is None:
            d = sorted(cur_line, key=tack, reverse=True)[:4]
            bench = [p for l in lines for p in l if p not in cur_line
                     and p.game_energy >= V2_ENGINE_CONFIG.get("defensive_specialist_on", 80)]
            if d and bench:
                best = max(bench, key=tack)
                if tack(best) >= tack(d[-1]) * (1.0 + V2_ENGINE_CONFIG.get("defensive_specialist_edge", 0.08)):
                    state["spec"][sk] = best.name
                    self._lineup_cache = {}

    def _on_field(self, team, unavail, side: str):
        return [p for p, _ in self._lineup(team, unavail, side)]

    def _rotate_shifts(self):
        """At each dead ball, coaches swap tired players for rested ones by
        position group, and bring rested starters back."""
        if not V2_ENGINE_CONFIG.get("shift_rotation_enabled", False):
            return
        if not hasattr(self, "_shift_rest"):
            self._shift_rest = {"home": set(), "away": set()}
        profiles = V2_ENGINE_CONFIG.get("rotation_profiles", {})
        ride = 0.0
        if self.state.quarter >= 4 and abs(self.state.home_score - self.state.away_score) <= 9:
            ride = V2_ENGINE_CONFIG.get("rotation_close_game_ride", 10)
        wr_w = V2_ENGINE_CONFIG.get("rotation_work_rate_weight", 0.5)

        self._lineup_cache = {}
        for side_key, team in (("home", self.home_team), ("away", self.away_team)):
            resting = self._shift_rest[side_key]
            hard_out = self._hard_out(team) | self._benched_names(team)
            if V2_ENGINE_CONFIG.get("midfield_lines_enabled", False):
                self._rotate_midfield(team, hard_out, ride)

            # 1. Rested players whose energy is back go back on.
            for p in team.players:
                if p.name in resting:
                    prof = profiles.get(p.position) or profiles.get("two_way", {})
                    if p.game_energy >= prof.get("back", 85):
                        resting.discard(p.name)

            # 2. Tired players on the field come off if a usable backup is fresh.
            for side in ("offense", "defense"):
                unavail = hard_out | resting
                lineup = self._lineup(team, unavail, side)
                on_names = {p.name for p, _ in lineup}
                swaps = {}
                preference = self._rotation_preference(team, side)
                for p, group in sorted(lineup, key=lambda x: x[0].game_energy):
                    # Re-evaluate after each accepted change: one backup cannot fill two slots.
                    unavail = hard_out | resting
                    current = self._lineup(team, unavail, side)
                    on_names = {a.name for a, _ in current}
                    if p.name not in on_names or group not in profiles:
                        continue
                    prof = profiles[group]
                    if swaps.get(group, 0) >= prof.get("max_swaps", 1):
                        continue
                    wr = scale_rating(p.work_rate_rating)
                    out_mark = prof["out"] - ride - (wr - 75.0) * wr_w + 6 * preference
                    if p.game_energy >= out_mark:
                        continue
                    if p.position == "Zeroback" and self._is_last_kicker(team, p, unavail | {p.name}):
                        continue
                    # Would a fresh backup play about as well as the tired
                    # starter does right now? "rest" is how much worse the
                    # coach accepts to save the starter for later.
                    tired_now = scale_rating(p.overall) * self.player_fatigue_modifier(p)
                    accept = tired_now * (1.0 - max(0., prof.get("rest", 0.05) + .04 * preference))
                    need = max(60.0, min(prof["back"] - 10, p.game_energy + 25), p.game_energy + 12)
                    cands = [(b, 1.0) for b in self._group_members(team, group)]
                    if group in COVER_FOR:
                        cands += [(b, COVER_RATING) for b in self._cover_pool(team, unavail, group)]
                    backups = [b for b, f in cands
                               if b.name not in unavail and b.name not in on_names
                               and b.game_energy >= need
                               and scale_rating(b.overall) * f * self.player_fatigue_modifier(b) >= accept]
                    if not backups:
                        continue
                    resting.add(p.name)
                    self._lineup_cache = {}
                    proposed = self._lineup(team, hard_out | resting, side)
                    proposed_names = {a.name for a, _ in proposed}
                    qualified = {b.name for b in backups}
                    if (len(proposed_names) < len(on_names) or p.name in proposed_names
                            or not (proposed_names - on_names) <= qualified
                            or not (proposed_names - on_names)):
                        resting.discard(p.name)
                        self._lineup_cache = {}
                        continue
                    p.game_shifts += 1
                    swaps[group] = swaps.get(group, 0) + 1
                    self._lineup_cache = {}

    def _apply_work_rate(self, off_team, off_unavail, def_team, def_unavail):
        per_snap = V2_ENGINE_CONFIG.get("work_rate_per_snap", 0.45)
        rest = V2_ENGINE_CONFIG.get("bench_recovery_per_snap", 0.5)
        weather = 1.0 + self.weather_info.get("stamina_drain_modifier", 0.0)
        profiles = V2_ENGINE_CONFIG.get("rotation_profiles", {})
        on_by_team = {}
        for team, unavail, side in ((off_team, off_unavail, "offense"),
                                    (def_team, def_unavail, "defense")):
            for p, group in self._lineup(team, unavail, side):
                if p.name in on_by_team.setdefault(team.name, set()):
                    continue  # two-way player already counted this snap
                stam_mult = max(0.5, 1.6 - scale_rating(getattr(p, "stamina", 35)) / 100.0)
                if group == "Midfield":
                    load = V2_ENGINE_CONFIG.get("midfield_line", {}).get("load", 1.0)
                else:
                    load = profiles.get(group, {}).get("load", 1.0)
                p.game_energy = max(0.0, p.game_energy - per_snap * stam_mult * load * weather)
                p.game_field_snaps += 1
                on_by_team[team.name].add(p.name)
        for team in (off_team, def_team):
            on_names = on_by_team.get(team.name, set())
            for p in team.players:
                if p.name not in on_names:
                    stam_rec = max(0.6, scale_rating(getattr(p, "stamina", 35)) / 75.0)
                    p.game_energy = min(100.0, p.game_energy + rest * stam_rec)
        # The charged lineup must remain in place through this snap. Changes
        # occur before the next play, after all previous exposure is resolved.

    def _defense_players(self, team):
        """Return defensive players (Keepers and DL)."""
        unavailable = self._unavailable_in_game(team)
        if V2_ENGINE_CONFIG.get("shift_rotation_enabled", False):
            on = self._on_field(team, unavailable, "defense")
            if on:
                return on
        defs = [p for p in team.players if p.position in ("Keeper", "Defensive Line")
                and p.name not in unavailable]
        if defs:
            return defs
        # Fallback: any available player on defense side
        fallback = [p for p in team.players if p.name not in unavailable]
        return fallback[:5] if fallback else [p for p in team.players if p.name not in self._ejected_names(team)][:5]

    def _punter(self, team):
        """The best punter available on this roster and his profile."""
        unavailable = self._unavailable_in_game(team)
        players = [p for p in team.players if p.name not in unavailable] or list(team.players)
        return PUNT.best_punter(players)

    def _punt_philosophy(self) -> float:
        """The offense's head coach on punting, -1 never to +1 field position first."""
        team = self.get_offensive_team()
        bias = self._st_preferences(team).get("field_position_bias", 0.0)
        return PUNT.philosophy(self._coaching_mods(),
                               self._style_knob("punt_aggression", 1.0),
                               self._style_knob("field_position_priority", 0.5) + 0.5 * bias)

    def _kicker_candidates(self, team):
        """Return best kicker candidates: ZBs first, then VPs, then SBs."""
        unavailable = self._unavailable_in_game(team)
        zbs = [p for p in team.players if p.position == "Zeroback" and p.name not in unavailable]
        if zbs:
            return zbs
        vps = [p for p in team.players if p.position == "Viper" and p.name not in unavailable]
        if vps:
            return vps
        sbs = [p for p in team.players if p.position == "Slotback" and p.name not in unavailable]
        if sbs:
            return sbs
        return self._offense_skill(team)

    def _credit_ol_blocks(self, team, yards_gained: int):
        """Credit OL players with blocks on positive-yard run plays.

        1-2 OL get a block credit per positive-yard rush, weighted by
        power + awareness. On big gainers (8+ yards), one blocker may
        earn a pancake (dominant block that sprung the runner).
        """
        ol_players = [p for p in team.players
                      if p.position == "Offensive Line"
                      and p.name not in self._unavailable_in_game(team)]
        if not ol_players:
            return

        block_weights = [p.power * 0.6 + p.awareness * 0.4 for p in ol_players]
        num_blocks = 1 if yards_gained < 5 else 2
        num_blocks = min(num_blocks, len(ol_players))

        blockers = random.choices(ol_players, weights=block_weights, k=num_blocks)
        seen = set()
        for b in blockers:
            if b.name not in seen:
                b.game_blocks += 1
                b.game_plays_involved += 1
                self.drain_player_energy(b, "lineman")
                seen.add(b.name)

        if yards_gained >= 5 and random.random() < 0.35:
            pancaker = random.choices(ol_players, weights=block_weights, k=1)[0]
            pancaker.game_pancakes += 1
            if pancaker.name not in seen:
                pancaker.game_blocks += 1
                pancaker.game_plays_involved += 1

    def _injured_names(self, team) -> set:
        """Return set of injured player names for a team (non-DTD injuries)."""
        if hasattr(self, 'injury_tracker') and self.injury_tracker:
            team_name = team.name if hasattr(team, 'name') else str(team)
            injuries = self.injury_tracker.active_injuries.get(team_name, [])
            return {inj.player_name for inj in injuries
                    if not inj.is_day_to_day}
        return set()

    def _is_blowout(self) -> bool:
        """Check if the current game is a blowout.

        Returns True when backups should be seeing more action:
        - 20+ point lead in Q3/Q4
        - 25+ point lead in late Q2 (≤5:00 remaining)
        """
        diff = abs(self.state.home_score - self.state.away_score)
        if self.state.quarter >= 3:
            return diff >= 20
        if self.state.quarter == 2 and self.state.time_remaining <= 300:
            return diff >= 25
        return False

    def _is_garbage_time_trailing(self) -> bool:
        """Trailing-team counterpart to ``_is_blowout``.

        When the deficit is statistically insurmountable, the coaching
        goal for the OFFENSE shifts from "win the game" to "score any
        points still available" — shutout prevention, stat accumulation,
        and dignity scoring.  In this state, the normal Q4 futility rule
        (refuse kicks that can't tie or win) is inverted: no kick will
        win, but any kick beats being shut out.

        Mirrors ``_is_blowout`` thresholds so that when one team is in a
        blowout (pulling starters), the other is in garbage-time-trailing
        (taking any available points).  Analogous to late-game blowouts
        in other sports where backups try to score against the opposing
        starters who are coasting.

        Triggers (offensive team is trailing by):
          - 20+ in Q3 or Q4 (any time), OR
          - 25+ in late Q2 (≤5:00 remaining)
        """
        score_diff = self._get_score_diff()
        if score_diff >= 0:
            return False
        deficit = abs(score_diff)
        if self.state.quarter >= 3:
            return deficit >= 20
        if self.state.quarter == 2 and self.state.time_remaining <= 300:
            return deficit >= 25
        return False

    def _team_avg_overall(self, team) -> float:
        """Mean ``player.overall`` across the given team's roster."""
        players = [p for p in team.players if getattr(p, "overall", None) is not None]
        if not players:
            return 60.0
        return sum(p.overall for p in players) / len(players)

    def _leading_team_talent_edge(self) -> float:
        """OVR points by which the *leading* team outclasses the trailing team.

        - Positive: the leading team is also the more talented side (a
          true talent mismatch — the kind of non-conference cupcake
          matchup where the big program should rest starters).
        - Negative: the leading team is actually the underdog on paper
          (upset in progress — no reason to pull starters).
        - Zero: evenly matched / tied game.

        Used by ``_blowout_tier`` to escalate rotation when a big lead
        is paired with a big talent gap — and explicitly NOT when the
        weaker team is pulling an upset (those deserve full effort).
        """
        score_diff = self.state.home_score - self.state.away_score
        if score_diff == 0:
            return 0.0
        talent_diff = (self._team_avg_overall(self.home_team)
                       - self._team_avg_overall(self.away_team))
        # If home leads, return home's talent edge.
        # If away leads, return away's talent edge (flip sign).
        return talent_diff if score_diff > 0 else -talent_diff

    def _blowout_tier(self, score_diff: float) -> int:
        """Return the blowout severity tier for the WINNING team.

        score_diff is positive when this team is winning.

        Tier 0: Not a blowout — no rotation changes.
        Tier 1 (Soft rotation): Start mixing backups in for a drive at a time.
                Trigger: 20+ pts Q3+, or 25+ pts late Q2.
        Tier 2 (Pull starters): Bench all skill-position starters for the game.
                Trigger: 25+ pts Q3+, or 30+ pts Q2.
        Tier 3 (Deep bench): Also rest defensive starters.
                Trigger: 35+ pts Q3+.

        V3.2 — Mismatch mercy rotation:
            When the leading team outclasses the trailing team by a
            significant talent margin (≥6 OVR pts) AND the lead is 30+
            by late Q2 (halftime) or any point in Q3+, escalate one
            tier.  This is the "don't burn starters in a non-conference
            cupcake" rule — it protects big programs from injuries in
            meaningless early-season mismatches.

            Not applied when the leading team is the underdog on paper
            (upset in progress — starters stay in to close it out).
        """
        if score_diff < 20:
            return 0
        quarter = self.state.quarter
        time_left = self.state.time_remaining

        tier = 0
        if quarter >= 3:
            if score_diff >= 35:
                tier = 3
            elif score_diff >= 25:
                tier = 2
            elif quarter == 4 and time_left <= 300 and score_diff >= 20:
                # Q4 under 5 minutes with 20+ lead — no reason for starters
                # to still be in, pull them
                tier = 2
            elif score_diff >= 20:
                tier = 1
        elif quarter == 2 and time_left <= 300:
            if score_diff >= 30:
                tier = 2
            elif score_diff >= 25:
                tier = 1

        # Mismatch mercy bump: escalate rotation when a big lead is
        # paired with a real talent gap.  Caps at tier 3.
        #
        # Philosophy: in a clear non-conference cupcake mismatch, pull
        # BOTH offensive and defensive starters together (tier 3).
        # There's no upside to leaving starters — on either side of the
        # ball — exposed to contact in a game that's already decided.
        # If the lead dissipates (trailing team mounts a comeback), the
        # score check naturally drops tier back down.
        talent_edge = self._leading_team_talent_edge()
        is_mismatch = talent_edge >= 6.0
        if is_mismatch:
            # Halftime rule: 30+ lead at/near halftime → pull offense AND
            # defense starters at the start of Q3.  "Don't burn starters
            # in a non-conference cupcake."
            if quarter == 2 and time_left <= 300 and score_diff >= 30:
                tier = max(tier, 3)
            elif quarter == 3 and time_left >= 540 and score_diff >= 30:
                # Opening minute of Q3 with a 30+ halftime lead — same rule
                tier = max(tier, 3)
            # General mismatch escalator: bump one tier whenever a blowout
            # is already forming against an outmatched opponent.  At tier 2
            # already (25+ in Q3+) this makes it tier 3 — both sides rest.
            elif tier >= 1 and score_diff >= 20:
                tier = min(3, tier + 1)

        return tier

    def _spread_the_love_offense(self, eligible, weights, for_receiving=False, play_family=None):
        """Rating-driven touch distribution.

        Philosophy: a player's ratings dictate their volume. Stars eat.
        LEAD/COMPLEMENT backs and top-ranked receivers are EXEMPT from
        ceiling/decay — they get the ball until they're gassed. Spread-
        the-love only manages rotation players to prevent random depth
        guys from hogging touches that should go to your best players.

        Rushing: LEAD ~50-55% of carries, COMPLEMENT ~20-25%, rest split.
        Receiving: Ordinal recv_rank (1-5) sets target share weighted by
        the player's recv_score rating. A star on a bad team still
        dominates because the rating gap drives volume.
        """
        if not eligible:
            return weights

        team = self.get_offensive_team()
        style = getattr(team, 'offense_style', 'balanced')
        profile = STARTER_FIRST_LOOK.get(style, STARTER_FIRST_LOOK["balanced"])
        rotation_ceiling = profile["rotation_ceiling"]

        def _relevant_touches(p):
            total = getattr(p, "game_touches", 0)
            if for_receiving:
                return getattr(p, "game_kick_pass_receptions", 0)
            else:
                kp_thrown = getattr(p, "game_kick_passes_thrown", 0)
                return max(0, total - kp_thrown)

        designated_indices = set()
        rotation_indices = []

        for i, p in enumerate(eligible):
            if not for_receiving:
                zb_style = getattr(p, "game_zb_style", "")
                if zb_style == "kick_dominant":
                    weights[i] *= 0.05
                    rotation_indices.append(i)
                    continue
                rush_rank = getattr(p, "game_rush_rank", "")
                if rush_rank in ("LEAD", "COMPLEMENT"):
                    designated_indices.add(i)
                    continue
            else:
                recv_rank = getattr(p, "game_recv_rank", 0)
                if recv_rank >= 1:
                    designated_indices.add(i)
                    continue

            rotation_indices.append(i)

        for i in rotation_indices:
            touches = _relevant_touches(eligible[i])
            if touches >= rotation_ceiling:
                overage = touches - rotation_ceiling
                decay = 0.82 ** (overage + 1)
                weights[i] *= max(0.04, decay)
            elif touches >= rotation_ceiling * 0.85:
                approach_pct = (touches - rotation_ceiling * 0.85) / (rotation_ceiling * 0.15)
                soft_decay = 1.0 - (approach_pct * 0.25)
                weights[i] *= max(0.4, soft_decay)

        if not for_receiving:
            lead_forced = {"ground_control": 0.62, "stampede": 0.58, "ball_control": 0.56,
                           "slick_n_slide": 0.54, "balanced": 0.54, "ghost": 0.44,
                           "boot_raid": 0.40, "lateral_spread": 0.38, "chain_gang": 0.36}
            comp_forced = {"ground_control": 0.22, "stampede": 0.22, "ball_control": 0.20,
                           "slick_n_slide": 0.20, "balanced": 0.20, "ghost": 0.18,
                           "boot_raid": 0.16, "lateral_spread": 0.16, "chain_gang": 0.14}
            cop_forced_speed = 0.40
            cop_forced_normal = 0.04

            speed_play_families = {"speed_option", "sweep_option", "viper_jet"}
            is_speed_play = (play_family and
                             hasattr(play_family, 'value') and
                             play_family.value in speed_play_families) or (
                             isinstance(play_family, str) and
                             play_family in speed_play_families)

            lead_player = None
            comp_player = None
            cop_player = None
            for i, p in enumerate(eligible):
                rank = getattr(p, "game_rush_rank", "")
                if rank == "LEAD":
                    lead_player = (i, p)
                elif rank == "COMPLEMENT":
                    comp_player = (i, p)
                elif rank == "CHANGE_OF_PACE":
                    cop_player = (i, p)

            if lead_player or comp_player or cop_player:
                roll = random.random()
                lead_pct = lead_forced.get(style, 0.40) if lead_player else 0.0
                comp_pct = comp_forced.get(style, 0.18) if comp_player else 0.0
                if is_speed_play:
                    lead_pct *= 0.5
                    cop_pct = cop_forced_speed if cop_player else 0.0
                else:
                    cop_pct = cop_forced_normal if cop_player else 0.0

                def _force_player(idx):
                    for j in range(len(weights)):
                        weights[j] = 0.01
                    weights[idx] = 100.0

                if roll < lead_pct and lead_player:
                    _force_player(lead_player[0])
                elif roll < lead_pct + comp_pct and comp_player:
                    _force_player(comp_player[0])
                elif roll < lead_pct + comp_pct + cop_pct and cop_player:
                    _force_player(cop_player[0])

        else:
            recv_rank_map = {}
            recv_rating_map = {}
            for i, p in enumerate(eligible):
                rr = getattr(p, "game_recv_rank", 0)
                if rr >= 1:
                    recv_rank_map[i] = rr
                    hands = getattr(p, 'hands', 70)
                    spd = p.speed
                    lat = p.lateral_skill
                    recv_rating_map[i] = hands * 1.3 + spd * 1.0 + lat * 0.8

            if recv_rank_map:
                total_rating = sum(recv_rating_map.values())
                if total_rating > 0:
                    for i in recv_rank_map:
                        rating_share = recv_rating_map[i] / total_rating
                        rank_bonus = max(0.5, 1.6 - (recv_rank_map[i] - 1) * 0.20)
                        weights[i] *= rating_share * rank_bonus * len(recv_rank_map) * 3.0

                    for i in rotation_indices:
                        if i not in recv_rank_map:
                            weights[i] *= 0.08

        if self._is_blowout():
            max_w = max(weights) if weights else 1.0
            for i in designated_indices:
                weights[i] *= 0.5
            for i in rotation_indices:
                floor = max_w * 0.30
                if weights[i] < floor:
                    weights[i] = floor

        for i in range(len(weights)):
            weights[i] = max(0.02, weights[i])

        return weights

    def _spread_the_love_defense(self, pool, weights):
        """Starter-first-look for defense + spread tackles across the lineup.

        Phase 1: Starter-first-look — roll a probability to see if only
        starters compete for this tackle. If it misses, full rotation.
        Phase 2: Overuse decay and underuse boost for balance.
        Phase 3: Blowout reserves get flattened weights.
        """
        if not pool:
            return weights

        starters = [i for i, p in enumerate(pool) if getattr(p, 'game_def_role', 'ROTATION') == "STARTER"]
        has_starters = len(starters) >= 2

        if has_starters:
            starter_first_look_prob = 0.65
            if self._is_blowout():
                starter_first_look_prob = 0.30
            if random.random() < starter_first_look_prob:
                for i in range(len(weights)):
                    if i not in starters:
                        weights[i] *= 0.08

        all_tackles = [getattr(p, "game_tackles", 0) for p in pool]
        avg_tackles = sum(all_tackles) / max(1, len(all_tackles))

        for i, p in enumerate(pool):
            tackles = getattr(p, "game_tackles", 0)
            is_starter = getattr(p, 'game_def_role', 'ROTATION') == "STARTER"

            starter_ceiling = 10 if is_starter else 6
            if tackles >= starter_ceiling:
                _decay = 0.60 ** ((tackles - starter_ceiling + 1) / 3.0)
                weights[i] *= max(0.10, _decay)
            elif tackles >= 4:
                _decay = 0.65 ** ((tackles - 3) / 3.0)
                weights[i] *= max(0.15, _decay)
            elif avg_tackles >= 2 and tackles <= 1:
                underuse_boost = 1.4 + (avg_tackles - tackles) * 0.2
                weights[i] *= min(2.5, underuse_boost)

        if self._is_blowout():
            max_w = max(weights) if weights else 1.0
            for i in range(len(weights)):
                floor = max_w * 0.25
                if weights[i] < floor:
                    weights[i] = floor + weights[i] * 0.5

        return weights

    def simulate_game(self) -> Dict:
        # V2: Apply pregame composure modifiers
        self._apply_pregame_composure()

        self.kickoff("away")

        for quarter in range(1, 5):
            self.state.quarter = quarter
            self._apply_weather_period(quarter)
            self.state.time_remaining = 600  # 10-minute quarters
            if quarter in (1, 3):
                self._roll_half_form(0 if quarter == 1 else 1)

            if quarter == 3:
                self._halftime_caller_change()
                self._apply_halftime_coaching_adjustments()
                self.recover_energy_halftime()
                # Clear halftime benches — performance-benched players get second chance
                self._clear_halftime_benches()
                # Reset timeouts and 3-minute warning for second half
                self.state.home_timeouts = 4
                self.state.away_timeouts = 4
                self.state.three_min_warning_triggered = False
                # V2.4: Reset half-level play-family frequency counters
                # Solved families persist — but the frequency tracking resets
                self._home_family_freq_half = {}
                self._away_family_freq_half = {}

            while self.state.time_remaining > 0:
                # ── Defensive Bonus Possession: pre-drive check ──
                # If a bonus is ready to trigger (drives_until_bonus == 0),
                # award it now before the next drive starts.
                if self._bonus_drives_remaining == 0 and self._bonus_recipient:
                    bonus_team = self._bonus_recipient
                    bonus_team_name = self.home_team.name if bonus_team == "home" else self.away_team.name
                    self._bonus_recipient = ""
                    self._bonus_drives_remaining = -1
                    # Force the bonus possession from the baseline yard line
                    _bonus_baseline = V2_ENGINE_CONFIG.get("starting_yard_line", 20)
                    self.state.possession = bonus_team
                    self.state.field_position = _bonus_baseline
                    self.state.ball_x = FW.MIDDLE
                    self.state.down = 1
                    self.state.yards_to_go = 20
                    self.state.kick_mode = False
                    self._next_drive_is_bonus = True

                    # Synthetic play log entry so the UI can display the bonus
                    stamina = self.state.home_stamina if bonus_team == "home" else self.state.away_stamina
                    self.state.play_number += 1
                    bonus_play = Play(
                        play_number=self.state.play_number,
                        quarter=self.state.quarter,
                        time=self.state.time_remaining,
                        possession=bonus_team,
                        field_position=_bonus_baseline,
                        down=1,
                        yards_to_go=20,
                        play_type="bonus_possession",
                        play_family="none",
                        players_involved=[],
                        yards_gained=0,
                        result="bonus_possession",
                        description=f"BONUS POSSESSION — {bonus_team_name} gets an extra drive after the interception",
                        fatigue=round(stamina, 1),
                    )
                    # Synthetic markers must carry the live score; otherwise
                    # box-score consumers see an artificial reset to 0-0.
                    bonus_play.home_score_after = self.state.home_score
                    bonus_play.away_score_after = self.state.away_score
                    self.play_log.append(bonus_play)

                _is_bonus = getattr(self, '_next_drive_is_bonus', False)
                self._next_drive_is_bonus = False
                self.simulate_drive(is_bonus_drive=_is_bonus)
                self._between_series()
                if self.state.time_remaining <= 0:
                    break

                # ── Defensive Bonus Possession: post-drive countdown ──
                # When an INT sets bonus_possession_team, we need the
                # intercepting team to run ONE full drive before the
                # bonus triggers.
                if self.state.bonus_possession_team and self.state.bonus_possession_team not in ("", "_armed"):
                    # Fresh INT this drive — start the countdown
                    self._bonus_recipient = self.state.bonus_possession_team
                    self._bonus_drives_remaining = 1  # 1 more drive before bonus
                    self.state.bonus_possession_team = ""
                elif self._bonus_drives_remaining > 0:
                    # Intercepting team just finished their drive
                    self._bonus_drives_remaining -= 1

                # V2: Underdog surge check each drive
                self._check_underdog_surge()

            # Clear bonus possession at end of half — does not carry over.
            # (This ran after every quarter, wiping bonuses earned late in
            # Q1 and Q3 before they could be used.)
            if quarter in (2, 4):
                self.state.bonus_possession_team = ""
                self._bonus_recipient = ""
                self._bonus_drives_remaining = -1

            if quarter == 2:
                self._home_halftime_score = self.state.home_score
                self._away_halftime_score = self.state.away_score

        # ── OVERTIME (postseason only) ──
        # If scores are tied after regulation AND this is a playoff/bowl game,
        # play successive 8-minute overtime quarters until someone wins.
        # Regular season ties remain as ties.
        if (self._is_playoff
                and self.state.home_score == self.state.away_score):
            self._simulate_overtime()

        # ── Phase 2: Postgame chemistry drift signals ──
        # Each player's snap_share + team result feed log_game_drift_signals.
        # Signals append to player.chemistry_drift_log; consolidated season-end.
        self._emit_postgame_drift_signals()

        return self.generate_game_summary()

    def _emit_postgame_drift_signals(self) -> None:
        """Append per-player drift signals based on this game's outcome."""
        from engine.chemistry import log_game_drift_signals

        home_won = self.state.home_score > self.state.away_score
        away_won = self.state.away_score > self.state.home_score
        # Comeback flag: trailed at half by 14+ and ended up winning.
        home_comeback = (
            home_won
            and (self._away_halftime_score - self._home_halftime_score) >= 14
        )
        away_comeback = (
            away_won
            and (self._home_halftime_score - self._away_halftime_score) >= 14
        )

        for team, won, was_comeback in [
            (self.home_team, home_won, home_comeback),
            (self.away_team, away_won, away_comeback),
        ]:
            if not team or not team.players:
                continue
            # Total team offensive snaps (denominator for snap_share).
            total_snaps = sum(getattr(p, "game_offensive_snaps", 0) for p in team.players)
            if total_snaps <= 0:
                continue
            for p in team.players:
                snaps = getattr(p, "game_offensive_snaps", 0)
                snap_share = snaps / total_snaps
                log_game_drift_signals(
                    p,
                    snap_share=snap_share,
                    team_won=won,
                    was_comeback=was_comeback,
                    is_demoted_starter=getattr(p, "recent_demotion", False),
                    mentee_breakout=getattr(p, "mentee_breakout_this_game", False),
                    injury_comeback=getattr(p, "injury_comeback_this_game", False),
                    coaching_change_survived=getattr(p, "coaching_change_survived_flag", False),
                )

    def _simulate_overtime(self):
        """Play overtime quarters until someone wins.

        Overtime rules:
        - Each OT period is one 8-minute quarter
        - Coin flip determines first possession (alternates each OT)
        - Each team gets 4 timeouts per OT period (fresh)
        - 3-minute warning applies in each OT quarter
        - No limit on OT periods — play until someone wins
        - Maximum 5 OT periods (safety valve to prevent infinite loops)
        """
        max_ot_periods = 5
        ot_number = 0

        while (self.state.home_score == self.state.away_score
               and ot_number < max_ot_periods):
            ot_number += 1
            self.state.quarter = 4 + ot_number  # Q5, Q6, Q7...
            self._apply_weather_period(self.state.quarter)
            self.state.time_remaining = 480  # 8-minute quarters

            # Fresh timeouts each OT period
            self.state.home_timeouts = 4
            self.state.away_timeouts = 4
            self.state.three_min_warning_triggered = False

            # Alternate possession each OT (first OT: away starts, like Q3)
            if ot_number % 2 == 1:
                self.state.possession = "away"
            else:
                self.state.possession = "home"

            # Start from the 20-yard line (no delta adjustment in OT)
            self.state.field_position = 20
            self.state.down = 1
            self.state.yards_to_go = 20
            self.state.kick_mode = False

            # Clear bonus possession state
            self.state.bonus_possession_team = ""
            self._bonus_recipient = ""
            self._bonus_drives_remaining = -1

            # Recover some energy for OT
            for p in self.home_team.players:
                p.game_energy = min(100.0, p.game_energy + 20.0)
            for p in self.away_team.players:
                p.game_energy = min(100.0, p.game_energy + 20.0)

            # Log the OT start
            self.state.play_number += 1
            stamina = (self.state.home_stamina if self.state.possession == "home"
                       else self.state.away_stamina)
            ot_label = f"OVERTIME PERIOD {ot_number}"
            ot_play = Play(
                play_number=self.state.play_number,
                quarter=self.state.quarter,
                time=self.state.time_remaining,
                possession=self.state.possession,
                field_position=20,
                down=1,
                yards_to_go=20,
                play_type="overtime",
                play_family="none",
                players_involved=[],
                yards_gained=0,
                result="overtime",
                description=f"{ot_label} — {self.home_team.name} {self.state.home_score}, {self.away_team.name} {self.state.away_score}",
                fatigue=round(stamina, 1),
            )
            ot_play.home_score_after = self.state.home_score
            ot_play.away_score_after = self.state.away_score
            self.play_log.append(ot_play)

            # Run the OT quarter like a normal quarter
            while self.state.time_remaining > 0:
                _is_bonus = getattr(self, '_next_drive_is_bonus', False)
                self._next_drive_is_bonus = False
                self.simulate_drive(is_bonus_drive=_is_bonus)
                if self.state.time_remaining <= 0:
                    break

                if self.state.bonus_possession_team and self.state.bonus_possession_team not in ("", "_armed"):
                    self._bonus_recipient = self.state.bonus_possession_team
                    self._bonus_drives_remaining = 1
                    self.state.bonus_possession_team = ""
                elif self._bonus_drives_remaining > 0:
                    self._bonus_drives_remaining -= 1

                if self._bonus_drives_remaining == 0 and self._bonus_recipient:
                    bonus_team = self._bonus_recipient
                    self._bonus_recipient = ""
                    self._bonus_drives_remaining = -1
                    self.state.possession = bonus_team
                    self.state.field_position = 20
                    self.state.down = 1
                    self.state.yards_to_go = 20
                    self.state.kick_mode = False
                    self._next_drive_is_bonus = True

            # Clear bonus state at end of OT period
            self.state.bonus_possession_team = ""
            self._bonus_recipient = ""
            self._bonus_drives_remaining = -1

    def _apply_halftime_coaching_adjustments(self):
        for side in ("home", "away"):
            mods = self.home_coaching_mods if side == "home" else self.away_coaching_mods
            cls = mods.get("hc_classification", "")
            cls_fx = mods.get("classification_effects", {})

            # V2.2: Personality modifiers for halftime adjustments
            pf = mods.get("personality_factors", {})
            sub_fx = mods.get("sub_archetype_effects", {})
            adapt_f = pf.get("adaptability", 1.0)
            stub_f = pf.get("stubbornness", 1.0)

            if cls == "gameday_manager":
                adj = cls_fx.get("halftime_adjustment_bonus", 0.0)
                # V2.2: Adaptability + adjuster sub-archetype scale halftime adjustment
                adj *= adapt_f * (2.0 - stub_f) * sub_fx.get("halftime_adjustment_multiplier", 1.0)
                if adj > 0:
                    if side == "home":
                        self.home_game_rhythm = 1.0 + (self.home_game_rhythm - 1.0) * (1.0 - adj)
                    else:
                        self.away_game_rhythm = 1.0 + (self.away_game_rhythm - 1.0) * (1.0 - adj)

            if cls == "motivator":
                boost = cls_fx.get("trailing_halftime_boost", 0.0)
                # V2.2: Firestarter sub-archetype amplifies trailing boost
                boost *= sub_fx.get("trailing_halftime_boost_multiplier", 1.0)
                if boost > 0:
                    my_half = self._home_halftime_score if side == "home" else self._away_halftime_score
                    opp_half = self._away_halftime_score if side == "home" else self._home_halftime_score
                    if my_half < opp_half:
                        # ── Phase 4: Spine modulates the adversity boost ──
                        # High spine extends the boost; high tilt crumbles it.
                        from engine.chemistry import adversity_boost_with_spine
                        team = self.home_team if side == "home" else self.away_team
                        if team and team.chemistry.spine > 0:
                            boost, team.chemistry = adversity_boost_with_spine(
                                boost, team.chemistry,
                            )
                        if side == "home":
                            self.home_game_rhythm = min(1.35, self.home_game_rhythm + boost)
                        else:
                            self.away_game_rhythm = min(1.35, self.away_game_rhythm + boost)

        # ── V2.5: Halftime DC gameplan re-roll ──
        # Re-roll each DC's gameplan at halftime, biased by first-half play
        # distribution. If the opposing offense leaned heavily on one play type
        # in the first half, the DC tightens suppression on that category.
        self._reroll_dc_gameplan_at_halftime()

    def _reroll_dc_gameplan_at_halftime(self):
        """Re-roll DC gameplans at halftime using first-half tendencies.

        The DC "watches film" at halftime: play types the opposing offense
        ran most frequently get a suppression bias shift of up to -0.06.
        The re-roll still uses the normal stochastic process, but the center
        shifts toward the offense's heaviest tendency.
        """
        from engine.coaching import roll_dc_gameplan

        play_types = ("run", "lateral", "kick_pass", "trick")

        for def_side, off_freq, coaching_staff, gp_attr in [
            ("home", self._away_family_freq_half, self._home_coaching_staff, "home_dc_gameplan"),
            ("away", self._home_family_freq_half, self._away_coaching_staff, "away_dc_gameplan"),
        ]:
            if not coaching_staff:
                continue

            # Re-roll base gameplan on the same side-specific seeded stream.
            rng = (self._home_coaching_rng if def_side == "home"
                   else self._away_coaching_rng)
            new_gp = roll_dc_gameplan(coaching_staff, rng=rng)

            # Calculate tendency bias from first-half play distribution
            total_plays = sum(off_freq.get(pt, 0) for pt in play_types)
            if total_plays >= 8:  # Need enough data to draw conclusions
                for pt in play_types:
                    pt_count = off_freq.get(pt, 0)
                    pt_pct = pt_count / total_plays
                    # If a play type was run > 40% of the time, apply bias
                    if pt_pct > 0.40:
                        # Bias scales from 0 at 40% to -0.06 at 80%+
                        bias = min(0.06, (pt_pct - 0.40) * 0.15)
                        new_gp[pt] = max(0.75, new_gp[pt] - bias)

                # Recalculate game temperature after bias adjustments
                avg_val = sum(new_gp.get(pt, 1.0) for pt in play_types) / len(play_types)
                if avg_val <= 0.90:
                    new_gp["game_temperature"] = "cold"
                elif avg_val >= 1.02:
                    new_gp["game_temperature"] = "hot"
                else:
                    new_gp["game_temperature"] = "neutral"

            setattr(self, gp_attr, new_gp)

            # Log the re-roll
            self._adaptation_log.append(
                f"HALFTIME ADJUSTMENT: {def_side.upper()} DC re-evaluated gameplan "
                f"(temp: {new_gp.get('game_temperature', 'neutral')})"
            )

    def _check_rouge_pindown(self, receiving_team_obj, kicking_possession: str,
                             coverage_runner=None) -> bool:
        return_speed = receiving_team_obj.avg_speed
        pindown_bonus = self._current_style().get("pindown_bonus", 0.0)
        receiving_defense = self.away_defense if kicking_possession == "home" else self.home_defense
        pindown_defense_factor = receiving_defense.get("pindown_defense", 1.0)
        return_chance = (scale_rating(return_speed, "rescale_speed") / 90) * (1.0 - pindown_bonus * 0.3) / pindown_defense_factor
        kicking_st = self.home_st if kicking_possession == "home" else self.away_st
        return_chance /= kicking_st["coverage_modifier"] ** 0.25
        if coverage_runner is not None:
            speed = coverage_runner.speed * self.player_fatigue_modifier(coverage_runner)
            chase = scale_rating(speed, "rescale_speed") - scale_rating(return_speed, "rescale_speed")
            return_chance -= max(-0.05, min(0.05, chase / 250))
        return_chance = max(0.75, min(0.98, return_chance))
        can_return_out = random.random() < return_chance
        return not can_return_out

    def _apply_rouge_pindown(self, kicking_possession: str, receiving_possession: str):
        self.state.possession = kicking_possession
        self.add_score(1)
        self.state.possession = receiving_possession
        self.state.field_position = 25
        self.state.down = 1
        self.state.yards_to_go = 20

    def kickoff(self, receiving_team: str):
        """Dynamic field position system — no traditional kickoff.

        Possession alternates, but starting field position is based on
        score differential: start at the baseline +/- however many points you
        lead or trail. Clamped to the 1 yard line minimum.

        V2.4: Baseline is configurable (default 20, set to 15 for tighter scoring).
        At 15: teams must go 85 yards instead of 80, adding ~1.5 extra plays per
        drive — 24 extra turnover/penalty opportunities per game.

        Down 14 → start at baseline+14. Up 21 → start at 1. Tied → start at baseline.
        """
        self.state.possession = receiving_team
        self._next_drive_origin = "score_restart" if self.play_log else "opening"
        baseline = V2_ENGINE_CONFIG.get("starting_yard_line", 20)

        # Calculate score differential from receiving team's perspective
        if receiving_team == "home":
            their_score = self.state.home_score
            opp_score = self.state.away_score
        else:
            their_score = self.state.away_score
            opp_score = self.state.home_score

        point_differential = their_score - opp_score  # positive = leading
        # Cap at opponent's 20 (field position 80) — even in a blowout,
        # the trailing team never starts past the opp 20.
        start_position = (max(1, min(80, int(baseline - point_differential)))
                          if V2_ENGINE_CONFIG.get("delta_restarts_enabled", True)
                          else max(1, min(80, int(baseline))))

        # Track delta yards — field position cost of the score-differential kickoff system
        # Leading teams start drives further back; delta yards = yards lost to this mechanic
        delta_cost = baseline - start_position  # positive = gave up yards, negative = got bonus yards
        if receiving_team == "home":
            self.state.home_delta_yards += delta_cost
            if delta_cost > 0:
                self.state.home_delta_drives += 1
        else:
            self.state.away_delta_yards += delta_cost
            if delta_cost > 0:
                self.state.away_delta_drives += 1

        # Flag for the upcoming drive — did it start under delta penalty?
        self._current_drive_delta = delta_cost > 0
        self._current_drive_delta_cost = delta_cost

        self.state.field_position = start_position
        self.state.ball_x = FW.MIDDLE
        self.state.down = 1
        self.state.yards_to_go = 20

    def simulate_drive(self, is_bonus_drive: bool = False):
        self._is_bonus_drive = is_bonus_drive
        # Quarter boundaries can split a drive without a new possession.
        origin = "bonus_possession" if is_bonus_drive else self._next_drive_origin
        # No new origin means the same possession carried over a quarter
        # break. The drive log joins it to the drive it continues.
        self._drive_continues = origin is None and bool(self.drive_log)
        from .delta_playbook import possession_context
        self._delta_playbook_context = possession_context(origin, self._current_drive_delta_cost,
            self.state.field_position, getattr(self, "_delta_playbook_context", None))
        if origin is not None:
            self._delta_retained_miss = False
        if origin is not None:
            self._drive_origin = origin
            self._offensive_setup.clear()
            self.__dict__.setdefault("_cross_memory", {}).clear()
            self._last_family = {"home": None, "away": None}
            self._drive_probe = None
            self._possession_snap_count = 0
            self._analytics_possession_id = getattr(self,"_analytics_possession_id",-1)+1
        self._next_drive_origin = None
        style = self._current_style()
        tempo = style["tempo"]
        # Chase mode tempo override — faster pace when trailing big
        if self._resolve_weight_mode() == "chase":
            chase_tempo = style.get("chase_tempo_override")
            if chase_tempo is not None:
                tempo = max(tempo, chase_tempo)
        max_plays = int(20 + tempo * 15)
        self.drive_play_count = 0
        self._drive_chain_positive = 0
        self._drive_yards = 0
        self._drive_consecutive_completions = 0
        self.state.kick_mode = False

        if self.state.possession == "home" and self._home_momentum_plays > 0:
            self.home_game_rhythm = min(1.35, self.home_game_rhythm + 0.04 * self._home_momentum_plays)
            self._home_momentum_plays = 0
        elif self.state.possession == "away" and self._away_momentum_plays > 0:
            self.away_game_rhythm = min(1.35, self.away_game_rhythm + 0.04 * self._away_momentum_plays)
            self._away_momentum_plays = 0

        drive_team = self.state.possession
        drive_play_log_start = len(self.play_log)
        drive_start = self.state.field_position
        drive_quarter = self.state.quarter
        drive_delta = self._current_drive_delta
        drive_delta_cost = self._current_drive_delta_cost
        self._current_drive_delta = False  # Reset for next drive
        self._current_drive_delta_cost = 0
        drive_plays = 0
        drive_yards = 0
        drive_result = "stall"
        drive_timeout_log_start = len(self.timeout_log)  # snapshot for per-drive timeout count

        # ── V2.4: Reset per-drive play-family frequency counters ──
        if drive_team == "home":
            self._home_family_freq_drive = {}
        else:
            self._away_family_freq_drive = {}

        # ── V2.5: Film Study Escalation — roll per drive ──
        if drive_team == "home":
            self._home_drive_count += 1
        else:
            self._away_drive_count += 1
        self._roll_drive_escalation()

        # Between-drive recovery: players get a brief rest
        self.recover_energy_between_drives()

        # ── Coaching substitutions: evaluate benching/resting between drives ──
        # Process bench expirations first (1-drive rests return to active)
        just_returned = self._process_bench_expirations(self.home_team)
        just_returned |= self._process_bench_expirations(self.away_team)
        # Then evaluate new substitutions (skip players who just came off bench)
        self.evaluate_coaching_substitutions(just_returned)

        while self.drive_play_count < max_plays and self.state.time_remaining > 0:
            self.drive_play_count += 1
            analytics_before = self._analytics_state()
            play = self.simulate_play()
            play.analytics_before = analytics_before
            play.analytics_resolution = self._analytics_state()
            play.home_score_after = self.state.home_score
            play.away_score_after = self.state.away_score
            self.play_log.append(play)
            drive_plays += 1
            if (play.result in LIVE_TURNOVER_RESULTS
                    and self.state.possession != drive_team):
                self._pending_transition = drive_team

            # ── V2.4: Track play-family frequency for adaptation ──
            _pf_dc_type = None
            if play.play_family and play.play_family != "none":
                pf_name = play.play_family if isinstance(play.play_family, str) else play.play_family.value
                _pf_dc_type = PLAY_FAMILY_TO_DC_TYPE.get(
                    PlayFamily(pf_name) if pf_name in [e.value for e in PlayFamily] else None
                )
                if _pf_dc_type:
                    if drive_team == "home":
                        self._home_family_freq_drive[_pf_dc_type] = self._home_family_freq_drive.get(_pf_dc_type, 0) + 1
                        self._home_family_freq_half[_pf_dc_type] = self._home_family_freq_half.get(_pf_dc_type, 0) + 1
                    else:
                        self._away_family_freq_drive[_pf_dc_type] = self._away_family_freq_drive.get(_pf_dc_type, 0) + 1
                        self._away_family_freq_half[_pf_dc_type] = self._away_family_freq_half.get(_pf_dc_type, 0) + 1
                    # V3: Track kick pass sub-families at granular level for DC adaptation
                    kp_sf = getattr(play, 'kick_pass_subfamily', '')
                    if kp_sf:
                        if drive_team == "home":
                            self._home_family_freq_drive[kp_sf] = self._home_family_freq_drive.get(kp_sf, 0) + 1
                            self._home_family_freq_half[kp_sf] = self._home_family_freq_half.get(kp_sf, 0) + 1
                        else:
                            self._away_family_freq_drive[kp_sf] = self._away_family_freq_drive.get(kp_sf, 0) + 1
                            self._away_family_freq_half[kp_sf] = self._away_family_freq_half.get(kp_sf, 0) + 1
            # V3: Track formation-play pairs for DC Solved Puzzle
            if _pf_dc_type and hasattr(play, 'formation') and play.formation:
                fp_key = f"{play.formation}:{_pf_dc_type}"
                if drive_team == "home":
                    self._home_family_freq_drive[fp_key] = self._home_family_freq_drive.get(fp_key, 0) + 1
                    self._home_family_freq_half[fp_key] = self._home_family_freq_half.get(fp_key, 0) + 1
                else:
                    self._away_family_freq_drive[fp_key] = self._away_family_freq_drive.get(fp_key, 0) + 1
                    self._away_family_freq_half[fp_key] = self._away_family_freq_half.get(fp_key, 0) + 1

            # V2.4: Decay solved families when offense breaks tendency
            if V2_ENGINE_CONFIG.get("play_family_adaptation_enabled", False):
                self._decay_solved_families(drive_team, _pf_dc_type)

            self._last_play_yards = play.yards_gained
            if play.yards_gained > 0 and play.play_type not in ["punt"]:
                drive_yards += play.yards_gained
                self._drive_yards = drive_yards
                self._drive_chain_positive += 1
                self._drive_consecutive_negative = 0
            else:
                self._drive_chain_positive = 0
                if play.play_type not in ("penalty", "kneel", "bonus_possession", "punt"):
                    self._drive_consecutive_negative += 1

            # ── Shock & Awe: tempo_fatigue_export — drain opponent stamina ──
            tfe = style.get("tempo_fatigue_export", 0.0)
            if tfe > 0:
                weather_drain = 1.0 + self.weather_info.get("stamina_drain_modifier", 0.0)
                export_drain = tfe * weather_drain
                if self.state.possession == "home":
                    self.state.away_stamina = max(40, self.state.away_stamina - export_drain)
                else:
                    self.state.home_stamina = max(40, self.state.home_stamina - export_drain)

            # Kneel plays manage their own clock — skip normal time deduction
            if play.play_type == "kneel":
                # V2.8: Defense calls timeout after kneel to preserve clock
                # and force the offense to run more plays.
                def_called_to = False
                if self.state.time_remaining > 0:
                    def_called_to = self._call_defensive_timeout_on_kneel(drive_team)
                    if def_called_to:
                        def_side_name = "away" if drive_team == "home" else "home"
                        def_team_name = (self.away_team.name if drive_team == "home"
                                         else self.home_team.name)
                        def_to_left = (self.state.home_timeouts if def_side_name == "home"
                                       else self.state.away_timeouts)
                        play.description += (
                            f" | TIMEOUT {def_team_name} (defensive,"
                            f" {def_to_left} remaining)"
                        )
                if self.state.time_remaining <= 0:
                    drive_result = "kneel"
                    break
                # If the defense did NOT call timeout, the game clock is
                # running.  When the remaining game clock is less than the
                # play clock (40s), the play clock will expire before the
                # next snap is required — the game is over.
                play_clock = V2_ENGINE_CONFIG.get("play_clock_limit", 40)
                if not def_called_to and self.state.time_remaining < play_clock:
                    self.state.time_remaining = 0
                    drive_result = "kneel"
                    break
                continue

            # ── V2.4: Time-of-possession model ──
            # Play clock varies significantly by offensive style, creating
            # a real time-of-possession differential between grind and tempo teams.
            #
            # Style-based play clock (seconds per play):
            #   Ground Control / Ball Control / Rouge Hunt: 32-38s (huddle, heavy sets)
            #   Triple Threat / Balanced:                   25-30s (pro-style)
            #   Boot Raid / Ghost:                          22-26s (moderate tempo)
            #   Lateral Spread / Chain Gang:                18-22s (no-huddle, high tempo)
            #
            # Formula: base_time maps tempo (0.0-1.0) to seconds.
            #   tempo 0.0 → 38s (pure grind), tempo 1.0 → 18s (pure tempo)
            if V2_ENGINE_CONFIG.get("top_model_enabled", False):
                # V3.4: pace is configurable. Viperball plays closer to
                # Australian rules, Gaelic football and rugby than to
                # huddle football, so the clock between plays is short.
                _slow = V2_ENGINE_CONFIG.get("play_clock_slow", 38)
                _fast = V2_ENGINE_CONFIG.get("play_clock_fast", 18)
                base_time = int(_slow - tempo * (_slow - _fast))
                # Add natural variance: ±3 seconds per play
                base_time += random.randint(-3, 3)
                base_time = max(_fast - 3, min(_slow + 4, base_time))
                tempo_mult = 1.0  # variance built into base_time now
            else:
                # Legacy: flat 18s with small tempo multiplier
                base_time = 18
                tempo_mult = 1.30 - tempo * 0.55

            # ── V2.7: Lead management tempo modifier ──
            # Vault coaches slow down; Avalanche/Counterpunch coaches speed up.
            lm_tempo = self._lead_management_modifiers()
            if lm_tempo:
                t_mult = lm_tempo.get("tempo_mult", 1.0)
                if t_mult != 1.0:
                    # Higher tempo_mult = faster = less time per play (divide)
                    if V2_ENGINE_CONFIG.get("top_model_enabled", False):
                        base_time = int(base_time / max(0.70, min(1.30, t_mult)))
                        base_time = max(15, min(45, base_time))
                    else:
                        tempo_mult = tempo_mult / max(0.70, min(1.30, t_mult))

            # ── 3-minute warning clock management ──
            is_three_min = (self.state.quarter in (2, 4) and
                            self.state.time_remaining < 180)
            if is_three_min:
                score_diff = self._get_score_diff()
                if score_diff < 0:
                    # Trailing: hurry-up, cut clock to minimum
                    if V2_ENGINE_CONFIG.get("top_model_enabled", False):
                        base_time = max(12, int(base_time * 0.50))  # compress to ~50% of normal
                    else:
                        tempo_mult *= 0.33
                elif score_diff > 0:
                    # Leading: burn clock at full speed
                    # V2.3: clock_burn_multiplier from offense style amplifies clock burning
                    clock_burn = style.get("clock_burn_multiplier", 1.0)
                    if V2_ENGINE_CONFIG.get("top_model_enabled", False):
                        # V2.4: clock_burn_multiplier only meaningful in 4th quarter
                        # Old-school enforcer up by 10 → 42s play clocks, strangling the comeback
                        if self.state.quarter == 4:
                            base_time = int(base_time * 1.2 * clock_burn)
                            base_time = min(45, base_time)  # cap at 45s (play clock violation)
                        else:
                            base_time = int(base_time * 1.1)
                    else:
                        tempo_mult *= 1.2 * clock_burn

            # ── Blowout clock-chew: leading team milks the play clock ──
            # In a blowout the leading team has zero incentive to snap fast.
            # Run the play clock close to the limit on every play to bleed
            # the game out.  This stacks with 3-min-warning logic above.
            if self._is_blowout():
                blowout_score_diff = self._get_score_diff()
                if blowout_score_diff > 0:
                    if V2_ENGINE_CONFIG.get("top_model_enabled", False):
                        base_time = max(base_time, 36)  # floor at 36s
                        base_time = min(42, base_time)
                    else:
                        tempo_mult = max(tempo_mult, 1.6)

            # ── V2.8: Play clock enforcement ──
            # If computed base_time exceeds the play clock limit, the coach
            # must snap in time or face a delay-of-game penalty (5 yards,
            # replay the down).  Better clock managers almost always avoid it.
            pace = ((getattr(play, "offensive_call", None) or {}).get("sequence") or {}).get("pace")
            if pace and pace["choice"] == "quick":
                base_time = max(8, base_time - 4)
            play_clock_limit = V2_ENGINE_CONFIG.get("play_clock_limit", 40)
            final_time = max(8, int(base_time * tempo_mult))
            # Rulebook v2.2: after a Seagull report the Umpire holds the ball
            # for up to five seconds while the defense matches. The window is
            # ordinary dead ball time, so a running game clock keeps running
            # and an offense in a hurry pays for it.
            if (getattr(play, "motion", None) or {}).get("jersey_report"):
                final_time = max(final_time, random.randint(10, 13))
            if final_time > play_clock_limit and play.result != "penalty":
                off_mods = self.home_coaching_mods if drive_team == "home" else self.away_coaching_mods
                clock_mgmt = off_mods.get("clock_management", 0.5)
                # avoidance_chance: 0.55 at clock_mgmt=0.0, 0.95 at clock_mgmt=1.0
                avoidance_chance = 0.55 + 0.40 * clock_mgmt
                if random.random() > avoidance_chance:
                    # Delay of game.  The play that just ran stands; the
                    # violation is on the NEXT snap, so it is queued and
                    # enforced as a pre-snap foul if the same offense
                    # lines up again.  The clock still runs out.
                    if (self.state.possession == drive_team
                            and play.result not in (
                                "touchdown", "successful_kick", "safety",
                                "punt_return_td", "int_return_td",
                                "missed_dk_return_td", "turnover_on_downs",
                                "punt", "pindown", "missed_kick")):
                        self._pending_delay_of_game = {
                            "team": drive_team,
                            "quarter": self.state.quarter,
                            "play_number": self.state.play_number,
                        }
                    final_time = play_clock_limit
                else:
                    # Coach snapped just in time — clamp to the limit
                    final_time = play_clock_limit

            # ══════════════════════════════════════════════════════
            # GAME CLOCK vs PLAY CLOCK
            #
            # Play clock = 40-second shot clock between snaps.
            #   This is what `final_time` represents: how long the
            #   offense takes to get set and snap.  It varies by
            #   tempo (18-38s) and situation (hurry-up, clock burn).
            #
            # Game clock = the 10-minute quarter clock.
            #   RUNS during live play AND between plays (while the
            #   play clock ticks down) — UNLESS the game clock is
            #   stopped.
            #
            # Game clock STOPS after:
            #   - Scoring plays (TD, kick, safety, pindown, return TD)
            #   - Penalties (dead ball foul)
            #   - Out of bounds in the last 2 minutes of a half
            #   - Timeouts (handled separately)
            #   - 3-minute warning (handled separately)
            #
            # When the game clock is stopped, only the play itself
            # burns game-clock time (~4-7 seconds of live action).
            # The play clock still runs between snaps, but the game
            # clock doesn't resume until the next snap.
            #
            # When the game clock is running, the full play clock
            # duration (final_time) is burned from the game clock.
            # ══════════════════════════════════════════════════════
            scoring_results = (
                "touchdown", "successful_kick", "safety", "pindown",
                "punt_return_td", "int_return_td", "missed_dk_return_td",
            )
            # Out of bounds stops the clock only in the last 2 minutes of a
            # half (RULES.md, Running clock). Incomplete kick passes do not
            # stop it.
            game_clock_stopped = (
                play.result in scoring_results
                or play.penalty is not None
                or (getattr(play, "out_of_bounds", False)
                    and self.state.quarter in (2, 4)
                    and self.state.time_remaining <= 120)
            )

            # Live-action play time: 3-9 seconds depending on play type.
            # Short runs/dives = 3-5s.  Long gains, kick passes with
            # laterals, and plays that move the ball downfield = 6-9s.
            yds = abs(play.yards_gained) if play.yards_gained else 0
            lat_count = play.laterals if play.laterals else 0
            if play.play_type in ("punt", "drop_kick", "place_kick"):
                action_time = random.randint(5, 8)  # Kicking plays take longer
            elif yds >= 20 or lat_count >= 2:
                action_time = random.randint(6, 9)  # Big plays / lateral chains
            elif yds >= 10 or play.play_type == "kick_pass":
                action_time = random.randint(5, 8)  # Medium gains, kick passes
            else:
                action_time = random.randint(3, 6)  # Short runs, stuffs

            # Was the game clock already stopped coming into this play?
            # (from a previous score, penalty, incomplete, etc.)
            clock_was_stopped = getattr(self, '_game_clock_stopped', False)

            if clock_was_stopped or game_clock_stopped:
                # Game clock was stopped — only the live-action play
                # time elapses.  The play clock ran between snaps
                # but didn't drain the game clock.  The game clock
                # restarts at the snap, so only action time counts.
                time_elapsed = action_time
            else:
                # Game clock running continuously — the full
                # snap-to-snap interval (play clock + action)
                # drains the game clock.
                time_elapsed = final_time

            # Update game clock stopped state for NEXT play.
            # If this play stopped the clock, it stays stopped
            # through the transition until the next snap.
            self._game_clock_stopped = game_clock_stopped

            prev_time = self.state.time_remaining
            self.state.time_remaining = max(0, self.state.time_remaining - time_elapsed)
            if pace:
                pace["setup_seconds"] = final_time

            # ── 3-minute warning auto-stop ──
            # Clock freezes at 180s once per half (Q2 and Q4).
            # Drive continues but next play starts from exactly 180.
            if (self.state.quarter in (2, 4)
                    and not self.state.three_min_warning_triggered
                    and prev_time > 180 >= self.state.time_remaining):
                self.state.time_remaining = 180
                self.state.three_min_warning_triggered = True
            if pace:
                pace["clock_seconds"] = prev_time - self.state.time_remaining

            # Coaching AI considers calling a timeout after this play
            if self.call_timeout():
                # Timeout called — clock stops (no additional time drain)
                # Annotate the play description with timeout info
                if self.timeout_log:
                    to_entry = self.timeout_log[-1]
                    if to_entry["team"] == "official":
                        play.description += " | INJURY TIMEOUT (official)"
                    else:
                        _to_label = {
                            "strategic_clock_stop": "defensive",
                            "offensive_clock_stop": "offensive",
                            "star_fatigue_rest": "fatigue",
                            "personnel_regrouping": "regrouping",
                            "momentum_stop": "momentum",
                            "scheme_reset": "scheme reset",
                            "icing_the_kicker": "icing the kicker",
                            "fresh_legs": "fresh legs",
                        }.get(to_entry["category"], to_entry["category"])
                        play.description += (
                            f" | TIMEOUT {to_entry['team_name']}"
                            f" ({_to_label}, {to_entry['remaining']} remaining)"
                        )

            # ── Coach challenge system ──
            # After any play, the disadvantaged coach may challenge the
            # ruling (spot, catch, fumble, scoring — NOT penalties).
            # Inside the 3-minute warning, plays are auto-reviewed.
            # The coach doesn't know if the call is right — they evaluate
            # based on ref reputation, game situation, and their judgment.
            is_auto_review = (self.state.quarter in (2, 4)
                              and self.state.time_remaining <= 180)
            if is_auto_review:
                # The booth reviews every play here; a bad spot is fixed.
                if getattr(play, "_spot_undo", None) and self._undo_spot_error(play):
                    self.referee_crew.overturned_calls += 1
                    play.description += " | REPLAY REVIEW — spot corrected"
            else:
                challenge_result = self._coach_considers_challenge(play)
                if challenge_result:
                    is_success = not challenge_result.startswith("FAILED:")
                    team_key = challenge_result if is_success else challenge_result.split(":")[1]
                    team_name = (self.home_team.name if team_key == "home"
                                else self.away_team.name)
                    challenges_left = (self.state.home_challenges if team_key == "home"
                                      else self.state.away_challenges)
                    if is_success:
                        fixed = (", spot corrected"
                                 if getattr(play, "spot_error_corrected", False) else "")
                        play.description += (
                            f" | CHALLENGE {team_name} — OVERTURNED{fixed}"
                            f" ({challenges_left} remaining)"
                        )
                    else:
                        play.description += (
                            f" | CHALLENGE {team_name} — call stands"
                            f" ({challenges_left} remaining)"
                        )
            # Review is over; the bad spot, if any, now stands for good.
            play._spot_undo = None

            # Increment plays_since_last_touch for all non-involved players
            team_on_off = self.get_offensive_team()
            involved_names = set(play.players_involved) if play.players_involved else set()
            for p in team_on_off.players:
                if player_label(p) not in involved_names:
                    p.plays_since_last_touch += 1

            if play.result in ("snap_kick_recovery", "missed_snap_kick_retained"):
                drive_result = play.result
                continue

            # A blocked kick or a muffed punt is not on the drive-ending list
            # below, because the kicking team sometimes keeps the ball.  When
            # the other side takes it, or runs it back for a touchdown, the
            # drive is over like any other turnover or score.
            if play.result in ("blocked_kick", "blocked_punt", "muffed_punt"):
                pre_h, pre_a = getattr(self, "_pre_play_scores",
                                       (self.state.home_score, self.state.away_score))
                holder = self.state.possession
                holder_gain = (self.state.home_score - pre_h if holder == "home"
                               else self.state.away_score - pre_a)
                if holder != drive_team and holder_gain >= 6:
                    # Returned for a touchdown: the scorers kick off.
                    drive_result = play.result
                    self.kickoff("away" if holder == "home" else "home")
                    self._next_drive_origin = "other_restart"
                    break
                if holder != drive_team:
                    drive_result = play.result
                    self._next_drive_origin = "turnover"
                    break

            if play.result in ["touchdown", "turnover_on_downs", "fumble", "successful_kick", "missed_kick", "punt", "pindown", "punt_return_td", "int_return_td", "chaos_recovery", "safety", "lateral_intercepted", "kick_pass_intercepted", "missed_dk_returned", "missed_dk_return_td"]:
                drive_result = play.result

                # ── V2: Composure events ──
                off_team = drive_team
                def_team_side = "away" if drive_team == "home" else "home"
                if play.result == "touchdown":
                    self._adjust_composure(off_team, "touchdown_scored")
                    self._adjust_composure(def_team_side, "touchdown_allowed")
                elif play.result in ("fumble", "lateral_intercepted", "kick_pass_intercepted"):
                    self._adjust_composure(off_team, "turnover_committed")
                    self._adjust_composure(def_team_side, "turnover_forced")
                elif play.result == "turnover_on_downs":
                    self._adjust_composure(off_team, "failed_conversion")
                elif play.result in ("punt_return_td", "int_return_td", "missed_dk_return_td"):
                    self._adjust_composure(def_team_side, "touchdown_scored")
                    self._adjust_composure(off_team, "touchdown_allowed")
                elif play.result == "missed_dk_returned":
                    self._adjust_composure(off_team, "failed_conversion")
                elif play.result == "successful_kick":
                    self._adjust_composure(off_team, "successful_conversion_late")

                # Big play tracking (20+ yards)
                if play.yards_gained >= 20:
                    self._adjust_composure(off_team, "big_play_scored")
                    self._adjust_composure(def_team_side, "big_play_allowed")

                # ── V2: Hero ball tracking ──
                if play.players_involved:
                    primary_player = play.players_involved[0] if play.players_involved else ""
                    is_success = play.result in ("touchdown", "first_down", "gain", "successful_kick") and play.yards_gained > 0
                    # Extract player name from label (e.g. "ZB6 Jane Smith" -> "Jane Smith")
                    parts = primary_player.split(" ", 1)
                    pname = parts[1] if len(parts) > 1 else primary_player
                    self._update_hero_ball(off_team, pname, is_success)

                if play.result in ("fumble", "turnover_on_downs"):
                    new_pos = self.state.possession
                    new_mods = self.home_coaching_mods if new_pos == "home" else self.away_coaching_mods
                    if new_mods.get("hc_classification") == "motivator":
                        mom_plays = int(new_mods.get("classification_effects", {}).get("momentum_recovery_plays", 0))
                        # ── Phase 4: Spine modulates turnover recovery ──
                        # Recovering from a turnover is an adversity moment.
                        # High spine extends the recovery; high tilt
                        # actively shortens it (the team unravels).
                        recovering_team = self.home_team if new_pos == "home" else self.away_team
                        if recovering_team and recovering_team.chemistry.spine > 0:
                            from engine.chemistry import adversity_boost_with_spine
                            scaled, recovering_team.chemistry = adversity_boost_with_spine(
                                float(mom_plays), recovering_team.chemistry,
                            )
                            mom_plays = max(0, int(round(scaled)))
                        if new_pos == "home":
                            self._home_momentum_plays = mom_plays
                        else:
                            self._away_momentum_plays = mom_plays

                # ── Defensive Bonus Possession (pesäpallo / hockey power-play) ──
                # Interceptions grant the intercepting team a bonus
                # possession (back-to-back drives).  Any turnover
                # (fumble OR interception) while a bonus is pending or
                # active cancels/waives it — like a power-play goal
                # releasing the man from the penalty box.
                is_interception = play.result in ("lateral_intercepted", "kick_pass_intercepted", "int_return_td")
                is_fumble = play.result == "fumble"
                has_pending_bonus = (
                    (self._bonus_recipient and self._bonus_drives_remaining >= 0)
                    or bool(self.state.bonus_possession_team)
                )

                if (is_fumble or is_interception) and (has_pending_bonus or self._is_bonus_drive):
                    # Any turnover (fumble or INT) cancels a pending
                    # bonus *and* suppresses creating a new one.
                    # An INT during a bonus drive just ends the drive
                    # cleanly — no chain of bonus possessions.
                    self._bonus_recipient = ""
                    self._bonus_drives_remaining = -1
                    self.state.bonus_possession_team = ""
                elif is_interception:
                    # Fresh INT with no bonus context — grant bonus
                    # possession to the intercepting team (defense).
                    intercepting_team = "away" if drive_team == "home" else "home"
                    self.state.bonus_possession_team = intercepting_team

                if play.result == "touchdown":
                    scoring_team = self.state.possession
                    receiving = "away" if scoring_team == "home" else "home"
                    # Game clock is stopped after a score — no additional
                    # time deduction.  Clock restarts at the next snap.
                    self.kickoff(receiving)
                elif play.result == "successful_kick":
                    kicking_team = self.state.possession
                    receiving = "away" if kicking_team == "home" else "home"
                    self.kickoff(receiving)
                elif play.result == "punt_return_td":
                    scoring_team = self.state.possession
                    receiving = "away" if scoring_team == "home" else "home"
                    self.kickoff(receiving)
                elif play.result == "int_return_td":
                    scoring_team = self.state.possession
                    receiving = "away" if scoring_team == "home" else "home"
                    self.kickoff(receiving)
                elif play.result == "missed_dk_return_td":
                    scoring_team = self.state.possession
                    receiving = "away" if scoring_team == "home" else "home"
                    self.kickoff(receiving)
                elif play.result == "missed_dk_returned":
                    pass
                elif play.result == "turnover_on_downs":
                    # The play already flipped possession and field position.
                    # The new offense starts a fresh series: 1st and 20.
                    # Without this the counter carried over as 7th down with
                    # the old offense's yards to go, so one failed play handed
                    # the ball straight back.
                    self.state.down = 1
                    self.state.yards_to_go = 20
                    self.state.kick_mode = False
                elif play.result == "safety":
                    scored_team = "away" if drive_team == "home" else "home"
                    self.state.possession = drive_team
                    self.state.field_position = V2_ENGINE_CONFIG.get("starting_yard_line", 20)
                    self.state.down = 1
                    self.state.yards_to_go = 20
                if play.result in LIVE_TURNOVER_RESULTS and self.state.possession != drive_team:
                    self._next_drive_origin = "turnover"
                elif play.result in ("turnover_on_downs", "punt", "pindown", "missed_kick", "missed_dk_returned", "safety") and self._next_drive_origin is None:
                    self._next_drive_origin = "other_restart"
                elif self._next_drive_origin is None and self.state.possession != drive_team:
                    self._next_drive_origin = "other_restart"
                break

        # ── V2.5: Clock-management final play ──
        # When a drive ends because time expired (drive_result == "stall"),
        # the coaching AI forces a final play instead of wasting the drive:
        #   - FG range (field_position >= 55): attempt a place kick
        #   - Snap kick range (fp >= 40): attempt a snap kick
        #   - Otherwise: punt for field position / pindown
        # This prevents the ~10% "end of quarter" dead drives.
        # Only at the end of a half (Q2, Q4). At the end of Q1 and Q3 the
        # possession, down and distance carry into the next quarter; forcing
        # a last second punt or kick there ended drives that should continue.
        if drive_result == "stall" and drive_plays > 0 and self.state.quarter in (2, 4):
            fp = self.state.field_position
            # Give the team one last play with 1 second on the clock
            self.state.time_remaining = 1
            self.drive_play_count += 1
            # This last play skips simulate_play, so record who snapped it
            # here; a blocked kick changes possession before the Play exists
            # and the box score charges attempts to the side at the snap.
            final_snap_side = self.state.possession
            analytics_before = self._analytics_state()
            self._snap_possession = final_snap_side

            final_fg_dist = (100 - fp) + 10
            team_final = self.get_offensive_team()
            kc_final = self._kicker_candidates(team_final)
            k_final = max(kc_final, key=lambda p: p.kicking) if kc_final else None
            k_skill = self._kick_skill(k_final.kicking) if k_final else 60
            dk_range = 30 + (k_skill - 60) * 0.75 + 5 + self._kick_range_shift()

            # V3.1: Deficit awareness for final play — don't kick if the
            # points can't close the gap.  Prefer drop kick (5 pts) over
            # place kick (3 pts) when the deficit demands it.
            stall_score_diff = self._get_score_diff()
            stall_deficit = abs(stall_score_diff) if stall_score_diff < 0 else 0
            pk_viable = stall_deficit <= 3  # Place kick (3 pts) can tie
            dk_viable = stall_deficit <= 5  # Drop kick (5 pts) can tie
            dk_in_range = final_fg_dist <= min(58, dk_range)

            # Pick whichever viable kick is worth more on average. The old
            # order always tried the field goal first, so a last play inside
            # 50 yards was a 3 point attempt even when a 5 point snap kick
            # was as likely to go in.
            dk_ok = dk_viable and dk_in_range and final_fg_dist <= 55
            pk_ok = pk_viable and self._place_kick_success(final_fg_dist, k_skill) >= 0.45
            dk_ev = self._drop_kick_success(final_fg_dist, k_skill) * 5.0 if dk_ok else 0.0
            pk_ev = self._place_kick_success(final_fg_dist, k_skill) * 3.0 if pk_ok else 0.0
            if dk_ok and dk_ev >= pk_ev:
                final_play = self.simulate_drop_kick(PlayFamily.SNAP_KICK)
            elif pk_ok:
                final_play = self.simulate_place_kick(PlayFamily.FIELD_GOAL)
            elif stall_deficit == 0 and fp >= 35 and self._punt_philosophy() > -0.95:
                # Out of kick range but within reach of the end zone: a last
                # punt for a pindown, the way a CFL team plays for a single.
                # Field position no longer matters once the half ends.
                self._quick_kick_reason = "pindown_try"
                final_play = self.simulate_punt(PlayFamily.PUNT)
            else:
                # No kick can help and a punt can't reach the end zone: the
                # half just ends.
                final_play = None

            if final_play is not None:
                final_play.snap_possession = final_snap_side
                final_play.analytics_before = analytics_before
                final_play.analytics_resolution = self._analytics_state()
                final_play.analytics_terminal_kick = True
                self._finish_st_event(final_play)
                final_play.home_score_after = self.state.home_score
                final_play.away_score_after = self.state.away_score
                self.play_log.append(final_play)
                drive_plays += 1
                if final_play.yards_gained > 0:
                    drive_yards += final_play.yards_gained
                self.state.time_remaining = 0

                if final_play.result in ("successful_kick", "touchdown", "punt",
                                          "pindown", "punt_return_td", "fumble",
                                          "missed_kick", "missed_dk_returned",
                                          "missed_dk_return_td"):
                    drive_result = final_play.result

                    if final_play.result in ("touchdown", "successful_kick", "punt_return_td", "missed_dk_return_td"):
                        scoring_team = self.state.possession
                        receiving = "away" if scoring_team == "home" else "home"
                        self.kickoff(receiving)
                    elif final_play.result in ("punt", "pindown", "missed_kick", "missed_dk_returned"):
                        # Possession changes — opponent gets the ball
                        self.state.possession = "away" if drive_team == "home" else "home"
                        if final_play.result == "pindown":
                            # Per RULES.md, the receiving side restarts at 25.
                            self.state.field_position = 25
                        else:
                            self.state.field_position = max(1, 100 - fp)
                        self.state.down = 1
                        self.state.yards_to_go = 20
                        self._next_drive_origin = "other_restart"

            else:
                self.state.time_remaining = 0
        # Track compelled efficiency: did a delta-penalized drive end in a score?
        is_score = drive_result in ("touchdown", "successful_kick", "punt_return_td", "int_return_td", "missed_dk_return_td")
        if drive_delta and is_score:
            if drive_team == "home":
                self.state.home_delta_scores += 1
            else:
                self.state.away_delta_scores += 1

        # Collect timeouts called during this drive
        drive_timeouts = self.timeout_log[drive_timeout_log_start:]

        prev_drive = self.drive_log[-1] if self.drive_log else None
        if (getattr(self, "_drive_continues", False) and prev_drive
                and prev_drive["team"] == drive_team
                and prev_drive["result"] == "stall"
                and prev_drive["play_log_end"] == drive_play_log_start):
            # One possession across a quarter break is one drive.
            prev_drive.update({
                "play_log_end": len(self.play_log),
                "plays": prev_drive["plays"] + drive_plays,
                "yards": prev_drive["yards"] + drive_yards,
                "result": drive_result,
                "scoring_channel": (
                    self.play_log[-1].play_type if self.play_log and
                    drive_result == "successful_kick" and
                    self.play_log[-1].result == "successful_kick" else None
                ),
                "delta_drive": prev_drive["delta_drive"] or drive_delta,
                "timeouts": prev_drive["timeouts"] + drive_timeouts,
                "home_score_after": self.state.home_score,
                "away_score_after": self.state.away_score,
            })
        else:
          self.drive_log.append({
            "team": drive_team,
            "play_log_start": drive_play_log_start,
            "play_log_end": len(self.play_log),
            "quarter": drive_quarter,
            "start_yard_line": drive_start,
            "possession_origin": self._drive_origin,
            "plays": drive_plays,
            "yards": drive_yards,
            "result": drive_result,
            "scoring_channel": (
                self.play_log[-1].play_type if self.play_log and
                drive_result == "successful_kick" and
                self.play_log[-1].result == "successful_kick" else None
            ),
            "delta_drive": drive_delta,
            "delta_cost": drive_delta_cost,
            "bonus_drive": is_bonus_drive,
            "timeouts": drive_timeouts,
            # Running scoreboard so consumers (Rocky Mountain News score
            # worm chart, win-probability plots) don't have to recompute
            # the score from drive results.
            "home_score_after": self.state.home_score,
            "away_score_after": self.state.away_score,
        })

        # Track consecutive opponent scoring drives for momentum timeout logic
        opponent = "away" if drive_team == "home" else "home"
        if is_score:
            self._consecutive_opponent_scores[opponent] += 1
            # Reset own team's streak (they just got scored on)
        else:
            self._consecutive_opponent_scores[opponent] = 0

    FIELD_POSITION_VALUE = [
        (10, 0.3), (20, 0.6), (35, 1.0), (50, 1.5),
        (65, 2.2), (80, 3.0), (90, 4.5), (100, 6.5),
    ]

    CONVERSION_RATES = {
        4: {3: 0.88, 6: 0.76, 10: 0.62, 15: 0.48, 20: 0.38},
        5: {3: 0.84, 6: 0.72, 10: 0.58, 15: 0.44, 20: 0.34},
        6: {3: 0.80, 6: 0.68, 10: 0.52, 15: 0.40, 20: 0.30},
    }

    def _fp_value(self, fp: int) -> float:
        for threshold, val in self.FIELD_POSITION_VALUE:
            if fp <= threshold:
                return val
        return 6.5

    def _conversion_rate(self, down: int, ytg: int) -> float:
        rates = self.CONVERSION_RATES.get(down, self.CONVERSION_RATES[6])
        if ytg <= 3:
            rate = rates[3]
        elif ytg <= 6:
            rate = rates[6]
        elif ytg <= 10:
            rate = rates[10]
        elif ytg <= 15:
            rate = rates[15]
        else:
            rate = rates[20]

        off_mods = self._coaching_mods()
        if off_mods.get("hc_classification") == "gameday_manager":
            cls_fx = off_mods.get("classification_effects", {})
            rate += cls_fx.get("fourth_down_accuracy", 0.0)
            rate = min(0.95, rate)

        return rate

    # ── WEA-02: weather helpers ──
    def _apply_weather_period(self, quarter: int) -> None:
        """Load the conditions for a period (overtime keeps the fourth's)."""
        q = min(4, max(1, quarter))
        if q == self._weather_quarter:
            return
        self._weather_quarter = q
        self.weather_info = self.game_weather.effects(q)
        self.weather = self.weather_info["key"]

    def _weather_story(self) -> str:
        """The venue, then how conditions moved through the game: each period
        whose conditions read differently from the one before."""
        gw = self.game_weather
        v = gw.venue
        if gw.indoor:
            venue = "Dome" if v.roof == "dome" else "Roof closed"
        else:
            venue = ("Grass" if v.surface == "grass" else "Turf") + (
                ", roof open" if v.retractable else "")
        if v.altitude_ft >= 3000:
            venue += f", {v.altitude_ft:,} ft"
        parts = [venue]
        if not gw.indoor:
            def sig(q):
                bits = gw.describe(q).split(", ")
                return tuple(b for b in bits if not b.endswith("°F"))
            last, last_temp = sig(1), gw.reading(1).temp_f
            for q in (2, 3, 4):
                cur, temp = sig(q), gw.reading(q).temp_f
                # A drift of a few degrees isn't news; a front coming in is.
                if cur != last or abs(temp - last_temp) >= 6:
                    parts.append(f"Q{q}: {gw.describe(q)}")
                    last, last_temp = cur, temp
        return " · ".join(parts)

    def _attack_sign(self, side: Optional[str] = None) -> int:
        """+1 if this side heads for the north end this period. The home team
        heads north in the first and third quarters (and odd overtimes); the
        teams switch ends every quarter."""
        side = side or self.state.possession
        q = self.state.quarter
        home_north = (q % 2 == 1)
        north = home_north if side == "home" else not home_north
        return 1 if north else -1

    def _tailwind(self, side: Optional[str] = None) -> float:
        """Wind behind this side's kicks, in mph (negative: into the wind)."""
        return self.weather_info.get("wind_along", 0.0) * self._attack_sign(side)

    def _trait_effect(self, side: str, key: str, default: float = 1.0) -> float:
        mods = getattr(self, "home_coaching_mods" if side == "home" else "away_coaching_mods", None)
        return (mods or {}).get("hidden_trait_effects", {}).get(key, default)

    def _weather_scale(self, side: Optional[str] = None) -> float:
        """A weatherproof head coach's team loses less to the conditions."""
        return self._trait_effect(side or self.state.possession, "weather_penalty_multiplier")

    def _ball_handling(self, key: str = "fumble_mult", side: Optional[str] = None) -> float:
        """Multiplier on fumbles, lateral drops or muffs from wet and cold."""
        extra = self.weather_info.get(key, 1.0) - 1.0
        return 1.0 + extra * self._weather_scale(side)

    def _kick_range_shift(self, side: Optional[str] = None) -> float:
        """Yards added to a kicker's range by the wind at her back (or taken by
        a headwind), the cold, a wet ball and thin air. Coaches know the
        conditions, so kick decisions read this too."""
        side = side or self.state.possession
        wind = 0.30 * self._tailwind(side)
        if wind < 0:
            wind *= self._trait_effect(side, "weather_kick_penalty_multiplier")
        base = self.weather_info.get("kick_range_base", 0.0)
        if base < 0:
            base *= self._weather_scale(side)
        return wind + base

    def _kick_weather_accuracy(self, side: Optional[str] = None) -> float:
        side = side or self.state.possession
        mod = self.weather_info.get("kick_accuracy_modifier", 0.0)
        return (mod * self._weather_scale(side)
                * self._trait_effect(side, "weather_kick_penalty_multiplier"))

    def _kick_pass_weather(self, subfamily) -> float:
        """Change in kick pass completion from rain and wind; deeper kicks
        feel it more."""
        depth = {"quick_kick": 0.5, "territory": 1.0, "bomb": 1.6,
                 "kick_lateral": 0.8}.get(getattr(subfamily, "value", ""), 1.0)
        tail = self._tailwind()
        hurt = (self.weather_info.get("kick_pass_wet", 0.0)
                + 0.004 * max(0.0, self.weather_info.get("wind_cross", 0.0) - 5)
                + 0.003 * max(0.0, -tail - 5))
        help_ = 0.002 * max(0.0, tail - 5)
        return (help_ - hurt * self._weather_scale()) * depth

    def _kick_angle(self, distance) -> float:
        """Kicks from a hash see a narrower target (field_width.py)."""
        x = FW.snap_spot(getattr(getattr(self, "state", None), "ball_x", FW.MIDDLE))
        return FW.kick_angle_factor(x, distance)

    def _place_kick_success(self, distance: int, kicker_skill: int = 75) -> float:
        """Field goal accuracy, including the angle from the snap spot."""
        return self._place_kick_success_base(distance, kicker_skill) * self._kick_angle(distance)

    # Field goal accuracy for a typical starting kicker, close to recent
    # college rates by distance: 30s near 88%, 40s near 72%, 50s near 55%.
    PLACE_KICK_CURVE = ((20, 0.97), (30, 0.92), (40, 0.82), (50, 0.63),
                        (60, 0.36), (70, 0.13), (80, 0.03))

    def _place_kick_college(self, distance: int, kicker_skill: int = 75) -> float:
        """Field goal accuracy through college football posts, before the
        angle from the snap spot.

        Follows college rates by distance (PLACE_KICK_CURVE). A better
        kicker plays the kick as if it were shorter: 0.4 yards per point of
        skill, so a 95 kicker hits a 46 yarder like a typical starter
        (kick_reference_skill 80) hits a 40. Nothing past
        place_kick_max_distance.
        """
        shift = self._kick_range_shift()
        max_dist = V2_ENGINE_CONFIG.get("place_kick_max_distance", 54) + shift
        if distance > max_dist:
            return 0.0
        d = distance - shift - (kicker_skill - self._kick_reference()) * 0.4
        curve = self.PLACE_KICK_CURVE
        if d <= curve[0][0]:
            return curve[0][1]
        for (d0, p0), (d1, p1) in zip(curve, curve[1:]):
            if d <= d1:
                return p0 + (p1 - p0) * (d - d0) / (d1 - d0)
        return max(0.02, curve[-1][1] - (d - curve[-1][0]) * 0.01)

    def _place_kick_success_base(self, distance: int, kicker_skill: int = 75) -> float:
        """Field goal accuracy through Viperball's Gaelic posts: the college
        rate (_place_kick_college) lifted by the wider uprights and the lower
        crossbar (field_width.goal_post_factor)."""
        p = self._place_kick_college(distance, kicker_skill)
        if p <= 0.0 or not V2_ENGINE_CONFIG.get("gaelic_posts", True):
            return p
        return FW.goal_post_factor(p, distance, "place")

    def _drop_kick_success(self, distance, kicker_skill=75):
        """Snap kick success against the defense on the field. A kick rush
        defense (Keeper Hunt above all) hurries the kicker; coaches read
        this too, so taking the five is less automatic against it (DEF-12)."""
        p = self._drop_kick_success_base(distance, kicker_skill) * self._kick_angle(distance)
        if not hasattr(self, "state"):
            return p
        f = self._snap_kick_miss_factors(distance, expected=True)
        return p * (1.0 - f["weather"]) * (1.0 - f["pressure"])

    def _snap_kick_miss_factors(self, distance, expected=False):
        """Chance that weather, or the defense's pressure, alone makes this
        snap kick miss. The kicker's own strike is the third factor
        (_drop_kick_success_base). Each is rolled on its own, so a kick can
        miss for one reason or several.

        `expected` is the coach's estimate before the snap: the defense's
        tendency to rush. Without it, the actual call on this snap counts.
        """
        side = self.state.possession
        reach = min(1.5, max(0.6, distance / 40.0))  # longer kicks feel it more
        weather = (self.weather_info.get("kick_pass_wet", 0.0) * 0.6
                   + 0.005 * max(0.0, self.weather_info.get("wind_cross", 0.0) - 5)
                   + 0.004 * max(0.0, -self._tailwind(side) - 5)
                   - 0.002 * max(0.0, self._tailwind(side) - 5))
        weather = max(0.0, weather * reach * self._weather_scale(side)
                      * self._trait_effect(side, "weather_kick_penalty_multiplier"))
        rush = self._def_sig("kick_rush")
        # The rush bites hardest on 6th down, when a miss is a turnover.
        per = 0.10 if getattr(self.state, "down", 6) >= 6 else 0.04
        pressure = V2_ENGINE_CONFIG.get("snap_kick_base_pressure", 0.03) + per * max(0.0, rush - 1.0)
        if not expected:
            call = self._active_dc_call()
            if call.get("blitz"):
                pressure += 0.03
            if call.get("package_id") in ("pk_kicker_diamond", "pk_late_down_surge"):
                pressure += 0.04 * call.get("package_strength", 0.0)
            pressure += 0.01 * max(0, call.get("intended_rushers", 2) - 2)
            def_sk = "away" if side == "home" else "home"
            pers = (getattr(self, "_def_personnel", None) or {}).get(def_sk, _DP.BASE)
            pressure += _DP.snap_kick_pressure(pers)
            if call.get("package_id") == _DP.PACK_LINE:
                # The pack stays home and lets the kicker kick.
                pressure = V2_ENGINE_CONFIG.get("snap_kick_base_pressure", 0.03) * 0.5
        return {"weather": min(0.35, weather), "pressure": max(0.0, min(0.30, pressure))}

    def _drop_kick_success_base(self, distance: int, kicker_skill: int) -> float:
        """Snap kick accuracy off the boot, before weather and the rush.

        A snap kick is the three pointer of Viperball: about one in three
        attempts goes in. Inside 15 yards a typical starting kicker
        (kick_reference_skill) makes about 42% through Viperball's posts.
        Each 5 yards farther costs about 3.5 points of accuracy at first,
        rising to about 7 at long range (snap_kick_point_blank,
        snap_kick_drop_near and snap_kick_drop_far set the curve through
        college posts; field_width.goal_post_factor adds the Gaelic posts):

            15 yd 42%   25 yd 35%   35 yd 25%   45 yd 13%   55 yd 3%

        A better kicker plays the kick as if it were shorter (0.6 yards per
        point of skill) and is surer close in (0.6 points per point of
        skill): a 95 kicker makes about 44% from 35 yards and 35% from 45.
        """
        top = (V2_ENGINE_CONFIG.get("snap_kick_point_blank", 0.36)
               + (kicker_skill - self._kick_reference()) * 0.006)
        near = V2_ENGINE_CONFIG.get("snap_kick_drop_near", 0.006)
        far = V2_ENGINE_CONFIG.get("snap_kick_drop_far", 0.0128)
        d = distance - self._kick_range_shift() - (kicker_skill - self._kick_reference()) * 0.6
        x = max(0.0, d - 15)
        ramp = 40.0  # yards from the near rate to the far rate
        if x <= ramp:
            drop = near * x + (far - near) * x * x / (2 * ramp)
        else:
            drop = near * ramp + (far - near) * ramp / 2 + far * (x - ramp)
        p = max(0.02, min(0.80, top - drop))
        if V2_ENGINE_CONFIG.get("gaelic_posts", True):
            p = FW.goal_post_factor(p, distance, "snap")
        return p

    @staticmethod
    def _kick_reference() -> float:
        """Kick skill of a typical starting kicker. The league's best
        kicker per team averages about 81 on the kick range scale."""
        return V2_ENGINE_CONFIG.get("kick_reference_skill", 80)

    @staticmethod
    def _kick_skill(raw) -> float:
        """Kicker rating as the kick range formulas expect it (see
        V2_ENGINE_CONFIG["kick_skill_rescale"])."""
        if not V2_ENGINE_CONFIG.get("kick_skill_rescale", True):
            return raw
        return max(40.0, min(100.0, 60.0 + (raw - 15.0) * 0.5))

    POSSESSION_VALUE = 3.0

    GO_FOR_IT_MATRIX = {
        # Down 4 values don't matter (always go for it on 4th).
        # Down 5: almost always go for it — 6th down is the safety net.
        #   Running a play gains ~4 yards on average, improving a 6th-down
        #   kick by ~6%.  Turnover risk is tiny.  There's no reason to kick
        #   on 5th when you can convert or improve field position and still
        #   kick on 6th.  (Same logic as NFL "don't kick FGs on 3rd down".)
        #   Only kick on 5th with very long ytg AND clock pressure.
        # Down 6 = last chance.
        # Values = max ytg to go for it; above this → kick if available.
        # On 5th down, elite kickers INCREASE the threshold (more go-for-it)
        # because their 6th-down safety net is more reliable.
        15:  {4: 20, 5: 12, 6: 2},
        30:  {4: 20, 5: 14, 6: 2},
        45:  {4: 20, 5: 16, 6: 3},
        50:  {4: 20, 5: 18, 6: 3},
        60:  {4: 20, 5: 16, 6: 3},
        75:  {4: 20, 5: 14, 6: 2},
        100: {4: 20, 5: 12, 6: 2},
    }

    def _go_for_it_threshold(self, fp: int, down: int) -> int:
        for threshold in sorted(self.GO_FOR_IT_MATRIX.keys()):
            if fp <= threshold:
                return self.GO_FOR_IT_MATRIX[threshold].get(down, 20)
        return 20

    def _expected_points_from_position(self, fp: int) -> float:
        from engine.epa import calculate_ep
        return calculate_ep(fp, 1)

    def _package_snap_kick_shift(self, kicker, score_diff):
        if self.state.down not in (4, 5) or not V2_ENGINE_CONFIG.get("offensive_packages_enabled", True):
            return 0.0
        from .clinic_playbook import snap_kick_threshold_shift
        from .delta_playbook import OFFENSE, finish_shift

        tactics = self._current_oc_tactics()
        launch_installed = any(p.get("package_id") == "clinic_launch_option"
                               for p in tactics.get("packages", ()))
        selected = getattr(self, "_active_offensive_plan", None) or {}
        delta_selected = selected.get("package_id") in OFFENSE
        if not launch_installed and not delta_selected:
            return 0.0
        context = self._package_context(score_diff)
        shift = 0.0
        if launch_installed:
            context["clinic_defense_school"] = self._current_defense_name()
            shift = snap_kick_threshold_shift(tactics, context, kicker.archetype)
        if delta_selected:
            shift += finish_shift(selected["package_id"], selected.get("familiarity", 0),
                                  tactics.get("authority", 1), context, kicker.archetype)
        return max(-2.0, min(2.0, shift))

    def select_kick_decision(self) -> PlayType:
        """Coaching decision chart — drive-first philosophy.

        V3 redesign: 4th down is for DRIVING, not kicking.  The offense
        should maximise the drive — burn clock, gain field position, and
        chase 9-point touchdowns.  Kicking on 4th is only justified when:
          (a) it's a gimme (close range, elite kicker, very high %),
          (b) it's late game / before the half and points are urgent,
          (c) the kicker has a green-light trait (snapkick_specialist,
              fg_aggressive), OR
          (d) the offense is truly stalling (high ytg, no momentum).

        5th down is the "setup shot" — the basketball corner-3 equivalent.
        This is where kick decisions naturally belong after using 4th down
        to improve field position.

        6th down remains last-chance: kick > punt > go for it.
        """
        fp = self.state.field_position
        down = self.state.down
        ytg = self.state.yards_to_go

        fg_distance = (100 - fp) + 10  # Match simulate_drop_kick / simulate_place_kick

        team = self.get_offensive_team()
        kicker = max(self._kicker_candidates(team), key=lambda p: p.kicking)
        kicker_skill = self._kick_skill(kicker.kicking)

        # Place kicks beyond 54 yards are near-impossible; never attempt beyond 65
        pk_success = self._place_kick_success(fg_distance, kicker_skill)
        dk_success = self._drop_kick_success(fg_distance, kicker_skill)
        # The snap kick bars below were set when a snap kick went in about
        # 85% of the time; scale them to the current accuracy model.
        scale = V2_ENGINE_CONFIG.get("snap_kick_bar_scale", 0.40)

        def bar(x):
            return x * scale

        # ── Red zone (fp >= 90): always chase the TD ──
        # OFF-PHIL-01: how eager this offense is to take points rather than
        # chase the touchdown (kick_mode_aggression, 0.5 is the shared
        # default) and how willing it is to go for it on late downs
        # (go_for_it, 0.5 default). td_lean is positive for touchdown
        # first offenses and negative for kick first ones.
        td_lean = 0.5 - self._style_knob("kick_mode_aggression", 0.5)
        go_lean = self._style_knob("go_for_it", 0.5) - 0.5
        if fp >= 90:
            # On 6th down take the near-certain 5 points unless the goal
            # line is within 3 yards (farther for a touchdown first
            # offense). A failed 6th down try scores nothing.
            goal_line_go = 3 + max(0.0, td_lean) * 8 + max(0.0, go_lean) * 4
            if down == 6 and (100 - fp) > goal_line_go:
                if dk_success >= bar(0.40):
                    return PlayType.DROP_KICK
                if pk_success >= 0.50:
                    return PlayType.PLACE_KICK
            return None

        # ── Determine kick comfort zone (used by all remaining down logic) ──
        snap_kick_agg = self._current_style().get("snap_kick_aggression", 1.0)
        dk_comfort = 30.0 + (kicker_skill - 60) * 0.75 + self._kick_range_shift()
        dk_comfort *= snap_kick_agg

        # ── Situational awareness ──
        score_diff = self._get_score_diff()
        quarter = self.state.quarter
        time_left = self.state.time_remaining

        clinic_kick_shift = self._package_snap_kick_shift(kicker, score_diff)

        # "Clock pressure" — situations where taking points now is smart:
        #   - End of 2nd quarter (before the half), limited time left
        #   - Late in Q4 when trailing by a small margin
        #   - Late in Q4 when leading and you want to extend
        clock_pressure = False
        if quarter == 2 and time_left <= 180:
            clock_pressure = True  # Before the half, get points
        elif quarter == 4 and time_left <= 180:
            clock_pressure = True  # Late game, points are critical
        elif quarter >= 3 and score_diff > 9:
            clock_pressure = True  # Comfortable lead, take safe points

        # "Green light" — kicker/coach traits that authorize early kicks
        off_mods = self._coaching_mods()
        trait_fx = off_mods.get("hidden_trait_effects", {})
        # dk_ev_multiplier > 1.0 means snapkick_specialist trait is active;
        # take_points_bias < 1.0 means fg_aggressive trait (coach prefers going
        # for it, but paradoxically is also willing to pull the trigger on kicks
        # when the opportunity is right — they have the green light).
        has_green_light = (
            trait_fx.get("dk_ev_multiplier", 1.0) > 1.0
            or trait_fx.get("take_points_bias", 1.0) < 0.85
        )

        # ── V3.1: Late-game deficit awareness ──
        # When trailing in Q4 with the clock winding down, don't kick if
        # the points won't close the gap.  A coaching AI should never kick
        # a field goal when down by 4.5 — that's giving up.  Drop kick
        # (5 pts) or place kick (3 pts) must at least tie the game.
        # Outside Q4 or with plenty of time, kicking for partial points
        # is fine because there are more possessions coming.
        #
        # ── V3.2: Garbage-time inversion ──
        # When the deficit is already insurmountable (≥20 pts in Q3/Q4),
        # futility is OFF.  No kick can win, but any kick beats a shutout.
        # This is the trailing-team mirror of the blowout clock-chew rule.
        garbage_trailing = self._is_garbage_time_trailing()
        dk_futile = False
        pk_futile = False
        if (quarter == 4 and time_left <= 180 and score_diff < 0
                and not garbage_trailing):
            deficit = abs(score_diff)
            if deficit > 5:
                dk_futile = True  # Even a snap kick can't tie — need TD
            if deficit > 3:
                pk_futile = True  # Field goal can't tie — need snap kick or TD

        # ── Downs 1-3: keep driving, except late in a half ──
        # A snap kick is a shot at goal from open play (as in Australian
        # rules or Gaelic football) and is legal on any down. Early in a
        # series a coach only takes it when the clock makes points urgent:
        # the last two minutes of the first half, or the last two minutes
        # of the game when 5 points would tie it or take the lead.
        if down <= 3:
            late = quarter in (2, 4) and time_left <= 120
            useful = quarter == 2 or (-5 <= score_diff <= 0)
            if (late and useful and not dk_futile
                    and fg_distance <= dk_comfort and dk_success >= bar(0.75)):
                return PlayType.DROP_KICK
            return None

        # ── Down 4: ALWAYS KEEP DRIVING ──
        # 4th down is for advancing.  You still have 5th and 6th down.
        # There is virtually no reason to kick on 4th down — use this
        # down to improve field position for a 6th-down kick, or keep
        # chasing the 9-point touchdown.
        #
        # The only exception is absolute desperation clock (end of half
        # with under 45 seconds) where there literally isn't time to
        # run more plays.  Even then, only kick on a bonus possession
        # where the drive is "free" anyway.
        if down == 4:
            desperation_clock = (
                (quarter in (2, 4) and time_left <= 45)
            )
            is_bonus = getattr(self, '_is_bonus_drive', False)
            if desperation_clock and is_bonus and not dk_futile and dk_success >= bar(0.55):
                return PlayType.DROP_KICK

            # V3.2 — Garbage-time trailing: start cashing in on 4th down.
            # Don't burn two more downs against a defense that's been
            # shutting you down all game.  Take the snap kick if it's
            # a reasonable look; chip-shot FGs only if the range is
            # automatic.  Mirrors the "put subs in during a blowout"
            # concept — garbage-time scoring is real in every sport.
            if garbage_trailing:
                if fg_distance <= dk_comfort and dk_success >= bar(0.50):
                    return PlayType.DROP_KICK
                if fg_distance <= 35 and pk_success >= 0.75:
                    return PlayType.PLACE_KICK

            # Stalled drive in range: a snap kick is legal on any down and a
            # miss on downs 1-5 keeps the ball, so a 4th down attempt still
            # leaves 5th and 6th. Only when the first down is far away;
            # green-light kickers/coaches pull the trigger a little sooner.
            stall_ytg = V2_ENGINE_CONFIG.get("kick_4th_down_min_ytg", 10)
            # Kick first offenses kick sooner; a touchdown first one keeps
            # driving on 4th down, with 5th and 6th still to come.
            stall_ytg = stall_ytg + td_lean * (25 if td_lean > 0 else 12)
            if has_green_light:
                stall_ytg = max(1, stall_ytg - 3)
            stall_ytg = max(1, stall_ytg - clinic_kick_shift)
            if (not dk_futile and ytg >= stall_ytg
                    and fg_distance <= dk_comfort and dk_success >= bar(0.70) + self._miss_turnover_margin()):
                return PlayType.DROP_KICK

            # Badly stalled and out of snap kick range: take the field goal.
            if (not pk_futile and dk_success < bar(0.55)
                    and ytg >= V2_ENGINE_CONFIG.get("kick_4th_down_fg_min_ytg", 14) + td_lean * (25 if td_lean > 0 else 12)
                    and pk_success >= V2_ENGINE_CONFIG.get("kick_fg_min_success", 0.70)):
                return PlayType.PLACE_KICK

            return None

        # ── Determine best available kick ──

        best_kick = None
        best_kick_ev = 0.0
        # Drop kick: only within the coaching comfort zone
        # (6th down choice: any snap kick with a real chance, 40% or better.)
        if not dk_futile and dk_success >= bar(0.40):
            best_kick = PlayType.DROP_KICK
            best_kick_ev = dk_success * 5.0
        # Place kick (FG): available at any viable distance
        if not pk_futile and pk_success >= 0.20:
            fg_ev = pk_success * 3.0
            if fg_ev > best_kick_ev:
                best_kick = PlayType.PLACE_KICK
                best_kick_ev = fg_ev

        # ── Down 5: SAVE IT FOR 6TH DOWN ──
        # 5th down should be used to advance.  6th down is the kicking
        # down — gaining even a few yards on 5th improves the 6th-down
        # kick significantly.  Only kick on 5th when:
        #   (a) Clock pressure (end of half / late Q4) AND long yardage
        #       that you're unlikely to convert, OR
        #   (b) Bonus possession — the drive is "free" and you want to
        #       cash in points quickly.
        if down == 5:
            territory_bias = self._st_preferences(team).get("field_position_bias", 0.0)
            is_bonus = getattr(self, '_is_bonus_drive', False)

            # The rare punt before 6th down: a quick kick (punting.py).
            wind_turns = quarter in (1, 3)
            quick = PUNT.quick_kick_spot(down, fp, ytg, quarter, time_left, score_diff,
                                         self._tailwind(), wind_turns, self._punt_philosophy())
            if quick:
                self._quick_kick_reason = quick
                return PlayType.PUNT

            # Bonus possessions: more liberal — cash in points.
            # Still prefer going for it on short yardage.
            if is_bonus and ytg >= 8 and best_kick and not dk_futile:
                return best_kick

            # Clock pressure: end of half or late Q4 with long yardage.
            # This is the only non-bonus situation where a 5th-down kick
            # is justified.  Must be a truly long ytg (unlikely to convert).
            if clock_pressure and ytg >= 12 and best_kick:
                if not dk_futile and dk_success >= bar(0.35):
                    return PlayType.DROP_KICK
                if not pk_futile and pk_success >= 0.40:
                    return PlayType.PLACE_KICK

            # V3.2 — Garbage-time trailing: don't save for 6th.
            # If the offense has struggled to convert all game, gambling
            # the last kick opportunity on a 6th-down conversion against
            # an elite defensive clamp is a bad bet.  Take the points
            # available now.
            if garbage_trailing:
                if fg_distance <= dk_comfort and dk_success >= bar(0.40):
                    return PlayType.DROP_KICK
                if fg_distance <= 40 and pk_success >= 0.65:
                    return PlayType.PLACE_KICK

            # 5th down is the natural snap kick down: a miss keeps the ball
            # and leaves 6th down for a second try, while a miss on 6th is a
            # turnover. Go for it instead on short yardage.
            # A touchdown first offense needs a longer 5th down and a surer
            # kick before it gives up on the drive; a kick first one takes
            # the shot sooner.
            if (not dk_futile and dk_success >= bar(0.55 + td_lean * 0.3) + self._miss_turnover_margin()
                    and ytg >= max(1, V2_ENGINE_CONFIG.get("kick_5th_down_min_ytg", 4)
                                   + 4 * territory_bias + td_lean * 12 - clinic_kick_shift)):
                return PlayType.DROP_KICK

            # Stalled outside snap kick range but inside field goal range:
            # put 3 on the board. A miss on 5th down keeps the ball.
            if (not pk_futile and pk_success >= V2_ENGINE_CONFIG.get("kick_fg_min_success", 0.70)
                    and ytg >= V2_ENGINE_CONFIG.get("kick_5th_down_fg_min_ytg", 8) + td_lean * 12):
                return PlayType.PLACE_KICK

            # Otherwise advance and decide on 6th.
            return None

        # ── Down 6: kick, punt or go for it (punting.py) ──
        if down == 6:
            # Trailing in the fourth quarter, or by more than a touchdown in
            # the third, a punt gives the game away: kick or go.
            if score_diff < 0 and (quarter == 4 or (quarter == 3 and score_diff < -9)):
                if best_kick:
                    return best_kick
                return None
            # A practiced corner punt can compete with a low value scoring
            # attempt, unless the head coach never punts.
            if (best_kick_ev <= 1.8 and self._offensive_plan_event is None
                    and self._punt_philosophy() > -0.95):
                self._begin_offensive_plan(action="punt")
                if (self._active_offensive_plan or {}).get("package_id") == CORNER_CHASE:
                    return PlayType.PUNT
            return self._sixth_down_value_choice(fp, ytg, best_kick, pk_success, dk_success,
                                                 kicker_skill, score_diff, go_lean)

        return None

    def _sixth_down_value_choice(self, fp, ytg, best_kick, pk_success, dk_success,
                                 kicker_skill, score_diff, go_lean):
        """Weigh a 6th down punt against going for it and kicking.

        Values are points for this offense from this exchange, using what a
        drive is worth from each spot (punting.DRIVE_VALUE). The head coach's
        punting philosophy then adds to the punt. Returns a PlayType, or None
        to go for it.
        """
        phil = self._punt_philosophy()
        team = self.get_offensive_team()
        baseline = V2_ENGINE_CONFIG.get("starting_yard_line", 20)

        def restart_after(points):
            # Delta restarts: the team that falls further behind starts
            # further up the field.
            return max(1, min(80, baseline + score_diff + points))

        p_go = PUNT.sixth_down_conversion(ytg)
        p_go = max(0.03, min(0.95, p_go * (1 + 0.6 * go_lean)))
        go_value = (p_go * PUNT.drive_value(min(95, fp + ytg + 3))
                    - (1 - p_go) * PUNT.drive_value(100 - fp))
        values = {None: go_value}
        if best_kick is not None:
            pts, p = (5.0, dk_success) if best_kick == PlayType.DROP_KICK else (3.0, pk_success)
            values[best_kick] = (p * (pts - PUNT.drive_value(restart_after(pts)))
                                 - (1 - p) * PUNT.drive_value(20))
        if phil > -0.95:
            punter, prof = self._punter(team)
            kind = PUNT.choose_type(fp, prof, self._tailwind(), self._def_sig("kick_rush"))
            spot, pin = PUNT.expected_opponent_spot(fp, prof, kind)
            values[PlayType.PUNT] = (-PUNT.drive_value(spot) + pin
                                     + PUNT.punt_bias(phil))
        # A coach reads the spot by feel: a little noise on every value.
        scored = {k: v + random.gauss(0, 0.25) for k, v in values.items()}
        choice = max(scored, key=scored.get)
        if getattr(self, "_offensive_plan_event", None) is not None:
            self._offensive_plan_event.setdefault("sixth_down", {
                "values": {("go" if k is None else k.value): round(v, 2) for k, v in values.items()},
                "philosophy": round(phil, 2),
            })
        return choice

    # ── V2.9: Late-Down Defensive Intensity Ramp ──
    # On downs 4-6, the defense gets dice-roll chances to squelch the
    # play regardless of offensive execution.  Better defenses (higher
    # tackling, awareness, speed) get more dice rolls and higher clamp
    # probabilities.  This models defenses dialing up pressure when they
    # smell a stop — and makes late-down conversions genuinely uncertain.
    #
    # Base clamp chances (at avg 75 defense):
    #   4th down: ~20%    5th down: ~35%    6th down: ~50%
    # Elite defense (90+) can push these ~10-12% higher.
    # Weak defense (60-) drops them ~8-10% lower.

    def _late_down_defensive_clamp(self, yards: float) -> int:
        """Apply defensive intensity ramp on downs 4-6.

        Returns modified yards.  On early downs (1-3) this is a no-op.
        On late downs, a dice roll can squelch the play — reducing yards
        to a stuff or short gain.  Stronger defenses get more frequent
        and more punishing clamp rolls.
        """
        # Field compression applies on every down (see V2_ENGINE_CONFIG).
        comp = V2_ENGINE_CONFIG.get("field_compression", 0.0)
        if comp > 0 and yards > 0:
            start = V2_ENGINE_CONFIG.get("field_compression_start", 60)
            fp_now = self.state.field_position
            if fp_now > start:
                frac = min(1.0, (fp_now - start) / max(1, 100 - start))
                yards = max(1, int(round(yards * (1.0 - comp * frac))))

        call = self._active_dc_call()
        if call.get("package_id") == _DP.PACK_LINE and yards > 0:
            # Pack Line: a gain that runs into the pack is cut short.
            cut = _DP.pack_line_cut(self.state.field_position, int(yards), call.get("package_strength", 0.0))
            if cut != yards:
                self._scheme_count(call["defending_side"], _DP.PACK_LINE, "gain_cut_at_line")
                yards = max(1, cut)

        down = self.state.down
        if down < 4:
            return yards

        # Compute defensive quality from the unit on the field.
        # Blend of tackling, awareness, and speed across non-injured/benched defenders.
        def_team = self.get_defensive_team()
        defenders = self._get_defenders_by_group(def_team)["all"]

        # Average defensive intensity rating (0-100 scale)
        def_ratings = []
        for d in defenders:
            r = (d.tackling * 0.40 + getattr(d, 'awareness', 75) * 0.35
                 + d.speed * 0.25)
            r = scale_rating(r, "rescale_contest") * self._def_form()
            r *= self.player_fatigue_modifier(d)
            def_ratings.append(r)
        avg_def = sum(def_ratings) / len(def_ratings)

        # Average offensive talent on the field
        off_team = self.get_offensive_team()
        attackers = self._offense_all(off_team)
        off_ratings = []
        for a in attackers:
            r = (a.speed * 0.30 + getattr(a, 'agility', 75) * 0.25
                 + a.power * 0.20 + getattr(a, 'awareness', 75) * 0.25)
            r = scale_rating(r, "rescale_contest") * self._off_form()
            r *= self.player_fatigue_modifier(a)
            off_ratings.append(r)
        avg_off = sum(off_ratings) / len(off_ratings)

        # Matchup gap: positive = defense is better, negative = offense dominates.
        # Big gaps are decisive: OVR 90 vs OVR 50 → defense almost always
        # wins the clamp roll.  Small gaps (88 vs 87, 88 vs 79) are more
        # randomized — the talent delta isn't enough to override the dice.
        #
        # gap_norm: 0 = even, +0.4 = huge defensive edge, -0.4 = huge off edge
        gap_norm = (avg_def - avg_off) / 100.0

        # Exponential scaling: small gaps stay near 1.0, big gaps diverge fast
        # gap_norm=0 → scale=1.0, gap_norm=+0.15 → ~1.35, gap_norm=-0.15 → ~0.65
        # gap_norm=+0.40 → ~2.2 (capped), gap_norm=-0.40 → ~0.15 (floored)
        matchup_scale = max(0.15, min(2.2, math.exp(gap_norm * 5.0)))

        # Base clamp probability per down, scaled by matchup
        if down == 4:
            clamp_prob = min(0.45, 0.20 * matchup_scale)
            yard_range = (-0.10, 0.25)
        elif down == 5:
            clamp_prob = min(0.60, 0.35 * matchup_scale)
            yard_range = (-0.15, 0.20)
        else:  # down >= 6
            # 6th down: coin-flip baseline, matchup can push above 50%
            clamp_prob = min(0.70, 0.50 * matchup_scale)
            yard_range = (-0.20, 0.15)

        if random.random() < clamp_prob:
            # Defense squelches — yards reduced to stuff or minimal gain
            return int(round(max(-2.0, yards * random.uniform(*yard_range))))

        return int(round(yards))

    def _get_score_diff(self) -> float:
        if self.state.possession == "home":
            return self.state.home_score - self.state.away_score
        return self.state.away_score - self.state.home_score

    def _kick_can_tie_or_win(self, kick_type, score_diff: float) -> bool:
        """Return True if the kick's point value can at least tie the game.

        When trailing (score_diff < 0), a kick is only rational if its
        points would close the gap.  Drop kick = 5 pts, place kick = 3 pts.
        """
        if score_diff >= 0:
            return True  # Leading or tied — any points help
        deficit = abs(score_diff)
        if kick_type == PlayType.DROP_KICK:
            return deficit <= 5
        elif kick_type == PlayType.PLACE_KICK:
            return deficit <= 3
        return True

    # ── V2.7: Lead Management Countermeasure Engine ──

    def _lead_management_modifiers(self) -> Dict:
        """
        Compute lead-management modifiers for the current possession team.

        Bidirectional: produces modifiers whether leading OR trailing.
        Returns empty dict when the score differential is too small for
        this coach's sensitivity to have engaged.
        """
        profile = (self.home_lead_mgmt if self.state.possession == "home"
                   else self.away_lead_mgmt)
        score_diff = self._get_score_diff()  # positive = leading

        # Compute ramp (0.0 to 1.0) based on sensitivity
        offset = profile["sensitivity_offset"]
        rng = profile["sensitivity_range"]
        abs_diff = abs(score_diff)
        ramp = max(0.0, min(1.0, (abs_diff - offset) / max(1.0, rng)))

        if ramp < 0.01:
            return {}

        leading = score_diff > 0
        tendencies = profile["tendencies"]
        band_lo, band_hi = profile["thermostat_band"]

        mods = {
            "run_weight_mult": 1.0,
            "kick_pass_weight_mult": 1.0,
            "lateral_weight_mult": 1.0,
            "trick_weight_mult": 1.0,
            "snap_kick_weight_mult": 1.0,
            "field_goal_weight_mult": 1.0,
            "tempo_mult": 1.0,
            "kick_mode_aggression_shift": 0.0,
            "formation_heavy_shift": 0.0,
            "td_suppression": 0.0,
        }

        if leading:
            self._apply_leading_countermeasures(
                mods, tendencies, score_diff, band_lo, band_hi)
        else:
            self._apply_trailing_countermeasures(mods, tendencies, abs_diff)

        # Apply ramp to all modifiers — gradual engagement
        for k in mods:
            if k == "td_suppression":
                mods[k] *= ramp
            elif "mult" in k and mods[k] != 1.0:
                mods[k] = 1.0 + (mods[k] - 1.0) * ramp
            elif "shift" in k:
                mods[k] *= ramp

        return mods

    def _apply_leading_countermeasures(self, mods, tendencies, lead,
                                       band_lo, band_hi):
        """Apply countermeasure effects when this team is leading."""

        # AVALANCHE: boost explosive plays, maintain/increase tempo
        w = tendencies.get("avalanche", 0)
        mods["kick_pass_weight_mult"] += w * 0.30
        mods["lateral_weight_mult"] += w * 0.25
        mods["trick_weight_mult"] += w * 0.20
        mods["tempo_mult"] += w * 0.10
        mods["run_weight_mult"] -= w * 0.15

        # THERMOSTAT: modulate based on target band
        w = tendencies.get("thermostat", 0)
        if lead < band_lo:
            # Below target band: open up offense
            mods["kick_pass_weight_mult"] += w * 0.20
            mods["tempo_mult"] += w * 0.05
        elif lead > band_hi:
            # Above target band: throttle down
            mods["run_weight_mult"] += w * 0.25
            mods["kick_pass_weight_mult"] -= w * 0.20
            mods["lateral_weight_mult"] -= w * 0.25
            mods["tempo_mult"] -= w * 0.10
            mods["kick_mode_aggression_shift"] += w * 0.15
        else:
            # In band: slight conservative tilt
            mods["run_weight_mult"] += w * 0.05

        # VAULT: grind, possess, deny opponent touches
        w = tendencies.get("vault", 0)
        mods["run_weight_mult"] += w * 0.40
        mods["kick_pass_weight_mult"] -= w * 0.30
        mods["lateral_weight_mult"] -= w * 0.35
        mods["trick_weight_mult"] -= w * 0.30
        mods["tempo_mult"] -= w * 0.20
        mods["formation_heavy_shift"] += w * 0.25

        # COUNTERPUNCH: maintain offensive aggression even when leading
        w = tendencies.get("counterpunch", 0)
        mods["kick_pass_weight_mult"] += w * 0.15
        mods["lateral_weight_mult"] += w * 0.10
        mods["tempo_mult"] += w * 0.05

        # SLOW DRIP: soft-score only — FGs and snap kicks, avoid TDs
        w = tendencies.get("slow_drip", 0)
        mods["snap_kick_weight_mult"] += w * 0.40
        mods["field_goal_weight_mult"] += w * 0.35
        mods["kick_mode_aggression_shift"] += w * 0.25
        mods["td_suppression"] += w * 0.30
        mods["run_weight_mult"] += w * 0.10
        mods["kick_pass_weight_mult"] -= w * 0.15
        mods["lateral_weight_mult"] -= w * 0.20

    def _apply_trailing_countermeasures(self, mods, tendencies, deficit):
        """Apply countermeasure effects when this team is trailing."""

        # AVALANCHE trailing: stay aggressive, don't change identity
        w = tendencies.get("avalanche", 0)
        mods["kick_pass_weight_mult"] += w * 0.25
        mods["lateral_weight_mult"] += w * 0.20
        mods["trick_weight_mult"] += w * 0.25
        mods["tempo_mult"] += w * 0.15
        mods["run_weight_mult"] -= w * 0.20

        # THERMOSTAT trailing: measured increase, chip away
        w = tendencies.get("thermostat", 0)
        mods["kick_pass_weight_mult"] += w * 0.15
        mods["tempo_mult"] += w * 0.08
        mods["run_weight_mult"] += w * 0.05

        # VAULT trailing: trust defense, grind back, won't gamble
        w = tendencies.get("vault", 0)
        mods["run_weight_mult"] += w * 0.20
        mods["kick_pass_weight_mult"] -= w * 0.10
        mods["lateral_weight_mult"] -= w * 0.15
        mods["trick_weight_mult"] -= w * 0.15
        mods["tempo_mult"] -= w * 0.08
        mods["formation_heavy_shift"] += w * 0.15

        # COUNTERPUNCH trailing: energized, offensive boost
        w = tendencies.get("counterpunch", 0)
        mods["kick_pass_weight_mult"] += w * 0.30
        mods["lateral_weight_mult"] += w * 0.25
        mods["trick_weight_mult"] += w * 0.20
        mods["tempo_mult"] += w * 0.12
        mods["run_weight_mult"] -= w * 0.10

        # SLOW DRIP trailing: chip away with kicks, won't swing for fences
        w = tendencies.get("slow_drip", 0)
        mods["snap_kick_weight_mult"] += w * 0.25
        mods["field_goal_weight_mult"] += w * 0.20
        mods["kick_mode_aggression_shift"] += w * 0.15
        mods["kick_pass_weight_mult"] += w * 0.05

    def _resolve_kick_type(self) -> PlayType:
        result = self.select_kick_decision()
        if result is not None:
            return result
        # Never punt when trailing — go for it instead
        if self._get_score_diff() < 0:
            return None  # Go for it (no kick, no punt)
        # Never punt with <=30 seconds left in Q4 — run a play
        if self.state.quarter == 4 and self.state.time_remaining <= 30:
            return None
        return PlayType.PUNT

    def _record_discipline(self, play: Play) -> None:
        """Finalize one called foul after the physical play, independent of yardage."""
        from engine.discipline import misconduct_kind
        penalty = play.penalty
        if penalty is None or penalty.discipline_recorded:
            return
        penalty.discipline_recorded = True
        team = self.home_team if penalty.on_team == "home" else self.away_team
        matches = [p for p in team.players if (p.name == penalty.player_name if penalty.player_name else player_tag(p) == penalty.player)]
        if len(matches) != 1:
            return
        player = matches[0]
        penalty.player_name = player.name
        penalty.player_id = player.player_id
        row = self._discipline[penalty.on_team].setdefault(player.name, {"player": player.name, "player_id": player.player_id, "tag": player_tag(player), "flags": 0, "accepted": 0, "unsportsmanlike": 0, "ejected": False})
        row["flags"] += 1
        row["accepted"] += int(not penalty.declined)
        kind = misconduct_kind(penalty.name)
        if kind == "conduct":
            row["unsportsmanlike"] += 1
        penalty.misconduct_count = row["unsportsmanlike"]
        if kind != "immediate" and not (kind == "conduct" and row["unsportsmanlike"] >= 2):
            return
        if row["ejected"]:
            return
        side = "offense" if penalty.on_team == (getattr(self, "_snap_possession", None) or play.possession) else "defense"
        before = self._lineup(team, self._unavailable_in_game(team), side)
        role = next((role for p, role in before if p is player), None)
        self._ejected_names(team).add(player.name)
        self._shift_resting(team).discard(player.name)
        self._lineup_cache = {}
        self._mid_lines_cache = {}
        row["ejected"] = penalty.ejection = True
        penalty.ejection_reason = penalty.name if kind == "immediate" else "Second unsportsmanlike foul"
        after = self._lineup(team, self._unavailable_in_game(team), side)
        before_names = {p.name for p, _ in before}
        replacement = next((p for p, group in after if group == role and p.name not in before_names), None)
        penalty.substitute = player_label(replacement) if replacement else ""
        self.ejection_log.append({"team": team.name, "side": penalty.on_team, "player": player.name, "player_id": player.player_id, "tag": player_tag(player), "position": player.position, "quarter": play.quarter, "time_remaining": play.time, "play_number": play.play_number, "foul": penalty.name, "reason": penalty.ejection_reason, "substitute": penalty.substitute or None, "declined": penalty.declined})
        play.description += f" | EJECTED: {player_label(player)} ({penalty.ejection_reason})"
        if penalty.substitute:
            play.description += f" — replacement {penalty.substitute}"

    def _check_penalties(self, phase: str, play_type: str = "run") -> Optional[Penalty]:
        if phase == "during_play":
            if play_type in ("lateral_chain",):
                catalog_key = "during_play_lateral"
            elif play_type in ("kick_pass",):
                catalog_key = "during_play_kick_pass"
            elif play_type in ("punt", "drop_kick", "place_kick"):
                catalog_key = "during_play_kick"
            else:
                catalog_key = "during_play_run"
        else:
            catalog_key = phase

        penalties = PENALTY_CATALOG.get(catalog_key, [])
        if catalog_key == "during_play_kick" and play_type != "punt":
            penalties = [d for d in penalties if not d.get("punt_only")]
        if catalog_key == "during_play_kick" and play_type == "drop_kick":
            penalties = [d for d in penalties if not d.get("kick_formation_only")]
        # Fouls during or after a play belong to the sides as they lined
        # up for the snap.  The live possession may already have changed
        # (turnover, punt, score), so it cannot say who was on offense.
        if phase == "pre_snap":
            snap_side = self.state.possession
        else:
            snap_side = getattr(self, "_snap_possession", None) or self.state.possession

        # Catalog rates are relative; penalty_rate_scale sets the league level
        # (about 8 accepted flags per team per game, the NCAA rate of about six
        # per team scaled to Viperball's longer game).  Bad weather scales every
        # foul up together.  The old weather rule added 0.003 to every one of
        # the 19 to 34 fouls in a phase, which nearly doubled flags in rain.
        rate_scale = V2_ENGINE_CONFIG.get("penalty_rate_scale", 1.0)
        # WEA-02: scaled by how wet it is and how hot, not by the label.
        bad = self.weather_info.get("bad_weather_frac", 0.0)
        heat = min(1.0, self.weather_info.get("heat_factor", 0.0))
        rate_scale *= 1.0 + (V2_ENGINE_CONFIG.get("penalty_bad_weather_scale", 1.2) - 1.0) * bad
        rate_scale *= 1.0 + (V2_ENGINE_CONFIG.get("penalty_heat_scale", 1.1) - 1.0) * heat

        from engine.discipline import misconduct_kind, occurrence_multiplier
        from engine.presnap import presnap_foul_scale
        presnap_ctx = getattr(self, "_presnap_ctx", None) if phase == "pre_snap" else None
        for pen_def in penalties:
            kind = misconduct_kind(pen_def["name"])
            prob = pen_def["prob"] * rate_scale * occurrence_multiplier(kind)
            if presnap_ctx is not None:
                prob *= presnap_foul_scale(pen_def["name"], presnap_ctx)
            if self.state.quarter == 4 and self.state.time_remaining < 300:
                prob *= 1.15
            if kind:
                # Use bounded game-state and coaching effects on misconduct only.
                # For either-side infractions use the two teams' mean pressure.
                other = "away" if snap_side == "home" else "home"
                sides = ([snap_side] if pen_def["on"] == "offense" else
                         [other] if pen_def["on"] == "defense" else [snap_side, other])
                factors = []
                for side in sides:
                    composure = self.state.home_composure if side == "home" else self.state.away_composure
                    mods = self.home_coaching_mods if side == "home" else self.away_coaching_mods
                    leadership = max(-1.0, min(1.0, mods.get("leadership_factor", 0.0)))
                    intensity = (self.home_def_intensity if side == "home" else self.away_def_intensity) if side != snap_side else 1.0
                    factors.append(max(0.70, min(1.40, (1.0 + (100.0 - composure) / 150.0 - 0.10 * leadership) * intensity)))
                prob *= sum(factors) / len(factors)

            if random.random() < prob:
                on_side = pen_def["on"]
                if on_side == "offense":
                    team_name = snap_side
                elif on_side == "defense":
                    team_name = "away" if snap_side == "home" else "home"
                else:
                    team_name = random.choice(["home", "away"])

                team_obj = self.home_team if team_name == "home" else self.away_team
                if on_side == "offense":
                    pen_pool = self._offense_all(team_obj)
                elif on_side == "defense":
                    pen_pool = self._defense_players(team_obj)
                else:
                    pen_pool = self._offense_all(team_obj) if team_name == snap_side else self._defense_players(team_obj)
                pen_pool = [p for p in pen_pool if p.name not in self._ejected_names(team_obj)]
                if not pen_pool:
                    continue
                if kind:
                    from engine.discipline import offender_weight
                    player = random.choices(pen_pool, weights=[offender_weight(p) for p in pen_pool], k=1)[0]
                else:
                    player = random.choice(pen_pool)
                hinted = (presnap_ctx or {}).get("offenders", {}).get(pen_def["name"])
                if hinted is not None and on_side == "offense" and hinted in pen_pool:
                    player = hinted
                ptag = player_tag(player)

                # ── Officials: call, no call or missed call ──
                # The catalog rate is how often the foul happens.  Whether a
                # flag comes out depends on whether it affected the play,
                # how visible the foul is and how tight the crew calls it
                # (engine/officiating.py).
                from engine.officiating import decide as _decide_call
                crew = self.referee_crew
                crew.infractions = getattr(crew, "infractions", 0) + 1
                score_gap = abs(self.state.home_score - self.state.away_score)
                late_close = (self.state.quarter >= 4 and self.state.time_remaining < 300
                              and score_gap <= 9)
                outcome, material = _decide_call(
                    pen_def["name"], crew, late_close=late_close,
                    playoff=getattr(self, "_is_playoff", False),
                    against_home=(team_name == "home"))
                if outcome == "no_call":
                    crew.no_calls = getattr(crew, "no_calls", 0) + 1
                    return None
                if outcome == "missed":
                    crew.missed_calls = getattr(crew, "missed_calls", 0) + 1
                    crew.blown_calls += 1
                    crew.blown_call_log.append({
                        "type": "swallowed_whistle",
                        "quarter": self.state.quarter,
                        "time_remaining": self.state.time_remaining,
                        "penalty_missed": pen_def["name"],
                        "on_team": team_name,
                        "player": ptag,
                        "yards": pen_def["yards"],
                        "field_position": self.state.field_position,
                    })
                    return None
                crew.flags_thrown = getattr(crew, "flags_thrown", 0) + 1

                return Penalty(
                    name=pen_def["name"],
                    yards=pen_def["yards"],
                    on_team=team_name,
                    player=ptag,
                    player_name=player.name,
                    player_id=player.player_id,
                    phase=phase,
                    auto_first=bool(pen_def.get("auto_first", False)),
                    loss_of_down=bool(pen_def.get("loss_of_down", False)),
                )

        # ── Referee: phantom flag ──
        # No real penalty occurred, but the crew throws a bad flag.
        # This penalty is marked blown_call=True internally, but the
        # coach doesn't see that flag — they just see a penalty and
        # decide whether to challenge based on their own judgment.
        if random.random() < self.referee_crew.phantom_flag_rate:
            phantom_penalties = [p for p in penalties if not misconduct_kind(p["name"])]
            if phantom_penalties:
                pen_def = random.choice(phantom_penalties)
                if random.random() < 0.5 + self.referee_crew.home_favor * 0.3:
                    team_name = "away" if snap_side == "home" else "home"
                else:
                    team_name = snap_side

                team_obj = self.home_team if team_name == "home" else self.away_team
                pen_pool = self._offense_all(team_obj) if team_name == snap_side else self._defense_players(team_obj)
                pen_pool = [p for p in pen_pool if p.name not in self._ejected_names(team_obj)]
                if not pen_pool:
                    return None
                player = random.choice(pen_pool)
                ptag = player_tag(player)

                self.referee_crew.blown_call_log.append({
                    "type": "phantom_flag",
                    "quarter": self.state.quarter,
                    "time_remaining": self.state.time_remaining,
                    "penalty_called": pen_def["name"],
                    "on_team": team_name,
                    "player": ptag,
                    "yards": pen_def["yards"],
                    "field_position": self.state.field_position,
                })

                return Penalty(
                    name=pen_def["name"],
                    yards=pen_def["yards"],
                    on_team=team_name,
                    player=ptag,
                    player_name=player.name,
                    player_id=player.player_id,
                    phase=phase,
                    blown_call=True,  # Only the engine knows this
                    auto_first=bool(pen_def.get("auto_first", False)),
                    loss_of_down=bool(pen_def.get("loss_of_down", False)),
                )

        return None

    def _coach_considers_challenge(self, play) -> Optional[str]:
        """Coach evaluates ANY play and considers challenging the ruling.

        Coaches challenge more than just penalties — they challenge:
        - Penalty calls (was there really a foul?)
        - Spot of the ball (close first-down situations)
        - Catch/no-catch (kick pass completions near sideline)
        - Fumble rulings (was it really a fumble?)
        - Scoring plays (did the ball cross the goal line?)

        The coach does NOT know the truth.  Their decision is based on:
        - Ref crew reputation (worse crews get challenged more)
        - Coach judgment quality (clock_management as proxy)
        - Game situation (close game, late quarter, high stakes)
        - Play type (close gains near the marker, borderline catches)

        The challenge success rate varies by coach quality, matching
        real NFL data: ~40-45% average, Daboll at 71%, McDaniel at 21%.

        Returns the challenging team name if challenge was thrown, None otherwise.
        The caller determines outcome based on whether a blown call existed.
        """
        # ── Determine which team might challenge and why ──
        challenger = None
        challenge_reason = ""
        base_prob = 0.0

        off_side = self.state.possession
        def_side = "away" if off_side == "home" else "home"

        # Penalties are NOT challengeable (same as NFL rules).
        # Coaches can only challenge the play itself: spot, catch,
        # fumble, and scoring.

        # Situation 0: the ball really was spotted wrong.  The side it hurt
        # sees the replay on the board and is far more likely to throw the
        # flag, most of all when the spot decided a first down.
        spot_undo = getattr(play, "_spot_undo", None)
        if spot_undo:
            challenger = off_side if getattr(play, "spot_error", 0) < 0 else def_side
            if spot_undo.get("possession") != off_side:
                # The bad spot turned the ball over: the old offense is now
                # on defense and it is the side that was hurt.
                challenger = def_side
            challenge_reason = "spot"
            base_prob = 0.35 if spot_undo["result"] != play.result else 0.08

        # Situation 1: Close first-down/scoring situation — offense challenges
        # the spot of the ball when they JUST missed
        elif play.result in ("gain",) and play.yards_gained > 0:
            ytg = getattr(self, '_pre_play_ytg', self.state.yards_to_go)
            # Just barely short of the first down marker (within 2 yards)
            if 0 < ytg - play.yards_gained <= 2:
                challenger = off_side
                challenge_reason = "spot"
                base_prob = 0.12  # ~12% when barely short

            # Also challenge close gains on late downs (4th-6th)
            elif self.state.down >= 4 and 0 < ytg - play.yards_gained <= 4:
                challenger = off_side
                challenge_reason = "spot"
                base_prob = 0.06  # ~6% on late-down close plays

        # Situation 2: Turnover — losing team challenges the ruling
        elif play.result in ("fumble", "lateral_intercepted", "kick_pass_intercepted"):
            challenger = off_side
            challenge_reason = "turnover"
            base_prob = 0.08  # ~8% on turnovers

        # Situation 3: Incomplete kick pass — offense challenges catch ruling
        elif play.result in ("incomplete",) or (play.play_type == "kick_pass" and play.yards_gained == 0):
            challenger = off_side
            challenge_reason = "catch"
            base_prob = 0.04  # ~4% on incompletions

        # Situation 4: Touchdown — defense challenges if it was close
        elif play.result == "touchdown" and play.yards_gained <= 5:
            challenger = def_side
            challenge_reason = "scoring"
            base_prob = 0.06  # ~6% on short TD runs

        # Situation 5: Turnover on downs — offense challenges spot
        elif play.result == "turnover_on_downs":
            challenger = off_side
            challenge_reason = "spot"
            base_prob = 0.10  # ~10% on TOD (high stakes)

        if challenger is None or base_prob <= 0:
            return None

        challenges_left = (self.state.home_challenges if challenger == "home"
                          else self.state.away_challenges)
        if challenges_left <= 0:
            return None

        # ── Coach judgment modifiers ──
        coach_mods = (self.home_coaching_mods if challenger == "home"
                     else self.away_coaching_mods)
        clock_mgmt = coach_mods.get("clock_management", 0.5)

        # Ref reputation: worse crews → more suspicious → challenge more
        ref_factor = 0.8 + (1.0 - self.referee_crew.accuracy) * 4.0  # 0.88-1.16

        # Game situation: close games and late quarters raise stakes
        score_diff = abs(self._get_score_diff())
        situation = 1.0
        if score_diff <= 9:
            situation *= 1.3  # Close game
        if self.state.quarter >= 3:
            situation *= 1.2  # Second half

        # Coach trigger rate: bad coaches challenge MORE (lower threshold)
        # but succeed LESS (they challenge correct calls too often).
        # Good coaches challenge LESS but succeed MORE.
        coach_trigger = 1.2 - clock_mgmt * 0.6  # 0.6-1.2

        challenge_prob = base_prob * ref_factor * situation * coach_trigger
        challenge_prob = max(0.01, min(0.25, challenge_prob))

        if random.random() >= challenge_prob:
            return None  # Coach decides not to challenge

        # ── Coach throws the flag ──
        if challenger == "home":
            self.state.home_challenges -= 1
        else:
            self.state.away_challenges -= 1

        self.referee_crew.challenged_calls += 1

        # ── Replay determines the truth ──
        # Success rate depends on coach quality.  Good coaches pick
        # better spots — their challenges are more likely to be correct.
        # NFL data: 21% (McDaniel) to 71% (Daboll), avg ~42%.
        #
        # clock_mgmt 0.0 → 25% success (bad judgment)
        # clock_mgmt 0.5 → 40% success (average)
        # clock_mgmt 1.0 → 60% success (elite judgment)
        success_rate = 0.25 + clock_mgmt * 0.35

        # Blown calls are always overturned if challenged
        has_blown_call = (play.penalty and play.penalty.blown_call) if challenge_reason == "penalty" else False
        # For non-penalty challenges, the spot/catch/fumble was a
        # "judgment call" by the ref — success rate applies directly
        challenge_succeeds = has_blown_call or (random.random() < success_rate)
        if challenge_reason == "spot":
            # Replay can measure a spot.  It is overturned exactly when the
            # officials got it wrong, and the ball moves back when it is.
            challenge_succeeds = self._undo_spot_error(play)

        if challenge_succeeds:
            self.referee_crew.overturned_calls += 1
            self.referee_crew.blown_call_log.append({
                "type": f"{challenge_reason}_overturned",
                "quarter": self.state.quarter,
                "time_remaining": self.state.time_remaining,
                "reason": challenge_reason,
                "challenger": challenger,
                "field_position": self.state.field_position,
            })
        else:
            # Failed challenge — burn a timeout as penalty
            burned = False
            if challenger == "home":
                if self.state.home_timeouts > 0:
                    self.state.home_timeouts -= 1
                    burned = True
            else:
                if self.state.away_timeouts > 0:
                    self.state.away_timeouts -= 1
                    burned = True
            if burned:
                self.timeout_log.append({
                    "quarter": self.state.quarter,
                    "time_remaining": self.state.time_remaining,
                    "team": challenger,
                    "team_name": (self.home_team if challenger == "home" else self.away_team).name,
                    "category": "failed_challenge",
                    "remaining": (self.state.home_timeouts if challenger == "home"
                                  else self.state.away_timeouts),
                    "play_number": self.state.play_number,
                })
            self.referee_crew.blown_call_log.append({
                "type": "challenge_failed",
                "quarter": self.state.quarter,
                "time_remaining": self.state.time_remaining,
                "reason": challenge_reason,
                "challenger": challenger,
                "field_position": self.state.field_position,
            })

        return challenger if challenge_succeeds else f"FAILED:{challenger}"

    def _roll_spot_error(self) -> int:
        """Referee spot error: occasionally the ball is spotted 1-3 yards
        off.  Rolled at the snap (the rate does not depend on the play), so
        the engine knows in advance which plays need their stat lines
        saved.  Returns the error in yards, 0 almost always."""
        if random.random() >= self.referee_crew.spot_error_rate:
            return 0
        error = random.choice([-3, -2, -1, 1, 2, 3])
        # Home favor nudges spot errors toward benefiting the home team
        if self.state.possession == "home" and self.referee_crew.home_favor > 0:
            error = abs(error) if random.random() < 0.5 + self.referee_crew.home_favor * 0.3 else error
        elif self.state.possession == "away" and self.referee_crew.home_favor > 0:
            error = -abs(error) if random.random() < 0.5 + self.referee_crew.home_favor * 0.3 else error
        return error

    def _apply_spot_error(self, play: Play) -> None:
        """Put a pending spot error on the play, if the play ends with a
        spot: the offense kept the ball, nothing scored, no accepted foul.

        Everything that reads the spot moves with it: field position, the
        down and distance (a bad spot can give or take a first down), the
        result, and the yardage credited to the ball carrier, receiver and
        kicker.  The undo record lets a successful challenge put it back."""
        error = getattr(self, "_pending_spot_error", 0)
        self._pending_spot_error = 0
        if not error:
            return
        snap = getattr(self, "_snap_possession", None) or self.state.possession
        if (play.result not in ("gain", "first_down")
                or play.play_type not in SPOT_PLAY_TYPES
                or self.state.possession != snap
                or (play.penalty is not None and not play.penalty.declined)
                or not play.yards_gained):
            return

        pre_fp = getattr(self, "_pre_play_fp", self.state.field_position)
        pre_down = getattr(self, "_pre_play_down", self.state.down)
        pre_ytg = getattr(self, "_pre_play_ytg", self.state.yards_to_go)
        undo = {
            "field_position": self.state.field_position,
            "down": self.state.down,
            "yards_to_go": self.state.yards_to_go,
            "kick_mode": self.state.kick_mode,
            "possession": self.state.possession,
            "result": play.result,
            "yards_gained": play.yards_gained,
            "credits": [],
        }

        new_fp = max(1, min(99, self.state.field_position + error))
        error = new_fp - self.state.field_position
        if not error:
            return
        original = play.yards_gained
        adjusted = original + error

        # Yardage counters that moved by exactly the play's yards belong to
        # the players the play credited; they move with the spot.
        snapshot = getattr(self, "_spot_stat_snapshot", None) or []
        for p, saved in snapshot:
            for k in SPOT_YARD_COUNTERS:
                now = getattr(p, k, 0)
                if now - saved.get(k, 0) == original:
                    setattr(p, k, now + error)
                    undo["credits"].append((p, k, error))

        self.state.field_position = new_fp
        play.yards_gained = adjusted
        undo["description"] = play.description
        # The call shows in the yardage, the way a real bad spot does.
        play.description = re.sub(rf"→ {original}(?![\d.])", f"→ {adjusted}",
                                  play.description, count=1)
        gained = new_fp - pre_fp
        if gained >= pre_ytg:
            self.state.down = 1
            self.state.yards_to_go = 20
            self.state.kick_mode = False
            play.result = "first_down"
        else:
            self.state.down = pre_down + 1
            self.state.yards_to_go = pre_ytg - gained
            self.state.kick_mode = getattr(self, "_pre_play_kick_mode", self.state.kick_mode)
            play.result = "gain"
            if self.state.down > 6:
                # A bad spot short of the line on the last down.
                self.change_possession()
                self.state.field_position = 100 - self.state.field_position
                self.state.down = 1
                self.state.yards_to_go = 20
                play.result = PlayResult.TURNOVER_ON_DOWNS.value
                play.possession = self.state.possession

        play.spot_error = error
        play._spot_undo = undo
        self.referee_crew.blown_calls += 1
        self.referee_crew.blown_call_log.append({
            "type": "spot_error",
            "quarter": self.state.quarter,
            "time_remaining": self.state.time_remaining,
            "original_yards": original,
            "error_yards": error,
            "adjusted_yards": adjusted,
            "field_position": new_fp,
            "possession": snap,
            "changed_result": undo["result"] != play.result,
        })

    def _rushing_total(self) -> int:
        return sum(p.game_rushing_yards for t in (self.home_team, self.away_team)
                   for p in t.players)

    def _credit_uncredited_run(self, play: Play, rush_before: int) -> None:
        """A run that ends in a fumble or a safety counts its yards on the
        play and in team rushing, but the run code never put them on the
        carrier.  Credit the carrier the yards to where the play ended, as
        the scorebook does, so player and team rushing agree."""
        if play.play_type != "run" or play.result == "penalty" or not play.yards_gained:
            return
        if self._rushing_total() != rush_before:
            return   # the run code already credited someone
        snap = getattr(self, "_snap_possession", None) or self.state.possession
        team = self.home_team if snap == "home" else self.away_team
        carrier = self._find_player_by_label(team, (play.players_involved or [None])[0])
        if carrier is None:
            return
        carrier.game_rushing_yards += play.yards_gained
        carrier.game_yards += play.yards_gained
        undo = getattr(play, "_spot_undo", None)
        if undo is not None and getattr(play, "spot_error", 0):
            undo["credits"].append((carrier, "game_rushing_yards", play.spot_error))
            undo["credits"].append((carrier, "game_yards", play.spot_error))

    def _undo_spot_error(self, play: Play) -> bool:
        """Replay review: put the ball back where it should have been."""
        undo = getattr(play, "_spot_undo", None)
        if not undo:
            return False
        self.state.possession = undo["possession"]
        self.state.field_position = undo["field_position"]
        self.state.down = undo["down"]
        self.state.yards_to_go = undo["yards_to_go"]
        self.state.kick_mode = undo["kick_mode"]
        play.possession = undo["possession"]
        play.result = undo["result"]
        play.yards_gained = undo["yards_gained"]
        play.description = undo.get("description", play.description)
        for p, k, delta in undo["credits"]:
            setattr(p, k, getattr(p, k, 0) - delta)
        play.spot_error_corrected = True
        play._spot_undo = None
        return True

    # ── Penalty enforcement ────────────────────────────────────────
    # The side that did NOT commit the foul chooses whether to accept
    # it.  Every decision compares the play as it happened against what
    # the penalty would give, measured from the snap: who had the ball,
    # the score, the spot, the down and the line to gain.

    def _play_outcome_vs_snap(self) -> Dict:
        """How the play changed possession and score relative to the snap."""
        snap = getattr(self, "_snap_possession", None) or self.state.possession
        pre_home, pre_away = getattr(self, "_pre_play_scores",
                                     (self.state.home_score, self.state.away_score))
        home_delta = self.state.home_score - pre_home
        away_delta = self.state.away_score - pre_away
        off_delta = home_delta if snap == "home" else away_delta
        def_delta = away_delta if snap == "home" else home_delta
        return {
            "snap": snap,
            "offense_scored": off_delta > 0,
            "defense_scored": def_delta > 0,
            "changed_hands": self.state.possession != snap,
        }

    def _kick_return_case(self, penalty: Penalty, play: Play, out: Dict) -> Optional[str]:
        """Fouls on a kick that the receiving team returned.

        "kicking_team": the kicking team fouled and the receivers have the
        ball, so the yardage goes on the end of the return.
        "return_foul": the receivers blocked illegally during the return,
        so it is walked off against them.  Returns None otherwise."""
        if not out["changed_hands"]:
            return None
        foul_on_kickers = (penalty.on_team == out["snap"])
        if (foul_on_kickers and play.result in KICK_RETURNED_RESULTS
                and play.result not in KICK_RETURN_TD_RESULTS):
            return "kicking_team"
        if (not foul_on_kickers and penalty.name in RETURN_TEAM_FOULS
                and play.result in KICK_RETURNED_RESULTS):
            return "return_foul"
        return None

    def _should_decline_penalty(self, penalty: Penalty, play: Play) -> bool:
        """Decision by the non-offending team on a live ball foul."""
        out = self._play_outcome_vs_snap()
        if self._kick_return_case(penalty, play, out):
            return False   # always worth yardage to the side that was fouled
        foul_on_offense = (penalty.on_team == out["snap"])
        intentional_kick = play.play_type in ("punt", "drop_kick", "place_kick")
        pre_ytg = getattr(self, "_pre_play_ytg", self.state.yards_to_go)
        gives_first = penalty.auto_first or penalty.yards >= pre_ytg

        if foul_on_offense:
            # The defense decides.  Wipe out any score the offense made;
            # keep anything the defense took away.
            if out["offense_scored"]:
                return False
            if out["defense_scored"] or out["changed_hands"]:
                return True
            # Accept unless the play already cost more than the foul.
            return play.yards_gained <= -penalty.yards

        # Defensive foul: the offense decides.  Keep its own points.
        if out["offense_scored"]:
            return True
        if out["defense_scored"]:
            return False
        if out["changed_hands"]:
            if not intentional_kick:
                return False   # erase the turnover
            if play.result in ("missed_kick", "missed_dk_returned"):
                return False   # take the yardage and keep the ball
            # A deliberate punt: only worth taking back if the foul
            # keeps the drive alive.
            return not gives_first
        # Offense kept the ball: the yardage is added on top.
        return False

    def _enforce_return_foul(self, penalty: Penalty, play: Play) -> None:
        """Illegal block by the receiving team during a return.  The
        receivers keep the ball and lose the yardage.  On a return that
        went all the way, the touchdown comes off and the foul is taken
        to have happened halfway through the return: the yards up to
        that spot count, the rest and the touchdown do not."""
        receiving = self.state.possession
        if play.result in KICK_RETURN_TD_RESULTS:
            ret_len = max(0, int(play.yards_gained or 0))
            foul_spot = 100 - ret_len + ret_len // 2
            pre = getattr(self, "_pre_play_scores", None)
            if pre is not None:
                self.state.home_score, self.state.away_score = pre
            returner = None
            if len(play.players_involved or []) >= 2:
                team = self.home_team if receiving == "home" else self.away_team
                returner = self._find_player_by_label(team, play.players_involved[1])
            if returner is not None:
                self._trim_return_credit(returner, ret_len, ret_len // 2)
            self.state.field_position = max(1, foul_spot - penalty.yards)
            self.state.down = 1
            self.state.yards_to_go = 20
            play.yards_gained = ret_len // 2
            play.result = ("punt" if play.result == "punt_return_td"
                           else "missed_dk_returned")
            penalty.nullified = True
            penalty.enforcement = "spot_of_foul"
        else:
            self.state.field_position = max(1, self.state.field_position - penalty.yards)
            penalty.enforcement = "end_of_play"

    def _trim_return_credit(self, returner, full: int, kept: int) -> None:
        """Take a called-back return touchdown off the returner's line and
        cut the return yards to the part that counted."""
        snapshot = getattr(self, "_play_stat_snapshot", None) or []
        saved = next((d for p, d in snapshot if p is returner), None)
        for k, v in list(returner.__dict__.items()):
            if not k.startswith("game_") or isinstance(v, bool) or not isinstance(v, (int, float)):
                continue
            before = saved.get(k, 0) if saved is not None else None
            if before is None or v == before:
                continue
            if k.endswith("_tds") or k == "game_tds":
                setattr(returner, k, before)
            elif "return_yards" in k and v - before == full:
                setattr(returner, k, before + kept)

    def _credit_defender(self, player) -> None:
        """Record a defender who made the tackle, sack or interception."""
        defenders = self.__dict__.setdefault("_play_defenders", [])
        label = player_label(player)
        if label not in defenders:
            defenders.append(label)

    def _snapshot_play_stats(self) -> list:
        """Numeric per-game counters for every player, taken at the snap."""
        snap = []
        for team in (self.home_team, self.away_team):
            for p in team.players:
                snap.append((p, {k: v for k, v in p.__dict__.items()
                                 if k.startswith("game_")
                                 and isinstance(v, (int, float))
                                 and not isinstance(v, bool)}))
        return snap

    def _restore_play_stats(self, snapshot: list) -> None:
        for p, saved in snapshot:
            for k, v in list(p.__dict__.items()):
                if not k.startswith("game_") or isinstance(v, bool):
                    continue
                if k in PLAY_STATE_COUNTERS:
                    continue   # fatigue and snap counts: the play was run
                if not isinstance(v, (int, float)):
                    continue
                if k in saved:
                    if v != saved[k]:
                        setattr(p, k, saved[k])
                else:
                    setattr(p, k, type(v)(0))

    def _nullify_play(self, play: Play) -> None:
        """Wipe out the play: possession, score and stat credits revert
        to the snap.  Clock, fatigue and injuries stay, because the play
        was physically run."""
        snap = getattr(self, "_snap_possession", None)
        if snap:
            self.state.possession = snap
        pre = getattr(self, "_pre_play_scores", None)
        if pre is not None:
            self.state.home_score, self.state.away_score = pre
        self.state.kick_mode = getattr(self, "_pre_play_kick_mode", self.state.kick_mode)
        self.state.bonus_possession_team = getattr(
            self, "_pre_play_bonus_team", self.state.bonus_possession_team)
        snapshot = getattr(self, "_play_stat_snapshot", None)
        if snapshot is not None:
            self._restore_play_stats(snapshot)
        self._pending_transition = None
        play.possession = self.state.possession
        play.yards_gained = 0
        play.result = "penalty"

    def _enforce_against_offense(self, penalty: Penalty, from_fp: int,
                                 down: int, ytg: int) -> None:
        """Back the snap offense up from `from_fp`; distance grows by the
        yardage actually walked off."""
        new_fp = max(1, from_fp - penalty.yards)
        walked = from_fp - new_fp
        self.state.field_position = new_fp
        self.state.down = down + (1 if penalty.loss_of_down else 0)
        self.state.yards_to_go = ytg + walked

    def _enforce_for_offense(self, penalty: Penalty, from_fp: int,
                             pre_fp: int, pre_down: int, pre_ytg: int) -> None:
        """Move the snap offense forward from `from_fp`; first down when
        the foul carries one or the total gain from the snap reaches the
        line to gain, otherwise the down is replayed with less to go."""
        new_fp = min(99, from_fp + penalty.yards)
        gained = new_fp - pre_fp
        self.state.field_position = new_fp
        if penalty.auto_first or gained >= pre_ytg:
            self.state.down = 1
            self.state.yards_to_go = 20
        else:
            self.state.down = pre_down
            self.state.yards_to_go = max(1, pre_ytg - gained)

    def _apply_pre_snap_penalty(self, penalty: Penalty) -> Play:
        on_offense = (penalty.on_team == self.state.possession)
        fp, down, ytg = self.state.field_position, self.state.down, self.state.yards_to_go
        if on_offense:
            self._enforce_against_offense(penalty, fp, down, ytg)
        else:
            self._enforce_for_offense(penalty, fp, fp, down, ytg)
        penalty.enforcement = "previous_spot"

        team_label = "OFFENSE" if on_offense else "DEFENSE"
        stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

        return Play(
            play_number=self.state.play_number,
            quarter=self.state.quarter,
            time=self.state.time_remaining,
            possession=self.state.possession,
            field_position=self.state.field_position,
            down=self.state.down,
            yards_to_go=self.state.yards_to_go,
            play_type="penalty",
            play_family="none",
            players_involved=[penalty.player],
            yards_gained=0,
            result="penalty",
            description=f"PENALTY: {penalty.name} on {team_label} ({penalty.player}) — {penalty.yards} yards",
            fatigue=round(stamina, 1),
            penalty=penalty,
        )

    def _apply_during_play_penalty(self, penalty: Penalty, play: Play) -> Play:
        if self._should_decline_penalty(penalty, play):
            penalty.declined = True
            play.penalty = penalty
            play.description += f" [DECLINED: {penalty.name}]"
            return play

        snap = getattr(self, "_snap_possession", None) or self.state.possession
        pre_fp = getattr(self, '_pre_play_fp', self.state.field_position)
        pre_down = getattr(self, '_pre_play_down', self.state.down)
        pre_ytg = getattr(self, '_pre_play_ytg', self.state.yards_to_go)
        on_offense = (penalty.on_team == snap)
        out = self._play_outcome_vs_snap()
        kick_case = self._kick_return_case(penalty, play, out)

        if kick_case == "kicking_team":
            # The return stands; the receivers get the yardage on top.
            self.state.field_position = min(99, self.state.field_position + penalty.yards)
            penalty.enforcement = "end_of_play"
        elif kick_case == "return_foul":
            self._enforce_return_foul(penalty, play)
        elif on_offense:
            # The play comes off the board and the foul is walked off
            # from the previous spot.
            self._nullify_play(play)
            self._enforce_against_offense(penalty, pre_fp, pre_down, pre_ytg)
            penalty.enforcement = "previous_spot"
            penalty.nullified = True
            if self.state.down > 6:
                # Loss of down on the last down hands the ball over.
                self.change_possession()
                self.state.field_position = 100 - self.state.field_position
                self.state.down = 1
                self.state.yards_to_go = 20
                play.result = PlayResult.TURNOVER_ON_DOWNS.value
                play.possession = self.state.possession
        elif out["changed_hands"] or out["defense_scored"]:
            # The offense takes the foul to erase the turnover or the
            # score against it: replay from the previous spot plus yards.
            self._nullify_play(play)
            self._enforce_for_offense(penalty, pre_fp, pre_fp, pre_down, pre_ytg)
            penalty.enforcement = "previous_spot"
            penalty.nullified = True
        else:
            # The offense kept the ball: the play stands with its own
            # yards and the foul is added at the end of it.
            self._enforce_for_offense(penalty, self.state.field_position,
                                      pre_fp, pre_down, pre_ytg)
            penalty.enforcement = "end_of_play"

        play.field_position = self.state.field_position
        play.down = self.state.down
        play.yards_to_go = self.state.yards_to_go
        play.penalty = penalty
        if kick_case:
            team_label = "KICKING TEAM" if on_offense else "RECEIVING TEAM"
        else:
            team_label = "OFFENSE" if on_offense else "DEFENSE"
        if kick_case == "return_foul" and penalty.nullified:
            tail = ", touchdown called back"
        elif kick_case == "kicking_team":
            tail = ", added to the end of the play"
        elif kick_case:
            tail = ", walked off against the return"
        else:
            tail = ", play nullified" if penalty.nullified else ""
        play.description += f" | PENALTY: {penalty.name} on {team_label} ({penalty.player}) — {penalty.yards} yds{tail}"

        return play

    def _apply_post_play_penalty(self, penalty: Penalty, play: Play) -> Play:
        """Dead ball foul after the play.  The play stands and the foul is
        walked off from the succeeding spot against whichever side
        committed it, whoever has the ball now."""
        offending_has_ball = (penalty.on_team == self.state.possession)
        fp, down, ytg = self.state.field_position, self.state.down, self.state.yards_to_go
        if offending_has_ball:
            new_fp = max(1, fp - penalty.yards)
            self.state.field_position = new_fp
            self.state.yards_to_go = ytg + (fp - new_fp)
        else:
            new_fp = min(99, fp + penalty.yards)
            gained = new_fp - fp
            self.state.field_position = new_fp
            if penalty.auto_first or gained >= ytg:
                self.state.down = 1
                self.state.yards_to_go = 20
            else:
                self.state.yards_to_go = max(1, ytg - gained)
        penalty.enforcement = "succeeding_spot"

        play.penalty = penalty
        snap = getattr(self, "_snap_possession", None) or play.possession
        team_label = "OFFENSE" if penalty.on_team == snap else "DEFENSE"
        play.description += f" | POST-PLAY PENALTY: {penalty.name} on {team_label} ({penalty.player}) — {penalty.yards} yds"

        return play

    def _check_snap_kick_shot_play(self) -> Optional[PlayType]:
        """Snap kick shot check — DISABLED for downs 1-3.

        Kicks belong on 6th down (the kicking down), with rare exceptions
        on 5th down under clock pressure or bonus possessions.  There is
        no reason to waste a down kicking when you still have downs left
        to advance toward a 9-point touchdown.

        This function is no longer called for downs 1-3 (the call site
        guards with down >= 2 and down <= 3, but even if reached, it
        returns None immediately).  The logic is preserved for downs 4-5
        only as an extreme-rarity fallback.
        """
        down = self.state.down
        # Downs 1-3: NEVER kick.  Use your downs to advance.
        if down <= 3:
            return None
        if down > 5:
            return None

        # Downs 4-5: only in extreme situations (handled by
        # select_kick_decision in the main flow).  This function
        # is a secondary check — return None to defer to the
        # primary kick decision logic.
        return None

    def _should_kneel(self) -> bool:
        """Victory formation check: kneel instead of running plays when
        the leading team can run out the clock safely.

        HARD RULE: Victory formation is ONLY available when there are
        50 seconds or less remaining in the game.  Never before that.
        This prevents absurd 4-minute kneel-fests.
        """
        if self.state.quarter != 4:
            return False
        if self.state.time_remaining > 50:
            return False
        score_diff = self._get_score_diff()
        if score_diff <= 0:
            return False

        # With <=50 seconds left, any lead is enough to kneel
        return True

    def simulate_kneel(self) -> Play:
        """Victory formation: kneel-down that burns 35-40 seconds of clock
        and loses 1-2 yards. No risk of fumble or penalty."""
        # Snapshot pre-play state for accurate play-by-play timestamps
        pre_play_time = self.state.time_remaining
        pre_play_fp = self.state.field_position

        yards_lost = random.randint(1, 2)
        self.state.field_position = max(1, self.state.field_position - yards_lost)

        time_burn = random.randint(35, 40)
        self.state.time_remaining = max(0, self.state.time_remaining - time_burn)

        off_team = self.get_offensive_team()
        team_name = off_team.name
        stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

        skill = self._offense_skill(off_team)
        zb = next((p for p in skill if p.position == "Zeroback"), skill[0] if skill else None)
        zb_label = player_label(zb) if zb else "ZB"

        play = Play(
            play_number=self.state.play_number,
            quarter=self.state.quarter,
            time=pre_play_time,
            possession=self.state.possession,
            field_position=pre_play_fp,
            down=self.state.down,
            yards_to_go=self.state.yards_to_go,
            play_type="kneel",
            play_family="kneel",
            players_involved=[zb_label],
            yards_gained=-yards_lost,
            result="kneel",
            description=f"Victory formation — {zb_label} takes a knee. {team_name} running out the clock.",
            fatigue=round(stamina, 1),
        )

        self.state.down += 1
        self.state.yards_to_go += yards_lost
        if self.state.down > 6:
            # A kneel on 6th down hands the ball over like any failed 6th down.
            play.result = PlayResult.TURNOVER_ON_DOWNS.value
            play.description += " — TURNOVER ON DOWNS"
            self.change_possession()
            self.state.field_position = 100 - self.state.field_position
            self.state.down = 1
            self.state.yards_to_go = 20
        return play

    def simulate_play(self) -> Play:
        self.state.play_number += 1
        # A live turnover on the last play leaves the side that lost the
        # ball changing on the fly during this one.
        self._transition_side = getattr(self, "_pending_transition", None)
        self._pending_transition = None
        self._fast_break = None
        self._lineup_cache = {}
        self._rotate_shifts()
        # Do not leak a prior call onto a kick or penalty snap.
        self._snap_lineup = None
        self._active_offensive_plan = None
        self._offensive_plan_event = None
        self._drive_plan_trace = None
        self._script_call = None
        self._snap_kick_miss_causes = []
        self._active_defensive_call = None
        self._rush_event = None
        self._rush_plan = None
        self._snap_defense_energy = None
        self._st_event = None
        self._snap_weight_mod = {}
        self._snap_trailing = set()
        self._snap_mark = None
        self._snap_cross = None
        self._snap_anchor = None
        self._snap_star = False
        self._snap_marks = None
        self._snap_monster = None
        self._possession_snap_count += 1

        # Save pre-play state.  Every Play in the log should show the
        # starting situation (down, distance, field position) rather than
        # the post-execution state.  This avoids confusing "repeated
        # downs" in the play-by-play where a GAIN play stores post-play
        # state but the following TD stores pre-play state (unchanged).
        # Also used by penalty handlers to restore state when a penalty
        # negates a play (replay the down from the correct spot).
        self._pre_play_fp = self.state.field_position
        self._pre_play_down = self.state.down
        self._pre_play_ytg = self.state.yards_to_go
        # Who had the ball and the score at the snap.  Fouls are charged
        # against the sides as they lined up, and a foul that wipes out
        # the play restores both.
        self._snap_possession = self.state.possession
        self._play_defenders = []
        self._pre_play_scores = (self.state.home_score, self.state.away_score)
        self._pre_play_kick_mode = self.state.kick_mode
        self._drive_plan_priority = self._drive_plan_interruption() if self._current_drive_probe() else None
        self._script_call = self._next_script_call()
        self._suggested_call = None if self._script_call else self._next_suggested_call()
        self._pre_play_bonus_team = self.state.bonus_possession_team
        self._live_foul_rolled = False
        self._pending_live_foul = None
        self._play_stat_snapshot = None
        self._pending_spot_error = self._roll_spot_error()
        self._width_x0 = FW.snap_spot(getattr(self.state, "ball_x", FW.MIDDLE))
        self._width_ctx = None
        self._width_channels = None
        self._spot_stat_snapshot = (self._snapshot_play_stats()
                                    if self._pending_spot_error else None)
        rush_before = self._rushing_total()

        play = self._simulate_play_core()
        play.snap_possession = self._snap_possession
        _pdef = "away" if self._snap_possession == "home" else "home"
        play.defense_personnel = (getattr(self, "_def_personnel", None) or {}).get(_pdef, _DP.BASE)
        play.defense_personnel_planned = getattr(self, "_personnel_planned", None)
        if play.defense_personnel == "three_four":
            play.defense_personnel += " edge rush" if getattr(self, "_edge_rush", False) else " edge drop"
        play.defenders_involved = list(self._play_defenders)
        play.snap_lineup = self._snap_lineup
        play.motion = self._motion_summary()
        if play.motion and play.motion.get("jersey_report") and play.description:
            play.description = (f"{play.motion['seagull_viper']} reports as the Viper. "
                                + play.description)
        if play.motion and play.motion.get("seagull_line") and play.description:
            slide = " sliding" if play.motion.get("seagull_slide") else ""
            play.description += f" [Seagull {play.motion['seagull_line']} on the line{slide}]"
        self._check_exposure_injuries(play)
        self._record_discipline(play)
        play.defense_energy = getattr(self, "_snap_defense_energy", None)
        play.possession_origin = self._drive_origin
        play.possession_snap_index = self._possession_snap_count
        play.rush_event = self._rush_event
        self._finish_st_event(play)
        if self._offensive_plan_event is not None and play.play_family in ("snap_kick", "field_goal", "punt"):
            self._offensive_plan_event["choices"]["family"] = play.play_family
            self._offensive_plan_event["finish_action"] = play.play_family
        self._finish_offensive_plan(play)
        from .delta_playbook import retained_miss
        self._delta_retained_miss = retained_miss(play, self._snap_possession, self.state.possession,
                                                  self.state.down, self._pre_play_down)
        # Copy the actual pre-snap call, even when the resulting play changes
        # possession. No additional RNG or defensive ratings are involved.
        dc_call = getattr(self, "_active_defensive_call", None)
        if dc_call:
            play.defensive_call = dict(dc_call)
        if self._fast_break and getattr(play, "description", None) is not None:
            caught = self.away_team if self._fast_break == "home" else self.home_team
            play.description = f"FAST BREAK, {caught.name} caught changing. {play.description}"

        # ── Referee: spot error on plays that end with a spot ──
        self._apply_spot_error(play)
        self._record_offensive_setup(play)
        self._record_cross_memory(play)
        self._finish_drive_plan(play)
        self._finish_script(play)
        causes = getattr(self, "_snap_kick_miss_causes", None)
        if causes and play.play_type == "drop_kick" and play.result != "successful_kick":
            play.kick_miss = list(causes)
            words = {"execution": "off the boot", "weather": "the weather", "pressure": "the rush"}
            play.description += " [missed: " + ", ".join(words[c] for c in causes) + "]"
        self._finish_suggested_call(play)
        if play.snap_possession != self.state.possession:
            self._drive_probe = None
        self._credit_uncredited_run(play, rush_before)

        self._finish_width(play)

        # Stamp pre-play state on the Play so the play-by-play always
        # shows "3rd & 5 at the 50" as the starting situation.
        play.field_position = self._pre_play_fp
        play.down = self._pre_play_down
        play.yards_to_go = self._pre_play_ytg
        if dc_call and play.play_type not in ("penalty", "kneel"):
            history = self._recent_defensive_plays[dc_call["defending_side"]]
            design = ((getattr(play, "offensive_call", None) or {}).get("design") or {})
            history.append((play.play_family == "kick_pass",
                            getattr(play, "kick_pass_subfamily", "") in ("bomb", "territory"),
                            play.yards_gained >= 20,
                            play.play_family in ("sweep_option", "speed_option", "viper_jet"),
                            play.play_family == "lateral_spread",
                            # What a defense can see after the play: receivers
                            # who crossed, a second runner behind the catch or
                            # the first carrier, and a run back to the weak side.
                            bool((design.get("cross") or {}).get("cross")),
                            getattr(play, "kick_pass_subfamily", "") == "kick_lateral"
                            or (play.play_family == "lateral_spread" and (getattr(play, "laterals", 0) or 0) >= 2),
                            play.play_family == "counter" or design.get("phase") in (
                                "hook", "release", "switch", "counter", "weak_isolation", "reverse"),
                            # An inside run, and a play that went to the Viper or
                            # the Zeroback (personnel and Triangle and two read these).
                            play.play_family in ("dive_option", "power", "draw"),
                            bool(getattr(self, "_snap_star", False))))
            del history[:-16]
        if play.play_type in ("run", "kick_pass", "lateral_chain", "trick_play") and play.play_family:
            # Set Breaker's evidence: the family this offense ran after each
            # family, this game (engine/cross_code.py predict_next).
            side = play.snap_possession
            trans = self.__dict__.setdefault("_family_transitions", {"home": {}, "away": {}})[side]
            last = self.__dict__.setdefault("_last_family", {"home": None, "away": None})
            fam = play.play_family if isinstance(play.play_family, str) else play.play_family.value
            if last.get(side):
                bucket = trans.setdefault(last[side], {})
                bucket[fam] = bucket.get(fam, 0) + 1
            last[side] = fam

        return play

    def _simulate_play_core(self) -> Play:
        self._presnap_ctx = None
        # Run out the clock: if time remaining < play clock and offense is
        # leading and defense has no timeouts, the game ends without a snap.
        # The play clock expires before the game clock — no kneel needed.
        if self.state.quarter == 4 and self._get_score_diff() > 0:
            play_clock = V2_ENGINE_CONFIG.get("play_clock_limit", 40)
            if self.state.time_remaining <= play_clock:
                def_side = "away" if self.state.possession == "home" else "home"
                def_timeouts = (self.state.home_timeouts if def_side == "home"
                                else self.state.away_timeouts)
                if def_timeouts <= 0:
                    # No defensive timeouts — clock expires naturally
                    self.state.time_remaining = 0
                    off_team = self.get_offensive_team()
                    zb_label = player_label(
                        next((p for p in self._offense_skill(off_team)
                              if p.position == "Zeroback"),
                             self._offense_skill(off_team)[0])
                    )
                    return Play(
                        play_number=self.state.play_number,
                        quarter=self.state.quarter,
                        time=0,
                        possession=self.state.possession,
                        field_position=self.state.field_position,
                        down=self.state.down,
                        yards_to_go=self.state.yards_to_go,
                        play_type="kneel",
                        play_family="kneel",
                        players_involved=[zb_label],
                        yards_gained=0,
                        result="kneel",
                        description=(
                            f"{off_team.name} lets the play clock expire. "
                            f"Game over."
                        ),
                        fatigue=round(
                            self.state.home_stamina if self.state.possession == "home"
                            else self.state.away_stamina, 1
                        ),
                    )

        # Victory formation: kneel when leading late
        if self._should_kneel():
            return self.simulate_kneel()

        # Kick pass "floor-spacing": a successful kick pass spreads the
        # defense thin, reducing tackle effectiveness on the NEXT play only.
        # Transfer the "next play" flag into the "active" flag for this play.
        self._spread_thin_active = getattr(self, '_spread_thin_next_play', False)
        self._spread_thin_next_play = False

        # A play clock violation called after the last play is enforced
        # here, before this snap, as the pre-snap foul it is.
        delay = getattr(self, "_pending_delay_of_game", None)
        self._pending_delay_of_game = None
        if (delay and delay["team"] == self.state.possession
                and delay["quarter"] == self.state.quarter
                and delay["play_number"] == self.state.play_number - 1):
            return self._apply_pre_snap_penalty(Penalty(
                name="Delay of Game", yards=5, on_team=delay["team"],
                player="", declined=False, phase="pre_snap"))

        # Defensive personnel is a dead ball call; then Seagull roles and
        # backfield motion, all before the before the snap fouls, which
        # depend on them (rulebook v2.1, section 12).
        self._set_defensive_personnel()
        self._set_pre_snap()
        pre_snap_pen = self._check_penalties("pre_snap")
        if pre_snap_pen:
            return self._apply_pre_snap_penalty(pre_snap_pen)

        from .delta_playbook import OFFENSE
        delta_active = getattr(self, "_delta_playbook_context", {}).get("delta_bucket") in ("power_play", "penalty_kill")
        delta_prepared = delta_active and any(p["package_id"] in OFFENSE
            for p in self._current_oc_tactics().get("packages", ()))
        if delta_prepared:
            self._begin_offensive_plan()

        # ── Kick mode active (downs 4-6): snap kick specialist path ──
        # When the offense elected kick mode on 4th down, all subsequent
        # downs are snap kick attempts under the pesäpallo rule.
        # Exception: on 5th down with short yardage, go for the conversion
        # — 6th down is still available for the kick attempt.
        if self.state.kick_mode and self.state.down >= 4:
            if self.state.down == 5 and self.state.yards_to_go <= 5:
                pass  # Fall through to normal play selection
            else:
                self._pre_roll_live_foul("drop_kick")
                play = self.simulate_drop_kick(PlayFamily.SNAP_KICK)
                return self._apply_post_play_penalties(play)

        # ── Down 4: movement decision point ──
        # 4th down is for driving.  Kicking on 4th is almost never
        # justified — you still have 5th and 6th down.  Only the
        # most extreme desperation clock + bonus possession triggers
        # a kick here (see select_kick_decision).
        if self.state.down <= 4:
            kick_decision = self.select_kick_decision()
            if kick_decision == PlayType.DROP_KICK:
                self._pre_roll_live_foul("drop_kick")
                play = self.simulate_drop_kick(PlayFamily.SNAP_KICK)
                return self._apply_post_play_penalties(play)
            if kick_decision == PlayType.PLACE_KICK:
                self._pre_roll_live_foul("place_kick")
                play = self.simulate_place_kick(PlayFamily.FIELD_GOAL)
                return self._apply_post_play_penalties(play)
            # else: go for advancement, fall through to normal play

        # ── Down 5-6 without kick mode: forced kick decision ──
        if self.state.down >= 5:
            kick_decision = self.select_kick_decision()
            if kick_decision is not None:
                if kick_decision == PlayType.PUNT:
                    family = PlayFamily.PUNT
                    if self._offensive_plan_event is None:
                        self._begin_offensive_plan(action="punt")
                elif kick_decision == PlayType.DROP_KICK:
                    family = PlayFamily.SNAP_KICK
                elif kick_decision == PlayType.PLACE_KICK:
                    family = PlayFamily.FIELD_GOAL
                else:
                    family = PlayFamily.PUNT
                play_type = kick_decision
                self._pre_roll_live_foul(play_type.value)
                play = self._dispatch_play(play_type, family)
                return self._apply_post_play_penalties(play)

        # ── Downs 1-3: always run a normal play — no kicks ──
        # Kicks belong on 6th down.  No snap kick interrupts on early downs.

        # ── Formation-First: select formation, then play family ──
        if not delta_prepared:
            self._begin_offensive_plan()
        self._current_formation = self.select_formation()
        self._begin_defensive_call(self._current_formation)
        self._read_cross_concept()
        play_family = self.select_play_family(formation=self._current_formation)
        if play_family != PlayFamily.KICK_PASS:
            self._paired_pace(play_family)
        play_type = PLAY_FAMILY_TO_TYPE.get(play_family, PlayType.RUN)

        # Track who started with possession for ERA attribution
        self._play_start_possession = self.state.possession
        # Credit snap counts before the play resolves
        self._credit_snap_counts()

        self._pre_roll_live_foul(play_type.value)
        play = self._dispatch_play(play_type, play_family)
        # Stamp formation on the play object and prepend to description
        formation = self._current_formation
        play.formation = formation
        if formation != "split":
            formation_label = formation.upper()
            play.description = f"{formation_label} — {play.description}"
        return self._apply_post_play_penalties(play)

    def _dispatch_play(self, play_type: PlayType, play_family: PlayFamily) -> Play:
        if play_type == PlayType.RUN:
            self._last_option_read = None
            play = self.simulate_run(play_family)
            if self._last_option_read:
                play.option_read = self._last_option_read
                if play.description:
                    r = self._last_option_read
                    play.description += (f" [option read: {r['read_defender']} took the "
                                         f"{'Zeroback' if r['defender_took'] == 'zeroback' else 'runner'}, "
                                         f"{r['branch']} {'right' if r['correct'] else 'wrong'} read]")
            return play
        elif play_type == PlayType.LATERAL_CHAIN:
            return self.simulate_lateral_chain(play_family)
        elif play_type == PlayType.KICK_PASS:
            return self.simulate_kick_pass(play_family)
        elif play_type == PlayType.TRICK_PLAY:
            return self.simulate_trick_play(play_family)
        elif play_type == PlayType.PUNT:
            if (self._active_offensive_plan or {}).get("package_id") == CORNER_CHASE:
                return self.simulate_punt(play_family, corner=True)
            return self.simulate_punt(play_family)
        elif play_type == PlayType.DROP_KICK:
            return self.simulate_drop_kick(play_family)
        elif play_type == PlayType.PLACE_KICK:
            return self.simulate_place_kick(play_family)
        elif play_type == PlayType.KNEEL:
            return self.simulate_kneel()
        else:
            return self.simulate_run(play_family)

    def _pre_roll_live_foul(self, play_type: str) -> None:
        """Decide before the snap whether a live ball foul happens on this
        play.  Knowing it up front lets the engine save the stat counters
        only on the plays a foul could wipe out."""
        self._live_foul_rolled = True
        self._pending_live_foul = self._check_penalties("during_play", play_type=play_type)
        self._play_stat_snapshot = (self._snapshot_play_stats()
                                    if self._pending_live_foul else None)

    def _apply_post_play_penalties(self, play: Play) -> Play:
        actual_type = play.play_type if play else "run"
        if getattr(self, "_live_foul_rolled", False):
            during_pen = self._pending_live_foul
        else:
            during_pen = self._check_penalties("during_play", play_type=actual_type)
        self._live_foul_rolled = False
        self._pending_live_foul = None
        if during_pen:
            play = self._apply_during_play_penalty(during_pen, play)
        else:
            post_pen = self._check_penalties("post_play", play_type=actual_type)
            if post_pen:
                play = self._apply_post_play_penalty(post_pen, play)
        return play

    def select_formation(self) -> str:
        """Select formation shell based on style tendency + game state + weather.

        Returns one of: "tight", "split", "spread", "heavy".
        """
        style = self._current_style()
        base = dict(style.get("formation_weights", DEFAULT_FORMATION_WEIGHTS))

        fp = self.state.field_position
        ytg = self.state.yards_to_go
        score_diff = self._get_score_diff()
        quarter = self.state.quarter

        # ── Short yardage (1-3 to go): shift toward Heavy/Tight ──
        if ytg <= 3:
            base["heavy"] += 0.20
            base["tight"] += 0.10
            base["spread"] -= 0.20
            base["split"] -= 0.10

        # ── Long yardage (15+ to go): shift toward Spread ──
        if ytg >= 15:
            base["spread"] += 0.20
            base["heavy"] -= 0.15
            base["tight"] -= 0.05

        # ── Red zone (inside opponent 20): shift toward Heavy/Tight ──
        if fp >= 80:
            base["heavy"] += 0.15
            base["tight"] += 0.10
            base["spread"] -= 0.15
            base["split"] -= 0.10

        # ── Trailing 10+ in Q4: shift toward Spread ──
        if score_diff <= -10 and quarter >= 4:
            base["spread"] += 0.25
            base["heavy"] -= 0.15
            base["tight"] -= 0.10

        # ── Siege (own 1-10): shift toward Tight ──
        if fp <= 10:
            base["tight"] += 0.15
            base["spread"] -= 0.15

        # ── Weather adjustments ──
        # WEA-02: coaches tighten up as the ball and field get wetter, more so
        # in sleet or on a frozen field; strong wind pulls them off the spread.
        wet = self.weather_info.get("wet_play", 0.0)
        if self.weather == "sleet" or self.weather_info.get("frozen"):
            wet *= 1.4
        if wet > 0:
            base["heavy"] += 0.10 * wet
            base["tight"] += 0.06 * wet
            base["spread"] -= 0.12 * wet
            base["split"] -= 0.04 * wet
        wind = self.weather_info.get("wind_mph", 0.0)
        if wind >= 15:
            w = min(1.5, (wind - 10) / 15.0)
            base["spread"] -= 0.05 * w
            base["split"] += 0.05 * w

        # ── V2.7: Lead management formation shift ──
        lm_form = self._lead_management_modifiers()
        if lm_form:
            h_shift = lm_form.get("formation_heavy_shift", 0.0)
            if h_shift > 0.01:
                base["heavy"] += h_shift
                base["tight"] += h_shift * 0.5
                base["spread"] -= h_shift * 0.8
            elif h_shift < -0.01:
                base["spread"] += abs(h_shift) * 0.6
                base["heavy"] -= abs(h_shift) * 0.5

        # OC signature is applied after situational coaching but before
        # normalization. CCH-02 never changes the legal formation set.
        from .coach_tactics import apply_weight_bias
        tactics = self._current_oc_tactics()
        if tactics:
            base = apply_weight_bias(
                base, self._oc_bias("formation_bias"), tactics["authority"])

        # ── Normalize (floor at 0.01 to avoid zero weights) ──
        total = sum(max(0.01, v) for v in base.values())
        norm = {k: max(0.01, v) / total for k, v in base.items()}

        shells = list(norm.keys())
        weights = [norm[s] for s in shells]
        paired = self._live_paired_call()
        planned = paired["formation"] if paired else self._planned_choice("formation")
        formation = planned if base.get(planned, 0) > 0 else random.choices(shells, weights=weights, k=1)[0]
        self._record_oc_choice("formation", formation)
        return formation

    def select_play_family(self, formation: str = "split") -> PlayFamily:
        style = self._current_style()

        # ── Situational weight mode override ──
        weight_mode = self._resolve_weight_mode()
        if weight_mode == "siege":
            weights = dict(style.get("weights_siege", style["weights"]))
        elif weight_mode == "chase":
            weights = dict(style.get("weights_chase", style["weights"]))
        elif weight_mode == "attack":
            weights = dict(style.get("weights_attack", style["weights"]))
        else:
            weights = dict(style["weights"])

        down = self.state.down
        ytg = self.state.yards_to_go
        fp = self.state.field_position

        # ── V2.1: Deprecated territory_kick zeroed out ──
        weights["territory_kick"] = 0.0

        # ── Formation-First coherence adjustments ──
        # The formation selected pre-snap adjusts play family weights to
        # maintain schematic coherence (e.g. Heavy suppresses kick_pass).
        if formation == "heavy":
            weights["kick_pass"] = weights.get("kick_pass", 0.3) * 0.4
            weights["lateral_spread"] = weights.get("lateral_spread", 0.05) * 0.3
            weights["dive_option"] = weights.get("dive_option", 0.1) * 1.5
            weights["power"] = weights.get("power", 0.1) * 1.5
            weights["counter"] = weights.get("counter", 0.05) * 1.3
            weights["sweep_option"] = weights.get("sweep_option", 0.1) * 0.5
            weights["speed_option"] = weights.get("speed_option", 0.1) * 0.5
        elif formation == "spread":
            weights["kick_pass"] = weights.get("kick_pass", 0.3) * 1.6
            weights["lateral_spread"] = weights.get("lateral_spread", 0.05) * 1.4
            weights["speed_option"] = weights.get("speed_option", 0.1) * 1.3
            weights["sweep_option"] = weights.get("sweep_option", 0.1) * 1.2
            weights["dive_option"] = weights.get("dive_option", 0.1) * 0.5
            weights["power"] = weights.get("power", 0.1) * 0.5
        elif formation == "tight":
            weights["kick_pass"] = weights.get("kick_pass", 0.3) * 0.7
            weights["dive_option"] = weights.get("dive_option", 0.1) * 1.3
            weights["power"] = weights.get("power", 0.1) * 1.3
            weights["lateral_spread"] = weights.get("lateral_spread", 0.05) * 0.6
        # Split: no adjustments (baseline)

        # ── V2.1: Range-gating for kick families ──
        # Compute kicker range to determine if kicks are viable
        fg_distance = (100 - fp) + 10
        team = self.get_offensive_team()
        kicker_candidates = self._kicker_candidates(team)
        kicker = max(kicker_candidates, key=lambda p: p.kicking) if kicker_candidates else None
        kicker_skill = self._kick_skill(kicker.kicking) if kicker else 60

        _wx_shift = self._kick_range_shift()
        dk_comfort = 30 + (kicker_skill - 60) * 0.75 + _wx_shift
        pk_comfort = 45 + (kicker_skill - 60) * 0.9 + _wx_shift
        dk_success = self._drop_kick_success(fg_distance, kicker_skill)
        pk_success = self._place_kick_success(fg_distance, kicker_skill)

        # V2.6: Tight range-gating — comfortable range gets boosted,
        # stretch range is plausible, anything beyond is hard zero.
        # Max realistic DK attempt ~58 yards (95-skill elite).
        # Hard cutoff at 58 yards — no team should ever attempt beyond this.
        if fg_distance > 58:
            weights["snap_kick"] = 0.0
        # Same for field goals: beyond 54 yards the success model is 0.3% or
        # less, and beyond 65 the kick is impossible (a 72 yard attempt showed
        # up in the last seconds of a half).
        if fg_distance > V2_ENGINE_CONFIG.get("place_kick_max_distance", 54) + _wx_shift:
            weights["field_goal"] = 0.0
        elif fg_distance <= dk_comfort:
            weights["snap_kick"] = weights.get("snap_kick", 0.12) * 1.8
        elif fg_distance <= dk_comfort + 5:
            weights["snap_kick"] = weights.get("snap_kick", 0.12) * 1.0
        elif fg_distance <= dk_comfort + 10:
            weights["snap_kick"] = weights.get("snap_kick", 0.12) * 0.20
        else:
            weights["snap_kick"] = 0.0

        if fg_distance <= pk_comfort:
            weights["field_goal"] = weights.get("field_goal", 0.06) * 1.6
        elif fg_distance <= pk_comfort + 10:
            weights["field_goal"] = weights.get("field_goal", 0.06) * 1.2
        elif fg_distance <= pk_comfort + 20:
            weights["field_goal"] = weights.get("field_goal", 0.06) * 0.4
        else:
            weights["field_goal"] = weights.get("field_goal", 0.06) * 0.1

        # Punt: suppress from opponent territory
        if fp > 65:
            weights["punt"] = 0.0

        # ── V2.1: Scoring Gravity Zones ──
        if fp >= 85:
            # TD gravity: nearly zero kicks, strong run/kick_pass boost
            for rk in ("dive_option", "power", "sweep_option", "speed_option"):
                weights[rk] = weights.get(rk, 0.05) * 2.5
            weights["kick_pass"] = weights.get("kick_pass", 0.3) * 1.5
            weights["snap_kick"] = weights.get("snap_kick", 0.0) * 0.05
            weights["field_goal"] = weights.get("field_goal", 0.0) * 0.05
            weights["lateral_spread"] = weights.get("lateral_spread", 0.2) * 0.3
            weights["trick_play"] = weights.get("trick_play", 0.05) * 0.3
        elif fp >= 75:
            # Snapkick gravity: strongly boost snap kick, moderate FG
            weights["snap_kick"] = weights.get("snap_kick", 0.08) * 2.5
            weights["field_goal"] = weights.get("field_goal", 0.05) * 1.4
            weights["punt"] = 0.0
        elif fp >= 65:
            # FG gravity: boost FG and snap kick, suppress punt
            weights["field_goal"] = weights.get("field_goal", 0.05) * 1.5
            weights["snap_kick"] = weights.get("snap_kick", 0.08) * 2.0
            weights["punt"] = 0.0

        # ── OFF-PHIL-01: style identity settings ──
        # option_rate: option runs against downhill runs (0.4 is neutral).
        opt = self._style_knob("option_rate", 0.4)
        opt_mult = max(0.5, min(1.6, opt / 0.4))
        for rk in ("dive_option", "sweep_option", "speed_option"):
            weights[rk] = weights.get(rk, 0.0) * opt_mult
        # run_vs_lateral: how much of the ground game goes sideways in lateral
        # chains (0.5 is neutral).
        rvl = self._style_knob("run_vs_lateral", 0.5)
        weights["lateral_spread"] = weights.get("lateral_spread", 0.0) * max(0.3, min(1.6, (1.0 - rvl) / 0.5))
        # early_down_aggression: shots (trick plays, jet sweeps) on early downs.
        if down <= 2:
            eda = self._style_knob("early_down_aggression", 0.7)
            for rk in ("trick_play", "viper_jet"):
                weights[rk] = weights.get(rk, 0.0) * (0.3 + eda)
        # turnover_aversion: fewer risky throws and chains all game.
        ta = self._style_knob("turnover_aversion", 0.0)
        if ta > 0:
            weights["kick_pass"] = weights.get("kick_pass", 0.0) * (1.0 - 0.3 * ta)
            weights["lateral_spread"] = weights.get("lateral_spread", 0.0) * (1.0 - 0.5 * ta)
            weights["trick_play"] = weights.get("trick_play", 0.0) * (1.0 - 0.6 * ta)

        # ── COACH-FP-01: the head coach's own play calling leans ──
        run_f = self._fingerprint_factor("run_lean")
        for rk in ("dive_option", "power", "sweep_option", "speed_option", "counter", "draw"):
            weights[rk] = weights.get(rk, 0.0) * run_f
        weights["kick_pass"] = weights.get("kick_pass", 0.0) * self._fingerprint_factor("kick_pass_lean")
        weights["lateral_spread"] = weights.get("lateral_spread", 0.0) * self._fingerprint_factor("lateral_lean")

        # ── Lateral hard cap (4-6% of plays) ──
        weights["lateral_spread"] = min(weights.get("lateral_spread", 0.2), 0.08)

        # ── Down/YTG modifiers ──
        if ytg <= 3:
            weights["dive_option"] = weights.get("dive_option", 0.1) * 2.2
            weights["power"] = weights.get("power", 0.1) * 2.2
            weights["sweep_option"] = weights.get("sweep_option", 0.1) * 1.5
            weights["speed_option"] = weights.get("speed_option", 0.1) * 1.3
            weights["lateral_spread"] = weights.get("lateral_spread", 0.05) * 0.4
            weights["kick_pass"] = weights.get("kick_pass", 0.3) * 0.5
            weights["counter"] = weights.get("counter", 0.05) * 0.8
            weights["draw"] = weights.get("draw", 0.05) * 0.6
            weights["viper_jet"] = weights.get("viper_jet", 0.05) * 0.8
            weights["trick_play"] = weights.get("trick_play", 0.05) * 0.3
        elif ytg <= 10:
            weights["sweep_option"] = weights.get("sweep_option", 0.1) * 1.3
            weights["speed_option"] = weights.get("speed_option", 0.1) * 1.3
            weights["kick_pass"] = weights.get("kick_pass", 0.3) * 1.4
            weights["counter"] = weights.get("counter", 0.05) * 1.2
            weights["draw"] = weights.get("draw", 0.05) * 1.1
            weights["trick_play"] = weights.get("trick_play", 0.05) * 1.2
        else:
            weights["lateral_spread"] = weights.get("lateral_spread", 0.2) * 1.8
            weights["kick_pass"] = weights.get("kick_pass", 0.05) * 1.4
            weights["speed_option"] = weights.get("speed_option", 0.1) * 1.4
            weights["sweep_option"] = weights.get("sweep_option", 0.1) * 1.2
            weights["viper_jet"] = weights.get("viper_jet", 0.05) * 1.3
            weights["trick_play"] = weights.get("trick_play", 0.05) * 1.6
            weights["dive_option"] = weights.get("dive_option", 0.1) * 0.7
            weights["power"] = weights.get("power", 0.1) * 0.7

        # ── Downs 1-5: no kicking via play selection ──
        # Kicks belong on 6th down.  On downs 1-5 the offense should
        # always be advancing toward a 9-point touchdown.  Kicking
        # decisions on downs 4-6 are handled by select_kick_decision()
        # in the main simulate_play_core flow — not by random weight
        # selection.  Zero out all kick families here to prevent the
        # weighted random from ever selecting a kick before 6th down.
        #
        # Exception: absolute desperation clock (Q2/Q4 under 45 seconds)
        # when there literally isn't time to run more plays.
        quarter = self.state.quarter
        time_left = self.state.time_remaining
        desperation_clock = (quarter in (2, 4) and time_left <= 45)
        if down <= 5 and not desperation_clock:
            weights["field_goal"] = 0.0
            weights["snap_kick"] = 0.0
        # Punts come only from the kick decision (select_kick_decision):
        # on 6th down by the coach's choice, or as a quick kick
        # (punting.quick_kick_spot). Play calling never picks one.
        weights["punt"] = 0.0
        weights["territory_kick"] = 0.0

        # ── "2nd & Short" aggression ──
        if down == 2 and ytg < 5:
            weights["speed_option"] = weights.get("speed_option", 0.1) * 1.8
            weights["lateral_spread"] = weights.get("lateral_spread", 0.05) * 1.5
            weights["viper_jet"] = weights.get("viper_jet", 0.05) * 2.0
            weights["trick_play"] = weights.get("trick_play", 0.05) * 1.8
            weights["kick_pass"] = weights.get("kick_pass", 0.3) * 1.5
            weights["sweep_option"] = weights.get("sweep_option", 0.1) * 1.4
            weights["dive_option"] = weights.get("dive_option", 0.1) * 0.5
            weights["power"] = weights.get("power", 0.1) * 0.5

        # ── Scoring gravity zones ──
        if fp >= 85:
            # Deep red zone: TD hunting — boost all run families, suppress passing
            for rk in ("dive_option", "power", "sweep_option", "speed_option"):
                weights[rk] = weights.get(rk, 0.05) * 2.5
            weights["kick_pass"] = weights.get("kick_pass", 0.05) * 1.5
            weights["lateral_spread"] = weights.get("lateral_spread", 0.2) * 0.3
            weights["trick_play"] = weights.get("trick_play", 0.05) * 0.3
            weights["territory_kick"] = 0.0
        elif fp >= 75:
            # Snap kick prime zone — runs stay strong, kick_pass drops
            for rk in ("dive_option", "power", "sweep_option", "speed_option"):
                weights[rk] = weights.get(rk, 0.05) * 1.8
            weights["kick_pass"] = weights.get("kick_pass", 0.05) * 0.8
            weights["territory_kick"] = 0.0
        elif fp >= 65:
            # FG/snap kick range — balanced but territory_kick suppressed
            weights["territory_kick"] = 0.0

        if down >= 5 and ytg >= 10:
            weights["lateral_spread"] = weights.get("lateral_spread", 0.2) * 1.5
            weights["kick_pass"] = weights.get("kick_pass", 0.05) * 1.3
            weights["speed_option"] = weights.get("speed_option", 0.1) * 1.3
            weights["viper_jet"] = weights.get("viper_jet", 0.05) * 1.3
            # Late downs + long yardage: boost kicks as cheap-points option
            weights["snap_kick"] = weights.get("snap_kick", 0.0) * 1.5
            weights["field_goal"] = weights.get("field_goal", 0.0) * 1.5

        score_diff = self._get_score_diff()
        quarter = self.state.quarter
        time_left = self.state.time_remaining
        if quarter >= 3 and score_diff > 10:
            weights["dive_option"] = weights.get("dive_option", 0.1) * 1.6
            weights["power"] = weights.get("power", 0.1) * 1.4
            weights["sweep_option"] = weights.get("sweep_option", 0.1) * 1.2
            weights["lateral_spread"] = weights.get("lateral_spread", 0.05) * 0.5
            weights["draw"] = weights.get("draw", 0.05) * 0.6
            weights["trick_play"] = weights.get("trick_play", 0.05) * 0.3
        elif quarter == 4 and time_left <= 300 and score_diff < -7:
            weights["speed_option"] = weights.get("speed_option", 0.1) * 1.5
            weights["lateral_spread"] = weights.get("lateral_spread", 0.05) * 1.6
            weights["kick_pass"] = weights.get("kick_pass", 0.3) * 1.5
            weights["viper_jet"] = weights.get("viper_jet", 0.05) * 1.4
            weights["trick_play"] = weights.get("trick_play", 0.05) * 1.8
            weights["dive_option"] = weights.get("dive_option", 0.1) * 0.5
            weights["power"] = weights.get("power", 0.1) * 0.5

        # ── OFF-PHIL-01: target run shares ──
        # red_zone_run_pct inside the 20 and early_down_run_rate on downs 1
        # and 2 set the share of non-kick plays that are runs. The clock
        # drills below still override them late in a half.
        target = None
        if fp >= 80:
            target = self._current_style().get("red_zone_run_pct")
        elif down <= 2:
            target = self._current_style().get("early_down_run_rate")
        if target:
            run_keys = ("dive_option", "power", "sweep_option", "speed_option",
                        "counter", "draw", "viper_jet")
            other_keys = ("kick_pass", "lateral_spread", "trick_play")
            run_w = sum(weights.get(k, 0.0) for k in run_keys)
            oth_w = sum(weights.get(k, 0.0) for k in other_keys)
            if run_w > 0 and oth_w > 0:
                total = run_w + oth_w
                rs, os_ = target * total / run_w, (1.0 - target) * total / oth_w
                for k in run_keys:
                    weights[k] = weights.get(k, 0.0) * rs
                for k in other_keys:
                    weights[k] = weights.get(k, 0.0) * os_

        # ── 3-minute warning drill play selection ──
        if (quarter in (2, 4) and time_left < 180):
            if score_diff < 0:
                # Trailing: suppress all kicks except desperation FG
                weights["kick_pass"] = weights.get("kick_pass", 0.3) * 2.0
                weights["lateral_spread"] = weights.get("lateral_spread", 0.05) * 1.5
                weights["speed_option"] = weights.get("speed_option", 0.1) * 1.3
                weights["snap_kick"] = weights.get("snap_kick", 0.0) * 0.2
                weights["punt"] = 0.0
                weights["dive_option"] = weights.get("dive_option", 0.1) * 0.5
                weights["power"] = weights.get("power", 0.1) * 0.4
            elif score_diff > 0:
                # Leading: conservative, burn clock, boost FG for safe points
                weights["dive_option"] = weights.get("dive_option", 0.1) * 2.0
                weights["power"] = weights.get("power", 0.1) * 1.5
                weights["field_goal"] = weights.get("field_goal", 0.0) * 1.5
                weights["lateral_spread"] = weights.get("lateral_spread", 0.05) * 0.3
                weights["kick_pass"] = weights.get("kick_pass", 0.3) * 0.4
                weights["trick_play"] = weights.get("trick_play", 0.05) * 0.2

        # ── V2.3: INT Awareness — bonus possession risk management ──
        # Interceptions gift the opponent a bonus drive. When leading,
        # coaches suppress high-INT-risk plays (kick pass, laterals).
        # When trailing, the risk is accepted — you need points.
        # The suppression scales with lead size, quarter, and coaching
        # personality (risk_tolerance, aggression).
        if quarter >= 3 and score_diff > 0:
            # Leading in 2nd half: protect the lead
            # Stronger suppression the bigger the lead and later the game
            lead_factor = min(1.0, score_diff / 20.0)  # 0-1 scale (20+ pts = max)
            time_pressure = 1.0 - (time_left / 600.0)  # 0=start of quarter, 1=end
            int_caution = 0.3 + 0.5 * lead_factor + 0.2 * time_pressure  # 0.3-1.0

            # Coaching personality modulates: risk-tolerant coaches suppress less
            off_mods_int = self._coaching_mods()
            risk_tol = off_mods_int.get("personality_factors", {}).get("risk_tolerance", 1.0)
            # risk_tol > 1.0 = risk-seeking → less suppression
            # risk_tol < 1.0 = risk-averse → more suppression
            int_caution = int_caution / max(0.5, risk_tol)
            int_caution = min(1.0, int_caution)

            # Suppress kick pass and lateral (INT-prone plays)
            kp_suppress = max(0.15, 1.0 - int_caution * 0.6)  # floor at 15% of normal
            lat_suppress = max(0.10, 1.0 - int_caution * 0.7)  # laterals suppressed harder
            weights["kick_pass"] = weights.get("kick_pass", 0.3) * kp_suppress
            weights["lateral_spread"] = weights.get("lateral_spread", 0.05) * lat_suppress
            # Boost safe run plays to compensate
            run_boost = 1.0 + int_caution * 0.4
            weights["dive_option"] = weights.get("dive_option", 0.1) * run_boost
            weights["power"] = weights.get("power", 0.1) * run_boost

        # ── V2.7: Lead management countermeasure modifiers ──
        # Applies the coach's countermeasure profile (Avalanche, Thermostat,
        # Vault, Counterpunch, Slow Drip) as weight multipliers.  Active when
        # leading OR trailing, scaled by the coach's sensitivity ramp.
        lm = self._lead_management_modifiers()
        if lm:
            for rk in ("dive_option", "power", "sweep_option", "speed_option"):
                weights[rk] = weights.get(rk, 0.05) * max(0.3, lm["run_weight_mult"])
            weights["kick_pass"] = weights.get("kick_pass", 0.3) * max(0.3, lm["kick_pass_weight_mult"])
            weights["lateral_spread"] = weights.get("lateral_spread", 0.05) * max(0.2, lm["lateral_weight_mult"])
            weights["trick_play"] = weights.get("trick_play", 0.05) * max(0.2, lm["trick_weight_mult"])
            weights["snap_kick"] = weights.get("snap_kick", 0.08) * max(0.3, lm["snap_kick_weight_mult"])
            weights["field_goal"] = weights.get("field_goal", 0.06) * max(0.3, lm["field_goal_weight_mult"])

            # TD suppression: in red zone when leading, shift weight from TDs to kicks
            if lm["td_suppression"] > 0.05 and fp >= 80:
                suppress = lm["td_suppression"]
                for rk in ("dive_option", "power", "sweep_option", "speed_option", "kick_pass"):
                    weights[rk] = weights.get(rk, 0.05) * max(0.3, 1.0 - suppress * 0.5)
                weights["snap_kick"] = weights.get("snap_kick", 0.08) * (1.0 + suppress * 1.5)
                weights["field_goal"] = weights.get("field_goal", 0.06) * (1.0 + suppress * 1.5)

        # ── V2.8: Clock-run mode ──
        # When leading in Q4, grind the clock with run-heavy play calling.
        # Turnovers here are catastrophic — suppress risky plays aggressively.
        # Coach clock_management skill scales it.
        if (quarter == 4 and score_diff > 0 and time_left > 60):
            off_mods_cr = self._coaching_mods()
            clock_mgmt = off_mods_cr.get("clock_management", 0.5)
            # Scale: low clock_mgmt → modest changes, high → very conservative
            cr_intensity = 0.30 + 0.70 * clock_mgmt  # 0.30 to 1.0

            # Boost run plays (clock keeps running on ground plays)
            for rk in ("dive_option", "power", "sweep_option", "counter", "draw"):
                weights[rk] = weights.get(rk, 0.05) * (1.0 + 0.60 * cr_intensity)
            # Suppress risky plays
            weights["kick_pass"] = weights.get("kick_pass", 0.3) * max(0.25, 1.0 - 0.50 * cr_intensity)
            weights["lateral_spread"] = weights.get("lateral_spread", 0.05) * max(0.20, 1.0 - 0.40 * cr_intensity)
            weights["trick_play"] = weights.get("trick_play", 0.05) * max(0.15, 1.0 - 0.60 * cr_intensity)
            # Keep punt weight normal — punting for field position is fine
            # Keep snap_kick/field_goal — safe points are good

        # ── Blowout clock-chew mode ──
        # When the leading team is in blowout territory, the coaching goal
        # shifts entirely to running the clock out.  Heavy run game, suppress
        # anything risky, take safe points if available.  This applies in any
        # quarter once _is_blowout() is true — not just Q4.
        if self._is_blowout() and score_diff > 0:
            # Run-heavy: dives/power dominate, everything else suppressed
            for rk in ("dive_option", "power", "counter", "draw"):
                weights[rk] = weights.get(rk, 0.05) * 2.0
            weights["sweep_option"] = weights.get("sweep_option", 0.05) * 1.4
            weights["speed_option"] = weights.get("speed_option", 0.05) * 1.2
            # Kill risky/aggressive plays — no reason to gamble with a huge lead
            weights["kick_pass"] = weights.get("kick_pass", 0.3) * 0.20
            weights["lateral_spread"] = weights.get("lateral_spread", 0.05) * 0.10
            weights["trick_play"] = weights.get("trick_play", 0.05) * 0.05
            weights["viper_jet"] = weights.get("viper_jet", 0.05) * 0.30
            # Kicks are fine — safe points that keep the clock moving
            weights["snap_kick"] = weights.get("snap_kick", 0.08) * 1.3
            weights["field_goal"] = weights.get("field_goal", 0.06) * 1.3

        style_name = self._current_style_name()
        self._apply_style_situational(weights, style_name, down, ytg, fp, score_diff, quarter, time_left)

        kp_weight = weights.get("kick_pass", 0.3)
        kp_bonus = style.get("kick_pass_bonus", 0.0)
        if kp_weight >= 0.10 or kp_bonus >= 0.06:
            spacing_factor = 1.0 + min(0.15, kp_weight * 0.5 + kp_bonus)
            weights["dive_option"] = weights.get("dive_option", 0.1) * spacing_factor
            weights["sweep_option"] = weights.get("sweep_option", 0.1) * spacing_factor
            weights["speed_option"] = weights.get("speed_option", 0.1) * spacing_factor
            weights["lateral_spread"] = weights.get("lateral_spread", 0.05) * (1.0 + min(0.10, kp_bonus * 0.8))

        # Re-enforce lateral hard cap after all modifiers
        weights["lateral_spread"] = min(weights.get("lateral_spread", 0.05), 0.08)

        # ── V2.2: Coaching personality modulates play family weights ──
        off_mods = self._coaching_mods()
        pf = off_mods.get("personality_factors", {})
        sub_fx = off_mods.get("sub_archetype_effects", {})
        trait_fx = off_mods.get("hidden_trait_effects", {})

        # Aggression → kick_pass weight
        agg = pf.get("aggression", 1.0)
        # Risk tolerance → trick_play weight
        risk = pf.get("risk_tolerance", 1.0)
        trick_mult = sub_fx.get("trick_play_weight_multiplier", 1.0) * trait_fx.get("trick_play_weight_multiplier", 1.0)
        weights["trick_play"] = weights.get("trick_play", 0.05) * min(1.4, risk * trick_mult)

        # Chaos appetite → lateral_spread weight
        chaos = pf.get("chaos_appetite", 1.0)
        lat_mult = trait_fx.get("lateral_weight_multiplier", 1.0)

        # Tempo preference → kick_pass boost (tempo coaches love the air game)
        tempo = pf.get("tempo_preference", 1.0)
        kp_sub = sub_fx.get("kick_pass_weight_multiplier", 1.0)
        kp_trait = trait_fx.get("kick_pass_weight_multiplier", 1.0)

        # Cap the combined coaching multiplier to prevent runaway stacking.
        # Previously: kick_pass *= agg * tempo * kp_sub * kp_trait (could reach 2.4+)
        # Now: combined product capped at 1.35
        kp_coaching_mult = min(1.35, agg * tempo * kp_sub * kp_trait)
        weights["kick_pass"] = weights.get("kick_pass", 0.05) * kp_coaching_mult

        # Cap lateral coaching multiplier at 1.30
        lat_coaching_mult = min(1.30, chaos * lat_mult)
        weights["lateral_spread"] = weights.get("lateral_spread", 0.2) * lat_coaching_mult

        # Variance tolerance → explosive play families (capped at 1.20)
        var_tol = min(1.20, pf.get("variance_tolerance", 1.0))
        for fam in ("speed_option", "viper_jet", "lateral_spread"):
            weights[fam] = weights.get(fam, 0.05) * var_tol

        # Punt hater / field position purist
        punt_mult = trait_fx.get("punt_weight_multiplier", 1.0)
        weights["territory_kick"] = weights.get("territory_kick", 0.05) * punt_mult

        # V2.3: Take points bias — coaching preference for kicking FGs
        # fg_conservative (1.25) = more FG attempts; fg_aggressive (0.75) = fewer
        # economist sub-archetype (1.15) also stacks
        tp_bias = trait_fx.get("take_points_bias", 1.0)
        tp_sub = sub_fx.get("take_points_bias", 1.0)
        fg_mult = tp_bias * tp_sub
        if fg_mult != 1.0:
            weights["field_goal"] = weights.get("field_goal", 0.06) * fg_mult
            weights["snap_kick"] = weights.get("snap_kick", 0.08) * fg_mult

        # V2.6: Hard snap kick range enforcement after all modifiers.
        # Any code above (boot_raid attack weights, take_points_bias, etc.)
        # may have re-added snap_kick weight — zero it out if out of range.
        if fg_distance > 58:
            weights["snap_kick"] = 0.0

        # V3.2: Final down-gate enforcement after ALL modifiers.
        # No downstream code (lead management, style situational, etc.)
        # should override the fundamental rule: kicks on 6th down only.
        if down <= 5 and not desperation_clock:
            weights["snap_kick"] = 0.0
            weights["field_goal"] = 0.0
        weights["punt"] = 0.0
        weights["territory_kick"] = 0.0  # deprecated family, resolves to a punt

        # OC preference is a bounded change in choices only. Apply AFTER
        # all down, field position and range gates; a zero stays zero.
        from .coach_tactics import apply_weight_bias
        tactics = self._current_oc_tactics()
        if tactics:
            weights = apply_weight_bias(
                weights, self._oc_bias("family_bias"), tactics["authority"])

        weights = self._program_choice_bias(self.state.possession, "offense", weights)
        families = list(PlayFamily)
        hard_zero = set()
        # Kick families the gates above zeroed stay at zero. The 0.001 floor
        # below exists for play variety and must not revive a field goal or
        # punt on an early down (it produced 2nd down field goals, punts, and
        # a 109 yard field goal attempt from a team's own 1).
        for fam in (PlayFamily.SNAP_KICK, PlayFamily.FIELD_GOAL,
                    PlayFamily.PUNT, PlayFamily.TERRITORY_KICK):
            if weights.get(fam.value, 0.0) <= 0.0:
                hard_zero.add(fam)
        hard_zero.add(PlayFamily.KNEEL)

        w = []
        for f in families:
            if f in hard_zero:
                w.append(0.0)
            else:
                w.append(max(0.001, weights.get(f.value, 0.0)))
        planned = self._planned_choice("family")
        if not planned and self._live_paired_call():
            planned = self._paired_action("family", {f.value: weights.get(f.value, 0)
                                                     for f in families if f not in hard_zero})
        if planned and weights.get(planned, 0) > 0 and PlayFamily(planned) not in hard_zero:
            family = PlayFamily(planned)
        else:
            family = random.choices(families, weights=w)[0]
        self._record_oc_choice("family", family.value)
        return family

    def _current_style(self) -> Dict:
        if self.state.possession == "home":
            return self.home_style
        return self.away_style

    def _style_knob(self, key: str, default: float) -> float:
        """A setting from the offense's style (OFF-PHIL-01), moved by the head
        coach's decision fingerprint (COACH-FP-01). Styles that don't set it
        get the default, which reproduces the shared behavior."""
        v = self._current_style().get(key, default)
        v = default if v is None else v
        shift = _FINGERPRINT_SHIFTS.get(key)
        if shift:
            slider, size = shift
            f = (self._coaching_mods() or {}).get("personality_factors", {}).get(slider)
            if f is not None:
                # f runs 0.75 to 1.25 around 1.0 (slider 0 to 100).
                v = v + (f - 1.0) * 2.0 * size
        return v

    def _fingerprint_factor(self, slider: str) -> float:
        """The head coach's slider as a 0.75 to 1.25 factor (1.0 is average)."""
        return (self._coaching_mods() or {}).get("personality_factors", {}).get(slider, 1.0)

    def _current_style_name(self) -> str:
        if self.state.possession == "home":
            return self.home_team.offense_style
        return self.away_team.offense_style

    def _def_sig(self, key: str) -> float:
        """DEF-12: the defense on the field's signature effect for key."""
        return DEFENSE_SIGNATURES.get(self._current_defense_name(), {}).get(key, 1.0)

    def _current_defense(self) -> Dict:
        if self.state.possession == "home":
            return self.away_defense
        return self.home_defense

    def _defense_style_multiplier(self, play_family: PlayFamily) -> float:
        """One bounded scheme matchup effect, applied once per non-kicking play.

        OFFENSE_VS_DEFENSE_MATCHUP expresses the broad scheme matchup;
        play_family_modifiers expresses the specific play's vulnerability.
        Blend their deviations rather than multiplying the full table entries
        (which would compound existing formation, personnel and DC effects).
        Below 1.0 favors the defense; above 1.0 favors the offense.
        """
        if not V2_ENGINE_CONFIG.get("defense_scheme_effects_enabled", True):
            return 1.0
        offense = self._current_style_name()
        defense_name = (self.away_team.defense_style if self.state.possession == "home"
                        else self.home_team.defense_style)
        defense = self._current_defense()
        matchup = OFFENSE_VS_DEFENSE_MATCHUP.get((offense, defense_name), 1.0)
        family = defense.get("play_family_modifiers", {}).get(play_family.value, 1.0)
        if V2_ENGINE_CONFIG.get("defense_scheme_centered", True):
            # Measure each scheme against the league's schemes, not against
            # 1.0.  Every scheme's table averages below 1.0 (0.84 to 0.97), so
            # uncentered the effect cut about 4% from every play in the league.
            means = _defense_scheme_means()
            matchup -= means["matchup"] - 1.0
            family -= means["family"].get(play_family.value, 1.0) - 1.0
        # DEF-12: the family term carries the scheme's strengths and
        # weaknesses; it was weighted 0.35, which flattened every defense
        # toward the same one.
        effect = 1.0 + 0.50 * (matchup - 1.0) + V2_ENGINE_CONFIG.get("defense_family_weight", 0.6) * (family - 1.0)
        return max(0.72, min(1.25, effect))

    def _scheme_explosive_suppression(self) -> float:
        value = self._current_defense().get("explosive_suppression", 1.0)
        if V2_ENGINE_CONFIG.get("defense_scheme_centered", True):
            value /= _defense_scheme_means()["explosive"]
        return value

    def _scheme_kick_pass_coverage(self) -> float:
        value = self._current_defense().get("kick_pass_coverage", 0.0)
        if V2_ENGINE_CONFIG.get("defense_scheme_centered", True):
            value -= _defense_scheme_means()["coverage"]
        return value

    def _defense_read_yard_multiplier(self, family: PlayFamily) -> float:
        """A tactical read reduces gains without changing possession or down."""
        if (V2_ENGINE_CONFIG.get("defensive_reads_enabled", True)
                and self.get_defensive_read(family)):
            return 0.90
        return 1.0

    def _resolve_weight_mode(self) -> str:
        """Determine the active situational weight mode.

        Priority order: siege > chase > attack > base.
        Returns the mode name as a string: "siege", "chase", "attack", or "base".
        """
        style = self._current_style()
        fp = self.state.field_position
        score_diff = self._get_score_diff()
        quarter = self.state.quarter

        # Siege: pinned inside own 10 — survival mode
        if fp <= 10 and "weights_siege" in style:
            return "siege"

        # Chase: trailing 10+ in Q3/Q4 — desperation catch-up
        if quarter >= 3 and score_diff <= -10 and "weights_chase" in style:
            return "chase"

        # Attack: past field position threshold — scoring mode
        attack_threshold = style.get("weights_attack_threshold", 999)
        if fp >= attack_threshold and "weights_attack" in style:
            return "attack"

        return "base"

    def _formation_yard_modifier(self, play_family_value: str) -> float:
        """Return the formation-based yardage adjustment for a play family.

        Reads the current snap formation and returns a +/- yard modifier.
        """
        formation = getattr(self, '_current_formation', 'split')
        mods = FORMATION_MODIFIERS.get(formation, FORMATION_MODIFIERS["split"])

        key_map = {
            "dive_option": "dive_option_yards",
            "power": "power_yards",
            "counter": "counter_yards",
            "sweep_option": "sweep_option_yards",
            "speed_option": "speed_option_yards",
            "viper_jet": "viper_jet_yards",
            "lateral_spread": "lateral_yards",
        }
        mod_key = key_map.get(play_family_value)
        if mod_key:
            return mods.get(mod_key, 0.0)
        return 0.0

    def _formation_kick_pass_modifier(self, subfamily: "KickPassSubFamily") -> float:
        """Return formation-based completion probability adjustment for a kick pass sub-family."""
        formation = getattr(self, '_current_formation', 'split')
        mods = FORMATION_MODIFIERS.get(formation, FORMATION_MODIFIERS["split"])

        key_map = {
            KickPassSubFamily.QUICK_KICK: "quick_kick_completion",
            KickPassSubFamily.TERRITORY: "territory_completion",
            KickPassSubFamily.BOMB: "bomb_completion",
            KickPassSubFamily.KICK_LATERAL: "quick_kick_completion",  # Uses QK rates
        }
        return mods.get(key_map.get(subfamily, ""), 0.0)

    def _formation_sack_modifier(self) -> float:
        """Return formation-based sack rate adjustment."""
        formation = getattr(self, '_current_formation', 'split')
        mods = FORMATION_MODIFIERS.get(formation, FORMATION_MODIFIERS["split"])
        return mods.get("sack_modifier", 0.0)

    def _formation_defense_multiplier(self) -> float:
        """Return the formation × defense style yard multiplier.

        Stacks multiplicatively with OFFENSE_VS_DEFENSE_MATCHUP.
        The DC can partially negate this with a correct formation read.
        """
        formation = getattr(self, '_current_formation', 'split')
        defense_style = self._current_defense().get("label", "").lower().replace(" ", "_")
        # Try the current 8-scheme names
        if self.state.possession == "home":
            def_style_name = self.away_team.defense_style
        else:
            def_style_name = self.home_team.defense_style

        base_mult = FORMATION_VS_DEFENSE.get((formation, def_style_name), 1.0)

        # ── DC formation read — instincts-based partial correction ──
        dc_gp = self._def_dc_gameplan()
        instincts_factor = dc_gp.get("instincts_factor", 0.5)
        read_chance = 0.40 + instincts_factor * 0.35  # 40% to 75%

        # Ghost special case: harder to read
        style_name = self._current_style_name()
        if style_name == "ghost":
            read_chance -= 0.10

        read_chance = max(0.20, min(0.80, read_chance))

        if random.random() < read_chance:
            # DC reads formation correctly — partially negate formation advantage
            adjustment = 1.0 + (base_mult - 1.0) * 0.5  # halfway to neutral; no sign reversal
            return adjustment
        else:
            # DC doesn't read it — full formation advantage
            return base_mult

    def _select_kick_pass_subfamily(self, kicker) -> "KickPassSubFamily":
        """Select kick pass sub-family based on style philosophy + game state.

        The style provides base tendency weights.  Game state (field position,
        down/YTG, score differential) and the kicker's physical limits shift
        the weights so the sub-family selection is both schematic and adaptive.
        """
        style = self._current_style()

        # ── Situational kick_pass_weights override ──
        weight_mode = self._resolve_weight_mode()
        if weight_mode == "siege":
            base = dict(style.get("kick_pass_weights_siege", style.get("kick_pass_weights", DEFAULT_KICK_PASS_WEIGHTS)))
        elif weight_mode == "chase":
            base = dict(style.get("kick_pass_weights_chase", style.get("kick_pass_weights", DEFAULT_KICK_PASS_WEIGHTS)))
        elif weight_mode == "attack":
            base = dict(style.get("kick_pass_weights_attack", style.get("kick_pass_weights", DEFAULT_KICK_PASS_WEIGHTS)))
        else:
            base = dict(style.get("kick_pass_weights", DEFAULT_KICK_PASS_WEIGHTS))
        fp = self.state.field_position
        down = self.state.down
        ytg = self.state.yards_to_go

        # ── Field position gates ──
        # Deep in own territory: suppress Bombs (not enough room to develop)
        if fp <= 30:
            base["bomb"] *= 0.30
            base["quick_kick"] *= 1.20
        # Midfield: prime Bomb territory
        elif 40 <= fp <= 65:
            base["bomb"] *= 1.40
        # Red zone: short, high-percentage kicks
        if fp >= 80:
            base["quick_kick"] *= 1.50
            base["bomb"] *= 0.10
            base["territory"] *= 0.60

        # ── Down / yards-to-go ──
        if down >= 4:
            if ytg >= 15:
                # Need chunk yards — Territory or Bomb
                base["territory"] *= 1.30
                base["bomb"] *= 1.50
                base["quick_kick"] *= 0.50
            elif ytg <= 5:
                # Short conversion — Quick Kick is ideal
                base["quick_kick"] *= 1.40
                base["bomb"] *= 0.40

        # ── Score differential ──
        score_diff = self._get_score_diff()
        if score_diff <= -14:
            # Trailing big — need explosives
            base["bomb"] *= 1.60
            base["quick_kick"] *= 0.70
        elif score_diff >= 14:
            # Leading big — protect the ball
            base["bomb"] *= 0.30
            base["quick_kick"] *= 1.30

        # ── Kicker physical gate ──
        # Weak-legged kickers can't throw Bombs effectively.
        kick_power = _old(getattr(kicker, 'kick_power', 35))
        if kick_power < 70:
            power_gate = (kick_power / 70.0) ** 2
            base["bomb"] *= power_gate
        # WEA-02: into the wind or in the rain, coaches call fewer bombs and
        # more quick kicks; a strong wind at their backs invites the bomb.
        _tail = self._tailwind()
        _wet = self.weather_info.get("wet_play", 0.0)
        _cross = self.weather_info.get("wind_cross", 0.0)
        base["bomb"] *= max(0.35, 1.0 - 0.25 * _wet - 0.02 * max(0.0, -_tail - 5)
                            - 0.012 * max(0.0, _cross - 8) + 0.015 * max(0.0, _tail - 8))
        if "quick_kick" in base:
            base["quick_kick"] *= 1.0 + 0.15 * _wet + 0.01 * max(0.0, -_tail - 5)

        # ── Style-specific sub-family overrides ──
        style_name = self._current_style_name()
        if style_name == "ground_control":
            # Play-action quick kick off heavy run looks
            base["quick_kick"] *= 1.80
            base["bomb"] *= 0.20
            base["kick_lateral"] *= 0.10
        elif style_name == "boot_raid":
            # In Launch Pad range, lean Territory; outside, Quick Kick
            if 55 <= fp <= 75:
                base["territory"] *= 1.60
            else:
                base["quick_kick"] *= 1.30
        elif style_name == "chain_gang":
            # Force Kick-Lateral as dominant sub-family
            base["kick_lateral"] *= 2.50
        elif style_name == "ghost":
            # Early downs: misdirection Bomb; late downs: safe Quick Kick
            if down <= 3:
                base["bomb"] *= 1.50
            else:
                base["quick_kick"] *= 1.40

        # ── DC adaptation suppression ──
        dc_gp = self._def_dc_gameplan()
        for sf_key in ("quick_kick", "territory", "bomb", "kick_lateral"):
            dc_supp = dc_gp.get(sf_key, 1.0)
            if dc_supp < 1.0:
                base[sf_key] *= dc_supp

        # OC's favored kick-pass *type* shifts choice, not completion rate.
        from .coach_tactics import apply_weight_bias
        tactics = self._current_oc_tactics()
        if tactics:
            base = apply_weight_bias(
                base, self._oc_bias("kick_pass_bias"), tactics["authority"])

        # Normalize and select
        subfamilies = [
            KickPassSubFamily.QUICK_KICK,
            KickPassSubFamily.TERRITORY,
            KickPassSubFamily.BOMB,
            KickPassSubFamily.KICK_LATERAL,
        ]
        weights = [max(0.01, base[sf.value]) for sf in subfamilies]
        planned = self._planned_choice("kick_pass")
        if not planned:
            planned = self._paired_action("kick_pass", base)
        chosen = (KickPassSubFamily(planned) if base.get(planned, 0) > 0
                  else random.choices(subfamilies, weights=weights, k=1)[0])
        self._record_oc_choice("kick_pass", chosen.value)
        self._paired_pace(PlayFamily.KICK_PASS, chosen.value)
        return chosen

    def _apply_style_situational(self, weights: Dict, style_name: str, down: int, ytg: int, fp: int, score_diff: int, quarter: int, time_left: int):
        if style_name == "ground_control":
            if down <= 3:
                weights["dive_option"] = weights.get("dive_option", 0.1) * 1.3
                weights["power"] = weights.get("power", 0.1) * 1.3
            if fp >= 80:
                weights["dive_option"] = weights.get("dive_option", 0.1) * 1.4
                weights["power"] = weights.get("power", 0.1) * 1.4
                weights["lateral_spread"] = weights.get("lateral_spread", 0.2) * 0.3

        elif style_name == "boot_raid":
            launch_pad = self._current_style().get("launch_pad_threshold", 55)
            if fp >= launch_pad and fp < 85:
                attack_weights = self._current_style().get("weights_attack", {})
                for k, v in attack_weights.items():
                    weights[k] = v
                # Re-apply kick gate: attack weights must not override the
                # downs 1-5 kick suppression.  Kicks belong on 6th down.
                if down <= 5:
                    desperation = (quarter in (2, 4) and time_left <= 45)
                    if not desperation:
                        weights["snap_kick"] = 0.0
                        weights["field_goal"] = 0.0
                        weights["punt"] = 0.0
            elif fp < 40:
                weights["dive_option"] = weights.get("dive_option", 0.1) * 1.3
                weights["power"] = weights.get("power", 0.1) * 1.2

        elif style_name == "ball_control":
            if quarter >= 3 and score_diff > 0:
                weights["dive_option"] = weights.get("dive_option", 0.1) * 1.5
                weights["power"] = weights.get("power", 0.1) * 1.5
                weights["sweep_option"] = weights.get("sweep_option", 0.1) * 1.3
                weights["lateral_spread"] = weights.get("lateral_spread", 0.2) * 0.3
                weights["viper_jet"] = weights.get("viper_jet", 0.05) * 0.3

        elif style_name == "ghost":
            weights["counter"] = weights.get("counter", 0.05) * 1.4
            weights["viper_jet"] = weights.get("viper_jet", 0.05) * 1.3
            if down <= 2:
                weights["draw"] = weights.get("draw", 0.05) * 1.5

        elif style_name == "stampede":
            fatigue_bonus = self._current_style().get("fatigue_exploit_bonus", 0.10)
            if quarter >= 3:
                weights["sweep_option"] = weights.get("sweep_option", 0.1) * (1.3 + fatigue_bonus)
                weights["speed_option"] = weights.get("speed_option", 0.1) * (1.3 + fatigue_bonus)
                weights["counter"] = weights.get("counter", 0.05) * (1.2 + fatigue_bonus)
                weights["viper_jet"] = weights.get("viper_jet", 0.05) * 1.2
            if down <= 2:
                weights["speed_option"] = weights.get("speed_option", 0.1) * 1.3
                weights["sweep_option"] = weights.get("sweep_option", 0.1) * 1.3
            if fp >= 80:
                weights["speed_option"] = weights.get("speed_option", 0.1) * 1.4
                weights["sweep_option"] = weights.get("sweep_option", 0.1) * 1.4
                weights["counter"] = weights.get("counter", 0.05) * 1.3

        elif style_name == "chain_gang":
            weights["lateral_spread"] = weights.get("lateral_spread", 0.2) * 1.3
            weights["viper_jet"] = weights.get("viper_jet", 0.05) * 1.4
            if quarter == 4 and abs(score_diff) <= 7:
                weights["lateral_spread"] = weights.get("lateral_spread", 0.2) * 1.5
            # V2.3: Style-specific INT protection — chain_gang is inherently
            # lateral-heavy. When leading in 2H, auto-protect by suppressing
            # the lateral boost and shifting to safer run-based options.
            if quarter >= 3 and score_diff > 7:
                weights["lateral_spread"] = weights.get("lateral_spread", 0.2) * 0.5
                weights["kick_pass"] = weights.get("kick_pass", 0.3) * 0.7
                weights["power"] = weights.get("power", 0.1) * 1.4
                weights["dive_option"] = weights.get("dive_option", 0.1) * 1.3

        elif style_name == "lateral_spread":
            # V2.3: Style-specific INT protection — lateral_spread is the most
            # INT-prone style. When leading comfortably in 2H, trade lateral
            # chaos for safer options to protect the lead.
            if quarter >= 3 and score_diff > 7:
                weights["lateral_spread"] = weights.get("lateral_spread", 0.3) * 0.4
                weights["kick_pass"] = weights.get("kick_pass", 0.28) * 0.6
                weights["dive_option"] = weights.get("dive_option", 0.02) * 3.0
                weights["power"] = weights.get("power", 0.02) * 3.0
                weights["sweep_option"] = weights.get("sweep_option", 0.03) * 2.0

        elif style_name == "slick_n_slide":
            rkpo = self._current_style().get("rkpo_rate", 0.30)
            if down <= 3 and ytg >= 5:
                weights["kick_pass"] = weights.get("kick_pass", 0.24) * (1.0 + rkpo)
                weights["dive_option"] = weights.get("dive_option", 0.12) * 1.2
            if down <= 2:
                weights["counter"] = weights.get("counter", 0.07) * 1.4
                weights["power"] = weights.get("power", 0.08) * 1.3
            if fp >= 70:
                weights["dive_option"] = weights.get("dive_option", 0.12) * 1.4
                weights["speed_option"] = weights.get("speed_option", 0.08) * 1.3
                weights["sweep_option"] = weights.get("sweep_option", 0.08) * 1.3
                weights["kick_pass"] = weights.get("kick_pass", 0.24) * 1.2

        elif style_name == "east_coast":
            # Rhythm passing: boost kick_pass on maintained drives
            possession_bonus = self._current_style().get("possession_drive_bonus", 0.08)
            if self.drive_play_count >= 6:
                # Long drive — possession bonus kicks in
                weights["kick_pass"] = weights.get("kick_pass", 0.28) * (1.0 + possession_bonus)
                weights["dive_option"] = weights.get("dive_option", 0.20) * 1.2
            # Short-yardage: East Coast runs behind the OL
            if ytg <= 3:
                weights["dive_option"] = weights.get("dive_option", 0.20) * 1.5
                weights["power"] = weights.get("power", 0.15) * 1.4
            # Clock management: leading in Q4 → burn clock with runs
            clock_burn = self._current_style().get("clock_burn_multiplier", 1.15)
            if quarter == 4 and score_diff > 0 and time_left <= 600:
                weights["dive_option"] = weights.get("dive_option", 0.20) * clock_burn
                weights["power"] = weights.get("power", 0.15) * clock_burn
                weights["kick_pass"] = weights.get("kick_pass", 0.28) * 0.7

        elif style_name == "shock_and_awe":
            # Garbage time amplifier: trailing 21+ → crank up bombs and tricks
            garbage_amp = self._current_style().get("garbage_time_amplifier", 1.2)
            if score_diff <= -21:
                weights["kick_pass"] = weights.get("kick_pass", 0.38) * garbage_amp
                weights["trick_play"] = weights.get("trick_play", 0.05) * garbage_amp
                weights["lateral_spread"] = weights.get("lateral_spread", 0.08) * garbage_amp
            # S&A never suppresses kick_pass when leading (volume_shooting)
            # — override the INT-caution block from base select_play_family
            if self._current_style().get("volume_shooting", False):
                if quarter >= 3 and score_diff > 0:
                    # Restore kick_pass weight that INT-caution suppressed
                    weights["kick_pass"] = weights.get("kick_pass", 0.38) * 1.5

    def calculate_block_probability(self, kick_type: str = "punt") -> float:
        """
        Calculate probability of blocked kick based on offensive style,
        defensive style, and both teams' ST schemes.
        """
        base_prob = BASE_BLOCK_PUNT if kick_type == "punt" else BASE_BLOCK_KICK

        # Offensive style modifier (kicking team protection)
        offense_style_name = self.home_team.offense_style if self.state.possession == "home" else self.away_team.offense_style
        offense_modifier = OFFENSE_BLOCK_MODIFIERS.get(offense_style_name, 1.0)

        # Defensive style modifier (rush team aggression)
        defense_style_name = self.away_team.defense_style if self.state.possession == "home" else self.home_team.defense_style
        defense_modifier = DEFENSE_BLOCK_MODIFIERS.get(defense_style_name, 1.0)

        # ST scheme modifier (rushing team's block specialization)
        rushing_st = self.away_st if self.state.possession == "home" else self.home_st
        st_modifier = rushing_st.get("block_rush_modifier", 1.0)

        block_prob = base_prob * offense_modifier * defense_modifier * st_modifier
        block_prob *= self._def_sig("kick_rush") ** 1.4

        return max(0.0, block_prob)

    def calculate_muff_probability(self, returner=None) -> float:
        """
        Calculate probability of muffed punt return based on defensive style,
        ST schemes, and returner's Keeper archetype.
        """
        # Kicking team's defensive style (their coverage quality)
        kicking_defense_name = self.home_team.defense_style if self.state.possession == "home" else self.away_team.defense_style
        coverage_modifier = DEFENSE_MUFF_MODIFIERS.get(kicking_defense_name, 1.0)

        # Kicking team's ST scheme (gunner quality)
        kicking_st = self.home_st if self.state.possession == "home" else self.away_st
        st_muff_bonus = kicking_st.get("muff_bonus", 1.0)

        # Receiving team's ST scheme (returner ball security)
        receiving_st = self.away_st if self.state.possession == "home" else self.home_st
        returner_muff_rate = receiving_st.get("returner_muff_rate", 1.0)

        # Returner's keeper archetype muff rate (sure_hands = 0.03, return = 0.15)
        receiving_team = self.get_defensive_team()
        keeper_muff_mod = 1.0
        if returner and returner.position == "Keeper" and returner.archetype != "none":
            arch_info = get_archetype_info(returner.archetype)
            # Lower muff_rate = safer hands. Normalize around 0.10 baseline
            arch_muff = arch_info.get("muff_rate", 0.10)
            keeper_muff_mod = arch_muff / 0.10  # sure_hands: 0.3, return: 1.5, tackle: 1.2

        muff_prob = BASE_MUFF_PUNT * coverage_modifier * st_muff_bonus * returner_muff_rate * keeper_muff_mod
        muff_prob *= 1.0 + 0.30 * self._st_return_factor(receiving_team)
        if returner:
            muff_prob *= 1.0 + max(0, 80 - returner.game_energy) / 160
        muff_prob *= self._ball_handling("muff_mult", "away" if self.state.possession == "home" else "home")

        receiving_side = "away" if self.state.possession == "home" else "home"
        recv_mods = self.home_coaching_mods if receiving_side == "home" else self.away_coaching_mods
        if recv_mods.get("hc_classification") == "disciplinarian":
            cls_fx = recv_mods.get("classification_effects", {})
            muff_prob *= cls_fx.get("muff_reduction", 1.0)

        return max(0.0, min(0.45, muff_prob))

    def get_defensive_read(self, play_family: PlayFamily) -> bool:
        """
        Determines if the defense successfully 'reads' the play.
        A successful read reduces play effectiveness.

        The read rate is built from:
        1. Base scheme read_success_rate
        2. Gameplan bias for specific play families
        3. Situational modifiers (red zone, short yardage, score, etc.)
        4. Personnel quality (weighted by scheme's personnel_weights)
        """
        defense = self._current_defense()
        base_read_rate = defense.get("read_success_rate", 0.35)

        # Gameplan bias for specific play families
        gameplan_bias = defense.get("gameplan_bias", {}).get(play_family.value, 0.0)

        # Coaching: Scheme Master gameplan adaptation — gameplan reads improve in 2nd half
        def_mods = self._def_coaching_mods()
        cls_effects = def_mods.get("classification_effects", {})
        if def_mods.get("hc_classification") == "scheme_master" and self.state.quarter >= 3:
            adapt = cls_effects.get("gameplan_adaptation_bonus", 0.0)
            gameplan_bias += adapt

        # V2.2: Adaptability personality boosts defensive reads in late game
        def_pf = def_mods.get("personality_factors", {})
        adapt_f = def_pf.get("adaptability", 1.0)
        stub_f = def_pf.get("stubbornness", 1.0)
        effective_adapt = adapt_f * (2.0 - stub_f)  # stubbornness counters adaptability
        if self.state.quarter >= 3:
            gameplan_bias *= effective_adapt

        # V2.2: Tactician sub-archetype: extra read bonus
        def_sub_fx = def_mods.get("sub_archetype_effects", {})
        tactician_bonus = def_sub_fx.get("defensive_read_bonus", 0.0)

        # Situational modifiers from scheme
        situational_boost = self._get_defense_situational_boost(defense)

        # Personnel quality boost — good defenders improve read rate
        personnel_boost = self._get_defense_personnel_boost(defense)

        # Coaching: instincts improve defensive reads
        instincts_factor = def_mods.get("instincts_factor", 0.0)
        coaching_read_boost = instincts_factor * 0.06 + tactician_bonus

        total_read_rate = base_read_rate + gameplan_bias + situational_boost + personnel_boost + coaching_read_boost
        # Reallocate a small, finite scouting focus toward the families the
        # DC practiced and away from the ones she deprioritized. No new
        # general-purpose read multiplier is stacked onto existing effects.
        call = self._active_dc_call()
        category = PLAY_FAMILY_TO_DC_TYPE.get(play_family)
        if call and category:
            from .coach_tactics import defensive_read_allocation
            total_read_rate += defensive_read_allocation(self._current_dc_tactics(), category)
            # Package-specific advantages now enter the resolved contest,
            # rather than stacking another scouting-read bonus.
        total_read_rate = max(0.10, min(0.65, total_read_rate))

        read = random.random() < total_read_rate
        counters = getattr(self, "_defense_read_counts", None)
        if counters is not None:
            side = "away" if self.state.possession == "home" else "home"
            counters[side]["attempts"] += 1
            counters[side]["reads"] += int(read)
        if call and category:
            counts = self._dc_tactics_usage[call["defending_side"]]
            attempts = counts["read_attempts"]
            successes = counts["read_successes"]
            attempts[category] = attempts.get(category, 0) + 1
            successes[category] = successes.get(category, 0) + int(read)
        return read

    def _get_defense_situational_boost(self, defense: Dict) -> float:
        """
        Returns a read rate adjustment based on game situation and scheme tendencies.
        Each scheme reacts differently to down/distance/score/field position.
        """
        sit = defense.get("situational", {})
        boost = 0.0

        fp = self.state.field_position
        down = self.state.down
        ytg = self.state.yards_to_go
        score_diff = self._get_score_diff()
        quarter = self.state.quarter

        # Red zone — defenses tighten
        if fp >= 80:
            boost += sit.get("red_zone_read_boost", 0.05)

        # Short yardage — some schemes excel, others struggle
        # modifier < 1.0 means the scheme is BETTER (reduces yards)
        # We convert to a read boost: lower modifier = higher read rate
        if ytg <= 3:
            short_mod = sit.get("short_yardage_modifier", 1.0)
            boost += (1.0 - short_mod) * 0.15  # e.g. 0.70 → +0.045 read rate

        # Long yardage — opposite dynamics
        elif ytg > 10:
            long_mod = sit.get("long_yardage_modifier", 1.0)
            boost += (1.0 - long_mod) * 0.10

        # Score-based aggression
        if quarter >= 3:
            if score_diff < -7:
                boost += sit.get("leading_conserve", 0.05)
            elif score_diff > 7:
                boost += sit.get("trailing_aggression", 0.05)

        def_mods = self._def_coaching_mods()
        if def_mods.get("hc_classification") == "gameday_manager":
            cls_fx = def_mods.get("classification_effects", {})
            boost *= (1.0 + cls_fx.get("situational_amplification", 0.0))

        return boost

    def _get_defense_personnel_boost(self, defense: Dict) -> float:
        """
        Returns a read rate boost based on how well the defensive personnel
        matches the scheme's needs. Each scheme weights different stats.

        A Blitz Pack needs speed and power. A Shadow needs awareness and agility.
        A Predator needs awareness and hands. Better personnel = better reads.
        """
        def_team = self.get_defensive_team()
        pw = defense.get("personnel_weights", {})
        if not pw:
            return 0.0

        # Average the weighted stats across starting defenders
        defenders = self._defense_players(def_team)

        total_score = 0.0
        for p in defenders:
            player_score = 0.0
            player_score += pw.get("tackling", 0.0) * p.tackling
            player_score += pw.get("speed", 0.0) * p.speed
            player_score += pw.get("awareness", 0.0) * getattr(p, 'awareness', 75)
            player_score += pw.get("agility", 0.0) * getattr(p, 'agility', 75)
            player_score += pw.get("power", 0.0) * getattr(p, 'power', 75)
            player_score += pw.get("hands", 0.0) * getattr(p, 'hands', 75)
            total_score += player_score

        avg_score = total_score / max(1, len(defenders))
        # Normalize: 75 is average (0 boost), 90+ is elite (+0.05), 60- is bad (-0.05)
        return (scale_rating(avg_score, "rescale_speed") - 75) / 300  # 15 point swing = ±0.05

    def _current_defense_name(self) -> str:
        """Returns the defense style name string for the team currently on defense."""
        if self.state.possession == "home":
            return self.away_team.defense_style
        return self.home_team.defense_style

    def _st_side(self, team):
        return "home" if team is self.home_team else "away"

    def _st_preferences(self, team):
        side = self._st_side(team)
        base = self._st_tactics[side]
        if not base:
            return base
        bias = self._program_choice_bias(side,"st")
        if not bias:
            return base
        return {**base, **{k:max(-.5,min(.5,base.get(k,0)+v)) for k,v in bias.items()}}

    def _st_count(self, side, key):
        counts = self._st_calls[side]
        counts[key] = counts.get(key, 0) + 1

    def _begin_st_event(self, kind, kicker):
        side = self.state.possession
        self._st_event = {"kind": kind, "kicking_side": side,
                          "kicker": player_label(kicker),
                          "start_field_position": self.state.field_position}
        self._st_count(side, kind + "_calls")

    def _finish_st_event(self, play):
        if not self._st_event:
            return
        event = self._st_event
        event.update(result=play.result, end_possession=self.state.possession,
                     end_field_position=self.state.field_position,
                     nullified=play.result == "penalty")
        self._st_count(event["kicking_side"], event["kind"] + ":" + play.result)
        play.special_teams_event = dict(event)
        self._st_event = None

    def _st_blocker(self, team):
        """Select one available specialist from this side's on-field defense."""
        unavailable = self._unavailable_in_game(team)
        candidates = [p for p in self._defense_players(team)
                      if p.name not in unavailable]
        if not candidates:
            candidates = [p for p in team.players if p.name not in unavailable]
        eligible = [p for p in candidates
                    if p.position in ("Defensive Line", "Keeper", "Wingback", "Viper")
                    or p.archetype == "diving_wing"]
        pool = eligible or candidates
        if not pool:
            return None
        weights = [(max(1.0, p.speed*.35 + p.tackling*.35 +
                       getattr(p, "awareness", 75)*.30)) *
                   (1.30 if p.archetype == "diving_wing" else 1.0) *
                   (1.10 if getattr(p, "game_st_role", "") == "STARTER" else 1.0) *
                   self.player_fatigue_modifier(p) for p in pool]
        blocker = random.choices(pool, weights=weights, k=1)[0]
        if self._st_event is not None:
            self._st_event["blocker"] = player_label(blocker)
        return blocker

    def _st_return_factor(self, team):
        return self._st_preferences(team).get("return_aggression", 0.0)

    def _kicking_team_st(self) -> Dict:
        """Returns the ST scheme dict for the team currently punting/kicking."""
        if self.state.possession == "home":
            return self.home_st
        return self.away_st

    def _returning_team_st(self) -> Dict:
        """Returns the ST scheme dict for the team receiving the punt/kick."""
        if self.state.possession == "home":
            return self.away_st
        return self.home_st

    def _defensive_fatigue_factor(self) -> float:
        """
        Returns defensive fatigue multiplier (>1.0 = tired defense, helps offense)
        Defensive style's fatigue_resistance slows down fatigue accumulation
        """
        # Base fatigue levels
        if self.drive_play_count >= 12:
            base_fatigue = 1.25
        elif self.drive_play_count >= 8:
            base_fatigue = 1.15
        elif self.drive_play_count >= 5:
            base_fatigue = 1.05
        else:
            base_fatigue = 1.0

        # DEFENSIVE SYSTEM: Apply defensive fatigue resistance
        defense = self._current_defense()
        fatigue_resistance = defense.get("fatigue_resistance", 0.0)

        # Coaching: rotations attribute adds extra fatigue resistance
        def_mods = self._def_coaching_mods()
        fatigue_resistance += def_mods.get("fatigue_resistance_mod", 0.0)

        # Fatigue resistance reduces the fatigue penalty
        # fatigue_resistance of 0.05 reduces fatigue bonus by 5%
        # fatigue_resistance of -0.05 INCREASES fatigue penalty by 5%
        adjusted_fatigue = 1.0 + (base_fatigue - 1.0) * (1.0 - fatigue_resistance)

        # V2.2: Opponent tempo pressure (offensive tempo pref → defense tires faster)
        off_mods = self._coaching_mods()
        off_pf = off_mods.get("personality_factors", {})
        tempo_pref = off_pf.get("tempo_preference", 1.0)
        if tempo_pref > 1.0:
            # A rotating defense keeps sending fresh bodies at the tempo.
            adjusted_fatigue *= 1.0 + (tempo_pref - 1.0) * 0.5 * (1.0 - max(0.0, fatigue_resistance))

        return max(1.0, adjusted_fatigue)

    def _red_zone_td_check(self, new_position: int, yards_gained: int, team: Team) -> bool:
        """TD check — contest-influenced goal-line scoring.

        TDs are earned by physically reaching field_position >= 100.
        Inside the 5-yard line (fp >= 95), there's a realistic chance
        of punching it in — the closer you are, the higher the chance.
        """
        if yards_gained < 1:
            return False
        # Ball crosses the goal line — automatic TD
        if new_position >= 100:
            return True
        if not V2_ENGINE_CONFIG.get("goal_line_bonus_td", True):
            return False
        # Goal-line situations — proximity increases TD probability
        if new_position >= 98:
            return random.random() < 0.55
        if new_position >= 96:
            return random.random() < 0.35
        if new_position >= 95:
            return random.random() < 0.20
        return False

    def _breakaway_check(self, yards_gained: int, team: Team, family=None) -> int:
        """Breakaway system — big gains can extend into huge plays.

        Requires 5+ yards to trigger. Base chance from EXPLOSIVE_CHANCE
        (per play family). Viperball is a chaotic sport with open-field
        action — breakaways of 70+ yards should be routine, with house
        calls a real possibility on any explosive play.
        """
        if yards_gained >= 5:
            # Use play-family explosive base from EXPLOSIVE_CHANCE
            base = EXPLOSIVE_CHANCE.get(family.value, 0.14) if family else 0.14
            speed_gap = (scale_rating(team.avg_speed, "rescale_breakaway") - V2_ENGINE_CONFIG.get("breakaway_speed_baseline", 85)) / 100
            def_fatigue_bonus = (self._defensive_fatigue_factor() - 1.0)
            breakaway_chance = base + speed_gap + def_fatigue_bonus
            # Bigger initial gains = more likely to break free.
            if yards_gained >= 10:
                breakaway_chance += 0.15
            elif yards_gained >= 7:
                breakaway_chance += 0.08

            # An elite anti-explosive scheme reduces the COMPLETE breakaway
            # chance, including the bonus for a gain of 7+ or 10+ yards.
            if V2_ENGINE_CONFIG.get("defense_scheme_effects_enabled", True):
                breakaway_chance *= self._scheme_explosive_suppression()
            call = self._active_dc_call()
            if call.get("package_id"):
                target = self._PACKAGE_EXPLOSIVE_DELTA.get(call["package_id"], 0.0)
                if call["package_id"] == "swarm_containment" and family and family.value in ("sweep_option","speed_option","viper_jet"):
                    target = -.35
                delta = target * call.get("package_strength", 0.0)
                breakaway_chance *= 1.0 + delta
                call["explosive_tactical_delta"] = delta
            breakaway_chance = max(0.0, min(0.85, breakaway_chance))

            if random.random() < breakaway_chance:
                # Explosive plays produce huge yardage — 70+ yard
                # breakaways are a signature of viperball's open-field chaos.
                # House calls (90+ yards) are a real possibility.
                if yards_gained >= 12:
                    extra = random.randint(40, 85)
                elif yards_gained >= 8:
                    extra = random.randint(25, 70)
                else:
                    extra = random.randint(15, 55)
                return yards_gained + extra
        return yards_gained

    def _run_fumble_check(self, family: PlayFamily, yards_gained: int, carrier=None) -> bool:
        config = RUN_PLAY_CONFIG.get(family, RUN_PLAY_CONFIG[PlayFamily.DIVE_OPTION])
        base_fumble = config['fumble_rate']

        if yards_gained <= 0:
            base_fumble += 0.012

        if carrier:
            ball_security = _old(getattr(carrier, 'hands', getattr(carrier, 'power', 35)))
            if ball_security >= 85:
                base_fumble *= 0.70
            elif ball_security < 60:
                base_fumble *= 1.15

        base_fumble *= self._ball_handling("fumble_mult")
        base_fumble *= self._def_sig("strip")

        if carrier and carrier.archetype != "none":
            arch_info = get_archetype_info(carrier.archetype)
            fumble_mod = arch_info.get("fumble_modifier", 1.0)
            if isinstance(fumble_mod, float) and fumble_mod != 1.0:
                base_fumble *= fumble_mod

        # Coaching: Disciplinarian reduces fumble rate
        off_mods = self._coaching_mods()
        if off_mods.get("hc_classification") == "disciplinarian":
            cls_fx = off_mods.get("classification_effects", {})
            base_fumble *= cls_fx.get("fumble_reduction", 1.0)

        # V2.2: Composure personality affects pressure fumbles
        off_pf = off_mods.get("personality_factors", {})
        comp_f = off_pf.get("composure_tendency", 1.0)
        # High composure (factor > 1.0) reduces fumbles; low increases
        base_fumble *= (2.0 - comp_f)  # comp=1.25 → 0.75x; comp=0.75 → 1.25x

        # V2.5: Turnover Machine defensive prestige — +3% fumble chance
        if (self.state.possession == "home" and self.away_turnover_machine) or \
           (self.state.possession == "away" and self.home_turnover_machine):
            base_fumble += 0.03

        return random.random() < base_fumble

    def _pick_returner(self, team):
        """ST starter-first-look returner — backups and depth players get the returns.

        ST starters are specifically chosen to be non-offensive-starters
        (via assign_game_roles), so this concentrates returns on depth
        players who earn their field time on special teams.
        """
        unavailable = self._unavailable_in_game(team)
        eligible = [p for p in team.players if p.position in
                    ("Halfback", "Wingback", "Slotback", "Viper", "Keeper")
                    and p.name not in unavailable]
        if not eligible:
            eligible = [p for p in team.players if p.position not in ("Offensive Line", "Defensive Line")
                        and p.name not in unavailable]
        if not eligible:
            return None

        st_starters = [p for p in eligible if getattr(p, 'game_st_role', 'ROTATION') == "STARTER"]

        if st_starters and random.random() < 0.75:
            weights = []
            for p in st_starters:
                aggression = self._st_return_factor(team)
                w = p.speed * (0.55 + 0.20 * aggression) + getattr(p, 'agility', 75) * 0.25 + getattr(p, 'hands', 75) * (0.20 - 0.20 * aggression)
                w *= self.player_fatigue_modifier(p)
                if p.position == "Keeper" and p.archetype == "return_keeper":
                    w *= 1.40
                weights.append(max(1.0, w))
            return random.choices(st_starters, weights=weights, k=1)[0]

        weights = []
        for p in eligible:
            aggression = self._st_return_factor(team)
            w = p.speed * (0.55 + 0.20 * aggression) + getattr(p, 'agility', 75) * 0.25 + getattr(p, 'hands', 75) * (0.20 - 0.20 * aggression)
            w *= self.player_fatigue_modifier(p)
            if p.position == "Keeper" and p.archetype == "return_keeper":
                w *= 1.40
            if getattr(p, 'game_role', 'ROTATION') == "STARTER":
                w *= 0.30
            weights.append(max(1.0, w))
        return random.choices(eligible, weights=weights, k=1)[0]

    def _pick_coverage_tackler(self, team):
        """Coverage tackler — favors defensive rotation/depth players on ST duty.

        Special teams coverage is where backup defenders earn playing time.
        Defensive starters are resting; rotation guys make the tackle.
        """
        unavailable = self._unavailable_in_game(team)
        eligible = [p for p in team.players if p.position in
                    ("Keeper", "Defensive Line")
                    and p.name not in unavailable]
        if not eligible:
            eligible = [p for p in team.players if p.name not in unavailable]
        if not eligible:
            return None

        st_starters = [p for p in eligible if getattr(p, 'game_st_role', 'ROTATION') == "STARTER"]
        if st_starters and random.random() < 0.55:
            eligible = st_starters

        weights = []
        for p in eligible:
            w = (p.tackling * 0.40 + p.speed * 0.35 + getattr(p, 'awareness', 75) * 0.25) * self.player_fatigue_modifier(p)
            if p.position == "Keeper" and p.archetype == "tackle_keeper":
                w *= 1.30
            if getattr(p, 'game_def_role', 'ROTATION') == "ROTATION":
                w *= 1.20
            weights.append(max(1.0, w))
        return random.choices(eligible, weights=weights, k=1)[0]

    def _pick_tackler(self, team):
        if V2_ENGINE_CONFIG.get("shift_rotation_enabled", False):
            on = self._on_field(team, self._unavailable_in_game(team), "defense")
            if on:
                return random.choice(on)
        eligible = [p for p in team.players if p.position in
                    ("Keeper", "Defensive Line") and p.name not in self._unavailable_in_game(team)]
        if not eligible:
            eligible = [p for p in team.players if p.name not in self._unavailable_in_game(team)]
        return random.choice(eligible) if eligible else None

    def _calculate_punt_return_yards(self, returner, returning_team, punting_team,
                                     landing_x=None) -> int:
        """Skill-based punt return yardage. Returner attributes, keeper archetype,
        and both teams' ST schemes all factor in, and so does where the ball
        came down across the field (field_width.py)."""
        base_return = max(0, int(random.gauss(12, 8)))

        # Returner skill factor (speed + agility)
        speed_factor = _old(returner.speed) / 80.0
        agility_factor = _old(getattr(returner, 'agility', 35)) / 80.0
        returner_modifier = speed_factor * 0.60 + agility_factor * 0.40

        # Keeper archetype: return_keeper gets the archetype's return_yards_modifier
        archetype_info = get_archetype_info(returner.archetype) if returner.archetype != "none" else {}
        return_yards_mod = archetype_info.get("return_yards_modifier", 1.0)
        returner_modifier *= return_yards_mod

        # Returning team's ST scheme bonus
        ret_st = ST_SCHEMES.get(returning_team.st_scheme, ST_SCHEMES["aces"])
        returner_modifier *= ret_st["return_yards_modifier"]
        returner_modifier *= (1.0 + 0.30 * self._st_return_factor(returning_team)) * self.player_fatigue_modifier(returner)

        # Punting team's ST scheme coverage quality reduces return yards
        punt_st = ST_SCHEMES.get(punting_team.st_scheme, ST_SCHEMES["aces"])
        returner_modifier /= punt_st["coverage_modifier"]

        # Field width: the sideline closes off returns caught near it.
        event = self._st_event if isinstance(getattr(self, "_st_event", None), dict) else None
        if landing_x is None:
            x0 = getattr(self, "_width_x0", FW.MIDDLE)
            corner = bool(event and event.get("placement") == "corner")
            landing_x = FW.punt_landing(x0, corner)
        plan = FW.return_plan(landing_x, punt_st["coverage_modifier"])
        returner_modifier *= 1 + plan["mod"]
        # Drop punts, rugby punts and quick kicks are hard to return (punting.py).
        returner_modifier *= PUNT.RETURN_MULT.get((event or {}).get("punt_type", "spiral"), 1.0)
        yards = max(0, int(base_return * returner_modifier))
        if event is not None:
            event["landing_x"] = round(landing_x, 2)
            event["return_x"] = round(FW.return_end(landing_x, plan, yards), 2)
            event["return_side"] = "right" if plan["dir"] > 0 else "left"
            event["sideline_room"] = plan["squeeze"]
        return yards

    def _pick_def_tackler(self, def_team, yards_gained: int):
        injured = self._unavailable_in_game(def_team)
        db = []
        if V2_ENGINE_CONFIG.get("shift_rotation_enabled", False):
            on = self._on_field(def_team, injured, "defense")
            dl = [p for p in on if p.position == "Defensive Line"]
            kp = [p for p in on if p.position == "Keeper"]
            db = [p for p in on if p.position not in ("Defensive Line", "Keeper")]
        else:
            dl = [p for p in def_team.players if p.position == "Defensive Line" and p.name not in injured]
            kp = [p for p in def_team.players if p.position == "Keeper" and p.name not in injured]
        if yards_gained <= 0:
            pool = dl * 4 + kp
        elif yards_gained <= 4:
            pool = dl * 3 + kp * 2 + db
        elif yards_gained <= 10:
            pool = dl * 2 + kp * 3 + db * 2
        else:
            pool = dl + kp * 4 + db * 2
        if not pool:
            pool = [p for p in def_team.players if p.name not in injured] or [p for p in def_team.players if p.name not in self._ejected_names(def_team)]
        weights = []
        for p in pool:
            w = p.tackling * 0.5 + p.speed * 0.3 + getattr(p, 'awareness', 75) * 0.2
            stamina_pct = getattr(p, 'current_stamina', 100.0) / 100.0
            w *= max(0.5, stamina_pct)
            weights.append(max(1.0, w))
        # ── Spread the Love: balance tackles across defensive lineup ──
        weights = self._spread_the_love_defense(pool, weights)
        weights = self._width_weight(pool, weights)
        return random.choices(pool, weights=weights, k=1)[0]

    # ── Defensive Personnel System ────────────────────────────────
    # Per-surface defender selection driven by defensive style category.
    # Replaces hardcoded attribute weights with style-specific weights
    # from DEFENSE_PERSONNEL_WEIGHTS.

    def _get_defense_personnel_category(self) -> str:
        """Return the personnel category for the team currently on defense."""
        def_name = self._current_defense_name()
        return DEFENSE_SCHEME_TO_CATEGORY.get(def_name, "base")

    def _get_personnel_surface_weights(self, surface: str) -> Dict[str, float]:
        """Return the attribute weights for a given contest surface.

        surface: one of "run_tackler", "kick_pass_cov", "sack_rush", "lateral_pursuit"
        """
        category = self._get_defense_personnel_category()
        cat_weights = DEFENSE_PERSONNEL_WEIGHTS.get(category, DEFENSE_PERSONNEL_WEIGHTS["base"])
        return cat_weights.get(surface, cat_weights["run_tackler"])

    def _personnel_weighted_score(self, player, surface_weights: Dict[str, float]) -> float:
        """Compute a player's weighted skill score for a given surface."""
        score = 0.0
        for attr, weight in surface_weights.items():
            score += getattr(player, attr, 75) * weight
        # Fatigue scaling
        stamina_pct = getattr(player, 'current_stamina', 100.0) / 100.0
        score *= max(0.5, stamina_pct)
        return max(1.0, score)

    def _get_defenders_by_group(self, def_team) -> Dict[str, list]:
        """Sort defensive players into position groups for personnel selection.

        Returns dict with keys: 'dl' (Defensive Line), 'keeper' (Keepers),
        'all' (combined eligible pool).
        """
        injured = self._unavailable_in_game(def_team)
        if V2_ENGINE_CONFIG.get("shift_rotation_enabled", False):
            lineup = self._lineup(def_team, injured, "defense")
            if lineup:
                dl = [p for p,role in lineup if role == "Defensive Line"]
                kp = [p for p,role in lineup if role == "Keeper"]
                db = [p for p,role in lineup if role not in ("Defensive Line","Keeper")]
                return {"dl":dl,"keeper":kp,"db":db,"all":[p for p,_ in lineup]}
        dl = [p for p in def_team.players if p.position == "Defensive Line" and p.name not in injured]
        kp = [p for p in def_team.players if p.position == "Keeper" and p.name not in injured]
        all_eligible = dl + kp or [p for p in def_team.players if p.name not in injured][:6] or [p for p in def_team.players if p.name not in self._ejected_names(def_team)][:5]
        return {"dl":dl,"keeper":kp,"db":[],"all":all_eligible}

    def select_run_tackler(self, def_team, play_family=None):
        """Style-aware run tackler selection.

        Replaces generic _pick_def_tackler for run contests with personnel
        weights driven by the defensive style category.  Play-family modifiers
        shift the pool composition (DL-heavy for inside runs, Keeper-heavy
        for outside/perimeter runs).

        Returns (tackler, pool_label) where pool_label is a string tag
        for play-by-play descriptions.
        """
        groups = self._get_defenders_by_group(def_team)
        dl, kp, db = groups["dl"], groups["keeper"], groups["db"]
        surface_weights = self._get_personnel_surface_weights("run_tackler")

        # Play-family pool composition
        pf_val = play_family.value if play_family is not None else ""
        if pf_val in ("dive_option", "power"):
            # Inside runs: DL-heavy pool
            pool = dl * 4 + kp + db if dl else groups["all"]
            pool_label = "box"
        elif pf_val in ("sweep_option", "speed_option", "viper_jet"):
            # Outside/perimeter runs: Keeper-heavy pool
            pool = dl + kp * 3 + db * 3 if kp or db else groups["all"]
            pool_label = "edge"
        elif pf_val == "counter":
            # Counter — balanced, awareness helps read the misdirection
            pool = dl * 2 + kp * 2 + db * 2 if dl else groups["all"]
            pool_label = "read"
        elif pf_val == "draw":
            # Draw — pass rush posture then tackle; DL in good position
            pool = dl * 3 + kp * 2 + db if dl else groups["all"]
            pool_label = "rush"
        else:
            pool = groups["all"]
            pool_label = "base"

        if not pool:
            pool = groups["all"]

        # Personnel-weighted scoring
        weights = [self._personnel_weighted_score(p, surface_weights) for p in pool]

        # ── Instincts-driven pool tightening ──
        # Elite DCs (instincts > 0.7) narrow the pool to top performers
        dc_mods = self._def_coaching_mods()
        dc_instincts = dc_mods.get("instincts_factor", 0.0)
        if dc_instincts > 0.7 and len(pool) >= 4:
            # Top 60% of pool gets 2x weight, bottom 40% gets 0.3x
            threshold_idx = int(len(weights) * 0.6)
            sorted_w = sorted(weights, reverse=True)
            cutoff = sorted_w[min(threshold_idx, len(sorted_w) - 1)]
            weights = [w * 2.0 if w >= cutoff else w * 0.3 for w in weights]

        weights = self._spread_the_love_defense(pool, weights)
        weights = self._width_weight(pool, weights)
        tackler = random.choices(pool, weights=weights, k=1)[0]
        return tackler, pool_label

    def select_kick_pass_defender_styled(self, def_team, subfamily):
        """Style-aware kick pass coverage defender selection.

        Layers defensive style personnel weights UNDER the sub-family
        attribute weights.  The sub-family determines WHICH attributes
        matter most (speed for Bombs, awareness for Territory, etc.),
        and the style determines HOW MUCH each attribute contributes
        within those constraints.

        Returns (defender, pool_label).
        """
        groups = self._get_defenders_by_group(def_team)
        plan = getattr(self, "_rush_plan", None)
        eligible = plan["coverage"] if plan and plan["coverage"] else groups["all"]

        style_weights = self._get_personnel_surface_weights("kick_pass_cov")

        # Sub-family attribute emphasis (these override the style pool partially)
        # Blend: 60% sub-family surface, 40% style personnel
        if subfamily == KickPassSubFamily.BOMB:
            sf_weights = {"speed": 0.70, "agility": 0.30}
            pool_label = "deep"
        elif subfamily == KickPassSubFamily.TERRITORY:
            sf_weights = {"awareness": 0.60, "speed": 0.40}
            pool_label = "zone"
        else:
            # Quick Kick / Kick-Lateral — fast closer
            sf_weights = {"speed": 0.50, "awareness": 0.30, "tackling": 0.20}
            pool_label = "flat"

        # Blend sub-family and style weights
        blended = {}
        all_attrs = set(list(sf_weights.keys()) + list(style_weights.keys()))
        for attr in all_attrs:
            sf_val = sf_weights.get(attr, 0.0)
            style_val = style_weights.get(attr, 0.0)
            blended[attr] = sf_val * 0.60 + style_val * 0.40

        # Normalize to 1.0
        total = sum(blended.values())
        if total > 0:
            blended = {k: v / total for k, v in blended.items()}

        weights = [self._personnel_weighted_score(p, blended) for p in eligible]
        # Coverage comes from the channel the kick is aimed at
        # (field_width.py). Defenders on the far side can still recover.
        weights = self._width_weight(eligible, weights)

        # ── Instincts-driven tightening for coverage ──
        dc_mods = self._def_coaching_mods()
        dc_instincts = dc_mods.get("instincts_factor", 0.0)
        if dc_instincts > 0.7 and len(eligible) >= 4:
            threshold_idx = int(len(weights) * 0.6)
            sorted_w = sorted(weights, reverse=True)
            cutoff = sorted_w[min(threshold_idx, len(sorted_w) - 1)]
            weights = [w * 2.0 if w >= cutoff else w * 0.3 for w in weights]

        weights = self._spread_the_love_defense(eligible, weights)
        defender = random.choices(eligible, weights=weights, k=1)[0]
        return defender, pool_label

    def _plan_kick_pass_rush(self, team, def_team):
        """Assign distinct on-field players to rush and coverage.

        Five defensive line slots do not mean five automatic rushers.
        A DC commits one to six actual defenders; the remaining players
        cover the release. A depleted lineup always retains coverage.
        """
        defenders = self._lineup(def_team, self._unavailable_in_game(def_team), "defense")
        attackers = self._lineup(team, self._unavailable_in_game(team), "offense")
        call = self._active_dc_call()
        scheme = self._current_defense_name()
        blitz = call["blitz"] if call else random.random() < STYLE_BLITZ_CHANCE.get(scheme, 0.10)
        surface = self._get_personnel_surface_weights("sack_rush")
        def score(p):
            return sum(getattr(p, attr, 75) * weight for attr, weight in surface.items()) * self.player_fatigue_modifier(p)
        # Preserve the first on-field role for each player if a depleted
        # depth chart returned a duplicate emergency assignment.
        unique = {}
        for p, role in defenders:
            unique.setdefault(p.name, (p, role))
        line = sorted((p for p, role in unique.values() if role == "Defensive Line"), key=score, reverse=True)
        others = sorted((p for p, role in unique.values() if role != "Defensive Line"), key=score, reverse=True)
        all_on = [p for p, role in unique.values()]
        base_count = min(2, max(0, len(all_on) - 1))
        intended = call.get("intended_rushers", 4 if blitz and scheme == "blitz_pack" else 3 if blitz else 2)
        actual = min(intended, max(0, len(all_on) - 1))
        rushers = (line + others)[:min(base_count, actual)]
        if getattr(self, "_edge_rush", False) and (getattr(self, "_def_personnel", None) or {}).get(
                self._side_key(def_team)) == "three_four":
            # The 3 4's edge backs rush on top of the called rushers.
            edge = [p for p in self._edge_backs(defenders) if p in all_on]
            actual = min(max(0, len(all_on) - 1), 6, actual + len(edge))  # six rushers at most
            rushers = edge + [p for p in rushers if p not in edge]
        if actual > len(rushers):
            # The extra assignment can be a midfielder or keeper, but
            # cannot also appear in the coverage contest.
            extras = sorted((p for p in all_on if p not in rushers), key=score, reverse=True)
            rushers += extras[:actual-len(rushers)]
        cover = [p for p in all_on if p not in rushers]
        # A Seagull on the line who is listed on the offensive line stays in
        # to block; any other Seagull releases.
        _sg_off = self._seagull_listing(team) if hasattr(self, "_seagulls") else {}
        blockers = [p for p, role in attackers if role == "Offensive Line"
                    or (role == "Seagull" and "Offensive Line" in _sg_off.get(p.name, ()))]
        def protection(p):
            return (p.power * 0.50 + getattr(p, "awareness", 70) * 0.30
                    + getattr(p, "agility", 75) * 0.20) * self.player_fatigue_modifier(p)
        blockers.sort(key=protection, reverse=True)
        rush_skill = sum(score(p) for p in rushers) / len(rushers) if rushers else 0.0
        cross_rush = None
        if call and call.get("package_id") == _XC.D_CROSS_RUSH and len(rushers) >= 2:
            # Two rushers trade lanes at the snap. A clean pass off by the
            # two blockers in front of them only delays the rush; a missed
            # one lets a rusher through untouched.
            cross_rush = _XC.pass_off(sorted(rushers, key=score, reverse=True), blockers)
            rush_skill *= 0.92 if cross_rush["clean"] else 1.15
            self._cross_count(call["defending_side"], "defense", _XC.D_CROSS_RUSH,
                              "passed_off" if cross_rush["clean"] else "came_free")
        self._rush_plan = {"rushers": rushers, "coverage": cover, "blockers": blockers,
                           "blitz": actual >= 3, "base_count": base_count, "intended_count": intended,
                           "on_field": all_on,
                           "rush_skill": rush_skill,
                           "cross_rush": ({"clean": cross_rush["clean"], "p": cross_rush["p"]}
                                          if cross_rush else None),
                           "protection_skill": sum(protection(p) for p in blockers) / len(blockers) if blockers else 30.0,
                           # Any committed rusher can win the individual
                           # contest. Stronger/fresher players are favored,
                           # but the highest-rated player is not guaranteed
                           # every sack and hurry on every snap.
                           "lead_rusher": (
                               (max(rushers, key=score)
                                if V2_ENGINE_CONFIG.get("rush_credit_model") == "highest"
                                else self._rush_credit_rng.choices(
                                    rushers,
                                    weights=[max(1.0, score(p)) ** 2 for p in rushers],
                                    k=1)[0]) if rushers else None)}
        return self._rush_plan

    def compute_sack_probability(self, team, def_team, subfamily, formation=None):
        """Resolve the existing rush/protection contest from committed personnel."""
        plan = getattr(self, "_rush_plan", None) or self._plan_kick_pass_rush(team, def_team)
        rushers, blockers = plan["rushers"], plan["blockers"]
        rush_skill, block_skill = plan["rush_skill"], plan["protection_skill"]
        rusher = plan["lead_rusher"]
        blocker = blockers[0] if blockers else None
        # Numbers and protection quality matter, with diminishing returns.
        # Sending more players sacrifices coverage below, not a free bonus.
        count_factor = (len(rushers) / max(1, plan["base_count"])) ** 0.65
        protection_factor = (5 / max(1, len(blockers))) ** 0.30
        sack_base = (0.12 * rush_skill / max(30.0, block_skill)
                     * count_factor * protection_factor)
        sack_base = max(0.02, min(0.23 + .025*max(0,len(rushers)-4), sack_base)) if rushers else 0.0
        blitz = plan["blitz"]

        # ── Sub-family release time modifier ──
        sf_sack_mod = {
            KickPassSubFamily.QUICK_KICK: 0.60,
            KickPassSubFamily.TERRITORY: 1.00,
            KickPassSubFamily.BOMB: 1.40,
            KickPassSubFamily.KICK_LATERAL: 0.70,
        }
        sack_base *= sf_sack_mod.get(subfamily, 1.0)

        # ── Formation protection modifier ──
        if formation is None:
            formation = getattr(self, '_current_formation', 'split')
        formation_prot = FORMATION_PROTECTION.get(formation, 1.0)
        sack_base *= formation_prot

        # ── Instincts boost: elite DCs time the rush better ──
        dc_mods = self._def_coaching_mods()
        dc_instincts = dc_mods.get("instincts_factor", 0.0)
        if dc_instincts > 0.7:
            sack_base *= 1.0 + (dc_instincts - 0.7) * 0.15  # Up to +4.5% at max instincts

        sack_base = max(0.02, min(0.25 + .035*max(0,len(rushers)-4), sack_base)) if rushers else 0.0
        self._rush_event = {
            "defending_side": "away" if self.state.possession == "home" else "home",
            "blitz": bool(blitz), "rush_skill": round(rush_skill, 2),
            "intended_rusher_count": plan["intended_count"],
            "rusher_count": len(rushers), "rushers": [player_label(p) for p in rushers],
            "blocker_count": len(blockers), "blockers": [player_label(p) for p in blockers],
            "coverage_count": len(plan["coverage"]),
            "coverage_players": [player_label(p) for p in plan["coverage"]],
            "defenders_on_field": [player_label(p) for p in plan["on_field"]],
            # Measured before the rush energy charge. Keep actual assignment
            # energy separate from whole-XI energy in the tactical context.
            "rusher_energy": round(sum(p.game_energy for p in rushers) / len(rushers), 3) if rushers else None,
            "blocker_energy": round(sum(p.game_energy for p in blockers) / len(blockers), 3) if blockers else None,
            "protection_skill": round(block_skill, 2),
            "rusher": player_label(rusher) if rusher else None,
            "blocker": player_label(blocker) if blocker else None,
            "subfamily": subfamily.value, "formation": formation,
        }
        return sack_base, rusher, blocker

    def compute_lateral_pursuit_quality(self, def_team) -> float:
        """Style-aware lateral pursuit quality modifier.

        Returns a multiplier on lateral chain INT/fumble rates and
        yardage suppression.  Higher = better pursuit (more turnovers,
        fewer yards).

        Base = 1.0, range [0.85, 1.20].
        """
        surface_weights = self._get_personnel_surface_weights("lateral_pursuit")
        groups = self._get_defenders_by_group(def_team)
        eligible = groups["all"]  # every actual on-field defender can pursue

        if not eligible:
            return 1.0

        scores = [self._personnel_weighted_score(p, surface_weights) for p in eligible]
        avg_score = sum(scores) / len(scores)

        # Normalize: 75 = baseline (1.0), each 10 points = ±0.10
        pursuit_mod = 1.0 + (scale_rating(avg_score, "rescale_speed") - 75) / 100.0

        # Instincts boost for pursuit coordination
        dc_mods = self._def_coaching_mods()
        dc_instincts = dc_mods.get("instincts_factor", 0.0)
        if dc_instincts > 0.5:
            pursuit_mod += (dc_instincts - 0.5) * 0.06  # Up to +3% at max instincts

        return max(0.85, min(1.20, pursuit_mod))

    def _resolve_fumble_recovery(self, fumble_spot, fumbling_player=None):
        off_team = self.get_offensive_team()
        def_team = self.get_defensive_team()
        def _recovery_score(player, is_nearby=True):
            base = getattr(player, 'awareness', 75) * 0.35 + player.speed * 0.25 + getattr(player, 'power', 75) * 0.20
            base += random.uniform(0, 20)
            if is_nearby:
                base += random.uniform(5, 15)
            return base
        off_pool = self._offense_all(off_team)
        def_pool = self._get_defenders_by_group(def_team)["all"]
        off_scores = [_recovery_score(p, p == fumbling_player) for p in off_pool]
        def_scores = [_recovery_score(p) for p in def_pool]
        best_off = max(off_scores, default=30)
        best_def = max(def_scores, default=30)
        total = best_off + best_def
        if total <= 0:
            total = 1
        off_chance = best_off / total
        defense = self._current_defense()
        pressure = defense.get("pressure_factor", 0.50)
        off_chance -= pressure * 0.05
        turnover_bonus = defense.get("turnover_bonus", 0.0)
        off_chance -= turnover_bonus * 0.10
        off_chance = max(0.0, off_chance)
        if random.random() >= off_chance:
            # Credit bell to a specific defender (keepers get priority)
            keepers = self._get_defenders_by_group(def_team)["keeper"]
            if keepers:
                bell_player = random.choice(keepers)
                bell_player.game_keeper_bells += 1
            return 'defense', True
        else:
            return 'offense', False

    def _determine_viper_alignment(self):
        ctx = getattr(self, "_presnap_ctx", None)
        if ctx:
            return ctx["viper_align"]
        return random.choice(['left', 'right', 'center'])

    def _motion_viper_alignment(self, play_dir):
        """A Viper in motion finishes on the side that suits the call."""
        dir_map = {'edge': 'right', 'strong': 'left', 'center': 'center', 'weak': 'right'}
        mapped = dir_map.get(play_dir, play_dir if play_dir in ("left", "right") else "center")
        return max(("left", "right", "center"),
                   key=lambda a: VIPER_ALIGNMENT_BONUS.get((a, mapped), 0.0))

    def _determine_defense_alignment(self):
        call = self._active_dc_call()
        if call:
            return call["alignment"]
        defense = self._current_defense()
        style_label = defense.get("label", "Base Defense")
        return DEFENSE_ALIGNMENT_MAP.get(style_label, "balanced")

    # ── Dynamic Stochastic Resolution ──────────────────────────
    #
    # V2: Dual-mode contest resolution.
    #
    # v1_sigmoid (legacy): additive delta + sigmoid center
    # v2_power_ratio (spec): multiplicative (carrier/tackler)**exp
    #
    # The feature flag V2_ENGINE_CONFIG["contest_model"] controls
    # which path is taken.  When halo_enabled=True, non-star plays
    # use team halo instead of individual ratings.
    # ─────────────────────────────────────────────────────────────

    def _get_offensive_rating(self, carrier, use_halo: bool = False) -> float:
        """Get the offensive rating for contest resolution.

        V2 Halo: if use_halo is True (non-star play), use team halo_offense.
        Otherwise use individual canonical stats.
        """
        if use_halo:
            team = self.get_offensive_team()
            return team.halo_offense * self.player_fatigue_modifier(carrier)

        # Individual: canonical speed (weighted blend of speed + agility)
        off_skill = carrier.canon_speed * 0.4 + getattr(carrier, 'power', 75) * 0.3 + getattr(carrier, 'agility', 75) * 0.3
        off_skill = scale_rating(off_skill, "rescale_contest") * self._off_form()
        return off_skill * self.player_fatigue_modifier(carrier)

    def _get_defensive_rating(self, tackler, use_halo: bool = False) -> float:
        """Get the defensive rating for contest resolution.

        V2 Halo: if use_halo is True, use team halo_defense.
        Otherwise use individual canonical stats.
        """
        if use_halo:
            team = self.get_defensive_team()
            return team.halo_defense * self.player_fatigue_modifier(tackler)

        # Individual: canonical tackling (weighted blend of tackling + power + awareness)
        def_skill = tackler.canon_tackling * 0.5 + getattr(tackler, 'awareness', 70) * 0.25 + tackler.speed * 0.25
        def_skill = scale_rating(def_skill, "rescale_contest") * self._def_form()
        return def_skill * self.player_fatigue_modifier(tackler)

    def _apply_variance_archetype(self, raw_yards: float, player) -> float:
        """Apply R/E/C variance modification to contest result.

        Reliable: clamp to rating ± 10 (tight band, consistent)
        Explosive: full range, no floor (boom/bust)
        Clutch: standard + 15% boost in pressure situations
        """
        if not V2_ENGINE_CONFIG.get("rec_archetypes_enabled", False):
            return raw_yards

        va = player.variance_archetype

        if va == "reliable":
            # Reliable: compress toward the expected center.
            # Pull extreme results back toward a reasonable band.
            # The "center" is approximated as the midpoint between
            # raw and a moderate baseline.  This removes boom/bust
            # without the hard clamp that killed late-down conversions.
            moderate = max(3.0, raw_yards * 0.85 + 0.7)
            return (raw_yards + moderate) / 2.0  # Blend toward moderate

        elif va == "explosive":
            # Full range: add extra variance (can boom or bust)
            explosive_noise = random.gauss(0, 1.5)
            return raw_yards + explosive_noise

        elif va == "clutch":
            # Boost in pressure: Q4 within 1 possession, or composure < 80
            is_pressure = False
            if self.state.quarter == 4:
                score_diff = abs(self._get_score_diff())
                if score_diff <= 9:  # Within 1 possession (TD = 9 pts)
                    is_pressure = True
            # Check composure state
            if self.state.possession == "home":
                if self.state.home_composure < 80:
                    is_pressure = True
            else:
                if self.state.away_composure < 80:
                    is_pressure = True

            if is_pressure:
                return raw_yards * 1.15  # +15% in clutch situations
            return raw_yards

        return raw_yards

    def _apply_star_override(self, raw_yards: float, player) -> float:
        """Star Override: designated stars get a performance floor.

        floor = max(roll, player_rating_scaled - 1.0)
        Explosive stars keep full variance (no floor).
        """
        if not V2_ENGINE_CONFIG.get("star_override_enabled", False):
            return raw_yards
        if not player.star_designated:
            return raw_yards
        if player.variance_archetype == "explosive":
            return raw_yards  # Explosive keeps full variance even when starred

        # Performance floor: scale overall to yardage (overall 90 → floor ~4.0)
        floor = max(0.0, (_old(player.overall) - 50) / 10.0)
        return max(raw_yards, floor)

    def _should_use_halo(self, carrier) -> bool:
        """Halo system disabled — individual player ratings always used.

        This ensures talent gaps between teams are reflected in play outcomes.
        """
        return False

    def _contest_run_yards(self, carrier, tackler, play_config,
                           play_family: "PlayFamily | None" = None) -> float:
        """Contest-based stochastic resolution for run plays.

        V2 supports dual-mode:
        - v1_sigmoid: legacy additive delta + sigmoid center
        - v2_power_ratio: multiplicative (carrier/tackler)**exp

        With halo enabled, non-star plays use team-level ratings.
        R/E/C variance and star override are applied post-roll.
        DC gameplan suppression stacks multiplicatively with weather.
        """
        contest_model = V2_ENGINE_CONFIG.get("contest_model", "v1_sigmoid")
        use_halo = self._should_use_halo(carrier)

        # ── Get ratings (halo or individual) ──
        off_skill = self._get_offensive_rating(carrier, use_halo)
        def_skill = self._get_defensive_rating(tackler, use_halo)

        if contest_model == "v2_power_ratio":
            # ═══ V2: POWER RATIO ═══
            # success_chance = (carrier_rating / tackler_rating) ** exponent
            # This produces a MULTIPLICATIVE relationship where ratios matter,
            # not absolute differences.  A 90 vs 60 (1.5 ratio) produces very
            # different results from a 60 vs 30 (2.0 ratio).
            exponent = V2_ENGINE_CONFIG.get("power_ratio_exponent", 1.8)

            # Prevent division by zero; floor at 30
            off_eff = max(30.0, off_skill)
            def_eff = max(30.0, def_skill)

            # Power ratio: > 1.0 = offense advantage, < 1.0 = defense wins
            ratio = off_eff / def_eff
            power = ratio ** exponent

            # Convert power ratio to expected yards
            # Viperball uses 20-yard first downs, so teams need ~3.5 yd/play
            # minimum to sustain drives. Base multiplier is configurable.
            # At 4.2: power 1.0 → ~4.2 yards (even matchup, sustainable)
            #         power 1.5 → ~6.3 yards (offense dominates)
            #         power 0.67 → ~2.8 yards (defense dominates)
            # Film Study Escalation adds late-game ramp on top.
            bym = V2_ENGINE_CONFIG.get("base_yards_multiplier", 4.2)
            base_yards = bym * power

            # Play-type shift
            base_low, base_high = play_config['base_yards']
            play_shift = ((base_low + base_high) / 2.0) - 3.0
            center = base_yards + play_shift

            # Variance: closer matchups = more volatile, but talent gaps tighten variance
            ratio_distance = abs(ratio - 1.0)
            proximity = 1.0 - min(1.0, ratio_distance / 0.5)
            variance = 0.7 + proximity * 1.0

            # ── V2.5: Film Study Escalation ──
            # Later drives can produce more yards via dice roll + carrier ability
            # + play diversity. Counterbalanced by DC adaptation (Solved Puzzle).
            escalation = self._home_escalation if self.state.possession == "home" else self._away_escalation
            if escalation > 1.0:
                center *= escalation

            if self.state.down >= 4:
                # Late-down urgency: anchor toward yards-to-go
                ytg = self.state.yards_to_go
                talent_edge = (power - 1.0) * 2.0  # map power to edge
                buffer = 3.0 + min(3.0, max(-3.0, talent_edge * 3.0))
                urgency = {4: 1.0, 5: 1.20, 6: 1.10}.get(self.state.down, 1.10)
                center = ytg + buffer * urgency + play_shift

        else:
            # ═══ V1: LEGACY SIGMOID ═══
            delta = off_skill - def_skill

            if self.state.down >= 4:
                ytg = self.state.yards_to_go
                off_norm = max(0.0, (off_skill - 50) / 49.0)
                def_norm = max(0.0, (def_skill - 50) / 49.0)
                talent_edge = off_norm - def_norm
                buffer = 3.0 + talent_edge * 3.0
                urgency = {4: 1.0, 5: 1.20, 6: 1.10}.get(self.state.down, 1.10)
                center = ytg + buffer * urgency
            else:
                center = 5.0 + 2.5 * (2.0 / (1.0 + math.exp(-delta / 12.0)) - 1.0)

            base_low, base_high = play_config['base_yards']
            play_shift = ((base_low + base_high) / 2.0) - 3.0
            center += play_shift

            proximity = 1.0 - min(1.0, abs(delta) / 35.0)
            variance = 0.8 + proximity * 1.4

        # ── V2.4: Snapshot pre-modifier center for degeneracy floor ──
        # This captures the raw talent-based yardage before coaching/weather/DC stacking.
        # No matter how cold the DC + weather + coaching stack, offense retains a minimum %.
        pre_modifier_center = center

        # ── Coaching gravity adjustments ──
        off_mods = self._coaching_mods()
        def_mods = self._def_coaching_mods()
        hc_cls = off_mods.get("hc_classification", "")
        def_cls = def_mods.get("hc_classification", "")
        cls_fx = off_mods.get("classification_effects", {})
        def_fx = def_mods.get("classification_effects", {})

        # V2.4: Coaching dev aura — rolling boost based on staff development
        # Reads the team's dev_aura from coaching modifiers and scales with
        # the ball carrier's games played this season.
        dev_aura = off_mods.get("dev_aura", 0.0)
        if dev_aura > 0 and carrier is not None:
            games_played = getattr(carrier, 'season_games_played', 0)
            season_len = 13
            progress = min(1.0, games_played / max(1, season_len))
            center *= 1.0 + dev_aura * progress

        if hc_cls == "scheme_master":
            center *= 1.0 + cls_fx.get("scheme_amplification", 0.0)
        elif hc_cls == "motivator":
            variance *= cls_fx.get("composure_amplification", 1.0)
        if def_cls == "disciplinarian":
            variance *= def_fx.get("variance_compression", 1.0)
            center *= (1.0 - def_fx.get("gap_discipline_bonus", 0.0))
        elif def_cls == "scheme_master":
            center *= 1.0 - def_fx.get("scheme_amplification", 0.0) * 0.5

        # ── V2.2: Personality variance modifiers ──
        off_mods_pf = off_mods.get("personality_factors", {})
        var_tol = off_mods_pf.get("variance_tolerance", 1.0)
        variance *= var_tol  # high variance_tolerance = more boom/bust

        # Sub-archetype: emotional motivator increases variance
        sub_fx = off_mods.get("sub_archetype_effects", {})
        variance *= sub_fx.get("variance_multiplier", 1.0)

        # Analyst sub-archetype: slow start Q1 penalty
        if self.state.quarter == 1:
            center *= sub_fx.get("slow_start_penalty", 1.0)

        # ── V2: Composure modifier ──
        if V2_ENGINE_CONFIG.get("composure_enabled", False):
            composure = self._get_current_composure()
            if composure < COMPOSURE_TILT_THRESHOLD:
                # Tilted: awareness drops, variance expands
                center *= 0.85
                variance *= 1.3
            elif composure > 120:
                # Surging: tighter variance, slight boost
                center *= 1.05
                variance *= 0.85

        # ── Drive chain momentum ──
        chain = getattr(self, '_drive_chain_positive', 0)
        if chain >= 3:
            center += min(1.5, chain * 0.3)

        # ── Spread thin (kick-pass floor-spacing) ──
        if getattr(self, '_spread_thin_active', False):
            center += 1.0
            variance *= 0.85

        # ── Hot streak: variance narrows toward high end ──
        streak_bonus, streak_var = self._hot_streak_modifier(carrier)
        center += streak_bonus
        variance *= streak_var

        # ── Weather ──
        center += self.weather_info.get("speed_modifier", 0.0) * 2 * self._weather_scale()

        # ── OFF-PHIL-01: a run first offense's backs and line are built for it ──
        center *= 1.0 + self._style_knob("run_bonus", 0.0)

        # ── Formation shell modifier ──
        if play_family is not None:
            formation_yard_adj = self._formation_yard_modifier(play_family.value)
            center += formation_yard_adj
            # The pre-snap DC alignment must affect the actual run contest.
            # A stacked front denies interior runs but concedes the edge.
            tactical_call = self._active_dc_call()
            tactical_delta = self._called_run_delta(play_family)
            if not tactical_call.get("package_id"):
                center *= 1.0 + tactical_delta
            # Formation × Defense matchup multiplier
            center *= self._formation_defense_multiplier()
            # Style matchup and one tactical read. These are separate from
            # the coach's learned film-study suppression below.
            center *= self._defense_style_multiplier(play_family)
            center *= self._defense_read_yard_multiplier(play_family)

        # ── V2.3: DC gameplan suppression (stacks multiplicatively with weather) ──
        # The opposing DC's film prep creates per-play-type suppression.
        # A cold defensive game in the rain compounds: 0.85 DC * 0.95 weather effect.
        dc_suppression = 1.0
        if play_family is not None:
            dc_type = PLAY_FAMILY_TO_DC_TYPE.get(play_family)
            if dc_type:
                dc_gp = self._def_dc_gameplan()
                dc_suppression = dc_gp.get(dc_type, 1.0)
                center *= dc_suppression

        # ── V2.7: Counterpunch — permissive defense when leading big ──
        # When the defensive team's coach has strong Counterpunch tendency
        # and is leading by 14+, they deliberately soften defensive effort
        # to let the opponent score quickly (resetting Delta Yards penalty).
        def_lead_mgmt = (self.away_lead_mgmt if self.state.possession == "home"
                         else self.home_lead_mgmt)
        def_score = (-self._get_score_diff())  # positive = def team leading
        if def_score > 14:
            cp = def_lead_mgmt.get("tendencies", {}).get("counterpunch", 0)
            if cp > 0.20:
                # Weaken DC suppression proportional to Counterpunch tendency
                cp_weaken = 1.0 + min(0.15, cp * 0.3)  # up to +15% yards allowed
                center *= cp_weaken

        # ── V2.5: Brick Wall defensive prestige — run suppression ──
        # Opposing run plays get -8% yardage center against a Brick Wall defense.
        if play_family is not None:
            dc_type = PLAY_FAMILY_TO_DC_TYPE.get(play_family)
            if dc_type == "run":
                if (self.state.possession == "home" and self.away_brick_wall) or \
                   (self.state.possession == "away" and self.home_brick_wall):
                    center *= 0.92

        # ── V2.4: Play-family adaptation — "Solved Puzzle" mechanic ──
        # If the DC has seen too many plays from the same family this drive/half,
        # instincts kick in and the DC applies additional suppression.
        adaptation_suppression = 1.0
        if V2_ENGINE_CONFIG.get("play_family_adaptation_enabled", False) and play_family is not None:
            adaptation_suppression = self._get_play_family_adaptation(play_family)
            center *= adaptation_suppression

        # ── V2.3: HC affinity offensive bonus ──
        # offensive_mind HC amplifies yard production when on offense.
        off_mods_aff = self._coaching_mods()
        aff_fx = off_mods_aff.get("hc_affinity_effects", {})
        off_yard_bonus = aff_fx.get("offensive_yard_bonus", 0.0)
        if off_yard_bonus:
            center *= (1.0 + off_yard_bonus)

        # ── Game rhythm — all coaching rhythm effects flow through here ──
        rhythm = self.home_game_rhythm if self.state.possession == "home" else self.away_game_rhythm
        center *= rhythm

        # ── V2.4: Degeneracy floor — MIN_YARDAGE_MULTIPLIER ──
        # Prevents degenerate outcomes from extreme stacking (cold DC + sleet + disciplinarian).
        # Even an elite defense can't suppress more than 35% of raw yardage.
        min_mult = V2_ENGINE_CONFIG.get("min_yardage_multiplier", 0.65)
        if pre_modifier_center > 0:
            effective_mult = center / pre_modifier_center
            if effective_mult < min_mult:
                center = pre_modifier_center * min_mult
        # Apply the selected package once, after the generic stacking floor.
        # The package has its own bounded commitment and replaces alignment.
        if play_family is not None and tactical_call.get("package_id"):
            center *= 1.0 + tactical_delta

        # ── V2.1 / V2.9: Yardage polarization ──
        # Bimodal distribution: occasional busts and explosives,
        # but offenses must grind consistently across 6 downs / 20 yards.
        # V2.9: Tightened explosive rates & multipliers to push more drives
        # into 4th-6th down territory — previous values made 1st-down
        # conversions too easy (avg 13+ yards/carry, 15+ yards/kick-pass).
        variance *= 1.2
        mode_roll = random.random()
        if self.state.down >= 4:
            # Late downs: minimal bust, offense is locked in
            if mode_roll < 0.04:
                yards = random.gauss(center * 0.4, variance * 0.7)
            elif mode_roll < 0.085:
                yards = random.gauss(center * 1.33, variance * 1.0)
            else:
                yards = random.gauss(center, variance)
        else:
            # Early downs: 7% bust, 4.5% explosive at 1.33x
            if mode_roll < 0.07:
                yards = random.gauss(center * 0.4, variance * 0.7)
            elif mode_roll < 0.115:
                yards = random.gauss(center * 1.33, variance * 1.0)
            else:
                yards = random.gauss(center, variance)

        # ── V2: Apply R/E/C variance archetype ──
        yards = self._apply_variance_archetype(yards, carrier)

        # ── V2: Apply star override (performance floor) ──
        yards = self._apply_star_override(yards, carrier)

        return max(-2, int(round(yards)))

    def _pick_kick_pass_defender(self, def_team, subfamily: "KickPassSubFamily"):
        """Pick an individual defender for the kick pass H2H contest.

        Each sub-family surfaces different defensive attributes.  Quick Kicks
        need a fast closer, Territory kicks need a read-and-react cover man,
        Bombs need a deep-speed safety.  The defender selection itself is part
        of the contest — a defense stacked with awareness but lacking speed
        will struggle to field a Bomb defender.
        """
        injured = self._unavailable_in_game(def_team)
        eligible = [p for p in def_team.players
                    if p.position in ("Keeper", "Defensive Line")
                    and p.name not in injured]
        if not eligible:
            eligible = [p for p in def_team.players if p.name not in injured][:6]
        if not eligible:
            eligible = [p for p in def_team.players if p.name not in self._ejected_names(def_team)][:5]

        if subfamily == KickPassSubFamily.BOMB:
            # Deep safety — speed is everything
            weights = [p.speed * 0.70 + getattr(p, 'agility', 75) * 0.30
                       for p in eligible]
        elif subfamily == KickPassSubFamily.TERRITORY:
            # Coverage man — awareness to read the route, speed to recover
            weights = [getattr(p, 'awareness', 70) * 0.60 + p.speed * 0.40
                       for p in eligible]
        else:
            # Quick Kick / Kick-Lateral — fast closer
            weights = [p.speed * 0.50 + getattr(p, 'awareness', 70) * 0.30
                       + p.tackling * 0.20
                       for p in eligible]

        weights = [max(1.0, w) for w in weights]
        weights = self._spread_the_love_defense(eligible, weights)
        return random.choices(eligible, weights=weights, k=1)[0]

    def _contest_kick_pass_prob(self, kicker, receiver, def_team,
                                subfamily: "KickPassSubFamily" = None) -> tuple:
        """H2H contest-based completion probability for kick passes.

        Each sub-family creates a different contest surface where different
        player attributes dominate.  Returns (probability, defender) so the
        caller can use the matched defender for INT/tackle resolution.

        V3: Individual defender H2H replaces team-average awareness.
        Halo mode preserved for non-stars (team-level fallback).
        """
        if subfamily is None:
            subfamily = KickPassSubFamily.TERRITORY

        use_halo = self._should_use_halo(kicker)

        # ── Pick the matched defender (V4: style-aware personnel selection) ──
        defender, _kp_pool_label = self.select_kick_pass_defender_styled(def_team, subfamily)
        # Handoff Punish (CF04) aims at the defender it scouted on a switch.
        mark = getattr(self, "_snap_mark", None)
        if mark:
            marked = next((p for p in self._get_defenders_by_group(def_team)["all"] if p.name == mark), None)
            if marked is not None:
                defender = marked
        monster = getattr(self, "_snap_monster", None)
        wctx = getattr(self, "_width_ctx", None) or {}
        if monster and not mark and wctx.get("side") == monster[1] and random.random() < 0.5:
            # Monster takes the kick to his side of the field.
            m = next((p for p in self._get_defenders_by_group(def_team)["all"] if p.name == monster[2]), None)
            if m is not None:
                defender = m

        # ── Offensive skill (sub-family-specific attribute weights) ──
        if use_halo:
            off_skill = self.get_offensive_team().halo_offense
        elif subfamily == KickPassSubFamily.QUICK_KICK:
            off_skill = (kicker.kick_accuracy * 0.70
                         + getattr(receiver, 'hands', 70) * 0.30)
        elif subfamily == KickPassSubFamily.TERRITORY:
            off_skill = (kicker.kick_accuracy * 0.45
                         + getattr(kicker, 'kick_power', 70) * 0.25
                         + getattr(receiver, 'hands', 70) * 0.30)
        elif subfamily == KickPassSubFamily.BOMB:
            off_skill = (getattr(kicker, 'kick_power', 70) * 0.55
                         + kicker.kick_accuracy * 0.20
                         + receiver.speed * 0.25)
        else:
            # KICK_LATERAL — uses Quick Kick surface for the kick phase
            off_skill = (kicker.kick_accuracy * 0.70
                         + getattr(receiver, 'hands', 70) * 0.30)

        if not use_halo:
            off_skill = scale_rating(off_skill, "rescale_contest") * self._off_form()
        off_skill *= self.player_fatigue_modifier(kicker) * 0.5 + 0.5

        # ── Defensive skill (sub-family-specific) ──
        if use_halo:
            def_skill = def_team.halo_defense
        elif subfamily == KickPassSubFamily.QUICK_KICK:
            def_skill = (defender.speed * 0.50
                         + getattr(defender, 'awareness', 70) * 0.30
                         + defender.tackling * 0.20)
        elif subfamily == KickPassSubFamily.TERRITORY:
            def_skill = (getattr(defender, 'awareness', 70) * 0.45
                         + defender.speed * 0.30
                         + defender.tackling * 0.25)
        elif subfamily == KickPassSubFamily.BOMB:
            def_skill = (defender.speed * 0.60
                         + getattr(defender, 'awareness', 70) * 0.25
                         + getattr(defender, 'agility', 75) * 0.15)
        else:
            def_skill = (defender.speed * 0.50
                         + getattr(defender, 'awareness', 70) * 0.30
                         + defender.tackling * 0.20)

        if not use_halo:
            def_skill = scale_rating(def_skill, "rescale_contest") * self._def_form()
        def_skill *= self.player_fatigue_modifier(defender) * 0.5 + 0.5
        if id(defender) in getattr(self, "_snap_trailing", ()):
            # He followed the wrong man on a cross and is chasing from behind.
            def_skill *= 0.82

        # ── Game rhythm ──
        rhythm = self.home_game_rhythm if self.state.possession == "home" else self.away_game_rhythm
        off_skill *= rhythm

        # ── Sub-family base probability centers ──
        # Quick Kick: high floor (screen/checkdown), Bomb: low floor (deep shot)
        base_centers = {
            KickPassSubFamily.QUICK_KICK: 0.60,
            KickPassSubFamily.TERRITORY: 0.50,
            KickPassSubFamily.BOMB: 0.35,
            KickPassSubFamily.KICK_LATERAL: 0.60,
        }
        center = base_centers[subfamily]

        # ── Power ratio contest ──
        off_eff = max(30.0, off_skill)
        def_eff = max(30.0, def_skill)
        ratio = off_eff / def_eff
        # The ratio shifts the base center.  At parity (ratio=1.0) we stay at center.
        # Dominant offense (ratio=1.3) pushes ~+15%, weak offense (ratio=0.7) pulls ~-15%.
        base_prob = min(0.92, max(0.08, center * ratio))

        # ── Late-down conversion urgency ──
        if self.state.down >= 4:
            off_talent = max(0.0, (off_skill - 50) / 49.0)
            urgency = {4: 0.40, 5: 0.55, 6: 0.50}.get(self.state.down, 0.50)
            base_prob = min(0.94, base_prob + urgency * (0.6 + off_talent * 0.4))

        # ── Composure modifier ──
        if V2_ENGINE_CONFIG.get("composure_enabled", False):
            composure = self._get_current_composure()
            if composure < COMPOSURE_TILT_THRESHOLD:
                base_prob *= 0.85
            elif composure > 120:
                base_prob = min(0.92, base_prob * 1.05)

        # ── WEA-02: rain and wind on the kick ──
        base_prob = max(0.05, base_prob * (1.0 + self._kick_pass_weather(subfamily)))

        # ── DC gameplan suppression ──
        dc_gp = self._def_dc_gameplan()
        # Sub-family-level suppression (e.g. "quick_kick": 0.85 if solved)
        dc_sf_supp = dc_gp.get(subfamily.value, 1.0)
        # Fall back to generic kick_pass suppression if no sub-family key
        if dc_sf_supp >= 1.0:
            dc_sf_supp = dc_gp.get("kick_pass", 1.0)
        base_prob *= dc_sf_supp

        # ── No-Fly Zone ──
        def_has_nfz = (
            (self.state.possession == "home" and self.away_no_fly_zone)
            or (self.state.possession == "away" and self.home_no_fly_zone)
        )
        if def_has_nfz:
            # NFZ hits Bombs hardest, Territory medium, Quick Kicks least
            nfz_penalty = {
                KickPassSubFamily.QUICK_KICK: 0.98,
                KickPassSubFamily.TERRITORY: 0.95,
                KickPassSubFamily.BOMB: 0.90,
                KickPassSubFamily.KICK_LATERAL: 0.97,
            }
            base_prob *= nfz_penalty[subfamily]

        # ── Hot streak ──
        streak_bonus, streak_var = self._hot_streak_modifier(kicker)
        base_prob = min(0.92, base_prob + streak_bonus * 0.05)
        # Cover players on the field for this personnel group, and the
        # Keepers for the deep ball (engine/defensive_personnel.py).
        pers = (getattr(self, "_def_personnel", None) or {}).get(self._side_key(def_team), _DP.BASE)
        if pers != _DP.BASE:
            base_prob *= _DP.coverage_factor(pers, subfamily.value, getattr(self, "_edge_rush", False))
        noise_spread = 0.10 * streak_var

        prob = random.gauss(base_prob, noise_spread)
        return max(0.08, min(0.92, prob)), defender

    def _player_skill_roll(self, player, play_type: str = "run") -> float:
        """Skill-weighted dice roll — used for kick pass distance and
        lateral plays where there is no direct attacker-vs-defender
        contest (run plays now use _contest_run_yards instead).
        """
        if play_type == "kick_pass":
            primary = player.kick_accuracy
            secondary = player.kicking
        elif play_type == "lateral":
            primary = player.lateral_skill
            secondary = player.speed
        else:
            primary = player.speed
            secondary = 75

        skill = max(0.0, min(1.0, (primary - 30) / 69))
        support = max(0.0, min(1.0, (secondary - 30) / 69))
        combined = skill * 0.7 + support * 0.3

        center = combined * 3.0
        spread = 0.8 + combined * 0.8

        fatigue_mod = self.player_fatigue_modifier(player)
        center *= fatigue_mod

        roll = random.gauss(center, spread)
        return max(-2.0, round(roll, 1))

    def _tackle_reduction(self, tackler, yards_gained: int) -> float:
        """Tackling skill reduces yards gained on contact.

        Reduction is drawn from a uniform range of 0.56–0.88, scaled
        by the tackler's normalised skill (0.0–1.0).  A 99-rated
        defender shaves 0.56–0.88 yards; a 50-rated one 0.16–0.26.

        If the offense just completed a kick pass ('spread thin'),
        tackle effectiveness is reduced by 30% for one play.
        """
        if yards_gained <= 0:
            return 0.0
        tackle_skill = max(0.0, min(1.0, (_old(tackler.tackling) - 30) / 69))
        reduction = random.uniform(0.56, 0.88) * tackle_skill
        # Kick pass floor-spacing: defense spread thin after a completion
        # Widened lanes → tacklers arrive late, weaker angles
        if getattr(self, '_spread_thin_active', False):
            reduction *= 0.55
        # Floor at 0 — tackling can't add yards
        return max(0.0, round(reduction, 1))

    # ── Field width (engine/field_width.py) ──
    def _width_channels_now(self):
        """Channels for the defense on the field at this snap, built once."""
        if getattr(self, "_width_channels", None) is None:
            def_team = self.get_defensive_team()
            lineup = self._lineup(def_team, self._unavailable_in_game(def_team), "defense")
            if not lineup:
                groups = self._get_defenders_by_group(def_team)
                lineup = ([(p, "Defensive Line") for p in groups["dl"]]
                          + [(p, "Keeper") for p in groups["keeper"]]
                          + [(p, "Midfield") for p in groups["db"]])
            dc_q = self._def_coaching_mods().get("instincts_factor", 0.5)
            # A sharper coordinator acts on what this offense has shown.
            lean = self._side_lean() * (0.3 + 0.7 * dc_q)
            # Personnel: the fair share stays the base group's, and the 3 4's
            # edge backs play in the box when they rush.
            pers = (getattr(self, "_def_personnel", None) or {}).get(self._side_key(def_team), _DP.BASE)
            _l, backs, keepers = _DP.counts(pers)
            edge = self._edge_backs(lineup) if pers == "three_four" and getattr(self, "_edge_rush", False) else []
            shift = (backs + keepers - _DP.BASE_COVER) - len(edge) if pers != _DP.BASE else 0
            self._width_channels = FW.assign_channels(
                lineup, getattr(self, "_width_x0", FW.MIDDLE),
                self._determine_defense_alignment(), dc_q, lean=lean,
                fair_shift=shift, force_box=[id(p) for p in edge])
            self._scheme_channels(self._width_channels, lineup)
            self._package_channels(self._width_channels, [p for p, _r in lineup])
        return self._width_channels

    def _edge_backs(self, lineup):
        """The 3 4's two edge backs: the two backs on the field built most
        like rushers."""
        backs = [p for p, r in lineup if r == "Midfield"]
        return sorted(backs, key=lambda p: (_old(p.tackling) + _old(getattr(p, "power", 35)), p.name),
                      reverse=True)[:2]

    def _offense_viper(self):
        off = self.get_offensive_team()
        line = self._lineup(off, self._unavailable_in_game(off), "offense")
        return (next((p for p, _r in line if _plays_as(p) == "Viper"), None)
                or next((p for p, _r in line if p.position == "Viper"), None))

    def _assign_marks(self, call):
        """Triangle and two: the best two cover players mark the Viper and
        the Zeroback; everyone else plays zone. After a jersey report the
        coordinator has to make the new match at the dead ball, and a slow
        one leaves the new Viper unmarked for the snap."""
        off = self.get_offensive_team()
        d = self.get_defensive_team()
        line = self._lineup(off, self._unavailable_in_game(off), "offense")
        viper = self._offense_viper()
        zb = next((p for p, _r in line if p.position == "Zeroback"), None)
        cover = [p for p, r in self._lineup(d, self._unavailable_in_game(d), "defense")
                 if r in ("Midfield", "Keeper")]
        ranked = sorted(cover, key=lambda p: (_old(p.speed) + _old(getattr(p, "awareness", 35)), p.name),
                        reverse=True)
        marks = {}
        if viper is not None and ranked:
            marks[viper.name] = ranked[0]
        if zb is not None and len(ranked) > 1:
            marks[zb.name] = ranked[1]
        side = call["defending_side"]
        report = (getattr(self, "_presnap_ctx", None) or {}).get("jersey_report")
        last = self.__dict__.setdefault("_marked_viper", {})
        if viper is not None and report and last.get(side) not in (None, viper.name):
            rng = self.__dict__.get("_personnel_rng") or random
            instincts = self._def_coaching_mods().get("instincts_factor", 0.5)
            if _DP.slow_to_rematch(instincts, rng):
                marks.pop(viper.name, None)
                self._scheme_count(side, _DP.TRIANGLE_TWO, "caught_on_report")
            else:
                self._scheme_count(side, _DP.TRIANGLE_TWO, "rematched_on_report")
        if viper is not None:
            last[side] = viper.name
        self._snap_marks = marks
        call["marks"] = {k: v.name for k, v in marks.items()}

    def _touch_star(self, player):
        """The ball went to the Viper or the Zeroback; a Triangle and two
        marker on him is the defender most likely to make the play."""
        if player is None:
            return
        if player.position in ("Viper", "Zeroback") or _plays_as(player) == "Viper":
            self._snap_star = True
        marks = getattr(self, "_snap_marks", None)
        if marks and player.name in marks:
            marker = marks[player.name]
            self._snap_weight_mod[id(marker)] = self._snap_weight_mod.get(id(marker), 1.0) * 3.0
            self._snap_mark = marker.name
            call = self._active_dc_call()
            if call:
                self._scheme_count(call["defending_side"], _DP.TRIANGLE_TWO, "marked_touch")

    def _scheme_count(self, side, pid, event):
        usage = self.__dict__.setdefault("_scheme_usage", {"home": {}, "away": {}})
        row = usage[side].setdefault(pid, {})
        row[event] = row.get(event, 0) + 1

    def _scheme_channels(self, channels, lineup):
        """Monster puts one defender on the wide side every snap; Blanket
        packs six or more in the box and leaves the depth to the Keepers and
        one back (engine/defensive_personnel.py)."""
        call = self._active_dc_call()
        pid = call.get("package_id")
        if pid not in (_DP.MONSTER, _DP.BLANKET):
            return
        x0 = getattr(self, "_width_x0", FW.MIDDLE)
        rooms = {side: FW.room_mod(x0, side) for side in ("left", "right")}
        roles = {id(p): r for p, r in lineup}
        defenders = [p for p, _r in lineup]
        backs = [p for p in defenders if roles.get(id(p)) == "Midfield"
                 and channels["by_id"].get(id(p)) in ("left", "right")]
        if pid == _DP.MONSTER:
            wide = "right" if FW.room(x0, "right") >= FW.room(x0, "left") else "left"
            listed = self._seagull_listing(self.get_defensive_team())
            pool = [p for p in defenders if roles.get(id(p)) == "Midfield"] or backs
            seagull = [p for p in pool if p.name in listed]
            monster = (seagull or sorted(pool, key=lambda p: (_old(p.speed) + _old(p.tackling), p.name),
                                         reverse=True))[:1]
            if not monster:
                return
            m = monster[0]
            if channels["by_id"].get(id(m)) != wide:
                _XC.move_defender(channels, id(m), wide, rooms)
            self._snap_monster = (id(m), wide, m.name)
            self._scheme_count(call["defending_side"], pid, "seagull_monster" if seagull else "monster_set")
            return
        # Blanket: a heavy box. The Keepers and one back keep the depth.
        keep_out = sorted(backs, key=lambda p: (_old(p.speed), p.name), reverse=True)[:1]
        movers = [p for p in backs if p not in keep_out]
        for p in movers:
            if channels["counts"]["box"] >= _DP.BLANKET_BOX:
                break
            _XC.move_defender(channels, id(p), "box", rooms)
        self._scheme_count(call["defending_side"], pid, "heavy_box")

    def _package_channels(self, channels, defenders):
        """Edge Anchor and Channel Press each move one real defender out of
        the box (engine/cross_code.py). Edge Anchor holds him on the weak
        edge; Channel Press puts him on the wide side to deny the near
        outlet and funnel the ball toward the boundary. Either way the box
        is a man lighter."""
        call = self._active_dc_call()
        pid = call.get("package_id")
        if pid not in (_XC.D_EDGE_ANCHOR, _XC.D_CHANNEL_PRESS):
            return
        if random.random() >= call.get("package_strength", 0.0):
            return  # a unit that has not practiced it does not hold the shape
        box = [p for p in defenders if channels["by_id"].get(id(p)) == "box"]
        if len(box) <= 1:
            return
        x0 = getattr(self, "_width_x0", FW.MIDDLE)
        rooms = {side: FW.room_mod(x0, side) for side in ("left", "right")}
        mover = max(box, key=lambda p: (_old(p.speed) + _old(getattr(p, "awareness", 35)), p.name))
        if pid == _XC.D_EDGE_ANCHOR:
            to = _XC.weak_side(channels["counts"], channels["fair"])
            self._snap_anchor = (id(mover), to)
        else:
            to = "right" if FW.room(x0, "right") >= FW.room(x0, "left") else "left"
        _XC.move_defender(channels, id(mover), to, rooms)
        channels["package_shift"] = {"package_id": pid, "player": mover.name, "to": to}
        self._cross_count(call["defending_side"], "defense", pid, "moved_" + ("anchor" if pid == _XC.D_EDGE_ANCHOR else "press"))

    def _width_attack(self, family_value, planned=None):
        """Pick the side this play attacks and record it for the snap."""
        x0 = getattr(self, "_width_x0", FW.MIDDLE)
        channels = self._width_channels_now()
        if family_value in FW.INSIDE_FAMILIES:
            side = "middle"
        else:
            oc_q = self._coaching_mods().get("instincts_factor", 0.5)
            side = FW.choose_side(channels, oc_q, planned=planned,
                                  counter=family_value == "counter", x=x0)
        self._width_ctx = {
            "side": side, "x0": round(x0, 2), "hash": FW.hash_label(x0),
            "lean": channels.get("lean"),
            "label": FW.side_label(x0, side), "room": round(FW.room(x0, side), 1),
            "value": FW.side_value(channels, side),
            "defenders": dict(channels["counts"]),
            # Inside runs: the box against the base front's box.
            "box_value": FW.box_value(channels) if side == "middle" else 0.0,
        }
        return self._width_ctx

    def _width_weight(self, pool, weights):
        """Defenders in the attacked channel make more of the plays."""
        ctx = getattr(self, "_width_ctx", None)
        if not ctx or ctx["side"] not in ("left", "right"):
            mods = getattr(self, "_snap_weight_mod", None) or {}
            if mods:
                return [w * mods.get(id(p), 1.0) for p, w in zip(pool, weights)]
            return weights
        by_id = self._width_channels_now()["by_id"]
        side = ctx["side"]
        mods = getattr(self, "_snap_weight_mod", None) or {}
        anchor = getattr(self, "_snap_anchor", None)
        out = []
        for p, w in zip(pool, weights):
            ch = by_id.get(id(p))
            if ch == side:
                w = w * FW.SIDE_WEIGHT_IN_CHANNEL
                if anchor and anchor[0] == id(p) and anchor[1] == side:
                    # Edge Anchor: the defender held on the weak edge is
                    # the one waiting for a run back to his side.
                    w *= 2.5
                monster = getattr(self, "_snap_monster", None)
                if monster and monster[0] == id(p) and monster[1] == side:
                    # Monster: the field side is his.
                    w *= 2.0
            elif ch == "box" or ch is None:
                w = w * FW.SIDE_WEIGHT_BOX
            else:
                w = w * FW.SIDE_WEIGHT_FAR
            out.append(w * mods.get(id(p), 1.0))
        return out

    def _side_lean(self):
        """What the defense expects from this offense's side calls so far.

        Positive means it expects the wide side, negative the short side.
        It moves with how often the offense has gone wide and how much more
        it has gained there, and grows with the number of plays seen.
        """
        if not V2_ENGINE_CONFIG.get("side_learning_enabled", True):
            return 0.0
        seen = getattr(self, "_side_log", {}).get(self.state.possession)
        if not seen:
            return 0.0
        n = seen["wide"] + seen["short"]
        if n < 4:
            return 0.0
        # Offenses go to the wide side about 65 percent of the time; the
        # defense reacts to an offense that is clearly above or below that.
        wide_rate = seen["wide"] / n
        share = max(-1.0, min(1.0, (wide_rate - 0.65) / 0.35))
        gap = 0.0
        if seen["wide"] and seen["short"]:
            gap = seen["wide_yds"] / seen["wide"] - seen["short_yds"] / seen["short"]
        gap = max(-1.0, min(1.0, gap / 5.0))
        return max(-1.0, min(1.0, 0.6 * share + 0.4 * gap)) * n / (n + 10)

    def _learn_side(self, play, ctx):
        """Log the side this offense attacked and what it gained."""
        if not ctx or ctx.get("label") not in ("field", "boundary"):
            return
        if play.penalty is not None and getattr(play.penalty, "nullified", False):
            return
        log = self.__dict__.setdefault("_side_log", {})
        seen = log.setdefault(play.snap_possession,
                              {"wide": 0, "short": 0, "wide_yds": 0, "short_yds": 0})
        key = "wide" if ctx["label"] == "field" else "short"
        seen[key] += 1
        seen[key + "_yds"] += max(-5, min(30, play.yards_gained or 0))

    def _finish_width(self, play):
        """Set where the ball ends across the field and stamp it on the play."""
        x0 = getattr(self, "_width_x0", FW.MIDDLE)
        ctx = getattr(self, "_width_ctx", None)
        x_end, out = FW.end_spot(x0, ctx, play)
        if ctx is None and play.play_type in ("run", "kick_pass", "lateral_chain", "trick_play"):
            nullified = play.penalty is not None and getattr(play.penalty, "nullified", False)
            if not nullified:
                self._width_unset = getattr(self, "_width_unset", 0) + 1
        if play.result in FW.SCORE_RESULTS:
            self.state.ball_x = FW.MIDDLE
        elif play.snap_possession != self.state.possession:
            self.state.ball_x = FW.mirror(x_end)
        else:
            self.state.ball_x = x_end
        play.out_of_bounds = out
        label = (ctx or {}).get("label")
        st = getattr(play, "special_teams_event", None) or {}
        tags = []
        if play.play_type in ("run", "kick_pass", "lateral_chain", "trick_play"):
            if label in ("field", "boundary"):
                tags.append("wide side" if label == "field" else "short side")
            if out:
                tags.append("out of bounds")
        elif play.play_type in ("drop_kick", "place_kick") and FW.hash_label(x0) != "middle":
            tags.append("from the " + FW.hash_label(x0).replace("_", " "))
        elif play.play_type == "punt" and st.get("punt_type") in PUNT.TYPE_LABELS:
            tags.append(PUNT.TYPE_LABELS[st["punt_type"]])
            if st.get("checked_up"):
                tags.append("checked up short of the goal line")
        if st.get("sideline_room") is not None and st["sideline_room"] <= 8:
            tags.append("caught near the sideline")
        if tags and play.description:
            head, sep, tail = play.description.partition(" | ")
            play.description = f"{head} [{', '.join(tags)}]{sep}{tail}"
        self._learn_side(play, ctx)
        play.width = {
            "snap_x": round(x0, 2), "hash": FW.hash_label(x0),
            "defense_lean": (ctx or {}).get("lean"),
            "return_side": st.get("return_side"), "sideline_room": st.get("sideline_room"),
            "side": (ctx or {}).get("side"), "side_label": (ctx or {}).get("label"),
            "box_value": (ctx or {}).get("box_value"),
            "room": (ctx or {}).get("room"), "defenders": (ctx or {}).get("defenders"),
            "value": (ctx or {}).get("value"),
            "end_x": round(x_end, 2), "out_of_bounds": out or None,
        }

    def _calculate_viper_advantage(self, viper_alignment, play_direction):
        dir_map = {'edge': 'right', 'strong': 'left', 'center': 'center', 'weak': 'right'}
        mapped_dir = dir_map.get(play_direction, play_direction if play_direction in ("left", "right") else "center")
        bonus = VIPER_ALIGNMENT_BONUS.get((viper_alignment, mapped_dir), 0.0)
        bonus += random.uniform(-0.02, 0.02)
        return bonus

    _OPTION_BRANCHES = {
        # family: (branch when the read defender takes the Zeroback,
        #          branch when the read defender takes the other runner,
        #          positions for the other runner)
        PlayFamily.DIVE_OPTION: ("give", "keep", ("HB", "SB")),
        PlayFamily.SPEED_OPTION: ("pitch", "keep", ("WB", "SB", "HB")),
        PlayFamily.SWEEP_OPTION: ("pitch", "keep", ("WB", "HB", "SB")),
    }

    def _resolve_option_read(self, family, skill_pool, eligible, weights):
        """Read one defender on an option call (casebook case 7).

        The defense commits a real defender to either the Zeroback or the
        other runner. How often depends on its pre-snap alignment. The
        Zeroback sees that commitment correctly more often with more
        awareness than the defender and with the style's option read
        setting. The branch decides who carries; the contest that follows is
        the normal one. Returns None when there is no read to make: no
        Zeroback on the field, a Zeroback who does not run, or no other runner.
        """
        branches = self._OPTION_BRANCHES.get(family)
        if not branches:
            return None
        zb = next((p for p in skill_pool if "Zeroback" in getattr(p, "position", "")), None)
        # Only a Zeroback who runs reads the play live. Kicking and
        # distributing Zerobacks hand off or pitch on the call as before.
        if zb is None or getattr(zb, "game_zb_style", "") not in ("run_dominant", "dual_threat"):
            return None
        others = [(p, w) for p, w in zip(eligible, weights)
                  if p is not zb and any(pos in player_tag(p) for pos in branches[2])]
        if not others:
            return None
        def_team = self.get_defensive_team()
        read_defender, _ = self.select_run_tackler(def_team, play_family=family)
        align = self._determine_defense_alignment()
        # Most defenses assign the read defender to the Zeroback; a stacked
        # or aggressive front crashes the other runner more often.
        takes_zb = random.random() < {"stacked": 0.60, "aggressive": 0.65,
                                       "balanced": 0.70, "spread": 0.80}.get(align, 0.70)
        zb_aw = _old(getattr(zb, "awareness", 35))
        def_aw = _old(getattr(read_defender, "awareness", 35))
        p_correct = 0.78 + (zb_aw - def_aw) / 120.0 + self._style_knob("option_read_bonus", 0.0)
        p_correct = max(0.50, min(0.95, p_correct))
        correct = random.random() < p_correct
        right, wrong = (branches[0], branches[1]) if takes_zb else (branches[1], branches[0])
        branch = right if correct else wrong
        if branch == "keep":
            carrier = zb
        else:
            people, w = zip(*others)
            carrier = random.choices(people, weights=w, k=1)[0]
        info = {
            "carrier": carrier, "read_defender": read_defender, "correct": correct,
            "branch": branch, "defender_took": "zeroback" if takes_zb else "runner",
            "alignment": align, "p_correct": round(p_correct, 3),
        }
        self._last_option_read = {
            "zeroback": player_label(zb), "read_defender": player_label(read_defender),
            "defender_took": info["defender_took"], "branch": branch,
            "correct": correct, "carrier": player_label(carrier), "alignment": align,
        }
        return info

    def simulate_run(self, family: PlayFamily = PlayFamily.DIVE_OPTION) -> Play:
        team = self.get_offensive_team()
        config = RUN_PLAY_CONFIG.get(family, RUN_PLAY_CONFIG[PlayFamily.DIVE_OPTION])

        primary_positions = config['primary_positions']
        carrier_weights = config.get('carrier_weights', [])
        archetype_bonus = config.get('archetype_bonus', {})
        skill_pool = self._offense_skill(team)
        eligible = []
        weights = []
        eligible_set = set()

        def _fatigue_mult(p):
            energy_pct = p.game_energy / 100.0
            if energy_pct < 0.2:
                return 0.10
            elif energy_pct < 0.3:
                return 0.25
            elif energy_pct < 0.4:
                return 0.40
            elif energy_pct < 0.5:
                return 0.60
            elif energy_pct < 0.7:
                return 0.80
            return 1.0

        for i, pos in enumerate(primary_positions):
            pos_weight = carrier_weights[i] if i < len(carrier_weights) else 0.3
            for p in skill_pool:
                ptag_check = player_tag(p)
                if pos in ptag_check and id(p) not in eligible_set:
                    w = pos_weight
                    if p.archetype in archetype_bonus:
                        w *= archetype_bonus[p.archetype]
                    w *= _fatigue_mult(p)
                    eligible.append(p)
                    eligible_set.add(id(p))
                    weights.append(max(0.05, w))

        for p in skill_pool:
            if id(p) in eligible_set:
                continue
            rush_rank = getattr(p, "game_rush_rank", "")
            if rush_rank in ("LEAD", "COMPLEMENT"):
                zb_style = getattr(p, "game_zb_style", "")
                if zb_style == "kick_dominant":
                    continue
                w = 0.50 * _fatigue_mult(p)
                eligible.append(p)
                eligible_set.add(id(p))
                weights.append(max(0.05, w))

        if not eligible:
            eligible = skill_pool[:5]
            weights = [1.0] * len(eligible)

        for i, p in enumerate(eligible):
            rush_rank = getattr(p, "game_rush_rank", "")
            rs = p.speed * 1.2 + getattr(p, 'power', 75) * 1.0 + getattr(p, 'agility', 75) * 1.1
            rating_mult = rs / 250.0
            if rush_rank == "LEAD":
                weights[i] = max(weights[i], 0.50) * 5.0 * rating_mult
            elif rush_rank == "COMPLEMENT":
                weights[i] = max(weights[i], 0.40) * 3.0 * rating_mult

        # ── V2: Hero Ball force-feed (tuned v2.6) ──
        # Boost star's weight but cap it so one player can't absorb
        # the majority of team touches.
        team_side = self.state.possession
        hero_target = self._check_hero_ball(team_side)
        if hero_target:
            off_mods = self._coaching_mods()
            trust = off_mods.get("personality_factors", {}).get("player_trust", 1.0)
            star_mult = off_mods.get("hidden_trait_effects", {}).get("star_touch_bias", 1.0)
            hero_weight = 2.0 * trust * star_mult  # was 5.0, now 2.0
            for i, p in enumerate(eligible):
                if p.name == hero_target:
                    weights[i] *= hero_weight
                    break

        # ── Spread the Love: balance touches across the lineup ──
        weights = self._spread_the_love_offense(eligible, weights, play_family=family)

        # Featured-position preference only affects already-eligible runners;
        # fatigue, roster quality, and lead/complement usage remain primary.
        from .coach_tactics import apply_featured_position_bias
        tactics = self._current_oc_tactics()
        if tactics:
            weights = apply_featured_position_bias(
                eligible, weights, tactics["featured_position"], tactics["authority"])
        player = random.choices(eligible, weights=weights, k=1)[0]
        # Field width: the side this run attacks, from the ball's spot and
        # the defense's split. A scripted lane on the planned family wins.
        planned_lane = (self._planned_choice("lane")
                        if family.value == self._planned_choice("family") else None)
        width = self._width_attack(family.value, planned=planned_lane)
        # A cross code call names its carrier (engine/cross_code.py): the
        # Halfback on a Pivot Turn pitch, the Zeroback keeping on a switch.
        cross = self._cross_call(family.value)
        forced = self._cross_role(cross["carrier"], skill_pool) if cross.get("carrier") else None
        # Option families: the Zeroback reads one defender and gives, keeps
        # or pitches based on what that defender commits to.
        option_read = None if forced is not None else self._resolve_option_read(family, skill_pool, eligible, weights)
        if forced is not None:
            player = forced
        if option_read:
            player = option_read["carrier"]
        self._touch_star(player)
        if tactics and player.position == tactics["featured_position"]:
            self._coach_tactics_usage[self.state.possession]["featured_rushes"] += 1
        plabel = player_label(player)
        ptag = player_tag(player)
        player.game_touches += 1
        player.game_rush_carries += 1
        action = config['action']

        viper_align = self._determine_viper_alignment()
        play_dir = PLAY_DIRECTION.get(family.value, "center")
        if width["side"] in ("left", "right"):
            play_dir = width["side"]
        ctx = getattr(self, "_presnap_ctx", None)
        viper_motion = bool(ctx and ctx.get("viper_motion"))
        if viper_motion:
            viper_align = ctx["viper_align"] = self._motion_viper_alignment(play_dir)
            # The defense can bump or rotate with her. A DC with better
            # instincts adjusts more often, and then the motion buys nothing.
            instincts = self._def_coaching_mods().get("instincts_factor", 0.0)
            adjust = V2_ENGINE_CONFIG.get("motion_defense_adjust", 0.40) + 0.20 * max(0.0, min(1.0, instincts))
            if random.random() < adjust:
                viper_motion = False
                ctx["defense_adjusted"] = True
        viper_bonus = self._calculate_viper_advantage(viper_align, play_dir)

        def_align = self._determine_defense_alignment()
        def_align_mod = ALIGNMENT_VS_PLAY.get((def_align, family.value), 0.0)

        fp = self.state.field_position

        # Safety check — pinned deep in own territory
        # Target: ~2-3% per team per game
        safety_chance = 0.0
        if self.state.field_position <= 2:
            safety_chance = 0.018
        elif self.state.field_position <= 5:
            safety_chance = 0.008
        elif self.state.field_position <= 8:
            safety_chance = 0.003
        if safety_chance > 0 and random.random() < safety_chance:
            self.change_possession()
            self.add_score(2)
            self.change_possession()
            self.apply_stamina_drain(3)
            stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
            self.state.field_position = V2_ENGINE_CONFIG.get("starting_yard_line", 20)
            self.state.down = 1
            self.state.yards_to_go = 20
            return Play(
                play_number=self.state.play_number,
                quarter=self.state.quarter,
                time=self.state.time_remaining,
                possession=self.state.possession,
                field_position=self.state.field_position,
                down=self.state.down,
                yards_to_go=self.state.yards_to_go,
                play_type="run",
                play_family=family.value,
                players_involved=[plabel],
                yards_gained=-self.state.field_position,
                result=PlayResult.SAFETY.value,
                description=f"{ptag} {action} → swarmed in own end zone — SAFETY! (+2 defensive) [VP {viper_align}, DEF {def_align}]",
                fatigue=round(stamina, 1),
            )

        # ── Contest-based stochastic resolution ──
        # Carrier vs Tackler — their attributes COMPETE, dice decide
        # V4: Style-aware personnel selection replaces generic tackler pick
        def_team_for_tackle = self.get_defensive_team()
        if option_read:
            # A correct read leaves the read defender out of the play and the
            # carrier meets the next defender in pursuit. A wrong read sends
            # the ball at the defender who was read.
            tackler, run_pool_label = option_read["read_defender"], "option_read"
            if option_read["correct"]:
                for _ in range(4):
                    pursuit, run_pool_label = self.select_run_tackler(def_team_for_tackle, play_family=family)
                    if pursuit is not option_read["read_defender"]:
                        tackler = pursuit
                        break
        else:
            tackler, run_pool_label = self.select_run_tackler(def_team_for_tackle, play_family=family)
        tackler.game_tackles += 1
        self._credit_defender(tackler)
        if tackler.position == "Keeper":
            tackler.game_keeper_tackles += 1

        # Assist tackle: ~30% of run plays involve a second defender
        if random.random() < 0.30:
            assist_tackler = self._pick_def_tackler(def_team_for_tackle, 3)
            if assist_tackler != tackler:
                assist_tackler.game_tackles += 1
                self._credit_defender(assist_tackler)
                assist_tackler.game_plays_involved += 1
                self.drain_player_energy(assist_tackler, "tackler")

        yards_gained = int(self._contest_run_yards(player, tackler, config, play_family=family))
        yards_gained = self._slide_and_replace(player, tackler, yards_gained, family)
        if self._planned_choice("lane") and family.value == self._planned_choice("family"):
            # Existing Viper leverage is now available on either scripted edge.
            yards_gained = round(yards_gained * (1 + viper_bonus)) if yards_gained > 0 else yards_gained
        elif viper_motion and yards_gained > 0:
            # Motion puts the Viper where the call wants her (v2.1).
            lev = V2_ENGINE_CONFIG.get("motion_viper_leverage", 0.6)
            yards_gained = round(yards_gained * (1 + viper_bonus * lev))
        yards_gained = self._running_start(player, family, yards_gained)
        if ctx and yards_gained > 0 and family.value in ("dive_option", "power", "draw"):
            # Each lineman a Seagull or a short line takes off costs an
            # inside run a little; a Seagull listed on the line still blocks.
            sg_listed = self._seagull_listing(team)
            missing = len(ctx.get("short_line", ())) + sum(
                1 for n in ctx.get("seagull_line_all", ()) if "Offensive Line" not in sg_listed.get(n, ()))
            if missing:
                yards_gained = round(yards_gained * V2_ENGINE_CONFIG.get("seagull_line_inside_run", 0.95) ** missing)
        # Room and numbers on the attacked side; for an inside run, the box
        # against the base front's box (zero for a base front).
        if yards_gained > 0 and width["side"] in ("left", "right"):
            scale = 1.0 if family.value == "counter" else 1.5
            yards_gained = max(0, round(yards_gained * (1 + scale * width["value"])))
        elif yards_gained > 0 and width.get("box_value"):
            yards_gained = max(0, round(yards_gained * (1 + width["box_value"])))
        yards_gained = max(-5, yards_gained)

        # ── V2: Defensive keying penalty ──
        key_mod = self._apply_defensive_keying(player, team_side)
        if key_mod < 1.0:
            yards_gained = int(yards_gained * key_mod)

        if yards_gained <= 0:
            tackler.game_tfl += 1

        keeper_detail = ""
        sig_detail = ""
        was_explosive = False

        # Breakaway check — good plays can become great plays
        yards_gained = self._breakaway_check(yards_gained, team, family=family)

        # Update hot streak: positive yards = successful contest
        self._update_player_streak(player, yards_gained > 0)
        self._update_player_streak(tackler, yards_gained <= 0)

        # Drain energy from ball carrier and tackler
        self.drain_player_energy(player, "carrier")
        self.drain_player_energy(tackler, "tackler")

        fumble_family = family
        if family == PlayFamily.VIPER_JET:
            vj_config = dict(config)
            vj_config['fumble_rate'] = config['fumble_rate'] * 1.40

        if cross.get("bad_snap"):
            # Twin Trigger snap to the Halfback goes wrong: he gathers it
            # behind the line, and it can come loose.
            yards_gained = min(yards_gained, random.randint(-4, 1))
        if (self._run_fumble_check(family, yards_gained, carrier=player)
                or (cross.get("bad_snap") and random.random() < 0.20)):
            fumble_yards = random.randint(-3, max(1, yards_gained))
            old_pos = self.state.field_position
            fumble_spot = max(1, old_pos + fumble_yards)
            player.game_fumbles += 1
            recovered_by, is_bell = self._resolve_fumble_recovery(fumble_spot, player)

            desc_parts = [f"VP {viper_align}"]
            if def_align != "balanced":
                desc_parts.append(f"DEF {def_align}")
            if sig_detail:
                desc_parts.append(sig_detail)
            mech_tag = f" [{', '.join(desc_parts)}]" if desc_parts else ""
            weather_tag = f" [{self.weather_info['label']}]" if self.weather != "clear" else ""

            if recovered_by == 'defense':
                self.change_possession()
                self.state.field_position = max(1, 100 - fumble_spot)
                self.state.down = 1
                self.state.yards_to_go = 20
                self.add_score(0.5)
                self.apply_stamina_drain(3)
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                return Play(
                    play_number=self.state.play_number,
                    quarter=self.state.quarter,
                    time=self.state.time_remaining,
                    possession=self.state.possession,
                    field_position=self.state.field_position,
                    down=1, yards_to_go=20,
                    play_type="run", play_family=family.value,
                    players_involved=[plabel],
                    yards_gained=fumble_yards,
                    result=PlayResult.FUMBLE.value,
                    description=f"{ptag} {action} → {fumble_yards} — FUMBLE! Defense recovers — BELL (+½){mech_tag}{weather_tag}",
                    fatigue=round(stamina, 1),
                    fumble=True,
                )
            else:
                self.state.field_position = max(1, fumble_spot)
                self.state.down += 1
                self.state.yards_to_go = max(1, self.state.yards_to_go - max(0, fumble_yards))
                self.apply_stamina_drain(3)
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                if self.state.down > 6:
                    self.change_possession()
                    self.state.field_position = 100 - self.state.field_position
                    self.state.down = 1
                    self.state.yards_to_go = 20
                    return Play(
                        play_number=self.state.play_number,
                        quarter=self.state.quarter,
                        time=self.state.time_remaining,
                        possession=self.state.possession,
                        field_position=self.state.field_position,
                        down=1, yards_to_go=20,
                        play_type="run", play_family=family.value,
                        players_involved=[plabel],
                        yards_gained=fumble_yards,
                        result=PlayResult.TURNOVER_ON_DOWNS.value,
                        description=f"{ptag} {action} → FUMBLE recovered by offense but TURNOVER ON DOWNS{mech_tag}",
                        fatigue=round(stamina, 1),
                        fumble=True,
                    )
                return Play(
                    play_number=self.state.play_number,
                    quarter=self.state.quarter,
                    time=self.state.time_remaining,
                    possession=self.state.possession,
                    field_position=self.state.field_position,
                    down=self.state.down, yards_to_go=self.state.yards_to_go,
                    play_type="run", play_family=family.value,
                    players_involved=[plabel],
                    yards_gained=fumble_yards,
                    result=PlayResult.GAIN.value,
                    description=f"{ptag} {action} → FUMBLE recovered by offense at {self.state.field_position}{mech_tag}",
                    fatigue=round(stamina, 1),
                    fumble=True,
                )

        # V2.9: Late-down defensive intensity clamp
        yards_gained = self._late_down_defensive_clamp(yards_gained)
        new_position = min(100, self.state.field_position + yards_gained)

        desc_parts = []
        if viper_bonus >= 0.08:
            desc_parts.append(f"VP {viper_align} pulls D")
        if def_align != "balanced":
            desc_parts.append(f"vs {def_align} D")
        if run_pool_label != "base":
            desc_parts.append(f"{run_pool_label} pursuit")
        if sig_detail:
            desc_parts.append(sig_detail)
        if keeper_detail:
            desc_parts.append(keeper_detail)
        if was_explosive:
            desc_parts.append("EXPLOSIVE")
        mech_tag = f" [{', '.join(desc_parts)}]" if desc_parts else ""

        if new_position <= 0:
            self.change_possession()
            self.add_score(2)
            self.change_possession()
            self.apply_stamina_drain(3)
            stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
            self.state.field_position = V2_ENGINE_CONFIG.get("starting_yard_line", 20)
            self.state.down = 1
            self.state.yards_to_go = 20
            return Play(
                play_number=self.state.play_number,
                quarter=self.state.quarter,
                time=self.state.time_remaining,
                possession=self.state.possession,
                field_position=self.state.field_position,
                down=self.state.down,
                yards_to_go=self.state.yards_to_go,
                play_type="run",
                play_family=family.value,
                players_involved=[plabel],
                yards_gained=yards_gained,
                result=PlayResult.SAFETY.value,
                description=f"{ptag} {action} → tackled in end zone — SAFETY! (+2 defensive){mech_tag}",
                fatigue=round(stamina, 1),
            )

        if new_position >= 100 or self._red_zone_td_check(new_position, yards_gained, team):
            result = PlayResult.TOUCHDOWN
            yards_gained = 100 - self.state.field_position
            self.add_score(9)
            player.game_tds += 1
            player.game_rushing_tds += 1
            player.game_yards += yards_gained
            player.game_rushing_yards += yards_gained
            description = f"{ptag} {action} → {yards_gained} — TOUCHDOWN!{mech_tag}"
        elif yards_gained >= self.state.yards_to_go:
            result = PlayResult.FIRST_DOWN
            self.state.field_position = new_position
            self.state.down = 1
            self.state.yards_to_go = 20
            self.state.kick_mode = False
            player.game_yards += yards_gained
            player.game_rushing_yards += yards_gained
            description = f"{ptag} {action} → {yards_gained} — FIRST DOWN{mech_tag}"
        else:
            result = PlayResult.GAIN
            self.state.field_position = new_position
            self.state.down += 1
            self.state.yards_to_go -= yards_gained
            player.game_yards += yards_gained
            player.game_rushing_yards += yards_gained
            description = f"{ptag} {action} → {yards_gained}{mech_tag}"
            if self.state.down > 6:
                result = PlayResult.TURNOVER_ON_DOWNS
                self.change_possession()
                self.state.field_position = 100 - self.state.field_position
                description += " — TURNOVER ON DOWNS"

        # ── OL Block Credits ──
        # On positive-yard run plays, credit 1-2 OL with blocks.
        # Pancakes on big gainers (8+ yards).
        if yards_gained > 0:
            self._credit_ol_blocks(team, yards_gained)

        # In-game injury checks on ball carrier and tackler
        injury_note = ""
        carrier_inj = self.check_in_game_injury(player, play_type="run")
        if carrier_inj:
            injury_note += f" | {carrier_inj.narrative}"
        tackler_inj = self.check_defender_injury(tackler, play_type="tackle")
        if tackler_inj:
            injury_note += f" | {tackler_inj.narrative}"

        self.apply_stamina_drain(3)
        stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

        return Play(
            play_number=self.state.play_number,
            quarter=self.state.quarter,
            time=self.state.time_remaining,
            possession=self.state.possession,
            field_position=self.state.field_position,
            down=self.state.down,
            yards_to_go=self.state.yards_to_go,
            play_type="run",
            play_family=family.value,
            players_involved=[plabel],
            yards_gained=yards_gained,
            result=result.value,
            description=description + injury_note,
            fatigue=round(stamina, 1),
            play_signature=sig_detail,
        )

    def simulate_trick_play(self, family: PlayFamily = PlayFamily.TRICK_PLAY) -> Play:
        """Simulate a trick play — high-risk/high-reward misdirection.

        Trick plays disguise the true ball carrier or play direction. They include:
        - Halfback kick (HB takes handoff then kicks downfield)
        - Viper reverse (ball handed off, reversed to Viper going opposite way)
        - Flea flicker (handoff → pitch back to ZB who kicks)
        - Double reverse (two direction changes before the runner goes)
        - Statue of Liberty (fake kick setup, trailing back takes it)

        Integration: Called from simulate_play() when PlayFamily.TRICK_PLAY is selected.
        The play family weight is set in OFFENSE_STYLES (3-7% depending on style).
        Defense counters via play_family_modifiers["trick_play"] in DEFENSE_STYLES.
        """
        team = self.get_offensive_team()
        style = self._current_style()

        # Pick the trick play variant
        trick_variants = [
            {"name": "halfback_kick", "action": "HB kick", "positions": ["HB", "SB"], "fumble_rate": 0.015, "base_yards": (2.0, 4.0), "variance": 1.4},
            {"name": "viper_reverse", "action": "viper reverse", "positions": ["VP", "WB"], "fumble_rate": 0.018, "base_yards": (2.0, 4.5), "variance": 1.5},
            {"name": "flea_flicker", "action": "flea flicker", "positions": ["ZB", "HB"], "fumble_rate": 0.018, "base_yards": (2.0, 4.0), "variance": 1.4},
            {"name": "double_reverse", "action": "double reverse", "positions": ["WB", "HB", "VP"], "fumble_rate": 0.020, "base_yards": (2.5, 5.0), "variance": 1.6},
            {"name": "statue_of_liberty", "action": "statue of liberty", "positions": ["HB", "SB", "ZB"], "fumble_rate": 0.015, "base_yards": (2.0, 4.0), "variance": 1.4},
        ]
        variant = random.choice(trick_variants)
        # Field width: reverses come back to the side the defense left light.
        self._width_attack("counter" if "reverse" in variant["name"] else family.value)

        # Select primary ball carrier from eligible positions
        skill_pool = self._offense_skill(team)
        eligible = []
        for p in skill_pool:
            ptag_check = player_tag(p)
            if any(pos in ptag_check for pos in variant["positions"]):
                eligible.append(p)
        if not eligible:
            eligible = skill_pool[:5]
        carrier = random.choice(eligible)
        plabel = player_label(carrier)
        ptag = player_tag(carrier)
        carrier.game_touches += 1
        carrier.game_rush_carries += 1

        # Pick a secondary player involved in the trick
        secondary_pool = [p for p in skill_pool if p != carrier]
        secondary = random.choice(secondary_pool) if secondary_pool else carrier
        sec_tag = player_tag(secondary)

        # Base yardage calculation
        base_min, base_max = variant["base_yards"]
        base_center = random.uniform(base_min, base_max)
        base_yards = random.gauss(base_center, variant["variance"])

        # Carrier skill roll
        skill_bonus = self._player_skill_roll(carrier, play_type="run")
        base_yards += skill_bonus

        # ── V2.3: DC gameplan suppression on trick plays ──
        dc_gp_trick = self._def_dc_gameplan()
        dc_trick_supp = dc_gp_trick.get("trick", 1.0)
        base_yards *= dc_trick_supp

        # One defensive read path for every live offensive family. A read
        # blows up the disguise; otherwise the scheme matchup shapes the gain.
        defense_read = (V2_ENGINE_CONFIG.get("defensive_reads_enabled", True)
                        and self.get_defensive_read(family))
        if defense_read:
            base_yards = random.uniform(-8.0, -2.0)
        else:
            base_yards *= self._defense_style_multiplier(family)

        yards_gained = int(base_yards)
        yards_gained = max(-10, yards_gained)

        # Breakaway check on trick plays (only if defense didn't read it)
        if not defense_read:
            yards_gained = self._breakaway_check(yards_gained, team, family=family)

        was_explosive = False

        # Fumble check — trick plays involve extra ball handling
        fumble_rate = variant["fumble_rate"]
        fumble_rate *= self._ball_handling("fumble_mult")
        if defense_read:
            fumble_rate *= 1.5  # more likely to fumble when defense reads it

        fp = self.state.field_position

        if random.random() < fumble_rate:
            fumble_yards = random.randint(-3, max(1, yards_gained))
            fumble_spot = max(1, fp + fumble_yards)
            carrier.game_fumbles += 1
            carrier.game_yards += fumble_yards
            carrier.game_rushing_yards += fumble_yards
            recovered_by, is_bell = self._resolve_fumble_recovery(fumble_spot, carrier)

            if recovered_by == 'defense':
                self.change_possession()
                self.state.field_position = max(1, 100 - fumble_spot)
                self.state.down = 1
                self.state.yards_to_go = 20
                self.add_score(0.5)
                self.apply_stamina_drain(3)
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                return Play(
                    play_number=self.state.play_number,
                    quarter=self.state.quarter,
                    time=self.state.time_remaining,
                    possession=self.state.possession,
                    field_position=self.state.field_position,
                    down=1, yards_to_go=20,
                    play_type="trick_play", play_family=family.value,
                    players_involved=[plabel, player_label(secondary)],
                    yards_gained=fumble_yards,
                    result=PlayResult.FUMBLE.value,
                    description=f"{ptag} {variant['action']} via {sec_tag} → {fumble_yards} — FUMBLE! Defense recovers — BELL (+½)",
                    fatigue=round(stamina, 1),
                    fumble=True,
                )
            else:
                self.state.field_position = max(1, fumble_spot)
                self.state.down += 1
                self.state.yards_to_go = max(1, self.state.yards_to_go - max(0, fumble_yards))
                self.apply_stamina_drain(3)
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                if self.state.down > 6:
                    self.change_possession()
                    self.state.field_position = 100 - self.state.field_position
                    self.state.down = 1
                    self.state.yards_to_go = 20
                    return Play(
                        play_number=self.state.play_number,
                        quarter=self.state.quarter,
                        time=self.state.time_remaining,
                        possession=self.state.possession,
                        field_position=self.state.field_position,
                        down=1, yards_to_go=20,
                        play_type="trick_play", play_family=family.value,
                        players_involved=[plabel, player_label(secondary)],
                        yards_gained=fumble_yards,
                        result=PlayResult.TURNOVER_ON_DOWNS.value,
                        description=f"{ptag} {variant['action']} via {sec_tag} → FUMBLE recovered by offense but TURNOVER ON DOWNS",
                        fatigue=round(stamina, 1),
                        fumble=True,
                    )
                return Play(
                    play_number=self.state.play_number,
                    quarter=self.state.quarter,
                    time=self.state.time_remaining,
                    possession=self.state.possession,
                    field_position=self.state.field_position,
                    down=self.state.down, yards_to_go=self.state.yards_to_go,
                    play_type="trick_play", play_family=family.value,
                    players_involved=[plabel, player_label(secondary)],
                    yards_gained=fumble_yards,
                    result=PlayResult.GAIN.value,
                    description=f"{ptag} {variant['action']} via {sec_tag} → FUMBLE recovered by offense at {self.state.field_position}",
                    fatigue=round(stamina, 1),
                    fumble=True,
                )

        # V2.9: Late-down defensive intensity clamp
        yards_gained = self._late_down_defensive_clamp(yards_gained)
        # Normal outcome resolution
        new_position = min(100, fp + yards_gained)

        desc_parts = []
        if defense_read:
            desc_parts.append("DEFENSE READ")
        if was_explosive:
            desc_parts.append("EXPLOSIVE")
        mech_tag = f" [{', '.join(desc_parts)}]" if desc_parts else ""

        def_team = self.get_defensive_team()
        tackler = self._pick_def_tackler(def_team, yards_gained)
        tackler.game_tackles += 1
        self._credit_defender(tackler)

        # Drain energy: trick play carrier and tackler
        self.drain_player_energy(carrier, "carrier")
        self.drain_player_energy(tackler, "tackler")

        trick_tackle_red = self._tackle_reduction(tackler, yards_gained)
        yards_gained = max(-5, int(yards_gained - trick_tackle_red))
        new_position = min(100, fp + yards_gained)

        if new_position <= 0:
            carrier.game_yards += yards_gained
            carrier.game_rushing_yards += yards_gained
            self.change_possession()
            self.add_score(2)
            self.change_possession()
            self.apply_stamina_drain(3)
            stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
            self.state.field_position = V2_ENGINE_CONFIG.get("starting_yard_line", 20)
            self.state.down = 1
            self.state.yards_to_go = 20
            return Play(
                play_number=self.state.play_number,
                quarter=self.state.quarter,
                time=self.state.time_remaining,
                possession=self.state.possession,
                field_position=self.state.field_position,
                down=self.state.down, yards_to_go=self.state.yards_to_go,
                play_type="trick_play", play_family=family.value,
                players_involved=[plabel, player_label(secondary)],
                yards_gained=yards_gained,
                result=PlayResult.SAFETY.value,
                description=f"{ptag} {variant['action']} via {sec_tag} → tackled in end zone — SAFETY! (+2 defensive){mech_tag}",
                fatigue=round(stamina, 1),
            )

        if yards_gained <= 0:
            tackler.game_tfl += 1

        if new_position >= 100 or self._red_zone_td_check(new_position, yards_gained, team):
            result = PlayResult.TOUCHDOWN
            yards_gained = 100 - fp
            self.add_score(9)
            carrier.game_tds += 1
            carrier.game_rushing_tds += 1
            carrier.game_yards += yards_gained
            carrier.game_rushing_yards += yards_gained
            description = f"{ptag} {variant['action']} via {sec_tag} → {yards_gained} — TOUCHDOWN!{mech_tag}"
        elif yards_gained >= self.state.yards_to_go:
            result = PlayResult.FIRST_DOWN
            self.state.field_position = new_position
            self.state.down = 1
            self.state.yards_to_go = 20
            self.state.kick_mode = False
            carrier.game_yards += yards_gained
            carrier.game_rushing_yards += yards_gained
            description = f"{ptag} {variant['action']} via {sec_tag} → {yards_gained} — FIRST DOWN{mech_tag}"
        else:
            result = PlayResult.GAIN
            self.state.field_position = new_position
            self.state.down += 1
            self.state.yards_to_go -= yards_gained
            carrier.game_yards += yards_gained
            carrier.game_rushing_yards += yards_gained
            description = f"{ptag} {variant['action']} via {sec_tag} → {yards_gained}{mech_tag}"
            if self.state.down > 6:
                result = PlayResult.TURNOVER_ON_DOWNS
                self.change_possession()
                self.state.field_position = 100 - self.state.field_position
                description += " — TURNOVER ON DOWNS"

        injury_note = ""
        carrier_inj = self.check_in_game_injury(carrier, play_type="run")
        if carrier_inj:
            injury_note += f" | {carrier_inj.narrative}"
        tackler_inj = self.check_defender_injury(tackler, play_type="tackle")
        if tackler_inj:
            injury_note += f" | {tackler_inj.narrative}"

        self.apply_stamina_drain(3)
        stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

        return Play(
            play_number=self.state.play_number,
            quarter=self.state.quarter,
            time=self.state.time_remaining,
            possession=self.state.possession,
            field_position=self.state.field_position,
            down=self.state.down,
            yards_to_go=self.state.yards_to_go,
            play_type="trick_play",
            play_family=family.value,
            players_involved=[plabel, player_label(secondary)],
            yards_gained=yards_gained,
            result=result.value,
            description=description + injury_note,
            fatigue=round(stamina, 1),
        )

    def simulate_lateral_chain(self, family: PlayFamily = PlayFamily.LATERAL_SPREAD) -> Play:
        team = self.get_offensive_team()
        style = self._current_style()

        chain_length = random.randint(2, 5)
        skill_pool = self._offense_skill(team)
        from .clinic_playbook import lateral_length
        target = lateral_length(getattr(self, "_active_offensive_plan", None), len(skill_pool))
        if target is not None:
            chain_length = target
            if self._offensive_plan_event is not None:
                self._offensive_plan_event["clinic_transfer_target"] = target
        # Weighted selection for the lateral chain — spread touches across the roster
        _lat_count = min(chain_length + (1 if target is not None else 0), len(skill_pool))
        _lat_weights = [max(1.0, (_old(p.speed) + _old(getattr(p, 'lateral_skill', 35))) / 2.0 - 40) for p in skill_pool]
        _lat_weights = self._spread_the_love_offense(skill_pool, _lat_weights)
        players_involved = []
        _remaining_pool = list(skill_pool)
        _remaining_weights = list(_lat_weights)
        for _ in range(_lat_count):
            if not _remaining_pool:
                break
            pick = random.choices(_remaining_pool, weights=_remaining_weights, k=1)[0]
            players_involved.append(pick)
            idx = _remaining_pool.index(pick)
            _remaining_pool.pop(idx)
            _remaining_weights.pop(idx)
        # A cross code call names who handles the ball and in what order:
        # Zeroback to Halfback and back on a Wall Return, a released lineman
        # on an Anchor Release (engine/cross_code.py).
        cross = self._cross_call(family.value)
        designed_chain = False
        if cross.get("chain"):
            designed = [self._cross_role(pos, skill_pool) for pos in cross["chain"]]
            designed = [p for p in designed if p is not None]
            if len(designed) >= 2 and len({id(p) for p in designed}) >= 2:
                players_involved = designed
                chain_length = len(designed) - 1
                target = None
                designed_chain = True
        chain_tags = " → ".join(player_tag(p) for p in players_involved)
        chain_labels = [player_label(p) for p in players_involved]
        # Field width: the chain swings toward one side of the field.
        planned_lane = (self._planned_choice("lane")
                        if family.value == self._planned_choice("family") else None)
        width = self._width_attack(family.value, planned=planned_lane)

        # ── Lateral interception check ──
        # Defenders can read the lateral and pick it off.
        # ~3% base per lateral in the chain, modified by defender awareness
        # vs thrower lateral skill. Laterals are risky — chaos breeds turnovers.
        def_team = self.get_defensive_team()
        lateral_defenders = self._get_defenders_by_group(def_team)["all"]
        avg_def_awareness = sum(getattr(p, "awareness", 70) for p in lateral_defenders) / max(1,len(lateral_defenders))

        # V4: Style-aware lateral pursuit quality modifier
        _lat_pursuit_mod = self.compute_lateral_pursuit_quality(def_team)

        # V2.3: Gameday manager INT reduction — better situational coaching
        # reduces turnover rate on risky plays
        _off_mods_lat = self._coaching_mods()
        _gm_int_red = _off_mods_lat.get("classification_effects", {}).get("int_chance_reduction", 1.0)

        for lat_idx in range(chain_length):
            thrower = players_involved[lat_idx] if lat_idx < len(players_involved) else players_involved[-1]
            thrower_skill = getattr(thrower, 'lateral_skill', 70)
            int_chance = 0.05 * (1 + (scale_rating(avg_def_awareness, "rescale_turnovers") - 70) / 100) * (1 - (scale_rating(thrower_skill, "rescale_turnovers") - 70) / 200)
            int_chance *= _gm_int_red
            int_chance *= self._def_sig("lateral_int")
            # V4: Pursuit quality scales INT/fumble chance
            int_chance *= _lat_pursuit_mod
            trap = self._active_dc_call()
            if trap.get("package_id") == "chaos_lateral_trap":
                strength = trap.get("package_strength", 0.0)
                int_chance *= 1 + strength * (-.30 if lat_idx == 0 else .70)
            elif trap.get("package_id") == "cape_cod_trap":
                # The chain runs into the sideline: each later pitch is closer
                # to the converging defenders.
                strength = trap.get("package_strength", 0.0)
                int_chance *= 1 + strength * .35 * lat_idx
            elif trap.get("package_id") == _XC.D_STAGGER and lat_idx >= 1:
                # A defender sits at the second runner's depth.
                int_chance *= 1 + trap.get("package_strength", 0.0) * .50
            int_chance = max(0.025, min(0.15 if trap.get("package_id") == "chaos_lateral_trap" else 0.10, int_chance))
            if random.random() < int_chance:
                if target is not None and self._offensive_plan_event is not None:
                    self._offensive_plan_event["clinic_intercepted_transfer"] = lat_idx + 1
                # Lateral intercepted — turnover at the interception spot
                int_spot = self.state.field_position + random.randint(0, 3)
                self.change_possession()
                raw_fp = max(1, 100 - int_spot)

                # Pick the interceptor (exclude injured/benched defenders)
                int_candidates = lateral_defenders
                int_weights = [getattr(p, 'awareness', 70) + p.speed for p in int_candidates]
                int_weights = self._spread_the_love_defense(int_candidates, int_weights)
                interceptor = random.choices(int_candidates, weights=int_weights, k=1)[0]
                interceptor.game_lateral_interceptions += 1
                self._credit_defender(interceptor)
                self.drain_player_energy(interceptor, "carrier")
                int_tag = player_tag(interceptor)

                # INT return — laterals intercepted in the open field.
                # Reduced from 35+talent*25 to rein in pick-six frequency.
                int_speed = interceptor.speed
                int_agility = getattr(interceptor, 'agility', 75)
                return_talent = (scale_rating(int_speed * 0.6 + int_agility * 0.4, "rescale_yac") - 60) / 40
                return_yards = max(0, int(random.gauss(20 + return_talent * 18, 15)))
                return_yards = self._turnover_return(return_yards)
                new_fp = min(100, raw_fp + return_yards)

                self.apply_stamina_drain(4)
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

                if new_fp >= 100:
                    # Pick-six from lateral interception
                    self.state.field_position = 25
                    self.state.down = 1
                    self.state.yards_to_go = 20
                    self.add_score(9)
                    interceptor.game_int_return_tds += 1
                    return Play(
                        play_number=self.state.play_number,
                        quarter=self.state.quarter,
                        time=self.state.time_remaining,
                        possession=self.state.possession,
                        field_position=self.state.field_position,
                        down=1,
                        yards_to_go=20,
                        play_type="lateral_chain",
                        play_family=family.value,
                        players_involved=chain_labels,
                        yards_gained=0,
                        result=PlayResult.INT_RETURN_TD.value,
                        description=f"{chain_tags} lateral — INTERCEPTED by {int_tag}! Returned {return_yards} for TOUCHDOWN!",
                        fatigue=round(stamina, 1),
                        laterals=chain_length,
                    )
                else:
                    self.state.field_position = new_fp
                    self.state.down = 1
                    self.state.yards_to_go = 20
                    return Play(
                        play_number=self.state.play_number,
                        quarter=self.state.quarter,
                        time=self.state.time_remaining,
                        possession=self.state.possession,
                        field_position=self.state.field_position,
                        down=1,
                        yards_to_go=20,
                        play_type="lateral_chain",
                        play_family=family.value,
                        players_involved=chain_labels,
                        yards_gained=0,
                        result=PlayResult.LATERAL_INTERCEPTED.value,
                        description=f"{chain_tags} lateral — INTERCEPTED by {int_tag}! Returned {return_yards} yds to the {new_fp}",
                        fatigue=round(stamina, 1),
                        laterals=chain_length,
                    )

        # ── Lateral fumble check ──
        base_lateral_fumble = 0.12
        fumble_prob = base_lateral_fumble + (chain_length - 2) * 0.05
        if target is not None:
            from .clinic_playbook import compound_fumble_probability
            fumble_prob = compound_fumble_probability(chain_length, base_lateral_fumble)
        fumble_prob *= self._ball_handling("lateral_fumble_mult")

        lateral_success_bonus = style.get("lateral_success_bonus", 0.0)
        fumble_prob *= (1 - lateral_success_bonus)
        fumble_prob *= style.get("lateral_risk", 1.0)
        trap = self._active_dc_call()
        if trap.get("package_id") == "cape_cod_trap":
            fumble_prob *= 1 + trap.get("package_strength", 0.0) * .10 * max(0, chain_length - 1)
        if designed_chain:
            # Named handlers: the weakest pair of hands on the chain decides
            # how often it comes loose (a lineman's hands show here).
            worst = min(_old(getattr(p, "hands", 35)) for p in players_involved[1:])
            fumble_prob *= 1 + max(0.0, 70 - worst) / 60.0
        fumble_prob = max(0.05, min(0.40, fumble_prob))
        if target is not None and self._offensive_plan_event is not None:
            self._offensive_plan_event["clinic_fumble_probability"] = round(fumble_prob, 4)

        if random.random() < fumble_prob:
            yards_gained = random.randint(-5, 8)
            old_pos = self.state.field_position

            fumbler = random.choice(players_involved)
            fumbler.game_fumbles += 1

            recovered_by, is_bell = self._resolve_fumble_recovery(self.state.field_position, fumbler)

            if recovered_by == 'defense':
                self.change_possession()
                self.state.field_position = max(1, 100 - old_pos)
                self.state.down = 1
                self.state.yards_to_go = 20
                self.add_score(0.5)

                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                return Play(
                    play_number=self.state.play_number,
                    quarter=self.state.quarter,
                    time=self.state.time_remaining,
                    possession=self.state.possession,
                    field_position=self.state.field_position,
                    down=1,
                    yards_to_go=20,
                    play_type="lateral_chain",
                    play_family=family.value,
                    players_involved=chain_labels,
                    yards_gained=yards_gained,
                    result=PlayResult.FUMBLE.value,
                    description=f"{chain_tags} lateral → FUMBLE by {player_tag(fumbler)}! Defense recovers — BELL (+½)",
                    fatigue=round(stamina, 1),
                    laterals=chain_length,
                    fumble=True,
                )
            else:
                recovery_yds = random.randint(-2, max(0, yards_gained))
                fumble_spot = max(1, old_pos + recovery_yds)
                self.state.field_position = fumble_spot
                self.state.down += 1
                self.state.yards_to_go = max(1, self.state.yards_to_go - max(0, recovery_yds))

                if self.state.down > 6:
                    self.change_possession()
                    self.state.field_position = 100 - self.state.field_position
                    self.state.down = 1
                    self.state.yards_to_go = 20
                    stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                    return Play(
                        play_number=self.state.play_number,
                        quarter=self.state.quarter,
                        time=self.state.time_remaining,
                        possession=self.state.possession,
                        field_position=self.state.field_position,
                        down=1, yards_to_go=20,
                        play_type="lateral_chain",
                        play_family=family.value,
                        players_involved=chain_labels,
                        yards_gained=0,
                        result=PlayResult.TURNOVER_ON_DOWNS.value,
                        description=f"{chain_tags} lateral → FUMBLE recovered by offense but TURNOVER ON DOWNS",
                        fatigue=round(stamina, 1),
                        laterals=chain_length,
                        fumble=True,
                    )

                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                return Play(
                    play_number=self.state.play_number,
                    quarter=self.state.quarter,
                    time=self.state.time_remaining,
                    possession=self.state.possession,
                    field_position=self.state.field_position,
                    down=self.state.down,
                    yards_to_go=self.state.yards_to_go,
                    play_type="lateral_chain",
                    play_family=family.value,
                    players_involved=chain_labels,
                    yards_gained=max(0, recovery_yds),
                    result=PlayResult.GAIN.value,
                    description=f"{chain_tags} lateral → FUMBLE recovered by offense at {self.state.field_position}",
                    fatigue=round(stamina, 1),
                    laterals=chain_length,
                    fumble=True,
                )

        # Drain energy from all lateral participants
        for p in players_involved:
            self.drain_player_energy(p, "lateral")

        # Lateral yards: chaotic but meaningful. Base yards reflect the
        # lateral creating confusion and open-field running opportunities.
        # Longer chains are riskier but create more space when they work.
        base_yards = random.gauss(3.0, 2.5)
        lateral_bonus = chain_length * 1.2

        # Skill roll from the final ball carrier (lateral skill matters)
        ball_carrier_for_roll = players_involved[-1] if players_involved else None
        if ball_carrier_for_roll:
            skill_bonus = self._player_skill_roll(ball_carrier_for_roll, play_type="lateral")
            base_yards += skill_bonus

        # Late-down urgency: lateral chains get modest boost
        if self.state.down >= 4:
            ytg = self.state.yards_to_go
            urgency_boost = {4: 1.5, 5: 1.5, 6: 1.2}.get(self.state.down, 1.2)
            base_yards += urgency_boost

        yards_gained = int(base_yards + lateral_bonus)
        # ── Formation lateral modifier ──
        yards_gained += int(self._formation_yard_modifier("lateral_spread"))
        # V4: Pursuit quality suppresses lateral yardage
        if yards_gained > 0 and _lat_pursuit_mod > 1.0:
            yards_gained = max(0, int(yards_gained / _lat_pursuit_mod))
        yards_gained = max(-5, min(25, yards_gained))

        # A chain needs room to work. Each lateral moves the ball across the
        # field; a chain that runs out of room before the sideline is
        # squeezed. One with room to spare gets the side's full value.
        travel = chain_length * random.uniform(4.0, 7.0)
        space = width["room"]
        if travel > space - 1.0:
            width["squeezed"] = True
            travel = space
            if yards_gained > 0:
                yards_gained = int(yards_gained * 0.6)
        elif yards_gained > 0:
            yards_gained = max(0, round(yards_gained * (1 + 1.2 * width["value"])))
        width["lateral_travel"] = round(travel, 1)

        lat_def_team = self.get_defensive_team()
        lat_tackler = self._pick_def_tackler(lat_def_team, yards_gained)
        lat_tackler.game_tackles += 1
        self._credit_defender(lat_tackler)
        self.drain_player_energy(lat_tackler, "tackler")

        # Tackling reduces lateral chain yards
        lat_tackle_red = self._tackle_reduction(lat_tackler, yards_gained)
        yards_gained = max(-5, int(yards_gained - lat_tackle_red))

        # ── V2.3: DC gameplan suppression on lateral chains ──
        dc_gp_lat = self._def_dc_gameplan()
        dc_lat_supp = dc_gp_lat.get("lateral", 1.0)
        if dc_lat_supp != 1.0 and yards_gained > 0:
            yards_gained = max(0, int(yards_gained * dc_lat_supp))

        # The lateral chain is not a running contest; apply its scheme/read
        # factors here instead of double-counting a run-family roll.
        if yards_gained > 0:
            yards_gained = max(0, round(yards_gained * self._defense_style_multiplier(family)
                                         * self._defense_read_yard_multiplier(family)
                                         * (1.0 + self._called_run_delta(family))))

        if yards_gained <= 0:
            lat_tackler.game_tfl += 1

        # Breakaway check on lateral chains
        yards_gained = self._breakaway_check(yards_gained, team)

        # V2.9: Late-down defensive intensity clamp
        yards_gained = self._late_down_defensive_clamp(yards_gained)
        new_position = min(100, self.state.field_position + yards_gained)

        for p in players_involved:
            p.game_touches += 1
        for i, p in enumerate(players_involved):
            if i < len(players_involved) - 1:
                p.game_laterals_thrown += 1
                p.game_lateral_assists += 1
            if i > 0:
                p.game_lateral_receptions += 1
        ball_carrier = players_involved[-1]

        is_td = new_position >= 100 or self._red_zone_td_check(new_position, yards_gained, team)
        if is_td:
            result = PlayResult.TOUCHDOWN
            yards_gained = 100 - self.state.field_position
            self.add_score(9)
            ball_carrier.game_tds += 1
            ball_carrier.game_lateral_tds += 1
            ball_carrier.game_yards += yards_gained
            ball_carrier.game_lateral_yards += yards_gained
            ball_carrier.game_rushing_yards += yards_gained
            description = f"{chain_tags} lateral → {yards_gained} — TOUCHDOWN!"
        elif yards_gained >= self.state.yards_to_go:
            result = PlayResult.FIRST_DOWN
            self.state.field_position = new_position
            self.state.down = 1
            self.state.yards_to_go = 20
            self.state.kick_mode = False
            ball_carrier.game_yards += yards_gained
            ball_carrier.game_lateral_yards += yards_gained
            ball_carrier.game_rushing_yards += yards_gained
            description = f"{chain_tags} lateral → {yards_gained} — FIRST DOWN"
        else:
            result = PlayResult.GAIN
            self.state.field_position = new_position
            self.state.down += 1
            self.state.yards_to_go -= yards_gained
            ball_carrier.game_yards += yards_gained
            ball_carrier.game_lateral_yards += yards_gained
            ball_carrier.game_rushing_yards += yards_gained
            description = f"{chain_tags} lateral → {yards_gained}"

            if self.state.down > 6:
                result = PlayResult.TURNOVER_ON_DOWNS
                self.change_possession()
                self.state.field_position = 100 - self.state.field_position
                description += " — TURNOVER ON DOWNS"

        # In-game injury check on ball carrier and tackler
        injury_note = ""
        carrier_inj = self.check_in_game_injury(ball_carrier, play_type="lateral")
        if carrier_inj:
            injury_note += f" | {carrier_inj.narrative}"
        tackler_inj = self.check_defender_injury(lat_tackler, play_type="tackle")
        if tackler_inj:
            injury_note += f" | {tackler_inj.narrative}"

        self.apply_stamina_drain(5)
        stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

        return Play(
            play_number=self.state.play_number,
            quarter=self.state.quarter,
            time=self.state.time_remaining,
            possession=self.state.possession,
            field_position=self.state.field_position,
            down=self.state.down,
            yards_to_go=self.state.yards_to_go,
            play_type="lateral_chain",
            play_family=family.value,
            players_involved=chain_labels,
            yards_gained=yards_gained,
            result=result.value,
            description=description + injury_note,
            fatigue=round(stamina, 1),
            laterals=chain_length,
        )

    def simulate_kick_pass(self, family: PlayFamily = PlayFamily.KICK_PASS) -> Play:
        team = self.get_offensive_team()
        style = self._current_style()

        kicker_pool = self._kicker_candidates(team)
        kicker = max(kicker_pool, key=lambda p: p.kick_accuracy)
        skill = self._offense_skill(team)
        # A cross code call can move the kick to another distributor (the
        # Halfback who took the snap on a Twin Trigger) and name the
        # receivers it is built for (engine/cross_code.py).
        cross = self._cross_call("kick_pass")
        if cross.get("distributor"):
            alt = self._cross_role(cross["distributor"], skill)
            if alt is not None:
                kicker = alt
        eligible_receivers = [p for p in skill if p != kicker]
        if not eligible_receivers:
            eligible_receivers = [p for p in skill]
        if cross.get("target"):
            named = [p for p in eligible_receivers
                     if p.position in cross["target"] or _plays_as(p) in cross["target"]]
            if named:
                eligible_receivers = named
        if cross.get("target_not"):
            rest = [p for p in eligible_receivers if p.position not in cross["target_not"]]
            if rest:
                eligible_receivers = rest
        # Weighted random selection: favour hands+speed but spread targets.
        # Players who already have many receptions get a usage decay so the
        # offense doesn't force-feed a single receiver all game.
        _recv_weights = []
        for _r in eligible_receivers:
            _base_w = max(1.0, (_r.hands + _r.speed) / 2.0 - 40)
            # Usage decay: halve weight per 3 prior receptions (was 4)
            _prior = getattr(_r, "game_kick_pass_receptions", 0)
            _decay = 0.5 ** (_prior / 3.0)
            _recv_weights.append(max(0.1, _base_w * _decay))
        _recv_weights = self._spread_the_love_offense(eligible_receivers, _recv_weights, for_receiving=True)
        # The same preference applies to a receiver without inventing a
        # player or bypassing the existing eligibility and usage limits.
        from .coach_tactics import apply_featured_position_bias
        tactics = self._current_oc_tactics()
        if tactics:
            _recv_weights = apply_featured_position_bias(
                eligible_receivers, _recv_weights,
                tactics["featured_position"], tactics["authority"])
        receiver = random.choices(eligible_receivers, weights=_recv_weights, k=1)[0]
        self._touch_star(receiver)
        if tactics and receiver.position == tactics["featured_position"]:
            self._coach_tactics_usage[self.state.possession]["featured_targets"] += 1

        kicker_tag = player_tag(kicker)
        receiver_tag = player_tag(receiver)
        kicker_lbl = player_label(kicker)
        receiver_lbl = player_label(receiver)

        # ── Sub-family selection ──
        subfamily = self._select_kick_pass_subfamily(kicker)
        sf_label = subfamily.value.replace("_", " ")
        from .offensive_concepts import KICK_AND_FOLLOW, follow_read

        plan = self._offensive_plan_event or {}
        follow = plan.get("package_id") == KICK_AND_FOLLOW and subfamily == KickPassSubFamily.KICK_LATERAL
        # Up Back Across: kick to the Wingback, back to the Slotback, and on
        # to the Halfback only if the Slotback's lane is closing.
        up_back = bool(cross.get("support")) and subfamily == KickPassSubFamily.KICK_LATERAL
        up_back_chain = []
        if up_back:
            up_back_chain = [p for p in (self._cross_role(pos, skill) for pos in cross["support"])
                             if p is not None and p is not receiver and p is not kicker]
            follow = True
        support = None
        if up_back:
            support = up_back_chain[0] if up_back_chain else None
        elif follow:
            support = max(
                (p for p in skill if p is not receiver and p is not kicker),
                key=lambda p: (p.speed + p.hands) * (0.5 + p.game_energy / 200),
                default=None,
            )

        # ── Player-driven kick distance (per sub-family) ──
        kp_power = getattr(kicker, 'kick_power', 70)
        kp_accuracy = kicker.kick_accuracy

        if subfamily == KickPassSubFamily.QUICK_KICK or subfamily == KickPassSubFamily.KICK_LATERAL:
            # V2.9: Reduced base (was 5-8)
            base_dist = random.randint(3, 6)
            power_bonus = max(0.0, (scale_rating(kp_power, "rescale_yac") - 60) / 80.0) * 2
            acc_bonus = max(0.0, (scale_rating(kp_accuracy, "rescale_yac") - 70) / 60.0) * 1.5
            kick_distance = max(2, int(base_dist + power_bonus + acc_bonus))
        elif subfamily == KickPassSubFamily.TERRITORY:
            # V2.9: Reduced base (was 10-16) and bonuses
            base_dist = random.randint(7, 12)
            power_bonus = max(0.0, (scale_rating(kp_power, "rescale_yac") - 65) / 70.0) * 3.5
            acc_bonus = max(0.0, (scale_rating(kp_accuracy, "rescale_yac") - 65) / 70.0) * 2
            kick_distance = max(5, int(base_dist + power_bonus + acc_bonus))
        else:  # BOMB
            # V2.9: Reduced base (was 22-30) and power bonus
            base_dist = random.randint(18, 25)
            power_bonus = max(0.0, (scale_rating(kp_power, "rescale_yac") - 70) / 60.0) * 8
            kick_distance = max(14, int(base_dist + power_bonus))

        # Late-down targeting: bias distance toward yards_to_go
        if self.state.down >= 4:
            ytg = self.state.yards_to_go
            target = max(5, min(kick_distance + 8, ytg + 3))
            blend = {4: 0.45, 5: 0.35, 6: 0.30}.get(self.state.down, 0.30)
            kick_distance = int(kick_distance * blend + target * (1 - blend))
            kick_distance = max(3, kick_distance)

        # ── H2H contest-based completion probability ──
        def_team = self.get_defensive_team()
        # Field width: the side the kick is aimed at sets who covers it.
        planned_lane = (self._planned_choice("lane")
                        if subfamily.value == self._planned_choice("kick_pass") else None)
        width = self._width_attack(family.value, planned=planned_lane)
        rush_plan = self._plan_kick_pass_rush(team, def_team)
        contest_prob, matched_defender = self._contest_kick_pass_prob(
            kicker, receiver, def_team, subfamily=subfamily)
        # Distance penalty: longer kicks are harder to complete
        # Sub-family aware: Bombs already have low base prob, less extra penalty
        if subfamily == KickPassSubFamily.BOMB:
            distance_penalty = max(0.0, (kick_distance - 28) * 0.01)
        elif subfamily == KickPassSubFamily.TERRITORY:
            distance_penalty = max(0.0, (kick_distance - 14) * 0.015)
        else:
            distance_penalty = max(0.0, (kick_distance - 8) * 0.02)
        if plan.get("design", {}).get("phase") == "switch" and subfamily == KickPassSubFamily.TERRITORY:
            # Extra flight across the field gives coverage time to recover.
            distance_penalty += 0.025
        completion_prob = max(0.08, min(0.92, contest_prob - distance_penalty))

        # ── Formation shell modifier on completion ──
        formation_kp_adj = self._formation_kick_pass_modifier(subfamily)
        completion_prob = max(0.08, min(0.92, completion_prob + formation_kp_adj))

        # ── East Coast: rhythm_escalation — 3+ consecutive completions → +5% accuracy ──
        style_name = self._current_style_name()
        if style_name == "east_coast" and style.get("rhythm_escalation", False):
            if self._drive_consecutive_completions >= 3:
                completion_prob = min(0.92, completion_prob + 0.05)

        # ── East Coast: possession_drive_bonus — drives 6+ plays → +8% conversion ──
        if style_name == "east_coast":
            poss_bonus = style.get("possession_drive_bonus", 0.0)
            if poss_bonus > 0 and self.drive_play_count >= 6:
                completion_prob = min(0.92, completion_prob + poss_bonus)

        # ── Shock & Awe: deep_shot_bonus — +8% completion on Bombs ──
        if style_name == "shock_and_awe":
            deep_bonus = style.get("deep_shot_bonus", 0.0)
            if deep_bonus > 0 and subfamily == KickPassSubFamily.BOMB:
                completion_prob = min(0.92, completion_prob + deep_bonus)

        # Tactical matchup/coverage affects the chance of completing a kick,
        # not its travel distance. Apply one scheme effect per kick pass.
        if V2_ENGINE_CONFIG.get("defense_scheme_effects_enabled", True):
            completion_prob *= self._defense_style_multiplier(family)
            coverage = self._scheme_kick_pass_coverage()
            completion_prob -= coverage * 0.25
        completion_prob *= self._defense_read_yard_multiplier(family)
        # Coverage space is the cost of committing extra actual players.
        from .defensive_commitments import COVERAGE_DELTA
        coverage_cost = COVERAGE_DELTA[len(rush_plan["rushers"])]
        package_delta = self._called_kick_delta(subfamily)
        # Room and numbers on the target side matter most for short kicks.
        width_scale = {KickPassSubFamily.QUICK_KICK: 0.5, KickPassSubFamily.KICK_LATERAL: 0.5,
                       KickPassSubFamily.TERRITORY: 0.3}.get(subfamily, 0.15)
        width_delta = width_scale * width["value"]
        completion_prob = max(0.08, min(0.92, completion_prob + coverage_cost + package_delta
                                        + width_delta))
        # A receiver in motion at the snap gets a running start on her route.
        _ctx = getattr(self, "_presnap_ctx", None)
        if _ctx and (receiver.name in _ctx["mover_names"]
                     or (_ctx["seagull_slide"] and receiver.name == _ctx["seagull_line"])):
            completion_prob = min(0.92, completion_prob + V2_ENGINE_CONFIG.get("motion_route_start", 0.03))

        kicker.game_kick_passes_thrown += 1
        kicker.game_touches += 1
        # Per-sub-family thrown stat
        _sf_thrown_attr = {
            KickPassSubFamily.QUICK_KICK: "game_quick_kicks_thrown",
            KickPassSubFamily.TERRITORY: "game_territory_kicks_thrown",
            KickPassSubFamily.BOMB: "game_bombs_thrown",
            KickPassSubFamily.KICK_LATERAL: "game_kick_laterals_thrown",
        }
        _sf_attr = _sf_thrown_attr.get(subfamily)
        if _sf_attr:
            setattr(kicker, _sf_attr, getattr(kicker, _sf_attr, 0) + 1)

        stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

        # ── Pass Rush / Sack Check (V4: style-aware sack probability model) ──
        sack_def_team = self.get_defensive_team()
        sack_base_rate, rusher, _sack_blocker = self.compute_sack_probability(
            team, sack_def_team, subfamily,
            formation=getattr(self, '_current_formation', 'split'))
        # ── Shock & Awe: sack_vulnerability — +6% sack rate (long drops) ──
        if style_name == "shock_and_awe":
            sack_vuln = style.get("sack_vulnerability", 0.0)
            sack_base_rate += sack_vuln
        sack_base_rate = max(0.02, min(0.25 + .035*max(0,len(rush_plan["rushers"])-4), sack_base_rate)) if rush_plan["rushers"] else 0.0

        # One rush contest: sack, non-sack hurry, or clean release. The
        # hurry band shares the same protection/release probability as sacks.
        rush_roll = random.random()
        # The contest decides pressure; sack_rate_scale decides how much of
        # it ends in a sack.  Unscaled, 12.5% of kick passes were sacks (about
        # twice the 6 to 7% of dropbacks in football) with pressure on 32%.
        hurry_threshold = min(0.75, sack_base_rate * 2.5)
        sack_base_rate *= V2_ENGINE_CONFIG.get("sack_rate_scale", 1.0)
        for committed in rush_plan["rushers"]:
            self.drain_player_energy(committed, "lineman")
            if (self._active_dc_call().get("package_id") == "predator_exhaustion_press"):
                self.drain_player_energy(committed, "lineman")
        rush_outcome = ("sack" if rush_roll < sack_base_rate else
                        "hurry" if rush_roll < hurry_threshold else "clean")
        if self._rush_event is not None:
            self._rush_event.update(outcome=rush_outcome,
                pressure=rush_outcome != "clean", sack_probability=sack_base_rate,
                completion_before=completion_prob, coverage_cost=coverage_cost,
                package_coverage_delta=package_delta,
                matched_coverage_defender=player_label(matched_defender) if matched_defender else None,
                completed=False)
        if rush_outcome == "hurry":
            completion_prob = max(0.08, completion_prob * 0.85)
            # One hurry outcome, one credit, to a player actually rushing.
            # The old late-incompletion roll could create phantom hurries
            # unrelated to the single resolved pressure contest.
            if rusher is not None:
                rusher.game_hurries += 1
                rusher.game_plays_involved += 1
        if self._rush_event is not None:
            self._rush_event["completion_after"] = completion_prob
        if rush_outcome == "sack":
            sack_yards = random.randint(3, 8)
            # The rusher we already matched in the H2H gets the sack credit
            sacker = rusher if rusher else self._defense_players(sack_def_team)[0]
            sacker.game_sacks += 1
            sacker.game_tackles += 1
            self._credit_defender(sacker)
            sacker.game_plays_involved += 1
            self.drain_player_energy(kicker, "kick_pass")
            self.drain_player_energy(sacker, "tackler")

            new_fp = max(1, self.state.field_position - sack_yards)
            if new_fp <= 0:
                self.change_possession()
                self.state.field_position = 25
                self.state.down = 1
                self.state.yards_to_go = 20
                self.add_score(2)
                self.apply_stamina_drain(4)
                stamina_s = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                return Play(
                    play_number=self.state.play_number, quarter=self.state.quarter,
                    time=self.state.time_remaining, possession=self.state.possession,
                    field_position=self.state.field_position, down=1, yards_to_go=20,
                    play_type="kick_pass", play_family=family.value, kick_pass_subfamily=subfamily.value,
                    players_involved=[kicker_lbl], yards_gained=-sack_yards,
                    result=PlayResult.SAFETY.value,
                    description=f"{kicker_tag} SACKED by {player_tag(sacker)} for -{sack_yards} — SAFETY!",
                    fatigue=round(stamina_s, 1),
                )

            sack_loss = self.state.field_position - new_fp
            self.state.field_position = new_fp
            self.state.down += 1
            # The line to gain does not move, so the distance grows by
            # the yards lost behind the line.
            self.state.yards_to_go += sack_loss
            sack_result = PlayResult.GAIN
            sack_desc = f"{kicker_tag} SACKED by {player_tag(sacker)} for -{sack_yards}"
            if self.state.down > 6:
                sack_result = PlayResult.TURNOVER_ON_DOWNS
                self.change_possession()
                self.state.field_position = 100 - self.state.field_position
                self.state.down = 1
                self.state.yards_to_go = 20
                sack_desc += " — TURNOVER ON DOWNS"

            self.apply_stamina_drain(3)
            stamina_s = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
            return Play(
                play_number=self.state.play_number, quarter=self.state.quarter,
                time=self.state.time_remaining, possession=self.state.possession,
                field_position=self.state.field_position,
                down=self.state.down, yards_to_go=self.state.yards_to_go,
                play_type="kick_pass", play_family=family.value, kick_pass_subfamily=subfamily.value,
                players_involved=[kicker_lbl], yards_gained=-sack_yards,
                result=sack_result.value,
                description=sack_desc,
                fatigue=round(stamina_s, 1),
            )

        # ── OL Protection Credits on KP ──
        # Even on non-sack plays, OL earns block credits for protection
        ol_players = [p for p in team.players if p.position == "Offensive Line"
                      and p.name not in self._unavailable_in_game(team)]
        if ol_players and random.random() < 0.35:
            self._credit_ol_blocks(team, 3)

        roll = random.random()
        if self._rush_event is not None:
            self._rush_event["completed"] = roll < completion_prob
        if roll < completion_prob:
            # Hot streak: kicker completed → streak continues
            self._update_player_streak(kicker, True)
            self._drive_consecutive_completions += 1
            kicker.game_kick_passes_completed += 1
            receiver.game_kick_pass_receptions += 1
            receiver.game_touches += 1
            # Per-sub-family completion stat
            _sf_comp_attr = {
                KickPassSubFamily.QUICK_KICK: "game_quick_kicks_completed",
                KickPassSubFamily.TERRITORY: "game_territory_kicks_completed",
                KickPassSubFamily.BOMB: "game_bombs_completed",
                KickPassSubFamily.KICK_LATERAL: "game_kick_laterals_completed",
            }
            _sf_c_attr = _sf_comp_attr.get(subfamily)
            if _sf_c_attr:
                setattr(kicker, _sf_c_attr, getattr(kicker, _sf_c_attr, 0) + 1)

            if up_back:
                give = support is not None and not _XC.immediate_tackle(receiver, matched_defender)
            else:
                give = follow and follow_read(receiver, support, matched_defender)
            if follow:
                plan["read"] = "lateral" if give else "keep"
                if support is not None:
                    plan["support_runner"] = player_label(support)
                if not give:
                    sf_label = "Up Back Across (held)" if up_back else "Viper Trail (keep)"
            # A keep uses normal YAC. A called lateral uses the existing
            # loose ball and interception rules with one support runner.
            if subfamily == KickPassSubFamily.KICK_LATERAL and (not follow or give):
                catch_spot = min(99, self.state.field_position + kick_distance)
                # Lateral chain entry quality: receiver's lateral_skill gates it
                recv_lat_skill = _old(getattr(receiver, 'lateral_skill', 35))
                if recv_lat_skill >= 80:
                    chain_fumble_bonus = 0.0
                elif recv_lat_skill >= 60:
                    chain_fumble_bonus = 0.02
                else:
                    chain_fumble_bonus = 0.05

                # Build the chain: 2-4 laterals after the catch
                skill_pool = self._offense_skill(team)
                chain_players = [p for p in skill_pool if p != receiver]
                if not chain_players:
                    chain_players = list(skill_pool)
                ordered_chain = False
                if give:
                    chain_players = [support]
                    chain_length = 1
                    receiver.game_laterals_thrown += 1
                    self.drain_player_energy(support, "carrier")
                    if up_back and len(up_back_chain) > 1:
                        ordered_chain = True
                        nxt, _lbl = self.select_run_tackler(self.get_defensive_team())
                        if _XC.lane_closed(support, nxt):
                            chain_players = up_back_chain[:2]
                            chain_length = 2
                            support.game_laterals_thrown += 1
                            self.drain_player_energy(up_back_chain[1], "carrier")
                        plan["up_back_second_lateral"] = chain_length == 2
                else:
                    chain_length = min(random.randint(2, 4), len(chain_players))
                participants = [kicker_lbl, receiver_lbl]
                if give:
                    participants.append(player_label(support))

                chain_tags = [player_tag(receiver)]
                chain_yards = 0
                chain_fumbled = False
                chain_intercepted = False
                lat_def_team = self.get_defensive_team()
                lat_defenders = self._get_defenders_by_group(lat_def_team)["all"]
                avg_def_aware = sum(getattr(p, "awareness", 70) for p in lat_defenders) / max(1,len(lat_defenders))
                # V4: Pursuit quality for kick-lateral chains
                _kl_pursuit_mod = self.compute_lateral_pursuit_quality(lat_def_team)

                _lat_pool = list(chain_players)
                for lat_i in range(chain_length):
                    if not _lat_pool:
                        break
                    _lat_w = [max(1.0, (_old(p.speed) + _old(getattr(p, 'lateral_skill', 35))) / 2.0 - 40) for p in _lat_pool]
                    lat_player = _lat_pool[0] if ordered_chain else random.choices(_lat_pool, weights=_lat_w, k=1)[0]
                    _lat_pool.remove(lat_player)
                    chain_tags.append(player_tag(lat_player))
                    lat_player.game_touches += 1

                    # Lateral fumble check
                    lat_fum_rate = 0.03 + (chain_fumble_bonus if lat_i == 0 else 0.0)
                    thrower = receiver if lat_i == 0 else lat_player
                    thrower_skill = getattr(thrower, 'lateral_skill', 70)
                    lat_fum_rate *= (1 - (scale_rating(thrower_skill, "rescale_turnovers") - 70) / 200)
                    lat_fum_rate = max(0.015, min(0.08, lat_fum_rate))

                    if random.random() < lat_fum_rate:
                        chain_fumbled = True
                        lat_player.game_fumbles += 1
                        fumble_spot = min(99, catch_spot + chain_yards)
                        throwing_team_fum = self.state.possession
                        recovered_by, _ = self._resolve_fumble_recovery(fumble_spot, lat_player)
                        if recovered_by == 'defense':
                            self.change_possession()
                            self.state.field_position = max(1, 100 - fumble_spot)
                            self.state.down = 1
                            self.state.yards_to_go = 20
                            self.add_score(0.5)
                            self.apply_stamina_drain(4)
                            stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                            return Play(
                                play_number=self.state.play_number, quarter=self.state.quarter,
                                time=self.state.time_remaining, possession=self.state.possession,
                                field_position=self.state.field_position, down=1, yards_to_go=20,
                                play_type="kick_pass", play_family=family.value, kick_pass_subfamily=subfamily.value,
                                players_involved=participants, laterals=1 if give else 0,
                                yards_gained=kick_distance + chain_yards,
                                result=PlayResult.FUMBLE.value,
                                description=f"{kicker_tag} kick lateral: {' → '.join(chain_tags)} → FUMBLE! Defense recovers — BELL (+½)",
                                fatigue=round(stamina, 1), fumble=True,
                            )
                        else:
                            # Offense recovers fumble, play dead
                            break

                    # Lateral INT check
                    int_rate = 0.05 * (1 + (scale_rating(avg_def_aware, "rescale_turnovers") - 70) / 100) * (1 - (scale_rating(thrower_skill, "rescale_turnovers") - 70) / 200)
                    # V4: Pursuit quality scales INT chance
                    int_rate *= _kl_pursuit_mod
                    int_rate *= self._def_sig("lateral_int")
                    _kl_trap = self._active_dc_call()
                    if _kl_trap.get("package_id") == _XC.D_STAGGER:
                        # A defender waits at the trailing runner's depth.
                        int_rate *= 1 + _kl_trap.get("package_strength", 0.0) * .50
                        if lat_i == 0:
                            self._cross_count(_kl_trap["defending_side"], "defense",
                                              _XC.D_STAGGER, "second_runner_covered")
                    int_rate = max(0.025, min(0.10, int_rate))
                    if random.random() < int_rate:
                        chain_intercepted = True
                        kl_interceptor = (max(lat_defenders, key=lambda d: getattr(d, "awareness", 70) + d.speed)
                                          if lat_defenders else None)
                        if kl_interceptor is not None:
                            kl_interceptor.game_lateral_interceptions += 1
                            self._credit_defender(kl_interceptor)
                        int_spot = min(99, catch_spot + chain_yards)
                        throwing_team_int = self.state.possession
                        self.change_possession()
                        raw_fp = max(1, 100 - int_spot)
                        int_return = max(0, int(random.gauss(35, 18)))
                        int_return = self._turnover_return(int_return)
                        new_fp = min(100, raw_fp + int_return)
                        # This turnover comes on the lateral AFTER a
                        # completed kick pass. Do not also charge a
                        # kick-pass interception to the Zeroback.

                        if new_fp >= 100:
                            self.state.field_position = 25
                            self.state.down = 1
                            self.state.yards_to_go = 20
                            self.add_score(9)
                            if kl_interceptor is not None:
                                kl_interceptor.game_int_return_tds += 1
                            self.apply_stamina_drain(4)
                            stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                            return Play(
                                play_number=self.state.play_number, quarter=self.state.quarter,
                                time=self.state.time_remaining, possession=throwing_team_int,
                                field_position=self.state.field_position, down=1, yards_to_go=20,
                                play_type="kick_pass", play_family=family.value, kick_pass_subfamily=subfamily.value,
                                players_involved=participants, laterals=1 if give else 0,
                                yards_gained=0, result=PlayResult.INT_RETURN_TD.value,
                                description=f"{kicker_tag} kick lateral: {' → '.join(chain_tags)} — LATERAL INTERCEPTED! Returned for TOUCHDOWN!",
                                fatigue=round(stamina, 1),
                            )
                        else:
                            self.state.field_position = new_fp
                            self.state.down = 1
                            self.state.yards_to_go = 20
                            self.apply_stamina_drain(4)
                            stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                            return Play(
                                play_number=self.state.play_number, quarter=self.state.quarter,
                                time=self.state.time_remaining, possession=throwing_team_int,
                                field_position=self.state.field_position, down=1, yards_to_go=20,
                                play_type="kick_pass", play_family=family.value, kick_pass_subfamily=subfamily.value,
                                players_involved=participants, laterals=1 if give else 0,
                                yards_gained=0, result=PlayResult.LATERAL_INTERCEPTED.value,
                                description=f"{kicker_tag} kick lateral: {' → '.join(chain_tags)} — LATERAL INTERCEPTED! Returned {int_return} yards",
                                fatigue=round(stamina, 1),
                            )

                    if give:
                        support.game_lateral_receptions += 1

                    # Yards gained on this lateral
                    lat_yards = random.randint(2, 8) + int(max(0, (scale_rating(lat_player.speed, "rescale_yac") - 60) / 40.0) * random.randint(1, 6))
                    # V4: Pursuit quality suppresses lateral yards
                    if _kl_pursuit_mod > 1.0 and lat_yards > 0:
                        lat_yards = max(1, int(lat_yards / _kl_pursuit_mod))
                    chain_yards += lat_yards

                # Chain completed without turnover — resolve as a completion
                total_yards = kick_distance + chain_yards
                if give and chain_fumbled:
                    total_yards = min(total_yards, catch_spot - self.state.field_position)
                # V2.9: Late-down defensive intensity clamp
                total_yards = self._late_down_defensive_clamp(total_yards)
                new_position = min(100, self.state.field_position + total_yards)
                action_label = "Viper Trail" if give else "kick lateral"
                chain_desc = f"{kicker_tag} {action_label}: {' → '.join(chain_tags)}"

                is_td = (not (give and chain_fumbled)
                         and (new_position >= 100 or self._red_zone_td_check(new_position, total_yards, team)))
                if is_td:
                    result = PlayResult.TOUCHDOWN
                    total_yards = 100 - self.state.field_position
                    self.add_score(9)
                    scorer = support if give and not chain_fumbled else receiver
                    scorer.game_tds += 1
                    kicker.game_kick_pass_tds += 1
                    receiver.game_kick_pass_tds = getattr(receiver, 'game_kick_pass_tds', 0) + 1
                    description = f"{chain_desc} → {total_yards} — TOUCHDOWN!"
                elif total_yards >= self.state.yards_to_go:
                    result = PlayResult.FIRST_DOWN
                    self.state.field_position = new_position
                    self.state.down = 1
                    self.state.yards_to_go = 20
                    self.state.kick_mode = False
                    description = f"{chain_desc} → {total_yards} — FIRST DOWN"
                else:
                    result = PlayResult.GAIN
                    self.state.field_position = new_position
                    self.state.down += 1
                    self.state.yards_to_go -= total_yards
                    description = f"{chain_desc} → {total_yards}"
                    if self.state.down > 6:
                        result = PlayResult.TURNOVER_ON_DOWNS
                        self.change_possession()
                        self.state.field_position = 100 - self.state.field_position
                        description += " — TURNOVER ON DOWNS"

                kicker.game_kick_pass_yards += total_yards
                caught_yards = min(kick_distance, total_yards) if give else total_yards
                receiver.game_kick_pass_yards += caught_yards
                receiver.game_yards += caught_yards
                if give:
                    support.game_kick_pass_yards += total_yards - caught_yards
                    support.game_yards += total_yards - caught_yards
                    if chain_fumbled:
                        description += " — FUMBLE recovered by offense"

                self.apply_stamina_drain(5)
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                return Play(
                    play_number=self.state.play_number, quarter=self.state.quarter,
                    time=self.state.time_remaining, possession=self.state.possession,
                    field_position=self.state.field_position,
                    down=self.state.down, yards_to_go=self.state.yards_to_go,
                    play_type="kick_pass", play_family=family.value, kick_pass_subfamily=subfamily.value,
                    players_involved=participants, laterals=1 if give else 0,
                    yards_gained=total_yards, result=result.value,
                    description=description, fatigue=round(stamina, 1), fumble=give and chain_fumbled,
                )

            # ── Sub-family YAC model ──
            # Each sub-family uses different receiver attributes for YAC.
            _kp_esc = self._home_escalation if self.state.possession == "home" else self._away_escalation
            _recv_agility = getattr(receiver, 'agility', 75)

            if subfamily == KickPassSubFamily.QUICK_KICK or subfamily == KickPassSubFamily.KICK_LATERAL:
                # Quick Kick: high YAC, elusive receivers shine
                # V2.9: Reduced YAC floor (was 3-8 + skill*3-8)
                recv_yac_skill = max(0.0, (scale_rating(receiver.speed * 0.50 + _recv_agility * 0.50, "rescale_yac") - 60)) / 40.0
                recv_yac_skill *= _kp_esc
                yac = random.randint(1, 5) + int(recv_yac_skill * random.randint(2, 6))
            elif subfamily == KickPassSubFamily.TERRITORY:
                # Territory: moderate YAC, balanced attributes
                # V2.9: Reduced YAC floor (was 2-5 + skill*1-5)
                recv_yac_skill = max(0.0, (scale_rating(receiver.speed * 0.40 + receiver.hands * 0.30 + _recv_agility * 0.30, "rescale_yac") - 60)) / 40.0
                recv_yac_skill *= _kp_esc
                yac = random.randint(1, 3) + int(recv_yac_skill * random.randint(1, 4))
            else:  # BOMB
                # Bomb: binary — either caught at the spot or house call
                # V2.9: Reduced caught-in-stride rate (was 35%) and YAC ceiling
                recv_yac_skill = max(0.0, (scale_rating(receiver.speed * 0.70 + _recv_agility * 0.30, "rescale_yac") - 60)) / 40.0
                recv_yac_skill *= _kp_esc
                if random.random() < 0.22:
                    # Caught in stride — open field
                    yac = random.randint(6, 14) + int(recv_yac_skill * random.randint(3, 10))
                else:
                    # Caught at the spot, minimal YAC
                    yac = random.randint(0, 3) + int(recv_yac_skill * random.randint(0, 2))

            # ── East Coast: yac_bonus — +6% YAC on Quick Kicks ──
            if style_name == "east_coast" and (subfamily == KickPassSubFamily.QUICK_KICK or subfamily == KickPassSubFamily.KICK_LATERAL):
                ec_yac_bonus = style.get("yac_bonus", 0.0)
                if ec_yac_bonus > 0:
                    yac = int(yac * (1.0 + ec_yac_bonus))

            fumble_on_catch = 0.008
            fumble_on_catch -= (_old(receiver.hands) / 100) * 0.004  # old scale (SCALE-01)
            fumble_on_catch = max(0.002, fumble_on_catch) * self._ball_handling("fumble_mult")

            total_yards = kick_distance + yac

            if random.random() < fumble_on_catch:
                receiver.game_fumbles += 1
                fumble_spot = min(99, self.state.field_position + kick_distance)
                throwing_team_fum = self.state.possession
                recovered_by, is_bell = self._resolve_fumble_recovery(fumble_spot, receiver)

                if recovered_by == 'defense':
                    self.change_possession()
                    self.state.field_position = max(1, 100 - fumble_spot)
                    self.state.down = 1
                    self.state.yards_to_go = 20
                    self.add_score(0.5)

                    self.apply_stamina_drain(4)
                    stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

                    return Play(
                        play_number=self.state.play_number,
                        quarter=self.state.quarter,
                        time=self.state.time_remaining,
                        possession=self.state.possession,
                        field_position=self.state.field_position,
                        down=1,
                        yards_to_go=20,
                        play_type="kick_pass",
                        play_family=family.value, kick_pass_subfamily=subfamily.value,
                        players_involved=[kicker_lbl, receiver_lbl],
                        yards_gained=kick_distance,
                        result=PlayResult.FUMBLE.value,
                        description=f"{kicker_tag} {sf_label} to {receiver_tag} for {kick_distance} → FUMBLE on catch! Defense recovers — BELL (+½)",
                        fatigue=round(stamina, 1),
                        fumble=True,
                    )
                else:
                    self.state.field_position = min(99, fumble_spot)
                    self.state.down += 1
                    self.state.yards_to_go = max(1, self.state.yards_to_go - kick_distance)
                    kicker.game_kick_pass_yards += kick_distance

                    if self.state.down > 6:
                        self.change_possession()
                        self.state.field_position = 100 - self.state.field_position
                        self.state.down = 1
                        self.state.yards_to_go = 20

                        self.apply_stamina_drain(4)
                        stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

                        return Play(
                            play_number=self.state.play_number,
                            quarter=self.state.quarter,
                            time=self.state.time_remaining,
                            possession=self.state.possession,
                            field_position=self.state.field_position,
                            down=1, yards_to_go=20,
                            play_type="kick_pass",
                            play_family=family.value, kick_pass_subfamily=subfamily.value,
                            players_involved=[kicker_lbl, receiver_lbl],
                            yards_gained=kick_distance,
                            result=PlayResult.TURNOVER_ON_DOWNS.value,
                            description=f"{kicker_tag} {sf_label} to {receiver_tag} → FUMBLE recovered by offense but TURNOVER ON DOWNS",
                            fatigue=round(stamina, 1),
                            fumble=True,
                        )

                    self.apply_stamina_drain(4)
                    stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

                    return Play(
                        play_number=self.state.play_number,
                        quarter=self.state.quarter,
                        time=self.state.time_remaining,
                        possession=throwing_team_fum,
                        field_position=self.state.field_position,
                        down=self.state.down,
                        yards_to_go=self.state.yards_to_go,
                        play_type="kick_pass",
                        play_family=family.value, kick_pass_subfamily=subfamily.value,
                        players_involved=[kicker_lbl, receiver_lbl],
                        yards_gained=kick_distance,
                        result=PlayResult.GAIN.value,
                        description=f"{kicker_tag} {sf_label} to {receiver_tag} for {kick_distance} → FUMBLE recovered by offense",
                        fatigue=round(stamina, 1),
                        fumble=True,
                    )

            # Clean completion — tackling limits YAC
            # Kick pass "floor-spacing": successful completion spreads
            # the defense thin, reducing tackle effectiveness next play
            self._spread_thin_next_play = True
            # ERA tracking: attribute completion to coverage defender
            if matched_defender and ("keeper" in matched_defender.position.lower()
                                     or "safety" in matched_defender.position.lower()):
                matched_defender.game_completions_allowed_in_coverage += 1
            kp_def_team = self.get_defensive_team()
            kp_tackler = self._pick_def_tackler(kp_def_team, total_yards)
            kp_tackler.game_tackles += 1
            self._credit_defender(kp_tackler)
            if kp_tackler.position == "Keeper":
                kp_tackler.game_keeper_tackles += 1
            if random.random() < 0.25:
                kp_assist = self._pick_def_tackler(kp_def_team, total_yards)
                if kp_assist != kp_tackler:
                    kp_assist.game_tackles += 1
                    self._credit_defender(kp_assist)
                    if kp_assist.position == "Keeper":
                        kp_assist.game_keeper_tackles += 1
                    kp_assist.game_plays_involved += 1
                    self.drain_player_energy(kp_assist, "tackler")
            kp_tackle_red = self._tackle_reduction(kp_tackler, total_yards)
            yards_gained = max(1, int(total_yards - kp_tackle_red))
            if yards_gained <= 0:
                kp_tackler.game_tfl += 1

            # Breakaway check on kick pass completions — deep balls and
            # catch-and-run plays can produce 70+ yard house calls
            yards_gained = self._breakaway_check(yards_gained, team, family=family)

            # V2.9: Late-down defensive intensity clamp
            yards_gained = self._late_down_defensive_clamp(yards_gained)
            new_position = min(100, self.state.field_position + yards_gained)

            is_td = new_position >= 100 or self._red_zone_td_check(new_position, yards_gained, team)
            if is_td:
                result = PlayResult.TOUCHDOWN
                yards_gained = 100 - self.state.field_position
                self.add_score(9)
                receiver.game_tds += 1
                receiver.game_kick_pass_tds = getattr(receiver, 'game_kick_pass_tds', 0) + 1
                kicker.game_kick_pass_tds += 1
                description = f"{kicker_tag} {sf_label} to {receiver_tag} → {yards_gained} — TOUCHDOWN!"
            elif yards_gained >= self.state.yards_to_go:
                result = PlayResult.FIRST_DOWN
                self.state.field_position = new_position
                self.state.down = 1
                self.state.yards_to_go = 20
                self.state.kick_mode = False
                description = f"{kicker_tag} {sf_label} to {receiver_tag} → {yards_gained} — FIRST DOWN"
            else:
                result = PlayResult.GAIN
                self.state.field_position = new_position
                self.state.down += 1
                self.state.yards_to_go -= yards_gained
                description = f"{kicker_tag} {sf_label} to {receiver_tag} → {yards_gained}"

                if self.state.down > 6:
                    result = PlayResult.TURNOVER_ON_DOWNS
                    self.change_possession()
                    self.state.field_position = 100 - self.state.field_position
                    description += " — TURNOVER ON DOWNS"

            kicker.game_kick_pass_yards += yards_gained
            receiver.game_kick_pass_yards += yards_gained
            receiver.game_yards += yards_gained

            # Drain energy: kicker, receiver, and tackler all exerted
            self.drain_player_energy(kicker, "kick_pass")
            self.drain_player_energy(receiver, "carrier")
            self.drain_player_energy(kp_tackler, "tackler")

            injury_note = ""
            recv_inj = self.check_in_game_injury(receiver, play_type="kick_pass")
            if recv_inj:
                injury_note += f" | {recv_inj.narrative}"

            self.apply_stamina_drain(4)
            stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

            return Play(
                play_number=self.state.play_number,
                quarter=self.state.quarter,
                time=self.state.time_remaining,
                possession=self.state.possession,
                field_position=self.state.field_position,
                down=self.state.down,
                yards_to_go=self.state.yards_to_go,
                play_type="kick_pass",
                play_family=family.value, kick_pass_subfamily=subfamily.value,
                players_involved=[kicker_lbl, receiver_lbl],
                yards_gained=yards_gained,
                result=result.value,
                description=description + injury_note,
                fatigue=round(stamina, 1),
            )

        # Hot streak: kicker missed → streak broken
        self._update_player_streak(kicker, False)
        # Reset rhythm_escalation chain on incompletion
        self._drive_consecutive_completions = 0

        # A hurry is credited above only when the physical rush contest
        # actually resolves as a hurry. No second incompletion-based roll.

        # ── Interception: H2H-driven per sub-family ──
        # Each sub-family has a different base INT rate driven by the matched
        # defender's attributes vs the kicker.  Quick Kicks are safe; Bombs are
        # 50/50 balls in the air.
        sf_int_bases = {
            KickPassSubFamily.QUICK_KICK: 0.07,
            KickPassSubFamily.TERRITORY: 0.13,
            KickPassSubFamily.BOMB: 0.18,
            KickPassSubFamily.KICK_LATERAL: 0.07,
        }
        int_chance = sf_int_bases[subfamily]

        # H2H modifier: matched defender's INT-relevant skills vs kicker's
        def_int_skill = (getattr(matched_defender, 'awareness', 70) * 0.40
                         + getattr(matched_defender, 'hands', 70) * 0.30
                         + matched_defender.speed * 0.30)
        if subfamily == KickPassSubFamily.BOMB:
            off_int_resist = getattr(kicker, 'kick_power', 70) * 0.60 + kicker.kick_accuracy * 0.40
        else:
            off_int_resist = kicker.kick_accuracy * 0.70 + getattr(kicker, 'kick_power', 70) * 0.30
        int_ratio = def_int_skill / max(30.0, off_int_resist)
        int_chance *= int_ratio

        # Coaching/prestige modifiers
        _off_mods_kp = self._coaching_mods()
        _gm_int_red_kp = _off_mods_kp.get("classification_effects", {}).get("int_chance_reduction", 1.0)
        int_chance *= _gm_int_red_kp

        if (self.state.possession == "home" and self.away_turnover_machine) or \
           (self.state.possession == "away" and self.home_turnover_machine):
            int_chance += 0.02

        int_chance *= self._def_sig("kp_int")
        int_chance = max(0.04, min(0.30, int_chance))

        if random.random() < int_chance:
            kicker.game_kick_pass_interceptions += 1
            int_spot = min(99, self.state.field_position + kick_distance)
            throwing_team = self.state.possession
            self.change_possession()
            raw_fp = max(1, 100 - int_spot)

            # The matched defender gets first crack at the INT
            interceptor = matched_defender
            interceptor.game_kick_pass_ints += 1
            self._credit_defender(interceptor)
            int_tag = player_tag(interceptor)

            # Drain: kicker threw, interceptor ran it back
            self.drain_player_energy(kicker, "kick_pass")
            self.drain_player_energy(interceptor, "carrier")

            int_speed = interceptor.speed
            int_agility = getattr(interceptor, 'agility', 75)
            return_talent = (scale_rating(int_speed * 0.6 + int_agility * 0.4, "rescale_yac") - 60) / 40
            return_yards = max(0, int(random.gauss(18 + return_talent * 15, 15)))
            return_yards = self._turnover_return(return_yards)
            new_fp = min(100, raw_fp + return_yards)

            if new_fp >= 100:
                self.state.field_position = 25
                self.state.down = 1
                self.state.yards_to_go = 20
                self.add_score(9)
                interceptor.game_int_return_tds += 1

                self.apply_stamina_drain(4)
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

                return Play(
                    play_number=self.state.play_number,
                    quarter=self.state.quarter,
                    time=self.state.time_remaining,
                    possession=throwing_team,
                    field_position=self.state.field_position,
                    down=1,
                    yards_to_go=20,
                    play_type="kick_pass",
                    play_family=family.value, kick_pass_subfamily=subfamily.value,
                    players_involved=[kicker_lbl, receiver_lbl],
                    yards_gained=0,
                    result=PlayResult.INT_RETURN_TD.value,
                    description=f"{kicker_tag} {sf_label} — INTERCEPTED by {int_tag}! Returned {return_yards} yards for a TOUCHDOWN!",
                    fatigue=round(stamina, 1),
                )
            else:
                self.state.field_position = new_fp
                self.state.down = 1
                self.state.yards_to_go = 20

                self.apply_stamina_drain(4)
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

                return Play(
                    play_number=self.state.play_number,
                    quarter=self.state.quarter,
                    time=self.state.time_remaining,
                    possession=throwing_team,
                    field_position=self.state.field_position,
                    down=1,
                    yards_to_go=20,
                    play_type="kick_pass",
                    play_family=family.value, kick_pass_subfamily=subfamily.value,
                    players_involved=[kicker_lbl, receiver_lbl],
                    yards_gained=0,
                    result=PlayResult.KICK_PASS_INTERCEPTED.value,
                    description=f"{kicker_tag} {sf_label} — INTERCEPTED by {int_tag}! Returned {return_yards} yards to the {new_fp}",
                    fatigue=round(stamina, 1),
                )

        # Incompletion — kicker and matched defender still exerted
        self.drain_player_energy(kicker, "kick_pass")
        self.drain_player_energy(matched_defender, "tackler")
        # Kick deflection credit: ~40% of incompletions are defender-caused
        if matched_defender and matched_defender.position == "Keeper" and random.random() < 0.40:
            matched_defender.game_kick_deflections += 1

        throwing_team_inc = self.state.possession
        self.state.down += 1

        description = f"{kicker_tag} {sf_label} intended for {receiver_tag} — INCOMPLETE"

        if self.state.down > 6:
            result = PlayResult.TURNOVER_ON_DOWNS
            self.change_possession()
            self.state.field_position = 100 - self.state.field_position
            self.state.down = 1
            self.state.yards_to_go = 20
            description += " — TURNOVER ON DOWNS"
        else:
            result = PlayResult.KICK_PASS_INCOMPLETE

        self.apply_stamina_drain(3)
        stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

        return Play(
            play_number=self.state.play_number,
            quarter=self.state.quarter,
            time=self.state.time_remaining,
            possession=throwing_team_inc,
            field_position=self.state.field_position,
            down=self.state.down,
            yards_to_go=self.state.yards_to_go,
            play_type="kick_pass",
            play_family=family.value, kick_pass_subfamily=subfamily.value,
            players_involved=[kicker_lbl, receiver_lbl],
            yards_gained=0,
            result=result.value,
            description=description,
            fatigue=round(stamina, 1),
        )

    def simulate_punt(self, family: PlayFamily = PlayFamily.TERRITORY_KICK, *, corner: bool = False) -> Play:
        team = self.get_offensive_team()
        # The best punter on the roster punts, whatever his position
        # (punting.py). Viperball rosters have punters all over them.
        punter, punt_profile = self._punter(team)
        ptag = player_tag(punter)
        self._begin_st_event("punt", punter)
        quick = getattr(self, "_quick_kick_reason", None)
        self._quick_kick_reason = None
        if corner:
            self._record_oc_choice("family", "punt")
            self._st_event["placement"] = "corner"
            punt_kind = "corner"
        elif quick == "pindown_try":
            punt_kind = "rouge"
        elif quick:
            punt_kind = "quick"
            self._st_event["quick_kick"] = quick
        else:
            punt_kind = PUNT.choose_type(self.state.field_position, punt_profile,
                                         self._tailwind(), self._def_sig("kick_rush"))
        self._st_event["punt_type"] = punt_kind
        self._st_event["punter_rating"] = punt_profile.rating


        # ── Fake Punt Check ──────────────────────────────────────────
        # ST scheme determines fake tendency. Chaos Unit fakes 12% of punts.
        kicking_st = self.home_st if self.state.possession == "home" else self.away_st
        fake_rate = kicking_st.get("fake_play_rate", 0.03)
        fake_rate *= 1.0 - self._st_preferences(team).get("field_position_bias", 0.0)
        if self.state.yards_to_go > 12:
            fake_rate *= 0.5
        if self.state.field_position < 35:
            fake_rate *= 0.6
        # Don't fake from your own end zone — too risky
        if not corner and self.state.field_position > 15 and random.random() < fake_rate:
            # Fake punt — runner or passer from punt formation
            self._st_count(self.state.possession, "fake_calls")
            self._st_event["fake"] = True
            playmaker = max(self._offense_skill(team),
                            key=lambda p: p.speed * 0.5 + getattr(p, 'agility', 75) * 0.3 + getattr(p, 'hands', 75) * 0.2)
            ftag = player_tag(playmaker)
            # 45% chance of success (first down), 55% turnover on downs
            success_roll = random.random()
            # Offensive style bonus: ghost/chain_gang get small boost
            style_name = self._current_style_name()
            if style_name in ("ghost", "chain_gang", "lateral_spread"):
                success_roll -= 0.08  # Lower = better
            self.apply_stamina_drain(3)
            self.drain_player_energy(playmaker, "carrier")
            if success_roll < 0.45:
                # Fake works! Gain 8-22 yards
                fake_gain = random.randint(8, 22)
                self.state.field_position = min(100, self.state.field_position + fake_gain)
                playmaker.game_touches += 1
                playmaker.game_yards += fake_gain
                playmaker.game_rushing_yards += fake_gain
                playmaker.game_rush_carries += 1
                if self.state.field_position >= 100:
                    self.state.field_position = 100
                    playmaker.game_tds += 1
                    playmaker.game_rushing_tds += 1
                    self.add_score(9)
                    stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                    return Play(
                        play_number=self.state.play_number, quarter=self.state.quarter,
                        time=self.state.time_remaining, possession=self.state.possession,
                        field_position=self.state.field_position, down=1, yards_to_go=20,
                        play_type="fake_punt", play_family=family.value,
                        players_involved=[player_label(punter), player_label(playmaker)],
                        yards_gained=fake_gain,
                        result="touchdown",
                        description=f"FAKE PUNT! {ftag} takes it {fake_gain} yards — TOUCHDOWN! +9",
                        fatigue=round(stamina, 1),
                    )
                converted = fake_gain >= self.state.yards_to_go
                if converted:
                    self.state.down = 1
                    self.state.yards_to_go = 20
                else:
                    self.state.down += 1
                    self.state.yards_to_go -= fake_gain
                    if self.state.down > 6:
                        self.change_possession()
                        self.state.field_position = 100 - self.state.field_position
                        self.state.down = 1
                        self.state.yards_to_go = 20
                result = "first_down" if converted else ("turnover_on_downs" if self.state.possession != self._st_event["kicking_side"] else "gain")
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                return Play(
                    play_number=self.state.play_number, quarter=self.state.quarter,
                    time=self.state.time_remaining, possession=self.state.possession,
                    field_position=self.state.field_position, down=self.state.down, yards_to_go=self.state.yards_to_go,
                    play_type="fake_punt", play_family=family.value,
                    players_involved=[player_label(punter), player_label(playmaker)],
                    yards_gained=fake_gain,
                    result=result,
                    description=f"FAKE PUNT! {ftag} takes it {fake_gain} yards — {result.replace('_', ' ').upper()}!",
                    fatigue=round(stamina, 1),
                )
            else:
                fake_loss = random.randint(-3, 2)
                playmaker.game_touches += 1
                playmaker.game_yards += fake_loss
                playmaker.game_rushing_yards += fake_loss
                playmaker.game_rush_carries += 1
                self.state.field_position = max(1, self.state.field_position + fake_loss)
                self.change_possession()
                self.state.field_position = 100 - self.state.field_position
                self.state.down = 1
                self.state.yards_to_go = 20
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                return Play(
                    play_number=self.state.play_number, quarter=self.state.quarter,
                    time=self.state.time_remaining, possession=self.state.possession,
                    field_position=self.state.field_position, down=1, yards_to_go=20,
                    play_type="fake_punt", play_family=family.value,
                    players_involved=[player_label(punter), player_label(playmaker)],
                    yards_gained=fake_loss,
                    result="turnover_on_downs",
                    description=f"FAKE PUNT! {ftag} stuffed — TURNOVER ON DOWNS!",
                    fatigue=round(stamina, 1),
                )

        # Punter exerts on every actual punt attempt
        self.drain_player_energy(punter, "kick_pass")

        # SPECIAL TEAMS CHAOS: Check for blocked punt FIRST
        receiving_team = self.get_defensive_team()
        block_prob = self.calculate_block_probability(kick_type="punt") * PUNT.BLOCK_MULT[punt_kind]
        if random.random() < block_prob:
            st_blocker = self._st_blocker(receiving_team)
            kicking_team = self.state.possession
            block_distance = random.randint(-8, -2)  # Negative = loss

            # 60% dead at spot, 40% live ball
            if random.random() < 0.60:
                # Dead at spot - defense takes over
                self.change_possession()
                self.state.field_position = max(1, min(99, 100 - (self.state.field_position + block_distance)))
                self.state.down = 1
                self.state.yards_to_go = 20
                self.apply_stamina_drain(2)
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

                def_team = receiving_team
                blocker = st_blocker or max(self._defense_players(def_team), key=lambda p: p.speed)
                btag = player_tag(blocker)

                return Play(
                    play_number=self.state.play_number, quarter=self.state.quarter,
                    time=self.state.time_remaining, possession=self.state.possession,
                    field_position=self.state.field_position, down=1, yards_to_go=20,
                    play_type="punt", play_family=family.value,
                    players_involved=[player_label(punter), player_label(blocker)],
                    yards_gained=block_distance,
                    result=PlayResult.BLOCKED_PUNT.value,
                    description=f"{ptag} punt BLOCKED by {btag}! Dead at {self.state.field_position}",
                    fatigue=round(stamina, 1),
                )
            else:
                # Live ball - 60% defense, 40% offense recovery
                if random.random() < 0.60:
                    # Defense recovers + bell
                    self.change_possession()
                    self.add_score(0.5)  # Bell for recovery
                    self.state.field_position = max(1, min(99, 100 - (self.state.field_position + block_distance + random.randint(0, 5))))
                    self.state.down = 1
                    self.state.yards_to_go = 20
                    self.apply_stamina_drain(2)
                    stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

                    def_team = receiving_team
                    blocker = st_blocker or max(self._defense_players(def_team), key=lambda p: p.speed)
                    btag = player_tag(blocker)

                    return Play(
                        play_number=self.state.play_number, quarter=self.state.quarter,
                        time=self.state.time_remaining, possession=self.state.possession,
                        field_position=self.state.field_position, down=1, yards_to_go=20,
                        play_type="punt", play_family=family.value,
                        players_involved=[player_label(punter), player_label(blocker)],
                        yards_gained=block_distance,
                        result=PlayResult.BLOCKED_PUNT.value,
                        description=f"{ptag} punt BLOCKED by {btag}! Defense recovers at {self.state.field_position}! (+½)",
                        fatigue=round(stamina, 1),
                    )
                else:
                    # Kicking team recovers: dead ball, the down is consumed
                    # (README, Blocked Kicks). Turnover only after 6th down.
                    self.state.field_position = max(1, min(99, self.state.field_position + block_distance))
                    self.state.yards_to_go -= block_distance
                    self.state.down += 1
                    turnover = self.state.down > 6
                    if turnover:
                        self.change_possession()
                        self.state.field_position = 100 - self.state.field_position  # Flip field
                        self.state.down = 1
                        self.state.yards_to_go = 20
                    self.apply_stamina_drain(2)
                    stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                    desc = (f"{ptag} punt BLOCKED! Kicking team recovers — turnover on downs!"
                            if turnover else
                            f"{ptag} punt BLOCKED! Kicking team recovers — dead ball")

                    return Play(
                        play_number=self.state.play_number, quarter=self.state.quarter,
                        time=self.state.time_remaining, possession=self.state.possession,
                        field_position=self.state.field_position, down=self.state.down,
                        yards_to_go=self.state.yards_to_go,
                        play_type="punt", play_family=family.value,
                        players_involved=[player_label(punter)],
                        yards_gained=block_distance,
                        result=PlayResult.BLOCKED_PUNT.value,
                        description=desc,
                        fatigue=round(stamina, 1),
                    )

        punt_weather_mod = max(0.6, 1.0 + self.weather_info.get("punt_base", 0.0)
                               + 0.010 * self._tailwind())
        fp = self.state.field_position
        ideal_punt = max(25, min(80, (100 - fp) - random.randint(0, 5)))
        yards_to_endzone = 100 - fp
        if fp <= 20:
            base_distance = random.gauss(62, 12) * punt_weather_mod
        elif fp <= 35:
            base_distance = random.gauss(55, 10) * punt_weather_mod
        elif fp <= 55:
            base_distance = random.gauss(ideal_punt, 6) * punt_weather_mod
        else:
            base_distance = random.gauss(ideal_punt, 8) * punt_weather_mod
        kicking_factor = _old(punt_profile.distance) / 80  # old scale (SCALE-01)

        defense = self._current_defense()
        kick_suppression = defense.get("kick_suppression", 1.0)

        distance = int(base_distance * kicking_factor * kick_suppression)
        if punt_kind != "corner":
            # Spiral, drop, rugby and quick kicks (punting.py).
            sampled = PUNT.sample_punt(fp, punt_profile, punt_kind, punt_weather_mod)
            distance = int(sampled["distance"] * kick_suppression)
            if sampled["stopped"]:
                self._st_event["checked_up"] = True
        distance = max(5, distance)

        if random.random() < 0.04:
            tipped_distance = random.randint(5, 15)
            kicking_team_pos = self.state.possession
            self.change_possession()
            self.state.field_position = min(99, self.state.field_position + tipped_distance)
            self.state.down = 1
            self.state.yards_to_go = 20

            if random.random() < 0.12:
                self.change_possession()
                self.state.field_position = min(99, self.state.field_position)
                self.state.down = 1
                self.state.yards_to_go = 20
                self.apply_stamina_drain(2)
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                return Play(
                    play_number=self.state.play_number, quarter=self.state.quarter,
                    time=self.state.time_remaining, possession=self.state.possession,
                    field_position=self.state.field_position, down=1, yards_to_go=20,
                    play_type="punt", play_family=family.value,
                    players_involved=[player_label(punter)], yards_gained=tipped_distance,
                    result=PlayResult.CHAOS_RECOVERY.value,
                    description=f"{ptag} punt TIPPED! Kicking team recovers at {self.state.field_position}!",
                    fatigue=round(stamina, 1),
                )

            self.apply_stamina_drain(2)
            stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
            return Play(
                play_number=self.state.play_number, quarter=self.state.quarter,
                time=self.state.time_remaining, possession=self.state.possession,
                field_position=self.state.field_position, down=1, yards_to_go=20,
                play_type="punt", play_family=family.value,
                players_involved=[player_label(punter)], yards_gained=tipped_distance,
                result="punt",
                description=f"{ptag} punt TIPPED! {tipped_distance} yards, recovered by defense",
                fatigue=round(stamina, 1),
            )

        if punt_kind == "spiral" and random.random() < 0.07:
            bounce_extra = random.choice([-15, -10, 10, 15, 20, 25])
            distance = max(10, min(distance + bounce_extra, 80))

        coverage_runner = None
        if corner:
            # Placement trades some distance for control. Strong accuracy
            # and a good roll can get the punt to the end zone corner.
            accuracy = self._kick_skill(punt_profile.placement)
            distance = max(5, distance + round(max(-7, min(5, (accuracy - 75) / 2)) + random.uniform(-4, 4)))
            coverage_runner = self._pick_coverage_tackler(team)
            if coverage_runner is not None:
                self._st_event["coverage_runner"] = player_label(coverage_runner)
                coverage_runner.game_coverage_snaps += 1
                self.drain_player_energy(coverage_runner, "coverage")
        landing_position = self.state.field_position + distance

        if landing_position >= 100:
            receiving_team_obj = self.get_defensive_team()
            kicking_team = self.state.possession
            receiving = "away" if kicking_team == "home" else "home"

            is_pindown = self._check_rouge_pindown(receiving_team_obj, kicking_team, coverage_runner)

            if not is_pindown:
                self.change_possession()
                self.state.field_position = random.randint(15, 25)
                self.state.down = 1
                self.state.yards_to_go = 20
                self.apply_stamina_drain(2)
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                return Play(
                    play_number=self.state.play_number, quarter=self.state.quarter,
                    time=self.state.time_remaining, possession=self.state.possession,
                    field_position=self.state.field_position, down=1, yards_to_go=20,
                    play_type="punt", play_family=family.value,
                    players_involved=[player_label(punter)], yards_gained=-distance,
                    result="punt",
                    description=f"{ptag} punt → {distance} yards into end zone, returned out to {self.state.field_position}",
                    fatigue=round(stamina, 1),
                )
            else:
                self.apply_stamina_drain(2)
                stamina = self.state.home_stamina if kicking_team == "home" else self.state.away_stamina
                play = Play(
                    play_number=self.state.play_number, quarter=self.state.quarter,
                    time=self.state.time_remaining, possession=kicking_team,
                    field_position=self.state.field_position, down=1, yards_to_go=20,
                    play_type="punt", play_family=family.value,
                    players_involved=[player_label(punter)], yards_gained=-distance,
                    result=PlayResult.PINDOWN.value,
                    description=f"{ptag} punt → {distance} yards into end zone — PINDOWN! +1",
                    fatigue=round(stamina, 1),
                )
                self._apply_rouge_pindown(kicking_team, receiving)
                return play

        # SPECIAL TEAMS CHAOS: Check for muffed punt return
        returner = self._pick_returner(receiving_team)
        self._st_event["returner"] = player_label(returner) if returner else None
        muff_prob = self.calculate_muff_probability(returner) * PUNT.MUFF_MULT[punt_kind]
        if returner and random.random() < muff_prob:
            # MUFFED PUNT!
            kicking_team = self.state.possession
            def_team = self.get_defensive_team()
            rtag = player_tag(returner)
            returner.game_muffs += 1
            returner.game_punt_returns += 1

            landing_spot = min(99, self.state.field_position + distance)

            if random.random() < 0.55:
                # Return team recovers but bad field position
                self.change_possession()
                recover_spot = 100 - max(1, landing_spot - random.randint(5, 15))  # Lose yards on muff
                self.state.field_position = max(1, min(99, recover_spot))
                self.state.down = 1
                self.state.yards_to_go = 20
                self.apply_stamina_drain(2)
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

                return Play(
                    play_number=self.state.play_number, quarter=self.state.quarter,
                    time=self.state.time_remaining, possession=self.state.possession,
                    field_position=self.state.field_position, down=1, yards_to_go=20,
                    play_type="punt", play_family=family.value,
                    players_involved=[player_label(punter), player_label(returner)],
                    yards_gained=-distance,
                    result=PlayResult.MUFFED_PUNT.value,
                    description=f"{ptag} punt → {rtag} MUFFED! Returner recovers at {self.state.field_position}",
                    fatigue=round(stamina, 1),
                )
            else:
                # Kicking team recovers! Bell + short field
                # Kicking team gets the ball back
                self.add_score(0.5)  # Bell for recovery
                # Keep possession (don't change), set field position to landing spot
                recover_spot = max(1, min(99, landing_spot + random.randint(0, 5)))
                self.state.field_position = recover_spot
                self.state.down = 1
                self.state.yards_to_go = 20
                self.apply_stamina_drain(2)
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

                # Get kicking team player
                kicker_recoverer = max(self._offense_skill(team), key=lambda p: p.speed)
                ktag = player_tag(kicker_recoverer)

                return Play(
                    play_number=self.state.play_number, quarter=self.state.quarter,
                    time=self.state.time_remaining, possession=self.state.possession,
                    field_position=self.state.field_position, down=1, yards_to_go=20,
                    play_type="punt", play_family=family.value,
                    players_involved=[player_label(punter), player_label(kicker_recoverer)],
                    yards_gained=distance,
                    result=PlayResult.MUFFED_PUNT.value,
                    description=f"{ptag} punt → MUFFED! {ktag} recovers for kicking team at {self.state.field_position}! (+½)",
                    fatigue=round(stamina, 1),
                )

        # ── Punt Return TD check — skill-based ─────────────────────
        def_team = self.get_defensive_team()
        punt_team = self.get_offensive_team()
        td_returner = returner
        base_td_rate = 0.03
        if td_returner:
            # Returner speed bonus: elite speedsters break more
            speed_bonus = 1.0
            if _old(td_returner.speed) >= 92:
                speed_bonus = 1.40
            elif _old(td_returner.speed) >= 85:
                speed_bonus = 1.20
            # Keeper return_keeper archetype bonus
            archetype_info = get_archetype_info(td_returner.archetype) if td_returner.archetype != "none" else {}
            arch_mod = archetype_info.get("return_yards_modifier", 1.0)
            # ST scheme modifiers
            ret_st = ST_SCHEMES.get(def_team.st_scheme, ST_SCHEMES["aces"])
            punt_st = ST_SCHEMES.get(punt_team.st_scheme, ST_SCHEMES["aces"])
            td_rate = base_td_rate * speed_bonus * arch_mod
            td_rate *= ret_st["return_td_modifier"]
            td_rate /= punt_st["coverage_modifier"]
            td_rate *= 1.0 + 0.30 * self._st_return_factor(def_team)
        else:
            td_rate = base_td_rate

        if random.random() < td_rate and td_returner:
            rtag = player_tag(td_returner)
            td_returner.game_punt_returns += 1
            td_returner.game_punt_return_tds += 1
            new_pos = min(99, self.state.field_position + distance)
            td_returner.game_punt_return_yards += new_pos
            self.drain_player_energy(td_returner, "carrier")
            self.change_possession()
            self.add_score(9)
            self.apply_stamina_drain(2)
            stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
            return Play(
                play_number=self.state.play_number, quarter=self.state.quarter,
                time=self.state.time_remaining, possession=self.state.possession,
                field_position=self.state.field_position, down=1, yards_to_go=20,
                play_type="punt", play_family=family.value,
                players_involved=[player_label(punter), player_label(td_returner)],
                yards_gained=new_pos,
                result=PlayResult.PUNT_RETURN_TD.value,
                description=f"{ptag} punt → {rtag} RETURNS IT ALL THE WAY — TOUCHDOWN! +9",
                fatigue=round(stamina, 1),
            )

        if landing_position >= 93 and landing_position < 100:
            endzone_bounce_prob = 0.35 + (landing_position - 93) * 0.08
            if random.random() < endzone_bounce_prob:
                receiving_team_obj = self.get_defensive_team()
                kicking_team = self.state.possession
                receiving = "away" if kicking_team == "home" else "home"

                is_pindown = self._check_rouge_pindown(receiving_team_obj, kicking_team, coverage_runner)

                if not is_pindown:
                    self.change_possession()
                    self.state.field_position = random.randint(15, 25)
                    self.state.down = 1
                    self.state.yards_to_go = 20
                    self.apply_stamina_drain(2)
                    stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                    return Play(
                        play_number=self.state.play_number, quarter=self.state.quarter,
                        time=self.state.time_remaining, possession=self.state.possession,
                        field_position=self.state.field_position, down=1, yards_to_go=20,
                        play_type="punt", play_family=family.value,
                        players_involved=[player_label(punter)], yards_gained=-distance,
                        result="punt",
                        description=f"{ptag} punt → {distance} yards, bounces into end zone, returned out to {self.state.field_position}",
                        fatigue=round(stamina, 1),
                    )
                else:
                    self.apply_stamina_drain(2)
                    stamina = self.state.home_stamina if kicking_team == "home" else self.state.away_stamina
                    play = Play(
                        play_number=self.state.play_number, quarter=self.state.quarter,
                        time=self.state.time_remaining, possession=kicking_team,
                        field_position=self.state.field_position, down=1, yards_to_go=20,
                        play_type="punt", play_family=family.value,
                        players_involved=[player_label(punter)], yards_gained=-distance,
                        result=PlayResult.PINDOWN.value,
                        description=f"{ptag} punt → {distance} yards — bounces into end zone — PINDOWN! +1",
                        fatigue=round(stamina, 1),
                    )
                    self._apply_rouge_pindown(kicking_team, receiving)
                    return play

        landing_spot = 100 - min(99, self.state.field_position + distance)

        # ── Punt Return Phase ────────────────────────────────────────
        punt_coverage_team = self.get_offensive_team()
        returning_team = self.get_defensive_team()

        return_yards = 0
        returner_desc = ""

        if returner and landing_spot > 5:
            return_yards = self._calculate_punt_return_yards(
                returner, returning_team, punt_coverage_team
            )
            # Can't return past midfield+ without it being a TD (handled above)
            # Ensure we don't go past our own territory unrealistically
            return_yards = min(return_yards, 99 - landing_spot)
            final_position = max(1, landing_spot + return_yards)
            returner.game_punt_returns += 1
            returner.game_punt_return_yards += return_yards
            self.drain_player_energy(returner, "carrier")
            rtag = player_tag(returner)
            if return_yards > 0:
                returner_desc = f", {rtag} returns {return_yards} yards"
        else:
            final_position = max(1, landing_spot)

        # Coverage unit tackles the returner
        tackler = coverage_runner or self._pick_coverage_tackler(punt_coverage_team)
        if tackler and return_yards > 0:
            self._st_event["coverage_tackler"] = player_label(tackler)
            tackler.game_st_tackles += 1
            if coverage_runner is None:
                tackler.game_coverage_snaps += 1
        # Additional coverage snap for another unit member
        punt_cov_eligible = [p for p in punt_coverage_team.players
                             if p.position in ("Keeper", "Defensive Line") and p != tackler
                             and p.name not in self._unavailable_in_game(punt_coverage_team)]
        if punt_cov_eligible:
            cov1 = random.choice(punt_cov_eligible)
            cov1.game_coverage_snaps += 1

        self._st_event["return_yards"] = return_yards
        self.change_possession()
        self.state.field_position = max(1, final_position)
        self.state.down = 1
        self.state.yards_to_go = 20

        self.apply_stamina_drain(2)
        stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

        involved = [player_label(punter)]
        if returner and return_yards > 0:
            involved.append(player_label(returner))

        return Play(
            play_number=self.state.play_number,
            quarter=self.state.quarter,
            time=self.state.time_remaining,
            possession=self.state.possession,
            field_position=self.state.field_position,
            down=self.state.down,
            yards_to_go=self.state.yards_to_go,
            play_type="punt",
            play_family=family.value,
            players_involved=involved,
            yards_gained=-distance,
            result="punt",
            description=f"{ptag} punt → {distance} yards{returner_desc}",
            fatigue=round(stamina, 1),
        )

    def get_defensive_team(self) -> Team:
        return self.away_team if self.state.possession == "home" else self.home_team

    def simulate_drop_kick(self, family: PlayFamily = PlayFamily.SNAP_KICK) -> Play:
        team = self.get_offensive_team()
        kicker = max(self._kicker_candidates(team), key=lambda p: p.kicking)
        ptag = player_tag(kicker)
        kicking_team = self.state.possession
        self._begin_st_event("drop_kick", kicker)
        if getattr(self, "_delta_playbook_context", {}).get("delta_bucket") == "power_play":
            from .delta_playbook import PK
            unit = (getattr(self.get_defensive_team(), "installation", None) or {}).get("defense", {})
            if not self._active_dc_call() and any(p.get("package_id") in PK for p in unit.get("packages", ())):
                self._begin_defensive_call("tight")

        # ── Blocked drop kick check ──
        # Drop kicks have a small chance of being blocked.  Diving Wing
        # flankers on the defensive side are specialists at timing the
        # kicker's release and getting a hand on it.
        def_team = self.get_defensive_team()
        dk_block_prob = BASE_BLOCK_DK

        dw_bonus = 0.0
        dw_blocker = None
        for p in def_team.players:
            if p.archetype == "diving_wing" and p.name not in self._unavailable_in_game(def_team):
                tck_score = max(0, scale_rating(p.tackling, "rescale_yac") - 70) / 30.0
                spd_score = max(0, _old(p.speed) - 78) / 22.0  # old scale (SCALE-01)
                kick_score = max(0, p.kicking - 40) / 50.0
                attr_index = (tck_score * 0.45 + spd_score * 0.35 + kick_score * 0.20)
                attr_index = min(1.0, attr_index)
                b = 0.004 + attr_index * 0.008
                if b > dw_bonus:
                    dw_bonus = b
                    dw_blocker = p
        dk_block_prob += dw_bonus

        offense_style_name = self._current_style().get("name", "")
        dk_block_prob *= OFFENSE_BLOCK_MODIFIERS.get(offense_style_name, 1.0)
        defense_style_name = self._current_defense_name()
        dk_block_prob *= DEFENSE_BLOCK_MODIFIERS.get(defense_style_name, 1.0)
        dk_block_prob *= self._returning_team_st().get("block_rush_modifier", 1.0)

        weather_mod = self.weather_info.get("kick_accuracy_modifier", 0.0)
        if weather_mod < -0.05:
            dk_block_prob += 0.005

        dk_block_prob *= self._def_sig("kick_rush") ** 1.4
        call = self._active_dc_call()
        if call.get("package_id") in ("pk_kicker_diamond", "pk_late_down_surge"):
            # More actual intended pressure means less cover; existing block resolution remains.
            rush = max(0, call.get("intended_rushers", 2) - 2)
            dk_block_prob *= 1 + .10 * rush * call.get("package_strength", 0.0)
            self._st_event["delta_kick_pressure"] = call["package_id"]
        dk_block_prob = max(0.0, min(0.12, dk_block_prob))

        if random.random() < dk_block_prob:
            kicker.game_kick_attempts += 1
            kicker.game_dk_attempts += 1
            blocker = dw_blocker if dw_blocker else self._st_blocker(def_team)
            if blocker is None:
                blocker = max(self._defense_players(def_team), key=lambda p: p.speed)
            self._st_event["blocker"] = player_label(blocker)
            btag = player_tag(blocker)
            if random.random() < 0.70:
                self.change_possession()
                self.add_score(0.5)  # Bell for recovery of blocked live kick.
                block_spot = max(1, min(99, self.state.field_position - random.randint(3, 10)))
                self.state.field_position = 100 - block_spot
                self.state.down = 1
                self.state.yards_to_go = 20
                self.apply_stamina_drain(2)
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                if random.random() < 0.15:
                    self.add_score(9)
                    return Play(
                        play_number=self.state.play_number, quarter=self.state.quarter,
                        time=self.state.time_remaining, possession=kicking_team,
                        field_position=self.state.field_position, down=1, yards_to_go=20,
                        play_type="drop_kick", play_family=family.value,
                        players_involved=[player_label(kicker), player_label(blocker)],
                        yards_gained=-block_spot,
                        result=PlayResult.BLOCKED_KICK.value,
                        description=f"{ptag} drop kick BLOCKED by {btag}! RETURNED FOR TOUCHDOWN! +9 (+½ bell)",
                        fatigue=round(stamina, 1),
                    )
                else:
                    return Play(
                        play_number=self.state.play_number, quarter=self.state.quarter,
                        time=self.state.time_remaining, possession=kicking_team,
                        field_position=self.state.field_position, down=1, yards_to_go=20,
                        play_type="drop_kick", play_family=family.value,
                        players_involved=[player_label(kicker), player_label(blocker)],
                        yards_gained=-block_spot,
                        result=PlayResult.BLOCKED_KICK.value,
                        description=f"{ptag} drop kick BLOCKED by {btag}! Defense recovers at {self.state.field_position} (+½ bell)",
                        fatigue=round(stamina, 1),
                    )
            else:
                self.state.down += 1
                if self.state.down > 6:
                    self.change_possession()
                    self.state.field_position = 100 - self.state.field_position
                    self.state.down = 1
                    self.state.yards_to_go = 20
                self.apply_stamina_drain(2)
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                return Play(
                    play_number=self.state.play_number, quarter=self.state.quarter,
                    time=self.state.time_remaining, possession=kicking_team,
                    field_position=self.state.field_position, down=1, yards_to_go=20,
                    play_type="drop_kick", play_family=family.value,
                    players_involved=[player_label(kicker), player_label(blocker)],
                    yards_gained=0,
                    result=PlayResult.BLOCKED_KICK.value,
                    description=f"{ptag} drop kick BLOCKED by {btag}! Kicking team recovers — dead ball",
                    fatigue=round(stamina, 1),
                )

        distance = 100 - self.state.field_position + 10

        # ── Three ways to miss, rolled separately ──
        # The kicker's strike (range, skill, style and archetype), the
        # weather (rain, crosswind, a headwind) and the defense's pressure.
        # The angle from a hash narrows the target (field width).
        execution = (self._drop_kick_success_base(distance, self._kick_skill(kicker.kicking))
                     * self._kick_angle(distance))
        kick_acc = self._current_style().get("kick_accuracy_bonus", 0.0)
        arch_info = get_archetype_info(kicker.archetype)
        kick_arch_bonus = arch_info.get("kick_accuracy_bonus", 0.0)
        execution = max(0.04, min(0.97, execution * (1.0 + kick_acc + kick_arch_bonus)))
        factors = self._snap_kick_miss_factors(distance)
        miss_causes = []
        if random.random() >= execution:
            miss_causes.append("execution")
        if random.random() < factors["weather"]:
            miss_causes.append("weather")
        if random.random() < factors["pressure"]:
            miss_causes.append("pressure")
        self._snap_kick_miss_causes = miss_causes
        kicker.game_kick_attempts += 1
        kicker.game_dk_attempts += 1

        stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

        if not miss_causes:
            self.add_score(5)
            kicker.game_kick_makes += 1
            kicker.game_dk_makes += 1
            weather_tag = f" [{self.weather_info['label']}]" if self.weather != "clear" else ""

            return Play(
                play_number=self.state.play_number,
                quarter=self.state.quarter,
                time=self.state.time_remaining,
                possession=self.state.possession,
                field_position=self.state.field_position,
                down=1,
                yards_to_go=20,
                play_type="drop_kick",
                play_family=family.value,
                players_involved=[player_label(kicker)],
                yards_gained=0,
                result=PlayResult.SUCCESSFUL_KICK.value,
                description=f"{ptag} snap kick {distance}yd — GOOD! +5{weather_tag}",
                fatigue=round(stamina, 1),
            )
        else:
            landing_offset = random.randint(5, 15)
            ball_landing = self.state.field_position + landing_offset
            kicking_team = self.state.possession
            receiving = "away" if kicking_team == "home" else "home"

            # ── LIVE BALL CHECK: long missed DKs can be caught and returned ──
            # Short misses bounce dead, but 50+ yard misses have a real chance
            # of staying airborne and catchable. 60+ are very likely live.
            # This creates genuine risk for long-range DK attempts.
            live_ball_rate = 0.0
            if distance >= 65:
                live_ball_rate = 0.55
            elif distance >= 60:
                live_ball_rate = 0.40
            elif distance >= 55:
                live_ball_rate = 0.25
            elif distance >= 50:
                live_ball_rate = 0.15
            elif distance >= 46:
                live_ball_rate = 0.05
            if "pressure" in miss_causes:
                # A hurried kick comes off low and short, where the defense
                # can field it.
                live_ball_rate = min(0.85, live_ball_rate + V2_ENGINE_CONFIG.get("snap_kick_pressured_live", 0.30))

            if live_ball_rate > 0 and random.random() < live_ball_rate:
                def_team = self.get_defensive_team()
                returner = self._pick_returner(def_team)
                if returner:
                    rtag = player_tag(returner)
                    # catch_spot: from returner's perspective (flipped).
                    # ball_landing is kicking-team yard line; returner catches
                    # near there, flipped to their own orientation.
                    raw_catch = min(99, max(1, ball_landing))
                    catch_spot_returner = max(1, 100 - raw_catch + random.randint(-5, 5))

                    td_rate = 0.04
                    if _old(returner.speed) >= 92:
                        td_rate = 0.08
                    elif _old(returner.speed) >= 85:
                        td_rate = 0.06

                    td_rate *= self._returning_team_st()["return_td_modifier"] / self._kicking_team_st()["coverage_modifier"]
                    td_rate *= 1.0 + 0.30 * self._st_return_factor(def_team)
                    self._st_event["returner"] = player_label(returner)
                    if random.random() < td_rate:
                        return_yds = 100 - catch_spot_returner
                        returner.game_kick_returns += 1
                        returner.game_kick_return_tds += 1
                        returner.game_kick_return_yards += return_yds
                        self.change_possession()
                        self.add_score(9)
                        self.apply_stamina_drain(3)
                        stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                        return Play(
                            play_number=self.state.play_number,
                            quarter=self.state.quarter,
                            time=self.state.time_remaining,
                            possession=self.state.possession,
                            field_position=self.state.field_position,
                            down=1, yards_to_go=20,
                            play_type="drop_kick", play_family=family.value,
                            players_involved=[player_label(kicker), player_label(returner)],
                            yards_gained=return_yds,
                            result=PlayResult.MISSED_DK_RETURN_TD.value,
                            description=f"{ptag} drop kick {distance}yd — NO GOOD! LIVE BALL caught by {rtag} — RETURNED FOR TOUCHDOWN! +9",
                            fatigue=round(stamina, 1),
                        )

                    # A missed snap kick comes down near the posts, in the
                    # middle of the field (field_width.py).
                    return_yards = self._calculate_punt_return_yards(
                        returner, def_team, self.get_offensive_team(),
                        landing_x=FW.MIDDLE + random.uniform(-9, 9))
                    returner.game_kick_returns += 1
                    returner.game_kick_return_yards += return_yards
                    new_fp = max(1, min(99, catch_spot_returner + return_yards))

                    self.change_possession()
                    self.state.field_position = new_fp
                    self.state.down = 1
                    self.state.yards_to_go = 20
                    self.apply_stamina_drain(3)
                    stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                    return Play(
                        play_number=self.state.play_number,
                        quarter=self.state.quarter,
                        time=self.state.time_remaining,
                        possession=self.state.possession,
                        field_position=self.state.field_position,
                        down=1, yards_to_go=20,
                        play_type="drop_kick", play_family=family.value,
                        players_involved=[player_label(kicker), player_label(returner)],
                        yards_gained=return_yards,
                        result=PlayResult.MISSED_DK_RETURNED.value,
                        description=f"{ptag} drop kick {distance}yd — NO GOOD! LIVE BALL caught by {rtag}, returned {return_yards} yds to the {new_fp}",
                        fatigue=round(stamina, 1),
                    )

            # ── Finnish baseball rule: missed kick on downs 1-5 retains possession ──
            # If the live ball check didn't trigger, the ball is dead.
            # The kicking team keeps the ball and advances to the next down.
            if self.state.down <= 5 and not V2_ENGINE_CONFIG.get("missed_snap_kick_turnover", False):
                original_ytg = self.state.yards_to_go
                if ball_landing >= 100:
                    landing_spot = self.state.field_position
                    yards_forward = 0
                else:
                    landing_spot = min(99, ball_landing)
                    yards_forward = max(0, landing_spot - self.state.field_position)
                self.state.field_position = landing_spot
                if yards_forward >= original_ytg:
                    self.state.down = 1
                    self.state.yards_to_go = 20
                else:
                    self.state.down += 1
                    self.state.yards_to_go = max(1, original_ytg - yards_forward)
                self.apply_stamina_drain(3)
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                return Play(
                    play_number=self.state.play_number,
                    quarter=self.state.quarter,
                    time=self.state.time_remaining,
                    possession=self.state.possession,
                    field_position=self.state.field_position,
                    down=self.state.down,
                    yards_to_go=self.state.yards_to_go,
                    play_type="drop_kick",
                    play_family=family.value,
                    players_involved=[player_label(kicker)],
                    yards_gained=yards_forward,
                    result=PlayResult.SNAP_KICK_RECOVERY.value,
                    description=f"{ptag} snap kick {distance}yd — NO GOOD → retained possession (down {self.state.down})",
                    fatigue=round(stamina, 1),
                )

            # ── Down 6: traditional miss logic (possession at risk) ──
            recovery_chance = 0.35
            if kicker.archetype == "kicking_zb":
                recovery_chance = 0.40

            if ball_landing >= 100:
                receiving_team_obj = self.get_defensive_team()
                is_pindown = self._check_rouge_pindown(receiving_team_obj, kicking_team)

                if is_pindown:
                    self.apply_stamina_drain(2)
                    stamina = self.state.home_stamina if kicking_team == "home" else self.state.away_stamina
                    play = Play(
                        play_number=self.state.play_number, quarter=self.state.quarter,
                        time=self.state.time_remaining, possession=kicking_team,
                        field_position=self.state.field_position, down=1, yards_to_go=20,
                        play_type="drop_kick", play_family=family.value,
                        players_involved=[player_label(kicker)], yards_gained=0,
                        result=PlayResult.PINDOWN.value,
                        description=f"{ptag} drop kick {distance}yd — NO GOOD, into the end zone — PINDOWN! +1",
                        fatigue=round(stamina, 1),
                    )
                    self._apply_rouge_pindown(kicking_team, receiving)
                    return play
                else:
                    self.change_possession()
                    self.state.field_position = random.randint(15, 25)
                    self.state.down = 1
                    self.state.yards_to_go = 20
                    self.apply_stamina_drain(2)
                    stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                    return Play(
                        play_number=self.state.play_number, quarter=self.state.quarter,
                        time=self.state.time_remaining, possession=self.state.possession,
                        field_position=self.state.field_position, down=1, yards_to_go=20,
                        play_type="drop_kick", play_family=family.value,
                        players_involved=[player_label(kicker)], yards_gained=0,
                        result=PlayResult.MISSED_KICK.value,
                        description=f"{ptag} drop kick {distance}yd — NO GOOD, returned out of end zone to {self.state.field_position}",
                        fatigue=round(stamina, 1),
                    )

            if random.random() < recovery_chance:
                landing_spot = min(99, ball_landing)
                self.state.field_position = landing_spot
                self.state.down = 1
                self.state.yards_to_go = 20
                self.apply_stamina_drain(3)
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

                return Play(
                    play_number=self.state.play_number,
                    quarter=self.state.quarter,
                    time=self.state.time_remaining,
                    possession=self.state.possession,
                    field_position=self.state.field_position,
                    down=1,
                    yards_to_go=20,
                    play_type="drop_kick",
                    play_family=family.value,
                    players_involved=[player_label(kicker)],
                    yards_gained=landing_offset,
                    result=PlayResult.SNAP_KICK_RECOVERY.value,
                    description=f"{ptag} drop kick {distance}yd — NO GOOD → LIVE BALL! Kicking team recovers at {landing_spot}!",
                    fatigue=round(stamina, 1),
                )
            else:
                self.change_possession()
                self.add_score(0.5)
                landing_spot = max(1, ball_landing)
                self.state.field_position = max(1, 100 - landing_spot)
                self.state.down = 1
                self.state.yards_to_go = 20
                self.apply_stamina_drain(2)
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

                return Play(
                    play_number=self.state.play_number,
                    quarter=self.state.quarter,
                    time=self.state.time_remaining,
                    possession=self.state.possession,
                    field_position=self.state.field_position,
                    down=1,
                    yards_to_go=20,
                    play_type="drop_kick",
                    play_family=family.value,
                    players_involved=[player_label(kicker)],
                    yards_gained=0,
                    result=PlayResult.MISSED_KICK.value,
                    description=f"{ptag} drop kick {distance}yd — NO GOOD → LIVE BALL! Defense recovers (+½)",
                    fatigue=round(stamina, 1),
                )

    def simulate_place_kick(self, family: PlayFamily = PlayFamily.TERRITORY_KICK) -> Play:
        team = self.get_offensive_team()
        kicker = max(self._kicker_candidates(team), key=lambda p: p.kicking)
        ptag = player_tag(kicker)

        self._begin_st_event("place_kick", kicker)
        # SPECIAL TEAMS CHAOS: Check for blocked kick FIRST
        block_prob = self.calculate_block_probability(kick_type="kick")
        if random.random() < block_prob:
            kicker.game_kick_attempts += 1
            kicker.game_pk_attempts += 1
            def_team = self.get_defensive_team()
            blocker = self._st_blocker(def_team)
            if blocker is None:
                blocker = max(self._defense_players(def_team), key=lambda p: p.speed)
            btag = player_tag(blocker)

            # 70% defense recovers, 30% offense recovers
            if random.random() < 0.70:
                # Defense recovers - chance for return TD or short field
                self.change_possession()
                self.add_score(0.5)  # Bell for recovery of blocked live kick.
                # Ball is behind LOS
                block_spot = max(1, min(99, self.state.field_position - random.randint(3, 10)))
                self.state.field_position = 100 - block_spot  # Flip for receiving team
                self.state.down = 1
                self.state.yards_to_go = 20
                self.apply_stamina_drain(2)
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

                # 15% chance of return TD
                if random.random() < 0.15:
                    self.add_score(9)
                    return Play(
                        play_number=self.state.play_number, quarter=self.state.quarter,
                        time=self.state.time_remaining, possession=self.state.possession,
                        field_position=self.state.field_position, down=1, yards_to_go=20,
                        play_type="place_kick", play_family=family.value,
                        players_involved=[player_label(kicker), player_label(blocker)],
                        yards_gained=-block_spot,
                        result=PlayResult.BLOCKED_KICK.value,
                        description=f"{ptag} place kick BLOCKED by {btag}! RETURNED FOR TOUCHDOWN! +9 (+½ bell)",
                        fatigue=round(stamina, 1),
                    )
                else:
                    return Play(
                        play_number=self.state.play_number, quarter=self.state.quarter,
                        time=self.state.time_remaining, possession=self.state.possession,
                        field_position=self.state.field_position, down=1, yards_to_go=20,
                        play_type="place_kick", play_family=family.value,
                        players_involved=[player_label(kicker), player_label(blocker)],
                        yards_gained=-block_spot,
                        result=PlayResult.BLOCKED_KICK.value,
                        description=f"{ptag} place kick BLOCKED by {btag}! Defense recovers at {self.state.field_position} (+½ bell)",
                        fatigue=round(stamina, 1),
                    )
            else:
                # Kicking team recovers: dead ball, the down is consumed
                # (README, Blocked Kicks). Turnover only after 6th down,
                # matching the blocked snap kick.
                loss = random.randint(3, 10)
                self.state.field_position = max(1, self.state.field_position - loss)
                self.state.yards_to_go += loss
                self.state.down += 1
                turnover = self.state.down > 6
                if turnover:
                    self.change_possession()
                    self.state.field_position = 100 - self.state.field_position
                    self.state.down = 1
                    self.state.yards_to_go = 20
                self.apply_stamina_drain(2)
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                desc = (f"{ptag} place kick BLOCKED! Kicking team recovers — turnover on downs!"
                        if turnover else
                        f"{ptag} place kick BLOCKED! Kicking team recovers — dead ball")

                return Play(
                    play_number=self.state.play_number, quarter=self.state.quarter,
                    time=self.state.time_remaining, possession=self.state.possession,
                    field_position=self.state.field_position, down=self.state.down,
                    yards_to_go=self.state.yards_to_go,
                    play_type="place_kick", play_family=family.value,
                    players_involved=[player_label(kicker)],
                    yards_gained=-loss,
                    result=PlayResult.BLOCKED_KICK.value,
                    description=desc,
                    fatigue=round(stamina, 1),
                )

        distance = 100 - self.state.field_position + 10

        # ── Max field goal distance: 65 yards ──
        # Beyond 65 yards is physically impossible for a place kick.
        # If they're too far, punt instead (handled by kick decision logic).
        if distance > max(65, V2_ENGINE_CONFIG.get("place_kick_max_distance", 54) + self._kick_range_shift()):
            # Too far for a place kick — treat as missed/punt-like
            self.change_possession()
            self.state.field_position = 100 - self.state.field_position
            self.state.down = 1
            self.state.yards_to_go = 20
            stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
            return Play(
                play_number=self.state.play_number,
                quarter=self.state.quarter,
                time=self.state.time_remaining,
                possession=self.state.possession,
                field_position=self.state.field_position,
                down=1, yards_to_go=20,
                play_type="place_kick", play_family=family.value,
                players_involved=[player_label(kicker)],
                yards_gained=0,
                result=PlayResult.MISSED_KICK.value,
                description=f"{ptag} field goal {distance}yd — NO GOOD! (out of range)",
                fatigue=round(stamina, 1),
            )

        # ── Kicker-range success model ──
        # Uses the same model as _place_kick_success: the kicker determines
        # a comfortable range.  Within range, kicks are near-automatic.
        # Beyond range, success drops off.
        success_prob = self._place_kick_success(distance, self._kick_skill(kicker.kicking))

        # Style, archetype, and weather modifiers (secondary adjustments)
        kick_acc = self._current_style().get("kick_accuracy_bonus", 0.0)
        arch_info = get_archetype_info(kicker.archetype)
        kick_arch_bonus = arch_info.get("kick_accuracy_bonus", 0.0)
        weather_kick_mod = self._kick_weather_accuracy()
        success_prob *= (1.0 + kick_acc + kick_arch_bonus + weather_kick_mod)
        success_prob = max(0.10, min(0.98, success_prob))
        kicker.game_kick_attempts += 1
        kicker.game_pk_attempts += 1

        stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina

        if random.random() < success_prob:
            self.add_score(3)
            kicker.game_kick_makes += 1
            kicker.game_pk_makes += 1
            weather_tag = f" [{self.weather_info['label']}]" if self.weather != "clear" else ""

            return Play(
                play_number=self.state.play_number,
                quarter=self.state.quarter,
                time=self.state.time_remaining,
                possession=self.state.possession,
                field_position=self.state.field_position,
                down=1,
                yards_to_go=20,
                play_type="place_kick",
                play_family=family.value,
                players_involved=[player_label(kicker)],
                yards_gained=0,
                result=PlayResult.SUCCESSFUL_KICK.value,
                description=f"{ptag} field goal {distance}yd — GOOD! +3{weather_tag}",
                fatigue=round(stamina, 1),
            )
        else:
            kicking_team = self.state.possession
            receiving = "away" if kicking_team == "home" else "home"
            ball_landing = self.state.field_position + distance + random.randint(-5, 10)

            # ── Finnish baseball rule: missed field goal on downs 4-5 retains possession ──
            if self.state.down <= 5:
                self.state.down += 1
                self.apply_stamina_drain(2)
                stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                return Play(
                    play_number=self.state.play_number,
                    quarter=self.state.quarter,
                    time=self.state.time_remaining,
                    possession=self.state.possession,
                    field_position=self.state.field_position,
                    down=self.state.down,
                    yards_to_go=self.state.yards_to_go,
                    play_type="place_kick",
                    play_family=family.value,
                    players_involved=[player_label(kicker)],
                    yards_gained=0,
                    result=PlayResult.SNAP_KICK_RECOVERY.value,
                    description=f"{ptag} field goal {distance}yd — NO GOOD → retained possession (down {self.state.down})",
                    fatigue=round(stamina, 1),
                )

            # ── Down 6: traditional miss logic (possession at risk) ──
            if ball_landing >= 100:
                receiving_team_obj = self.get_defensive_team()
                is_pindown = self._check_rouge_pindown(receiving_team_obj, kicking_team)

                if is_pindown:
                    self.apply_stamina_drain(2)
                    stamina = self.state.home_stamina if kicking_team == "home" else self.state.away_stamina
                    play = Play(
                        play_number=self.state.play_number, quarter=self.state.quarter,
                        time=self.state.time_remaining, possession=kicking_team,
                        field_position=self.state.field_position, down=1, yards_to_go=20,
                        play_type="place_kick", play_family=family.value,
                        players_involved=[player_label(kicker)], yards_gained=0,
                        result=PlayResult.PINDOWN.value,
                        description=f"{ptag} field goal {distance}yd — NO GOOD, through the end zone — PINDOWN! +1",
                        fatigue=round(stamina, 1),
                    )
                    self._apply_rouge_pindown(kicking_team, receiving)
                    return play
                else:
                    self.change_possession()
                    self.state.field_position = random.randint(15, 25)
                    self.state.down = 1
                    self.state.yards_to_go = 20
                    self.apply_stamina_drain(2)
                    stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
                    return Play(
                        play_number=self.state.play_number, quarter=self.state.quarter,
                        time=self.state.time_remaining, possession=self.state.possession,
                        field_position=self.state.field_position, down=1, yards_to_go=20,
                        play_type="place_kick", play_family=family.value,
                        players_involved=[player_label(kicker)], yards_gained=0,
                        result=PlayResult.MISSED_KICK.value,
                        description=f"{ptag} field goal {distance}yd — NO GOOD, returned out of end zone to {self.state.field_position}",
                        fatigue=round(stamina, 1),
                    )

            self.change_possession()
            self.state.field_position = max(1, 100 - ball_landing)
            self.state.down = 1
            self.state.yards_to_go = 20

            return Play(
                play_number=self.state.play_number,
                quarter=self.state.quarter,
                time=self.state.time_remaining,
                possession=self.state.possession,
                field_position=self.state.field_position,
                down=1,
                yards_to_go=20,
                play_type="place_kick",
                play_family=family.value,
                players_involved=[player_label(kicker)],
                yards_gained=0,
                result=PlayResult.MISSED_KICK.value,
                description=f"{ptag} field goal {distance}yd — NO GOOD",
                fatigue=round(stamina, 1),
            )

    def simulate_single_play(self, style: str = "balanced", field_position: int = 40,
                              down: int = 1, yards_to_go: int = 20) -> Dict:
        self.state.field_position = field_position
        self.state.down = down
        self.state.yards_to_go = yards_to_go
        self.state.possession = "home"

        old_style = self.home_team.offense_style
        self.home_team.offense_style = style
        self.home_style = OFFENSE_STYLES.get(style, OFFENSE_STYLES["balanced"])

        play = self.simulate_play()

        self.home_team.offense_style = old_style
        self.home_style = OFFENSE_STYLES.get(old_style, OFFENSE_STYLES["balanced"])

        return self.play_to_dict(play)

    def get_offensive_team(self) -> Team:
        return self.home_team if self.state.possession == "home" else self.away_team

    def add_score(self, points: float):
        if self.state.possession == "home":
            self.state.home_score += points
        else:
            self.state.away_score += points
        # ERA tracking: only attribute to keeper when the scoring team
        # is the one that started the play with possession (offensive score).
        # Defensive scores (INT return TDs, safeties) change possession first,
        # so self.state.possession != self._play_start_possession.
        play_start = getattr(self, '_play_start_possession', None)
        if play_start and self.state.possession == play_start:
            self._attribute_points_to_keeper(points)

    def _attribute_points_to_keeper(self, points: float):
        """Attribute points scored against the defense to all keepers on the field."""
        def_team = self.get_defensive_team()
        active_keepers = self._get_defenders_by_group(def_team)["keeper"]
        if not active_keepers:
            return
        share = points / len(active_keepers)
        for p in active_keepers:
            p.game_points_allowed_in_coverage += share

    def change_possession(self):
        self.state.possession = "away" if self.state.possession == "home" else "home"
        self.state.kick_mode = False

    def get_available_players(self, team: Team, top_n: int = 8) -> List:
        """Return top_n players from team who are not injured in this game."""
        injured = self._hard_out(team)
        available = [p for p in team.players if p.name not in injured]
        return available[:top_n]

    def _team_of_player(self, player) -> Optional[Team]:
        """The roster a player belongs to, by identity.  Possession can
        flip during a play, so it never decides whose player got hurt."""
        for team in (self.home_team, self.away_team):
            for p in team.players:
                if p is player:
                    return team
        return None

    def _find_player_by_label(self, team: Team, label: str):
        if not label:
            return None
        for p in team.players:
            if player_label(p) == label:
                return p
        return None

    def _roll_player_injury(self, player, team: Team, play_type: str) -> Optional[dict]:
        """One injury roll for one participant.  Fatigue raises the risk
        the same way for every player on the field, offense or defense."""
        if self.injury_tracker is None or team is None:
            return None
        if player.injured_in_game:
            return None
        is_home = (team is self.home_team)

        # Apply fatigue-driven injury multiplier to the player's stamina
        # before rolling (lower current_stamina = higher injury chance in
        # the injury tracker's roll_in_game_injury)
        original_stamina = getattr(player, 'current_stamina', 100.0)
        fatigue_mult = self.fatigue_injury_multiplier(player)
        if fatigue_mult > 1.0:
            player.current_stamina = max(10.0, original_stamina / fatigue_mult)

        injury = self.injury_tracker.roll_in_game_injury(
            player, team.name, self.game_week, play_type
        )

        if fatigue_mult > 1.0:
            player.current_stamina = original_stamina
        if injury is None:
            return None

        # Mark player as out for the rest of this game
        player.injured_in_game = True
        injured_set = (self._home_injured_in_game if is_home
                       else self._away_injured_in_game)
        injured_set.add(player.name)

        from engine.injuries import find_substitute, InGameInjuryEvent
        sub, is_oop = find_substitute(
            team.players, player, set(), injured_set | self._ejected_names(team)
        )

        event = InGameInjuryEvent(
            player_name=player.name,
            position=player.position,
            description=injury.description,
            tier=injury.tier,
            category=injury.category,
            is_season_ending=injury.is_season_ending,
            substitute_name=sub.name if sub else None,
            substitute_position=sub.position if sub else None,
            is_out_of_position=is_oop,
        )
        self.in_game_injuries.append(event)
        return event

    def check_in_game_injury(self, player, play_type: str = "default") -> Optional[dict]:
        """
        Roll for an in-game injury on a ball handler after a play.

        Uses the "structural strain" model: fatigue increases injury risk.
        Plus a 0.2% "freak injury" chaos factor on any play.  The player's
        own roster decides the team, not whoever has the ball afterward.
        """
        if self.injury_tracker is None:
            return None
        if player.injured_in_game:
            return None

        # Freak injury chaos factor: 0.2% on any play regardless of fatigue
        if random.random() < 0.002:
            play_type = "run"  # Force a check with normal rates

        team = self._team_of_player(player)
        if team is None:
            snap = getattr(self, "_snap_possession", None) or self.state.possession
            team = self.home_team if snap == "home" else self.away_team
        return self._roll_player_injury(player, team, play_type)

    def check_defender_injury(self, player, play_type: str = "tackle") -> Optional[dict]:
        """Roll for in-game injury on a defensive player."""
        if self.injury_tracker is None:
            return None
        if player.injured_in_game:
            return None
        team = self._team_of_player(player)
        if team is None:
            snap = getattr(self, "_snap_possession", None) or self.state.possession
            team = self.away_team if snap == "home" else self.home_team
        return self._roll_player_injury(player, team, play_type)

    def _check_exposure_injuries(self, play: Play) -> None:
        """Contact the play functions do not roll for themselves: the
        punt returner who gets tackled, and the passer and rusher on a
        sack.  Each participant is named on the play or the rush event
        and looked up on their own roster; nobody is assumed."""
        if self.injury_tracker is None:
            return
        snap = getattr(self, "_snap_possession", None) or self.state.possession
        offense = self.home_team if snap == "home" else self.away_team
        defense = self.away_team if snap == "home" else self.home_team

        if (play.play_type == "punt" and play.result == "punt"
                and len(play.players_involved or []) >= 2):
            returner = self._find_player_by_label(defense, play.players_involved[1])
            if returner is not None:
                self._roll_player_injury(returner, defense, "punt")

        rush = getattr(self, "_rush_event", None)
        if rush and rush.get("outcome") == "sack" and play.play_type == "kick_pass":
            passer = self._find_player_by_label(
                offense, (play.players_involved or [None])[0])
            if passer is not None:
                self._roll_player_injury(passer, offense, "run")
            rusher = self._find_player_by_label(defense, rush.get("rusher"))
            if rusher is not None:
                self._roll_player_injury(rusher, defense, "tackle")

    def get_fatigue_factor(self) -> float:
        stamina = self.state.home_stamina if self.state.possession == "home" else self.state.away_stamina
        if stamina >= 70:
            return 1.0
        else:
            return 0.7 + (stamina / 70) * 0.3

    def apply_stamina_drain(self, amount: float):
        weather_drain = 1.0 + self.weather_info.get("stamina_drain_modifier", 0.0)
        adjusted = amount * weather_drain
        if self.state.possession == "home":
            self.state.home_stamina = max(40, self.state.home_stamina - adjusted)
        else:
            self.state.away_stamina = max(40, self.state.away_stamina - adjusted)

    # ── Per-player fatigue system ──

    def drain_player_energy(self, player, play_type: str = "run"):
        """Drain a player's game_energy based on involvement type.

        V2 Fatigue Tiers: drain rate depends on player's talent tier.
        Elite (overall >= 82): 0.8x drain rate
        Standard (62-81): 1.0x drain rate
        Low (< 62): 1.5x drain rate

        Drain is also **progressive** — small in Q1/Q2, ramps up in Q3/Q4.
        """
        drain_map = {
            "carrier": 1.8,
            "lateral": 1.5,
            "kick_pass": 1.2,
            "tackler": 1.2,
            "lineman": 0.6,
            "run": 1.8,
        }
        # Progressive multiplier: Q1 0.6×, Q2 0.8×, Q3 1.1×, Q4 1.4×
        quarter = self.state.quarter
        quarter_mult = {1: 0.6, 2: 0.8, 3: 1.1, 4: 1.4}.get(quarter, 1.0)
        base_drain = drain_map.get(play_type, 1.2)
        weather_mult = 1.0 + self.weather_info.get("stamina_drain_modifier", 0.0)

        # V2: Fatigue tier multiplier
        tier_mult = 1.0
        if V2_ENGINE_CONFIG.get("work_rate_effect_enabled", False):
            # V3.6: stamina sets how fast a player drains.
            tier_mult = max(0.5, 1.6 - scale_rating(getattr(player, "stamina", 35)) / 100.0)
        elif V2_ENGINE_CONFIG.get("fatigue_tiers_enabled", False):
            tier = player.fatigue_tier
            if tier == FatigueTier.ELITE.value:
                tier_mult = 0.8   # Elite players drain slower
            elif tier == FatigueTier.LOW.value:
                tier_mult = 1.5   # Low-tier players drain faster

        player.game_energy = max(0.0, player.game_energy - base_drain * quarter_mult * weather_mult * tier_mult)

        # Track touch for rhythm
        if play_type in ("carrier", "run", "lateral", "kick_pass"):
            player.plays_since_last_touch = 0

    def player_fatigue_modifier(self, player) -> float:
        """Returns a multiplier (0.40 to 1.0) based on player's current energy.

        V2 Fatigue Tiers modify the severity of stat loss:
        Elite: 0.5x stat loss per energy point (more resilient)
        Standard: 1.0x stat loss (baseline)
        Low: 1.5x stat loss (degrades faster)

        The "fatigue cliff" remains — below 40% energy, performance
        degrades sharply.  But elite players handle it better.
        """
        energy = player.game_energy

        # V2: Tier-based stat loss multiplier
        stat_loss_mult = 1.0
        if V2_ENGINE_CONFIG.get("work_rate_effect_enabled", False):
            # V3.6: work rate sets how much tiredness costs.
            wr = scale_rating(player.work_rate_rating)
            stat_loss_mult = max(0.5, min(1.5, 1.0 + (75.0 - wr) / 40.0))
        elif V2_ENGINE_CONFIG.get("fatigue_tiers_enabled", False):
            tier = player.fatigue_tier
            if tier == FatigueTier.ELITE.value:
                stat_loss_mult = 0.5   # Elite feels fatigue half as much
            elif tier == FatigueTier.LOW.value:
                stat_loss_mult = 1.5   # Low-tier feels it 50% more

        if V2_ENGINE_CONFIG.get("fatigue_curve_linear", False) and energy >= 40:
            # V3.5: every point of tiredness costs a little (0.4% at the
            # default slope), so travel, carried fatigue and work rate show
            # up. At 60 energy this meets the old curve (15% for a standard
            # player); below 40 the old cliff still applies.
            slope = V2_ENGINE_CONFIG.get("fatigue_curve_slope", 0.004)
            penalty = (100.0 - energy) * slope * stat_loss_mult
            return max(0.70, 1.0 - penalty)
        if energy >= 80:
            return 1.0
        elif energy >= 60:
            penalty = 0.05 * stat_loss_mult
            return max(0.85, 1.0 - penalty)
        elif energy >= 40:
            penalty = 0.15 * stat_loss_mult
            return max(0.70, 1.0 - penalty)
        elif energy >= 20:
            # The cliff: linear ramp
            base_penalty = 0.15 + (40 - energy) / 20 * 0.30
            penalty = base_penalty * stat_loss_mult
            return max(0.40, 1.0 - penalty)
        else:
            # Emergency zone
            penalty = 0.60 * stat_loss_mult
            return max(0.25, 1.0 - penalty)

    def fatigue_injury_multiplier(self, player) -> float:
        """Fatigued players are more injury-prone.

        Uses the "structural strain" model: injury chance scales with
        fatigue. The cliff below 40% makes continued use dangerous.
        """
        energy = player.game_energy
        if energy >= 80:
            return 1.0
        elif energy >= 60:
            return 1.0
        elif energy >= 40:
            return 1.5  # +50% injury risk
        elif energy >= 20:
            return 2.5  # +150% injury risk — body breaking down
        else:
            return 4.0  # +300% injury risk — reckless to keep playing

    # ── Coaching Substitution System ────────────────────────────────
    # Between drives, coaches evaluate whether to bench struggling or
    # exhausted starters and sub in backups.  Triggers:
    #   1. Performance: starter with 2+ fumbles or terrible YPC gets pulled
    #   2. Fatigue: starter with <30 energy gets rested for a drive
    #   3. Blowout: 25+ point lead in Q3/Q4, starters get pulled
    # Benched players can return (unlike injured players) — fatigue rests
    # last 1 drive, performance benches last until halftime or end of game.

    def _benched_names(self, team) -> set:
        """Return set of player names currently benched on this team."""
        if team == self.home_team:
            return set(self._home_benched.keys())
        return set(self._away_benched.keys())

    def _bench_player(self, team, player, reason: str, duration: str = "drive"):
        """Bench a player. duration: 'drive' (1 drive rest), 'half' (until halftime/end),
        'game' (rest of game, e.g. blowout protection)."""
        benched = self._home_benched if team == self.home_team else self._away_benched
        benched[player.name] = {"reason": reason, "duration": duration, "drive_count": 0}

        # Find the backup who replaces them
        injured = self._hard_out(team)
        excluded = injured | set(benched.keys())
        same_pos = [p for p in team.players if p.position == player.position
                    and p.name not in excluded]
        sub_name = None
        if same_pos:
            sub = max(same_pos, key=lambda p: p.overall)
            sub_name = sub.name

        self._substitution_log.append({
            "team": team.name,
            "quarter": self.state.quarter,
            "time_remaining": self.state.time_remaining,
            "benched_player": player.name,
            "benched_position": player.position,
            "reason": reason,
            "duration": duration,
            "substitute": sub_name,
        })

    def _unbench_player(self, team, player_name: str):
        """Return a benched player to active duty."""
        benched = self._home_benched if team == self.home_team else self._away_benched
        benched.pop(player_name, None)

    def _process_bench_expirations(self, team) -> set:
        """Check if any benched players should return (drive-based rest expired).

        Returns set of player names just returned from the bench so they
        can be excluded from immediate re-benching (prevents bounce loop).
        """
        benched = self._home_benched if team == self.home_team else self._away_benched
        expired = []
        for name, info in benched.items():
            info["drive_count"] = info.get("drive_count", 0) + 1
            if info["duration"] == "drive" and info["drive_count"] >= 1:
                expired.append(name)
        for name in expired:
            benched.pop(name, None)
        return set(expired)

    def _is_last_kicker(self, team, player, already_out: set) -> bool:
        """Return True if benching this player would leave the team with no kicker."""
        if player.position != "Zeroback":
            return False
        other_kickers = [p for p in team.players
                         if p.position == "Zeroback"
                         and p.name != player.name
                         and p.name not in already_out]
        return len(other_kickers) == 0

    def evaluate_coaching_substitutions(self, just_returned: set = None):
        """Between drives, coaches evaluate performance and fatigue to decide subs.

        Called at the start of each drive (after energy recovery). Coaches on
        BOTH teams evaluate their personnel — offense evaluates their own
        players, defense evaluates theirs.

        just_returned: players who just came off the bench this drive — skip
        them to prevent immediate re-benching (bounce loop).
        """
        if just_returned is None:
            just_returned = set()
        for team in (self.home_team, self.away_team):
            benched = self._home_benched if team == self.home_team else self._away_benched
            injured = self._hard_out(team)
            already_out = injured | set(benched.keys()) | just_returned

            # ── 1. Blowout protection: graduated backup rotation ──
            score_diff = self.state.home_score - self.state.away_score
            if team == self.away_team:
                score_diff = -score_diff
            tier = self._blowout_tier(score_diff)

            if tier >= 2:
                # Tier 2+: pull ALL skill-position starters for the game
                skill = [p for p in team.players
                         if p.position in ("Zeroback", "Halfback", "Wingback",
                                           "Slotback", "Viper")
                         and p.name not in already_out
                         and getattr(p, 'game_role', '') == "STARTER"]
                for p in skill:
                    if self._is_last_kicker(team, p, already_out):
                        continue
                    backups = [b for b in team.players
                               if b.position == p.position
                               and b.name not in already_out
                               and b.name != p.name]
                    if backups:
                        self._bench_player(team, p, "blowout_rest", "game")
                        already_out.add(p.name)

                # Tier 3: also rest defensive starters
                if tier >= 3:
                    def_starters = [p for p in team.players
                                    if p.position in ("Keeper", "Defensive Line")
                                    and p.name not in already_out
                                    and getattr(p, 'game_def_role', '') == "STARTER"]
                    for p in def_starters:
                        backups = [b for b in team.players
                                   if b.position == p.position
                                   and b.name not in already_out
                                   and b.name != p.name]
                        if backups:
                            self._bench_player(team, p, "blowout_rest", "game")
                            already_out.add(p.name)

                continue  # Skip other checks during blowout — just rest starters

            if tier == 1:
                # Tier 1 (soft rotation): rotate 1-2 starters out per drive
                # to give backups reps without pulling the whole unit at once.
                skill = [p for p in team.players
                         if p.position in ("Zeroback", "Halfback", "Wingback",
                                           "Slotback", "Viper")
                         and p.name not in already_out
                         and getattr(p, 'game_role', '') == "STARTER"]
                # Sort by usage (most touches first) — rest the workhorses
                skill.sort(key=lambda p: getattr(p, 'game_touches', 0), reverse=True)
                rested_this_drive = 0
                for p in skill:
                    if rested_this_drive >= 2:
                        break
                    if self._is_last_kicker(team, p, already_out):
                        continue
                    backups = [b for b in team.players
                               if b.position == p.position
                               and b.name not in already_out
                               and b.name != p.name]
                    if backups:
                        # ~60% chance per eligible starter — coaches rotate
                        # rather than pulling everyone at once
                        if random.random() < 0.60:
                            self._bench_player(team, p, "blowout_rotation", "drive")
                            already_out.add(p.name)
                            rested_this_drive += 1
                # Don't skip other checks — tier 1 is soft, allow fatigue
                # and performance checks to also fire.

            # ── 2. Performance-based benching ──
            # Bench starters who are actively hurting the team
            skill = [p for p in team.players
                     if p.position in ("Zeroback", "Halfback", "Wingback",
                                       "Slotback", "Viper")
                     and p.name not in already_out
                     and getattr(p, 'game_role', '') == "STARTER"]

            for p in skill:
                should_bench = False
                reason = ""

                # 2a. Multiple fumbles — coaches lose trust
                fumbles = getattr(p, 'game_fumbles', 0)
                if fumbles >= 2:
                    should_bench = True
                    reason = "fumbles"

                # 2b. Zeroback with multiple turnovers (fumbles + INTs thrown)
                if p.position == "Zeroback":
                    kp_ints = getattr(p, 'game_kick_pass_interceptions', 0)
                    total_turnovers = fumbles + kp_ints
                    if total_turnovers >= 3:
                        should_bench = True
                        reason = "turnovers"

                    # 2b-i. "Change of pace" ZB swap — real coaches pull a
                    # QB who's getting picked off repeatedly, even if the
                    # game is still winnable.  Trigger at 2+ INTs paired
                    # with poor completion%, which indicates the defense
                    # has the starter's number.
                    #
                    # Talent-gap sanity check: don't pull a OVR 77 starter
                    # for a OVR 40 backup in a close game — the bench can't
                    # help you win.  The change-of-pace only works when
                    # there's a comparable backup to rotate in.  In a
                    # blowout we tolerate a bigger drop-off because the
                    # game isn't winnable anyway.  In a close game we
                    # require a near-peer backup (within ~5 OVR).
                    if not should_bench and kp_ints >= 2:
                        attempts = getattr(p, 'game_kick_pass_attempts', 0)
                        completions = getattr(p, 'game_kick_pass_completions', 0)
                        comp_pct = (completions / attempts) if attempts >= 6 else 1.0
                        if comp_pct < 0.40:
                            zb_backups = [b for b in team.players
                                          if b.position == "Zeroback"
                                          and b.name not in already_out
                                          and b.name != p.name]
                            if zb_backups:
                                best_backup = max(
                                    zb_backups,
                                    key=lambda b: getattr(b, 'overall', 0),
                                )
                                starter_ovr = _old(getattr(p, 'overall', 35))
                                backup_ovr = _old(getattr(best_backup, 'overall', 15))
                                ovr_gap = starter_ovr - backup_ovr

                                abs_diff = abs(self._get_score_diff())
                                if abs_diff <= 14:
                                    # Close game: near-peer only (≤5 OVR)
                                    talent_ok = ovr_gap <= 5
                                else:
                                    # Loose/blowout game: tolerate ≤12 OVR
                                    talent_ok = ovr_gap <= 12

                                if talent_ok:
                                    # Hook probability scales with quarter:
                                    # Q1 30%, Q2 50%, Q3+ 70%
                                    hook_prob = 0.30 + 0.20 * max(0, self.state.quarter - 1)
                                    hook_prob = min(0.70, hook_prob)
                                    if random.random() < hook_prob:
                                        should_bench = True
                                        reason = "change_of_pace"

                # 2c. Ball carrier with lots of carries but terrible YPC
                carries = getattr(p, 'game_rush_carries', 0)
                rush_yards = getattr(p, 'game_rushing_yards', 0)
                if carries >= 8 and carries > 0:
                    ypc = rush_yards / carries
                    if ypc < 1.5:
                        # ~40% chance coach pulls them — coaches give leeway
                        if random.random() < 0.40:
                            should_bench = True
                            reason = "ineffective"

                if should_bench and not self._is_last_kicker(team, p, already_out):
                    # Check that a backup exists
                    backups = [b for b in team.players
                               if b.position == p.position
                               and b.name not in already_out
                               and b.name != p.name]
                    if backups:
                        self._bench_player(team, p, reason, "half")
                        already_out.add(p.name)

            if V2_ENGINE_CONFIG.get("shift_rotation_enabled", False):
                continue  # fatigue rotation handled by _rotate_shifts at every dead ball

            # ── 3. Fatigue / workload rotation ──
            # Coaches rest workhorse players who've been carrying the load.
            # Two triggers:
            #   a) Energy below threshold (rarely happens due to recovery)
            #   b) Heavy usage: 12+ carries by Q3, or 18+ by Q4 — coaches
            #      want to keep their starter fresh for the next game.
            # Also gives backups reps, which is realistic.
            active_skill = [p for p in team.players
                            if p.position in ("Zeroback", "Halfback", "Wingback",
                                              "Slotback", "Viper")
                            and p.name not in already_out
                            and getattr(p, 'game_role', '') == "STARTER"]

            for p in active_skill:
                should_rest = False
                # a) Energy-based rest
                energy_threshold = 45 if self.state.quarter >= 3 else 30
                if p.game_energy < energy_threshold:
                    should_rest = True

                # b) Workload-based rest — high-usage backs get a breather
                carries = getattr(p, 'game_rush_carries', 0)
                touches = getattr(p, 'game_touches', 0)
                if self.state.quarter >= 3 and carries >= 12:
                    # More likely to rest as carries pile up
                    rest_prob = min(0.40, 0.15 + (carries - 12) * 0.05)
                    if random.random() < rest_prob:
                        should_rest = True
                elif self.state.quarter >= 4 and touches >= 18:
                    if random.random() < 0.30:
                        should_rest = True

                if should_rest and not self._is_last_kicker(team, p, already_out):
                    backups = [b for b in team.players
                               if b.position == p.position
                               and b.name not in already_out
                               and b.name != p.name]
                    if backups:
                        self._bench_player(team, p, "fatigue_rest", "drive")
                        already_out.add(p.name)

            # ── 4. Defensive rotation (less frequent) ──
            defenders = [p for p in team.players
                         if p.position in ("Keeper", "Defensive Line")
                         and p.name not in already_out
                         and getattr(p, 'game_def_role', '') == "STARTER"]

            for p in defenders:
                should_rest = False
                if p.game_energy < (40 if self.state.quarter >= 3 else 25):
                    should_rest = True
                # Defensive players with 10+ tackles get rested
                tackles = getattr(p, 'game_tackles', 0)
                if self.state.quarter >= 3 and tackles >= 10:
                    if random.random() < 0.25:
                        should_rest = True
                if should_rest:
                    backups = [b for b in team.players
                               if b.position == p.position
                               and b.name not in already_out
                               and b.name != p.name]
                    if backups and random.random() < 0.50:
                        self._bench_player(team, p, "fatigue_rest", "drive")
                        already_out.add(p.name)

    def _clear_halftime_benches(self):
        """At halftime, players benched for 'half' duration return."""
        for benched in (self._home_benched, self._away_benched):
            expired = [name for name, info in benched.items()
                       if info["duration"] == "half"]
            for name in expired:
                benched.pop(name, None)

    def recover_energy_between_drives(self):
        """Between drives, both sides recover energy.

        The offense (about to start a new drive) gets a full recovery bump.
        The defense (just finished a shift) gets a smaller bump — they were
        exerting themselves on the previous drive and the changeover is brief.
        """
        off_team = self.get_offensive_team()
        def_team = self.get_defensive_team()
        off_rec = V2_ENGINE_CONFIG.get("drive_change_recovery_off", 5.0)
        def_rec = V2_ENGINE_CONFIG.get("drive_change_recovery_def", 3.0)
        for p in off_team.players:
            p.game_energy = min(100.0, p.game_energy + off_rec)
            p.plays_since_last_touch += 1
        for p in def_team.players:
            p.game_energy = min(100.0, p.game_energy + def_rec)

    def recover_energy_halftime(self):
        """At halftime, all players recover 30 energy."""
        for p in self.home_team.players:
            p.game_energy = min(100.0, p.game_energy + 30.0)
        for p in self.away_team.players:
            p.game_energy = min(100.0, p.game_energy + 30.0)

    def _call_defensive_timeout_on_kneel(self, off_side: str) -> bool:
        """Defense calls a timeout after a victory-formation kneel to stop
        the clock and force the offense to keep running plays.

        Only triggers when the defense is trailing and has timeouts left.
        High clock_management coaches call this nearly every time.
        """
        def_side = "away" if off_side == "home" else "home"
        def_timeouts = (self.state.home_timeouts if def_side == "home"
                        else self.state.away_timeouts)
        if def_timeouts <= 0:
            return False

        # Only call if trailing
        if def_side == "home":
            def_score_diff = self.state.home_score - self.state.away_score
        else:
            def_score_diff = self.state.away_score - self.state.home_score
        if def_score_diff >= 0:
            return False  # winning or tied — no reason to call TO on a kneel

        # Coach clock_management gates the probability
        def_mods = (self.home_coaching_mods if def_side == "home"
                    else self.away_coaching_mods)
        clock_mgmt = def_mods.get("clock_management", 0.5)

        # Base probability is very high — any competent coach calls TO here.
        # 0.70 at clock_mgmt=0.0, 0.95 at clock_mgmt=1.0
        call_prob = 0.70 + 0.25 * clock_mgmt

        # timeout_hoarder / timeout_sprinter trait adjustments
        sub_arch = def_mods.get("sub_archetype", "")
        hidden_traits = def_mods.get("hidden_trait_effects", {})
        if "timeout_hoarder" in hidden_traits:
            call_prob *= 0.80  # hoarders are reluctant even in obvious spots
        if "timeout_sprinter" in hidden_traits:
            call_prob = min(0.98, call_prob * 1.10)

        if random.random() < call_prob:
            if def_side == "home":
                self.state.home_timeouts -= 1
                remaining = self.state.home_timeouts
            else:
                self.state.away_timeouts -= 1
                remaining = self.state.away_timeouts

            # Rest the defensive team during the stoppage
            def_team = (self.home_team if def_side == "home"
                        else self.away_team)
            def_team_name = def_team.name
            for p in def_team.players:
                p.game_energy = min(100.0, p.game_energy + V2_ENGINE_CONFIG.get("stoppage_recovery", 15.0))

            self.timeout_log.append({
                "quarter": self.state.quarter,
                "time_remaining": self.state.time_remaining,
                "team": def_side,
                "team_name": def_team_name,
                "category": "defensive_kneel_stop",
                "remaining": remaining,
                "play_number": self.state.play_number,
            })

            return True

        return False

    def call_timeout(self) -> bool:
        """Realistic timeout decision engine.

        Teams use timeouts throughout the game, not just at the end.
        Coaches treat the 3-minute warning as a "free timeout" and
        budget accordingly — a well-coached team typically enters the
        final 3 minutes with 1-2 timeouts remaining per half.

        Categories (checked in priority order):
        1. Injury timeout (official, any Q) — not charged
        2. Momentum stop (defense, any Q) — after opponent's hot streak
        3. Scheme reset (offense, any Q) — after sack/big loss/consecutive bad plays
        4. Strategic clock stop (defense, Q2/Q4) — preserve time for comeback
        5. Offensive clock stop (offense, Q2/Q4) — preserve time when trailing
        6. Icing the kicker (defense, any Q) — before opponent kick attempt
        7. Fresh legs (either, Q1-Q3) — key players exhausted mid-drive
        8. Personnel regrouping (offense, any Q) — stalled drive, scheme change

        Returns True if any timeout was called.
        """
        off_side = self.state.possession
        def_side = "away" if off_side == "home" else "home"

        off_timeouts = (self.state.home_timeouts if off_side == "home"
                        else self.state.away_timeouts)
        def_timeouts = (self.state.home_timeouts if def_side == "home"
                        else self.state.away_timeouts)

        off_mods = (self.home_coaching_mods if off_side == "home"
                    else self.away_coaching_mods)
        def_mods = (self.home_coaching_mods if def_side == "home"
                    else self.away_coaching_mods)

        quarter = self.state.quarter
        time_left = self.state.time_remaining
        score_diff = self._get_score_diff()  # positive = offense leading

        off_clock_mgmt = off_mods.get("clock_management", 0.5)
        def_clock_mgmt = def_mods.get("clock_management", 0.5)

        off_traits = off_mods.get("hidden_trait_effects", {})
        def_traits = def_mods.get("hidden_trait_effects", {})

        caller = None
        caller_category = ""

        # How many timeouts should a team ideally save for the final stretch?
        # Good coaches save 1-2 for Q4, bad coaches burn them all early.
        # The 3-minute warning acts as a "free timeout" so teams can afford
        # to use more TOs during the game than in traditional football.
        _ideal_reserve = 1 if off_clock_mgmt > 0.5 else 0

        # ── Category 1: Injury timeout (official-called, no team charged) ──
        if random.random() < 0.003:
            off_team = self.get_offensive_team()
            def_team_obj = (self.home_team if def_side == "home"
                            else self.away_team)
            for p in off_team.players:
                p.game_energy = min(100.0, p.game_energy + V2_ENGINE_CONFIG.get("stoppage_recovery", 10.0))
            for p in def_team_obj.players:
                p.game_energy = min(100.0, p.game_energy + V2_ENGINE_CONFIG.get("stoppage_recovery", 10.0))
            self.timeout_log.append({
                "quarter": quarter,
                "time_remaining": time_left,
                "team": "official",
                "team_name": "Official",
                "category": "injury",
                "remaining": None,
                "play_number": self.state.play_number,
            })
            return True

        # ── Category 2: Momentum stop (defense) ──
        # After the opponent scores 2+ consecutive TDs or has a big play,
        # the defensive coach calls timeout to settle the team down.
        # This happens in ANY quarter, not just late game.
        if caller is None and def_timeouts > _ideal_reserve:
            opp_streak = self._consecutive_opponent_scores.get(def_side, 0)
            # After 2+ consecutive opponent scoring drives
            if opp_streak >= 2:
                # Base 10% chance, ramps with streak length
                call_prob = 0.08 + 0.06 * min(3, opp_streak - 1)
                call_prob *= (0.70 + 0.30 * def_clock_mgmt)
                if "timeout_hoarder" in def_traits:
                    call_prob *= 0.50
                if "timeout_sprinter" in def_traits:
                    call_prob *= 1.40
                # Don't burn momentum TOs in Q4 with <3 min — save for clock
                if quarter == 4 and time_left < 180:
                    call_prob *= 0.20
                if random.random() < min(0.45, call_prob):
                    caller = def_side
                    caller_category = "momentum_stop"

        # ── Category 3: Scheme reset (offense) ──
        # After a sack, big loss, or 2+ consecutive negative plays,
        # the offensive coach calls timeout to regroup and change the play.
        if caller is None and off_timeouts > _ideal_reserve:
            consecutive_bad = getattr(self, '_drive_consecutive_negative', 0)
            last_yards = getattr(self, '_last_play_yards', 0)

            should_reset = False
            call_prob = 0.0

            # After a sack or big loss (>= 5 yards lost)
            if last_yards <= -5:
                call_prob = 0.18 + 0.07 * (1.0 - off_clock_mgmt)
                should_reset = True
            # After 2+ consecutive negative/zero-yard plays
            elif consecutive_bad >= 2:
                call_prob = 0.12 + 0.08 * min(3, consecutive_bad - 1)
                call_prob *= (0.60 + 0.40 * (1.0 - off_clock_mgmt))
                should_reset = True

            if should_reset:
                if "timeout_hoarder" in off_traits:
                    call_prob *= 0.40
                if "timeout_sprinter" in off_traits:
                    call_prob *= 1.50
                # Save TOs in Q4 crunch time if leading
                if quarter == 4 and time_left < 180 and score_diff > 0:
                    call_prob *= 0.15
                if random.random() < min(0.35, call_prob):
                    caller = off_side
                    caller_category = "scheme_reset"

        # ── Category 4: Strategic clock stop (defense) ──
        # Trailing defense stops the clock to preserve time for a comeback.
        if caller is None and def_timeouts > 0:
            def_score_diff = -score_diff  # negative = defense trailing
            can_stop = False
            call_prob = 0.0

            if quarter == 4 and def_score_diff < 0 and def_score_diff >= -14:
                if time_left < 300:
                    urgency = min(1.0, (300 - time_left) / 300.0)
                    deficit_factor = min(1.0, abs(def_score_diff) / 14.0)
                    call_prob = 0.25 + 0.50 * urgency + 0.15 * deficit_factor
                    call_prob *= (0.60 + 0.40 * def_clock_mgmt)
                    can_stop = True

            elif quarter == 2 and def_score_diff < 0 and time_left < 90:
                call_prob = 0.20 * (0.50 + 0.50 * def_clock_mgmt)
                can_stop = True

            if can_stop:
                if "timeout_hoarder" in def_traits:
                    call_prob *= 0.70
                if "timeout_sprinter" in def_traits:
                    call_prob = min(0.90, call_prob * 1.25)
                call_prob = min(0.85, call_prob)
                if random.random() < call_prob:
                    caller = def_side
                    caller_category = "strategic_clock_stop"

        # ── Category 5: Offensive clock stop (trailing offense) ──
        if caller is None and off_timeouts > 0 and score_diff < 0:
            if quarter in (2, 4) and time_left < 180:
                call_prob = 0.25 * (0.50 + 0.50 * off_clock_mgmt)
                if quarter == 4:
                    call_prob *= 1.5
                if "timeout_hoarder" in off_traits:
                    call_prob *= 0.70
                if "timeout_sprinter" in off_traits:
                    call_prob = min(0.85, call_prob * 1.25)
                if random.random() < min(0.75, call_prob):
                    caller = off_side
                    caller_category = "offensive_clock_stop"

        # ── Category 6: Icing the kicker (defense) ──
        # Right before a snap kick or place kick attempt on 6th down.
        if (caller is None and def_timeouts > 0
                and self.state.down >= 5 and self.state.kick_mode):
            # 20-35% chance depending on coach clock management
            call_prob = 0.20 + 0.15 * def_clock_mgmt
            if "timeout_hoarder" in def_traits:
                call_prob *= 0.50
            # More likely in close games
            if abs(score_diff) <= 5:
                call_prob *= 1.4
            if random.random() < min(0.40, call_prob):
                caller = def_side
                caller_category = "icing_the_kicker"

        # ── Category 7: Fresh legs (either team, Q1-Q3) ──
        # When key starters are exhausted mid-drive.  Teams use this
        # as a natural breather, especially in humid/hot weather.
        if caller is None and quarter <= 3:
            for side, side_tos, mods, traits in [
                (off_side, off_timeouts, off_mods, off_traits),
                (def_side, def_timeouts, def_mods, def_traits),
            ]:
                if side_tos > _ideal_reserve + 1:  # Only if well-stocked on TOs
                    team_obj = (self.home_team if side == "home"
                                else self.away_team)
                    gassed_starters = sum(1 for p in team_obj.players[:8]
                                         if p.game_energy < 40)
                    if gassed_starters >= 3:
                        clock_mgmt = mods.get("clock_management", 0.5)
                        call_prob = 0.10 + 0.05 * (1.0 - clock_mgmt)
                        # Weather boost: hot/humid games drain more
                        if self.weather_info.get("heat_factor", 0.0) >= 0.5:
                            call_prob *= 1.6
                        if "timeout_hoarder" in traits:
                            call_prob *= 0.30
                        if "timeout_sprinter" in traits:
                            call_prob *= 1.50
                        if random.random() < min(0.20, call_prob):
                            caller = side
                            caller_category = "fresh_legs"
                            break

        # ── Category 8: Personnel regrouping (offense) ──
        # Stalled drive — offense needs a scheme change.
        # Available any quarter (not just Q1-Q3), but less likely in Q4 crunch.
        if (caller is None and off_timeouts > _ideal_reserve
                and self.drive_play_count >= 3):
            drive_yds = getattr(self, '_drive_yards', 0)
            recent_stall = (self.drive_play_count >= 4 and drive_yds <= 3)
            if recent_stall:
                call_prob = 0.10 + 0.05 * (1.0 - off_clock_mgmt)
                if quarter == 4 and time_left < 180:
                    call_prob *= 0.30  # save TOs late
                if "timeout_sprinter" in off_traits:
                    call_prob *= 1.50
                if "timeout_hoarder" in off_traits:
                    call_prob *= 0.30
                if random.random() < min(0.20, call_prob):
                    caller = off_side
                    caller_category = "personnel_regrouping"

        # ── Execute the timeout ──
        if caller:
            if caller == "home":
                self.state.home_timeouts -= 1
                remaining = self.state.home_timeouts
            else:
                self.state.away_timeouts -= 1
                remaining = self.state.away_timeouts

            # Rest the calling team
            rest_team = (self.get_offensive_team() if caller == off_side
                         else (self.home_team if def_side == "home"
                               else self.away_team))
            caller_team_name = (self.home_team.name if caller == "home"
                                else self.away_team.name)
            for p in rest_team.players:
                p.game_energy = min(100.0, p.game_energy + V2_ENGINE_CONFIG.get("stoppage_recovery", 15.0))

            self.timeout_log.append({
                "quarter": quarter,
                "time_remaining": time_left,
                "team": caller,
                "team_name": caller_team_name,
                "category": caller_category,
                "remaining": remaining,
                "play_number": self.state.play_number,
            })

            return True

        return False

    def _apply_rhythm_decay(self, player) -> float:
        """Ball hunger penalty: players who haven't touched the ball
        in 15+ plays get a 'cold' debuff to their performance.

        Returns a multiplier (0.85 to 1.0).
        """
        touches_gap = player.plays_since_last_touch
        if touches_gap >= 20:
            return 0.85
        elif touches_gap >= 15:
            return 0.92
        return 1.0

    # ═══════════════════════════════════════════════════════════
    # V2: COMPOSURE SYSTEM
    # Dynamic per-game composure with tilt/surge and hysteresis.
    # ═══════════════════════════════════════════════════════════

    def _get_current_composure(self) -> float:
        """Get composure for the team currently on offense."""
        if self.state.possession == "home":
            return self.state.home_composure
        return self.state.away_composure

    def _get_opponent_composure(self) -> float:
        """Get composure for the team currently on defense."""
        if self.state.possession == "home":
            return self.state.away_composure
        return self.state.home_composure

    def _adjust_composure(self, team: str, event: str):
        """Adjust a team's composure based on a game event.

        Applies the composure delta from COMPOSURE_EVENTS, clamps
        to [COMPOSURE_MIN, COMPOSURE_MAX], and checks tilt/exit.
        """
        if not V2_ENGINE_CONFIG.get("composure_enabled", False):
            return

        delta = COMPOSURE_EVENTS.get(event, 0)
        if delta == 0:
            return

        if team == "home":
            self.state.home_composure = max(COMPOSURE_MIN, min(COMPOSURE_MAX,
                self.state.home_composure + delta))
            # Tilt check with hysteresis
            if not self.state.home_is_tilted and self.state.home_composure < COMPOSURE_TILT_THRESHOLD:
                self.state.home_is_tilted = True
            elif self.state.home_is_tilted and self.state.home_composure >= COMPOSURE_TILT_EXIT:
                self.state.home_is_tilted = False
            # Record timeline
            self.state.home_composure_timeline.append(round(self.state.home_composure, 1))
        else:
            self.state.away_composure = max(COMPOSURE_MIN, min(COMPOSURE_MAX,
                self.state.away_composure + delta))
            if not self.state.away_is_tilted and self.state.away_composure < COMPOSURE_TILT_THRESHOLD:
                self.state.away_is_tilted = True
            elif self.state.away_is_tilted and self.state.away_composure >= COMPOSURE_TILT_EXIT:
                self.state.away_is_tilted = False
            self.state.away_composure_timeline.append(round(self.state.away_composure, 1))

    def _apply_pregame_composure(self):
        """Apply pregame composure modifiers based on game context.

        Rivalry: +15% variance (both teams start with slightly volatile composure)
        Playoff: +25% variance
        Trap game: favorite starts lower, underdog starts higher
        """
        if not V2_ENGINE_CONFIG.get("composure_enabled", False):
            return

        base = COMPOSURE_BASE

        if self.is_rivalry:
            # Rivalry: both teams get composure variance
            variance = base * COMPOSURE_PREGAME["rivalry"]
            self.state.home_composure = base + random.gauss(0, variance * 0.5)
            self.state.away_composure = base + random.gauss(0, variance * 0.5)

        if getattr(self, '_is_playoff', False):
            variance = base * COMPOSURE_PREGAME["playoff"]
            self.state.home_composure += random.gauss(0, variance * 0.5)
            self.state.away_composure += random.gauss(0, variance * 0.5)

        if getattr(self, '_is_trap_game', False):
            # Determine favorite/underdog by prestige
            if self.home_team.prestige > self.away_team.prestige:
                self.state.home_composure += base * COMPOSURE_PREGAME["trap_game_favorite"]
                self.state.away_composure += base * COMPOSURE_PREGAME["trap_game_underdog"]
            else:
                self.state.away_composure += base * COMPOSURE_PREGAME["trap_game_favorite"]
                self.state.home_composure += base * COMPOSURE_PREGAME["trap_game_underdog"]

        # Clamp
        self.state.home_composure = max(COMPOSURE_MIN, min(COMPOSURE_MAX, self.state.home_composure))
        self.state.away_composure = max(COMPOSURE_MIN, min(COMPOSURE_MAX, self.state.away_composure))

    def _check_underdog_surge(self):
        """Underdog Surge: if the underdog is leading in Q4, small composure bump.

        Reduced in playoffs — better teams should close out games.
        """
        if not V2_ENGINE_CONFIG.get("composure_enabled", False):
            return
        if self.state.quarter != 4:
            return

        # Reduce surge in playoffs — talent should win out
        surge_amount = 1 if getattr(self, '_is_playoff', False) else 2

        home_prestige = self.home_team.prestige
        away_prestige = self.away_team.prestige
        score_diff = self.state.home_score - self.state.away_score

        # Home is underdog and leading
        if home_prestige < away_prestige - 10 and score_diff > 0:
            self.state.home_composure = min(COMPOSURE_MAX,
                self.state.home_composure + surge_amount)
        # Away is underdog and leading
        elif away_prestige < home_prestige - 10 and score_diff < 0:
            self.state.away_composure = min(COMPOSURE_MAX,
                self.state.away_composure + surge_amount)

    # ═══════════════════════════════════════════════════════════
    # V2: HERO BALL + DEFENSIVE KEYING
    # ═══════════════════════════════════════════════════════════

    def _check_hero_ball(self, team_side: str) -> Optional[str]:
        """Check if hero ball should activate for the offensive team.

        Hero Ball: when a star player has 3+ consecutive touches with
        positive results, the offense force-feeds them.  Returns the
        star player's name if hero ball is active, None otherwise.
        """
        if not V2_ENGINE_CONFIG.get("hero_ball_enabled", False):
            return None

        if team_side == "home":
            target = self.state.home_hero_ball_target
            touches = self.state.home_consecutive_star_touches
        else:
            target = self.state.away_hero_ball_target
            touches = self.state.away_consecutive_star_touches

        if target and touches >= 3:
            return target
        return None

    def _update_hero_ball(self, team_side: str, player_name: str, success: bool):
        """Update hero ball tracking after a play.

        If a star player had a successful touch, increment their
        consecutive count.  If they failed or it was a non-star,
        reset the hero ball target.
        """
        if not V2_ENGINE_CONFIG.get("hero_ball_enabled", False):
            return

        team = self.home_team if team_side == "home" else self.away_team
        stars = self.state.home_stars if team_side == "home" else self.state.away_stars

        if player_name in stars and success:
            if team_side == "home":
                if self.state.home_hero_ball_target == player_name:
                    self.state.home_consecutive_star_touches += 1
                else:
                    self.state.home_hero_ball_target = player_name
                    self.state.home_consecutive_star_touches = 1
            else:
                if self.state.away_hero_ball_target == player_name:
                    self.state.away_consecutive_star_touches += 1
                else:
                    self.state.away_hero_ball_target = player_name
                    self.state.away_consecutive_star_touches = 1
        else:
            # Reset on failure or non-star touch
            if team_side == "home":
                self.state.home_hero_ball_target = ""
                self.state.home_consecutive_star_touches = 0
            else:
                self.state.away_hero_ball_target = ""
                self.state.away_consecutive_star_touches = 0

    def _apply_defensive_keying(self, carrier, team_side: str) -> float:
        """Defensive Keying: if the defense identifies the hero ball target,
        they key on that player, reducing their effectiveness.

        Returns a yards modifier (< 1.0 = keying is working).
        """
        if not V2_ENGINE_CONFIG.get("hero_ball_enabled", False):
            return 1.0

        # Defense keys on hero ball after 4+ consecutive star touches
        if team_side == "home":
            target = self.state.home_hero_ball_target
            touches = self.state.home_consecutive_star_touches
        else:
            target = self.state.away_hero_ball_target
            touches = self.state.away_consecutive_star_touches

        if carrier.name == target and touches >= 3:
            # Defense is keying: effectiveness drops with each touch.
            # Ramps faster and caps higher so defenses actually punish
            # one-dimensional offences.  (was 0.08 step, 0.30 cap)
            key_penalty = min(0.50, (touches - 2) * 0.12)
            return 1.0 - key_penalty

        return 1.0

    def _hot_streak_modifier(self, player) -> Tuple[float, float]:
        """Hot streak: after 3+ consecutive successful contests,
        a player's variance narrows toward the high end.

        Returns (center_bonus, variance_multiplier).
        3 successes: +0.4 center, 0.80× variance (tighter, upward)
        4 successes: +0.6 center, 0.70× variance
        5+ successes: +0.8 center, 0.60× variance (locked in)
        """
        streak = player.consecutive_successes
        if streak >= 5:
            return (0.8, 0.60)
        elif streak >= 4:
            return (0.6, 0.70)
        elif streak >= 3:
            return (0.4, 0.80)
        return (0.0, 1.0)

    def _update_player_streak(self, player, success: bool):
        """Update a player's consecutive success counter after a contest."""
        if success:
            player.consecutive_successes += 1
        else:
            player.consecutive_successes = 0

    def _garbage_time_check(self) -> bool:
        """In garbage time (lead > 27 or Q4 win prob > 95%),
        coaching AI should sub in depth players."""
        score_diff = abs(self._get_score_diff())
        if score_diff > 27:
            return True
        if self.state.quarter == 4 and score_diff > 18 and self.state.time_remaining < 300:
            return True
        return False

    def calculate_viper_impact(self) -> float:
        positions = ["free", "left", "right", "deep"]
        self.viper_position = random.choice(positions)
        impacts = {
            "free": 0.85,
            "left": 0.95,
            "right": 1.05,
            "deep": 1.10,
        }
        return impacts.get(self.viper_position, 1.0)

    def generate_game_summary(self) -> Dict:
        # Attribute the action to the team at the snap. Some return and
        # interception paths change possession before constructing Play.
        home_plays = [p for p in self.play_log
                      if (getattr(p, "snap_possession", None) or p.possession) == "home"]
        away_plays = [p for p in self.play_log
                      if (getattr(p, "snap_possession", None) or p.possession) == "away"]

        home_stats = self.calculate_team_stats(home_plays)
        away_stats = self.calculate_team_stats(away_plays)
        # Penalties belong to the side that committed them, not to the
        # side whose snap it was.
        for _side, _stats in (("home", home_stats), ("away", away_stats)):
            _flags = [p.penalty for p in self.play_log
                      if p.penalty is not None and p.penalty.on_team == _side]
            _accepted = [f for f in _flags if not f.declined]
            _stats["penalties"] = len(_accepted)
            _stats["penalty_yards"] = sum(f.yards for f in _accepted)
            _stats["penalties_declined"] = len(_flags) - len(_accepted)
            _stats["ejections"] = sum(f.ejection for f in _flags)
            _stats["unsportsmanlike_fouls"] = sum(r["unsportsmanlike"] for r in self._discipline[_side].values())
            _stats["penalties_by_type"] = {name: sum(f.name == name for f in _accepted) for name in sorted({f.name for f in _accepted})}

        def _reconcile_yards(stats, team):
            rush = sum(p.game_rushing_yards for p in team.players)
            kp = sum(p.game_kick_pass_yards for p in team.players if p.game_kick_pass_receptions > 0)
            lat = sum(p.game_lateral_yards for p in team.players)
            stats["rushing_yards"] = rush
            stats["kick_pass_yards"] = kp
            stats["lateral_yards"] = lat
            stats["total_yards"] = rush + kp
            stats["yards_per_play"] = round(stats["total_yards"] / max(1, stats["total_plays"]), 2)
            stats["rushing_carries"] = sum(p.game_rush_carries for p in team.players)
            # The final player counters incorporate catch outcomes, sack
            # accounting and PEN-01 nullifications. Do not infer catches
            # from a broad play-result label that includes non-catches.
            stats["kick_passes_attempted"] = sum(p.game_kick_passes_thrown for p in team.players)
            stats["kick_passes_completed"] = sum(p.game_kick_passes_completed for p in team.players)
            stats["kick_pass_interceptions"] = sum(p.game_kick_pass_interceptions for p in team.players)
            opponent = self.away_team if team is self.home_team else self.home_team
            stats["lateral_interceptions"] = sum(p.game_lateral_interceptions for p in opponent.players)
            # Both kicker and target receive a personal KP TD credit;
            # team touchdowns must count the scoring event only once.
            stats["kick_pass_tds"] = sum(
                1 for play in self.play_log
                if (getattr(play, "snap_possession", None) or play.possession)
                   == ("home" if team is self.home_team else "away")
                and play.play_type == "kick_pass" and play.result == "touchdown"
            )

        _reconcile_yards(home_stats, self.home_team)
        _reconcile_yards(away_stats, self.away_team)
        # Official scores for the same ledger used by scoring profiles.
        home_stats["official_score"] = self.state.home_score
        away_stats["official_score"] = self.state.away_score

        away_turnovers = len([p for p in away_plays if p.fumble and p.result == "fumble"])
        home_turnovers = len([p for p in home_plays if p.fumble and p.result == "fumble"])
        home_stats["fumble_recoveries"] = away_turnovers
        away_stats["fumble_recoveries"] = home_turnovers
        home_stats["fumble_recovery_points"] = away_turnovers * 0.5
        away_stats["fumble_recovery_points"] = home_turnovers * 0.5
        home_stats["bells"] = away_turnovers
        away_stats["bells"] = home_turnovers

        # Delta yards and adjusted yardage (AdjY)
        # Charge only restarts actually used by a drive. A kickoff
        # after the final score can schedule a restart without a snap.
        home_stats["delta_yards"] = sum(d.get("delta_cost", 0) for d in self.drive_log
                                         if d.get("team") == "home")
        away_stats["delta_yards"] = sum(d.get("delta_cost", 0) for d in self.drive_log
                                         if d.get("team") == "away")
        home_stats["delta_restart_unplayed"] = (self.state.home_delta_yards -
                                                home_stats["delta_yards"])
        away_stats["delta_restart_unplayed"] = (self.state.away_delta_yards -
                                                away_stats["delta_yards"])
        # Adjusted yards add the Delta yards actually played, the same figure
        # the box score shows, so the line reads as total plus Delta.
        home_stats["adjusted_yards"] = home_stats["total_yards"] + home_stats["delta_yards"]
        away_stats["adjusted_yards"] = away_stats["total_yards"] + away_stats["delta_yards"]

        # Fake punt stats
        home_fake_punts = [p for p in home_plays if p.play_type == "fake_punt"]
        away_fake_punts = [p for p in away_plays if p.play_type == "fake_punt"]
        home_stats["fake_punts_attempted"] = len(home_fake_punts)
        home_stats["fake_punts_converted"] = len([p for p in home_fake_punts if p.result in ("first_down", "touchdown")])
        away_stats["fake_punts_attempted"] = len(away_fake_punts)
        away_stats["fake_punts_converted"] = len([p for p in away_fake_punts if p.result in ("first_down", "touchdown")])

        # Kill Rate — scoring rate when starting under delta penalty (penalty kill drives)
        home_stats["delta_drives"] = self.state.home_delta_drives
        home_stats["delta_scores"] = self.state.home_delta_scores
        home_stats["kill_rate"] = round(
            self.state.home_delta_scores / max(1, self.state.home_delta_drives) * 100, 1
        ) if self.state.home_delta_drives > 0 else None
        away_stats["delta_drives"] = self.state.away_delta_drives
        away_stats["delta_scores"] = self.state.away_delta_scores
        away_stats["kill_rate"] = round(
            self.state.away_delta_scores / max(1, self.state.away_delta_drives) * 100, 1
        ) if self.state.away_delta_drives > 0 else None

        # ── Delta Yards Efficiency (DYE) ──
        # Post-game analytic: how much did the delta system help/hurt each team?
        # Splits drives into penalty_kill (leading, delta_cost > 0), power_play (trailing, delta_cost < 0), neutral (tied, delta_cost == 0)
        # Compares yards/drive and scoring rate across buckets.
        # Use the same finalized play scoring events as the scoring profile.
        # Drive spans are explicit so restarts and synthetic markers cannot
        # transfer points to the next offensive possession.
        from .box_score_ledger import reconcile_drive_scoring
        reconciliation = reconcile_drive_scoring(
            [self.play_to_dict(p) for p in self.play_log], self.drive_log,
            {"home": self.state.home_score, "away": self.state.away_score},
        )
        drive_points = {}
        drive_methods = {}
        if reconciliation is not None:
            per_drive, scoring = reconciliation
            for drive, methods in zip(self.drive_log, per_drive):
                points = sum(methods.values())
                drive["offensive_points"] = points
                drive_points[id(drive)] = points
                drive_methods[id(drive)] = methods
            home_stats["scoring_reconciliation"] = scoring["home"]
            away_stats["scoring_reconciliation"] = scoring["away"]
        else:
            # No auditable play/drive ledger: do not manufacture a total.
            for drive in self.drive_log:
                drive_points[id(drive)] = 0.0
                drive_methods[id(drive)] = {}
        from .epa import calculate_ep
        for side, stats in [("home", home_stats), ("away", away_stats)]:
            side_drives = [d for d in self.drive_log if d.get("team") == side]
            pk_drives = [d for d in side_drives if d.get("delta_cost", 0) > 0]
            pp_drives = [d for d in side_drives if d.get("delta_cost", 0) < 0]
            neutral = [d for d in side_drives if d.get("delta_cost", 0) == 0]

            def _bucket_stats(drives):
                count = len(drives)
                if not count:
                    return {
                        "count": 0, "yards_per_drive": 0.0, "score_rate": 0.0,
                        "total_yards": 0, "scores": 0, "avg_delta": 0.0,
                        "points": 0.0, "points_per_drive": 0.0,
                        "touchdowns": 0, "touchdown_rate": 0.0,
                        "kicks": 0, "kick_rate": 0.0,
                        "drop_kicks": 0, "place_kicks": 0,
                        "points_vs_start_ep": 0.0, "starting_ep_per_drive": 0.0,
                    }
                total_yards = sum(d.get("yards", 0) for d in drives)
                # TD/kick incidence comes from the same offensive events
                # as point totals. A pindown alone is not a TD or made kick.
                def _td(d):
                    return any(drive_methods[id(d)].get(m, 0) > 0
                               for m in ("rush_td", "lateral_td", "kp_td"))

                def _kick(d):
                    return any(drive_methods[id(d)].get(m, 0) > 0
                               for m in ("dk", "pk"))

                touchdowns = sum(_td(d) for d in drives)
                kicks = sum(_kick(d) for d in drives)
                scores = sum(_td(d) or _kick(d) for d in drives)
                points = sum(drive_points[id(d)] for d in drives)
                ep_baseline = sum(calculate_ep(int(d.get("start_yard_line") or 20), 1)
                                  for d in drives)
                return {
                    "count": count,
                    "yards_per_drive": round(total_yards / count, 1),
                    "score_rate": round(100 * scores / count, 1),
                    "total_yards": total_yards,
                    "scores": scores,
                    "avg_delta": round(
                        sum(abs(d.get("delta_cost", 0)) for d in drives) / count, 1),
                    "points": round(points, 1),
                    "points_per_drive": round(points / count, 2),
                    "touchdowns": touchdowns,
                    "touchdown_rate": round(100 * touchdowns / count, 1),
                    "kicks": kicks,
                    "kick_rate": round(100 * kicks / count, 1),
                    "drop_kicks": sum(drive_methods[id(d)].get("dk", 0) > 0 for d in drives),
                    "place_kicks": sum(drive_methods[id(d)].get("pk", 0) > 0 for d in drives),
                    # Compared with the existing fixed starting-position
                    # EP table. It is not an empirical replacement baseline.
                    "points_vs_start_ep": round(points - ep_baseline, 2),
                    "starting_ep_per_drive": round(ep_baseline / count, 2),
                }

            pk_stats = _bucket_stats(pk_drives)
            pp_stats = _bucket_stats(pp_drives)
            neut_stats = _bucket_stats(neutral)

            neut_ypd = neut_stats["yards_per_drive"] if neut_stats["count"] > 0 else pk_stats["yards_per_drive"]
            if neut_ypd > 0 and pk_stats["count"] > 0:
                pk_efficiency = round(pk_stats["yards_per_drive"] / neut_ypd, 2)
            else:
                pk_efficiency = None
            if neut_ypd > 0 and pp_stats["count"] > 0:
                pp_efficiency = round(pp_stats["yards_per_drive"] / neut_ypd, 2)
            else:
                pp_efficiency = None

            # Mess Rate: PP% - Kill Rate (lower = more consistent)
            pp_pct = pp_stats["score_rate"]
            kr_pct = pk_stats["score_rate"]
            if pp_stats["count"] > 0 and pk_stats["count"] > 0:
                mess_rate = round(pp_pct - kr_pct, 1)
            else:
                mess_rate = None

            stats["dye"] = {
                "penalty_kill": pk_stats,
                "power_play": pp_stats,
                "neutral": neut_stats,
                "pk_efficiency": pk_efficiency,
                "pp_efficiency": pp_efficiency,
            }
            stats["mess_rate"] = mess_rate
            # Single definition for all consumers (including DTW).
            # Count eligible penalty-kill drives, not just every restart
            # recorded in mutable GameState after a score.
            stats["delta_drives"] = pk_stats["count"]
            stats["delta_scores"] = pk_stats["scores"]
            stats["kill_rate"] = pk_stats["score_rate"] if pk_stats["count"] else None

        # ── Bonus Possession stats (pesäpallo-inspired) ──
        # Count bonus drives from the drive_log and tally yards/scores.
        for side, stats in [("home", home_stats), ("away", away_stats)]:
            bonus_drives = [d for d in self.drive_log if d.get("team") == side and d.get("bonus_drive")]
            stats["bonus_possessions"] = len(bonus_drives)
            stats["bonus_possession_yards"] = sum(d.get("yards", 0) for d in bonus_drives)
            bonus_scores = sum(1 for d in bonus_drives if d.get("result") in ("touchdown", "successful_kick"))
            stats["bonus_possession_scores"] = bonus_scores

        # ── Timeout usage stats ──
        for side, stats in [("home", home_stats), ("away", away_stats)]:
            team_tos = [t for t in self.timeout_log if t["team"] == side]
            stats["timeouts_used"] = len(team_tos)
            stats["timeouts_remaining"] = (self.state.home_timeouts if side == "home"
                                           else self.state.away_timeouts)
            # Timeouts reset each half and OT period; remaining is for the last one.
            stats["timeouts_remaining_period"] = "OT" if self.state.quarter > 4 else "2H"
            # Breakdown by category
            stats["timeouts_by_category"] = {}
            for t in team_tos:
                cat = t["category"]
                stats["timeouts_by_category"][cat] = stats["timeouts_by_category"].get(cat, 0) + 1
            # Breakdown by half
            stats["timeouts_1h"] = len([t for t in team_tos if t["quarter"] <= 2])
            stats["timeouts_2h"] = len([t for t in team_tos if t["quarter"] >= 3])

        for stats, team_obj in [(home_stats, self.home_team), (away_stats, self.away_team)]:
            keeper_deflections = sum(p.game_kick_deflections for p in team_obj.players)
            keeper_bells = sum(p.game_keeper_bells for p in team_obj.players)
            keeper_tackles = sum(p.game_keeper_tackles for p in team_obj.players)
            keeper_fake_tds = sum(p.game_fake_td_allowed for p in team_obj.players)
            stats["keeper_deflections"] = keeper_deflections
            stats["keeper_bells_generated"] = keeper_bells
            stats["keeper_tackles"] = keeper_tackles
            stats["keeper_fake_tds_allowed"] = keeper_fake_tds

            # ── Special Teams return aggregates ──
            stats["kick_returns"] = sum(p.game_kick_returns for p in team_obj.players)
            stats["kick_return_yards"] = sum(p.game_kick_return_yards for p in team_obj.players)
            stats["kick_return_tds"] = sum(p.game_kick_return_tds for p in team_obj.players)
            stats["punt_returns"] = sum(p.game_punt_returns for p in team_obj.players)
            stats["punt_return_yards"] = sum(p.game_punt_return_yards for p in team_obj.players)
            stats["punt_return_tds"] = sum(p.game_punt_return_tds for p in team_obj.players)
            stats["muffs"] = sum(p.game_muffs for p in team_obj.players)
            stats["st_tackles"] = sum(p.game_st_tackles for p in team_obj.players)

        for stats, plays in [(home_stats, home_plays), (away_stats, away_plays)]:
            plays_by_q = {q: 0 for q in range(1, 5)}
            for p in plays:
                if p.quarter in plays_by_q:
                    plays_by_q[p.quarter] += 1
            stats["plays_per_quarter"] = plays_by_q

        from .epa import calculate_ep, calculate_epa, calculate_game_epa
        from .viperball_metrics import (
            calculate_comprehensive_rating,
            calculate_overall_performance_index,
            calculate_fpv
        )

        play_dicts = []
        for i, p in enumerate(self.play_log):
            pd = self.play_to_dict(p)
            ep_before = calculate_ep(p.field_position, p.down)

            if i + 1 < len(self.play_log):
                next_p = self.play_log[i + 1]
                if next_p.possession == p.possession:
                    ep_after = calculate_ep(next_p.field_position, next_p.down)
                else:
                    ep_after = 0
            else:
                ep_after = 0

            is_chaos = p.result in ("chaos_recovery", "punt_return_td")
            fp_after = self.play_log[i + 1].field_position if i + 1 < len(self.play_log) else p.field_position
            epa_data = {
                "ep_before": ep_before,
                "ep_after": ep_after,
                "result": p.result,
                "play_type": p.play_type,
                "laterals": p.laterals,
                "chaos_event": is_chaos,
                "field_position_after": fp_after,
            }
            epa_val = calculate_epa(epa_data)
            pd["ep_before"] = ep_before
            pd["epa"] = epa_val
            pd["chaos_event"] = is_chaos
            play_dicts.append(pd)

        home_epa = calculate_game_epa(play_dicts, "home")
        away_epa = calculate_game_epa(play_dicts, "away")
        home_stats["epa"] = home_epa
        away_stats["epa"] = away_epa

        # -- Per-player WPA attribution ----------------------------------------
        # Build lookup from (side, player_label) -> Player object.
        # Keyed by side to avoid collisions when teams share player labels.
        _player_lookup: Dict[str, "Player"] = {}
        for _p in self.home_team.players:
            _player_lookup[("home", player_label(_p))] = _p
        for _p in self.away_team.players:
            _player_lookup[("away", player_label(_p))] = _p

        # The EP table runs a little high for this scoring environment, so
        # the average offensive snap carries positive EPA. Charge defenders
        # against that game average: holding a play below it earns credit,
        # and a tackler on an ordinary gain is not penalized for it.
        _epa_vals = [pd.get("epa", 0) or 0 for pd in play_dicts if pd.get("players")]
        _def_baseline = sum(_epa_vals) / len(_epa_vals) if _epa_vals else 0.0
        for pd in play_dicts:
            wpa_val = pd.get("epa", 0)
            involved = pd.get("players", [])
            if not involved:
                continue
            side = pd.get("snap_possession") or pd.get("possession", "home")
            def_side = "away" if side == "home" else "home"
            defenders = pd.get("defenders") or []
            for dl in defenders:
                def_player = _player_lookup.get((def_side, dl))
                if def_player:
                    def_share = ((wpa_val or 0) - _def_baseline) / len(defenders)
                    def_player.game_wpa -= def_share
                    def_player.game_vpa -= def_share  # legacy alias
                    def_player.game_plays_involved += 1
            # Last player in the list is the ball carrier / primary actor
            # Split WPA: primary gets 60%, others split 40% evenly
            primary_label = involved[-1]
            assist_labels = involved[:-1]

            primary_share = wpa_val if len(involved) == 1 else wpa_val * 0.6
            assist_share = (wpa_val * 0.4 / len(assist_labels)) if assist_labels else 0

            primary_player = _player_lookup.get((side, primary_label))
            if primary_player:
                primary_player.game_wpa += primary_share
                primary_player.game_vpa += primary_share  # legacy alias
                primary_player.game_plays_involved += 1

            for al in assist_labels:
                assist_player = _player_lookup.get((side, al))
                if assist_player:
                    assist_player.game_wpa += assist_share
                    assist_player.game_vpa += assist_share  # legacy alias
                    assist_player.game_plays_involved += 1

        # VIPERBALL ANALYTICS (fan-friendly metrics)
        home_metrics = calculate_comprehensive_rating(play_dicts, self.drive_log, "home", home_stats)
        away_metrics = calculate_comprehensive_rating(play_dicts, self.drive_log, "away", away_stats)
        home_team_rating = calculate_overall_performance_index(home_metrics)
        away_team_rating = calculate_overall_performance_index(away_metrics)

        home_stats["viperball_metrics"] = home_metrics
        home_stats["viperball_metrics"]["team_rating"] = home_team_rating
        home_stats["viperball_metrics"]["overall_performance_index"] = home_team_rating  # legacy
        away_stats["viperball_metrics"] = away_metrics
        away_stats["viperball_metrics"]["team_rating"] = away_team_rating
        away_stats["viperball_metrics"]["overall_performance_index"] = away_team_rating  # legacy

        def collect_player_stats(team):
            stats = []
            for p in team.players:
                has_activity = (p.game_touches > 0 or p.game_kick_attempts > 0 or
                               p.game_kick_deflections > 0 or p.game_coverage_snaps > 0 or
                               p.game_punt_returns > 0 or p.game_kick_returns > 0 or
                               p.game_st_tackles > 0 or p.game_tackles > 0 or
                               p.game_sacks > 0 or p.game_hurries > 0 or
                               p.game_kick_pass_ints > 0 or p.game_kick_passes_thrown > 0 or
                               p.game_lateral_interceptions > 0 or
                               p.game_kick_pass_receptions > 0 or
                               p.game_blocks > 0 or p.game_pancakes > 0 or
                               p.game_plays_involved > 0 or p.game_offensive_snaps > 0 or
                               p.game_defensive_snaps > 0)
                discipline = self._discipline[self._side_key(team)].get(p.name, {})
                if has_activity or discipline:
                    role_label = getattr(p, 'game_role', 'DEPTH')
                    recv_role = getattr(p, 'game_role_recv', 'DEPTH')
                    zb_style = getattr(p, 'game_zb_style', '')
                    def_role = getattr(p, 'game_def_role', 'ROTATION')
                    st_role = getattr(p, 'game_st_role', 'ROTATION')
                    if role_label == recv_role:
                        combined_role = role_label
                    else:
                        combined_role = f"{role_label}/{recv_role}"
                    if zb_style:
                        combined_role += f" [{zb_style}]"
                    if def_role == "STARTER":
                        combined_role += " DEF:STARTER"
                    if st_role == "STARTER":
                        combined_role += " ST:STARTER"
                    stat_entry = {
                        "tag": player_tag(p),
                        "name": p.name,
                        "player_id": p.player_id,
                        "penalty_flags": discipline.get("flags", 0),
                        "penalties": discipline.get("accepted", 0),
                        "unsportsmanlike_fouls": discipline.get("unsportsmanlike", 0),
                        "ejected": discipline.get("ejected", False),
                        "role": combined_role,
                        "archetype": get_archetype_info(p.archetype).get("label", p.archetype) if p.archetype != "none" else "—",
                        "rush_rank": p.game_rush_rank,
                        "recv_rank": p.game_recv_rank,
                        "touches": p.game_touches,
                        "rush_carries": p.game_rush_carries,
                        "yards": p.game_yards,
                        "rushing_yards": p.game_rushing_yards,
                        "rushing_tds": p.game_rushing_tds,
                        "lateral_yards": p.game_lateral_yards,
                        "tds": p.game_tds,
                        "all_purpose_yards": p.game_rushing_yards + p.game_kick_return_yards + p.game_punt_return_yards + p.game_kick_pass_yards,
                        "fumbles": p.game_fumbles,
                        "laterals_thrown": p.game_laterals_thrown,
                        "lateral_receptions": p.game_lateral_receptions,
                        "lateral_assists": p.game_lateral_assists,
                        "lateral_tds": p.game_lateral_tds,
                        "kick_att": p.game_kick_attempts,
                        "kick_made": p.game_kick_makes,
                        "pk_att": p.game_pk_attempts,
                        "pk_made": p.game_pk_makes,
                        "dk_att": p.game_dk_attempts,
                        "dk_made": p.game_dk_makes,
                        "kick_deflections": p.game_kick_deflections,
                        "keeper_bells": p.game_keeper_bells,
                        "coverage_snaps": p.game_coverage_snaps,
                        "keeper_tackles": p.game_keeper_tackles,
                        "keeper_return_yards": p.game_keeper_return_yards,
                        "points_allowed_in_coverage": p.game_points_allowed_in_coverage,
                        "completions_allowed_in_coverage": p.game_completions_allowed_in_coverage,
                        "kick_returns": p.game_kick_returns,
                        "kick_return_yards": p.game_kick_return_yards,
                        "kick_return_tds": p.game_kick_return_tds,
                        "punt_returns": p.game_punt_returns,
                        "punt_return_yards": p.game_punt_return_yards,
                        "punt_return_tds": p.game_punt_return_tds,
                        "muffs": p.game_muffs,
                        "st_tackles": p.game_st_tackles,
                        "kick_passes_thrown": p.game_kick_passes_thrown,
                        "kick_passes_completed": p.game_kick_passes_completed,
                        "kick_pass_yards": p.game_kick_pass_yards,
                        "kick_pass_tds": p.game_kick_pass_tds,
                        "kick_pass_receptions": p.game_kick_pass_receptions,
                        "kick_pass_interceptions_thrown": p.game_kick_pass_interceptions,
                        "tackles": p.game_tackles,
                        "tfl": p.game_tfl,
                        "sacks": p.game_sacks,
                        "hurries": p.game_hurries,
                        "blocks": p.game_blocks,
                        "pancakes": p.game_pancakes,
                        "offensive_snaps": p.game_offensive_snaps,
                        "defensive_snaps": p.game_defensive_snaps,
                        "kick_pass_ints": p.game_kick_pass_ints,
                        "lateral_ints": p.game_lateral_interceptions,
                        "def_ints": p.game_kick_pass_ints + p.game_lateral_interceptions,
                        "int_return_tds": p.game_int_return_tds,
                        "wpa": round(p.game_wpa, 2),
                        "plays_involved": p.game_plays_involved,
                        "wpa_per_play": round(p.game_wpa / max(1, p.game_plays_involved), 3),
                        "vpa": round(p.game_vpa, 2),  # legacy alias
                        "vpa_per_play": round(p.game_vpa / max(1, p.game_plays_involved), 3),  # legacy
                        "position": p.position,
                        "def_role": getattr(p, 'game_def_role', 'ROTATION'),
                        "st_role": getattr(p, 'game_st_role', 'ROTATION'),
                    }
                    stats.append(stat_entry)
            return sorted(stats, key=lambda x: x["touches"] + x["kick_att"] + x["tackles"], reverse=True)

        home_player_stats = collect_player_stats(self.home_team)
        away_player_stats = collect_player_stats(self.away_team)

        def _energy(team):
            return [{"name": p.name, "position": p.position,
                     "energy_start": round(p.game_energy_start, 1),
                     "energy_end": round(p.game_energy, 1),
                     "snaps": p.game_field_snaps, "shifts": p.game_shifts,
                     "offensive_snaps": p.game_offensive_snaps,
                     "defensive_snaps": p.game_defensive_snaps}
                    for p in team.players
                    if p.game_field_snaps > 0]

        summary = {
            "game_day": {
                "travel_energy_cost": getattr(self, "travel_cost", 0.0),
                "form": {side: {"game": round(getattr(self, "game_form", {}).get(side, 1.0), 3),
                                "halves": [round(x, 3) for x in getattr(self, "half_form", {}).get(side, [1.0, 1.0])]}
                         for side in ("home", "away")},
                "energy": {"home": _energy(self.home_team), "away": _energy(self.away_team)},
                "rotation_preference": {side: {unit: round(self._rotation_preference(team, unit),3)
                    for unit in ("offense","defense","midfield")}
                    for side,team in (("home",self.home_team),("away",self.away_team))},
                "line_changes": dict(getattr(self, "_mid_line_state", {}).get("changes", {"home": 0, "away": 0})),
                "caught_changing": dict(getattr(self, "_mid_line_state", {}).get("caught", {"home": 0, "away": 0})),
            },
            "final_score": {
                "home": {
                    "team": self.home_team.name,
                    "score": self.state.home_score,
                },
                "away": {
                    "team": self.away_team.name,
                    "score": self.state.away_score,
                },
            },
            "home_style": STYLE_MIGRATION.get(self.home_team.offense_style, self.home_team.offense_style),
            "away_style": STYLE_MIGRATION.get(self.away_team.offense_style, self.away_team.offense_style),
            "home_defense_style": DEFENSE_STYLE_MIGRATION.get(self.home_team.defense_style, self.home_team.defense_style),
            "away_defense_style": DEFENSE_STYLE_MIGRATION.get(self.away_team.defense_style, self.away_team.defense_style),
            "home_st_scheme": self.home_team.st_scheme,
            "away_st_scheme": self.away_team.st_scheme,
            "home_coaching_snapshot": self._coaching_snapshot("home"),
            "away_coaching_snapshot": self._coaching_snapshot("away"),
            "coach_tactics": {
                "home": self._coach_tactics_summary("home"),
                "away": self._coach_tactics_summary("away"),
            },
            "defensive_coach_tactics": {
                "home": self._dc_tactics_summary("home"),
                "away": self._dc_tactics_summary("away"),
            },
            "delta_yards": {
                "home": self.state.home_delta_yards,
                "away": self.state.away_delta_yards,
            },
            "defensive_reads": self._defense_read_counts,
            "defensive_rush": {side: self._rush_summary(side) for side in ("home", "away")},
            "special_teams_tactics": {side: {"profile": self._st_tactics[side], "calls": self._st_calls[side]} for side in ("home", "away")},
            "weather": self.game_weather.label(1),
            "weather_label": self.game_weather.describe(1),
            "weather_description": self._weather_story(),
            "weather_detail": self.game_weather.summary(),
            "game_plans": self.game_plans,
            "opening_scripts": self._script_summary(),
            "field_width": {"unset_plays": getattr(self, "_width_unset", 0)},
            "midgame_calls": self._midgame_summary(),
            "program_objectives": getattr(self,"_program_objectives",{}),
            "program_objective_counts": getattr(self,"_program_objective_counts",{}),
            "seed": self.seed,
            "stats": {
                "home": home_stats,
                "away": away_stats,
            },
            "player_stats": {
                "home": home_player_stats,
                "away": away_player_stats,
            },
            "drive_summary": self.drive_log,
            "play_by_play": play_dicts,
            "analytics_contract_version": 1,
            "analytics_restart_baseline": V2_ENGINE_CONFIG.get("starting_yard_line",20),
            "in_game_injuries": [
                {
                    "player": e.player_name,
                    "position": e.position,
                    "description": e.description,
                    "tier": e.tier,
                    "category": e.category,
                    "season_ending": e.is_season_ending,
                    "substitute": e.substitute_name,
                    "sub_position": e.substitute_position,
                    "out_of_position": e.is_out_of_position,
                }
                for e in self.in_game_injuries
            ],
            "coaching_substitutions": self._substitution_log,
            "ejections": list(self.ejection_log),
            # Rulebook v2.1: listed Seagulls, their snaps by role and their
            # Viper jersey reports; the line minimum for this level.
            "seagulls": self._seagull_summary(),
            "seagull_reports": list(getattr(self, "seagull_log", [])),
            "seagull_policy": ({sk: dict(v) for sk, v in getattr(self, "_seagull_policies", {}).items()}
                               if getattr(self, "officiating_level", "college") == "college" else {}),
            "line_minimum": getattr(self, "line_minimum", 5),
            # Cross code concepts (engine/cross_code.py): branch counts for
            # each offensive call and what each defensive answer did.
            "cross_code": {side: {unit: {k: dict(v) for k, v in rows.items()}
                                  for unit, rows in units.items()}
                           for side, units in getattr(self, "_cross_usage", {}).items()},
            "cross_code_names": self._cross_code_names(),
            # Defensive personnel groups used (engine/defensive_personnel.py).
            "defensive_personnel": {side: {k: dict(v) for k, v in rows.items()}
                                    for side, rows in getattr(self, "_personnel_usage", {}).items()},
            "defensive_schemes": {side: {k: dict(v) for k, v in rows.items()}
                                  for side, rows in getattr(self, "_scheme_usage", {}).items()},
            "player_discipline": {side: list(rows.values()) for side, rows in self._discipline.items()},
            # ── V2: Engine metadata ──
            "v2_engine": {
                "contest_model": V2_ENGINE_CONFIG.get("contest_model", "v1_sigmoid"),
                "halo_enabled": V2_ENGINE_CONFIG.get("halo_enabled", False),
                "composure_enabled": V2_ENGINE_CONFIG.get("composure_enabled", False),
                "home_prestige": self.home_team.prestige,
                "away_prestige": self.away_team.prestige,
                "home_halo": {"offense": round(self.home_team.halo_offense, 1),
                              "defense": round(self.home_team.halo_defense, 1)},
                "away_halo": {"offense": round(self.away_team.halo_offense, 1),
                              "defense": round(self.away_team.halo_defense, 1)},
                "home_stars": self.state.home_stars,
                "away_stars": self.state.away_stars,
                "composure_final": {
                    "home": round(self.state.home_composure, 1),
                    "away": round(self.state.away_composure, 1),
                },
                "composure_timeline": {
                    "home": self.state.home_composure_timeline,
                    "away": self.state.away_composure_timeline,
                },
                "home_tilted_at_end": self.state.home_is_tilted,
                "away_tilted_at_end": self.state.away_is_tilted,
            },
            # ── V2.4: Modifier stack visibility ──
            "modifier_stack": self._build_modifier_stack_summary(),
            # ── V2.4: Play-family adaptation narrative ──
            "adaptation_log": list(self._adaptation_log),
            # ── Timeout log: every timeout event for post-game audit ──
            "timeout_log": list(self.timeout_log),
            # ── Referee crew: name + challenge stats visible ──
            "referee": {
                "name": self.referee_crew.name,
                "level": getattr(self.referee_crew, "level", "college"),
                "blown_calls": self.referee_crew.blown_calls,
                "challenged_calls": self.referee_crew.challenged_calls,
                "overturned_calls": self.referee_crew.overturned_calls,
                "blown_call_log": list(self.referee_crew.blown_call_log),
                # Fouls that happened, flags for them, fouls let go because
                # they did not affect the play, and material fouls missed.
                "infractions": getattr(self.referee_crew, "infractions", 0),
                "flags_thrown": getattr(self.referee_crew, "flags_thrown", 0),
                "no_calls": getattr(self.referee_crew, "no_calls", 0),
                "missed_calls": getattr(self.referee_crew, "missed_calls", 0),
                "phantom_flags": sum(1 for b in self.referee_crew.blown_call_log
                                     if b.get("type") == "phantom_flag"),
                "home_challenges_remaining": self.state.home_challenges,
                "away_challenges_remaining": self.state.away_challenges,
            },
        }

        custom_books = {}
        for side, team in (("home", self.home_team), ("away", self.away_team)):
            for unit, installation in (getattr(team, "installation", None) or {}).items():
                if unit not in ("offense", "defense") or not installation.get("custom_book"):
                    continue
                custom_books.setdefault(side, {})[unit] = {
                    **installation["custom_book"],
                    "ready": [p["package_id"] for p in installation["packages"]],
                }
        if custom_books:
            summary["custom_playbooks"] = custom_books
        return summary

    def _build_modifier_stack_summary(self) -> Dict:
        """V2.4: Build a human-readable summary of the modifier stacking.

        Shows each side's combined defensive suppression picture so the
        summary tells the story of WHY a team was losing, not just that
        they were.

        Example output:
        {
            "home_defense": {
                "dc_gameplan": {"run": 0.82, "kick_pass": 1.03, ...},
                "game_temperature": "cold",
                "weather": "rain",
                "weather_speed_modifier": -0.03,
                "no_fly_zone": False,
                "solved_families": {"run": 0.85},
                "stack_label": "STIFLING RUN DEFENSE (0.74 Multiplier applied)"
            },
            ...
        }
        """
        result = {}
        for side, gp, nfz, solved, bw, tm in [
            ("home_defense", self.home_dc_gameplan, self.home_no_fly_zone,
             self._away_solved_families, self.home_brick_wall, self.home_turnover_machine),
            ("away_defense", self.away_dc_gameplan, self.away_no_fly_zone,
             self._home_solved_families, self.away_brick_wall, self.away_turnover_machine),
        ]:
            temp = gp.get("game_temperature", "neutral")
            # Find the most suppressed play type
            play_types = ("run", "lateral", "kick_pass", "trick")
            suppression_vals = {pt: gp.get(pt, 1.0) for pt in play_types}
            worst_pt = min(suppression_vals, key=suppression_vals.get)
            worst_val = suppression_vals[worst_pt]

            # Determine the combined multiplier for the worst case
            combined = worst_val
            weather_mod = self.weather_info.get("speed_modifier", 0.0)
            if weather_mod < 0:
                # Approximate: weather speed_modifier shifts center additively,
                # but for display we show the equivalent multiplicative effect
                combined *= (1.0 + weather_mod * 2 / 5.5)  # relative to ~5.5 yd base

            # Solved family stacking
            if worst_pt in solved:
                combined *= solved[worst_pt]

            # Build label
            play_type_labels = {
                "run": "RUN DEFENSE",
                "lateral": "LATERAL COVERAGE",
                "kick_pass": "PASS DEFENSE",
                "trick": "TRICK PLAY DEFENSE",
            }
            if combined <= 0.80:
                intensity = "STIFLING"
            elif combined <= 0.90:
                intensity = "STRONG"
            elif combined <= 0.95:
                intensity = "SOLID"
            else:
                intensity = "NEUTRAL"

            label_parts = []
            if temp == "cold":
                label_parts.append("Defensive Guru HC" if worst_val <= 0.85 else "Cold DC")
            if self.weather != "clear":
                label_parts.append(self.weather_info["label"])
            if solved:
                label_parts.append("Adapted")

            stack_label = ""
            if label_parts and intensity != "NEUTRAL":
                stack_label = (
                    f"{' + '.join(label_parts)} = {intensity} "
                    f"{play_type_labels.get(worst_pt, 'DEFENSE')} "
                    f"({combined:.2f} Multiplier applied)"
                )

            result[side] = {
                "dc_gameplan": {pt: gp.get(pt, 1.0) for pt in play_types},
                "game_temperature": temp,
                "weather": self.weather,
                "weather_speed_modifier": weather_mod,
                "no_fly_zone": nfz,
                "brick_wall": bw,
                "turnover_machine": tm,
                "solved_families": dict(solved) if solved else {},
                "stack_label": stack_label,
            }
        return result

    def _coaching_snapshot(self, side: str) -> Dict:
        """Build a compact coaching staff snapshot for the game summary.

        Returns a dict with head coach name, classification, composure label,
        visible attributes, and coordinator info — everything a viewer needs
        to understand the coaching matchup without accessing the full staff.
        """
        staff = self._home_coaching_staff if side == "home" else self._away_coaching_staff
        if not staff:
            return {}

        def _card_summary(card) -> Dict:
            if card is None:
                return {}
            return {
                "name": card.full_name if hasattr(card, "full_name") else str(card),
                "classification": getattr(card, "classification_label", ""),
                "sub_archetype": getattr(card, "sub_archetype_label", ""),
                "composure": getattr(card, "composure_label", ""),
                "leadership": getattr(card, "leadership", 0),
                "rotations": getattr(card, "rotations", 0),
                "development": getattr(card, "development", 0),
                "recruiting": getattr(card, "recruiting", 0),
                "overall": getattr(card, "visible_score", 0),
                "star_rating": getattr(card, "star_rating", 0),
                "hc_affinity": getattr(card, "hc_affinity_label", ""),
            }

        snapshot = {}
        for role_key in ("head_coach", "oc", "dc", "stc"):
            card = staff.get(role_key)
            if card:
                snapshot[role_key] = _card_summary(card)
        return snapshot

    def calculate_team_stats(self, plays: List[Play]) -> Dict:
        scrimmage_plays = [p for p in plays if p.play_type not in ("punt", "drop_kick", "place_kick", "kneel", "penalty")]
        total_yards = sum(p.yards_gained for p in scrimmage_plays)
        total_plays = len(plays)

        laterals = [p for p in plays if p.laterals > 0]
        total_laterals = sum(p.laterals for p in laterals)
        successful_laterals = sum(1 for p in laterals if not p.fumble
                                  and p.result not in ("lateral_intercepted", "int_return_td"))

        drop_kicks = [p for p in plays if p.play_type == "drop_kick" and p.result == "successful_kick"]
        # Accepted live-ball fouls can wipe out a kick, restoring player
        # counters. The official team attempts must exclude that snap too.
        official_kick = lambda p: not (p.penalty and p.penalty.nullified)
        drop_kicks_attempted = [p for p in plays if p.play_type == "drop_kick" and official_kick(p)]
        place_kicks = [p for p in plays if p.play_type == "place_kick" and p.result == "successful_kick"]
        place_kicks_attempted = [p for p in plays if p.play_type == "place_kick" and official_kick(p)]
        touchdowns = [p for p in plays if p.result == "touchdown"]
        punt_return_tds = [p for p in plays if p.result == "punt_return_td"]
        int_return_tds = [p for p in plays if p.result == "int_return_td"]
        missed_dk_return_tds = [p for p in plays if p.result == "missed_dk_return_td"]
        fumbles_lost = [p for p in plays if p.fumble and p.result == "fumble"]
        turnovers_on_downs = [p for p in plays if p.result == "turnover_on_downs"]
        pindowns = [p for p in plays if p.result == "pindown"]
        punts = [p for p in plays if p.play_type == "punt" and official_kick(p)]
        chaos_recoveries = [p for p in plays if p.result == "chaos_recovery"]
        kick_passes = [p for p in plays if p.play_type == "kick_pass"]
        kick_pass_completions = [p for p in kick_passes if p.result in ("gain", "first_down", "touchdown")]
        kick_pass_tds = [p for p in kick_passes if p.result == "touchdown"]
        kick_pass_ints = [p for p in kick_passes if p.result in ("kick_pass_intercepted", "int_return_td")]
        kick_pass_yards = sum(p.yards_gained for p in kick_pass_completions)
        lateral_ints = [p for p in plays if p.result == "lateral_intercepted"]

        kick_plays = [p for p in plays if p.play_type in ["punt", "drop_kick", "place_kick"]]
        kick_percentage = round(len(kick_plays) / max(1, total_plays) * 100, 1)

        play_family_counts = {}
        for p in plays:
            fam = p.play_family
            play_family_counts[fam] = play_family_counts.get(fam, 0) + 1

        viper_efficiency = (total_yards / max(1, total_plays)) * (1 + successful_laterals / max(1, total_laterals))
        lateral_efficiency = (successful_laterals / max(1, len(laterals))) * 100 if laterals else 0

        fatigue_values = [p.fatigue for p in plays if p.fatigue is not None]
        avg_fatigue = round(sum(fatigue_values) / max(1, len(fatigue_values)), 1) if fatigue_values else 100.0

        down_conversions = {}
        for d in [4, 5, 6]:
            down_plays = [p for p in plays if p.down == d and p.play_type not in ["punt", "drop_kick", "place_kick"]]
            converted = [p for p in down_plays if p.yards_gained >= p.yards_to_go or p.result in ("touchdown", "punt_return_td")]
            down_conversions[d] = {
                "attempts": len(down_plays),
                "converted": len(converted),
                "rate": round(len(converted) / max(1, len(down_plays)) * 100, 1) if down_plays else 0.0,
            }

        penalty_plays = [p for p in plays if p.penalty is not None]
        penalties_accepted = [p for p in penalty_plays if not p.penalty.declined]
        penalties_declined = [p for p in penalty_plays if p.penalty.declined]
        penalty_yards = sum(p.penalty.yards for p in penalties_accepted)

        run_plays = [p for p in plays if p.play_type in ("run", "trick_play", "fake_punt")]
        rushing_carries = len(run_plays)
        rushing_yards = sum(p.yards_gained for p in run_plays)
        rushing_tds = len([p for p in run_plays if p.result == "touchdown"])
        lateral_chain_plays = [p for p in plays if p.play_type == "lateral_chain"]
        lateral_yards = sum(p.yards_gained for p in lateral_chain_plays)

        return {
            "total_yards": total_yards,
            "rushing_carries": rushing_carries,
            "rushing_yards": rushing_yards,
            "rushing_touchdowns": rushing_tds,
            "lateral_yards": lateral_yards,
            "total_plays": total_plays,
            "yards_per_play": round(total_yards / max(1, total_plays), 2),
            "touchdowns": len(touchdowns),
            "punt_return_tds": len(punt_return_tds),
            "int_return_tds": len(int_return_tds),
            "missed_dk_return_tds": len(missed_dk_return_tds),
            "lateral_chains": len(laterals),
            "successful_laterals": successful_laterals,
            "fumbles_lost": len(fumbles_lost),
            "turnovers_on_downs": len(turnovers_on_downs),
            "drop_kicks_made": len(drop_kicks),
            "drop_kicks_attempted": len(drop_kicks_attempted),
            "snap_kick_misses_execution": sum(1 for p in drop_kicks_attempted if "execution" in (getattr(p, "kick_miss", None) or ())),
            "snap_kick_misses_weather": sum(1 for p in drop_kicks_attempted if "weather" in (getattr(p, "kick_miss", None) or ())),
            "snap_kick_misses_pressure": sum(1 for p in drop_kicks_attempted if "pressure" in (getattr(p, "kick_miss", None) or ())),
            "place_kicks_made": len(place_kicks),
            "place_kicks_attempted": len(place_kicks_attempted),
            "kick_passes_attempted": len(kick_passes),
            "kick_passes_completed": len(kick_pass_completions),
            "kick_pass_yards": kick_pass_yards,
            "kick_pass_tds": len(kick_pass_tds),
            "kick_pass_interceptions": len(kick_pass_ints),
            "lateral_interceptions": len(lateral_ints),
            "punts": len(punts),
            "pindowns": len(pindowns),
            "chaos_recoveries": len(chaos_recoveries),
            "kick_percentage": kick_percentage,
            "viper_efficiency": round(viper_efficiency, 2),
            "lateral_efficiency": round(lateral_efficiency, 1),
            "play_family_breakdown": play_family_counts,
            "avg_fatigue": avg_fatigue,
            "safeties_conceded": len([p for p in plays if p.result == "safety"]),
            "down_conversions": down_conversions,
            "penalties": len(penalties_accepted),
            "penalty_yards": penalty_yards,
            "penalties_declined": len(penalties_declined),
        }

    def _analytics_state(self) -> Dict:
        """Observed state before resolution, including pending bonus entitlement."""
        return {
            "possession": self.state.possession, "field_position": self.state.field_position,
            "down": self.state.down, "yards_to_go": self.state.yards_to_go,
            "quarter": self.state.quarter, "clock": self.state.time_remaining,
            "home_score": self.state.home_score, "away_score": self.state.away_score,
            "possession_id": getattr(self,"_analytics_possession_id",0),
            "origin": getattr(self,"_drive_origin",None),
            "bonus_active": bool(getattr(self,"_is_bonus_drive",False)),
            "bonus_recipient": getattr(self,"_bonus_recipient","") or self.state.bonus_possession_team or None,
            "bonus_wait": getattr(self,"_bonus_drives_remaining",-1),
        }

    def play_to_dict(self, play: Play) -> Dict:
        d = {
            "play_number": play.play_number,
            "quarter": play.quarter,
            "time_remaining": play.time,
            "possession": play.possession,
            "field_position": int(round(play.field_position)) if play.field_position is not None else None,
            "down": play.down,
            "yards_to_go": int(round(play.yards_to_go)) if play.yards_to_go is not None else None,
            "play_type": play.play_type,
            "play_family": play.play_family,
            "defensive_call": getattr(play, "defensive_call", None),
            "offensive_call": getattr(play, "offensive_call", None),
            "rush_event": getattr(play, "rush_event", None),
            "special_teams_event": getattr(play, "special_teams_event", None),
            "defense_energy": getattr(play, "defense_energy", None),
            "possession_origin": getattr(play, "possession_origin", None),
            "option_read": getattr(play, "option_read", None),
            "script": getattr(play, "script", None),
            "kick_miss": getattr(play, "kick_miss", None),
            "motion": getattr(play, "motion", None),
            "defense_personnel": getattr(play, "defense_personnel", None),
            "defense_personnel_planned": getattr(play, "defense_personnel_planned", None),
            "possession_snap_index": getattr(play, "possession_snap_index", None),
            "snap_possession": getattr(play, "snap_possession", None),
            "analytics_before": getattr(play,"analytics_before",None),
            "analytics_resolution": getattr(play,"analytics_resolution",None),
            "analytics_terminal_kick": getattr(play,"analytics_terminal_kick",False),
            "snap_lineup": getattr(play, "snap_lineup", None),
            "spot_error": getattr(play, "spot_error", None),
            "spot_error_corrected": getattr(play, "spot_error_corrected", None),
            "width": getattr(play, "width", None),
            "formation": getattr(play, "formation", "") or "",
            "kick_pass_subfamily": getattr(play, "kick_pass_subfamily", "") or "",
            "players": play.players_involved,
            "defenders": getattr(play, "defenders_involved", None) or [],
            "yards": int(round(play.yards_gained)) if play.yards_gained is not None else None,
            "result": play.result,
            "description": play.description,
            "fatigue": play.fatigue,
            "laterals": play.laterals if play.laterals > 0 else None,
            "fumble": play.fumble if play.fumble else None,
            "play_signature": play.play_signature if play.play_signature else None,
            "home_score": play.home_score_after,
            "away_score": play.away_score_after,
        }
        if play.penalty:
            d["penalty"] = {
                "name": play.penalty.name,
                "yards": play.penalty.yards,
                "on_team": play.penalty.on_team,
                "player": play.penalty.player,
                "declined": play.penalty.declined,
                "phase": play.penalty.phase,
                "enforcement": play.penalty.enforcement or None,
                "nullified": play.penalty.nullified or None,
                "player_name": play.penalty.player_name or None,
                "player_id": play.penalty.player_id or None,
                "misconduct_count": play.penalty.misconduct_count,
                "ejection": play.penalty.ejection,
                "ejection_reason": play.penalty.ejection_reason or None,
                "substitute": play.penalty.substitute or None,
            }
        return d


def _derive_prestige_from_roster(players: List[Player]) -> int:
    """Derive prestige from the worst 3 players on the roster.

    The idea: a program's depth defines its prestige.  Blue bloods
    have 65+ rated backups; doormat programs have 45-rated ones.
    We take the average overall of the 3 lowest-rated players and
    map that to a 10-99 prestige scale.

    Bottom-3 avg 45 → prestige ~25
    Bottom-3 avg 55 → prestige ~45
    Bottom-3 avg 65 → prestige ~65
    Bottom-3 avg 75 → prestige ~85
    """
    if not players or len(players) < 3:
        return 50

    # V3.3: mapped to the current rating scale. Team average overall runs
    # about 18 (weakest) / 35 (median) / 59 (strongest) on generated rosters:
    # 18 -> 18, 35 -> 50, 59 -> 96. The old map used the three weakest
    # players on the 60-100 scale and put the median team at 16.
    avg_ovr = sum(p.overall for p in players) / len(players)
    prestige = 50 + (avg_ovr - 35) * 1.9

    # Add some noise so identical rosters don't all land on the same prestige
    prestige += random.gauss(0, 3)

    return max(10, min(99, int(round(prestige))))


def load_team_from_json(filepath: str, fresh: bool = False,
                        program_archetype: Optional[str] = None,
                        conference_floor: int = 0) -> Team:
    """Load a team from its JSON metadata file.

    Args:
        filepath: Path to the team JSON file.
        fresh: If True, always generate a brand-new roster from the team's
               recruiting_pipeline and philosophy (dynamic mode).  If False,
               load the stored static roster when one is present; fall back to
               dynamic generation when there is no roster section.
        program_archetype: Optional program archetype for fresh generation
                          (e.g. "doormat", "blue_blood"). Only used when fresh=True.
        conference_floor: Minimum effective stat_center for this team's conference.
                         Only used when fresh=True.  Prevents jitter from pushing
                         team quality below the conference's minimum threshold.
    """
    with open(filepath, "r") as f:
        data = json.load(f)

    team_name = data["team_info"].get("school") or data["team_info"].get("school_name", "Unknown")
    abbreviation = data["team_info"]["abbreviation"]
    mascot = data["team_info"]["mascot"]
    city = data["team_info"].get("city", "")
    state = data["team_info"].get("state", "")
    style = data.get("style", {}).get("offense_style", "balanced")
    defense_style = data.get("style", {}).get("defense_style", "base_defense")
    st_scheme = data.get("style", {}).get("st_scheme", "aces")
    identity = data.get("identity", {})
    philosophy = identity.get("philosophy", "hybrid")

    # Build geo-aware pipeline from school location; this is blended with the
    # international baseline inside generate_player_name's select_origin().
    try:
        import sys as _sys
        from pathlib import Path as _Path
        _root = str(_Path(__file__).parent.parent)
        if _root not in _sys.path:
            _sys.path.insert(0, _root)
        from scripts.generate_names import build_geo_pipeline as _build_geo
        recruiting_pipeline = _build_geo(state) if state else data.get("recruiting_pipeline", None)
    except Exception:
        recruiting_pipeline = data.get("recruiting_pipeline", None)

    has_roster = "roster" in data and data["roster"].get("players")

    if fresh or not has_roster:
        # Generate a completely fresh roster — each call produces unique players
        team = generate_team_on_the_fly(
            team_name=team_name,
            abbreviation=abbreviation,
            mascot=mascot,
            offense_style=style,
            defense_style=defense_style,
            st_scheme=st_scheme,
            philosophy=philosophy,
            recruiting_pipeline=recruiting_pipeline,
            program_archetype=program_archetype,
            conference_floor=conference_floor,
        )
        team.city = city
        team.state = state
        return team

    _POSITION_MIGRATION = {
        "Zeroback/Back": "Zeroback",
        "Halfback/Back": "Halfback",
        "Wingback/End": "Wingback",
        "Wing/End": "Wingback",
        "Shiftback/Back": "Slotback",
        "Viper/Back": "Viper",
        "Back/Safety": "Keeper",
        "Back/Corner": "Keeper",
        "Safety": "Keeper",
        "Wedge/Line": "Offensive Line",
        "Lineman": "Offensive Line",
    }

    POSITION_ORDER = {
        "Viper": 0, "Zeroback": 1, "Halfback": 2, "Wingback": 3,
        "Slotback": 4, "Keeper": 5, "Offensive Line": 6, "Defensive Line": 7,
    }

    # Load the stored roster (static path — used when loading a saved game)
    players = []
    for p_data in data["roster"]["players"]:
        stats = p_data.get("stats", {})
        hometown = p_data.get("hometown", {})
        raw_pos = p_data["position"]
        position = _POSITION_MIGRATION.get(raw_pos, raw_pos)
        players.append(
            Player(
                number=p_data["number"],
                name=p_data["name"],
                position=position,
                speed=stats.get("speed", 80),
                stamina=stats.get("stamina", 82),
                kicking=stats.get("kicking", 72),
                lateral_skill=stats.get("lateral_skill", 78),
                tackling=stats.get("tackling", 75),
                agility=stats.get("agility", 75),
                power=stats.get("power", 75),
                awareness=stats.get("awareness", 75),
                hands=stats.get("hands", 75),
                kick_power=stats.get("kick_power", 75),
                kick_accuracy=stats.get("kick_accuracy", 75),
                work_rate=stats.get("work_rate", 0),
                archetype=p_data.get("archetype", "none"),
                player_id=p_data.get("player_id", ""),
                nationality=p_data.get("nationality", "American"),
                hometown_city=hometown.get("city", ""),
                hometown_state=hometown.get("state", ""),
                hometown_country=hometown.get("country", "USA"),
                high_school=p_data.get("high_school", ""),
                height=p_data.get("height", "5-10"),
                weight=p_data.get("weight", 170),
                year=p_data.get("year", "Sophomore"),
                potential=p_data.get("potential", 3),
                development=p_data.get("development", "normal"),
            )
        )
        # Hydrate chemistry attrs: prefer persisted values, otherwise generate.
        _p = players[-1]
        chem_data = p_data.get("chemistry")
        if chem_data:
            _p.voice = chem_data.get("voice", _p.voice)
            _p.glue = chem_data.get("glue", _p.glue)
            _p.pull = chem_data.get("pull", _p.pull)
            _p.reach = chem_data.get("reach", _p.reach)
            _p.drama_baseline = chem_data.get("drama_baseline", _p.drama_baseline)
            _p.fit = chem_data.get("fit", _p.fit)
            _p.voice_range = tuple(chem_data.get("voice_range", _p.voice_range))
            _p.glue_range = tuple(chem_data.get("glue_range", _p.glue_range))
            _p.pull_range = tuple(chem_data.get("pull_range", _p.pull_range))
            _p.reach_range = tuple(chem_data.get("reach_range", _p.reach_range))
            _p.drama_baseline_range = tuple(chem_data.get("drama_baseline_range", _p.drama_baseline_range))
            _p.fit_range = tuple(chem_data.get("fit_range", _p.fit_range))
            _p.franchise = bool(chem_data.get("franchise", False))
            _p.big_stage = bool(chem_data.get("big_stage", False))
            _p.baggage = bool(chem_data.get("baggage", False))
        else:
            from engine.chemistry import generate_chemistry_attributes as _gen_chem
            _gen_chem(_p)

    players.sort(key=lambda p: (POSITION_ORDER.get(p.position, 99), p.number))

    # V2: Load prestige from team data, or derive from roster floor.
    # Prestige is keyed off the WORST 3 players — the depth of the roster
    # defines the program's floor.  A blue blood has 65-rated backups;
    # a doormat has 45-rated ones.  This creates natural prestige spread.
    stored_prestige = data.get("prestige", data.get("team_stats", {}).get("prestige", None))
    if stored_prestige is not None:
        prestige = stored_prestige
    else:
        prestige = _derive_prestige_from_roster(players)

    team = Team(
        name=team_name,
        abbreviation=abbreviation,
        mascot=mascot,
        players=players,
        avg_speed=data["team_stats"]["avg_speed"],
        avg_stamina=data["team_stats"]["avg_stamina"],
        kicking_strength=data["team_stats"]["kicking_strength"],
        lateral_proficiency=data["team_stats"]["lateral_proficiency"],
        defensive_strength=data["team_stats"]["defensive_strength"],
        offense_style=style,
        defense_style=defense_style,
        st_scheme=st_scheme,
        city=city,
        state=state,
        prestige=prestige,
    )

    # V2: Derive halo from prestige
    h_off, h_def = derive_halo(prestige)
    team.halo_offense = h_off
    team.halo_defense = h_def

    return team


def generate_team_on_the_fly(
    team_name: str,
    abbreviation: str,
    mascot: str,
    offense_style: str = "balanced",
    defense_style: str = "base_defense",
    st_scheme: str = "aces",
    philosophy: str = "hybrid",
    recruiting_pipeline: Optional[Dict] = None,
    program_archetype: Optional[str] = None,
    conference_floor: int = 0,
) -> Team:
    """
    Generate a fresh Team with unique women players using the name/attribute generators.
    Used when no pre-built roster JSON exists, or to create dynamic teams in season/dynasty mode.
    Players are women only; archetypes are assigned from stats.

    Args:
        program_archetype: Optional program archetype key (e.g. "doormat", "blue_blood").
                          Affects talent distribution, potential ratings, and hidden gems.
                          None defaults to "regional_power" (matches original behavior).
    """
    import sys
    from pathlib import Path as _Path
    _root = str(_Path(__file__).parent.parent)
    if _root not in sys.path:
        sys.path.insert(0, _root)

    from scripts.generate_names import generate_player_name
    from scripts.generate_rosters import generate_player_attributes, assign_archetype, PROGRAM_ARCHETYPES, DEFAULT_ARCHETYPE

    ROSTER_TEMPLATE = [
        ("Viper", True),
        ("Viper", False),
        ("Viper", False),
        ("Zeroback", False),
        ("Zeroback", False),
        ("Zeroback", False),
        ("Halfback", False),
        ("Halfback", False),
        ("Halfback", False),
        ("Halfback", False),
        ("Wingback", False),
        ("Wingback", False),
        ("Wingback", False),
        ("Wingback", False),
        ("Slotback", False),
        ("Slotback", False),
        ("Slotback", False),
        ("Slotback", False),
        ("Keeper", False),
        ("Keeper", False),
        ("Keeper", False),
        ("Offensive Line", False),
        ("Offensive Line", False),
        ("Offensive Line", False),
        ("Offensive Line", False),
        ("Offensive Line", False),
        ("Offensive Line", False),
        ("Offensive Line", False),
        ("Offensive Line", False),
        ("Defensive Line", False),
        ("Defensive Line", False),
        ("Defensive Line", False),
        ("Defensive Line", False),
        ("Defensive Line", False),
        ("Defensive Line", False),
        ("Defensive Line", False),
    ]

    class_distribution = (
        ["freshman"] * 9
        + ["sophomore"] * 9
        + ["junior"] * 9
        + ["senior"] * 9
    )
    random.shuffle(class_distribution)

    players = []
    used_numbers: set = set()

    # No per-team center jitter — the archetype center IS the team's
    # identity, and the wide stat_spread (18) already creates natural
    # variance within each roster.  Jitter was causing teams to randomly
    # exceed their archetype tier, producing 90+ OVR players on teams
    # that should never have them.
    team_center_offset = 0

    for i, (position, is_viper) in enumerate(ROSTER_TEMPLATE):
        number = 1 if is_viper and i == 0 else None
        while number is None or number in used_numbers:
            number = random.randint(2, 99)
        used_numbers.add(number)

        year = class_distribution[i] if i < len(class_distribution) else random.choice(["freshman", "sophomore", "junior", "senior"])

        name_data = generate_player_name(
            school_recruiting_pipeline=recruiting_pipeline,
            year=year,
        )
        attrs = generate_player_attributes(position, philosophy, year, is_viper,
                                           program_archetype=program_archetype,
                                           team_center_offset=team_center_offset)
        archetype = assign_archetype(
            position,
            attrs["speed"], attrs["stamina"],
            attrs["kicking"], attrs["lateral_skill"], attrs["tackling"],
        )
        hometown = name_data.get("hometown", {})

        players.append(Player(
            number=number,
            name=name_data["full_name"],
            position=position,
            speed=attrs["speed"],
            stamina=attrs["stamina"],
            kicking=attrs["kicking"],
            lateral_skill=attrs["lateral_skill"],
            tackling=attrs["tackling"],
            agility=attrs.get("agility", 75),
            power=attrs.get("power", 75),
            awareness=attrs.get("awareness", 75),
            hands=attrs.get("hands", 75),
            kick_power=attrs.get("kick_power", 75),
            kick_accuracy=attrs.get("kick_accuracy", 75),
            work_rate=attrs.get("work_rate", 0),
            archetype=archetype,
            player_id=name_data.get("player_id", ""),
            nationality=name_data.get("nationality", "American"),
            hometown_city=hometown.get("city", ""),
            hometown_state=hometown.get("state", ""),
            hometown_country=hometown.get("country", "USA"),
            high_school=name_data.get("high_school", ""),
            height=attrs.get("height", "5-10"),
            weight=attrs.get("weight", 170),
            year=year.capitalize(),
            potential=attrs.get("potential", 3),
            development=attrs.get("development", "normal"),
        ))
        # Roll chemistry attributes for the freshly created player.
        from engine.chemistry import generate_chemistry_attributes as _gen_chem
        _gen_chem(players[-1])

    # ── Hidden gem boosts ──
    # Every program has a few players whose hidden abilities outstrip their
    # ratings.  Instead of boosting ALL stats (which inflates OVR uniformly),
    # each gem gets 2-4 *targeted* stats boosted heavily.  This means their
    # overall rating stays modest, but they shine in specific areas — a true
    # "hidden gem" whose game-day impact exceeds their number.
    _GEM_STAT_NAMES = [
        "speed", "stamina", "kicking", "lateral_skill", "tackling",
        "agility", "power", "awareness", "hands", "kick_power", "kick_accuracy",
    ]
    arch_key = program_archetype or DEFAULT_ARCHETYPE
    arch_data = PROGRAM_ARCHETYPES.get(arch_key, PROGRAM_ARCHETYPES[DEFAULT_ARCHETYPE])
    gem_min, gem_max = arch_data["hidden_gem_count"]
    boost_min, boost_max = arch_data["hidden_gem_boost"]
    gem_stat_range = arch_data.get("hidden_gem_stats", (2, 3))
    num_gems = random.randint(gem_min, gem_max)
    gem_indices = random.sample(range(len(players)), min(num_gems, len(players)))
    for gi in gem_indices:
        p = players[gi]
        boost = random.randint(boost_min, boost_max)
        # Pick a handful of stats to be this player's hidden strengths
        num_elite = random.randint(gem_stat_range[0], gem_stat_range[1])
        elite_stats = random.sample(_GEM_STAT_NAMES, num_elite)
        for stat_name in elite_stats:
            current = getattr(p, stat_name)
            setattr(p, stat_name, min(85, current + boost))
        # Hidden gems also get better potential
        p.potential = min(5, p.potential + random.randint(1, 2))

    avg_speed = sum(p.speed for p in players) // len(players)
    avg_stamina = sum(p.stamina for p in players) // len(players)
    kicking_strength = sum(p.kicking for p in players) // len(players)
    lateral_proficiency = sum(p.lateral_skill for p in players) // len(players)
    defensive_strength = sum(p.tackling for p in players) // len(players)

    # V2: Derive prestige from roster floor
    prestige = _derive_prestige_from_roster(players)

    team = Team(
        name=team_name,
        abbreviation=abbreviation,
        mascot=mascot,
        players=players,
        avg_speed=avg_speed,
        avg_stamina=avg_stamina,
        kicking_strength=kicking_strength,
        lateral_proficiency=lateral_proficiency,
        defensive_strength=defensive_strength,
        offense_style=offense_style,
        defense_style=defense_style,
        st_scheme=st_scheme,
        prestige=prestige,
    )

    h_off, h_def = derive_halo(prestige)
    team.halo_offense = h_off
    team.halo_defense = h_def

    return team


def get_available_teams() -> List[Dict]:
    import os
    teams_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "teams")
    teams = []
    for f in sorted(os.listdir(teams_dir)):
        if f.endswith(".json"):
            filepath = os.path.join(teams_dir, f)
            with open(filepath) as fh:
                data = json.load(fh)
            style = data.get("style", {}).get("offense_style", "balanced")
            team_info = data["team_info"]
            team_name = team_info.get("school") or team_info.get("school_name", "Unknown")
            teams.append({
                "key": f.replace(".json", ""),
                "name": team_name,
                "abbreviation": team_info["abbreviation"],
                "mascot": team_info["mascot"],
                "default_style": style,
                "file": filepath,
                "conference": team_info.get("conference", "Independent"),
                "state": team_info.get("state", ""),
                "city": team_info.get("city", ""),
            })
    return teams


def get_available_styles() -> Dict:
    return {k: {"label": v["label"], "description": v["description"]} for k, v in OFFENSE_STYLES.items()}
