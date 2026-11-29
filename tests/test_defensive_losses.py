import random
from engine.defensive_losses import (penetration_probability, penetration_loss,
                                     rush_finish_thresholds, sack_spot)


def test_penetration_responds_to_talent_and_commitment():
    even = penetration_probability(75,75)
    assert penetration_probability(65,85) > even > penetration_probability(85,65)
    assert penetration_probability(75,75,-.25,-.15) > even
    assert penetration_probability(75,75,.25,.15) < even
    assert penetration_probability(75,75,family="viper_jet") > even
    assert all(.015 <= penetration_probability(a,b) <= .25
               for a in (10,50,90) for b in (10,50,90))


def test_penetration_can_stop_or_lose_yards():
    rng = random.Random(27)
    outcomes = [penetration_loss(rng,75,75) for _ in range(100)]
    assert set(outcomes) == {-2,-1,0}
    stronger = [penetration_loss(rng,50,95) for _ in range(100)]
    assert min(stronger) < min(outcomes)


def test_pressure_unchanged_but_sack_conversion_higher():
    before, pressure = rush_finish_thresholds(.12,.55)
    after, new_pressure = rush_finish_thresholds(.12,.75)
    assert before < after < pressure == new_pressure
    assert rush_finish_thresholds(0,.75) == (0,0)
    assert rush_finish_thresholds(.3,10)[0] <= .75


def test_safety_and_signed_spot():
    assert sack_spot(20,5)==15
    assert sack_spot(5,5)==0
    assert sack_spot(2,8)==0


def test_late_down_clamp_does_not_reverse_loss():
    from types import SimpleNamespace
    from engine.game_engine import ViperballEngine
    e = object.__new__(ViperballEngine)
    e.state = SimpleNamespace(down=6,field_position=20,possession="home")
    assert e._late_down_defensive_clamp(-4)==-4
    assert e._late_down_defensive_clamp(0)==0
