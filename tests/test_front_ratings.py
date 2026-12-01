"""Line play ratings: derivation, saves, contests and the disruption score."""
import pickle

from engine import front_ratings as FR
from engine.game_engine import Player
from engine.player_card import PlayerCard, player_to_card, card_to_player


def _player(name, position, **kw):
    base = dict(number=50, name=name, position=position, speed=35, stamina=35,
                kicking=20, lateral_skill=25, tackling=40, agility=33, power=42,
                awareness=35, hands=25, kick_power=20, kick_accuracy=20)
    base.update(kw)
    return Player(**base)


def test_derived_ratings_are_stable_and_position_shaped():
    dl = [_player(f"Rusher {i}", "Defensive Line") for i in range(60)]
    ol = [_player(f"Blocker {i}", "Offensive Line") for i in range(60)]
    zb = [_player(f"Kicker {i}", "Zeroback") for i in range(60)]
    again = _player("Rusher 3", "Defensive Line")
    assert {a: getattr(again, a) for a in FR.FRONT_ATTRS} == {a: getattr(dl[3], a) for a in FR.FRONT_ATTRS}

    def mean(group, attr):
        return sum(getattr(p, attr) for p in group) / len(group)
    assert mean(dl, "run_stop") > mean(ol, "run_stop") + 10
    assert mean(dl, "pass_rush_technique") > mean(zb, "pass_rush_technique") + 15
    assert mean(ol, "pass_block") > mean(dl, "pass_block") + 15
    # Real spread: the same base ratings still give standouts and duds.
    rush = sorted(FR.pass_rush_composite(p) for p in dl)
    assert rush[-1] - rush[0] > 10
    kinds = {p.archetype for p in dl}
    assert {"edge_rusher", "power_rusher", "run_stuffer"} & kinds


def test_old_saves_and_cards_get_ratings():
    p = _player("Kira Thompson", "Defensive Line")
    # A Player pickled before the ratings existed has none in its __dict__.
    for a in FR.FRONT_ATTRS:
        p.__dict__.pop(a)
    old = pickle.loads(pickle.dumps(p))
    assert FR.rating(old, "run_stop") > 0
    card = player_to_card(_player("Ana Ruiz", "Offensive Line"))
    d = card.to_dict()
    for a in FR.FRONT_ATTRS:
        d["ratings"].pop(a)
    back = PlayerCard.from_dict(d)
    assert back.pass_block == card.pass_block
    assert card_to_player(card).run_block == card.run_block


def test_rush_composite_rewards_either_style():
    tech = _player("Tech", "Defensive Line", pass_rush_technique=75, pass_rush_strength=25)
    power = _player("Power", "Defensive Line", pass_rush_technique=25, pass_rush_strength=75)
    plain = _player("Plain", "Defensive Line", pass_rush_technique=40, pass_rush_strength=40)
    assert FR.rush_style(tech) == "technique" and FR.rush_style(power) == "power"
    assert FR.pass_rush_composite(tech) > FR.pass_rush_composite(plain)
    assert FR.pass_rush_composite(power) > FR.pass_rush_composite(plain)


def test_disruption_score_and_note():
    line = {"sacks": 3, "tfl": 2, "run_stuffs": 3, "hurries": 2, "tackles": 6, "def_ints": 0}
    assert FR.disruption_score(line) == 3 * 3 + 2 * 2 + 1 + 2 * .75 + 6 * .25
    assert FR.disruption_note("Kira Thompson", line) == (
        "Kira Thompson had 3 sacks, 2 tackles for loss and 2 hurries")


def test_elite_rush_beats_weak_line_more_often():
    from engine.game_engine import V2_ENGINE_CONFIG
    k, par = V2_ENGINE_CONFIG["front_rush_exponent"], V2_ENGINE_CONFIG["front_rush_par"]

    def base(rush, block):
        return 0.12 * (rush / block / par) ** k
    assert base(60, 40) > 2 * base(45, 45)
