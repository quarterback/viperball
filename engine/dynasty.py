"""
Dynasty Mode for Viperball

Complete multi-season career mode with:
- Coach profile and career tracking
- Historical records (team, player, conference)
- Award history (who won what in each year)
- Conference management
- Record books (single-season, career, all-time)
- Hall of Fame
"""

import json
import random
from typing import List, Dict, Optional
from dataclasses import dataclass, field, asdict
from pathlib import Path
from collections import defaultdict

from engine.season import (
    Season, TeamRecord, Game, load_teams_from_directory, create_season,
    is_buy_game, BUY_GAME_NIL_BONUS, history_season,
)
from engine.awards import SeasonHonors, compute_season_awards
from engine.injuries import InjuryTracker
from engine.development import apply_team_development, apply_redshirt_decisions, get_preseason_breakout_candidates, DevelopmentReport
from engine.ai_coach import auto_assign_all_teams
from engine.player_card import PlayerCard, player_to_card
from engine.player_career_tracker import PlayerCareerTracker
from engine.recruiting import (
    generate_recruit_class,
    RecruitingBoard,
    Recruit,
    run_full_recruiting_cycle,
    auto_recruit_team,
    simulate_recruit_decisions,
    commissioner_force_sign,
    _region_to_nationality,
    recruit_country,
    _REGIONS,
)
from engine.transfer_portal import (
    TransferPortal,
    PortalEntry,
    populate_portal,
    auto_portal_offers,
)
from engine.nil_system import (
    NILProgram,
    NILDeal,
    auto_nil_program,
    generate_nil_budget,
    compute_team_prestige,
    estimate_market_tier,
    assess_retention_risks,
    RetentionRisk,
)
from engine.stable_hash import stable_hash


# ========================================
# PLAYER CAREER STATS
# ========================================

@dataclass
class PlayerCareerStats:
    """Career statistics for a single player"""
    player_name: str
    team_name: str
    position: str

    # Career totals
    games_played: int = 0
    total_points_scored: float = 0.0
    total_yards_gained: int = 0
    total_laterals: int = 0
    total_fumbles: int = 0
    total_touchdowns: int = 0

    # Season-by-season breakdown
    seasons: List[int] = field(default_factory=list)  # List of years played

    @property
    def points_per_game(self) -> float:
        return self.total_points_scored / max(1, self.games_played)

    @property
    def yards_per_game(self) -> float:
        return self.total_yards_gained / max(1, self.games_played)


# ========================================
# TEAM HISTORICAL RECORDS
# ========================================

@dataclass
class TeamHistory:
    """All-time history for a single team"""
    team_name: str

    # All-time record
    total_wins: int = 0
    total_losses: int = 0
    total_championships: int = 0
    total_playoff_appearances: int = 0
    total_bowl_appearances: int = 0
    total_bowl_wins: int = 0

    # Points
    total_points_for: float = 0.0
    total_points_against: float = 0.0

    # Season-by-season records
    season_records: Dict[int, Dict] = field(default_factory=dict)  # year -> {wins, losses, points_for, etc.}

    # Best seasons
    best_season_wins: int = 0
    best_season_year: Optional[int] = None

    # Championships & postseason milestones
    championship_years: List[int] = field(default_factory=list)
    finalist_years: List[int] = field(default_factory=list)
    final_four_years: List[int] = field(default_factory=list)
    sweet_16_years: List[int] = field(default_factory=list)
    conference_title_years: List[int] = field(default_factory=list)

    @property
    def win_percentage(self) -> float:
        total_games = self.total_wins + self.total_losses
        return self.total_wins / total_games if total_games > 0 else 0.0

    @property
    def points_per_game(self) -> float:
        total_games = self.total_wins + self.total_losses
        return self.total_points_for / total_games if total_games > 0 else 0.0


# ========================================
# SEASON AWARDS
# ========================================

@dataclass
class SeasonAwards:
    """Awards for a single season"""
    year: int

    # Team awards
    champion: str
    best_record: str
    highest_scoring: str
    best_defense: str
    highest_opi: str
    most_chaos: str
    best_kicking: str

    # Individual & collective honors (SeasonHonors object serialised as dict)
    honors: Optional[dict] = None   # SeasonHonors.to_dict() stored here

    # Convenience accessors for individual awards
    def get_individual_award(self, award_name: str) -> Optional[dict]:
        if not self.honors:
            return None
        for a in self.honors.get("individual_awards", []):
            if a.get("award_name") == award_name:
                return a
        return None

    @property
    def coach_of_year(self) -> str:
        return self.honors.get("coach_of_year", "") if self.honors else ""

    @property
    def most_improved(self) -> str:
        return self.honors.get("most_improved", "") if self.honors else ""


# ========================================
# CONFERENCE SYSTEM
# ========================================

@dataclass
class Conference:
    """A conference of teams"""
    name: str
    teams: List[str]  # List of team names

    # Conference history
    championship_history: Dict[int, str] = field(default_factory=dict)  # year -> champion


# ========================================
# COACH PROFILE
# ========================================

@dataclass
class Coach:
    """User's coach profile for dynasty mode"""
    name: str
    team_name: str  # Team they coach

    # Career stats
    career_wins: int = 0
    career_losses: int = 0
    championships: int = 0
    playoff_appearances: int = 0
    playoff_wins: int = 0
    conference_titles: int = 0
    bowl_wins: int = 0
    bowl_appearances: int = 0

    # Years coached
    years_coached: List[int] = field(default_factory=list)
    first_year: Optional[int] = None
    current_year: Optional[int] = None

    # Awards earned (championships, etc.)
    career_awards: List[Dict] = field(default_factory=list)

    # Season-by-season record
    season_records: Dict[int, Dict] = field(default_factory=dict)  # year -> {wins, losses, champion, etc.}

    @property
    def win_percentage(self) -> float:
        total_games = self.career_wins + self.career_losses
        return self.career_wins / total_games if total_games > 0 else 0.0

    @property
    def years_experience(self) -> int:
        return len(self.years_coached)


# ========================================
# RECORD BOOK
# ========================================

@dataclass
class RecordBook:
    """Historical records across all seasons"""

    # Single-season team records
    most_wins_season: Dict = field(default_factory=lambda: {"team": None, "wins": 0, "year": None})
    most_points_season: Dict = field(default_factory=lambda: {"team": None, "points": 0.0, "year": None})
    best_defense_season: Dict = field(default_factory=lambda: {"team": None, "ppg_allowed": 999.9, "year": None})
    highest_opi_season: Dict = field(default_factory=lambda: {"team": None, "opi": 0.0, "year": None})
    most_chaos_season: Dict = field(default_factory=lambda: {"team": None, "chaos": 0.0, "year": None})

    # All-time team records
    most_championships: Dict = field(default_factory=lambda: {"team": None, "championships": 0})
    highest_win_percentage: Dict = field(default_factory=lambda: {"team": None, "win_pct": 0.0, "games": 0})

    # Coaching records
    most_coaching_wins: Dict = field(default_factory=lambda: {"coach": None, "wins": 0})
    most_coaching_championships: Dict = field(default_factory=lambda: {"coach": None, "championships": 0})


# ========================================
# DYNASTY MODE
# ========================================

@dataclass
class Dynasty:
    """Complete dynasty mode with multi-season tracking"""
    dynasty_name: str
    coach: Coach
    current_year: int

    # Teams and conferences
    conferences: Dict[str, Conference] = field(default_factory=dict)

    # Historical data
    team_histories: Dict[str, TeamHistory] = field(default_factory=dict)  # team_name -> TeamHistory
    player_stats: Dict[str, PlayerCareerStats] = field(default_factory=dict)  # player_name -> PlayerCareerStats

    # Season data
    seasons: Dict[int, Season] = field(default_factory=dict)  # year -> Season
    awards_history: Dict[int, SeasonAwards] = field(default_factory=dict)  # year -> SeasonAwards

    # Full honors (All-American, All-Conference, individual awards)
    honors_history: Dict[int, dict] = field(default_factory=dict)  # year -> SeasonHonors.to_dict()

    # Injury history per season
    injury_history: Dict[int, dict] = field(default_factory=dict)  # year -> InjuryTracker.get_season_injury_report()

    # Development history: year -> list of notable development event dicts
    development_history: Dict[int, List[dict]] = field(default_factory=dict)
    # Staff development stock ledger: player_id -> entry (engine/dev_stock.py)
    dev_stock_ledger: Dict[str, dict] = field(default_factory=dict)

    # Recruiting history: year -> recruiting cycle results (class rankings, signed recruits)
    recruiting_history: Dict[int, dict] = field(default_factory=dict)

    # Transfer portal history: year -> portal summary (transfers completed)
    portal_history: Dict[int, dict] = field(default_factory=dict)

    # NIL history: year -> NIL program summary per team
    nil_history: Dict[int, dict] = field(default_factory=dict)
    # NIL economy and front office (engine/nil_economy.py): GMs, S&C
    # coaches, budgets and pay sheets. Plain JSON; old saves start empty.
    nil_state: Dict[str, object] = field(default_factory=dict)

    # Programs taken out of the league (by the player, or Coast Guard to keep
    # an even count). Older saves may lack it; read it with getattr.
    retired_programs: List[str] = field(default_factory=list)
    # Where recruiting classes come from, nation by nation
    # (engine/nationality_mix.py). None means the default mix.
    nationality_mix: Optional[Dict[str, float]] = None

    # Team prestige ratings (updated each offseason)
    team_prestige: Dict[str, int] = field(default_factory=dict)

    rivalries: Dict[str, Dict[str, Optional[str]]] = field(default_factory=dict)
    rivalry_ledger: Dict[str, Dict] = field(default_factory=dict)

    # Season configuration (set at dynasty creation, reused every season)
    games_per_team: int = 12
    playoff_size: int = 8
    bowl_count: int = 4
    # Bonus possessions after an interception, copied to every season.
    # Off by default.
    bonus_possessions: bool = False
    # 7th down flags (two a game), copied to every season. Off by default.
    seventh_down_flags: bool = False
    elects: bool = False

    # Team NIL programs for current year (not serialised, rebuilt each offseason)
    _nil_programs: Dict[str, NILProgram] = field(default_factory=dict, repr=False)

    # Coaching staff per team: team_name -> { role -> CoachCard }
    _coaching_staffs: Dict[str, dict] = field(default_factory=dict, repr=False)
    # CCH-04: team installations (what each program has learned), saved
    # with the dynasty and attached to each season.
    _team_installations: Dict[str, dict] = field(default_factory=dict, repr=False)
    playbook_assignments: Dict[str, dict] = field(default_factory=dict, repr=False)
    pending_computer_books: List[dict] = field(default_factory=list, repr=False)
    coaching_history: Dict[int, dict] = field(default_factory=dict)

    # High school recruiting pipeline (persisted by the application database)
    _hs_pipeline: Optional[object] = field(default=None, repr=False)

    # High school league (simulated each offseason to produce real recruits)
    _hs_league: Optional[object] = field(default=None, repr=False)

    # Programs awaiting their one-time roster dispersal at a season boundary.
    _pending_retired_dispersal: List[str] = field(default_factory=list, repr=False)

    # Persisted roster data for next season (populated by offseason_complete)
    _next_season_rosters: Optional[Dict[str, list]] = field(default=None, repr=False)
    # Program infrastructure per team: team_name -> {facilities, campus_life, ...}
    # Initialised from team JSON at dynasty creation; modified by investment/decay.
    _team_infrastructure: Dict[str, Dict[str, int]] = field(default_factory=dict, repr=False)

    # Records
    record_book: RecordBook = field(default_factory=RecordBook)

    # Career tracker — tracks players across college, pro, and international phases
    career_tracker: PlayerCareerTracker = field(default_factory=PlayerCareerTracker)

    def add_conference(self, name: str, teams: List[str]):
        """Add a conference to the dynasty"""
        self.conferences[name] = Conference(name=name, teams=teams)

        for team_name in teams:
            if team_name not in self.team_histories:
                self.team_histories[team_name] = TeamHistory(team_name=team_name)

    def get_conferences_dict(self) -> Dict[str, List[str]]:
        """Get conferences as a simple dict for passing to Season"""
        return {name: conf.teams for name, conf in self.conferences.items()}

    def get_team_conference(self, team_name: str) -> str:
        """Get the conference a team belongs to"""
        for conf_name, conf in self.conferences.items():
            if team_name in conf.teams:
                return conf_name
        return ""

    def _roster_maintenance(
        self,
        season: Season,
        rng: Optional[random.Random] = None,
        signed_recruits: Optional[Dict[str, list]] = None,
    ):
        """Remove graduated players and add signed recruits to rosters.

        Called after development (which advances class years) so that
        players who just became 'Graduate' after their Senior year are removed.

        If signed_recruits is provided (from the recruiting cycle), those
        recruits are converted to players and added to the roster. Any remaining
        roster gaps (below target) are filled with generated freshmen as fallback.

        Walk-on recruits (is_walkon=True) allow the roster to exceed the
        standard roster target.
        """
        from engine.game_engine import Player
        from engine.thirteen import ROSTER_SLOTS, STANDARD_ROSTER_SIZE
        from scripts.generate_names import generate_player_name, build_geo_pipeline
        from scripts.generate_rosters import generate_player_attributes, assign_archetype

        if rng is None:
            rng = random.Random()

        ROSTER_TARGET = STANDARD_ROSTER_SIZE
        ROSTER_TEMPLATE = [
            ("Viper", True), ("Viper", False), ("Viper", False),
            ("Zeroback", False), ("Zeroback", False), ("Zeroback", False),
            ("Halfback", False), ("Halfback", False),
            ("Halfback", False), ("Halfback", False),
            ("Wingback", False), ("Wingback", False),
            ("Wingback", False), ("Wingback", False),
            ("Slotback", False), ("Slotback", False),
            ("Slotback", False), ("Slotback", False),
            ("Keeper", False), ("Keeper", False), ("Keeper", False),
            ("Offensive Line", False), ("Offensive Line", False),
            ("Offensive Line", False), ("Offensive Line", False),
            ("Offensive Line", False), ("Offensive Line", False),
            ("Offensive Line", False), ("Offensive Line", False),
            ("Defensive Line", False), ("Defensive Line", False),
            ("Defensive Line", False), ("Defensive Line", False),
            ("Defensive Line", False), ("Defensive Line", False),
            ("Defensive Line", False),
        ]

        ROSTER_TEMPLATE[0:0] = [(role, False) for role in ROSTER_SLOTS]

        import os
        teams_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "teams")
        team_state_cache = {}
        try:
            for f in sorted(os.listdir(teams_dir)):
                if f.endswith(".json"):
                    with open(os.path.join(teams_dir, f)) as fh:
                        td = json.load(fh)
                    tn = td.get("team_info", {}).get("school") or td.get("team_info", {}).get("school_name", "")
                    if tn:
                        team_state_cache[tn] = td.get("team_info", {}).get("state", "")
        except Exception:
            pass

        signed = signed_recruits or {}

        for team_name, team in season.teams.items():
            graduated = [p for p in team.players if getattr(p, 'year', '') == 'Graduate']
            remaining = [p for p in team.players if getattr(p, 'year', '') != 'Graduate']
            team.players = remaining

            used_numbers = {p.number for p in remaining}

            # Add signed recruits (scholarship + walk-ons) from recruiting cycle
            team_recruits = signed.get(team_name, [])
            for recruit in team_recruits:
                number = None
                while number is None or number in used_numbers:
                    number = rng.randint(2, 99)
                used_numbers.add(number)

                team.players.append(Player(
                    number=number,
                    name=recruit.full_name,
                    position=recruit.position,
                    speed=recruit.true_speed,
                    stamina=recruit.true_stamina,
                    kicking=recruit.true_kicking,
                    lateral_skill=recruit.true_lateral_skill,
                    tackling=recruit.true_tackling,
                    agility=recruit.true_agility,
                    power=recruit.true_power,
                    awareness=recruit.true_awareness,
                    hands=recruit.true_hands,
                    kick_power=recruit.true_kick_power,
                    kick_accuracy=recruit.true_kick_accuracy,
                    archetype="none",  # assigned later
                    player_id=recruit.recruit_id,
                    nationality=_region_to_nationality(recruit.region, recruit.hometown),
                    hometown_city=recruit.hometown.split(",")[0].strip(),
                    hometown_country=recruit_country(recruit.region, recruit.hometown),
                    high_school=recruit.high_school,
                    height=recruit.height,
                    weight=recruit.weight,
                    year="Freshman",
                    potential=recruit.true_potential,
                    development=recruit.true_development,
                ))

            # Fill remaining gaps with generated freshmen (fallback for any shortfall)
            slots_to_fill = max(0, ROSTER_TARGET - len(team.players))
            if slots_to_fill == 0:
                continue

            current_positions = {}
            for p in team.players:
                current_positions[p.position] = current_positions.get(p.position, 0) + 1

            template_counts = {}
            for pos, _ in ROSTER_TEMPLATE:
                template_counts[pos] = template_counts.get(pos, 0) + 1

            recruit_positions = []
            for pos, target in template_counts.items():
                current = current_positions.get(pos, 0)
                deficit = target - current
                for _ in range(max(0, deficit)):
                    if len(recruit_positions) < slots_to_fill:
                        recruit_positions.append(pos)

            while len(recruit_positions) < slots_to_fill:
                recruit_positions.append(rng.choice([p for p, _ in ROSTER_TEMPLATE]))

            state_str = team_state_cache.get(team_name, "")
            pipeline = build_geo_pipeline(state_str) if state_str else None
            philosophy = getattr(team, 'philosophy', 'hybrid') if hasattr(team, 'philosophy') else 'hybrid'

            for pos in recruit_positions:
                number = None
                while number is None or number in used_numbers:
                    number = rng.randint(2, 99)
                used_numbers.add(number)

                is_viper = "Viper" in pos
                name_data = generate_player_name(
                    school_recruiting_pipeline=pipeline,
                    year="freshman",
                )
                attrs = generate_player_attributes(pos, philosophy, "freshman", is_viper)
                archetype = assign_archetype(
                    pos,
                    attrs["speed"], attrs["stamina"],
                    attrs["kicking"], attrs["lateral_skill"], attrs["tackling"],
                )
                hometown = name_data.get("hometown", {})

                team.players.append(Player(
                    number=number,
                    name=name_data["full_name"],
                    position=pos,
                    speed=attrs["speed"],
                    stamina=attrs["stamina"],
                    kicking=attrs["kicking"],
                    lateral_skill=attrs["lateral_skill"],
                    tackling=attrs["tackling"],
                    agility=attrs.get("agility", 75),
                    power=attrs.get("power", 75),
                    awareness=attrs.get("awareness", 75),
                    hands=attrs.get("hands", 75),
                    kick_power=attrs.get("kick_power", 75),
                    kick_accuracy=attrs.get("kick_accuracy", 75),
                    archetype=archetype,
                    player_id=name_data.get("player_id", ""),
                    nationality=name_data.get("nationality", "American"),
                    hometown_city=hometown.get("city", ""),
                    hometown_country=hometown.get("country", "USA"),
                    high_school=name_data.get("high_school", ""),
                    height=attrs.get("height", "5-10"),
                    weight=attrs.get("weight", 170),
                    year="Freshman",
                    potential=attrs.get("potential", 3),
                    development=attrs.get("development", "normal"),
                    work_rate=attrs.get("work_rate", 0),
                ))

    def advance_season(
        self,
        season: Season,
        injury_tracker: Optional["InjuryTracker"] = None,
        player_cards: Optional[Dict[str, list]] = None,
        rng: Optional[random.Random] = None,
        dq_team_boosts: Optional[Dict[str, Dict[str, float]]] = None,
        defer_roster_maintenance: bool = False,
    ):
        """
        Add a completed season to dynasty history.

        Updates:
        - Team histories
        - Coach record
        - Team + individual awards (SeasonAwards + SeasonHonors)
        - All-American / All-Conference teams
        - Injury history (if tracker provided)
        - Player development arcs (if player_cards provided)
        - Record book

        Args:
            season:          Completed Season object
            injury_tracker:  Optional InjuryTracker from this season
            player_cards:    Optional dict of team_name -> list[PlayerCard] for dev arcs
            rng:             Optional seeded Random for reproducibility
        """
        year = self.current_year
        self.seasons[year] = season

        # Determine previous season wins for Most Improved calculation
        prev_wins = {}
        if (year - 1) in self.seasons:
            for t, r in self.seasons[year - 1].standings.items():
                prev_wins[t] = r.wins

        # ── Determine playoff round reached per team ──
        # Week 1000 = championship, 999 = semifinals (Final Four),
        # 998 = quarterfinals (Sweet 16), 997/996 = earlier rounds
        _playoff_round_reached: Dict[str, int] = {}  # team -> highest week they played in
        for game in season.playoff_bracket:
            for t in (game.home_team, game.away_team):
                if t not in _playoff_round_reached or game.week > _playoff_round_reached[t]:
                    _playoff_round_reached[t] = game.week

        # Determine finalist (loser of week 1000 championship game)
        _finalist = None
        for game in season.playoff_bracket:
            if game.week == 1000 and game.completed and game.home_score is not None:
                if game.home_score > game.away_score:
                    _finalist = game.away_team
                else:
                    _finalist = game.home_team
                break

        # Pre-compute conference champions and playoff teams once
        playoff_teams = {name for game in season.playoff_bracket
                         for name in (game.home_team, game.away_team)}
        conf_champs = season.get_conference_champions() if self.conferences else {}
        conf_champ_set = set(conf_champs.values())

        # Update team histories
        for team_name, record in season.standings.items():
            history = self.team_histories[team_name]

            # Update all-time totals
            history.total_wins += record.wins
            history.total_losses += record.losses
            history.total_points_for += record.points_for
            history.total_points_against += record.points_against

            # Check if playoff team
            if team_name in playoff_teams:
                history.total_playoff_appearances += 1

            # Check if champion
            if team_name == season.champion:
                history.total_championships += 1
                history.championship_years.append(year)

            # Track postseason milestones (highest round only)
            if team_name == _finalist:
                history.finalist_years.append(year)
            elif team_name != season.champion:
                highest_week = _playoff_round_reached.get(team_name, 0)
                if highest_week >= 999:
                    # Reached Final Four (semifinalist) but lost in semis
                    history.final_four_years.append(year)
                elif highest_week == 998:
                    # Reached quarterfinals (Sweet 16) but lost there
                    history.sweet_16_years.append(year)

            # Conference champion check
            is_conf_champ = team_name in conf_champ_set
            if is_conf_champ:
                history.conference_title_years.append(year)

            # Bowl game tracking
            bowl_team = False
            bowl_win = False
            bowl_name = None
            for bg in getattr(season, 'bowl_games', []):
                g = bg.game
                if team_name in (g.home_team, g.away_team):
                    bowl_team = True
                    bowl_name = bg.name
                    if g.completed and g.home_score is not None and g.away_score is not None:
                        if (g.home_score > g.away_score and team_name == g.home_team) or \
                           (g.away_score > g.home_score and team_name == g.away_team):
                            bowl_win = True
                    break

            if bowl_team:
                history.total_bowl_appearances += 1
            if bowl_win:
                history.total_bowl_wins += 1

            # Store season record
            history.season_records[year] = {
                "wins": record.wins,
                "losses": record.losses,
                "points_for": record.points_for,
                "points_against": record.points_against,
                "avg_opi": record.avg_opi,
                "avg_ppd": record.avg_ppd,
                "avg_conversion_pct": record.avg_conversion_pct,
                "avg_lateral_pct": record.avg_lateral_pct,
                "avg_explosive": record.avg_explosive,
                "avg_to_margin": record.avg_to_margin,
                "season_5d_pct": record.season_5d_pct,
                "season_5d_own_deep_pct": record.season_5d_own_deep_pct,
                "season_kill_pct": record.season_kill_pct,
                "avg_delta_yds": record.avg_delta_yds,
                "conversion_by_zone": record.season_conversion_by_zone,
                "champion": (team_name == season.champion),
                "finalist": (team_name == _finalist),
                "final_four": (team_name != season.champion and team_name != _finalist and _playoff_round_reached.get(team_name, 0) >= 999),
                "sweet_16": (_playoff_round_reached.get(team_name, 0) == 998),
                "playoff": (team_name in playoff_teams),
                "conference_champion": is_conf_champ,
                "bowl": bowl_team,
                "bowl_win": bowl_win,
                "bowl_name": bowl_name,
            }

            # Check if best season ever for this team
            if record.wins > history.best_season_wins:
                history.best_season_wins = record.wins
                history.best_season_year = year

        # ── Update coaching staff postseason stats & coaching trees ──
        playoff_wins_by_team: Dict[str, int] = {}
        if hasattr(self, '_coaching_staffs') and self._coaching_staffs:
            # Conference champions
            conf_champions = season.get_conference_champions() if self.conferences else {}
            conf_champ_teams = set(conf_champions.values())

            # Playoff bracket: determine which teams won playoff games
            # and who reached the championship game
            playoff_teams_set = playoff_teams

            # Count playoff wins per team from the bracket
            playoff_wins_by_team: Dict[str, int] = {}
            championship_game_teams: set = set()
            for game in season.playoff_bracket:
                if not game.completed:
                    continue
                winner = None
                loser = None
                if game.home_score is not None and game.away_score is not None:
                    if game.home_score > game.away_score:
                        winner = game.home_team
                        loser = game.away_team
                    elif game.away_score > game.home_score:
                        winner = game.away_team
                        loser = game.home_team
                if winner:
                    playoff_wins_by_team[winner] = playoff_wins_by_team.get(winner, 0) + 1
                # Week 1000 = championship game
                if getattr(game, 'week', 0) == 1000:
                    championship_game_teams.add(game.home_team)
                    championship_game_teams.add(game.away_team)

            for team_name, staff in self._coaching_staffs.items():
                hc = staff.get("head_coach")
                if hc is None:
                    continue

                # Season W/L
                rec = season.standings.get(team_name)
                if rec is None:
                    continue
                from engine.coaching import CoachCareerStop
                for role, card in staff.items():
                    card.career_wins += rec.wins
                    card.career_losses += rec.losses
                    card.seasons_coached += 1
                    # Historical totals predate this tracker; only record
                    # observed seasons. Consecutive stints share a record.
                    stop = card.career_history[-1] if card.career_history else None
                    if (stop is None or stop.team_name != team_name or
                            stop.role != role or stop.year_end not in (None, year - 1)):
                        stop = CoachCareerStop(year_start=year, year_end=year,
                                               team_name=team_name, role=role)
                        card.career_history.append(stop)
                    stop.year_end = year
                    stop.wins += rec.wins
                    stop.losses += rec.losses
                    stop.championships += int(team_name == season.champion)
                    if role != "head_coach":
                        card.championships += int(team_name == season.champion)
                        card.conference_titles += int(team_name in conf_champ_teams)
                        card.playoff_appearances += int(team_name in playoff_teams_set)
                        card.playoff_wins += playoff_wins_by_team.get(team_name, 0)
                        card.championship_appearances += int(team_name in championship_game_teams)
                # Championship
                if team_name == season.champion:
                    hc.championships += 1
                # Conference title
                if team_name in conf_champ_teams:
                    hc.conference_titles += 1
                # Playoff appearance
                if team_name in playoff_teams_set:
                    hc.playoff_appearances += 1
                # Playoff wins
                pw = playoff_wins_by_team.get(team_name, 0)
                hc.playoff_wins += pw
                # Championship game appearance
                if team_name in championship_game_teams:
                    hc.championship_appearances += 1
                # Bowl game
                for bg in getattr(season, 'bowl_games', []):
                    g = bg.game
                    if team_name in (g.home_team, g.away_team):
                        if g.completed and g.home_score is not None and g.away_score is not None:
                            if (g.home_score > g.away_score and team_name == g.home_team) or \
                               (g.away_score > g.home_score and team_name == g.away_team):
                                hc.career_awards.append({
                                    "year": year, "award": f"{bg.name} Champion",
                                    "level": "postseason", "team": team_name,
                                })
                        break

                # Update coaching tree for all assistant coaches
                for role, card in staff.items():
                    if role == "head_coach":
                        continue
                    # Check if this HC is already the last entry in the tree
                    tree = card.coaching_tree
                    if (tree and tree[-1].get("coach_id") == hc.coach_id
                            and tree[-1].get("team_name") == team_name
                            and tree[-1].get("year_end") == year - 1):
                        # Same HC — extend year_end
                        tree[-1]["year_end"] = year
                    else:
                        # New HC for this assistant
                        tree.append({
                            "coach_name": hc.full_name,
                            "coach_id": hc.coach_id,
                            "team_name": team_name,
                            "year_start": year,
                            "year_end": year,
                        })

        # Update coach record (if coaching this season)
        if self.coach.team_name in season.standings:
            coach_record = season.standings[self.coach.team_name]
            self.coach.career_wins += coach_record.wins
            self.coach.career_losses += coach_record.losses
            self.coach.years_coached.append(year)

            if self.coach.first_year is None:
                self.coach.first_year = year
            self.coach.current_year = year

            # Check if champion
            if self.coach.team_name == season.champion:
                self.coach.championships += 1

            # Check if playoff
            if self.coach.team_name in playoff_teams:
                self.coach.playoff_appearances += 1

            # Playoff wins
            coach_pw = playoff_wins_by_team.get(self.coach.team_name, 0)
            self.coach.playoff_wins += coach_pw

            # Conference title
            conf_champions = season.get_conference_champions() if self.conferences else {}
            coach_conf_champ_teams = set(conf_champions.values())
            if self.coach.team_name in coach_conf_champ_teams:
                self.coach.conference_titles += 1

            # Bowl game
            coach_bowl = False
            coach_bowl_win = False
            for bg in getattr(season, 'bowl_games', []):
                g = bg.game
                if self.coach.team_name in (g.home_team, g.away_team):
                    coach_bowl = True
                    if g.completed and g.home_score is not None and g.away_score is not None:
                        if (g.home_score > g.away_score and self.coach.team_name == g.home_team) or \
                           (g.away_score > g.home_score and self.coach.team_name == g.away_team):
                            coach_bowl_win = True
                    break
            if coach_bowl:
                self.coach.bowl_appearances += 1
            if coach_bowl_win:
                self.coach.bowl_wins += 1

            # Store coach season record
            self.coach.season_records[year] = {
                "wins": coach_record.wins,
                "losses": coach_record.losses,
                "points_for": coach_record.points_for,
                "points_against": coach_record.points_against,
                "champion": (self.coach.team_name == season.champion),
                "playoff": (self.coach.team_name in playoff_teams),
                "conference_champion": (self.coach.team_name in coach_conf_champ_teams),
                "bowl": coach_bowl,
                "bowl_win": coach_bowl_win,
            }

        # Team-level standings
        standings = season.get_standings_sorted()
        highest_scoring = max(standings, key=lambda r: r.points_for / max(1, r.games_played))
        best_defense = min(standings, key=lambda r: r.points_against / max(1, r.games_played))
        highest_opi = max(standings, key=lambda r: r.avg_opi)
        most_chaos = max(standings, key=lambda r: r.avg_chaos)
        best_kicking = max(standings, key=lambda r: r.avg_kicking)

        # Compute full honors (All-American, All-Conference, individual awards)
        conf_dict = self.get_conferences_dict() if self.conferences else None
        honors = compute_season_awards(
            season=season,
            year=year,
            conferences=conf_dict,
            prev_season_wins=prev_wins if prev_wins else None,
        )

        # Compute media awards (postseason — AP, UPI, The Lateral, TSN)
        try:
            from engine.media_awards import compute_media_awards
            media = compute_media_awards(
                season=season,
                year=year,
                conferences=conf_dict,
            )
            honors.media_awards = media
        except Exception:
            pass  # media awards are non-critical

        self.honors_history[year] = honors.to_dict()

        if player_cards is not None:
            self._record_awards_to_cards(honors, player_cards, year)
            self._populate_career_seasons(season, player_cards, year)

        # Log national championship to every player card on the champion roster
        if season.champion and player_cards is not None:
            champ_cards = player_cards.get(season.champion, [])
            for card in champ_cards:
                card.career_awards.append({
                    "year": year,
                    "award": "National Championship",
                    "level": "national",
                    "team": season.champion,
                    "position": card.position,
                })

        # Log national championship to coach
        if season.champion and self.coach.team_name == season.champion:
            self.coach.career_awards.append({
                "year": year,
                "award": "National Championship",
                "team": season.champion,
            })

        # Log national championship to coaching staff CoachCards
        if season.champion and hasattr(self, '_coaching_staffs') and self._coaching_staffs:
            champ_staff = self._coaching_staffs.get(season.champion, {})
            for role, coach_card in champ_staff.items():
                coach_card.career_awards.append({
                    "year": year,
                    "award": "National Championship",
                    "team": season.champion,
                    "role": role,
                })

        self.awards_history[year] = SeasonAwards(
            year=year,
            champion=season.champion or "N/A",
            best_record=standings[0].team_name,
            highest_scoring=highest_scoring.team_name,
            best_defense=best_defense.team_name,
            highest_opi=highest_opi.team_name,
            most_chaos=most_chaos.team_name,
            best_kicking=best_kicking.team_name,
            honors=honors.to_dict(),
        )

        # Store injury history for this season
        if injury_tracker is not None:
            self.injury_history[year] = injury_tracker.get_season_injury_report()

        # Apply redshirt decisions + player development (offseason)
        if player_cards is not None:
            dev_events = []
            redshirt_events = []
            dev_rng = rng or random.Random(year + 42)

            season_injured = {}
            if injury_tracker is not None:
                for inj in injury_tracker.season_log:
                    if inj.is_season_ending:
                        team_inj = season_injured.setdefault(inj.team_name, [])
                        team_inj.append(inj.player_name)

            team_injury_counts: Dict[str, int] = {}
            if injury_tracker is not None:
                for inj in injury_tracker.season_log:
                    team_injury_counts[inj.team_name] = team_injury_counts.get(inj.team_name, 0) + 1
            league_injury_mean = (sum(team_injury_counts.values()) / max(1, len(player_cards))
                                  if team_injury_counts else None)

            human_teams = set()
            if self.coach and self.coach.team_name:
                human_teams.add(self.coach.team_name)

            for team_name, cards in player_cards.items():
                for card in cards:
                    team = season.teams.get(team_name)
                    if team:
                        player_match = next(
                            (p for p in team.players if p.name == card.full_name), None
                        )
                        if player_match:
                            card.season_games_played = getattr(player_match, 'season_games_played', 99)
                        else:
                            card.season_games_played = 99

                team_injured = season_injured.get(team_name, [])
                is_human = team_name in human_teams
                rs_names = apply_redshirt_decisions(
                    cards,
                    injured_players=team_injured,
                    is_human=is_human,
                    rng=dev_rng,
                )
                for name in rs_names:
                    redshirt_events.append({"team": team_name, "player": name})

                team_dev_boost = 0.0
                unit_staff = {}
                mentor_mult = 1.0
                if dq_team_boosts and team_name in dq_team_boosts:
                    team_dev_boost = dq_team_boosts[team_name].get("development", 0.0)
                dq_boost = team_dev_boost
                # Coaching: HC development attribute adds to dev_boost
                if hasattr(self, '_coaching_staffs') and team_name in self._coaching_staffs:
                    from engine.coaching import compute_dev_boost, get_sub_archetype_effects
                    unit_staff = self._coaching_staffs[team_name]
                    team_dev_boost += compute_dev_boost(unit_staff)
                    # V2.2: Mentor sub-archetype boosts development
                    hc = self._coaching_staffs[team_name].get("head_coach")
                    if hc:
                        sub_fx = get_sub_archetype_effects(hc)
                        mentor_mult = sub_fx.get("development_bonus_multiplier", 1.0)
                        team_dev_boost *= mentor_mult
                from engine import dev_stock
                from engine.lifer import factor as _lifer_f
                if dev_stock.ENABLED:
                    # Staff teaching from a finite stock (engine/dev_stock.py),
                    # then the strength and conditioning coach's own pass.
                    from engine.nil_economy import sc_for
                    from engine.front_office import sc_tenure_factor
                    sc = sc_for(self, team_name)
                    report = dev_stock.develop_team(cards, unit_staff, season=year,
                        ledger=self.dev_ledger(), rng=dev_rng, dq_boost=dq_boost,
                        team=team_name, hc_multiplier=mentor_mult * _lifer_f(unit_staff, "development", year, team_name),
                        sc=sc, sc_tenure=sc_tenure_factor(sc, year + 1))
                    # Her line work and her program's injuries go on her record.
                    from engine.front_office import record_sc_lines
                    record_sc_lines(sc, year, team_name, getattr(report, "sc_lines", None),
                                    injuries=team_injury_counts.get(team_name, 0) if injury_tracker is not None else None,
                                    league_injuries=league_injury_mean)
                else:
                    from engine.coach_career import position_boost
                    from engine.position_staff import instruction
                    report = apply_team_development(cards, rng=dev_rng, dev_boost=team_dev_boost,
                        position_boosts={p.position:position_boost(unit_staff,p.position) for p in cards},
                        position_instructions={p.position:instruction(unit_staff,p.position,
                            getattr(season,"style_configs",{}).get(team_name,{})) for p in cards})
                for ev in report.notable_events:
                    dev_events.append({
                        "team": team_name,
                        "player": ev.player_name,
                        "event_type": ev.event_type,
                        "description": ev.description,
                        "attr_changes": ev.attr_changes,
                    })

                for card in cards:
                    if hasattr(card, '_redshirt_this_season'):
                        del card._redshirt_this_season

            for team_name, cards in player_cards.items():
                team = season.teams.get(team_name)
                if team:
                    card_map = {c.player_id: c for c in cards if c.player_id}
                    for player in team.players:
                        card = card_map.get(player.player_id)
                        if card:
                            # The app rebuilds its offseason cards from these players.
                            # Copy developed ratings back before that round trip.
                            for attr in ("speed", "stamina", "agility", "power",
                                         "awareness", "hands", "kicking", "kick_power",
                                         "kick_accuracy", "lateral_skill", "tackling",
                                         "pass_rush_technique", "pass_rush_strength",
                                         "run_stop", "pass_block", "run_block"):
                                setattr(player, attr, getattr(card, attr))
                            player.year = card.year
                            player.redshirt = card.redshirt
                            player.redshirt_used = card.redshirt_used
                            player.season_games_played = 0
                            card.season_games_played = 0
                            player.career_awards = list(card.career_awards)
                            existing_seasons = getattr(player, "career_seasons", [])
                            new_seasons = [s.to_dict() for s in card.career_seasons]
                            existing_years = {s.get("season_year") for s in existing_seasons}
                            for ns in new_seasons:
                                if ns.get("season_year") not in existing_years:
                                    existing_seasons.append(ns)
                            player.career_seasons = existing_seasons
                            if hasattr(card, '_was_redshirted'):
                                del card._was_redshirted

            from engine.dev_stock import prune_ledger
            prune_ledger(self.dev_ledger(), (c.player_id or c.full_name
                                             for cs in player_cards.values() for c in cs))
            self.development_history[year] = dev_events
            if redshirt_events:
                self.development_history[f"{year}_redshirts"] = redshirt_events

        # Publish graduates to CVL→WVL bridge (before roster maintenance removes them)
        self._publish_graduates_to_bridge(season, year)

        # Record graduates in career tracker for alumni/hall-of-fame pages
        self._record_graduates_in_tracker(season, year)

        # Roster maintenance: graduate seniors, add signed recruits + fill gaps
        if not defer_roster_maintenance:
            signed_recruits = getattr(self, '_pending_signed_recruits', None)
            self._roster_maintenance(season, rng=rng or random.Random(year + 99), signed_recruits=signed_recruits)
            self._pending_signed_recruits = None  # consumed
        # Interactive API finalizes roster maintenance AFTER signing and
        # transfer decisions; graduates remain available for the departure ledger.

        self._update_rivalry_ledger(season)

        # Update record book
        self._update_record_book(year, season)

        # ── Phase 2: Season-end team chemistry pass ──
        # Consolidates per-game drift signals into stable-attribute deltas,
        # runs innate range pressure, and evaluates permanent flags. Done
        # AFTER record-book updates (so award lists are populated) but BEFORE
        # year advance + roster maintenance (so the player's seasons_with_team
        # and seasons_in_career counters reflect the season just played).
        self._apply_season_chemistry(season, year, rng=rng)

        # Advance year
        self.current_year += 1

    def _apply_season_chemistry(
        self,
        season: "Season",
        year: int,
        rng: Optional[random.Random] = None,
    ) -> None:
        """Run per-player chemistry season-end pass for every team.

        Drift signals were appended during games. This consolidates them,
        applies range pressure, and evaluates permanent flag awards.
        """
        from engine.chemistry import season_end_chemistry_pass

        rng = rng or random.Random(year + 13)

        # Track per-player ceiling/floor pinning across seasons. Living on
        # self lets pressure rolls accumulate over a career.
        if not hasattr(self, "_chem_ceiling_streaks"):
            self._chem_ceiling_streaks: Dict[str, Dict[str, int]] = {}
            self._chem_floor_streaks: Dict[str, Dict[str, int]] = {}

        for team_name, team in season.teams.items():
            staff = self._coaching_staffs.get(team_name, {}) if self._coaching_staffs else {}
            hc = staff.get("head_coach")
            for player in team.players:
                pid = player.player_id or f"{team_name}:{player.name}"

                # Bookkeeping — increment tenure counters before the pass.
                player.seasons_with_team += 1
                player.seasons_in_career += 1
                if team_name not in player.teams_played_for:
                    player.teams_played_for.append(team_name)

                # Pinning streak counters per attribute.
                ceiling_streaks = self._chem_ceiling_streaks.setdefault(pid, {})
                floor_streaks = self._chem_floor_streaks.setdefault(pid, {})
                for attr in ("voice", "glue", "pull", "reach", "drama_baseline", "fit"):
                    floor, ceiling = getattr(player, f"{attr}_range", (25, 95))
                    val = getattr(player, attr)
                    if val >= ceiling:
                        ceiling_streaks[attr] = ceiling_streaks.get(attr, 0) + 1
                    else:
                        ceiling_streaks[attr] = 0
                    if val <= floor:
                        floor_streaks[attr] = floor_streaks.get(attr, 0) + 1
                    else:
                        floor_streaks[attr] = 0

                # Heuristic for "low-drama season": baseline + drift didn't
                # push the player into the dramatic regime this season.
                is_low_drama_season = player.drama_baseline < 55

                season_end_chemistry_pass(
                    player,
                    hc,
                    consecutive_at_ceiling=ceiling_streaks,
                    consecutive_below_floor=floor_streaks,
                    is_low_drama_season=is_low_drama_season,
                    rng=rng,
                )

    def _publish_graduates_to_bridge(self, season: Season, year: int) -> int:
        """Auto-publish graduating seniors to the CVL→WVL bridge DB.

        Called from advance_season() BEFORE roster maintenance removes them.
        Silently does nothing if the DB is unavailable.

        Returns number of graduates published (0 if bridge unavailable).
        """
        try:
            from engine.player_card import player_to_card
            from engine.db import save_graduating_pool

            graduates = []
            for team_name, team in season.teams.items():
                for player in team.players:
                    py = getattr(player, "year", "")
                    if py in ("Senior", "Graduate"):
                        card = player_to_card(player, team_name)
                        d = card.to_dict()
                        d["graduating_from"] = team_name
                        d["conference"] = self.get_team_conference(team_name)
                        d["college_prestige"] = self.team_prestige.get(team_name, 50)
                        graduates.append(d)

            if graduates:
                save_graduating_pool(
                    dynasty_name=self.dynasty_name,
                    player_cards=graduates,
                    year=year,
                )
            return len(graduates)
        except Exception:
            # Bridge DB not available — silently skip
            return 0

    def _record_graduates_in_tracker(self, season: Season, year: int):
        """Feed graduating players into the career tracker for alumni pages.

        Captures full career stats so they survive after roster maintenance
        removes them from team rosters.
        """
        try:
            for team_name, team in season.teams.items():
                for player in team.players:
                    py = getattr(player, "year", "")
                    if py in ("Senior", "Graduate"):
                        card = player_to_card(player, team_name)
                        d = card.to_dict()
                        d["graduating_from"] = team_name
                        d["conference"] = self.get_team_conference(team_name)
                        d["college_prestige"] = self.team_prestige.get(team_name, 50)
                        self.career_tracker.ingest_cvl_graduates([d], year)
        except Exception:
            pass

        # ── CCH-04: a season together. Familiarity grows and old habits fade.
        # Hires in the coming offseason fold in at the next game
        # (team_installation.sync_installation).
        from engine.team_installation import advance_offseason
        for _team,_rec in (getattr(self, "_team_installations", None) or {}).items():
            advance_offseason(_rec, self.current_year, self._coaching_staffs.get(_team,{}))

    def run_coaching_offseason(self, player_cards: Dict[str, list],
                               rng: Optional[random.Random] = None) -> dict:
        """The coaching carousel: CPU programs evaluate and fire coaches,
        every coach ages, develops and advances toward head coaching, and the
        coaching portal fills vacancies. The human team's own staff is left
        to the human. Called by run_offseason and by the app's dynasty
        advance (which runs its own NIL, portal and recruiting steps).

        Call after advance_season(). Returns this year's coaching history.
        """
        if rng is None:
            rng = random.Random(self.current_year + 7)
        year = self.current_year  # already advanced by advance_season
        prev_year = year - 1
        human_team = self.coach.team_name
        result: dict = {}

        from engine.coaching import (
            CoachCard, CoachMarketplace, CoachingSalaryPool,
            auto_coaching_pool, generate_coaching_staff,
            evaluate_coaching_staff, ai_fill_vacancies,
            calculate_coach_salary,
        )
        from engine.coaching_portal import (
            CoachingPortal as CPortal,
            populate_coaching_portal,
            run_coaching_match,
        )

        # Initialise coaching staffs if not present
        retired = set(getattr(self, "retired_programs", []) or [])
        all_team_names = [name for name in self.team_histories if name not in retired]
        if not self._coaching_staffs:
            for team_name in all_team_names:
                prestige = self.team_prestige.get(team_name, 50)
                self._coaching_staffs[team_name] = generate_coaching_staff(
                    team_name=team_name, prestige=prestige, year=year, rng=rng,
                    all_team_names=all_team_names,
                )

        # Frozen programs keep their staff but do not participate in the carousel.
        active_staffs = {name: staff for name, staff in self._coaching_staffs.items()
                         if name in all_team_names}
        previous_hc_ids = {team: staff["head_coach"].coach_id
                           for team, staff in active_staffs.items() if staff.get("head_coach")}
        # CPU teams evaluate and potentially fire coaches
        coaching_changes: Dict[str, list] = {}
        fired_roles: Dict[str, List[str]] = {}

        # Coach money (engine/coach_money.py): this year's coaching pools,
        # the market built from every contract now signed, and the head
        # coaches' automatic extensions for last season, before contracts
        # tick down. No draw here touches `rng`.
        from engine import coach_money
        _money_season = self.seasons.get(prev_year)
        coach_money.open_books(self, year, _money_season)
        _money_prestige = coach_money.prestige_now(self, _money_season)
        coaching_pools = coach_money.ensure_pools(self, year, _money_prestige, active_staffs.keys())
        money_market = coach_money.Market(self, year, _money_prestige, active_staffs)
        extensions = coach_money.apply_extensions(self, money_market, prev_year, active_staffs.keys())

        # The coaching ladder (engine/coach_ladder.py): every coach's season
        # row on her card (record, conference record, postseason, rank, unit
        # rank, expected wins), before anyone moves. Head coaches are fired
        # against their program's expectation instead of a flat .350.
        from engine import coach_ladder
        _ladder_ctx = coach_ladder.season_context(self, prev_year, _money_season, active_staffs.keys())
        _ladder_places = coach_ladder.resource_places(self, prev_year, active_staffs.keys())
        for team_name, staff in active_staffs.items():
            sr = self.team_histories[team_name].season_records.get(prev_year)
            if sr is not None:
                for role, card in staff.items():
                    coach_ladder.record_season_row(card, role, team_name, prev_year, sr, _ladder_ctx)

        # Career W/L and seasons are credited in advance_season, including
        # fired coaches. This phase only ages staff and ticks contracts once.
        for team_name, staff in active_staffs.items():
            sr = self.team_histories[team_name].season_records.get(prev_year)
            if sr is None:
                continue
            tw, tl = sr.get("wins", 0), sr.get("losses", 0)
            if team_name != human_team:
                fire_list = evaluate_coaching_staff(staff, tw, tl, rng=rng)
                if coach_ladder.LADDER and staff.get("head_coach") is not None:
                    fire_list = [r for r in fire_list if r != "head_coach"]
                    if coach_ladder.fires(self, staff["head_coach"], team_name, year, _ladder_places):
                        fire_list.insert(0, "head_coach")
                for _r in fire_list:
                    coach_ladder.note_move(staff[_r], year=year, kind="fired", team=team_name, role=_r)
                if fire_list:
                    coaching_changes[team_name] = fire_list
                    fired_roles[team_name] = fire_list
            for card in staff.values():
                card.contract_years_remaining = max(0, card.contract_years_remaining - 1)
                card.age += 1

        # ── 1c. HC meter advancement + coach attribute development ──
        from engine.coaching import advance_hc_meter, apply_coach_development
        from engine.thirteen import OFFENSE
        _OFFENSE_POS = {"Zeroback", "Halfback", "Wingback", "Slotback", "Viper", "Offensive Line", *OFFENSE}
        _DEFENSE_POS = {"Defensive Line", "Keeper"}

        development_events = []
        tactical_learning = []
        mentorship_events = []
        career_events = []
        from engine.coach_learning import adapt, adapt_seagull, learn_from_mentor, learn_from_coordinator
        from engine.coach_career import record_season, season_evidence, grow, caller
        for team_name, staff in active_staffs.items():
            sr = self.team_histories[team_name].season_records.get(prev_year)
            if sr is None:
                continue
            tw = sr.get("wins", 5)
            tl = sr.get("losses", 5)
            made_playoff = sr.get("playoff", False)
            won_conf = sr.get("conference_champion", False)

            hc_card = staff.get("head_coach")
            evidence = season_evidence(self.seasons.get(prev_year),team_name)

            # Compute best player overall in each area from player_cards
            best_in_area: Dict[str, int] = {"oc": 0, "dc": 0, "stc": 0}
            team_cards = player_cards.get(team_name, [])
            for pc in team_cards:
                pos = getattr(pc, "position", "")
                ovr = getattr(pc, "overall", 60)
                if pos in _OFFENSE_POS:
                    best_in_area["oc"] = max(best_in_area["oc"], ovr)
                if pos in _DEFENSE_POS:
                    best_in_area["dc"] = max(best_in_area["dc"], ovr)
                # ST: kicking-related positions (Keeper) + top kicker
                kicking = getattr(pc, "kicking", 0)
                if kicking > 0:
                    best_in_area["stc"] = max(best_in_area["stc"], ovr)

            for role, card in staff.items():
                event = record_season(card,role,prev_year,team_name,tw,tl,evidence,
                    made_playoff,won_conf,getattr(self.seasons.get(prev_year),"champion",None)==team_name,
                    self.team_prestige.get(team_name,50))
                if event is not None:
                    career_events.append(event)
                    # The promotion annuity: a season served as an assistant.
                    if role != "head_coach":
                        from engine.nil_economy import season_success
                        _succ = season_success(self, team_name, prev_year)
                        coach_money.annuity_season(
                            card, role, prev_year, 0.5 if _succ is None else _succ,
                            conference=won_conf, playoff=made_playoff,
                            champion=bool(sr.get("champion")))
                # Advance HC meter for assistants
                meter_before = card.hc_meter
                if role != "head_coach":
                    area_key = role if role in best_in_area else "oc"
                    advance_hc_meter(
                        card, tw, tl,
                        hc_card=hc_card,
                        best_player_ovr_in_area=best_in_area.get(area_key, 0),
                        made_playoff=made_playoff,
                        won_conference=won_conf,
                        rng=rng,
                    )

                # Learn from the completed season before any employment moves.
                calling_role = role if role in ("oc","dc") and caller(staff,role) is card else None
                if role == "head_coach":
                    calling_role = next((key for key in ("oc","dc") if caller(staff,key) is card),None)
                lesson = adapt(card, calling_role, team_name, prev_year, self.seasons.get(prev_year))
                if lesson is not None:
                    tactical_learning.append(lesson)
                # Seagull learning: the head coach for listing, the caller of
                # each side for how she is used.
                seagull_role = "head_coach" if role == "head_coach" else calling_role
                seagull_lesson = adapt_seagull(card, seagull_role, team_name, prev_year,
                                               self.seasons.get(prev_year))
                if seagull_lesson is not None:
                    tactical_learning.append(seagull_lesson)
                # All coaches develop their attributes each offseason
                from engine.coach_roles import POSITION_DISCIPLINE
                mentor = staff.get(POSITION_DISCIPLINE.get(role)) if role in POSITION_DISCIPLINE else None
                if event is not None and mentor is not None:
                    history = card.career_development.setdefault("unit_mentors",[])
                    history.append({"year":prev_year,"team":team_name,"coach_id":mentor.coach_id,"role":mentor.role})
                    card.career_development["unit_mentors"]=history[-40:]
                deltas = grow(card,evidence,mentor=mentor) if event is not None else {}
                development_events.append({"coach_id": card.coach_id, "team": team_name,
                    "role": role, "attribute_changes": deltas,
                    "hc_meter_gain": card.hc_meter - meter_before})
            # Learn only from completed, recorded shared seasons before hires.
            for role in ("oc", "dc"):
                if staff.get(role) is not None:
                    lesson = learn_from_mentor(staff[role], hc_card, role, team_name, prev_year)
                    if lesson is not None:
                        mentorship_events.append(lesson)
                    if caller(staff,role) is staff[role]:
                        upward = learn_from_coordinator(hc_card, staff[role], role,
                            team_name, prev_year, self.seasons.get(prev_year))
                        if upward is not None:
                            mentorship_events.append(upward)

        # Build team records for portal population
        team_records_for_portal: Dict[str, tuple] = {}
        for team_name in all_team_names:
            sr = self.team_histories[team_name].season_records.get(prev_year, {})
            team_records_for_portal[team_name] = (
                sr.get("wins", 5), sr.get("losses", 5)
            )

        # Retire after the completed season is credited, before employment offers.
        from engine.coach_career import retires
        retirements = []
        coaching_portal = CPortal(year=year)
        for team_name, staff in sorted(active_staffs.items()):
            for role, card in sorted(staff.items()):
                if retires(card,year):
                    coach_ladder.note_move(card, year=year, kind="retired", team=team_name, role=role)
                    retirements.append({"coach_id":card.coach_id,"team":team_name,"role":role,
                        "year":year,"age":card.age,"card":card.to_dict()})
                    coaching_portal.add_vacancy(team_name,role)
        retired_ids = {row["coach_id"] for row in retirements}
        from engine.position_staff import alumni_candidates, available_alumni, ensure_position_staff, personnel_report
        from engine.coaching_portal import CoachingPortalEntry
        alumni = alumni_candidates(player_cards,year,self.coaching_history)
        alumni_pool = available_alumni(self.coaching_history,year,self._coaching_staffs)
        for candidate in alumni_pool:
            coaching_portal.add_entry(CoachingPortalEntry(coach=candidate,origin_team="",
                reason="alumni_entry",year_entered=year,seeking_roles=[candidate.role]))
        # Run the coaching portal (NRMP-style matching)
        populate_coaching_portal(
            coaching_portal,
            active_staffs,
            team_records_for_portal,
            self.team_prestige,
            fired_roles=fired_roles,
            human_team=human_team,
            rng=rng, retired_ids=retired_ids,
            money=money_market,
        )

        conf_dict = self.get_conferences_dict() if self.conferences else None
        portal_changes = run_coaching_match(
            coaching_portal,
            active_staffs,
            self.team_prestige,
            team_rosters=player_cards,
            conferences=conf_dict,
            year=year,
            rng=rng,
            money=money_market,
            human_team=human_team,
        )

        # Strength and conditioning coaches with the record for it contest
        # the seats the portal filled with newcomers (engine/sc_careers.py),
        # on streams of their own, so the draws above and below are unmoved.
        from engine import sc_careers
        sc_moves = sc_careers.run(self, coaching_portal, active_staffs, self.team_prestige,
                                  year, human=human_team)

        self._coaching_staffs.update(active_staffs)
        # Establish the program school before recruiting; do not re-roll it
        # from a new random seed on the next season opening.
        from engine.coach_school_continuity import plan_schools
        from engine.game_engine import OFFENSE_STYLES, DEFENSE_STYLES
        previous = getattr(self.seasons.get(prev_year), "style_configs", {}) or {}
        school_plan = plan_schools(previous, active_staffs, previous_hc_ids,
                                   human_team, OFFENSE_STYLES, DEFENSE_STYLES)
        # A long-serving head coach can change the program's system after
        # two bad seasons on her non-specialist side (casebook case 6).
        from engine.coach_reinvention import consider as consider_reinvention
        configs_by_year = {y: getattr(self.seasons.get(y), "style_configs", {}) or {}
                           for y in (prev_year, prev_year - 1)}
        school_changes = []
        for team_name, config in sorted(school_plan.items()):
            hc = active_staffs.get(team_name, {}).get("head_coach")
            if hc is None or previous_hc_ids.get(team_name) != hc.coach_id:
                continue
            change = consider_reinvention(
                team_name, hc, config, self.team_histories, configs_by_year, year,
                {"offense": OFFENSE_STYLES, "defense": DEFENSE_STYLES},
                random.Random(f"reinvent:{year}:{team_name}"))
            if change:
                config[f"{change['side']}_style"] = change["to"]
                school_changes.append(change)
        new_positions = ensure_position_staff(self._coaching_staffs,self.team_prestige,year,active_staffs)
        # Every deal the carousel signed is priced from the market and the pools.
        money_signed = coach_money.settle_new(self, money_market, active_staffs, coaching_portal.hires)
        from engine.program_policy import program_report
        self.coaching_history[year] = {
            "money": {"pools": coaching_pools, "extensions": extensions,
                      "signed": len(money_signed),
                      "internal_promotions": [h for h in coaching_portal.hires
                                              if h.get("reason") == "internal_promotion"]},
            "program_policies": {team:program_report(staff,player_cards.get(team,[]))
                                 for team,staff in active_staffs.items()},
            "changes": coaching_changes,
            "portal_summary": coaching_portal.get_summary(),
            "portal_hires": coaching_portal.hires,
            "sc_moves": sc_moves,
            "development": development_events,
            "tactical_learning": tactical_learning,
            "mentorship": mentorship_events,
            "planned_schools": school_plan,
            "school_changes": school_changes,
            "career_development": career_events,
            "retirements": retirements,
            "alumni_candidates": alumni,
            "alumni_available": [c.coach_id for c in alumni_pool],
            "position_staff_additions": new_positions,
            "position_evaluations": {team:personnel_report(staff,player_cards.get(team,[]))
                                     for team,staff in active_staffs.items()},
        }
        result["coaching"] = self.coaching_history[year]
        return result["coaching"]

    def run_offseason(
        self,
        season: Season,
        player_cards: Dict[str, list],
        human_board: Optional[RecruitingBoard] = None,
        human_nil_offers: Optional[Dict[str, float]] = None,
        human_portal_picks: Optional[List[str]] = None,
        pool_size: int = 1500,
        rng: Optional[random.Random] = None,
    ) -> dict:
        """
        Run the full offseason cycle: prestige → NIL → portal → recruiting.

        This method should be called AFTER advance_season() to handle the
        between-seasons roster movement.  For the human team, the caller
        can provide pre-selected board/offers/portal picks (from the UI).
        If not provided, the human team is auto-managed like CPU teams.

        Args:
            season:             The just-completed Season object.
            player_cards:       Dict of team_name -> list[PlayerCard].
            human_board:        Optional pre-built RecruitingBoard for the human team.
            human_nil_offers:   Optional dict of recruit_id -> NIL amount for human team.
            human_portal_picks: Optional list of PortalEntry player_names the human picked.
            pool_size:          National recruit class size.
            rng:                Seeded Random for reproducibility.

        Returns:
            Dict with keys: "recruiting", "portal", "nil", "retention_risks",
            "graduating", "prestige".
        """
        if rng is None:
            rng = random.Random(self.current_year + 7)

        year = self.current_year  # already advanced by advance_season
        prev_year = year - 1
        result: dict = {}
        human_team = self.coach.team_name

        # ── 1. Update team prestige ──
        # Prestige now updates per-game during the season (via Season.team_prestige).
        # At offseason we apply regression toward mean so extreme values drift back,
        # then give a championship bump.  If no live prestige exists yet (first
        # season or legacy save), fall back to the old compute_team_prestige.
        from engine.nil_system import apply_season_end_regression
        for team_name, history in self.team_histories.items():
            if team_name in self.team_prestige and self.team_prestige[team_name] != 50:
                # Live prestige already moved during the season — just regress
                self.team_prestige[team_name] = apply_season_end_regression(
                    self.team_prestige[team_name],
                )
                # Championship bump (on top of whatever they earned in-season)
                if team_name == season.champion:
                    self.team_prestige[team_name] = min(
                        99, self.team_prestige[team_name] + 5
                    )
            else:
                # Fallback: legacy path for first season or saves without live prestige
                recent_wins = 5
                if prev_year in history.season_records:
                    recent_wins = history.season_records[prev_year].get("wins", 5)
                self.team_prestige[team_name] = compute_team_prestige(
                    all_time_wins=history.total_wins,
                    all_time_losses=history.total_losses,
                    championships=history.total_championships,
                    recent_wins=recent_wins,
                )
        result["prestige"] = dict(self.team_prestige)

        # ── 1a. Infrastructure decay + AI investment ──
        # Lazy-init infrastructure from team JSON files if not loaded yet.
        if not self._team_infrastructure:
            import json
            from pathlib import Path
            teams_dir = Path(__file__).parent.parent / "data" / "teams"
            for team_name in self.team_histories:
                team_file = teams_dir / f"{team_name}.json"
                if team_file.exists():
                    try:
                        with open(team_file) as f:
                            td = json.load(f)
                        infra = td.get("program_infrastructure")
                        if infra:
                            self._team_infrastructure[team_name] = dict(infra)
                    except (json.JSONDecodeError, OSError):
                        pass
                if team_name not in self._team_infrastructure:
                    # Prestige-correlated infrastructure with variance.
                    # Prestige 90 → base ~8, prestige 30 → base ~3, with ±2 noise
                    # so there's a gradient even within conferences.
                    prestige = self.team_prestige.get(team_name, 50)
                    base = max(1, min(9, int(prestige / 12) + 1))
                    self._team_infrastructure[team_name] = {
                        "facilities": max(1, min(10, base + rng.randint(-2, 2))),
                        "campus_life": max(1, min(10, base + rng.randint(-2, 2))),
                        "location": max(1, min(10, base + rng.randint(-1, 2))),
                        "coaching_development": max(1, min(10, base + rng.randint(-2, 1))),
                        "nil_program": max(1, min(10, base + rng.randint(-2, 2))),
                    }

        # Apply yearly decay (-0.1 rounded) and AI auto-investment
        for team_name, infra in self._team_infrastructure.items():
            prestige = self.team_prestige.get(team_name, 50)
            for key in list(infra.keys()):
                # Decay: everything slowly degrades without investment
                infra[key] = max(1, infra[key] - 1 if rng.random() < 0.15 else infra[key])
            # AI investment: higher-prestige programs invest more
            if team_name != human_team:
                invest_budget = max(1, prestige // 25)  # 0-3 upgrades
                upgradeable = [k for k, v in infra.items() if v < 10]
                if upgradeable:
                    targets = rng.sample(upgradeable, min(invest_budget, len(upgradeable)))
                    for key in targets:
                        infra[key] = min(10, infra[key] + 1)
        result["infrastructure"] = {tn: dict(i) for tn, i in self._team_infrastructure.items()}

        # ── 1b. Coaching staff management (V2.4 Coaching Portal) ──
        result["coaching"] = self.run_coaching_offseason(player_cards, rng=rng)

        # ── 2. Front office and NIL (engine/nil_economy.py) ──
        # GMs are booked, fired and hired; budgets are set from prestige,
        # the home market (from the program's state), results and boosters;
        # the whisperer decides who asks for more money.
        from engine import nil_economy
        # The old budget roll took two draws per program from this rng; take
        # them still so the portal and recruiting draws are unchanged.
        for _team in self.team_histories:
            rng.randint(500_000, 1_000_000)
            rng.uniform(0.90, 1.10)
        front = nil_economy.offseason_open(self, player_cards, year, season)
        nil_summary = {t: p.get_deal_summary() for t, p in self._nil_programs.items()}

        # ── 2b. Buy-game NIL bonuses ──
        # Teams that played buy games (visited a much higher-prestige team)
        # get a flat NIL pool bonus.
        buy_game_bonuses = {}
        for game in season.schedule:
            if game.is_conference_game or not game.completed:
                continue
            home_p = self.team_prestige.get(game.home_team, 50)
            away_p = self.team_prestige.get(game.away_team, 50)
            # Away team traveled to play higher-prestige home team
            if is_buy_game(away_p, home_p):
                buy_game_bonuses[game.away_team] = buy_game_bonuses.get(game.away_team, 0) + BUY_GAME_NIL_BONUS
            # Home team played a much higher-prestige away team (less common)
            if is_buy_game(home_p, away_p):
                buy_game_bonuses[game.home_team] = buy_game_bonuses.get(game.home_team, 0) + BUY_GAME_NIL_BONUS

        for team_name, bonus in buy_game_bonuses.items():
            if team_name in self._nil_programs:
                prog = self._nil_programs[team_name]
                prog.annual_budget += bonus
                prog.recruiting_pool += bonus * 0.5
                prog.portal_pool += bonus * 0.3
                prog.retention_pool += bonus * 0.2
        result["buy_game_bonuses"] = buy_game_bonuses

        # Pay sheets land in nil_history when the season starts (nil_economy.ensure).
        result["nil"] = nil_summary

        # ── 3. Retention risks (for human team) ──
        human_team = self.coach.team_name
        retention_risks: List[RetentionRisk] = []
        if human_team in player_cards:
            ht_prestige = self.team_prestige.get(human_team, 50)
            sr = self.team_histories.get(human_team, TeamHistory(team_name=human_team))
            hw = sr.season_records.get(prev_year, {}).get("wins", 5)
            retention_risks = assess_retention_risks(
                roster=player_cards[human_team],
                team_prestige=ht_prestige,
                team_wins=hw,
                rng=rng,
            )
        result["retention_risks"] = [r.to_dict() for r in retention_risks]

        # ── 4. Graduating players ──
        graduating: Dict[str, List[str]] = {}
        for team_name, cards in player_cards.items():
            grads = [c.full_name for c in cards if c.year == "Graduate"]
            if grads:
                graduating[team_name] = grads
        result["graduating"] = graduating

        # ── 5. Transfer portal ──
        team_records: Dict[str, tuple] = {}
        for team_name in player_cards:
            sr = self.team_histories.get(team_name, TeamHistory(team_name=team_name))
            rec = sr.season_records.get(prev_year, {"wins": 5, "losses": 5})
            team_records[team_name] = (rec.get("wins", 5), rec.get("losses", 5))

        from engine.position_staff import retention_bonus
        coaching_retention = {tn:retention_bonus(staff,year) for tn,staff in self._coaching_staffs.items()}
        for tn, staff in self._coaching_staffs.items():
            hc = staff.get("head_coach")
            if hc and hasattr(hc, 'classification') and hc.classification == "players_coach":
                from engine.coaching import get_classification_effects, get_sub_archetype_effects
                fx = get_classification_effects(hc)
                retention = fx.get("retention_bonus", 0.0)
                # V2.2: Stabilizer sub-archetype amplifies retention
                sub_fx = get_sub_archetype_effects(hc)
                retention *= sub_fx.get("retention_bonus_multiplier", 1.0)
                retention += sub_fx.get("portal_suppression_bonus", 0.0)
                coaching_retention[tn] += retention

        portal = TransferPortal(year=year)
        # One decision to leave, with its reasons (engine/motivation.py).
        from engine import motivation
        world, leave = motivation.offseason_decisions(
            self, player_cards, year, season,
            team_records=team_records, retention=coaching_retention,
            stay=front.get("franchise_kept") or ())
        populate_portal(portal, player_cards, team_records, rng=rng,
                       coaching_retention=coaching_retention,
                       team_prestige=self.team_prestige,
                       money_seekers=front["money_seekers"],
                       player_retention=front["player_retention"],
                       decisions=leave)
        nil_economy.tag_portal(portal, player_cards)
        pricer = nil_economy.portal_pricer(self, year)

        # CPU teams make portal offers based on actual roster needs
        team_regions = self._estimate_team_regions()

        # Target roster count per position.
        from engine.thirteen import DEPTH
        _TARGET_POS_COUNTS = {
            **DEPTH,
            "Offensive Line": 8,
            "Defensive Line": 7,
            "Halfback": 4,
            "Wingback": 4,
            "Slotback": 4,
            "Zeroback": 3,
            "Viper": 3,
            "Keeper": 3,
        }

        for team_name in self.team_histories:
            if team_name == human_team:
                continue
            prestige = self.team_prestige.get(team_name, 50)
            nil_prog = self._nil_programs.get(team_name)
            portal_budget = nil_prog.portal_pool if nil_prog else 150_000

            # Identify position needs from current roster
            roster = player_cards.get(team_name, [])
            pos_counts: Dict[str, int] = {}
            for c in roster:
                if c.year != "Graduate":
                    pos_counts[c.position] = pos_counts.get(c.position, 0) + 1
            needs = [
                pos for pos, target in _TARGET_POS_COUNTS.items()
                if pos_counts.get(pos, 0) < target
            ]
            # Always have at least one need to avoid empty targeting
            if not needs:
                needs = ["Viper", "Halfback", "Offensive Line"]

            auto_portal_offers(
                portal=portal,
                team_name=team_name,
                team_prestige=prestige,
                needs=needs,
                nil_budget=portal_budget,
                max_targets=4,
                rng=rng,
                coaching_staff=self._coaching_staffs.get(team_name),
                style_config=self.coaching_history.get(year, {}).get("planned_schools", {}).get(team_name, season.style_configs.get(team_name, {})),
                current_roster=roster,
                pricer=pricer,
                world=world,
            )

        # GMs with money left go after players who left their school for money.
        nil_economy.gm_money_offers(self, portal, player_cards, year, skip={human_team})
        # Boosters at the smaller programs go after one franchise player each.
        nil_economy.franchise_portal_offers(self, portal, year, world, human=human_team)

        # Human portal picks (instant commit)
        if human_portal_picks:
            for pname in human_portal_picks:
                for entry in portal.get_available():
                    if entry.player_name == pname:
                        portal.instant_commit(human_team, entry)
                        break

        # Resolve remaining portal entries
        portal_result = portal.resolve_all(
            team_prestige=self.team_prestige,
            team_regions=team_regions,
            rng=rng,
            world=world,
        )
        # Programs that missed offer again to the players still looking.
        from engine.transfer_portal import later_portal_rounds
        _planned = self.coaching_history.get(year, {}).get("planned_schools", {})
        later_portal_rounds(
            portal, [t for t in self.team_histories if t != human_team and t in player_cards],
            world, self.team_prestige, team_regions, year, pricer=pricer,
            staffs=self._coaching_staffs, styles={**season.style_configs, **_planned},
            budgets={t: p.portal_pool for t, p in self._nil_programs.items()})
        # Players nobody offered are drafted, weakest programs first, at slotted pay.
        from engine.transfer_portal import portal_draft
        portal_draft(portal, [t for t in self.team_histories if t in player_cards], world,
                     self.team_prestige, skip={human_team})
        portal_result = {}
        for _e in portal.entries:
            if _e.committed_to and _e.committed_to != _e.origin_team:
                portal_result.setdefault(_e.committed_to, []).append(_e)
        nil_economy.record_portal(self, portal, year, world=world)
        self.portal_history[prev_year] = {
            "transfers": portal.get_class_summary(),
            "total_entries": len(portal.entries),
        }
        result["portal"] = self.portal_history[prev_year]

        # ── 6. Recruiting ──
        scholarships: Dict[str, int] = {}
        nil_budgets: Dict[str, float] = {}
        for team_name in self.team_histories:
            # Floor of 6 keeps net-positive portal seasons from collapsing
            # to a ~3-player class; +4 covers redshirts & walk-on conversions
            # that _roster_maintenance does not charge against scholarships.
            portal_adds = len(portal_result.get(team_name, []))
            grads = len(graduating.get(team_name, []))
            portal_losses = sum(
                1 for e in portal.entries
                if e.origin_team == team_name and e.committed_to and e.committed_to != team_name
            )
            open_spots = max(6, min(12, grads + portal_losses - portal_adds + 4))
            scholarships[team_name] = open_spots

            nil_prog = self._nil_programs.get(team_name)
            nil_budgets[team_name] = nil_prog.recruiting_pool if nil_prog else 300_000

        # Build coaching recruiting scores from staff
        team_coaching_scores: Dict[str, float] = {}
        if self._coaching_staffs:
            from engine.coaching import compute_recruiting_bonus, get_sub_archetype_effects
            for tn, staff in self._coaching_staffs.items():
                score = compute_recruiting_bonus(staff)
                # V2.2: Recruiter sub-archetype boosts appeal
                hc = staff.get("head_coach")
                if hc:
                    sub_fx = get_sub_archetype_effects(hc)
                    score = min(1.0, score * sub_fx.get("recruiting_appeal_multiplier", 1.0))
                team_coaching_scores[tn] = score

        coaching_prestige_bonus = {}
        for tn, staff in self._coaching_staffs.items():
            hc = staff.get("head_coach")
            if hc and hasattr(hc, 'classification') and hc.classification == "players_coach":
                from engine.coaching import get_classification_effects
                fx = get_classification_effects(hc)
                bonus = int(fx.get("recruiting_appeal_prestige", 0))
                # V2.2: Recruiter sub-archetype prestige bonus
                sub_fx = get_sub_archetype_effects(hc)
                bonus += int(sub_fx.get("prestige_bonus", 0))
                if bonus > 0:
                    coaching_prestige_bonus[tn] = bonus

        # Build infrastructure and roster dicts for recruiting
        _team_infra: Dict[str, Dict[str, int]] = {}
        _team_rosters_for_recruit: Dict[str, list] = {}
        for tn in self.team_histories:
            # Infrastructure: stored on team data or defaults
            if hasattr(self, '_team_infrastructure') and tn in self._team_infrastructure:
                _team_infra[tn] = self._team_infrastructure[tn]
            # Roster: use player_cards if available
            if player_cards and tn in player_cards:
                _moved_out = {id(e.player_card) for e in portal.entries
                              if e.origin_team == tn and e.committed_to and e.committed_to != tn}
                _team_rosters_for_recruit[tn] = [
                    {"position": getattr(c, "position", ""), "year": getattr(c, "year", ""),
                     "overall": c.overall}
                    for c in player_cards[tn]
                    if getattr(c, "year", "") != "Graduate" and id(c) not in _moved_out
                ] + [
                    {"position": e.position, "year": e.player_card.year, "overall": e.overall}
                    for e in portal_result.get(tn, [])
                ]

        # Compute portal losses/gains per team for walk-on assignment
        _portal_losses: Dict[str, int] = {}
        _portal_gains: Dict[str, int] = {}
        for tn in self.team_histories:
            _portal_losses[tn] = sum(
                1 for e in portal.entries
                if e.origin_team == tn and e.committed_to and e.committed_to != tn
            )
            _portal_gains[tn] = len(portal_result.get(tn, []))

        # ── 6a. HS League Season Sim → Real Recruit Pool ──
        from engine.hs_league import league_summary
        from engine.college_feeder import advance_college_feeder
        hs_recruits = advance_college_feeder(self, year,
                                              list(season.teams), pool_size)
        result["hs_league"] = league_summary(self._hs_league)

        _recruit_world = motivation.World.build(
            self, _team_rosters_for_recruit, year, season,
            style_configs={**season.style_configs,
                           **self.coaching_history.get(year, {}).get("planned_schools", {})})
        recruit_result = run_full_recruiting_cycle(
            year=year,
            team_names=list(self.team_histories.keys()),
            human_team=human_team,
            human_board=human_board,
            human_nil_offers=human_nil_offers,
            team_prestige=self.team_prestige,
            team_regions=team_regions,
            scholarships_per_team=scholarships,
            nil_budgets=nil_budgets,
            pool_size=pool_size,
            rng=rng,
            team_coaching_scores=team_coaching_scores,
            coaching_prestige_bonus=coaching_prestige_bonus,
            team_infrastructure=_team_infra if _team_infra else None,
            team_rosters=_team_rosters_for_recruit if _team_rosters_for_recruit else None,
            team_portal_losses=_portal_losses,
            team_portal_gains=_portal_gains,
            hs_pool=hs_recruits,
            team_coaching_staffs=self._coaching_staffs,
            team_style_configs={**season.style_configs, **self.coaching_history.get(year, {}).get("planned_schools", {})},
            team_position_staffs=self._coaching_staffs,
            world=_recruit_world,
            dynasty=self,
            before_signing=lambda boards, all_nil, pool: nil_economy.franchise_recruit_offers(
                self, boards, all_nil, pool, year, _recruit_world),
        )
        nil_economy.record_signings(self, recruit_result["signed"],
                                    recruit_result["nil_offers"], year)

        # Store signed recruits for roster maintenance in advance_season()
        self._pending_signed_recruits = recruit_result["signed"]
        # Store full pool for stats site / commissioner mode access
        self._last_recruit_pool = recruit_result.get("pool", [])

        self.recruiting_history[year] = {
            "class_rankings": recruit_result["class_rankings"],
            "signed_count": {t: len(r) for t, r in recruit_result["signed"].items()},
            "pool_size": len(hs_recruits) if hs_recruits else pool_size,
            "signing_log": recruit_result.get("signing_log", []),
            "phase_summary": recruit_result.get("phase_summary", {}),
            "walkons": {t: len(w) for t, w in recruit_result.get("walkons", {}).items()},
            "hs_national_champion": self._hs_league.national_champion,
            "hs_state_champions": dict(self._hs_league.state_champions),
            "recruits": __import__("engine.recruiting", fromlist=["class_record"]).class_record(
                recruit_result.get("pool", []), recruit_result["signed"]),
        }
        result["recruiting"] = self.recruiting_history[year]

        result["hs_pipeline"] = self._hs_pipeline.pipeline_summary()

        # Publish HS pipeline to bridge DB for WVL preview access
        try:
            from engine.db import save_hs_pipeline
            save_hs_pipeline(
                dynasty_name=self.dynasty_name,
                pipeline_data=self._hs_pipeline.to_dict(),
            )
        except Exception:
            pass  # Bridge DB unavailable — skip

        return result

    def _estimate_team_regions(self) -> Dict[str, str]:
        """Estimate each team's geographic region from conference data."""
        # Simplified: map conference name to a region
        conf_region_map = {
            "Yankee Conference": "northeast",
            "Metro Atlantic": "mid_atlantic",
            "Great Lakes Union": "midwest",
            "Colonial Athletic": "south",
            "Gateway League": "midwest",
            "Sun Country": "texas_southwest",
            "Skyline Conference": "west_coast",
            "Pacific Rim": "west_coast",
        }
        # A program's own state decides first; the conference names above
        # are from an older league and match almost nothing now, which left
        # every program in the midwest.
        from engine.transfer_portal import _REGION_FROM_STATE
        from engine.nil_economy import home_state
        result = {}
        for conf_name, conf in self.conferences.items():
            region = conf_region_map.get(conf_name, "midwest")
            for team in conf.teams:
                by_state = _REGION_FROM_STATE.get(home_state(team, self))
                result[team] = by_state[0] if by_state else region
        return result

    def get_recruiting_history(self, year: int) -> Optional[dict]:
        """Return recruiting class results for a given year."""
        return self.recruiting_history.get(year)

    def get_portal_history(self, year: int) -> Optional[dict]:
        """Return transfer portal results for a given year."""
        return self.portal_history.get(year)

    def get_nil_history(self, year: int) -> Optional[dict]:
        """Return NIL program summaries for a given year."""
        return self.nil_history.get(year)

    def get_team_prestige(self, team_name: str) -> int:
        """Return current prestige rating for a team."""
        return self.team_prestige.get(team_name, 50)

    def attach_prestige_to_season(self, season: Season) -> None:
        """Inject live prestige tracking into a Season so it updates per-game.

        Call this after creating the Season but before simulating any games.
        The Season will mutate self.team_prestige in-place after every game
        via adjust_prestige_postgame.
        """
        season.team_prestige = self.team_prestige

    def attach_installations_to_season(self, season: Season) -> None:
        """Hand the dynasty's team installations to a new Season, so games
        update them in place and they carry into the next year (CCH-04)."""
        if not hasattr(self, "_team_installations") or self._team_installations is None:
            self._team_installations = {}
        season.team_installations = self._team_installations
        season.playbook_assignments = self.playbook_assignments
        season.dynasty_year = self.current_year

    def _record_awards_to_cards(
        self,
        honors: "SeasonHonors",
        player_cards: Dict[str, list],
        year: int,
    ) -> None:
        card_lookup: Dict[str, "PlayerCard"] = {}
        for team_name, cards in player_cards.items():
            for card in cards:
                key = f"{card.full_name}|{team_name}"
                card_lookup[key] = card

        for winner, level in honors.all_winners():
            key = f"{winner.player_name}|{winner.team_name}"
            card = card_lookup.get(key)
            if card is not None:
                card.career_awards.append({
                    "year": year,
                    "award": winner.award_name,
                    "level": level,
                    "team": winner.team_name,
                    "position": winner.position,
                })

    def _populate_career_seasons(
        self,
        season,
        player_cards: Dict[str, list],
        year: int,
    ) -> None:
        """Build season stats from completed games and log to PlayerCards."""
        from engine.player_card import SeasonStats

        card_lookup: Dict[str, "PlayerCard"] = {}
        for team_name, cards in player_cards.items():
            for card in cards:
                key = f"{card.full_name}|{team_name}"
                card_lookup[key] = card

        player_agg: Dict[str, Dict] = {}

        for game in season.schedule:
            if not game.completed or not getattr(game, "full_result", None):
                continue
            fr = game.full_result
            ps = fr.get("player_stats", {})
            for side, team_name in [("home", game.home_team), ("away", game.away_team)]:
                for p in ps.get(side, []):
                    agg_key = f"{p['name']}|{team_name}"
                    if agg_key not in player_agg:
                        player_agg[agg_key] = {
                            "team": team_name,
                            "games_played": 0,
                            "touches": 0,
                            "rushing_yards": 0,
                            "lateral_yards": 0,
                            "total_yards": 0,
                            "touchdowns": 0,
                            "fumbles": 0,
                            "laterals_thrown": 0,
                            "kick_attempts": 0,
                            "kick_makes": 0,
                            "pk_attempts": 0,
                            "pk_makes": 0,
                            "dk_attempts": 0,
                            "dk_makes": 0,
                            "tackles": 0,
                            "tfl": 0,
                            "sacks": 0,
                            "hurries": 0,
                            "return_yards": 0,
                            "st_tackles": 0,
                        }
                    a = player_agg[agg_key]
                    a["games_played"] += 1
                    a["touches"] += p.get("touches", 0)
                    a["rushing_yards"] += p.get("rushing_yards", 0)
                    a["lateral_yards"] += p.get("lateral_yards", 0)
                    a["total_yards"] += p.get("yards", 0)
                    a["touchdowns"] += p.get("tds", 0)
                    a["fumbles"] += p.get("fumbles", 0)
                    a["laterals_thrown"] += p.get("laterals_thrown", 0)
                    a["kick_attempts"] += p.get("kick_att", 0)
                    a["kick_makes"] += p.get("kick_made", 0)
                    a["pk_attempts"] += p.get("pk_att", 0)
                    a["pk_makes"] += p.get("pk_made", 0)
                    a["dk_attempts"] += p.get("dk_att", 0)
                    a["dk_makes"] += p.get("dk_made", 0)
                    a["tackles"] += p.get("tackles", 0)
                    a["tfl"] += p.get("tfl", 0)
                    a["sacks"] += p.get("sacks", 0)
                    a["hurries"] += p.get("hurries", 0)
                    a["return_yards"] += p.get("kick_return_yards", 0) + p.get("punt_return_yards", 0)
                    a["st_tackles"] += p.get("st_tackles", 0)

        for agg_key, stats in player_agg.items():
            card = card_lookup.get(agg_key)
            if card is not None and stats["games_played"] > 0:
                ss = SeasonStats(
                    season_year=year,
                    team=stats["team"],
                    games_played=stats["games_played"],
                    touches=stats["touches"],
                    rushing_yards=stats["rushing_yards"],
                    lateral_yards=stats["lateral_yards"],
                    total_yards=stats["total_yards"],
                    touchdowns=stats["touchdowns"],
                    fumbles=stats["fumbles"],
                    laterals_thrown=stats["laterals_thrown"],
                    kick_attempts=stats["kick_attempts"],
                    kick_makes=stats["kick_makes"],
                    pk_attempts=stats["pk_attempts"],
                    pk_makes=stats["pk_makes"],
                    dk_attempts=stats["dk_attempts"],
                    dk_makes=stats["dk_makes"],
                    tackles=stats["tackles"],
                    tfl=stats["tfl"],
                    sacks=stats["sacks"],
                    hurries=stats["hurries"],
                    return_yards=stats["return_yards"],
                    st_tackles=stats["st_tackles"],
                )
                card.career_seasons.append(ss)

    def get_honors(self, year: int) -> Optional[dict]:
        """Return the full SeasonHonors dict for a given year."""
        return self.honors_history.get(year)

    def get_all_americans(self, year: int) -> Optional[dict]:
        """Return All-American teams dict for a given year."""
        h = self.honors_history.get(year)
        if not h:
            return None
        return {
            "first_team": h.get("all_american_first"),
            "second_team": h.get("all_american_second"),
        }

    def get_all_conference(self, year: int, conference_name: str) -> Optional[dict]:
        """Return All-Conference team dict for a given year and conference."""
        h = self.honors_history.get(year)
        if not h:
            return None
        return h.get("all_conference_teams", {}).get(conference_name)

    def get_individual_award(self, year: int, award_name: str) -> Optional[dict]:
        """Return a specific individual award winner dict for a given year."""
        h = self.honors_history.get(year)
        if not h:
            return None
        for a in h.get("individual_awards", []):
            if a.get("award_name") == award_name:
                return a
        return None

    def get_injury_report(self, year: int) -> Optional[dict]:
        """Return the injury report for a given year."""
        return self.injury_history.get(year)

    def dev_ledger(self) -> Dict[str, dict]:
        """Staff development ledger by player id (engine/dev_stock.py).

        Older saves have none; it starts empty and fills next offseason."""
        ledger = getattr(self, "dev_stock_ledger", None)
        if ledger is None:
            ledger = self.dev_stock_ledger = {}
        return ledger

    def get_development_events(self, year: int) -> List[dict]:
        """Return notable development events for a given offseason year."""
        return self.development_history.get(year, [])

    def _update_rivalry_ledger(self, season: Season):
        """Update head-to-head rivalry records from completed season games."""
        rivalry_pairs = set()
        for team, rivals in self.rivalries.items():
            for r in Season._rivalry_list(rivals.get("conference")):
                rivalry_pairs.add(tuple(sorted([team, r])))
            for r in Season._rivalry_list(rivals.get("non_conference")):
                rivalry_pairs.add(tuple(sorted([team, r])))

        for game in season.schedule:
            if not game.completed:
                continue
            pair = tuple(sorted([game.home_team, game.away_team]))
            if pair not in rivalry_pairs:
                continue

            ledger_key = f"{pair[0]}|{pair[1]}"
            if ledger_key not in self.rivalry_ledger:
                self.rivalry_ledger[ledger_key] = {
                    "team_a": pair[0],
                    "team_b": pair[1],
                    "wins": {pair[0]: 0, pair[1]: 0},
                    "seasons_played": [],
                    "current_streak": {"team": None, "count": 0},
                    "last_result": None,
                }

            entry = self.rivalry_ledger[ledger_key]
            year = self.current_year
            if year not in entry["seasons_played"]:
                entry["seasons_played"].append(year)

            if game.home_score is not None and game.away_score is not None:
                if game.home_score > game.away_score:
                    winner = game.home_team
                elif game.away_score > game.home_score:
                    winner = game.away_team
                else:
                    winner = None

                if winner:
                    entry["wins"][winner] = entry["wins"].get(winner, 0) + 1
                    if entry["current_streak"]["team"] == winner:
                        entry["current_streak"]["count"] += 1
                    else:
                        entry["current_streak"] = {"team": winner, "count": 1}

                entry["last_result"] = {
                    "winner": winner,
                    "home": game.home_team,
                    "away": game.away_team,
                    "home_score": game.home_score,
                    "away_score": game.away_score,
                    "year": year,
                }

    def _update_record_book(self, year: int, season: Season):
        """Update record book with new season results"""
        standings = season.get_standings_sorted()

        # Check single-season records
        for record in standings:
            # Most wins
            if record.wins > self.record_book.most_wins_season["wins"]:
                self.record_book.most_wins_season = {
                    "team": record.team_name,
                    "wins": record.wins,
                    "year": year,
                }

            # Most points
            if record.points_for > self.record_book.most_points_season["points"]:
                self.record_book.most_points_season = {
                    "team": record.team_name,
                    "points": record.points_for,
                    "year": year,
                }

            # Best defense (fewest PPG allowed)
            ppg_allowed = record.points_against / max(1, record.games_played)
            if ppg_allowed < self.record_book.best_defense_season["ppg_allowed"]:
                self.record_book.best_defense_season = {
                    "team": record.team_name,
                    "ppg_allowed": ppg_allowed,
                    "year": year,
                }

            # Highest OPI
            if record.avg_opi > self.record_book.highest_opi_season["opi"]:
                self.record_book.highest_opi_season = {
                    "team": record.team_name,
                    "opi": record.avg_opi,
                    "year": year,
                }

            # Most chaos
            if record.avg_chaos > self.record_book.most_chaos_season["chaos"]:
                self.record_book.most_chaos_season = {
                    "team": record.team_name,
                    "chaos": record.avg_chaos,
                    "year": year,
                }

        # Check all-time records
        for team_name, history in self.team_histories.items():
            # Most championships
            if history.total_championships > self.record_book.most_championships["championships"]:
                self.record_book.most_championships = {
                    "team": team_name,
                    "championships": history.total_championships,
                }

            # Highest win percentage (minimum 20 games)
            total_games = history.total_wins + history.total_losses
            if total_games >= 20:
                if history.win_percentage > self.record_book.highest_win_percentage["win_pct"]:
                    self.record_book.highest_win_percentage = {
                        "team": team_name,
                        "win_pct": history.win_percentage,
                        "games": total_games,
                    }

        # Coaching records
        if self.coach.career_wins > self.record_book.most_coaching_wins["wins"]:
            self.record_book.most_coaching_wins = {
                "coach": self.coach.name,
                "wins": self.coach.career_wins,
            }

        if self.coach.championships > self.record_book.most_coaching_championships["championships"]:
            self.record_book.most_coaching_championships = {
                "coach": self.coach.name,
                "championships": self.coach.championships,
            }

    def simulate_history(
        self,
        num_years: int,
        teams_dir: str,
        games_per_team: int = 10,
        playoff_size: int = 8,
        progress_callback=None,
    ):
        """
        Simulate N years of league history on the full game engine.

        Every game is a real engine game (about three minutes a history year
        for the 205 team league); only records and titles are kept.

        Populates team histories with win/loss records, championship years,
        and best/worst seasons. The coach does NOT accumulate stats.

        Args:
            num_years:          How many seasons of history to generate (1-100)
            teams_dir:          Path to data/teams/ directory
            games_per_team:     Games per team each season (default 10)
            playoff_size:       Playoff field size (default 8)
            progress_callback:  Optional callable(year, total) for UI updates
        """
        all_teams = load_teams_from_directory(teams_dir, fresh=True)
        conf_dict = self.get_conferences_dict()

        original_year = self.current_year
        history_start = original_year - num_years

        rng = random.Random(stable_hash(f"history_{self.dynasty_name}") % 999999)

        for i, year in enumerate(range(history_start, original_year)):
            result = history_season(
                teams=all_teams,
                conferences=conf_dict,
                games_per_team=games_per_team,
                rng=rng,
                playoff_size=playoff_size,
            )

            champion = result["champion"]

            for team_name in all_teams:
                if team_name not in self.team_histories:
                    continue
                history = self.team_histories[team_name]

                rec = result.get("_records", {}).get(team_name)
                if rec:
                    wins = rec["wins"]
                    losses = rec["losses"]
                    pf = rec["pf"]
                    pa = rec["pa"]
                else:
                    wins = rng.randint(3, 9)
                    losses = games_per_team - wins
                    pf = wins * 28.0 + rng.gauss(0, 20)
                    pa = losses * 28.0 + rng.gauss(0, 20)

                history.total_wins += wins
                history.total_losses += losses
                history.total_points_for += pf
                history.total_points_against += pa

                history.season_records[year] = {
                    "wins": wins,
                    "losses": losses,
                    "points_for": round(pf, 1),
                    "points_against": round(pa, 1),
                }

                if wins > history.best_season_wins:
                    history.best_season_wins = wins
                    history.best_season_year = year

                if team_name == champion:
                    history.total_championships += 1
                    history.championship_years.append(year)
                elif team_name == result.get("runner_up"):
                    history.finalist_years.append(year)
                elif team_name in result.get("final_four", []):
                    history.final_four_years.append(year)

                if team_name in result.get("_playoff_teams", set()):
                    history.total_playoff_appearances += 1

                if team_name in result.get("_conf_champs", set()):
                    history.conference_title_years.append(year)

            if progress_callback:
                progress_callback(i + 1, num_years)

        self.current_year = original_year

    def get_team_history(self, team_name: str) -> Optional[TeamHistory]:
        """Get historical record for a team"""
        return self.team_histories.get(team_name)

    def get_awards_for_year(self, year: int) -> Optional[SeasonAwards]:
        """Get awards for a specific year"""
        return self.awards_history.get(year)

    def get_conference_standings(self, conference_name: str, year: int) -> List[TeamRecord]:
        """Get standings for a specific conference in a specific year"""
        if year not in self.seasons:
            return []

        season = self.seasons[year]
        conference = self.conferences.get(conference_name)
        if not conference:
            return []

        # Filter standings to only teams in this conference
        conference_standings = [
            record for record in season.standings.values()
            if record.team_name in conference.teams
        ]

        # Sort by win%, then point differential
        return sorted(
            conference_standings,
            key=lambda r: (r.win_percentage, r.point_differential),
            reverse=True
        )

    def save(self, filepath: str):
        """Save dynasty to JSON file"""
        from engine.coaching import CoachCard
        data = {
            "dynasty_name": self.dynasty_name,
            "coach": asdict(self.coach),
            "current_year": self.current_year,
            "conferences": {name: asdict(conf) for name, conf in self.conferences.items()},
            "team_histories": {name: asdict(history) for name, history in self.team_histories.items()},
            "awards_history": {year: asdict(awards) for year, awards in self.awards_history.items()},
            "record_book": asdict(self.record_book),
            "coaching_staffs": {
                team_name: {
                    role: (card.to_dict() if isinstance(card, CoachCard) else card)
                    for role, card in staff.items()
                }
                for team_name, staff in self._coaching_staffs.items()
            } if self._coaching_staffs else {},
            "coaching_history": {str(k): v for k, v in self.coaching_history.items()},
            "team_installations": dict(getattr(self, "_team_installations", {}) or {}),
            "playbook_assignments": self.playbook_assignments,
            "pending_computer_books": self.pending_computer_books,
            "bonus_possessions": bool(getattr(self, "bonus_possessions", False)),
            "seventh_down_flags": bool(getattr(self, "seventh_down_flags", False)),
            "elects": bool(getattr(self, "elects", False)),
            "dev_stock_ledger": self.dev_ledger(),
            "nil_state": getattr(self, "nil_state", None) or {},
        }

        if self._hs_league is not None:
            data["hs_league_state"] = self._hs_league.save_state()
        if self._hs_pipeline is not None:
            data["hs_pipeline_state"] = self._hs_pipeline.save_state()

        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)

    @classmethod
    def load(cls, filepath: str) -> 'Dynasty':
        """Load dynasty from JSON file"""
        with open(filepath, 'r') as f:
            data = json.load(f)

        # Reconstruct dynasty (simplified)
        dynasty = cls(
            dynasty_name=data["dynasty_name"],
            coach=Coach(**data["coach"]),
            current_year=data["current_year"],
        )

        # Reconstruct conferences
        for name, conf_data in data["conferences"].items():
            dynasty.conferences[name] = Conference(**conf_data)

        # Reconstruct team histories
        for name, history_data in data["team_histories"].items():
            dynasty.team_histories[name] = TeamHistory(**history_data)

        # Reconstruct awards
        for year, awards_data in data["awards_history"].items():
            dynasty.awards_history[int(year)] = SeasonAwards(**awards_data)

        # Reconstruct record book
        dynasty.record_book = RecordBook(**data["record_book"])

        # Reconstruct coaching staffs
        if "coaching_staffs" in data and data["coaching_staffs"]:
            from engine.coaching import CoachCard
            for team_name, staff_data in data["coaching_staffs"].items():
                dynasty._coaching_staffs[team_name] = {
                    role: CoachCard.from_dict(card_data)
                    for role, card_data in staff_data.items()
                }

        # Reconstruct coaching history
        if "coaching_history" in data:
            dynasty.coaching_history = {int(k): v for k, v in data["coaching_history"].items()}

        # CCH-04 team installations (older saves have none: tracking starts
        # at the next game with the staff then in place).
        from engine.team_installation import ensure_installation
        dynasty.playbook_assignments = data.get("playbook_assignments") or {}
        dynasty.pending_computer_books = data.get("pending_computer_books") or []
        dynasty.bonus_possessions = bool(data.get("bonus_possessions", False))
        dynasty.seventh_down_flags = bool(data.get("seventh_down_flags", False))
        dynasty.elects = bool(data.get("elects", False))
        dynasty.dev_stock_ledger = data.get("dev_stock_ledger") or {}
        dynasty.nil_state = data.get("nil_state") or {}
        dynasty._team_installations = {
            name: ensure_installation(rec, name)
            for name, rec in (data.get("team_installations") or {}).items() if rec
        }

        if data.get("hs_league_state") is not None:
            from engine.hs_league import HSLeague
            dynasty._hs_league = HSLeague.from_save_state(data["hs_league_state"])
        if data.get("hs_pipeline_state") is not None:
            from engine.recruiting import HSRecruitingPipeline
            dynasty._hs_pipeline = HSRecruitingPipeline.from_save_state(data["hs_pipeline_state"])

        return dynasty


    def export_graduating_class(self, season: Season, filepath: str) -> int:
        """Export graduating seniors/graduates from the current season as a JSON file.

        This produces a free agent pool that can be imported into the WVL.

        Args:
            season: Completed Season with team rosters
            filepath: Where to write the JSON export

        Returns:
            Number of players exported
        """
        from engine.player_card import player_to_card

        graduates = []
        for team_name, team in season.teams.items():
            for player in team.players:
                year = getattr(player, 'year', '')
                if year in ('Senior', 'Graduate'):
                    card = player_to_card(player, team_name)
                    card_dict = card.to_dict()
                    card_dict["graduating_from"] = team_name
                    graduates.append(card_dict)

        with open(filepath, "w") as f:
            json.dump(graduates, f, indent=2)

        return len(graduates)

    def export_dynasty_classes(
        self,
        season: Season,
        filepath: str,
        years: Optional[List[str]] = None,
    ) -> dict:
        """Export CVL roster classes as a year-agnostic JSON bundle for WVL import.

        Unlike export_graduating_class() which only exports seniors tied to a
        specific season, this produces a portable bundle containing full roster
        data organised by class year (Freshman/Sophomore/Junior/Senior).  The
        export intentionally omits the dynasty calendar year so it can be
        imported into any WVL dynasty regardless of what year that dynasty is in.

        Args:
            season: Completed Season with team rosters.
            filepath: Where to write the JSON export.
            years: Optional filter — e.g. ["Senior", "Junior"] to export only
                   those classes.  Defaults to all four class years.

        Returns:
            Summary dict with counts per class year and total.
        """
        from engine.player_card import player_to_card

        valid_years = years or ["Freshman", "Sophomore", "Junior", "Senior"]
        bundle: dict = {
            "format": "viperball_dynasty_class_export",
            "format_version": 1,
            "classes": {},
            "metadata": {
                "dynasty_name": self.dynasty_name,
                "source_league": "CVL",
                "total_teams": len(season.teams),
            },
        }

        counts: Dict[str, int] = {}
        for class_year in valid_years:
            players_in_class: list = []
            for team_name, team in season.teams.items():
                conf = self.get_team_conference(team_name)
                prestige = self.team_prestige.get(team_name, 50)
                for player in team.players:
                    py = getattr(player, 'year', '')
                    if py == class_year or (class_year == "Senior" and py == "Graduate"):
                        card = player_to_card(player, team_name)
                        d = card.to_dict()
                        # Strip dynasty-specific calendar year data
                        d.pop("age", None)
                        d.pop("pro_team", None)
                        d.pop("pro_status", None)
                        d.pop("contract_years", None)
                        d.pop("contract_salary", None)
                        # Add portable college metadata
                        d["college_team"] = team_name
                        d["conference"] = conf
                        d["college_prestige"] = prestige
                        d["class_year"] = class_year
                        players_in_class.append(d)
            # Sort by overall descending within each class
            players_in_class.sort(
                key=lambda p: p.get("ratings", {}).get("overall", 0),
                reverse=True,
            )
            bundle["classes"][class_year] = players_in_class
            counts[class_year] = len(players_in_class)

        bundle["metadata"]["counts"] = counts
        bundle["metadata"]["total_players"] = sum(counts.values())

        import os
        os.makedirs(os.path.dirname(filepath) or ".", exist_ok=True)
        with open(filepath, "w") as f:
            json.dump(bundle, f, indent=2)

        return counts

    def export_multi_year_classes(
        self,
        filepath: str,
        year_count: int = 4,
        pool_size: int = 1500,
        rng: Optional[random.Random] = None,
    ) -> dict:
        """Export multiple future recruit classes for WVL intake preview.

        Generates year_count upcoming recruiting classes using the same
        engine as dynasty recruiting but labels them as relative intake
        years (intake_1, intake_2, ...) rather than absolute calendar years.
        This lets a WVL dynasty import them and assign them to whatever
        future seasons it wants.

        Args:
            filepath: Where to write the JSON export.
            year_count: Number of future classes to generate (default 4).
            pool_size: Recruits per class.
            rng: Seeded Random for reproducibility.

        Returns:
            Summary dict with counts per intake year.
        """
        if rng is None:
            rng = random.Random(self.current_year + 42)

        bundle: dict = {
            "format": "viperball_future_classes_export",
            "format_version": 1,
            "intake_classes": {},
            "metadata": {
                "dynasty_name": self.dynasty_name,
                "source_league": "CVL",
                "classes_generated": year_count,
            },
        }

        counts: Dict[str, int] = {}
        for i in range(1, year_count + 1):
            label = f"intake_{i}"
            seed = rng.randint(0, 999_999)
            pool = generate_recruit_class(
                year=seed, size=pool_size, rng=random.Random(seed),
            )
            players: list = []
            for recruit in pool:
                d = recruit.to_dict()
                # Add the true attributes so WVL import has full data
                d["true_attributes"] = {
                    "speed": recruit.true_speed,
                    "stamina": recruit.true_stamina,
                    "agility": recruit.true_agility,
                    "power": recruit.true_power,
                    "awareness": recruit.true_awareness,
                    "hands": recruit.true_hands,
                    "kicking": recruit.true_kicking,
                    "kick_power": recruit.true_kick_power,
                    "kick_accuracy": recruit.true_kick_accuracy,
                    "lateral_skill": recruit.true_lateral_skill,
                    "tackling": recruit.true_tackling,
                }
                d["intake_year"] = label
                players.append(d)
            bundle["intake_classes"][label] = players
            counts[label] = len(players)

        bundle["metadata"]["counts"] = counts
        bundle["metadata"]["total_players"] = sum(counts.values())

        import os
        os.makedirs(os.path.dirname(filepath) or ".", exist_ok=True)
        with open(filepath, "w") as f:
            json.dump(bundle, f, indent=2)

        return counts


def create_dynasty(
    dynasty_name: str,
    coach_name: str,
    coach_team: str,
    starting_year: int = 2026,
    games_per_team: int = 12,
    playoff_size: int = 8,
    bowl_count: int = 4,
) -> Dynasty:
    """
    Create a new dynasty

    Args:
        dynasty_name: Name of the dynasty (e.g., "My Viperball Dynasty")
        coach_name: Name of the coach (user)
        coach_team: Team the coach is managing
        starting_year: First year of the dynasty

    Returns:
        Dynasty object ready for season simulation
    """
    coach = Coach(name=coach_name, team_name=coach_team)

    return Dynasty(
        dynasty_name=dynasty_name,
        coach=coach,
        current_year=starting_year,
        games_per_team=games_per_team,
        playoff_size=playoff_size,
        bowl_count=bowl_count,
    )
