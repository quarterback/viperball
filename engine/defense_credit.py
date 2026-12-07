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
* Run front: in the backfield stop contest every lineman, Rover and the
  tackler on defense, and every blocker on offense, is swapped in turn. A
  run blown up behind the line is worth the yards it would have gained
  plus the loss.
* Pass protection: each blocker facing a rusher is swapped in turn, with
  the same sack value. Blockers are measured against offensive averages
  (OFFENSE_AVERAGES) and credited ``game_block_yards``.
* Kick protection: the center, Upback and rushers on a punt or drop kick
  are swapped in turn; a blocked kick is worth a turnover.
* Option read: the read defender against an average one with the same
  roll; fooling the Zeroback is worth what a right read gains over a wrong
  one.
* Return coverage: the cover player who meets the returner takes yards
  off the return (or gives some up) against an average player at her
  position. This one changes play: before it, return length did not
  depend on who covered.

The averages below are the ratings of the players who played defense in
960 simulated college games (December 7, 2026), weighted by defensive
snaps (offensive snaps for OFFENSE_AVERAGES). Positions not listed keep
their own ratings and earn nothing.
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

# The same, weighted by offensive snaps: the blockers an average blocker at
# each position is measured against.
OFFENSE_AVERAGES = {
    "Concierge": {"speed": 41.1, "stamina": 48.5, "kicking": 42.9, "lateral_skill": 49.0, "tackling": 49.9, "agility": 49.3, "power": 60.8, "awareness": 57.8, "hands": 52.5, "kick_power": 50.9, "kick_accuracy": 49.4, "pass_rush_technique": 33.0, "pass_rush_strength": 42.2, "run_stop": 47.2, "pass_block": 69.5, "run_block": 67.7},
    "Defensive Line": {"speed": 62.9, "stamina": 67.9, "kicking": 61.7, "lateral_skill": 63.7, "tackling": 70.5, "agility": 64.2, "power": 70.9, "awareness": 65.6, "hands": 63.7, "kick_power": 61.8, "kick_accuracy": 63.3, "pass_rush_technique": 74.6, "pass_rush_strength": 67.9, "run_stop": 75.2, "pass_block": 50.4, "run_block": 51.0},
    "Halfback": {"speed": 47.3, "stamina": 45.6, "kicking": 45.6, "lateral_skill": 47.5, "tackling": 44.1, "agility": 47.7, "power": 44.1, "awareness": 43.8, "hands": 46.0, "kick_power": 44.8, "kick_accuracy": 45.3, "pass_rush_technique": 38.5, "pass_rush_strength": 36.2, "run_stop": 38.3, "pass_block": 44.7, "run_block": 42.3},
    "Keeper": {"speed": 69.6, "stamina": 66.0, "kicking": 67.3, "lateral_skill": 69.1, "tackling": 74.1, "agility": 70.6, "power": 68.3, "awareness": 71.5, "hands": 70.2, "kick_power": 70.4, "kick_accuracy": 69.9, "pass_rush_technique": 56.1, "pass_rush_strength": 56.0, "run_stop": 69.1, "pass_block": 57.5, "run_block": 55.8},
    "Offensive Line": {"speed": 43.4, "stamina": 50.5, "kicking": 45.2, "lateral_skill": 44.8, "tackling": 52.1, "agility": 45.3, "power": 53.7, "awareness": 48.2, "hands": 44.9, "kick_power": 44.8, "kick_accuracy": 45.8, "pass_rush_technique": 30.2, "pass_rush_strength": 37.3, "run_stop": 39.6, "pass_block": 56.8, "run_block": 57.3},
    "Rover": {"speed": 67.3, "stamina": 58.3, "kicking": 64.1, "lateral_skill": 58.9, "tackling": 71.0, "agility": 75.7, "power": 58.5, "awareness": 67.4, "hands": 60.8, "kick_power": 62.7, "kick_accuracy": 61.2, "pass_rush_technique": 77.9, "pass_rush_strength": 65.3, "run_stop": 71.8, "pass_block": 66.6, "run_block": 66.7},
    "Slotback": {"speed": 46.9, "stamina": 44.0, "kicking": 45.0, "lateral_skill": 46.8, "tackling": 43.5, "agility": 46.4, "power": 43.0, "awareness": 42.7, "hands": 44.9, "kick_power": 45.1, "kick_accuracy": 44.6, "pass_rush_technique": 37.0, "pass_rush_strength": 34.7, "run_stop": 36.1, "pass_block": 41.3, "run_block": 38.0},
    "Split End": {"speed": 65.2, "stamina": 53.6, "kicking": 52.5, "lateral_skill": 59.4, "tackling": 53.0, "agility": 64.7, "power": 54.1, "awareness": 52.9, "hands": 65.4, "kick_power": 54.7, "kick_accuracy": 53.2, "pass_rush_technique": 60.7, "pass_rush_strength": 52.1, "run_stop": 52.1, "pass_block": 42.9, "run_block": 46.5},
    "Upback": {"speed": 52.5, "stamina": 54.0, "kicking": 52.9, "lateral_skill": 53.6, "tackling": 52.4, "agility": 55.9, "power": 66.4, "awareness": 59.5, "hands": 59.2, "kick_power": 52.8, "kick_accuracy": 53.9, "pass_rush_technique": 47.5, "pass_rush_strength": 53.9, "run_stop": 55.4, "pass_block": 66.7, "run_block": 69.6},
    "Viper": {"speed": 50.3, "stamina": 46.7, "kicking": 49.0, "lateral_skill": 51.5, "tackling": 46.6, "agility": 50.8, "power": 47.0, "awareness": 47.4, "hands": 48.6, "kick_power": 47.4, "kick_accuracy": 47.8, "pass_rush_technique": 41.2, "pass_rush_strength": 38.6, "run_stop": 39.3, "pass_block": 43.1, "run_block": 42.6},
    "Wide Monitor": {"speed": 74.2, "stamina": 63.8, "kicking": 69.1, "lateral_skill": 66.3, "tackling": 62.8, "agility": 72.8, "power": 62.6, "awareness": 68.5, "hands": 75.8, "kick_power": 74.3, "kick_accuracy": 71.8, "pass_rush_technique": 56.5, "pass_rush_strength": 46.7, "run_stop": 63.2, "pass_block": 56.2, "run_block": 57.1},
    "Wingback": {"speed": 48.7, "stamina": 46.2, "kicking": 47.6, "lateral_skill": 49.3, "tackling": 46.2, "agility": 49.1, "power": 46.3, "awareness": 45.4, "hands": 48.1, "kick_power": 46.9, "kick_accuracy": 47.1, "pass_rush_technique": 39.5, "pass_rush_strength": 38.1, "run_stop": 39.7, "pass_block": 44.4, "run_block": 41.2},
    "Zeroback": {"speed": 52.4, "stamina": 53.9, "kicking": 58.4, "lateral_skill": 53.5, "tackling": 53.6, "agility": 53.5, "power": 54.0, "awareness": 56.5, "hands": 51.7, "kick_power": 57.7, "kick_accuracy": 56.2, "pass_rush_technique": 39.3, "pass_rush_strength": 39.3, "run_stop": 44.2, "pass_block": 48.0, "run_block": 43.7},
}

# Yards a play outcome is worth, from the same 960 games (and 60 more
# for the option read).
COMPLETION_YARDS = 12.5     # average completed kick pass
PASS_ATTEMPT_YARDS = 7.5    # average kick pass, completions and misses together
SACK_LOSS_YARDS = 5.5       # sacks lose 3 to 8 yards
TURNOVER_YARDS = 62.0       # two average drives of points (2 x 2.9) at 0.093 points a yard
PENETRATION_LOSS_YARDS = 1.5  # a run blown up behind the line loses 0 to 5
OPTION_READ_YARDS = 0.84    # right reads gain 3.60 a carry, wrong reads 2.76
BLOCKED_KICK_YARDS = TURNOVER_YARDS  # the kick is lost and the ball goes over short
# Return coverage: each point of coverage skill above the average at the
# position takes 1.2 percent off a return, up to 35 percent either way.
COVERAGE_RETURN_SLOPE = 0.012
COVERAGE_RETURN_CAP = 0.35


def average_twin(player, side: str = "defense"):
    """A copy of the player with her position's average ratings.

    ``side`` picks the averages: "defense" for a defender, "offense" for a
    blocker. Energy, fatigue, role and everything else stay hers, so only
    skill differs. A position with no average returns the player herself.
    """
    table = OFFENSE_AVERAGES if side == "offense" else POSITION_AVERAGES
    avg = table.get(getattr(player, "position", ""))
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


def credit_block(player, yards: float) -> None:
    """Add yards a blocker won against an average blocker at her position."""
    if player is None or not yards:
        return
    player.game_block_yards = getattr(player, "game_block_yards", 0.0) + yards


def coverage_skill(player) -> float:
    """Return coverage: getting down the field and finishing the tackle."""
    return (player.tackling * 0.40 + player.speed * 0.35
            + getattr(player, "awareness", 50) * 0.25)


def coverage_cut(player) -> float:
    """Share of a return the covering tackler takes off (negative adds to
    it), against an average player at her position. Zero for an average
    player, so the league's returns keep their length."""
    if player is None:
        return 0.0
    edge = coverage_skill(player) - coverage_skill(average_twin(player))
    return max(-COVERAGE_RETURN_CAP, min(COVERAGE_RETURN_CAP, COVERAGE_RETURN_SLOPE * edge))
