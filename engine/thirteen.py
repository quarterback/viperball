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

# Bad snaps (owner, December 2, 2026). The Concierge's Technique (hands and
# awareness) sets how often a snap to the kicker or punter goes wrong.
BAD_SNAP_BASE = 0.010      # chance per kicking snap at Technique 50
BAD_SNAP_RANGE = (0.003, 0.03)


def bad_snap_chance(technique):
    """Chance a kicking snap goes wrong, from the Concierge's Technique
    (25 to 95 scale, after fatigue)."""
    lo, hi = BAD_SNAP_RANGE
    return max(lo, min(hi, BAD_SNAP_BASE * (1.0 + (50.0 - technique) / 40.0)))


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

# ── Role ratings (owner's role table, December 2026) ──
# The role table names ratings in plain football terms. Each maps onto
# ratings the engine already tracks (owner approved, December 2, 2026).
# Jumping/Aerial has no counterpart and is folded into hands.
RATING_MAP = {
    "Strength": ("power",),
    "Blocking": ("run_block", "pass_block"),
    "Protection": ("pass_block",),
    "Awareness": ("awareness",),
    "Balance": ("power", "agility"),
    "Technique": ("hands", "awareness"),        # snap handling and composure
    "Snap Accuracy": ("hands",),
    "Stamina": ("stamina",),
    "Hands": ("hands",),
    "Speed": ("speed",),
    "Agility": ("agility",),
    "Kicking": ("kicking", "kick_accuracy"),
    "Jumping": ("hands",),
    "Tackling": ("tackling",),
    "Pursuit": ("speed", "tackling"),
    "Coverage": ("awareness", "agility"),
    "Block Shedding": ("run_stop", "pass_rush_strength"),
    "Carrying": ("hands", "power"),            # ball security is hands in the engine
    "Trucking": ("power",),
    "Acceleration": ("agility",),
    "Receiving": ("hands",),
    "Route Craft": ("awareness",),
    "Lateral Vision": ("lateral_skill",),
    "Contested Catch": ("hands", "power"),
}

# Core ratings are always shown for the role; secondary ratings drive
# archetypes and are highlighted by badge.
CORE = {
    CONCIERGE: ("Strength", "Blocking", "Awareness", "Balance", "Technique"),
    WIDE_MONITOR: ("Hands", "Speed", "Agility", "Awareness"),
    ROVER: ("Tackling", "Awareness", "Pursuit", "Agility", "Coverage"),
    UPBACK: ("Strength", "Blocking", "Balance", "Awareness", "Carrying"),
    SPLIT_END: ("Speed", "Acceleration", "Hands", "Agility", "Receiving"),
}
SECONDARY = {
    CONCIERGE: ("Snap Accuracy", "Stamina"),
    WIDE_MONITOR: ("Kicking", "Jumping", "Pursuit"),
    ROVER: ("Block Shedding", "Strength", "Speed", "Stamina"),
    UPBACK: ("Hands", "Protection", "Trucking"),
    SPLIT_END: ("Contested Catch", "Route Craft", "Lateral Vision"),
}
CORE_SHARE = 0.80   # of a role's overall from its core ratings; the rest from secondary


def _weights(terms, share):
    out = {}
    for term in terms:
        attrs = RATING_MAP[term]
        for attr in attrs:
            out[attr] = out.get(attr, 0.0) + share / len(terms) / len(attrs)
    return out


def _profile(position):
    w = _weights(CORE[position], CORE_SHARE)
    for attr, v in _weights(SECONDARY[position], 1.0 - CORE_SHARE).items():
        w[attr] = w.get(attr, 0.0) + v
    return {attr: round(v, 4) for attr, v in sorted(w.items())}


def role_attributes(position, terms):
    """The engine ratings behind a list of role table terms, in order."""
    seen = []
    for term in terms:
        for attr in RATING_MAP[term]:
            if attr not in seen:
                seen.append(attr)
    return tuple(seen)


# The weights every rating of the role uses: overall, position fit,
# scouting, recruiting and development read this one table.
PROFILES = {position: _profile(position) for position in CORE}
CORE_ATTRIBUTES = {position: role_attributes(position, terms) for position, terms in CORE.items()}
SECONDARY_ATTRIBUTES = {position: role_attributes(position, terms) for position, terms in SECONDARY.items()}

STAT_OFFSETS = {
    CONCIERGE: {"power": 12, "awareness": 8, "hands": 4, "speed": -8, "kicking": -8},
    WIDE_MONITOR: {"speed": 12, "hands": 10, "agility": 8, "awareness": 9, "kick_accuracy": 3},
    ROVER: {"tackling": 10, "awareness": 8, "speed": 6, "agility": 8},
    UPBACK: {"power": 10, "hands": 7, "awareness": 6, "agility": 4},
    SPLIT_END: {"speed": 13, "agility": 10, "hands": 12, "lateral_skill": 5},
}

# What each archetype peaks in, from the role table, and the engine
# ratings behind it.
ARCHETYPE_TERMS = {
    CONCIERGE: {
        "cc_anchor": ("Anchor", ("Strength", "Balance", "Awareness")),
        "cc_technician": ("Technician", ("Technique", "Awareness")),
        "cc_road_grader": ("Road Grader", ("Strength", "Blocking")),
    },
    WIDE_MONITOR: {
        "wm_ball_hawk": ("Ball Hawk", ("Hands", "Awareness")),
        "wm_lockdown": ("Lockdown", ("Speed", "Agility", "Awareness")),
        "wm_sweeper": ("Sweeper", ("Awareness", "Pursuit", "Speed")),
        "wm_playmaker": ("Playmaker", ("Hands", "Agility", "Kicking")),
    },
    ROVER: {
        "rv_run_stopper": ("Run Stopper", ("Tackling", "Awareness", "Block Shedding")),
        "rv_pursuit": ("Pursuit Specialist", ("Pursuit", "Speed", "Agility")),
        "rv_coverage": ("Coverage Rover", ("Coverage", "Agility", "Awareness")),
        "rv_disruptor": ("Disruptor", ("Agility", "Pursuit", "Tackling")),
    },
    UPBACK: {
        "ub_lead_blocker": ("Lead Blocker", ("Blocking", "Awareness", "Balance")),
        "ub_power_back": ("Power Back", ("Carrying", "Strength", "Balance")),
        "ub_receiving_back": ("Receiving Back", ("Hands", "Awareness", "Carrying")),
        "ub_protector": ("Protector", ("Blocking", "Strength", "Protection")),
    },
    SPLIT_END: {
        "se_deep_threat": ("Deep Threat", ("Speed", "Acceleration", "Hands")),
        "se_possession": ("Possession Receiver", ("Hands", "Awareness", "Agility")),
        "se_route_specialist": ("Route Specialist", ("Agility", "Acceleration", "Awareness")),
        "se_contested_catch": ("Contested Catch Specialist", ("Hands", "Balance", "Receiving")),
    },
}
# Same shape as before: key -> (label, engine ratings the archetype peaks in).
ARCHETYPES = {
    position: {key: (label, role_attributes(position, terms))
               for key, (label, terms) in table.items()}
    for position, table in ARCHETYPE_TERMS.items()
}


def archetype_for(position, rating):
    """The archetype whose peak ratings stand out most. Archetypes peak in
    two or three ratings, so they compare on the average, not the sum."""
    offsets = STAT_OFFSETS[position]

    def lead(key):
        stats = ARCHETYPES[position][key][1]
        return sum(rating(stat) - offsets.get(stat, 0) for stat in stats) / len(stats)
    return max(ARCHETYPES[position], key=lead)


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
