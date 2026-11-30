"""Scheme pressure habits, situation, and the in game rush adjustment."""
import random

from engine.defensive_commitments import (SCHEME_RUSH_PROFILE, adjustment_rate, front_target,
                                          opponent_passing, pressure_target, rush_call)
from engine.defensive_losses import penetration_probability, scheme_run_fit

TACTICS = {"authority": .8, "aggression": .5, "adaptability": .5, "stubbornness": .5, "pressure_bias": 0.0}


def mean_rushers(scheme, context, n=3000, tactics=TACTICS):
    rng = random.Random(7)
    return sum(rush_call(rng, scheme, False, None, tactics, context, "split")[0] for _ in range(n)) / n


def test_schools_have_different_rush_habits():
    base = {"down": 1, "yards_to_go": 20, "quarter": 1}
    means = {s: mean_rushers(s, base) for s in SCHEME_RUSH_PROFILE}
    assert means["blitz_pack"] > means["predator"] > means["swarm"] > means["lockdown"] > means["drift"]
    assert 2.0 < sum(means.values()) / len(means) < 2.8


def test_situation_moves_the_call_within_the_school():
    late_short = {"down": 5, "yards_to_go": 3, "quarter": 2}
    long_need = {"down": 3, "yards_to_go": 30, "quarter": 2}
    protect = {"down": 1, "yards_to_go": 20, "quarter": 4, "score_diff": 14}
    chase = {"down": 1, "yards_to_go": 20, "quarter": 4, "score_diff": -14}
    assert mean_rushers("swarm", late_short) > mean_rushers("swarm", long_need)
    assert mean_rushers("swarm", chase) > mean_rushers("swarm", protect)
    # A school never uses a count outside its habit.
    rng = random.Random(3)
    assert all(rush_call(rng, "drift", False, None, TACTICS, chase, "split")[0] <= 5 for _ in range(500))


def test_efficient_passing_moves_the_coordinator_by_temperament():
    hot_short = [(True, 7, False)] * 6 + [(False, 0, False)]
    seen = opponent_passing(hot_short)
    aggressive = dict(TACTICS, aggression=.9, pressure_bias=.1)
    cautious = dict(TACTICS, aggression=.1, pressure_bias=-.1)
    assert pressure_target(seen, aggressive) > 0
    assert pressure_target(opponent_passing([(False, 0, False)] * 6), aggressive) == 0
    deep = opponent_passing([(True, 25, False)] * 5 + [(False, 0, False)])
    assert pressure_target(deep, cautious) < 0
    # Adaptable coordinators adjust faster than stubborn ones.
    assert adjustment_rate(dict(TACTICS, adaptability=.9, stubbornness=.1)) > \
        adjustment_rate(dict(TACTICS, adaptability=.2, stubbornness=.9))
    context = {"down": 1, "yards_to_go": 20, "quarter": 2, "pass_adjust": .5,
               "opp_passing": seen}
    reason = rush_call(random.Random(1), "swarm", False, None, aggressive, context, "split")[1]
    assert reason == "pressure up after 6 of 7 completions"


def test_runs_that_keep_gaining_load_the_box():
    assert front_target([1, 2, 0, 3, 2, 1], TACTICS) == 0
    assert front_target([7, 6, 8, 9, 5, 7], TACTICS) > .5


def test_a_correct_read_and_run_fit_mean_more_stops():
    even = penetration_probability(75, 75, family="power")
    assert penetration_probability(75, 75, family="power", read=True) > even
    assert scheme_run_fit("fortress", "power") > scheme_run_fit("lockdown", "power")
    assert scheme_run_fit("swarm", "sweep_option") > scheme_run_fit("fortress", "sweep_option")
