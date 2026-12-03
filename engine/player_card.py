"""
Viperball Player Card System

Sports-reference style player profiles with:
- Full biographical data
- Complete attribute ratings (0-100 per attribute)
- Per-game and season stat tracking
- Career history across multiple seasons
- Computed overall rating

A PlayerCard is generated once when a player is created and updated as they
accumulate stats throughout a dynasty.  It serialises cleanly to/from JSON so
it can live inside a save file.
"""

from __future__ import annotations

from functools import lru_cache
from dataclasses import dataclass, field
from typing import Dict, List, Optional


# ──────────────────────────────────────────────
# GAME-LEVEL LOG ENTRY
# ──────────────────────────────────────────────

@dataclass
class GameLog:
    """Stats from a single game, stored on the player's season record."""
    opponent: str
    week: int
    touches: int = 0
    rushing_yards: int = 0
    lateral_yards: int = 0
    total_yards: int = 0
    touchdowns: int = 0
    fumbles: int = 0
    laterals_thrown: int = 0
    kick_attempts: int = 0
    kick_makes: int = 0
    pk_attempts: int = 0
    pk_makes: int = 0
    dk_attempts: int = 0
    dk_makes: int = 0
    coverage_snaps: int = 0
    kick_deflections: int = 0
    keeper_tackles: int = 0
    keeper_bells: int = 0
    points_allowed_in_coverage: float = 0.0
    completions_allowed_in_coverage: int = 0
    return_yards: int = 0
    tackles: int = 0
    tfl: int = 0
    sacks: int = 0
    hurries: int = 0
    st_tackles: int = 0
    # Rushing detail
    rush_carries: int = 0
    rushing_tds: int = 0
    # Lateral chain
    lateral_receptions: int = 0
    lateral_assists: int = 0
    lateral_tds: int = 0
    # Kick pass
    kick_passes_thrown: int = 0
    kick_passes_completed: int = 0
    kick_pass_yards: int = 0
    kick_pass_tds: int = 0
    kick_pass_receiving_yards: int = 0
    kick_pass_receiving_tds: int = 0
    kick_pass_interceptions: int = 0
    kick_pass_receptions: int = 0
    kick_pass_ints: int = 0  # defensive INTs
    # Special teams
    kick_returns: int = 0
    kick_return_yards: int = 0
    kick_return_tds: int = 0
    punt_returns: int = 0
    punt_return_yards: int = 0
    punt_return_tds: int = 0
    muffs: int = 0
    # Line play
    blocks: int = 0
    pancakes: int = 0
    # Snap counts
    offensive_snaps: int = 0
    defensive_snaps: int = 0
    # Impact
    wpa: float = 0.0
    plays_involved: int = 0

    def to_dict(self) -> dict:
        return {
            "opponent": self.opponent,
            "week": self.week,
            "touches": self.touches,
            "rushing_yards": self.rushing_yards,
            "lateral_yards": self.lateral_yards,
            "total_yards": self.total_yards,
            "touchdowns": self.touchdowns,
            "fumbles": self.fumbles,
            "laterals_thrown": self.laterals_thrown,
            "kick_attempts": self.kick_attempts,
            "kick_makes": self.kick_makes,
            "pk_attempts": self.pk_attempts,
            "pk_makes": self.pk_makes,
            "dk_attempts": self.dk_attempts,
            "dk_makes": self.dk_makes,
            "coverage_snaps": self.coverage_snaps,
            "kick_deflections": self.kick_deflections,
            "keeper_tackles": self.keeper_tackles,
            "keeper_bells": self.keeper_bells,
            "points_allowed_in_coverage": self.points_allowed_in_coverage,
            "completions_allowed_in_coverage": self.completions_allowed_in_coverage,
            "return_yards": self.return_yards,
            "tackles": self.tackles,
            "tfl": self.tfl,
            "sacks": self.sacks,
            "hurries": self.hurries,
            "st_tackles": self.st_tackles,
            "rush_carries": self.rush_carries,
            "rushing_tds": self.rushing_tds,
            "lateral_receptions": self.lateral_receptions,
            "lateral_assists": self.lateral_assists,
            "lateral_tds": self.lateral_tds,
            "kick_passes_thrown": self.kick_passes_thrown,
            "kick_passes_completed": self.kick_passes_completed,
            "kick_pass_yards": self.kick_pass_yards,
            "kick_pass_tds": self.kick_pass_tds,
            "kick_pass_receiving_yards": self.kick_pass_receiving_yards,
            "kick_pass_receiving_tds": self.kick_pass_receiving_tds,
            "kick_pass_interceptions": self.kick_pass_interceptions,
            "kick_pass_receptions": self.kick_pass_receptions,
            "kick_pass_ints": self.kick_pass_ints,
            "kick_returns": self.kick_returns,
            "kick_return_yards": self.kick_return_yards,
            "kick_return_tds": self.kick_return_tds,
            "punt_returns": self.punt_returns,
            "punt_return_yards": self.punt_return_yards,
            "punt_return_tds": self.punt_return_tds,
            "muffs": self.muffs,
            "blocks": self.blocks,
            "pancakes": self.pancakes,
            "offensive_snaps": self.offensive_snaps,
            "defensive_snaps": self.defensive_snaps,
            "wpa": self.wpa,
            "plays_involved": self.plays_involved,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "GameLog":
        from engine.kick_pass_stats import with_split
        d = with_split(d)
        return cls(**{k: d.get(k, 0.0) if k == "wpa" else
                       d.get(k, 0) if k not in ("opponent",) else d.get(k, "")
                      for k in cls.__dataclass_fields__})


# ──────────────────────────────────────────────
# SEASON STATS
# ──────────────────────────────────────────────

@dataclass
class SeasonStats:
    """Aggregated statistics for one season."""
    season_year: int
    team: str
    games_played: int = 0
    touches: int = 0
    rushing_yards: int = 0
    lateral_yards: int = 0
    total_yards: int = 0
    touchdowns: int = 0
    fumbles: int = 0
    laterals_thrown: int = 0
    kick_attempts: int = 0
    kick_makes: int = 0
    pk_attempts: int = 0
    pk_makes: int = 0
    dk_attempts: int = 0
    dk_makes: int = 0
    coverage_snaps: int = 0
    kick_deflections: int = 0
    keeper_tackles: int = 0
    keeper_bells: int = 0
    points_allowed_in_coverage: float = 0.0
    completions_allowed_in_coverage: int = 0
    return_yards: int = 0
    tackles: int = 0
    tfl: int = 0
    sacks: int = 0
    hurries: int = 0
    st_tackles: int = 0
    # Rushing detail
    rush_carries: int = 0
    rushing_tds: int = 0
    # Lateral chain
    lateral_receptions: int = 0
    lateral_assists: int = 0
    lateral_tds: int = 0
    # Kick pass
    kick_passes_thrown: int = 0
    kick_passes_completed: int = 0
    kick_pass_yards: int = 0
    kick_pass_tds: int = 0
    kick_pass_receiving_yards: int = 0
    kick_pass_receiving_tds: int = 0
    kick_pass_interceptions: int = 0
    kick_pass_receptions: int = 0
    kick_pass_ints: int = 0
    # Special teams
    kick_returns: int = 0
    kick_return_yards: int = 0
    kick_return_tds: int = 0
    punt_returns: int = 0
    punt_return_yards: int = 0
    punt_return_tds: int = 0
    muffs: int = 0
    # Line play
    blocks: int = 0
    pancakes: int = 0
    # Snap counts
    offensive_snaps: int = 0
    defensive_snaps: int = 0
    # Impact
    wpa: float = 0.0
    plays_involved: int = 0
    game_log: List[GameLog] = field(default_factory=list)

    # ── computed properties ──
    @property
    def yards_per_touch(self) -> float:
        return round(self.total_yards / max(1, self.touches), 1)

    @property
    def kick_pct(self) -> float:
        return round(self.kick_makes / max(1, self.kick_attempts) * 100, 1)

    @property
    def pk_pct(self) -> float:
        return round(self.pk_makes / max(1, self.pk_attempts) * 100, 1)

    @property
    def dk_pct(self) -> float:
        return round(self.dk_makes / max(1, self.dk_attempts) * 100, 1)

    @property
    def points(self) -> float:
        """Approximate scoring contribution (6 per TD)."""
        return self.touchdowns * 6.0

    @property
    def kick_pass_pct(self) -> float:
        return round(self.kick_passes_completed / max(1, self.kick_passes_thrown) * 100, 1)

    @property
    def kick_return_avg(self) -> float:
        return round(self.kick_return_yards / max(1, self.kick_returns), 1)

    @property
    def punt_return_avg(self) -> float:
        return round(self.punt_return_yards / max(1, self.punt_returns), 1)

    @property
    def wpa_per_play(self) -> float:
        return round(self.wpa / max(1, self.plays_involved), 3)

    def add_game(self, log: GameLog) -> None:
        """Accumulate a game log entry into season totals."""
        self.game_log.append(log)
        self.games_played += 1
        self.touches += log.touches
        self.rushing_yards += log.rushing_yards
        self.lateral_yards += log.lateral_yards
        self.total_yards += log.total_yards
        self.touchdowns += log.touchdowns
        self.fumbles += log.fumbles
        self.laterals_thrown += log.laterals_thrown
        self.kick_attempts += log.kick_attempts
        self.kick_makes += log.kick_makes
        self.pk_attempts += log.pk_attempts
        self.pk_makes += log.pk_makes
        self.dk_attempts += log.dk_attempts
        self.dk_makes += log.dk_makes
        self.coverage_snaps += log.coverage_snaps
        self.kick_deflections += log.kick_deflections
        self.keeper_tackles += log.keeper_tackles
        self.keeper_bells += log.keeper_bells
        self.points_allowed_in_coverage += log.points_allowed_in_coverage
        self.completions_allowed_in_coverage += log.completions_allowed_in_coverage
        self.return_yards += log.return_yards
        self.tackles += log.tackles
        self.tfl += log.tfl
        self.sacks += log.sacks
        self.hurries += log.hurries
        self.st_tackles += log.st_tackles
        self.rush_carries += log.rush_carries
        self.rushing_tds += log.rushing_tds
        self.lateral_receptions += log.lateral_receptions
        self.lateral_assists += log.lateral_assists
        self.lateral_tds += log.lateral_tds
        self.kick_passes_thrown += log.kick_passes_thrown
        self.kick_passes_completed += log.kick_passes_completed
        self.kick_pass_yards += log.kick_pass_yards
        self.kick_pass_tds += log.kick_pass_tds
        self.kick_pass_receiving_yards += log.kick_pass_receiving_yards
        self.kick_pass_receiving_tds += log.kick_pass_receiving_tds
        self.kick_pass_interceptions += log.kick_pass_interceptions
        self.kick_pass_receptions += log.kick_pass_receptions
        self.kick_pass_ints += log.kick_pass_ints
        self.kick_returns += log.kick_returns
        self.kick_return_yards += log.kick_return_yards
        self.kick_return_tds += log.kick_return_tds
        self.punt_returns += log.punt_returns
        self.punt_return_yards += log.punt_return_yards
        self.punt_return_tds += log.punt_return_tds
        self.muffs += log.muffs
        self.blocks += log.blocks
        self.pancakes += log.pancakes
        self.offensive_snaps += log.offensive_snaps
        self.defensive_snaps += log.defensive_snaps
        self.wpa += log.wpa
        self.plays_involved += log.plays_involved

    def to_dict(self) -> dict:
        return {
            "season_year": self.season_year,
            "team": self.team,
            "games_played": self.games_played,
            "touches": self.touches,
            "rushing_yards": self.rushing_yards,
            "lateral_yards": self.lateral_yards,
            "total_yards": self.total_yards,
            "touchdowns": self.touchdowns,
            "fumbles": self.fumbles,
            "laterals_thrown": self.laterals_thrown,
            "kick_attempts": self.kick_attempts,
            "kick_makes": self.kick_makes,
            "pk_attempts": self.pk_attempts,
            "pk_makes": self.pk_makes,
            "dk_attempts": self.dk_attempts,
            "dk_makes": self.dk_makes,
            "coverage_snaps": self.coverage_snaps,
            "kick_deflections": self.kick_deflections,
            "keeper_tackles": self.keeper_tackles,
            "keeper_bells": self.keeper_bells,
            "points_allowed_in_coverage": self.points_allowed_in_coverage,
            "completions_allowed_in_coverage": self.completions_allowed_in_coverage,
            "return_yards": self.return_yards,
            "tackles": self.tackles,
            "tfl": self.tfl,
            "sacks": self.sacks,
            "hurries": self.hurries,
            "st_tackles": self.st_tackles,
            "rush_carries": self.rush_carries,
            "rushing_tds": self.rushing_tds,
            "lateral_receptions": self.lateral_receptions,
            "lateral_assists": self.lateral_assists,
            "lateral_tds": self.lateral_tds,
            "kick_passes_thrown": self.kick_passes_thrown,
            "kick_passes_completed": self.kick_passes_completed,
            "kick_pass_yards": self.kick_pass_yards,
            "kick_pass_tds": self.kick_pass_tds,
            "kick_pass_receiving_yards": self.kick_pass_receiving_yards,
            "kick_pass_receiving_tds": self.kick_pass_receiving_tds,
            "kick_pass_interceptions": self.kick_pass_interceptions,
            "kick_pass_receptions": self.kick_pass_receptions,
            "kick_pass_ints": self.kick_pass_ints,
            "kick_returns": self.kick_returns,
            "kick_return_yards": self.kick_return_yards,
            "kick_return_tds": self.kick_return_tds,
            "punt_returns": self.punt_returns,
            "punt_return_yards": self.punt_return_yards,
            "punt_return_tds": self.punt_return_tds,
            "muffs": self.muffs,
            "blocks": self.blocks,
            "pancakes": self.pancakes,
            "wpa": self.wpa,
            "plays_involved": self.plays_involved,
            "yards_per_touch": self.yards_per_touch,
            "kick_pct": self.kick_pct,
            "pk_pct": self.pk_pct,
            "dk_pct": self.dk_pct,
            "kick_pass_pct": self.kick_pass_pct,
            "kick_return_avg": self.kick_return_avg,
            "punt_return_avg": self.punt_return_avg,
            "wpa_per_play": self.wpa_per_play,
            "game_log": [g.to_dict() for g in self.game_log],
        }

    @classmethod
    def from_dict(cls, d: dict) -> "SeasonStats":
        logs = [GameLog.from_dict(g) for g in d.pop("game_log", [])]
        d.pop("yards_per_touch", None)
        d.pop("kick_pct", None)
        d.pop("pk_pct", None)
        d.pop("dk_pct", None)
        d.pop("kick_pass_pct", None)
        d.pop("kick_return_avg", None)
        d.pop("punt_return_avg", None)
        d.pop("wpa_per_play", None)
        obj = cls(**{k: d.get(k, 0.0) if k == "wpa" else
                       d.get(k, 0) if k not in ("team",) else d.get(k, "")
                     for k in cls.__dataclass_fields__ if k != "game_log"})
        obj.game_log = logs
        if logs and "kick_pass_receiving_tds" not in d:
            # Saved before kick-pass passing and receiving were split:
            # rebuild the four totals from the (split) game logs.
            for k in ("kick_pass_yards", "kick_pass_tds",
                      "kick_pass_receiving_yards", "kick_pass_receiving_tds"):
                setattr(obj, k, sum(getattr(g, k) for g in logs))
        return obj


# ──────────────────────────────────────────────
# RATINGS BREAKDOWN
# ──────────────────────────────────────────────

# Position weights used when computing overall rating
_POSITION_WEIGHTS: Dict[str, Dict[str, float]] = {
    "Zeroback": {
        "speed": 1.2, "stamina": 1.0, "kicking": 1.3, "lateral_skill": 1.0,
        "tackling": 0.5, "agility": 1.0, "power": 0.6, "awareness": 1.4,
        "hands": 0.8, "kick_power": 1.2, "kick_accuracy": 1.2,
    },
    "Viper": {
        "speed": 1.4, "stamina": 1.0, "kicking": 0.6, "lateral_skill": 1.3,
        "tackling": 0.6, "agility": 1.3, "power": 0.7, "awareness": 1.0,
        "hands": 1.3, "kick_power": 0.4, "kick_accuracy": 0.4,
    },
    "Halfback": {
        "speed": 1.2, "stamina": 1.1, "kicking": 0.6, "lateral_skill": 1.2,
        "tackling": 0.7, "agility": 1.1, "power": 1.1, "awareness": 1.0,
        "hands": 1.0, "kick_power": 0.5, "kick_accuracy": 0.5,
    },
    "Wingback": {
        "speed": 1.3, "stamina": 1.0, "kicking": 0.6, "lateral_skill": 1.2,
        "tackling": 0.6, "agility": 1.2, "power": 0.8, "awareness": 0.9,
        "hands": 1.1, "kick_power": 0.4, "kick_accuracy": 0.4,
    },
    "Slotback": {
        "speed": 1.2, "stamina": 1.0, "kicking": 0.6, "lateral_skill": 1.3,
        "tackling": 0.6, "agility": 1.2, "power": 0.9, "awareness": 1.0,
        "hands": 1.1, "kick_power": 0.4, "kick_accuracy": 0.4,
    },
    "Offensive Line": {
        "speed": 0.7, "stamina": 1.2, "kicking": 0.5, "lateral_skill": 0.8,
        "tackling": 0.6, "agility": 0.7, "power": 1.1, "awareness": 0.9,
        "hands": 0.6, "kick_power": 0.3, "kick_accuracy": 0.3,
    },
    "Defensive Line": {
        "speed": 0.8, "stamina": 1.1, "kicking": 0.5, "lateral_skill": 0.8,
        "tackling": 1.0, "agility": 0.8, "power": 1.0, "awareness": 1.0,
        "hands": 0.6, "kick_power": 0.3, "kick_accuracy": 0.3,
    },
    # Kicking is a significant secondary skill for a Keeper since the
    # interception mark (December 2026): she may take the free kick herself.
    "Keeper": {
        "speed": 1.2, "stamina": 1.0, "kicking": 0.8, "lateral_skill": 1.0,
        "tackling": 1.3, "agility": 1.1, "power": 0.9, "awareness": 1.3,
        "hands": 0.9, "kick_power": 0.5, "kick_accuracy": 0.6,
    },
    "default": {
        "speed": 1.0, "stamina": 1.0, "kicking": 0.8, "lateral_skill": 1.0,
        "tackling": 1.0, "agility": 1.0, "power": 1.0, "awareness": 1.0,
        "hands": 1.0, "kick_power": 0.7, "kick_accuracy": 0.7,
    },
}


# Line play ratings in the position overall (engine/front_ratings.py).
# Football GM puts about 44 percent of a defensive lineman's overall on pass
# rushing and 44 on run stopping; here the line ratings take a bit over a
# third of a lineman's overall, next to the athletic ratings, and power and
# tackling (which also feed the composites) count less than before.
_FRONT_WEIGHTS: Dict[str, Dict[str, float]] = {
    "Defensive Line": {"pass_rush_technique": 1.4, "pass_rush_strength": 1.4, "run_stop": 2.4},
    "Offensive Line": {"pass_block": 2.6, "run_block": 2.6},
    "Keeper": {"run_stop": 0.5},
    "Halfback": {"pass_block": 0.3, "run_block": 0.3},
    "Viper": {"run_block": 0.2},
    "Wingback": {"run_block": 0.2},
    "Slotback": {"run_block": 0.2},
}


_OVERALL_ORDER = ("speed", "stamina", "kicking", "lateral_skill", "tackling", "agility",
                  "power", "awareness", "hands", "kick_power", "kick_accuracy")


def position_overall(position: str, ratings: Dict[str, float], front: Dict[str, float]) -> int:
    """The position weighted overall shared by PlayerCard, Recruit and the
    high school player, so a player reads the same number everywhere.
    ratings holds the eleven base ratings, front the line play ratings."""
    from .thirteen import PROFILES
    if position in PROFILES:
        raw = sum((ratings if attr in ratings else front)[attr] * weight
                  for attr, weight in PROFILES[position].items())
        return min(99, max(10, int(raw)))
    w = _get_position_weights(position)
    fw = _FRONT_WEIGHTS.get(position, {})
    raw = 0.0
    for attr in _OVERALL_ORDER:
        raw = raw + ratings[attr] * w[attr]
    for attr in sorted(fw):
        raw = raw + front[attr] * fw[attr]
    raw = raw / (sum(w.values()) + sum(fw.values()))
    return min(99, max(10, int(raw)))


def front_for(name: str, position: str, ratings: Dict[str, float]) -> Dict[str, int]:
    """Line play ratings for someone known only by name, position and base
    ratings (a recruit or a high school player), matching what her card will
    derive once she signs (the card starts with no archetype)."""
    return dict(_front_for(name, position, tuple(sorted(ratings.items()))))


@lru_cache(maxsize=65536)
def _front_for(name, position, items):
    from types import SimpleNamespace
    from engine.front_ratings import derive_front_ratings
    return tuple(derive_front_ratings(
        SimpleNamespace(name=name, position=position, archetype="none", **dict(items))).items())


def _front_kwargs(p) -> dict:
    from engine.front_ratings import front_kwargs
    return front_kwargs(p)


def _get_position_weights(position: str) -> Dict[str, float]:
    from .thirteen import PROFILES
    if position in PROFILES:
        return {attr: PROFILES[position].get(attr, 0.) for attr in _OVERALL_ORDER}
    if position in _POSITION_WEIGHTS:
        return _POSITION_WEIGHTS[position]
    return _POSITION_WEIGHTS["default"]


# ──────────────────────────────────────────────
# PLAYER CARD
# ──────────────────────────────────────────────

@dataclass
class PlayerCard:
    """
    Sports-reference style player profile.

    Contains full biographical data, all attribute ratings, dynasty info,
    and a complete career stats history.  Lives inside a save file.
    """

    # ── Identity ──
    player_id: str
    first_name: str
    last_name: str
    number: int
    position: str
    archetype: str

    # ── Bio ──
    nationality: str
    hometown_city: str
    hometown_state: str
    hometown_country: str
    high_school: str
    height: str        # "5-10"
    weight: int
    year: str          # Freshman / Sophomore / Junior / Senior

    # ── Attribute ratings (0-100) ──
    speed: int
    stamina: int
    agility: int
    power: int
    awareness: int
    hands: int
    kicking: int
    kick_power: int
    kick_accuracy: int
    lateral_skill: int
    tackling: int

    # ── Dynasty / scouting ──
    potential: int     # 1-5 stars
    development: str   # normal / quick / slow / late_bloomer

    # ── Redshirt tracking ──
    redshirt: bool = False
    redshirt_used: bool = False
    season_games_played: int = 0

    # ── Pro league fields (Optional — None for college players) ──
    age: Optional[int] = None
    pro_team: Optional[str] = None
    contract_years: Optional[int] = None
    contract_salary: Optional[int] = None
    pro_status: Optional[str] = None  # "active" | "free_agent" | "retired"

    # ── Career history ──
    career_seasons: List[SeasonStats] = field(default_factory=list)
    career_awards: List[Dict] = field(default_factory=list)
    current_team: str = ""

    # ── Academic / Mental ──
    field_intelligence: int = 50     # 25-95: on-field game IQ
    coachability: int = 50           # 25-95: responsiveness to coaching
    gpa: float = 3.0                 # 1.5-4.0: academic GPA
    sat_score: int = 1050            # 600-1600: VAT score
    academic_risk: str = "clear"     # "clear" | "ineligible"

    # ── Transfer tracking ──
    transfer_count: int = 0          # how many times this player has transferred
    loyalty: float = 0.5             # 0.0 = will transfer at any excuse, 1.0 = ride-or-die
    original_stars: int = 0          # star rating at recruitment (for bust/gem detection)
    work_rate: int = 0               # 0 = derive from stamina (older saves)
    # What she cares about besides money (engine/motivation.py). Empty on
    # older players: derived from her id the same way every time.
    motivation: Dict = field(default_factory=dict)
    # Every time she changed schools: {year, from, to, why, how, pick, pay}.
    moves: List[dict] = field(default_factory=list)

    # ── Line play ratings (engine/front_ratings.py; 0 = derive) ──
    pass_rush_technique: int = 0
    pass_rush_strength: int = 0
    run_stop: int = 0
    pass_block: int = 0
    run_block: int = 0

    def __post_init__(self):
        from engine.front_ratings import ensure_front_ratings
        ensure_front_ratings(self)
        from .thirteen import ARCHETYPES, archetype_for
        if self.position in ARCHETYPES and self.archetype in ("none", "", None):
            self.archetype = archetype_for(self.position, lambda stat: getattr(self, stat))

    # ── Computed ──
    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    @property
    def display_name(self) -> str:
        return f"{self.first_name[0]}. {self.last_name}"

    @property
    def overall(self) -> int:
        """Position-weighted overall rating (0-100)."""
        from engine.front_ratings import rating as _front, FRONT_ATTRS
        return position_overall(self.position, {a: getattr(self, a) for a in _OVERALL_ORDER},
                                {a: _front(self, a) for a in FRONT_ATTRS})

    @property
    def star_rating(self) -> str:
        return "★" * self.potential + "☆" * (5 - self.potential)

    # ── Career totals ──
    @property
    def career_games(self) -> int:
        return sum(s.games_played for s in self.career_seasons)

    @property
    def career_yards(self) -> int:
        return sum(s.total_yards for s in self.career_seasons)

    @property
    def career_touchdowns(self) -> int:
        return sum(s.touchdowns for s in self.career_seasons)

    @property
    def career_fumbles(self) -> int:
        return sum(s.fumbles for s in self.career_seasons)

    @property
    def career_kick_attempts(self) -> int:
        return sum(s.kick_attempts for s in self.career_seasons)

    @property
    def career_kick_makes(self) -> int:
        return sum(s.kick_makes for s in self.career_seasons)

    @property
    def career_kick_pct(self) -> float:
        return round(self.career_kick_makes / max(1, self.career_kick_attempts) * 100, 1)

    # ── Stat helpers ──
    def get_or_create_season(self, year: int, team: str) -> SeasonStats:
        """Return the SeasonStats for the given year, creating it if needed."""
        for s in self.career_seasons:
            if s.season_year == year and s.team == team:
                return s
        season = SeasonStats(season_year=year, team=team)
        self.career_seasons.append(season)
        return season

    def log_game(self, year: int, team: str, log: GameLog) -> None:
        """Add a game log entry to the correct season."""
        self.get_or_create_season(year, team).add_game(log)

    # ── Serialisation ──
    def to_dict(self) -> dict:
        return {
            "player_id": self.player_id,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "full_name": self.full_name,
            "number": self.number,
            "position": self.position,
            "archetype": self.archetype,
            "nationality": self.nationality,
            "hometown": {
                "city": self.hometown_city,
                "state": self.hometown_state,
                "country": self.hometown_country,
            },
            "high_school": self.high_school,
            "height": self.height,
            "weight": self.weight,
            "year": self.year,
            "ratings": {
                "overall": self.overall,
                "speed": self.speed,
                "stamina": self.stamina,
                "agility": self.agility,
                "power": self.power,
                "awareness": self.awareness,
                "hands": self.hands,
                "kicking": self.kicking,
                "kick_power": self.kick_power,
                "kick_accuracy": self.kick_accuracy,
                "lateral_skill": self.lateral_skill,
                "tackling": self.tackling,
                "work_rate": self.work_rate,
                "pass_rush_technique": self.pass_rush_technique,
                "pass_rush_strength": self.pass_rush_strength,
                "run_stop": self.run_stop,
                "pass_block": self.pass_block,
                "run_block": self.run_block,
            },
            "potential": self.potential,
            "star_rating": self.star_rating,
            "development": self.development,
            "redshirt": self.redshirt,
            "redshirt_used": self.redshirt_used,
            "season_games_played": self.season_games_played,
            "age": self.age,
            "pro_team": self.pro_team,
            "contract_years": self.contract_years,
            "contract_salary": self.contract_salary,
            "pro_status": self.pro_status,
            "current_team": self.current_team,
            "field_intelligence": self.field_intelligence,
            "coachability": self.coachability,
            "gpa": self.gpa,
            "sat_score": self.sat_score,
            "academic_risk": self.academic_risk,
            "transfer_count": self.transfer_count,
            "loyalty": self.loyalty,
            "original_stars": self.original_stars,
            "motivation": dict(getattr(self, "motivation", None) or {}),
            "moves": [dict(m) for m in (getattr(self, "moves", None) or [])],
            "career_totals": {
                "games": self.career_games,
                "yards": self.career_yards,
                "touchdowns": self.career_touchdowns,
                "fumbles": self.career_fumbles,
                "kick_attempts": self.career_kick_attempts,
                "kick_makes": self.career_kick_makes,
                "kick_pct": self.career_kick_pct,
            },
            "career_seasons": [s.to_dict() for s in self.career_seasons],
            "career_awards": self.career_awards,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "PlayerCard":
        hometown = d.get("hometown", {})
        ratings = d.get("ratings", {})
        seasons_raw = d.get("career_seasons", [])
        career = [SeasonStats.from_dict(s) for s in seasons_raw]
        return cls(
            player_id=d.get("player_id", ""),
            first_name=d.get("first_name", ""),
            last_name=d.get("last_name", ""),
            number=d.get("number", 0),
            position=_canonical_position(d.get("position", "")),
            archetype=d.get("archetype", "none"),
            nationality=d.get("nationality", "American"),
            hometown_city=hometown.get("city", ""),
            hometown_state=hometown.get("state", ""),
            hometown_country=hometown.get("country", "USA"),
            high_school=d.get("high_school", ""),
            height=d.get("height", "5-10"),
            weight=d.get("weight", 170),
            year=d.get("year", "Sophomore"),
            speed=ratings.get("speed", 75),
            stamina=ratings.get("stamina", 75),
            agility=ratings.get("agility", 75),
            power=ratings.get("power", 75),
            awareness=ratings.get("awareness", 75),
            hands=ratings.get("hands", 75),
            kicking=ratings.get("kicking", 75),
            kick_power=ratings.get("kick_power", 75),
            kick_accuracy=ratings.get("kick_accuracy", 75),
            lateral_skill=ratings.get("lateral_skill", 75),
            tackling=ratings.get("tackling", 75),
            work_rate=ratings.get("work_rate", 0),
            pass_rush_technique=ratings.get("pass_rush_technique", 0),
            pass_rush_strength=ratings.get("pass_rush_strength", 0),
            run_stop=ratings.get("run_stop", 0),
            pass_block=ratings.get("pass_block", 0),
            run_block=ratings.get("run_block", 0),
            potential=d.get("potential", 3),
            development=d.get("development", "normal"),
            redshirt=d.get("redshirt", False),
            redshirt_used=d.get("redshirt_used", False),
            season_games_played=d.get("season_games_played", 0),
            age=d.get("age"),
            pro_team=d.get("pro_team"),
            contract_years=d.get("contract_years"),
            contract_salary=d.get("contract_salary"),
            pro_status=d.get("pro_status"),
            career_seasons=career,
            career_awards=d.get("career_awards", []),
            current_team=d.get("current_team", ""),
            field_intelligence=d.get("field_intelligence", 50),
            coachability=d.get("coachability", 50),
            gpa=d.get("gpa", 3.0), sat_score=d.get("sat_score", 1050),
            academic_risk=d.get("academic_risk", "clear"),
            transfer_count=d.get("transfer_count", 0),
            loyalty=d.get("loyalty", 0.5),
            original_stars=d.get("original_stars", 0),
            motivation=dict(d.get("motivation") or {}),
            moves=[dict(m) for m in (d.get("moves") or [])],
        )

    def summary_line(self) -> str:
        """One-line description for a roster table."""
        return (
            f"#{self.number:>2} {self.full_name:<22} "
            f"{self.position:<15} {self.archetype:<18} "
            f"OVR {self.overall:>2} | "
            f"SPD {self.speed} STM {self.stamina} AGI {self.agility} "
            f"PWR {self.power} AWR {self.awareness} HND {self.hands} "
            f"KCK {self.kicking} TCK {self.tackling} | "
            f"{self.star_rating} pot | {self.nationality}"
        )


# ──────────────────────────────────────────────
# FACTORY: build a PlayerCard from a Player object
# ──────────────────────────────────────────────

def player_to_card(player, team_name: str = "") -> PlayerCard:
    """Convert a game_engine.Player to a PlayerCard for dynasty tracking."""
    parts = player.name.split()
    first = parts[0] if parts else player.name
    last = " ".join(parts[1:]) if len(parts) > 1 else player.name

    return PlayerCard(
        player_id=getattr(player, "player_id", ""),
        first_name=first,
        last_name=last,
        number=player.number,
        position=player.position,
        archetype=player.archetype,
        nationality=getattr(player, "nationality", "American"),
        hometown_city=getattr(player, "hometown_city", ""),
        hometown_state=getattr(player, "hometown_state", ""),
        hometown_country=getattr(player, "hometown_country", "USA"),
        high_school=getattr(player, "high_school", ""),
        height=getattr(player, "height", "5-10"),
        weight=getattr(player, "weight", 170),
        year=getattr(player, "year", "Sophomore"),
        speed=player.speed,
        stamina=player.stamina,
        agility=getattr(player, "agility", 75),
        power=getattr(player, "power", 75),
        awareness=getattr(player, "awareness", 75),
        hands=getattr(player, "hands", 75),
        kicking=player.kicking,
        kick_power=getattr(player, "kick_power", 75),
        kick_accuracy=getattr(player, "kick_accuracy", 75),
        lateral_skill=player.lateral_skill,
        tackling=player.tackling,
        potential=getattr(player, "potential", 3),
        development=getattr(player, "development", "normal"),
        redshirt=getattr(player, "redshirt", False),
        redshirt_used=getattr(player, "redshirt_used", False),
        season_games_played=getattr(player, "season_games_played", 0),
        current_team=team_name,
        field_intelligence=getattr(player, "field_intelligence", 50),
        coachability=getattr(player, "coachability", 50),
        gpa=getattr(player, "gpa", 3.0),
        sat_score=getattr(player, "sat_score", 1050),
        academic_risk=getattr(player, "academic_risk", "clear"),
        transfer_count=getattr(player, "transfer_count", 0),
        loyalty=getattr(player, "loyalty", 0.5),
        original_stars=getattr(player, "original_stars", 0),
        motivation=dict(getattr(player, "motivation", None) or {}),
        moves=[dict(m) for m in (getattr(player, "moves", None) or [])],
        career_seasons=[SeasonStats.from_dict(x) if isinstance(x, dict) else x
                        for x in getattr(player, "career_seasons", [])],
        career_awards=list(getattr(player, "career_awards", [])),
        work_rate=getattr(player, "work_rate", 0) or 0,
        **_front_kwargs(player),
    )


def _canonical_position(position):
    from .thirteen import canonical_position
    return canonical_position(position)


def card_to_player(card: PlayerCard) -> "Player":
    """Convert a PlayerCard back to a game_engine.Player for season simulation."""
    from engine.game_engine import Player
    player = Player(
        number=card.number,
        name=card.full_name,
        position=_canonical_position(card.position),
        speed=card.speed,
        stamina=card.stamina,
        kicking=card.kicking,
        lateral_skill=card.lateral_skill,
        tackling=card.tackling,
        agility=card.agility,
        power=card.power,
        awareness=card.awareness,
        hands=card.hands,
        kick_power=card.kick_power,
        kick_accuracy=card.kick_accuracy,
        player_id=card.player_id,
        nationality=card.nationality,
        hometown_city=card.hometown_city,
        hometown_state=card.hometown_state,
        hometown_country=card.hometown_country,
        high_school=card.high_school,
        height=card.height,
        weight=card.weight,
        year=card.year,
        potential=card.potential,
        development=card.development,
        redshirt=card.redshirt,
        redshirt_used=card.redshirt_used,
        archetype=card.archetype,
        work_rate=getattr(card, "work_rate", 0) or 0,
        **_front_kwargs(card),
    )
    for key in ("field_intelligence", "coachability", "gpa", "sat_score", "academic_risk",
                "transfer_count", "loyalty", "original_stars"):
        setattr(player, key, getattr(card, key))
    player.motivation = dict(getattr(card, "motivation", None) or {})
    player.moves = [dict(m) for m in (getattr(card, "moves", None) or [])]
    player.career_seasons = [s.to_dict() for s in card.career_seasons]
    player.career_awards = list(card.career_awards)
    return player


def game_result_to_log(player, opponent: str, week: int) -> GameLog:
    """Snapshot a Player's in-game counters into a GameLog after a game."""
    return GameLog(
        opponent=opponent,
        week=week,
        touches=player.game_touches,
        rushing_yards=player.game_rushing_yards,
        lateral_yards=player.game_lateral_yards,
        total_yards=player.game_yards,
        touchdowns=player.game_tds,
        fumbles=player.game_fumbles,
        laterals_thrown=player.game_laterals_thrown,
        kick_attempts=player.game_kick_attempts,
        kick_makes=player.game_kick_makes,
        pk_attempts=player.game_pk_attempts,
        pk_makes=player.game_pk_makes,
        dk_attempts=player.game_dk_attempts,
        dk_makes=player.game_dk_makes,
        coverage_snaps=player.game_coverage_snaps,
        kick_deflections=player.game_kick_deflections,
        keeper_tackles=player.game_keeper_tackles,
        keeper_bells=player.game_keeper_bells,
        points_allowed_in_coverage=player.game_points_allowed_in_coverage,
        completions_allowed_in_coverage=player.game_completions_allowed_in_coverage,
        return_yards=player.game_keeper_return_yards,
        tackles=player.game_tackles,
        tfl=player.game_tfl,
        sacks=player.game_sacks,
        hurries=player.game_hurries,
        st_tackles=player.game_st_tackles,
        rush_carries=getattr(player, 'game_rush_carries', 0),
        rushing_tds=getattr(player, 'game_rushing_tds', 0),
        lateral_receptions=getattr(player, 'game_lateral_receptions', 0),
        lateral_assists=getattr(player, 'game_lateral_assists', 0),
        lateral_tds=getattr(player, 'game_lateral_tds', 0),
        kick_passes_thrown=getattr(player, 'game_kick_passes_thrown', 0),
        kick_passes_completed=getattr(player, 'game_kick_passes_completed', 0),
        kick_pass_yards=getattr(player, 'game_kick_pass_passing_yards', 0),
        kick_pass_tds=getattr(player, 'game_kick_pass_tds', 0),
        kick_pass_receiving_yards=getattr(player, 'game_kick_pass_receiving_yards', 0),
        kick_pass_receiving_tds=getattr(player, 'game_kick_pass_receiving_tds', 0),
        kick_pass_interceptions=getattr(player, 'game_kick_pass_interceptions', 0),
        kick_pass_receptions=getattr(player, 'game_kick_pass_receptions', 0),
        kick_pass_ints=getattr(player, 'game_kick_pass_ints', 0),
        kick_returns=getattr(player, 'game_kick_returns', 0),
        kick_return_yards=getattr(player, 'game_kick_return_yards', 0),
        kick_return_tds=getattr(player, 'game_kick_return_tds', 0),
        punt_returns=getattr(player, 'game_punt_returns', 0),
        punt_return_yards=getattr(player, 'game_punt_return_yards', 0),
        punt_return_tds=getattr(player, 'game_punt_return_tds', 0),
        muffs=getattr(player, 'game_muffs', 0),
        blocks=getattr(player, 'game_blocks', 0),
        pancakes=getattr(player, 'game_pancakes', 0),
        offensive_snaps=getattr(player, 'game_offensive_snaps', 0),
        defensive_snaps=getattr(player, 'game_defensive_snaps', 0),
        wpa=round(getattr(player, 'game_wpa', 0.0), 2),
        plays_involved=getattr(player, 'game_plays_involved', 0),
    )
