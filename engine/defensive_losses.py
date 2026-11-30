"""Run penetration and rush finish calibration, independent of scoring rules.

A front can win before the runner gains momentum. Unlike suppressing a
positive yardage center, this produces a distinct backfield outcome.
Coefficients are candidate values to calibrate against matched games.
"""
import math


# How a school's run fit meets each kind of run (added to the penetration
# chance). Fortress and Blitz Pack fill inside gaps, Swarm pursues to the
# edge, Lockdown and Drift play light boxes and give a little back.
INSIDE_RUNS = ("dive_option", "power", "draw", "counter")
EDGE_RUNS = ("sweep_option", "speed_option", "viper_jet")
SCHEME_RUN_FIT = {
    "fortress": {"inside": .030, "edge": -.005},
    "blitz_pack": {"inside": .020, "edge": .015},
    "swarm": {"inside": .000, "edge": .030},
    "predator": {"inside": .010, "edge": .010},
    "chaos": {"inside": .010, "edge": .005},
    "keeper_hunt": {"inside": .000, "edge": .000},
    "rotation": {"inside": .005, "edge": .005},
    "shadow": {"inside": -.005, "edge": .015},
    "lockdown": {"inside": -.015, "edge": -.005},
    "drift": {"inside": -.010, "edge": -.005},
}
# A defense that read the run correctly is in the backfield more often.
READ_PENETRATION = .055


def scheme_run_fit(scheme, family):
    fit = SCHEME_RUN_FIT.get(scheme, {})
    if family in INSIDE_RUNS:
        return fit.get("inside", 0.)
    if family in EDGE_RUNS:
        return fit.get("edge", 0.)
    return 0.


def penetration_probability(off_skill, def_skill, tactical_delta=0.,
                            lane_advantage=0., family="power", read=False, fit=0.,
                            edge_weight=.18, base=.075):
    # Ratings are the actual fatigue-adjusted contest ratings on the same scale:
    # since November 30 2026 the run stop composite of the front and the man
    # at the ball against the run block composite of the line and the runner
    # (engine/front_ratings.py). Negative tactical/lane values favor defense.
    edge = (def_skill-off_skill)/max(30.,(def_skill+off_skill)/2)
    family_offset = {"power":-.015,"dive_option":-.01,"draw":.015,
                     "counter":.025,"sweep_option":.035,"speed_option":.035,
                     "viper_jet":.045}.get(family,0.)
    p = base + edge_weight*edge - .15*tactical_delta - .12*lane_advantage + family_offset
    p = max(.015,min(.25,p))
    # The read and the school's run fit add on top of the matchup.
    return max(.015,min(.30,p + READ_PENETRATION*bool(read) + fit))


def penetration_loss(rng, off_skill, def_skill):
    edge = max(0.,(def_skill-off_skill)/max(30.,off_skill))
    # A stopped play is distinct from a tackle behind the line.
    depth = min(5,2+int(edge*4))
    return -rng.randint(0,depth)


def rush_finish_thresholds(base, scale):
    """Keep pressure incidence fixed while varying its sack conversion."""
    base=max(0.,min(1.,base))
    pressure=min(.75,base*2.5)
    return min(pressure,max(0.,base*scale)),pressure


def sack_spot(fp, loss):
    """A sack crossing the offense's goal line is a safety."""
    return max(0,fp-loss)
