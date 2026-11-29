"""Run penetration and rush finish calibration, independent of scoring rules.

A front can win before the runner gains momentum. Unlike suppressing a
positive yardage center, this produces a distinct backfield outcome.
Coefficients are candidate values to calibrate against matched games.
"""
import math


def penetration_probability(off_skill, def_skill, tactical_delta=0.,
                            lane_advantage=0., family="power"):
    # Ratings are the actual fatigue-adjusted contest ratings on the same scale.
    # Negative tactical/lane values favor defense.
    edge = (def_skill-off_skill)/max(30.,(def_skill+off_skill)/2)
    family_offset = {"power":-.015,"dive_option":-.01,"draw":.015,
                     "counter":.025,"sweep_option":.035,"speed_option":.035,
                     "viper_jet":.045}.get(family,0.)
    p = .075 + .18*edge - .15*tactical_delta - .12*lane_advantage + family_offset
    return max(.015,min(.25,p))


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
