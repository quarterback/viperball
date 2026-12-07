"""Yards a defender saves against an average defender at her position.

This is the engine's version of Statcast's Outs Above Average. Real sports
estimate how hard a play was from tracking data. The engine already knows:
every contest a defender takes part in is decided by her ratings against
the attacker's, then a roll. So at each contest the engine also works out
what an average defender at her position would have done with the same
roll, and credits her the difference in yards.

* Run contests: the run is resolved twice from the same random state, once
  with her and once with an average twin, and she is credited the
  difference in yards.
* Tackles after a catch, lateral or trick play: the same draw is used for
  her and for the twin.
* Kick pass coverage: the matched defender's skill sets the completion
  chance. With the same roll, a completion she prevents that an average
  defender would have allowed is worth the average completion; one she
  allows that an average defender would have stopped costs the yards.
* Interceptions: with the same roll, a pick an average defender would not
  have made is worth a turnover.
* Pass rush: every committed rusher is swapped for an average twin in
  turn. A sack the twin would not have got is worth the sack plus the
  average kick pass it took away.

The averages below are the ratings of the players who played defense in
960 simulated college games (December 7, 2026), weighted by defensive
snaps. Positions not listed keep their own ratings and earn nothing.
"""
from __future__ import annotations

import copy

POSITION_AVERAGES = {
    "Defensive Line": {"speed": 40.1, "stamina": 46.7, "kicking": 41.3, "lateral_skill": 41.2, "tackling": 48.7, "agility": 41.8, "power": 49.5, "awareness": 43.6, "hands": 41.3, "kick_power": 41.4, "kick_accuracy": 41.6, "pass_rush_technique": 52.8, "pass_rush_strength": 48.6, "run_stop": 54.1, "pass_block": 31.2, "run_block": 31.6},
    "Keeper": {"speed": 49.3, "stamina": 47.3, "kicking": 49.7, "lateral_skill": 47.8, "tackling": 51.4, "agility": 47.5, "power": 49.8, "awareness": 49.9, "hands": 48.4, "kick_power": 49.9, "kick_accuracy": 49.5, "pass_rush_technique": 35.4, "pass_rush_strength": 38.5, "run_stop": 50.6, "pass_block": 37.6, "run_block": 38.2},
    "Rover": {"speed": 55.4, "stamina": 48.9, "kicking": 51.2, "lateral_skill": 49.4, "tackling": 60.1, "agility": 59.1, "power": 48.3, "awareness": 58.0, "hands": 49.1, "kick_power": 49.3, "kick_accuracy": 50.0, "pass_rush_technique": 61.0, "pass_rush_strength": 51.5, "run_stop": 59.6, "pass_block": 52.6, "run_block": 51.8},
    "Wide Monitor": {"speed": 58.1, "stamina": 47.2, "kicking": 51.6, "lateral_skill": 48.4, "tackling": 48.0, "agility": 57.6, "power": 48.0, "awareness": 57.2, "hands": 55.6, "kick_power": 49.4, "kick_accuracy": 54.0, "pass_rush_technique": 43.0, "pass_rush_strength": 34.3, "run_stop": 50.0, "pass_block": 43.6, "run_block": 42.0},
    "Wingback": {"speed": 56.0, "stamina": 52.0, "kicking": 53.8, "lateral_skill": 55.3, "tackling": 53.8, "agility": 55.3, "power": 52.1, "awareness": 52.3, "hands": 54.1, "kick_power": 53.0, "kick_accuracy": 53.4, "pass_rush_technique": 45.8, "pass_rush_strength": 43.9, "run_stop": 46.1, "pass_block": 50.4, "run_block": 47.2},
    "Slotback": {"speed": 52.1, "stamina": 48.0, "kicking": 49.6, "lateral_skill": 51.0, "tackling": 49.2, "agility": 50.4, "power": 46.8, "awareness": 48.0, "hands": 49.0, "kick_power": 49.4, "kick_accuracy": 49.2, "pass_rush_technique": 41.6, "pass_rush_strength": 39.0, "run_stop": 41.1, "pass_block": 45.6, "run_block": 41.9},
    "Halfback": {"speed": 53.3, "stamina": 50.2, "kicking": 50.6, "lateral_skill": 52.8, "tackling": 50.7, "agility": 52.8, "power": 49.2, "awareness": 50.0, "hands": 51.0, "kick_power": 49.8, "kick_accuracy": 50.5, "pass_rush_technique": 43.6, "pass_rush_strength": 41.2, "run_stop": 43.9, "pass_block": 49.7, "run_block": 47.4},
    "Viper": {"speed": 56.7, "stamina": 52.3, "kicking": 54.5, "lateral_skill": 56.8, "tackling": 53.6, "agility": 56.6, "power": 52.0, "awareness": 54.0, "hands": 54.0, "kick_power": 53.0, "kick_accuracy": 53.9, "pass_rush_technique": 47.4, "pass_rush_strength": 44.1, "run_stop": 45.0, "pass_block": 49.0, "run_block": 48.0},
    "Offensive Line": {"speed": 29.7, "stamina": 36.5, "kicking": 31.6, "lateral_skill": 31.1, "tackling": 37.6, "agility": 31.8, "power": 37.5, "awareness": 33.5, "hands": 29.5, "kick_power": 31.8, "kick_accuracy": 31.4, "pass_rush_technique": 19.7, "pass_rush_strength": 23.6, "run_stop": 25.4, "pass_block": 41.1, "run_block": 42.2},
}

# Yards a play outcome is worth, from the same 960 games.
COMPLETION_YARDS = 12.5     # average completed kick pass
PASS_ATTEMPT_YARDS = 7.5    # average kick pass, completions and misses together
SACK_LOSS_YARDS = 5.5       # sacks lose 3 to 8 yards
TURNOVER_YARDS = 62.0       # two average drives of points (2 x 2.9) at 0.093 points a yard


def average_twin(player):
    """A copy of the player with her position's average ratings.

    Energy, fatigue, role and everything else stay hers, so only skill
    differs. A position with no average returns the player herself.
    """
    avg = POSITION_AVERAGES.get(getattr(player, "position", ""))
    if not avg or player is None:
        return player
    twin = copy.copy(player)
    for attr, value in avg.items():
        try:
            setattr(twin, attr, value)
        except AttributeError:
            pass
    return twin


def credit(player, yards: float) -> None:
    """Add yards saved to a defender's game line."""
    if player is None or not yards:
        return
    player.game_def_yards_saved = getattr(player, "game_def_yards_saved", 0.0) + yards
