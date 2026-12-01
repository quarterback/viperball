"""Defensive kicking: kicking specialists, the ball playing Keeper, the
special teams coordinator's teaching and recruiting (December 2026)."""
import random
import statistics
from types import SimpleNamespace

import engine.kicking_specialists as KS
from engine import dev_stock
from engine.game_engine import assign_archetype, get_archetype_info
from engine.player_card import _get_position_weights
from engine.talent import roll_stats

CORE = ("speed", "stamina", "kicking", "lateral_skill", "tackling", "agility",
        "power", "awareness", "hands", "kick_power", "kick_accuracy")


def _player(position, **ratings):
    base = {a: 35 for a in CORE}
    base.update(ratings)
    return SimpleNamespace(position=position, name="Ann Lee", **base)


def test_specialists_raise_kicking_only_where_it_matters():
    def mean_kick(position, n=1500):
        rng = random.Random(11)
        return statistics.mean(roll_stats(35, position, rng)["kicking"] for _ in range(n))

    keeper, line, zb = mean_kick("Keeper"), mean_kick("Defensive Line"), mean_kick("Zeroback")
    old = KS.SPECIALTY_RATE
    try:
        KS.SPECIALTY_RATE = 0.0
        keeper0, line0, zb0 = mean_kick("Keeper"), mean_kick("Defensive Line"), mean_kick("Zeroback")
    finally:
        KS.SPECIALTY_RATE = old
    assert keeper - keeper0 > 1.5          # a quarter of Keepers kick about 10 better
    assert line - line0 < 0.6              # an occasional lineman
    assert zb == zb0                       # Zerobacks are kickers already


def test_specialty_moves_no_other_roll():
    """The specialty draw comes from the player's ratings, not the stream."""
    old = KS.SPECIALTY_RATE
    try:
        rows = []
        for rate in (0.0, old):
            KS.SPECIALTY_RATE = rate
            rng = random.Random(5)
            rows.append([roll_stats(35, "Keeper", rng) for _ in range(200)])
    finally:
        KS.SPECIALTY_RATE = old
    for a, b in zip(*rows):
        for k in CORE:
            if k not in KS.KICK_ATTRS:
                assert a[k] == b[k]
    assert any(a["kicking"] != b["kicking"] for a, b in zip(*rows))


def test_ball_playing_keeper_archetype():
    kicker = _player("Keeper", kicking=55, kick_accuracy=52, awareness=40, hands=38, tackling=40)
    assert assign_archetype(kicker) == "ball_playing_keeper"
    hitter = _player("Keeper", kicking=55, kick_accuracy=52, awareness=40, hands=38, tackling=70)
    assert assign_archetype(hitter) != "ball_playing_keeper"
    no_cover = _player("Keeper", kicking=55, kick_accuracy=52, awareness=25, hands=25, tackling=40)
    assert assign_archetype(no_cover) != "ball_playing_keeper"
    info = get_archetype_info("ball_playing_keeper")
    assert info["label"] == "Ball Playing Keeper"
    # Her kicking ratings do the work: no accuracy bonus.
    assert info.get("kick_accuracy_bonus", 0.0) == 0.0


def test_kicking_importance_table():
    assert KS.importance("Zeroback") == 1.0
    assert KS.importance("Keeper") >= 0.6
    assert KS.importance("Halfback", "speed_flanker", defensive_back=True) == KS.DEFENSIVE_BACK
    assert KS.importance("Viper", "hybrid_viper") > KS.importance("Viper", "power_viper")
    assert KS.importance("Wingback", "diving_wing") > KS.importance("Wingback", "speed_flanker")
    assert KS.importance("Defensive Line") < 0.1
    # The overall rating weighs kicking more for a Keeper than a flanker.
    assert _get_position_weights("Keeper")["kicking"] > _get_position_weights("Halfback")["kicking"]


def test_stc_teaches_keepers_and_kicking_backs_with_full_voice():
    keeper = _player("Keeper")
    back_kicker = _player("Halfback", tackling=55, kicking=48)
    back_plain = _player("Halfback", tackling=55, kicking=25)
    lineman = _player("Offensive Line", kicking=60)
    full = dev_stock.COORD_W * KS.STC_KEEPER_REACH
    ordinary = dev_stock.COORD_W * dev_stock.STC_REACH
    assert dev_stock.reach("stc", "Keeper", keeper) == full
    assert dev_stock.reach("stc", "Halfback", back_kicker) == dev_stock.COORD_W * KS.STC_BACK_REACH
    assert dev_stock.reach("stc", "Halfback", back_plain) == ordinary
    assert dev_stock.reach("stc", "Offensive Line", lineman) == ordinary
    # Old callers without a card get the ordinary reach.
    assert dev_stock.reach("stc", "Keeper") == ordinary


def test_recruiting_values_kicking_by_position():
    def recruit(position, kick):
        r = SimpleNamespace(position=position)
        for a in CORE:
            setattr(r, "true_" + a, 35)
        for a in KS.KICK_ATTRS:
            setattr(r, "true_" + a, kick)
        return r

    keeper = KS.recruit_kicking_fit(recruit("Keeper", 60))
    line = KS.recruit_kicking_fit(recruit("Defensive Line", 60))
    assert keeper > 0.04
    assert 0 < line < keeper / 5
    assert KS.recruit_kicking_fit(recruit("Zeroback", 60)) == 0.0
    assert KS.recruit_kicking_fit(recruit("Keeper", 30)) == 0.0
    assert keeper <= KS.RECRUIT_KICK_FIT
