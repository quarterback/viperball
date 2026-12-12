"""
High School League Engine — Season simulation, playoffs, and recruiting pipeline.

Hierarchy: Conference → Division (State) → Region → National
"""

from __future__ import annotations

from engine import front_ratings as _FR
import random
import math
from dataclasses import dataclass, field, asdict
from copy import deepcopy
import hashlib
from typing import Dict, List, Optional, Tuple

from engine.hs_league_data import (
    REGIONS, STATE_TO_REGION, STATES, HS_MASCOTS,
    HS_OFFENSE_STYLES, HS_OFFENSE_WEIGHTS, HS_DEFENSE_STYLES,
    HS_ROSTER_TEMPLATE, HS_STAT_RANGES, HS_YEAR_ORDER,
)


# ──────────────────────────────────────────────
# HS PLAYER
# ──────────────────────────────────────────────

@dataclass
class HSPlayer:
    """A high school player on a team roster."""
    name: str
    number: int
    position: str
    year: str  # Freshman / Sophomore / Junior / Senior
    speed: int = 30
    stamina: int = 30
    agility: int = 30
    power: int = 30
    awareness: int = 30
    hands: int = 30
    kicking: int = 30
    kick_power: int = 30
    kick_accuracy: int = 30
    lateral_skill: int = 30
    tackling: int = 30
    work_rate: int = 0
    # Ladder level of the college freshman she projects to (0 = unknown)
    level: int = 0
    # Hidden scouting fields
    potential: int = 3
    development: str = "normal"
    hometown: str = ""
    high_school: str = ""
    region: str = ""
    state: str = ""
    # Season stats (accumulated during HS season sim)
    season_yards: int = 0
    season_tds: int = 0
    season_tackles: int = 0
    season_kicks_made: int = 0
    season_games: int = 0
    player_id: str = ""

    @property
    def overall(self) -> int:
        # Identical position-weighted rating used by Recruit and PlayerCard
        # (engine/player_card.position_overall), line play ratings included.
        from engine.player_card import position_overall, front_for, _OVERALL_ORDER
        ratings = {a: getattr(self, a) for a in _OVERALL_ORDER}
        return position_overall(self.position, ratings, front_for(self.name, self.position, ratings))


# ──────────────────────────────────────────────
# HS TEAM
# ──────────────────────────────────────────────

@dataclass
class HSTeam:
    """A high school team."""
    school_name: str
    mascot: str
    state: str
    conference: str
    offense_style: str = "balanced"
    defense_style: str = "zone"
    players: List[HSPlayer] = field(default_factory=list)
    prestige: int = 50
    wins: int = 0
    losses: int = 0
    points_for: float = 0
    points_against: float = 0
    conf_champ: bool = False
    state_champ: bool = False
    region_champ: bool = False
    national_champ: bool = False

    @property
    def key(self) -> str:
        return f"{self.school_name}_{self.state}"

    @property
    def name(self) -> str:
        return self.school_name

    @property
    def record(self) -> str:
        return f"{self.wins}-{self.losses}"

    @property
    def strength(self) -> float:
        if not self.players:
            return 30.0
        return sum(p.overall for p in self.players) / len(self.players)

    @property
    def kicking_strength(self) -> float:
        kickers = [p.kicking for p in self.players if p.position == "Zeroback"]
        return sum(kickers) / max(1, len(kickers)) if kickers else 40.0

    @property
    def seniors(self) -> List[HSPlayer]:
        return [p for p in self.players if p.year == "Senior"]


# ──────────────────────────────────────────────
# HS GAME RESULT
# ──────────────────────────────────────────────

@dataclass
class HSGameResult:
    home: str
    away: str
    home_score: float
    away_score: float
    week: int = 0
    playoff_round: str = ""
    home_key: str = ""
    away_key: str = ""

    @property
    def winner_key(self) -> str:
        return self.home_key if self.home_score > self.away_score else self.away_key

    @property
    def winner(self) -> str:
        return self.home if self.home_score > self.away_score else self.away

    @property
    def loser(self) -> str:
        return self.away if self.home_score > self.away_score else self.home


# ──────────────────────────────────────────────
# TEAM GENERATION
# ──────────────────────────────────────────────

def _generate_hs_player(
    position: str, year: str, state: str, school_name: str,
    rng: random.Random,
) -> HSPlayer:
    """Generate a single HS player with year-appropriate stats."""
    from engine.recruiting import _STAR_DISTRIBUTION, _DEV_BY_STARS, _generate_recruit_name
    from scripts.generate_names import STATE_TO_REGION

    region = STATE_TO_REGION.get(state, 'midwest')
    first, last = _generate_recruit_name(region, rng)
    # Level from the league talent ladder: the college freshman she will
    # become.  Younger players sit further below it (talent.HS_YEAR_GAP).
    from engine.talent import COLLEGE_YEAR_MOD, HS_YEAR_GAP, roll_level, roll_stats, stars_for_level
    level = roll_level(rng)
    _s = roll_stats(level, position, rng,
                    year_mod=COLLEGE_YEAR_MOD["Freshman"] - HS_YEAR_GAP.get(year, 2))
    speed, stamina, agility = _s["speed"], _s["stamina"], _s["agility"]
    power, awareness, hands = _s["power"], _s["awareness"], _s["hands"]
    kicking, kick_power, kick_accuracy = _s["kicking"], _s["kick_power"], _s["kick_accuracy"]
    lateral_skill, tackling = _s["lateral_skill"], _s["tackling"]

    # Stars and dev trait
    stars = stars_for_level(level)
    potential = rng.randint(max(1, stars - 1), min(5, stars + 1))
    dev_options, dev_weights = zip(*_DEV_BY_STARS[stars])
    dev = rng.choices(dev_options, weights=dev_weights, k=1)[0]

    region = STATE_TO_REGION.get(state, "midwest")
    number = rng.randint(1, 99)

    return HSPlayer(
        name=f"{first} {last}", number=number, position=position,
        year=year, speed=speed, stamina=stamina, agility=agility,
        power=power, awareness=awareness, hands=hands,
        kicking=kicking, kick_power=kick_power, kick_accuracy=kick_accuracy,
        lateral_skill=lateral_skill, tackling=tackling,
        work_rate=_s["work_rate"], level=level,
        potential=potential, development=dev,
        hometown=f"{school_name.split()[0]}, {state}",
        high_school=school_name, region=region, state=state,
    )


def generate_hs_team(
    school_name: str, state: str, conference: str,
    rng: random.Random,
) -> HSTeam:
    """Generate a full high school roster across four class years."""
    mascot = rng.choice(HS_MASCOTS)
    offense = rng.choices(HS_OFFENSE_STYLES, weights=HS_OFFENSE_WEIGHTS)[0]
    defense = rng.choice(HS_DEFENSE_STYLES)
    prestige = rng.randint(25, 80)

    years = ["Freshman"] * 6 + ["Sophomore"] * 6 + ["Junior"] * 6 + ["Senior"] * 6
    rng.shuffle(years)

    players = []
    for i, pos in enumerate(HS_ROSTER_TEMPLATE):
        yr = years[i] if i < len(years) else rng.choice(HS_YEAR_ORDER)
        p = _generate_hs_player(pos, yr, state, school_name, rng)
        used = {other.number for other in players}
        if p.number in used:
            p.number = next(n for n in range(1, 100) if n not in used)
        players.append(p)

    return HSTeam(
        school_name=school_name, mascot=mascot, state=state,
        conference=conference, offense_style=offense,
        defense_style=defense, players=players, prestige=prestige,
    )


# ──────────────────────────────────────────────
# HS LEAGUE
# ──────────────────────────────────────────────

@dataclass
class HSLeague:
    """The full high school league across all states."""
    year: int
    teams: Dict[str, HSTeam] = field(default_factory=dict)
    schedule: List[HSGameResult] = field(default_factory=list)
    conf_champions: Dict[str, str] = field(default_factory=dict)
    state_champions: Dict[str, str] = field(default_factory=dict)
    region_champions: Dict[str, str] = field(default_factory=dict)
    national_champion: str = ""
    state_champion_keys: Dict[str, str] = field(default_factory=dict)
    region_champion_keys: Dict[str, str] = field(default_factory=dict)
    national_champion_key: str = ""

    def save_state(self) -> dict:
        return asdict(self)

    @classmethod
    def from_save_state(cls, data: dict):
        return cls(**{**data, "teams": {k: HSTeam(**{**t,
            "players": [HSPlayer(**p) for p in t["players"]]})
            for k,t in data["teams"].items()},
            "schedule": [HSGameResult(**g) for g in data["schedule"]]})

    @property
    def all_seniors(self) -> List[HSPlayer]:
        seniors = []
        for team in self.teams.values():
            seniors.extend(team.seniors)
        return seniors

    def get_teams_by_state(self, state: str) -> List[HSTeam]:
        return [t for t in self.teams.values() if t.state == state]

    def get_teams_by_conference(self, conf: str) -> List[HSTeam]:
        return [t for t in self.teams.values() if t.conference == conf]

    def get_teams_by_region(self, region: str) -> List[HSTeam]:
        states = REGIONS.get(region, [])
        return [t for t in self.teams.values() if t.state in states]


# ──────────────────────────────────────────────
# LEAGUE CREATION
# ──────────────────────────────────────────────

def hs_player_id(school_key: str, entry_year: int, slot: int) -> str:
    digest = hashlib.sha256(f"{school_key}:{entry_year}:{slot}".encode()).hexdigest()[:24]
    return f"HSR-{entry_year}-{digest}"


def create_hs_league(year: int, rng: Optional[random.Random] = None) -> HSLeague:
    """Create the full HS league from all states/conferences."""
    if rng is None:
        rng = random.Random(year)

    league = HSLeague(year=year)

    for state_code, state_data in STATES.items():
        for conf_name, schools in state_data["conferences"].items():
            for school_name in schools:
                key = f"{school_name}_{state_code}"
                team = generate_hs_team(school_name, state_code, conf_name, rng)
                for index, player in enumerate(team.players):
                    player.player_id = hs_player_id(key, year - HS_YEAR_ORDER.index(player.year), index)
                league.teams[key] = team

    return league


# ──────────────────────────────────────────────
# FAST SIM (ultra-light HS game simulation)
# ──────────────────────────────────────────────

# Team strength for the season being simulated. Ratings don't change during
# a season, so simulate_hs_season works each team out once instead of on
# every game (about 14,000 games' worth of overall ratings).
_STRENGTH_CACHE: Optional[Dict[int, float]] = None


def _hs_team_strength(team: HSTeam) -> float:
    cache = _STRENGTH_CACHE
    if cache is not None:
        hit = cache.get(id(team))
        if hit is None:
            hit = cache[id(team)] = _hs_team_strength_uncached(team)
        return hit
    return _hs_team_strength_uncached(team)


def _hs_team_strength_uncached(team: HSTeam) -> float:
    if not team.players:
        return 30.0
    avail = [p for p in team.players if p.year in ("Junior", "Senior")]
    if len(avail) < 5:
        avail = team.players
    n = len(avail)
    avg_ovr = sum(p.overall for p in avail) / n
    return min(85, max(15, avg_ovr * 0.7 + team.prestige * 0.3))


def _hs_fast_sim(
    home: HSTeam, away: HSTeam, rng: random.Random,
    week: int = 0, playoff_round: str = "",
) -> HSGameResult:
    """Ultra-fast HS game sim. Returns score + accumulates player stats."""
    home_str = _hs_team_strength(home)
    away_str = _hs_team_strength(away)

    diff = home_str - away_str + 2.0  # slight home advantage
    home_wp = 1.0 / (1.0 + math.exp(-diff / 10.0))
    home_wp = max(0.08, min(0.92, home_wp))

    # Scores fitted to the full engine on HS rosters (240 games): 47 points a
    # team, 0.19 points per point of strength edge, spread 15.  The old model
    # (22 points, spread 8) gave 16 points a team while the engine title games
    # gave 49.
    base_pts = 47.0
    home_pts = max(0, base_pts + (home_str - away_str) * 0.19 + rng.gauss(0, 15))
    away_pts = max(0, base_pts + (away_str - home_str) * 0.19 + rng.gauss(0, 15))

    # Snap to viperball scoring increments
    home_score = max(0, round(home_pts * 2) / 2)
    away_score = max(0, round(away_pts * 2) / 2)

    # Ensure no ties
    if home_score == away_score:
        if rng.random() < home_wp:
            home_score += 9  # OT touchdown
        else:
            away_score += 9

    # The fast schedule model projects production for the same positions
    # the full engine uses in title games.
    from engine.thirteen import DEFENSE, FLEX, UPBACK, UPBACK_SHARE
    for team in (home, away):
        style = _HS_OFFENSE_TO_ENGINE.get(team.offense_style, team.offense_style)
        flex_pool = [p for p in team.players if p.position in FLEX]
        weights = [p.overall * (UPBACK_SHARE.get(style, .5) if p.position == UPBACK
                               else 1 - UPBACK_SHARE.get(style, .5)) for p in flex_pool]
        flex = rng.choices(flex_pool, weights=weights, k=1)[0] if flex_pool else None
        for p in team.players:
            p.season_games += 1
            if p is flex or p.position in ("Viper", "Halfback", "Wingback", "Slotback", "Zeroback"):
                p.season_yards += rng.randint(5, int(15 + p.speed * 0.3))
                if rng.random() < 0.15 + p.overall * 0.002:
                    p.season_tds += 1
            if p.position in ("Keeper", "Defensive Line", "Offensive Line", *DEFENSE):
                p.season_tackles += rng.randint(1, int(3 + p.tackling * 0.1))
            if p.position == "Zeroback" and rng.random() < 0.3:
                p.season_kicks_made += 1

    # Update team records
    if home_score > away_score:
        home.wins += 1
        away.losses += 1
    else:
        away.wins += 1
        home.losses += 1
    home.points_for += home_score
    home.points_against += away_score
    away.points_for += away_score
    away.points_against += home_score

    return HSGameResult(
        home=home.name, away=away.name,
        home_score=home_score, away_score=away_score,
        week=week, playoff_round=playoff_round, home_key=home.key, away_key=away.key,
    )


# Title games run on the full game engine; earlier rounds and the regular
# season (about 7,000 games a year) use the quick model above, which would
# take about 17 minutes a dynasty offseason on the full engine.
HS_ENGINE_ROUNDS = {"state_final", "regional", "national_round", "national_semi", "national_final"}

_HS_OFFENSE_TO_ENGINE = {"triple_option": "ground_control", "smashmouth": "ground_control",
                         "tempo": "lateral_spread"}
_HS_DEFENSE_TO_ENGINE = {"zone": "drift", "man_press": "lockdown", "blitz_heavy": "blitz_pack"}


def _hs_engine_team(team: HSTeam):
    from engine.game_engine import Player, Team
    players = []
    for p in team.players:
        players.append(Player(
            number=p.number, name=p.name, position=p.position, player_id=p.player_id,
            speed=p.speed, stamina=p.stamina, kicking=p.kicking,
            lateral_skill=p.lateral_skill, tackling=p.tackling,
            agility=p.agility, power=p.power, awareness=p.awareness, hands=p.hands,
            kick_power=p.kick_power, kick_accuracy=p.kick_accuracy,
            year=p.year, potential=p.potential, development=p.development,
            work_rate=getattr(p, "work_rate", 0) or 0,
            **_FR.front_kwargs(p),
        ))
    n = max(1, len(players))
    avg = lambda attr: int(round(sum(getattr(p, attr) for p in players) / n))
    return Team(
        name=team.name, abbreviation=team.school_name[:4].upper(), mascot=team.mascot,
        players=players, avg_speed=avg("speed"), avg_stamina=avg("stamina"),
        kicking_strength=avg("kicking"), lateral_proficiency=avg("lateral_skill"),
        defensive_strength=avg("tackling"),
        offense_style=_HS_OFFENSE_TO_ENGINE.get(team.offense_style, team.offense_style),
        defense_style=_HS_DEFENSE_TO_ENGINE.get(team.defense_style, team.defense_style),
        state=team.state, prestige=team.prestige,
    )


def _hs_engine_game(home: HSTeam, away: HSTeam, rng: random.Random,
                    week: int = 0, playoff_round: str = "") -> HSGameResult:
    """A title game on the full engine, with the same bookkeeping as the quick model."""
    from engine.game_engine import ViperballEngine
    from engine.weather import weather_for_team
    home_eng = _hs_engine_team(home)
    # Title games fall at the end of the season, at the higher seed's field.
    wx = weather_for_team(home_eng, week=max(week, 14), total_weeks=18,
                          league="high_school", rng=rng)
    result = ViperballEngine(home_eng, _hs_engine_team(away),
                             seed=rng.randint(1, 1_000_000), is_playoff=True, weather=wx,
                             officiating_level="high_school").simulate_game()
    home_score = result["final_score"]["home"]["score"]
    away_score = result["final_score"]["away"]["score"]
    if home_score == away_score:  # overtime cap reached: decide on a final kick
        if rng.random() < 0.5:
            home_score += 5
        else:
            away_score += 5
    for team, side in ((home, "home"), (away, "away")):
        by_id = {ps.get("player_id"): ps for ps in result.get("player_stats", {}).get(side, [])}
        for p in team.players:
            p.season_games += 1
            ps = by_id.get(p.player_id)
            if not ps:
                continue
            p.season_yards += int(ps.get("yards", 0) or 0)
            p.season_tds += int(ps.get("tds", 0) or 0)
            p.season_tackles += int(ps.get("tackles", 0) or 0)
            p.season_kicks_made += int(ps.get("dk_made", 0) or 0) + int(ps.get("pk_made", 0) or 0)
    if home_score > away_score:
        home.wins += 1
        away.losses += 1
    else:
        away.wins += 1
        home.losses += 1
    home.points_for += home_score
    home.points_against += away_score
    away.points_for += away_score
    away.points_against += home_score
    return HSGameResult(home=home.name, away=away.name, home_score=home_score,
                        away_score=away_score, week=week, playoff_round=playoff_round,
                        home_key=home.key, away_key=away.key)


def _hs_game(home: HSTeam, away: HSTeam, rng: random.Random,
             week: int = 0, playoff_round: str = "",
             engine_rounds: Optional[set] = None) -> HSGameResult:
    rounds = HS_ENGINE_ROUNDS if engine_rounds is None else engine_rounds
    if playoff_round in rounds:
        return _hs_engine_game(home, away, rng, week=week, playoff_round=playoff_round)
    return _hs_fast_sim(home, away, rng, week=week, playoff_round=playoff_round)


# ──────────────────────────────────────────────
# SCHEDULE + SEASON SIM
# ──────────────────────────────────────────────

def _round_robin_pairs(teams: List[str]) -> List[Tuple[str, str]]:
    """Generate round-robin matchups."""
    n = len(teams)
    if n < 2:
        return []
    if n % 2 == 1:
        teams = teams + ["BYE"]
        n += 1
    pairs = []
    ts = list(teams)
    for r in range(n - 1):
        for i in range(n // 2):
            a, b = ts[i], ts[n - 1 - i]
            if a != "BYE" and b != "BYE":
                pairs.append((a, b))
        ts.insert(1, ts.pop())
    return pairs


def simulate_hs_season(league: HSLeague, rng: Optional[random.Random] = None,
                       engine_rounds: Optional[set] = None) -> HSLeague:
    """Run a full HS season: conference play → state → regional → national.

    Title rounds run on the full engine (HS_ENGINE_ROUNDS) unless
    engine_rounds says otherwise. The dynasty passes an empty set for every
    season, backstory and live: 101 title games took about 33 seconds on the
    full engine, and made Advance to offseason take minutes."""
    global _STRENGTH_CACHE
    outer = _STRENGTH_CACHE
    _STRENGTH_CACHE = {}
    try:
        return _simulate_hs_season(league, rng, engine_rounds)
    finally:
        _STRENGTH_CACHE = outer


def _simulate_hs_season(league: HSLeague, rng: Optional[random.Random],
                        engine_rounds: Optional[set]) -> HSLeague:
    if rng is None:
        rng = random.Random(league.year)

    team_lookup = {t.key: t for t in league.teams.values()}

    # ── 1. Conference regular season (round-robin) ──
    week = 1
    all_conferences = set()
    for t in league.teams.values():
        all_conferences.add((t.state, t.conference))

    for state_code, conf_name in sorted(all_conferences):
        conf_teams = [t for t in league.teams.values()
                      if t.state == state_code and t.conference == conf_name]
        names = [t.key for t in conf_teams]
        pairs = _round_robin_pairs(names)

        for i, (h, a) in enumerate(pairs):
            ht, at = team_lookup[h], team_lookup[a]
            result = _hs_game(ht, at, rng, engine_rounds=engine_rounds, week=week + i // (len(names) // 2))
            league.schedule.append(result)

    # ── 2. Conference championships (top 2 teams by wins) ──
    week = 100
    for state_code, conf_name in sorted(all_conferences):
        conf_teams = [t for t in league.teams.values()
                      if t.state == state_code and t.conference == conf_name]
        conf_teams.sort(key=lambda t: (-t.wins, -t.points_for))
        if len(conf_teams) >= 2:
            t1, t2 = conf_teams[0], conf_teams[1]
            result = _hs_game(t1, t2, rng, engine_rounds=engine_rounds, week=week, playoff_round="conf_final")
            league.schedule.append(result)
            champ = team_lookup[result.winner_key]
            champ.conf_champ = True
            league.conf_champions[f"{state_code}_{conf_name}"] = result.winner

    # ── 3. State/Division championships ──
    week = 200
    for state_code in STATES:
        state_teams = league.get_teams_by_state(state_code)
        if not state_teams:
            continue
        # Top 4 by record, bracket semifinal → final
        state_teams.sort(key=lambda t: (-t.wins, -t.points_for))
        bracket = state_teams[:min(4, len(state_teams))]
        if len(bracket) >= 4:
            r1 = _hs_game(bracket[0], bracket[3], rng, engine_rounds=engine_rounds, week=week, playoff_round="state_semi")
            r2 = _hs_game(bracket[1], bracket[2], rng, engine_rounds=engine_rounds, week=week, playoff_round="state_semi")
            league.schedule.extend([r1, r2])
            f1, f2 = team_lookup[r1.winner_key], team_lookup[r2.winner_key]
            final = _hs_game(f1, f2, rng, engine_rounds=engine_rounds, week=week + 1, playoff_round="state_final")
            league.schedule.append(final)
        elif len(bracket) >= 2:
            final = _hs_game(bracket[0], bracket[1], rng, engine_rounds=engine_rounds, week=week + 1, playoff_round="state_final")
            league.schedule.append(final)
        else:
            continue
        champ = team_lookup[final.winner_key]
        champ.state_champ = True
        league.state_champions[state_code] = final.winner
        league.state_champion_keys[state_code] = final.winner_key

    # ── 4. Regional championships ──
    week = 300
    for region_name, region_states in REGIONS.items():
        # State champs from this region compete
        regional_contenders = []
        for st in region_states:
            champ_name = league.state_champion_keys.get(st)
            if champ_name and champ_name in team_lookup:
                regional_contenders.append(team_lookup[champ_name])

        if len(regional_contenders) < 2:
            if regional_contenders:
                regional_contenders[0].region_champ = True
                league.region_champions[region_name] = regional_contenders[0].name
                league.region_champion_keys[region_name] = regional_contenders[0].key
            continue

        # Seed by record, run single-elim bracket
        regional_contenders.sort(key=lambda t: (-t.wins, -t.points_for))
        # Pad to power of 2 if needed by giving byes to top seeds
        while len(regional_contenders) > 1:
            next_round = []
            for i in range(0, len(regional_contenders) - 1, 2):
                t1, t2 = regional_contenders[i], regional_contenders[i + 1]
                result = _hs_game(t1, t2, rng, engine_rounds=engine_rounds, week=week, playoff_round="regional")
                league.schedule.append(result)
                next_round.append(team_lookup[result.winner_key])
            if len(regional_contenders) % 2 == 1:
                next_round.append(regional_contenders[-1])
            regional_contenders = next_round
            week += 1

        champ = regional_contenders[0]
        champ.region_champ = True
        league.region_champions[region_name] = champ.name
        league.region_champion_keys[region_name] = champ.key

    # ── 5. National championship bracket ──
    week = 400
    national_contenders = []
    for region_name, champ_name in league.region_champion_keys.items():
        if champ_name in team_lookup:
            national_contenders.append(team_lookup[champ_name])

    if len(national_contenders) >= 2:
        national_contenders.sort(key=lambda t: (-t.wins, -t.points_for))
        while len(national_contenders) > 1:
            next_round = []
            for i in range(0, len(national_contenders) - 1, 2):
                t1, t2 = national_contenders[i], national_contenders[i + 1]
                rd = ("national_final" if len(national_contenders) == 2 else
                      "national_semi" if len(national_contenders) <= 4 else "national_round")
                result = _hs_game(t1, t2, rng, engine_rounds=engine_rounds, week=week, playoff_round=rd)
                league.schedule.append(result)
                next_round.append(team_lookup[result.winner_key])
            if len(national_contenders) % 2 == 1:
                next_round.append(national_contenders[-1])
            national_contenders = next_round
            week += 1

        champ = national_contenders[0]
        champ.national_champ = True
        league.national_champion = champ.name
        league.national_champion_key = champ.key

    return league


# ──────────────────────────────────────────────
# HS → COLLEGE RECRUITING PIPELINE
# ──────────────────────────────────────────────

def hs_player_to_recruit(player: HSPlayer, team: HSTeam):
    """One authoritative competition player, one persistent recruit ID."""
    from engine.recruiting import generate_single_recruit
    from engine.talent import stars_for_level, STAT_KEYS
    if not player.player_id:
        raise ValueError("High school player is missing her persistent identity")
    first, _, last = player.name.partition(" ")
    base_stars = stars_for_level(player.level) if player.level else player.potential
    performance = int(player.season_tds >= 8) + int(player.season_yards >= 500) + int(team.state_champ)
    stars = min(5, max(1, base_stars + int(player.year == "Senior" and performance >= 2)))
    # Reuse the recruit generator's existing academic, biographical and
    # decision-preference model, seeded by the actual player's identity.
    # Its synthetic physical attributes and identity are never retained.
    recruit = generate_single_recruit(player.player_id, position=player.position,
        stars=stars, region=player.region, rng=random.Random(f"hs-bio:{player.player_id}"))
    recruit.first_name, recruit.last_name = first, last or first
    recruit.hometown, recruit.high_school = player.hometown, team.school_name
    recruit.true_potential, recruit.true_development = player.potential, player.development
    recruit.true_work_rate = player.work_rate
    for attr in STAT_KEYS:
        setattr(recruit, "true_"+attr, getattr(player,attr))
    return recruit


def graduating_class_to_recruits(league: HSLeague):
    """All senior competition players, with their original identities."""
    recruits = [hs_player_to_recruit(p, t) for t in league.teams.values()
                for p in t.seniors]
    return sorted(recruits, key=lambda r: (-r.stars, -r.true_overall, r.recruit_id))


# ──────────────────────────────────────────────
# OFFSEASON: ADVANCE HS PLAYERS
# ──────────────────────────────────────────────

def advance_hs_league(
    league: HSLeague, new_year: int, rng: Optional[random.Random] = None,
) -> HSLeague:
    """Advance the HS league by one year.

    - Seniors graduate (removed — fed to college recruiting)
    - Juniors → Seniors, Sophomores → Juniors, Freshmen → Sophomores
    - New Freshmen generated to fill rosters
    - Team records reset
    - Player stats reset
    - Development applied to returning players
    """
    if rng is None:
        rng = random.Random(new_year)

    new_league = HSLeague(year=new_year)

    for key, team in league.teams.items():
        # Remove seniors, advance years
        returning = []
        for p in team.players:
            if p.year == "Senior":
                continue  # graduated
            p = deepcopy(p)
            idx = HS_YEAR_ORDER.index(p.year)
            p.year = HS_YEAR_ORDER[idx + 1]
            # Apply development
            _apply_hs_player_development(p, rng)
            # Reset season stats
            p.season_yards = 0
            p.season_tds = 0
            p.season_tackles = 0
            p.season_kicks_made = 0
            p.season_games = 0
            returning.append(p)

        # Fill roster with new freshmen
        slots_needed = len(HS_ROSTER_TEMPLATE) - len(returning)
        current_pos = {}
        for p in returning:
            current_pos[p.position] = current_pos.get(p.position, 0) + 1

        template_counts = {}
        for pos in HS_ROSTER_TEMPLATE:
            template_counts[pos] = template_counts.get(pos, 0) + 1

        fill_positions = []
        for pos, target in template_counts.items():
            deficit = target - current_pos.get(pos, 0)
            fill_positions.extend([pos] * max(0, deficit))
        while len(fill_positions) < slots_needed:
            fill_positions.append(rng.choice(HS_ROSTER_TEMPLATE))

        for index, pos in enumerate(fill_positions[:slots_needed]):
            p = _generate_hs_player(pos, "Freshman", team.state, team.school_name, rng)
            p.player_id = hs_player_id(key, new_year, index)
            used = {other.number for other in returning}
            if p.number in used:
                p.number = next(n for n in range(1, 100) if n not in used)
            returning.append(p)

        # Reset team record
        new_team = HSTeam(
            school_name=team.school_name, mascot=team.mascot,
            state=team.state, conference=team.conference,
            offense_style=team.offense_style, defense_style=team.defense_style,
            players=returning, prestige=team.prestige,
        )
        new_league.teams[key] = new_team

    return new_league


def _apply_hs_player_development(player: HSPlayer, rng: random.Random):
    """Apply one year of HS development to a player."""
    dev = player.development
    year = player.year

    # Base gain range by dev trait.  A normal player gains about 2 a year,
    # the gap between high school classes in talent.HS_YEAR_GAP.
    if dev == "quick":
        lo, hi = 1, 5
    elif dev == "late_bloomer":
        lo, hi = (0, 2) if year in ("Sophomore", "Junior") else (2, 6)
    elif dev == "bust":
        lo, hi = -2, 1
    elif dev == "slow":
        lo, hi = 0, 2
    else:  # normal
        lo, hi = 0, 4

    for attr in ("speed", "stamina", "agility", "power", "awareness",
                 "hands", "kicking", "kick_power", "kick_accuracy",
                 "lateral_skill", "tackling"):
        delta = rng.randint(lo, hi)
        old = getattr(player, attr)
        setattr(player, attr, max(10, min(96, old + delta)))


# ──────────────────────────────────────────────
# LEAGUE SUMMARY (for UI / debug)
# ──────────────────────────────────────────────

def league_summary(league: HSLeague) -> dict:
    """Summary stats for display."""
    total_teams = len(league.teams)
    states = set(t.state for t in league.teams.values())
    conferences = set(t.conference for t in league.teams.values())
    total_players = sum(len(t.players) for t in league.teams.values())
    total_seniors = len(league.all_seniors)

    return {
        "year": league.year,
        "total_teams": total_teams,
        "states": len(states),
        "conferences": len(conferences),
        "total_players": total_players,
        "graduating_seniors": total_seniors,
        "games_played": len(league.schedule),
        "state_champions": dict(league.state_champions),
        "region_champions": dict(league.region_champions),
        "national_champion": league.national_champion,
    }
