"""Positions and personnel for the thirteen player game."""

CONCIERGE = "Concierge"
WIDE_MONITOR = "Wide Monitor"
ROVER = "Rover"
UPBACK = "Upback"
SPLIT_END = "Split End"
POSITIONS = (CONCIERGE, WIDE_MONITOR, ROVER, UPBACK, SPLIT_END)
OFFENSE = (CONCIERGE, UPBACK, SPLIT_END)
DEFENSE = (WIDE_MONITOR, ROVER)
FLEX = (UPBACK, SPLIT_END)
# Rulebook: the Concierge is a pure snapper and the Wide Monitor is pinned
# deep; neither is ever listed as a Seagull. The Rover and the Split End can be.
NEVER_SEAGULL = (CONCIERGE, WIDE_MONITOR)
TAGS = dict(zip(POSITIONS, ("CC", "WM", "RV", "UB", "SE")))
DEPTH = dict.fromkeys(POSITIONS, 2)
ROSTER_SLOTS = tuple(position for position, depth in DEPTH.items() for _ in range(depth))
PLAYERS_PER_SIDE = 13

# Rulebook 3.0 calls the Keeper the Deep End. Saved rosters, game records
# and the engine keep "Keeper"; a roster written with the new name reads
# as the same position.
POSITION_ALIASES = {"Deep End": "Keeper"}


def canonical_position(position):
    return POSITION_ALIASES.get(position, position)
STANDARD_ROSTER_SIZE = 36 + len(ROSTER_SLOTS)

UPBACK_SHARE = {
    "ground_control": .85, "stampede": .80, "ball_control": .75,
    "slick_n_slide": .60, "balanced": .50, "chain_gang": .45,
    "six_shooter": .40, "mismatch": .35, "east_coast": .30,
    "ghost": .25, "boot_raid": .20, "quick_strike": .15, "shock_and_awe": .10,
}
PERSONNEL_MODES = ("adaptive", "upback-heavy", "split-end-heavy")

# The head coach's live objective (engine/game_management.py) and the
# Upback or Split End call: running out the clock and protecting the ball
# want the extra blocker; a hurry-up or a comeback wants the extra receiver.
OBJECTIVE_UPBACK = {
    "consume_clock": .13, "close_out": .15, "sustain_possession": .08, "protect_ball": .08,
    "territorial_control": .04, "damage_limitation": .04,
    "hurry_up": -.12, "multi_score_comeback": -.12, "pursue_score": -.05, "extend_lead": -.03,
}

# Weights use the real ratings the engine already tracks. Line grades
# contribute directly to assignment fit and to the public position overall.
PROFILES = {
    CONCIERGE: {"power": .25, "awareness": .20, "agility": .10,
                "pass_block": .25, "run_block": .20},
    WIDE_MONITOR: {"speed": .28, "hands": .23, "agility": .17, "awareness": .22,
                   "kick_accuracy": .06, "tackling": .04},
    ROVER: {"tackling": .28, "awareness": .24, "speed": .16, "agility": .20, "run_stop": .12},
    UPBACK: {"power": .22, "hands": .18, "awareness": .14, "agility": .12,
             "run_block": .20, "pass_block": .14},
    SPLIT_END: {"speed": .35, "hands": .33, "agility": .22, "lateral_skill": .10},
}

STAT_OFFSETS = {
    CONCIERGE: {"power": 12, "awareness": 8, "hands": 4, "speed": -8, "kicking": -8},
    WIDE_MONITOR: {"speed": 12, "hands": 10, "agility": 8, "awareness": 9, "kick_accuracy": 3},
    ROVER: {"tackling": 10, "awareness": 8, "speed": 6, "agility": 8},
    UPBACK: {"power": 10, "hands": 7, "awareness": 6, "agility": 4},
    SPLIT_END: {"speed": 13, "agility": 10, "hands": 12, "lateral_skill": 5},
}

# The two skills that distinguish each archetype from its positional peers.
ARCHETYPES = {
    CONCIERGE: {
        "cc_anchor": ("Anchor", ("power", "pass_block")),
        "cc_technician": ("Technician", ("awareness", "agility")),
        "cc_road_grader": ("Road Grader", ("power", "run_block")),
    },
    WIDE_MONITOR: {
        "wm_ball_hawk": ("Ball Hawk", ("hands", "awareness")),
        "wm_lockdown": ("Lockdown", ("speed", "agility")),
        "wm_sweeper": ("Sweeper", ("speed", "tackling")),
        "wm_playmaker": ("Playmaker", ("hands", "kick_accuracy")),
    },
    ROVER: {
        "rv_run_stopper": ("Run Stopper", ("tackling", "run_stop")),
        "rv_pursuit": ("Pursuit Specialist", ("speed", "tackling")),
        "rv_coverage": ("Coverage Rover", ("agility", "awareness")),
        "rv_disruptor": ("Disruptor", ("agility", "pass_rush_technique")),
    },
    UPBACK: {
        "ub_lead_blocker": ("Lead Blocker", ("power", "run_block")),
        "ub_power_back": ("Power Back", ("power", "agility")),
        "ub_receiving_back": ("Receiving Back", ("hands", "lateral_skill")),
        "ub_protector": ("Protector", ("awareness", "pass_block")),
    },
    SPLIT_END: {
        "se_deep_threat": ("Deep Threat", ("speed", "agility")),
        "se_possession": ("Possession Receiver", ("hands", "awareness")),
        "se_route_specialist": ("Route Specialist", ("agility", "awareness")),
        "se_contested_catch": ("Contested Catch Specialist", ("hands", "power")),
    },
}


def archetype_for(position, rating):
    offsets = STAT_OFFSETS[position]
    return max(ARCHETYPES[position], key=lambda key: sum(
        rating(stat) - offsets.get(stat, 0) for stat in ARCHETYPES[position][key][1]))


def upback_share(style, mode, down, yards_to_go, field_position, quality_edge,
                 adaptability, recent_deep, objective):
    if mode != "adaptive":
        return .90 if mode == "upback-heavy" else .10
    base = UPBACK_SHARE.get(style, .50)
    short = down >= 3 and yards_to_go <= 4
    long = down >= 4 and yards_to_go >= 12
    situation = .23 * short - .18 * long + .10 * (field_position >= 94)
    situation += OBJECTIVE_UPBACK.get(objective, 0.0)
    adjustment = (.45 + .55 * adaptability) * (situation + quality_edge / 100 + .16 * recent_deep)
    return min(.95, max(.05, base + adjustment))


def monitor_depth(field_position):
    """Yards beyond the line, clipped at the defending goal line."""
    return max(0, min(15, 100 - field_position))
