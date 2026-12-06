"""Bounded tactical commitments for defensive packages and pressure.

All decisions use pre-snap state and prior completed plays only.
Primary and secondary eligibility share the same contract in game and benchmark.
"""
import math


def eligibility(package_id, tags, context, primary_tags):
    from .delta_playbook import DEFENSE, weight
    if package_id in DEFENSE:
        return min(1.0, weight(package_id, context))
    from . import twist_hitop as TW
    hitop = TW.eligibility(package_id, tags, context)
    if hitop is not None:
        return hitop
    from . import defensive_personnel as DP
    scheme = DP.scheme_eligibility(package_id, tags, context)
    if scheme is not None:
        return scheme
    from . import cross_code as XC
    if package_id in XC.DEFENSE:
        if package_id == XC.D_TRANSITION_NET:
            return 0.0  # a standing assignment on live turnovers, not a snap call
        if XC.eligibility(package_id, tags, context):
            return 1.0
        return .45 if XC.secondary(package_id, tags, context) else 0.0
    tags = set(tags)
    fp = context.get("field_position", 0)
    down = context.get("down", 1)
    ytg = context.get("yards_to_go", 20)
    snap = context.get("drive_play_index", 0)
    deep = context.get("recent_deep_rate", 0.0)
    pass_rate = context.get("recent_kick_rate", 0.0)
    explosive = context.get("recent_explosive_rate", 0.0)
    perimeter = context.get("recent_perimeter_rate", 0.0)
    lateral = context.get("recent_lateral_rate", 0.0)
    offense_energy = context.get("offense_energy")
    primary = bool(tags.intersection(primary_tags))
    if package_id == "afl_kick_in_press":
        primary = {"backed_up", "first_play_of_drive"} <= tags
    if package_id == "lax_ride":
        primary = {"after_takeaway", "first_play_of_drive"} <= tags
    if package_id == "swarm_containment":
        primary = "early_down" in tags and perimeter >= .20
    if package_id == "shadow_robber":
        primary = "late_downs" in tags and pass_rate >= .25
    if package_id == "chaos_lateral_trap":
        primary = "early_down" in tags and lateral >= .15
    if package_id == "cape_cod_trap":
        primary = "early_down" in tags and lateral + perimeter >= .25
    if package_id == "predator_exhaustion_press":
        primary = "early_down" in tags and offense_energy is not None and offense_energy < 75
    if primary:
        return 1.0
    secondary = {
        "fortress_goal_line_stand": fp >= 75,
        "fortress_short_yardage_wall": down >= 4 and ytg <= 8,
        "lockdown_kick_range_shell": fp >= 45 and down >= 3,
        "lockdown_long_yardage_bracket": deep >= .25 or (down >= 4 and ytg >= 9),
        "drift_prevent": explosive >= .20 or (deep >= .25 and context.get("score_diff", 0) > 0),
        "blitz_short_yardage_pressure": down >= 4 and ytg <= 8,
        "rugby_rush_line": down <= 3 and ytg >= 12,
        "afl_kick_in_press": fp <= 20 and snap <= 3,
        "lax_ride": "after_takeaway" in tags and 1 <= snap <= 3,
        "swarm_containment": "early_down" in tags or perimeter >= .25,
        "shadow_robber": down >= 4 or pass_rate >= .45,
        "chaos_lateral_trap": "early_down" in tags or lateral >= .20,
        "cape_cod_trap": lateral + perimeter >= .20,
        "predator_exhaustion_press": offense_energy is not None and offense_energy < 82 and 1 <= snap <= 3,
    }.get(package_id, False)
    return .45 if secondary else 0.0

PRESS_PACKAGES = {"blitz_short_yardage_pressure", "rugby_rush_line", "afl_kick_in_press", "lax_ride", "predator_exhaustion_press"}
COVER_PACKAGES = {"lockdown_kick_range_shell", "lockdown_long_yardage_bracket", "drift_prevent", "shadow_robber", "swarm_containment", "chaos_lateral_trap", "cape_cod_trap"}
WALL_PACKAGES = {"fortress_goal_line_stand", "fortress_short_yardage_wall", "pk_compact_box", "pk_goal_line_wall", "pk_range_denial"}
PRESS_PACKAGES.update(("pk_kicker_diamond", "pk_late_down_surge"))
COVER_PACKAGES.update(("pk_side_lock", "pk_rotating_shell", "pk_takeaway_trap"))
PRESS_PACKAGES.update(("dx_channel_press", "dx_cross_rush"))
COVER_PACKAGES.update(("dx_exchange", "dx_stagger", "dx_edge_anchor"))
COVER_PACKAGES.update(("ds_pack_line", "ds_blanket"))
# The Hi-Top Fade stands up and sends fewer rushers (engine/twist_hitop.py).
COVER_PACKAGES.update(("ht_hitop_fade", "ht_hitop_lid"))
PRESS_PACKAGES.update(("ppd_collapse_interior", "ppd_contest_exits", "ppd_strip_exchange", "pkd_kicker_shadow"))
COVER_PACKAGES.update(("ppd_sideline_force", "ppd_show_and_drop", "ppd_concede_and_tackle"))
WALL_PACKAGES.update(("ppd_deny_twenty", "pkd_interior_funnel", "pkd_deny_nine"))

def execution_strength(familiarity, energy, authority):
    # Scheme and individual execution already matter in the contest. A tired
    # group cannot fully execute the practiced package; no extra talent boost.
    readiness = max(.50, min(1.0, (energy if energy is not None else 85)/85))
    return min(1.0, max(0.0, familiarity * readiness * (.75 + .25*authority)))

# Each school's own rush count habit on a kick pass (weights for 1 to 6
# intended rushers). Read from the scheme descriptions: Lockdown and Drift
# drop players into coverage, Shadow and Rotation keep a spy or stay fresh,
# Swarm and Fortress rush with the front and pursue, Keeper Hunt rushes the
# kicker, Predator gambles, Chaos disguises across the whole range and Blitz
# Pack brings numbers. League average stays near two and a half.
SCHEME_RUSH_PROFILE = {
    "lockdown":    {1: .28, 2: .52, 3: .15, 4: .04, 5: .01, 6: 0},
    "drift":       {1: .34, 2: .48, 3: .13, 4: .04, 5: .01, 6: 0},
    "shadow":      {1: .20, 2: .53, 3: .20, 4: .06, 5: .01, 6: 0},
    "rotation":    {1: .16, 2: .56, 3: .21, 4: .06, 5: .01, 6: 0},
    "swarm":       {1: .10, 2: .54, 3: .26, 4: .08, 5: .02, 6: 0},
    "fortress":    {1: .07, 2: .50, 3: .29, 4: .10, 5: .035, 6: .005},
    "keeper_hunt": {1: .06, 2: .47, 3: .30, 4: .12, 5: .04, 6: .01},
    "predator":    {1: .08, 2: .40, 3: .28, 4: .16, 5: .07, 6: .01},
    "chaos":       {1: .16, 2: .34, 3: .22, 4: .15, 5: .10, 6: .03},
    "blitz_pack":  {1: .03, 2: .26, 3: .32, 4: .24, 5: .12, 6: .03},
}
DEFAULT_RUSH_PROFILE = {1: .10, 2: .48, 3: .27, 4: .11, 5: .03, 6: .01}


def opponent_passing(log, window=8):
    """What a coordinator has seen from the offense's last kick passes."""
    recent = log[-window:]
    n = len(recent)
    comp = sum(1 for e in recent if e[0])
    sacks = sum(1 for e in recent if e[2])
    yards = sum(e[1] for e in recent if e[0])
    thrown = max(1, n - sacks)
    return {"attempts": n, "completions": comp, "sacks": sacks,
            "comp_rate": comp / thrown,
            "yards_per_completion": yards / comp if comp else 0.0,
            "yards_per_attempt": sum(e[1] for e in recent) / n if n else 0.0}


def pressure_target(seen, tactics):
    """Where the coordinator wants the rush after recent kick passes.

    Positive means more rushers, negative means more coverage. Efficient
    short completions push toward pressure, since covering longer only
    concedes the short ball; completions that go deep push toward coverage.
    Aggressive coordinators lean toward pressure, conservative ones toward
    coverage. A failing offense brings the call back to the school's habit.
    """
    if seen["attempts"] < 3:
        return 0.0
    # Hot: about 60 percent or better and climbing. Cold: 40 or worse.
    hot = max(-1.0, min(1.0, (seen["comp_rate"] - .55) / .25))
    ypa = seen["yards_per_attempt"]
    hot = max(-1.0, min(1.0, hot + max(0.0, ypa - 7.0) / 10.0))
    if hot <= 0:
        return 0.0
    temperament = max(-1.0, min(1.0, 2.2*(tactics.get("aggression", .5) - .5)
                                + 2.5*tactics.get("pressure_bias", 0.0)))
    per_catch = seen["yards_per_completion"]
    shape = .45 if per_catch <= 9 else -.45 if per_catch >= 16 else 0.0
    direction = max(-1.0, min(1.0, temperament + shape))
    if abs(direction) < .15:
        direction = .15 if direction >= 0 else -.15
    return hot * direction


def front_target(run_yards, tactics, window=6, heat_ypc=4.0, success_yards=4,
                 success_par=.5, success_weight=.5):
    """How far toward a loaded box the coordinator wants to go after runs.

    Zero while the runs are being held; up to one when the last few carries
    average well over five yards. A coordinator who favors run support
    moves further. The engine passes the thresholds from V2_ENGINE_CONFIG
    (dc_run_*); the defaults here are the values used before 2026-12-01.
    """
    recent = run_yards[-window:]
    if len(recent) < 3:
        return 0.0
    # Trim the single longest carry so one breakaway does not decide it.
    trimmed = sorted(recent)[:-1] if len(recent) >= 5 else recent
    ypc = sum(trimmed) / len(trimmed)
    success = sum(1 for y in recent if y >= success_yards) / len(recent)
    heat = (max(0.0, (ypc - heat_ypc) / 4.0)
            + max(0.0, (success - success_par) / max(.05, 1 - success_par)) * success_weight)
    support = 1 + .8*tactics.get("run_support_bias", 0.0)
    return max(0.0, min(1.0, heat * support))


def receiver_focus(targets, yards, min_targets=4, min_yards=40, share=.40, lead=1.6):
    """Whether one receiver is carrying the offense's kick pass game.

    targets and yards count this offense's kick passes by receiver this
    game. Returns (receiver, target strength 0 to 1, targets, yards) for a
    receiver with at least min_targets targets and min_yards yards who has
    at least `share` of the receiving yards and `lead` times the next
    receiver's yards; otherwise (None, 0.0, 0, 0).
    """
    if not yards:
        return None, 0.0, 0, 0
    ranked = sorted(yards.items(), key=lambda kv: -kv[1])
    name, top = ranked[0]
    second = ranked[1][1] if len(ranked) > 1 else 0
    total = sum(max(0, y) for y in yards.values())
    if (top < min_yards or targets.get(name, 0) < min_targets or total <= 0
            or top / total < share or top < lead * max(1, second)):
        return None, 0.0, 0, 0
    strength = min(1.0, .4 + (top / total - share) / .25)
    return name, strength, targets.get(name, 0), top


def adjustment_rate(tactics):
    """How fast the call moves toward the target after each kick pass."""
    adapt = tactics.get("adaptability", .5)
    stubborn = tactics.get("stubbornness", .5)
    return max(.04, min(.45, (.10 + .35*adapt) * (1 - .65*stubborn)))


def rush_call(rng, scheme, blitz, package, tactics, context, formation):
    """Return (intended rushers 1 to 6, reason, lean) before family selection.

    The school's habit sets the shape; coordinator traits, the situation,
    the package and the in game adjustment tilt it toward more or fewer
    rushers. Counts the school never uses stay unused.
    """
    base = SCHEME_RUSH_PROFILE.get(scheme, DEFAULT_RUSH_PROFILE)
    weights = {n: float(base.get(n, 0.0)) for n in range(1, 7)}
    authority = tactics.get("authority", .65)
    pressure = tactics.get("pressure_bias", 0.0)
    aggression = tactics.get("aggression", .5)
    adapt = tactics.get("adaptability", .5)
    stubborn = tactics.get("stubbornness", .5)
    energy = context.get("defense_energy") or 75
    diff = context.get("score_diff", 0)
    down = context.get("down", 1)
    ytg = context.get("yards_to_go", 20)
    fp = context.get("field_position", 50)
    quarter = context.get("quarter", 1)
    late = quarter >= 3
    chasing = late and diff <= -9
    protect = late and diff >= 9
    readiness = max(.1, min(1.0, (energy-40)/40))
    pid = package.get("package_id") if package else None
    strength = package.get("strength", 0.0) if package else 0.0
    parts = []
    lean = 1.2*pressure + .5*(aggression - .5)
    if blitz:
        lean += .20
    # Situation.
    # Six downs to gain twenty yards: what matters is the yards needed per
    # remaining down. First and 20 needs about 3.3 a down.
    need = ytg / max(1, 7 - min(6, down))
    if down <= 5 and need >= 5.5:
        parts.append((-.35 - .06*min(6.0, need - 5.5), "long yardage"))
    if down >= 4 and ytg <= 5:
        parts.append((.45 + .20*(down >= 6), "late down, short yardage"))
    elif down >= 3 and ytg <= 3:
        parts.append((.20, "short yardage"))
    if fp >= 85:
        parts.append((.15, "short field"))
    if protect:
        parts.append((-.40 - .20*(quarter >= 4), "protecting a lead"))
    if chasing:
        parts.append((.45 + .20*(quarter >= 4), "chasing the game"))
    if formation == "spread":
        parts.append((-.07, "spread formation"))
    # Package commitment.
    if pid in PRESS_PACKAGES:
        parts.append((.55*strength, "pressure package"))
    elif pid in COVER_PACKAGES:
        parts.append((-.60*strength, "coverage package"))
    elif pid in WALL_PACKAGES:
        parts.append((-.10*strength, "run wall package"))
    # In game: big plays given up push toward coverage; the smoothed
    # passing adjustment is applied with the coordinator's own lag.
    exposure = context.get("recent_explosive_rate", 0.0) * adapt * (1-.65*stubborn)
    if exposure > .02:
        parts.append((-1.6*exposure, "big plays allowed"))
    adjust = context.get("pass_adjust", 0.0)
    seen = context.get("opp_passing") or {}
    if abs(adjust) >= .08:
        n, c = seen.get("attempts", 0), seen.get("completions", 0)
        what = f"{c} of {n} completions" if n else "recent completions"
        if seen.get("yards_per_completion", 0) >= 16 and adjust < 0:
            what += f" for {seen['yards_per_completion']:.0f} yards each"
        parts.append((adjust, ("pressure up after " if adjust > 0 else "coverage up after ") + what))
    lean += sum(v for v, _ in parts)
    # A tired front cannot sustain a heavy rush.
    if readiness < .6:
        lean -= .6*(.6 - readiness)
        parts.append((-.6*(.6 - readiness), "tired front"))
    # Authority is how fully the staff executes the call it wants.
    lean *= .6 + .4*authority
    lean = max(-1.6, min(1.6, lean))
    for n in weights:
        weights[n] *= math.exp(.7 * lean * (n - 2.5))
    pick = rng.choices(list(weights), weights=list(weights.values()), k=1)[0]
    named = [p for p in parts if abs(p[0]) >= .08]
    if named:
        top = max(named, key=lambda p: abs(p[0]))[1]
    else:
        top = "school habit"
    return pick, top, lean


def rush_commitment(rng, scheme, blitz, package, tactics, context, formation):
    """Return a legal intended 1 to 6 rusher call before family selection."""
    return rush_call(rng, scheme, blitz, package, tactics, context, formation)[0]


# Who rushes when the count is the same. Schools that disguise or rotate
# bring a different lineman or a second level player more often.
RUSHER_VARIETY = {
    "chaos": .45, "blitz_pack": .35, "predator": .30, "rotation": .40,
    "keeper_hunt": .25, "swarm": .25, "shadow": .20, "fortress": .15,
    "lockdown": .15, "drift": .15,
}


# Extra coverage space is an actual cost in the kick-pass completion contest.
COVERAGE_DELTA = {0: -.06, 1: -.045, 2: 0, 3: .035, 4: .08, 5: .135, 6: .20}
