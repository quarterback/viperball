"""
Viperball Recruiting System

Generates high-school recruit classes, manages scouting, offers, and
commitments for dynasty mode.  Also provides a lighter "quick recruit"
path used by one-off season mode (transfer portal only).

Key concepts:
- Each offseason a national recruit pool is generated (configurable size).
- Recruits have revealed / hidden attributes — scouting uncovers hidden ones.
- Teams extend offers from a limited scholarship budget.
- Recruits decide based on team prestige, program fit, geography, and NIL.
- Signing day resolves all uncommitted recruits.

Usage (dynasty):
    from engine.recruiting import (
        generate_recruit_class, RecruitingBoard, Scout, Recruit
    )

    pool = generate_recruit_class(year=2027, size=300, rng=rng)
    board = RecruitingBoard(team_name="Gonzaga", scholarships=8)
    board.scout(pool[0], level="full")
    board.offer(pool[0])
    board.simulate_decisions(team_prestige=75, nil_budget=500_000, rng=rng)
"""

from __future__ import annotations

import random
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from engine.player_card import PlayerCard, _get_position_weights
from engine import thirteen as XIII
from scripts.generate_names import load_name_pools, REGION_TO_ORIGIN, INTERNATIONAL_BASELINE
from scripts.feeder_markets import COUNTRY_BY_CODE, FEEDER_MARKETS, feeder_hometown
from engine.stable_hash import stable_hash


# ──────────────────────────────────────────────
# FICTIONAL RECRUITING NETWORK
# ──────────────────────────────────────────────

RECRUITING_NETWORK_NAME = "ViperScout"          # Like 247Sports / Rivals
RECRUITING_NETWORK_TAGLINE = "The Source for Viperball Recruiting"
CRYSTAL_BALL_NAME = "StrikePrediction"          # Like 247Sports Crystal Ball
RECRUIT_RANKINGS_NAME = "ViperScout Top 1500"   # Like Rivals250 / 247Sports Top247


# ──────────────────────────────────────────────
# POSITIONS / ARCHETYPES (mirrors generate_rosters)
# ──────────────────────────────────────────────

POSITIONS = [
    "Zeroback",
    "Halfback",
    "Wingback",
    "Slotback",
    "Viper",
    "Keeper",
    "Offensive Line",
    "Defensive Line",
    *XIII.POSITIONS,
]

# Position distribution for a recruit class (roughly mirrors roster needs)
_POSITION_WEIGHTS_POOL: List[Tuple[str, float]] = [
    ("Offensive Line", 0.22),
    ("Defensive Line", 0.19),
    ("Halfback", 0.11),
    ("Wingback", 0.11),
    ("Slotback", 0.11),
    ("Zeroback", 0.08),
    ("Viper", 0.08),
    ("Keeper", 0.10),
    *((role, .055) for role in XIII.POSITIONS),
]

_REGIONS = [
    "northeast", "mid_atlantic", "south", "midwest",
    "west_coast", "texas_southwest",
]

_INTL_REGIONS = list(INTERNATIONAL_BASELINE)


def _pick_position(rng: random.Random) -> str:
    positions, weights = zip(*_POSITION_WEIGHTS_POOL)
    return rng.choices(positions, weights=weights, k=1)[0]


def _pick_region(rng: random.Random) -> str:
    """Draw the standalone recruit population from domestic and supported international markets."""
    if rng.random() < 0.41:
        return rng.choice(_REGIONS)
    markets = list(FEEDER_MARKETS)
    return rng.choices(markets, weights=[INTERNATIONAL_BASELINE.get(k, 0) for k in markets], k=1)[0]


# ──────────────────────────────────────────────
# ACADEMIC / ADMISSIONS SYSTEM
# ──────────────────────────────────────────────

# Academic prestige tiers — determines minimum GPA/SAT for admission.
# Higher academic prestige = stricter admissions floor.
# admissions_flex: how much the athletic department can bend the rules.
# High flex (0.8+) = basically anyone who's eligible can get in.
# Low flex (0.2) = strict academic standards, limited exceptions.
#
# Tiers:
#   elite_academic:    Stanford, service academies, Ivy-tier (GPA 3.2+, SAT 1200+)
#   high_academic:     Duke, Northwestern, Vanderbilt (GPA 2.8+, SAT 1050+)
#   above_average:     Most P5 schools (GPA 2.5+, SAT 950+)
#   standard:          Average D1 (GPA 2.3+, SAT 880+)  — NCAA floor
#   flexible:          Open admission / JUCO pathway (GPA 2.0+, SAT 800+)

ACADEMIC_TIERS = {
    "elite_academic":  {"gpa_floor": 3.2, "sat_floor": 1200, "admissions_flex": 0.15, "label": "Elite Academic"},
    "high_academic":   {"gpa_floor": 2.8, "sat_floor": 1050, "admissions_flex": 0.30, "label": "High Academic"},
    "above_average":   {"gpa_floor": 2.5, "sat_floor": 950,  "admissions_flex": 0.55, "label": "Above Average"},
    "standard":        {"gpa_floor": 2.3, "sat_floor": 880,  "admissions_flex": 0.75, "label": "Standard"},
    "flexible":        {"gpa_floor": 2.0, "sat_floor": 800,  "admissions_flex": 0.90, "label": "Flexible"},
}

# Schools with known academic prestige. Unlisted schools default to prestige-based tier.
_ACADEMIC_TIER_OVERRIDES = {
    # Elite academic (strict admissions)
    "Stanford": "elite_academic",
    "Air Force": "elite_academic",
    "Army": "elite_academic",
    "Navy": "elite_academic",
    "Notre Dame": "high_academic",
    "Duke": "high_academic",
    "Northwestern": "high_academic",
    "Vanderbilt": "high_academic",
    "Rice": "high_academic",
    "Wake Forest": "high_academic",
    "Boston College": "high_academic",
    "Virginia": "high_academic",
    "Michigan": "high_academic",
    "UCLA": "above_average",
    "USC": "above_average",
    "Georgia Tech": "above_average",
    "Wisconsin": "above_average",
    "Florida": "above_average",
    "North Carolina": "above_average",
    "Cal": "above_average",
    "Ohio State": "above_average",
    "Penn State": "above_average",
    "Texas": "above_average",
}


def get_school_academics(
    team_name: str,
    team_data: Optional[Dict] = None,
) -> Tuple[float, int]:
    """Get a school's median GPA and median VAT score.

    Reads from team JSON data (median_gpa, median_vat fields).
    Falls back to defaults if not found.

    Returns (median_gpa, median_vat).
    """
    if team_data and isinstance(team_data, dict):
        ti = team_data.get("team_info", {})
        gpa = ti.get("median_gpa", 3.0)
        vat = ti.get("median_vat", 1050)
        return (gpa, vat)

    # Fallback for known overrides
    if team_name in _ACADEMIC_TIER_OVERRIDES:
        tier = _ACADEMIC_TIER_OVERRIDES[team_name]
        t = ACADEMIC_TIERS[tier]
        return (t["gpa_floor"] + 0.3, t["sat_floor"] + 100)

    return (3.0, 1050)


def get_academic_tier(
    team_name: str,
    prestige: int = 50,
    team_data: Optional[Dict] = None,
) -> str:
    """Determine a team's academic tier from their median GPA and VAT.

    Computed from the actual median_gpa / median_vat stored on the team,
    falling back to the override map and prestige-based assignment.
    """
    # 1. Try to compute from actual school medians
    if team_data and isinstance(team_data, dict):
        ti = team_data.get("team_info", {})
        gpa = ti.get("median_gpa")
        vat = ti.get("median_vat")
        if gpa is not None and vat is not None:
            if gpa >= 3.65 and vat >= 1350:
                return "elite_academic"
            elif gpa >= 3.40 and vat >= 1250:
                return "high_academic"
            elif gpa >= 3.15 and vat >= 1100:
                return "above_average"
            elif gpa >= 2.80 and vat >= 950:
                return "standard"
            else:
                return "flexible"

    # 2. Check override map
    if team_name in _ACADEMIC_TIER_OVERRIDES:
        return _ACADEMIC_TIER_OVERRIDES[team_name]

    # 3. Prestige-based fallback
    if prestige >= 80:
        return "above_average"
    elif prestige >= 40:
        return "standard"
    else:
        return "flexible"


def check_academic_eligibility(
    recruit_gpa: float,
    recruit_sat: int,
    team_name: str,
    team_prestige: int = 50,
    team_data: Optional[Dict] = None,
    rng: Optional[random.Random] = None,
) -> bool:
    """Check if a recruit meets a school's academic requirements.

    Uses the school's median GPA/VAT to set the floor. A recruit needs to
    be within striking distance of the median — the further below, the less
    likely admissions will bend.

    The floor is set at ~0.5 below median GPA and ~200 below median VAT.
    Schools with lower medians inherently have lower floors.
    """
    if rng is None:
        rng = random.Random()

    # Get school's actual medians
    school_gpa, school_vat = get_school_academics(team_name, team_data)

    # Floor = median minus a buffer (athletes get some slack)
    # Higher-median schools have higher floors naturally
    gpa_floor = school_gpa - 0.50    # e.g., 3.5 median → 3.0 floor
    sat_floor = school_vat - 200      # e.g., 1300 median → 1100 floor

    # NCAA absolute minimum
    gpa_floor = max(2.0, gpa_floor)
    sat_floor = max(800, sat_floor)

    gpa_ok = recruit_gpa >= gpa_floor
    sat_ok = recruit_sat >= sat_floor

    if gpa_ok and sat_ok:
        return True

    # Below the floor — how far?
    gpa_gap = max(0, gpa_floor - recruit_gpa)
    sat_gap = max(0, sat_floor - recruit_sat)
    gpa_severity = min(1.0, gpa_gap / 0.5)
    sat_severity = min(1.0, sat_gap / 200)
    severity = max(gpa_severity, sat_severity)

    # Flex is inverse of academic prestige — lower-median schools bend more
    # Elite (median 3.7+): flex ~0.15, Flexible (median 2.7): flex ~0.85
    flex = max(0.10, min(0.90, 1.0 - (school_gpa - 2.3) * 0.5))

    admit_chance = flex * (1.0 - severity * 0.8)
    return rng.random() < admit_chance


# APR-style Academic Progress Rate for teams
# Tracks how many players are academically eligible each year.
# 100% = perfect (everyone eligible), <92.5% = NCAA penalty zone

def compute_team_apr(
    roster_gpas: List[float],
    roster_academic_risks: Optional[List[str]] = None,
) -> float:
    """Compute a team's APR from roster GPAs.

    Real NCAA APR is based on eligibility + retention over 4 years.
    Simplified: % of roster with GPA >= 2.0 (eligible) with bonus
    for high performers.

    Returns 0-100 score. NCAA penalty zone is below 92.5.
    """
    if not roster_gpas:
        return 100.0

    eligible = sum(1 for g in roster_gpas if g >= 2.0)
    total = len(roster_gpas)
    base_rate = (eligible / total) * 100

    # Bonus for academic excellence (team-wide GPA above 2.7)
    avg_gpa = sum(roster_gpas) / total
    if avg_gpa >= 3.5:
        base_rate = min(100, base_rate + 3.0)
    elif avg_gpa >= 3.0:
        base_rate = min(100, base_rate + 1.5)
    elif avg_gpa >= 2.7:
        base_rate = min(100, base_rate + 0.5)

    return round(base_rate, 1)


# ──────────────────────────────────────────────
# RECRUIT
# ──────────────────────────────────────────────

@dataclass
class Recruit:
    """A high-school (or junior-college) prospect."""

    # Identity
    recruit_id: str
    first_name: str
    last_name: str
    position: str
    region: str           # geographic pipeline key
    hometown: str         # "City, ST" or "City, Country"
    high_school: str

    height: str
    weight: int

    # Star rating (1-5) — this is always visible
    stars: int

    # True attributes (hidden until scouted)
    true_speed: int
    true_stamina: int
    true_agility: int
    true_power: int
    true_awareness: int
    true_hands: int
    true_kicking: int
    true_kick_power: int
    true_kick_accuracy: int
    true_lateral_skill: int
    true_tackling: int

    true_potential: int     # 1-5
    true_development: str   # normal / quick / slow / late_bloomer
    true_work_rate: int = 0  # 0 = derive from stamina (older saves)

    # ── Mental / Academic attributes ──────────
    # Field intelligence: how smart the player is ON the field.
    # Reads defenses, finds holes, makes adjustments in real time.
    # Correlates loosely with awareness but is separate — a player can
    # have high awareness (technique) but low field IQ (instincts).
    field_intelligence: int = 50   # 25-95

    # Coachability: how well the player responds to coaching.
    # High coachability + right coach = faster development, higher ceiling.
    # Low coachability = talent ceiling is harder to reach regardless of coach.
    coachability: int = 50         # 25-95

    # Academic profile — realistic bell curves with outliers
    gpa: float = 3.0              # 1.5-4.0 (weighted GPA)
    sat_score: int = 1050         # 600-1600

    # Academic eligibility: computed from GPA + SAT
    # ~0.5% of all recruits end up academically ineligible (NCAA Clearinghouse fail)
    academic_risk: str = "clear"   # "clear" | "ineligible"

    # Scouted attributes — None means "not yet scouted"
    scouted_attrs: Dict[str, int] = field(default_factory=dict)
    scout_level: str = "none"  # none / basic / full

    # Recruiting state
    interest: Dict[str, int] = field(default_factory=dict)   # team_name -> 0-100
    offers: List[str] = field(default_factory=list)           # team_names that offered
    committed_to: Optional[str] = None
    signed: bool = False

    # Phased signing state
    signing_phase: Optional[str] = None   # "early", "regular", "post_bowl", "walkon"
    signing_week: int = 0                 # week within phase when player signed
    is_walkon: bool = False               # True if assigned as walk-on (no scholarship)

    # Shortlist / decision timeline (like 247Sports/Rivals/On3 recruit cards)
    top_schools: List[str] = field(default_factory=list)       # top-5 list (narrowed from all offers)
    finalist_schools: List[str] = field(default_factory=list)  # top-3 finalists
    school_interest: Dict[str, str] = field(default_factory=dict)  # team -> "hot"/"warm"/"cool" (247-style)
    decision_speed: str = "normal"     # "early_decider", "normal", "late_decider"
    decision_date: Optional[str] = None   # announced decision date (e.g. "Early Signing Day")
    status: str = "uncommitted"        # "uncommitted", "committed", "signed", "decommitted", "walkon"
    crystal_ball: Dict[str, float] = field(default_factory=dict)  # team_name -> prediction % (StrikePrediction)
    timeline: List[Dict] = field(default_factory=list)  # [{"event": "...", "phase": "...", "week": int}]

    # Preferences (affect decision weights)
    prefers_prestige: float = 0.5    # 0-1: how much prestige matters
    prefers_geography: float = 0.3   # 0-1: how much being close to home matters
    prefers_nil: float = 0.2         # 0-1: how much NIL money matters
    prefers_coaching: float = 0.15   # 0-1: how much coaching quality matters
    prefers_facilities: float = 0.15 # 0-1: how much facilities/campus/location matters
    prefers_playing_time: float = 0.1  # 0-1: how much starting opportunity matters
    prefers_program_success: float = 0.3  # 0-1: how much recent W/L success matters
    prefers_academics: float = 0.0       # 0-1: how much school academic reputation matters
                                          # Most kids: 0-0.05. High-GPA kids: up to 0.25.
                                          # Small factor — just another dice roll, not a dealbreaker.

    # Dreamsheet — aspirational schools the recruit WANTS to attend.
    # Separate from offers/interest: a kid can dream of playing for Alabama
    # but Alabama might never offer. Or a blue blood might be on their sheet
    # and actually comes calling. The mismatch between dreams and reality
    # is part of what makes recruiting stories interesting.
    dreamsheet: List[str] = field(default_factory=list)  # 3-8 schools they dream about

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    def motivation(self) -> dict:
        """What she cares about (engine/motivation.py), built from the
        preference fields above. It goes onto her player card when she signs."""
        from engine.motivation import profile_from_recruit
        return profile_from_recruit(self)

    @property
    def overall_estimate(self) -> int:
        """Rough overall based on star rating (what everyone can see)."""
        # 5-star → ~85-92, 4-star → ~78-84, 3-star → ~70-77, etc.
        return min(99, max(50, 55 + self.stars * 7 + (self.stars - 3) * 2))

    @property
    def true_overall(self) -> int:
        """Actual overall (only visible after full scout or after signing)."""
        from engine.player_card import position_overall, front_for, _OVERALL_ORDER
        ratings = {a: getattr(self, "true_" + a) for a in _OVERALL_ORDER}
        return position_overall(self.position, ratings, front_for(self.full_name, self.position, ratings))

    def get_visible_attrs(self) -> Dict[str, object]:
        """Return what the user can see (depends on scout level)."""
        base = {
            "name": self.full_name,
            "position": self.position,
            "stars": self.stars,
            "region": self.region,
            "hometown": self.hometown,
            "high_school": self.high_school,
            "height": self.height,
            "weight": self.weight,
        }
        try:
            from engine.motivation import describe
            base["cares"] = describe(self.motivation())
        except Exception:
            pass
        if self.scout_level == "basic":
            # Reveal top-3 attributes + potential range
            base["scouted"] = dict(self.scouted_attrs)
            base["potential_range"] = _potential_range(self.true_potential)
        elif self.scout_level == "full":
            base["scouted"] = {
                "speed": self.true_speed,
                "stamina": self.true_stamina,
                "agility": self.true_agility,
                "power": self.true_power,
                "awareness": self.true_awareness,
                "hands": self.true_hands,
                "kicking": self.true_kicking,
                "kick_power": self.true_kick_power,
                "kick_accuracy": self.true_kick_accuracy,
                "lateral_skill": self.true_lateral_skill,
                "tackling": self.true_tackling,
            }
            base["potential"] = self.true_potential
            base["development"] = self.true_development
            base["true_overall"] = self.true_overall
        return base

    def to_player_card(self, team_name: str) -> PlayerCard:
        """Convert a signed recruit into a PlayerCard (Freshman)."""
        return PlayerCard(
            player_id=self.recruit_id,
            first_name=self.first_name,
            last_name=self.last_name,
            number=0,  # assigned later by roster manager
            position=self.position,
            archetype="none",  # computed later
            nationality=_region_to_nationality(self.region, self.hometown),
            hometown_city=self.hometown.split(",")[0].strip(),
            hometown_state=self.hometown.split(",")[-1].strip() if "," in self.hometown else "",
            hometown_country=recruit_country(self.region, self.hometown),
            high_school=self.high_school,
            height=self.height,
            weight=self.weight,
            year="Freshman",
            speed=self.true_speed,
            stamina=self.true_stamina,
            agility=self.true_agility,
            power=self.true_power,
            awareness=self.true_awareness,
            hands=self.true_hands,
            kicking=self.true_kicking,
            kick_power=self.true_kick_power,
            kick_accuracy=self.true_kick_accuracy,
            lateral_skill=self.true_lateral_skill,
            tackling=self.true_tackling,
            work_rate=self.true_work_rate,
            potential=self.true_potential,
            development=self.true_development,
            current_team=team_name,
            field_intelligence=self.field_intelligence, coachability=self.coachability,
            gpa=self.gpa, sat_score=self.sat_score, academic_risk=self.academic_risk,
            original_stars=self.stars,
            loyalty=self.prefers_geography * 0.5 + (1.0 - self.prefers_prestige) * 0.3 + 0.1,
            motivation=self.motivation(),
        )

    def to_dict(self) -> dict:
        return {
            "recruit_id": self.recruit_id,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "position": self.position,
            "region": self.region,
            "hometown": self.hometown,
            "high_school": self.high_school,
            "height": self.height,
            "weight": self.weight,
            "stars": self.stars,
            "true_overall": self.true_overall,
            "true_potential": self.true_potential,
            "true_development": self.true_development,
            "true_speed": self.true_speed,
            "true_stamina": self.true_stamina,
            "true_agility": self.true_agility,
            "true_power": self.true_power,
            "true_awareness": self.true_awareness,
            "true_hands": self.true_hands,
            "true_kicking": self.true_kicking,
            "true_kick_power": self.true_kick_power,
            "true_kick_accuracy": self.true_kick_accuracy,
            "true_lateral_skill": self.true_lateral_skill,
            "true_tackling": self.true_tackling,
            "true_work_rate": self.true_work_rate,
            "field_intelligence": self.field_intelligence,
            "coachability": self.coachability,
            "gpa": self.gpa,
            "sat_score": self.sat_score,
            "academic_risk": self.academic_risk,
            "scout_level": self.scout_level,
            "committed_to": self.committed_to,
            "signed": self.signed,
            "offers": list(self.offers),
            "signing_phase": self.signing_phase,
            "signing_week": self.signing_week,
            "is_walkon": self.is_walkon,
            "top_schools": list(self.top_schools),
            "finalist_schools": list(self.finalist_schools),
            "school_interest": dict(self.school_interest),
            "decision_speed": self.decision_speed,
            "decision_date": self.decision_date,
            "status": self.status,
            "crystal_ball": dict(self.crystal_ball),
            "timeline": list(self.timeline),
            "prefers_academics": self.prefers_academics,
            "dreamsheet": list(self.dreamsheet),
        }


def _potential_range(true_pot: int) -> str:
    """Fuzzy potential range shown after basic scouting."""
    if true_pot >= 4:
        return "High (4-5★)"
    elif true_pot >= 3:
        return "Medium (3-4★)"
    elif true_pot >= 2:
        return "Low-Medium (2-3★)"
    return "Low (1-2★)"


def _region_to_nationality(region: str, hometown: str = "") -> str:
    if region not in _REGIONS:
        location = COUNTRY_BY_CODE.get(hometown.rsplit(',', 1)[-1].strip())
        if location:
            return location[1]
    mapping = {
        "northeast": "American", "mid_atlantic": "American",
        "south": "American", "midwest": "American",
        "west_coast": "American", "texas_southwest": "American",
        "australian": "Australian", "canadian_english": "Canadian",
        "canadian_french": "Canadian", "new_zealand": "New Zealander",
        "uk_european": "British", "latin_american": "Mexican",
        "african": "Nigerian", "caribbean": "Jamaican",
        "nordic": "Nordic",
    }
    return mapping.get(region, REGION_TO_ORIGIN.get(region, ("", "American"))[1])


def recruit_country(region: str, hometown: str) -> str:
    if region in _REGIONS:
        return "USA"
    location = COUNTRY_BY_CODE.get(hometown.rsplit(',', 1)[-1].strip())
    if location:
        return location[0]
    return region.replace("_", " ").title()


# ──────────────────────────────────────────────
# RECRUIT GENERATION
# ──────────────────────────────────────────────

# Star distribution for a national class
_STAR_DISTRIBUTION = {
    5: 0.03,   # ~3% five-star
    4: 0.12,   # ~12% four-star
    3: 0.35,   # ~35% three-star
    2: 0.35,   # ~35% two-star
    1: 0.15,   # ~15% one-star (walk-on caliber)
}

# Stat generation by star tier — wide gaps prevent talent compression
_STAT_RANGES: Dict[int, Tuple[int, int]] = {
    5: (49, 63),
    4: (37, 54),
    3: (25, 45),
    2: (15, 35),
    1: (15, 25),
}

# Development trait probabilities by star tier
# "bust" = player regresses / never reaches potential (~25% of 4-5 stars combined)
# Hidden gems come from 1-3 star "quick"/"late_bloomer" traits
_DEV_BY_STARS: Dict[int, List[Tuple[str, float]]] = {
    5: [("quick", 0.30), ("normal", 0.30), ("late_bloomer", 0.10), ("slow", 0.10), ("bust", 0.20)],
    4: [("quick", 0.20), ("normal", 0.30), ("late_bloomer", 0.15), ("slow", 0.10), ("bust", 0.25)],
    3: [("normal", 0.40), ("quick", 0.15), ("late_bloomer", 0.20), ("slow", 0.15), ("bust", 0.10)],
    2: [("normal", 0.35), ("slow", 0.20), ("late_bloomer", 0.25), ("quick", 0.15), ("bust", 0.05)],
    1: [("slow", 0.25), ("normal", 0.30), ("late_bloomer", 0.30), ("quick", 0.10), ("bust", 0.05)],
}

# Lazy-loaded name pools from data/name_pools/ JSON files
_name_pools_cache: Optional[Dict] = None

def _get_name_pools() -> Dict:
    global _name_pools_cache
    if _name_pools_cache is None:
        _name_pools_cache = load_name_pools(gender='female')
    return _name_pools_cache

_HOMETOWN_BY_REGION = {
    "northeast": [
        "Boston, MA", "Hartford, CT", "Portland, ME", "Burlington, VT",
        "Providence, RI", "Worcester, MA", "Bridgeport, CT", "Albany, NY",
        "Springfield, MA", "New Haven, CT", "Stamford, CT", "Concord, NH",
        "Manchester, NH", "Nashua, NH", "Bangor, ME", "Lewiston, ME",
        "Warwick, RI", "Cranston, RI", "Montpelier, VT", "Brattleboro, VT",
        "Cambridge, MA", "Lowell, MA", "Brockton, MA", "Pittsfield, MA",
        "Danbury, CT", "Waterbury, CT", "Greenwich, CT",
    ],
    "mid_atlantic": [
        "Philadelphia, PA", "Baltimore, MD", "Washington, DC", "Newark, NJ",
        "Pittsburgh, PA", "Richmond, VA", "Virginia Beach, VA", "Trenton, NJ",
        "Wilmington, DE", "Dover, DE", "Harrisburg, PA", "Allentown, PA",
        "Scranton, PA", "State College, PA", "Annapolis, MD", "Rockville, MD",
        "Silver Spring, MD", "Arlington, VA", "Alexandria, VA", "Norfolk, VA",
        "Charlottesville, VA", "Roanoke, VA", "Charleston, WV",
        "Huntington, WV", "Morgantown, WV", "Wheeling, WV",
        "Jersey City, NJ", "Princeton, NJ", "Morristown, NJ",
        "Cherry Hill, NJ", "Bethesda, MD", "Frederick, MD",
    ],
    "south": [
        "Atlanta, GA", "Charlotte, NC", "Nashville, TN", "Raleigh, NC",
        "Jacksonville, FL", "Tampa, FL", "New Orleans, LA", "Memphis, TN",
        "Miami, FL", "Orlando, FL", "Birmingham, AL", "Chattanooga, TN",
        "Knoxville, TN", "Charleston, SC", "Columbia, SC", "Greenville, SC",
        "Savannah, GA", "Augusta, GA", "Macon, GA", "Greensboro, NC",
        "Durham, NC", "Winston-Salem, NC", "Fayetteville, NC",
        "Huntsville, AL", "Mobile, AL", "Montgomery, AL", "Tuscaloosa, AL",
        "Jackson, MS", "Biloxi, MS", "Hattiesburg, MS", "Tupelo, MS",
        "Fort Lauderdale, FL", "West Palm Beach, FL", "Pensacola, FL",
        "Tallahassee, FL", "Gainesville, FL", "St. Petersburg, FL",
        "Sarasota, FL", "Baton Rouge, LA", "Shreveport, LA", "Lafayette, LA",
        "Little Rock, AR", "Fayetteville, AR", "Bentonville, AR",
    ],
    "midwest": [
        "Chicago, IL", "Indianapolis, IN", "Columbus, OH", "Detroit, MI",
        "Milwaukee, WI", "Minneapolis, MN", "Kansas City, MO", "Cincinnati, OH",
        "Cleveland, OH", "St. Louis, MO", "Ann Arbor, MI", "Grand Rapids, MI",
        "Madison, WI", "Green Bay, WI", "Des Moines, IA", "Cedar Rapids, IA",
        "Omaha, NE", "Lincoln, NE", "Wichita, KS", "Overland Park, KS",
        "Dayton, OH", "Toledo, OH", "Akron, OH", "Fort Wayne, IN",
        "South Bend, IN", "Bloomington, IN", "Evansville, IN",
        "Naperville, IL", "Springfield, IL", "Champaign, IL", "Peoria, IL",
        "Duluth, MN", "St. Paul, MN", "Rochester, MN",
        "Louisville, KY", "Lexington, KY", "Covington, KY", "Bowling Green, KY",
        "Columbia, MO", "Springfield, MO", "Jefferson City, MO",
        "Iowa City, IA", "Davenport, IA", "Sioux City, IA",
    ],
    "west_coast": [
        "Los Angeles, CA", "San Francisco, CA", "Seattle, WA", "Portland, OR",
        "San Diego, CA", "Sacramento, CA", "Oakland, CA", "Spokane, WA",
        "San Jose, CA", "Fresno, CA", "Long Beach, CA", "Anaheim, CA",
        "Riverside, CA", "Stockton, CA", "Bakersfield, CA", "Irvine, CA",
        "Santa Barbara, CA", "Pasadena, CA", "Eugene, OR", "Salem, OR",
        "Tacoma, WA", "Bellevue, WA", "Olympia, WA", "Vancouver, WA",
        "Honolulu, HI", "Anchorage, AK", "Juneau, AK",
        "Bend, OR", "Medford, OR", "Corvallis, OR",
        "Redmond, WA", "Everett, WA", "Kent, WA",
    ],
    "texas_southwest": [
        "Houston, TX", "Dallas, TX", "San Antonio, TX", "Austin, TX",
        "Phoenix, AZ", "Tucson, AZ", "El Paso, TX", "Albuquerque, NM",
        "Fort Worth, TX", "Arlington, TX", "Plano, TX", "Lubbock, TX",
        "Amarillo, TX", "Corpus Christi, TX", "Midland, TX", "McAllen, TX",
        "Frisco, TX", "McKinney, TX", "Round Rock, TX", "Sugar Land, TX",
        "Scottsdale, AZ", "Mesa, AZ", "Chandler, AZ", "Gilbert, AZ",
        "Tempe, AZ", "Glendale, AZ", "Las Cruces, NM", "Santa Fe, NM",
        "Las Vegas, NV", "Reno, NV", "Henderson, NV",
        "Oklahoma City, OK", "Tulsa, OK", "Norman, OK", "Edmond, OK",
        "Boise, ID", "Meridian, ID", "Idaho Falls, ID",
        "Salt Lake City, UT", "Provo, UT", "Ogden, UT",
        "Denver, CO", "Colorado Springs, CO", "Boulder, CO", "Fort Collins, CO",
        "Fargo, ND", "Bismarck, ND", "Sioux Falls, SD", "Rapid City, SD",
        "Cheyenne, WY", "Casper, WY", "Billings, MT", "Missoula, MT",
    ],
    "australian": [
        "Sydney, AUS", "Melbourne, AUS", "Brisbane, AUS", "Perth, AUS",
    ],
    "canadian_english": [
        "Toronto, CAN", "Vancouver, CAN", "Calgary, CAN", "Edmonton, CAN",
    ],
    "canadian_french": [
        "Montreal, CAN", "Quebec City, CAN", "Ottawa, CAN", "Laval, CAN",
    ],
    "new_zealand": [
        "Auckland, NZL", "Wellington, NZL", "Christchurch, NZL",
    ],
    "uk_european": [
        "London, GBR", "Manchester, GBR", "Dublin, IRL", "Berlin, GER",
    ],
    "latin_american": [
        "Mexico City, MEX", "Guadalajara, MEX", "São Paulo, BRA", "Buenos Aires, ARG",
    ],
    "african": [
        "Lagos, NGA", "Nairobi, KEN", "Accra, GHA", "Johannesburg, RSA",
    ],
    "nordic": [
        "Helsinki, FIN", "Stockholm, SWE", "Oslo, NOR", "Tampere, FIN",
        "Gothenburg, SWE", "Bergen, NOR", "Malmö, SWE", "Trondheim, NOR",
    ],
    "caribbean": [
        "Kingston, JAM", "Port of Spain, TTO", "Bridgetown, BRB", "Nassau, BAH",
        "Port-au-Prince, HAI", "Santo Domingo, DOM", "San Juan, PRI", "Georgetown, GUY",
    ],
}

# Real high school names by city (sourced from MaxPreps/state directories)
# Each city maps to actual schools in that metro area
_REAL_HS_BY_CITY = {
    # Northeast
    "Boston": ["BC High", "Brookline High", "Catholic Memorial", "Thayer Academy", "Dexter Southfield", "Newton North", "Needham High", "Milton Academy"],
    "Hartford": ["East Catholic", "Glastonbury High", "Newington High", "Hall High", "Conard High", "Simsbury High"],
    "Portland, ME": ["Portland High", "Deering High", "Cheverus", "Thornton Academy", "Scarborough High"],
    "Burlington": ["Rice Memorial", "South Burlington High", "Burlington High", "Essex High"],
    "Providence": ["La Salle Academy", "Hendricken", "Classical High", "Central High", "North Kingstown High"],
    "Worcester": ["St. John's High", "Holy Name", "Doherty High", "Wachusett Regional", "Burncoat High"],
    "Bridgeport": ["Fairfield Prep", "Notre Dame High", "Central High", "Kolbe Cathedral", "Fairfield Ludlowe"],
    "Albany": ["CBA Albany", "Shaker High", "Shenendehowa", "La Salle Institute", "Colonie Central"],
    # Mid-Atlantic
    "Philadelphia": ["St. Joseph's Prep", "Roman Catholic", "Archbishop Wood", "La Salle College High", "Imhotep Charter", "Neumann-Goretti", "Germantown Academy"],
    "Baltimore": ["St. Frances Academy", "Gilman School", "Calvert Hall", "McDonogh School", "Loyola Blakefield", "Mount St. Joseph"],
    "Washington": ["Gonzaga College High", "DeMatha Catholic", "St. John's College High", "Good Counsel", "Maret School", "Sidwell Friends"],
    "Newark": ["St. Benedict's Prep", "Seton Hall Prep", "Don Bosco Prep", "Paramus Catholic", "Bergen Catholic"],
    "Pittsburgh": ["Pine-Richland", "Central Catholic", "Gateway High", "North Allegheny", "Penn-Trafford", "McKeesport Area"],
    "Richmond": ["Benedictine", "Trinity Episcopal", "Highland Springs", "Manchester High", "Hermitage High"],
    "Virginia Beach": ["Green Run High", "Ocean Lakes High", "Princess Anne High", "Frank W. Cox High", "Landstown High"],
    "Trenton": ["The Hun School", "Trenton Catholic", "Hamilton West", "Lawrence High", "Nottingham High"],
    # South
    "Atlanta": ["Grayson High", "Milton High", "North Gwinnett", "Buford High", "Westlake High", "Pebblebrook High", "McEachern High"],
    "Charlotte": ["Providence Day", "Mallard Creek", "Vance High", "Olympic High", "Butler High", "Ardrey Kell"],
    "Nashville": ["Montgomery Bell Academy", "Ensworth School", "Lipscomb Academy", "Brentwood Academy", "Ravenwood High"],
    "Raleigh": ["Millbrook High", "Leesville Road", "Enloe High", "Word of God Academy", "Green Hope High"],
    "Jacksonville": ["Bolles School", "Trinity Christian", "Bartram Trail", "Sandalwood High", "First Coast High"],
    "Tampa": ["Tampa Catholic", "Jesuit High", "Plant High", "Wharton High", "Tampa Bay Tech", "Gaither High"],
    "New Orleans": ["John Curtis Christian", "St. Augustine High", "Warren Easton", "Edna Karr", "Brother Martin"],
    "Memphis": ["Memphis East", "Whitehaven High", "Briarcrest Christian", "Memphis University School", "Cordova High"],
    # Midwest
    "Chicago": ["Simeon Career Academy", "Mount Carmel", "De La Salle", "St. Rita", "Providence Catholic", "Morgan Park High", "Kenwood Academy"],
    "Indianapolis": ["Lawrence North", "Warren Central", "Cathedral High", "Pike High", "Center Grove"],
    "Columbus": ["Gahanna Lincoln", "Pickerington Central", "Westerville Central", "Upper Arlington", "Dublin Coffman"],
    "Detroit": ["Cass Tech", "Martin Luther King", "De La Salle Collegiate", "Brother Rice", "West Bloomfield"],
    "Milwaukee": ["Rufus King", "Marquette University High", "Brookfield Central", "Homestead High"],
    "Minneapolis": ["Wayzata High", "Eden Prairie High", "Minnetonka High", "Cretin-Derham Hall", "Totino-Grace"],
    "Kansas City": ["Blue Valley Northwest", "Rockhurst High", "Lee's Summit North", "St. Thomas Aquinas", "Blue Springs South"],
    "Cincinnati": ["Moeller High", "St. Xavier High", "Elder High", "Princeton High", "Lakota East"],
    # West Coast
    "Los Angeles": ["Mater Dei", "Sierra Canyon", "St. John Bosco", "Corona Centennial", "Long Beach Poly", "Loyola High", "Windward School"],
    "San Francisco": ["Riordan High", "Sacred Heart Cathedral", "Mitty High", "Serra High", "Bellarmine College Prep"],
    "Seattle": ["O'Dea High", "Eastside Catholic", "Federal Way", "Rainier Beach", "Garfield High", "Kennedy Catholic"],
    "Portland, OR": ["Central Catholic", "Jesuit High", "Lake Oswego", "West Linn", "Clackamas High"],
    "San Diego": ["Cathedral Catholic", "Torrey Pines", "St. Augustine High", "Mission Hills", "Helix High"],
    "Sacramento": ["Folsom High", "Oak Ridge High", "Sheldon High", "Elk Grove High", "Grant Union High"],
    "Oakland": ["Oakland Tech", "Bishop O'Dowd", "De La Salle", "San Leandro High", "Salesian College Prep"],
    "Spokane": ["Gonzaga Prep", "Lewis and Clark", "Mt. Spokane High", "Central Valley High"],
    # Texas / Southwest
    "Houston": ["North Shore", "Katy High", "Westfield High", "Atascocita High", "Manvel High", "St. Thomas High", "The Woodlands"],
    "Dallas": ["Duncanville High", "DeSoto High", "Allen High", "Southlake Carroll", "Highland Park", "Lancaster High", "South Oak Cliff"],
    "San Antonio": ["Brennan High", "Judson High", "Stevens High", "O'Connor High", "Reagan High", "Steele High"],
    "Austin": ["Lake Travis High", "Westlake High", "Vandegrift High", "Cedar Ridge", "Hendrickson High"],
    "Phoenix": ["Hamilton High", "Chandler High", "Perry High", "Basha High", "Mountain Pointe", "Pinnacle High"],
    "Tucson": ["Salpointe Catholic", "Catalina Foothills", "Cienega High", "Ironwood Ridge", "Tucson High"],
    "El Paso": ["Eastlake High", "Eastwood High", "Franklin High", "Pebble Hills High", "Del Valle High"],
    "Albuquerque": ["La Cueva High", "Sandia High", "Rio Rancho High", "Eldorado High", "Valley High"],
    # International
    "Sydney": ["The King's School", "Newington College", "Scots College", "Knox Grammar", "St. Joseph's College"],
    "Melbourne": ["Melbourne Grammar", "Scotch College", "Xavier College", "Trinity Grammar"],
    "Brisbane": ["Brisbane Grammar", "Gregory Terrace", "Padua College", "Ipswich Grammar"],
    "Perth": ["Wesley College", "Hale School", "Christ Church Grammar", "Aquinas College"],
    "Toronto": ["Upper Canada College", "St. Michael's College School", "De La Salle College", "Bishop Allen Academy"],
    "Vancouver": ["St. George's School", "Point Grey Secondary", "Kitsilano Secondary", "Lord Byng Secondary"],
    "Calgary": ["Western Canada High", "Bishop Carroll", "Archbishop O'Leary", "Henry Wise Wood"],
    "Edmonton": ["Archbishop MacDonald", "Ross Sheppard High", "Jasper Place High", "Old Scona Academic"],
    "Montreal": ["College Notre-Dame", "Jean-de-Brébeuf", "Loyola High School", "College Mont-Saint-Louis"],
    "Quebec City": ["Séminaire de Québec", "Collège Saint-Charles-Garnier", "École secondaire De Rochebelle"],
    "Ottawa": ["De La Salle School", "St. Pius X", "Colonel By Secondary", "Lisgar Collegiate"],
    "Laval": ["College Laval", "Collège Letendre", "Externat Sacré-Coeur"],
    "Auckland": ["Auckland Grammar", "King's College", "Sacred Heart College", "Mount Albert Grammar"],
    "Wellington": ["Wellington College", "Scots College", "Rongotai College"],
    "Christchurch": ["Christchurch Boys' High", "Christ's College", "St. Bede's College"],
    "London": ["Whitgift School", "Dulwich College", "Harrow School", "Wellington College"],
    "Manchester": ["Manchester Grammar", "Cheadle Hulme School", "Stockport Grammar"],
    "Dublin": ["Blackrock College", "Clongowes Wood", "Belvedere College", "Gonzaga College Dublin"],
    "Berlin": ["Berlin International School", "John F. Kennedy School", "Berlin British School"],
    "Mexico City": ["American School Foundation", "Colegio Cedros", "Colegio Williams"],
    "Guadalajara": ["ITESO Preparatoria", "Colegio México", "Instituto de Ciencias"],
    "São Paulo": ["Graded School", "St. Paul's School", "Escola Americana"],
    "Buenos Aires": ["St. George's College", "St. Andrew's Scots School", "Lincoln School"],
    "Lagos": ["King's College Lagos", "Corona Secondary", "Greensprings School"],
    "Nairobi": ["Strathmore School", "Alliance High", "Brookhouse School"],
    "Accra": ["Achimota School", "Ghana International School", "Lincoln Community School"],
    "Johannesburg": ["St. John's College", "Jeppe High", "King David High", "St. Stithians College"],
    "Helsinki": ["Helsinki Lyceum", "SYK International School", "Kulosaaren yhteiskoulu"],
    "Stockholm": ["Stockholm International School", "Kungsholmens Gymnasium", "Viktor Rydberg Gymnasium"],
    "Oslo": ["Oslo International School", "Oslo Cathedral School", "Hartvig Nissen"],
    "Tampere": ["Tampereen lyseon lukio", "Tampereen yhteiskoulun lukio"],
    "Gothenburg": ["Hvitfeldtska Gymnasiet", "International School of Gothenburg"],
    "Bergen": ["Bergen Cathedral School", "Bergen Katedralskole"],
    "Malmö": ["Malmö Borgarskola", "ProCivitas Privata Gymnasium"],
    "Trondheim": ["Trondheim Katedralskole", "Rosenborg International School"],
    "Kingston": ["Jamaica College", "St. George's College", "Kingston College", "Wolmer's Boys' School"],
    "Port of Spain": ["Queen's Royal College", "Naparima College", "Presentation College"],
    "Bridgetown": ["Harrison College", "The Lodge School", "Combermere School"],
    "Nassau": ["St. Augustine's College", "Queen's College", "St. Andrew's School"],
    "Port-au-Prince": ["Collège Canado Haïtien", "Institution Saint-Louis de Gonzague"],
    "Santo Domingo": ["Colegio De La Salle", "Abraham Lincoln School", "Carol Morgan School"],
    "San Juan": ["Colegio San Ignacio de Loyola", "Academia del Perpetuo Socorro", "Robinson School"],
    "Georgetown": ["Queen's College Georgetown", "Bishops' High School", "St. Stanislaus College"],
}


def _generate_recruit_name(region: str, rng: random.Random) -> Tuple[str, str]:
    """Generate a recruit name using region-appropriate name pools."""
    pools = _get_name_pools()
    first_names = pools['first_names']
    surnames = pools['surnames']

    # Resolve origin from region
    origin_entry = REGION_TO_ORIGIN.get(region)
    if origin_entry:
        origin = origin_entry[0]
    else:
        origin = 'american'

    # --- First name selection ---
    _first_pool_map = {
        'australian': 'australian',
        'canadian_english': 'canadian_english',
        'canadian_french': 'canadian_french',
        'new_zealand': 'new_zealand',
        'pacific_islander': 'pacific_islander',
        'uk_european': 'uk_european',
        'latin_american': 'latin_american',
        'african': 'african',
        'caribbean': 'caribbean',
        'nordic': 'nordic',
        'irish_european': 'irish_european',
        'east_asian': 'east_asian',
        'southeast_asian': 'southeast_asian',
        'french': 'french',
        'german': 'german',
        'spanish': 'spanish',
        'italian': 'italian',
        'dutch': 'dutch',
        'russian': 'russian',
        'turkish': 'turkish',
        'arabic': 'arabic',
        'indian': 'indian',
        'portuguese': 'portuguese',
        'polish': 'polish',
        'czech': 'czech',
        'central_asian': 'central_asian',
        'ethiopian': 'ethiopian',
        'east_african': 'east_african',
        'malagasy': 'malagasy',
        'lusophone_african': 'lusophone_african',
        'vietnamese': 'vietnamese',
        'cambodian': 'cambodian',
    }
    if origin == 'american':
        _american_region_map = {
            'northeast': 'american_northeast',
            'mid_atlantic': 'american_northeast',
            'south': 'american_south',
            'midwest': 'american_midwest',
            'west_coast': 'american_west',
            'texas_southwest': 'american_texas_southwest',
        }
        first_pool_key = _american_region_map.get(region, 'american_midwest')
    else:
        first_pool_key = _first_pool_map.get(origin, origin if origin in first_names else 'american_midwest')

    if first_pool_key in first_names:
        first = rng.choice(first_names[first_pool_key])
    else:
        first = rng.choice(first_names['american_midwest'])

    # --- Surname selection ---
    if origin == 'american':
        weights = {
            'american_general': 0.50,
            'irish': 0.10,
            'italian': 0.08,
            'german': 0.07,
            'latino_hispanic': 0.10,
            'black_american': 0.08,
            'chinese': 0.02,
            'korean': 0.02,
            'vietnamese': 0.02,
            'filipino': 0.01,
        }
        if region == 'northeast':
            weights['irish'] = 0.15
            weights['italian'] = 0.12
        elif region == 'south':
            weights['black_american'] = 0.15
            weights['latino_hispanic'] = 0.12
        elif region == 'texas_southwest':
            weights['latino_hispanic'] = 0.25
        elif region == 'west_coast':
            weights['latino_hispanic'] = 0.15
            weights['chinese'] = 0.05
            weights['filipino'] = 0.03
        total = sum(weights.values())
        weights = {k: v / total for k, v in weights.items()}
        rand = rng.random()
        cumulative = 0.0
        surname_pool_key = 'american_general'
        for pool_name, weight in weights.items():
            cumulative += weight
            if rand <= cumulative:
                surname_pool_key = pool_name
                break
    elif origin == 'canadian_english':
        if rng.random() < 0.4:
            surname_pool_key = rng.choice(['irish', 'australian'])
        else:
            surname_pool_key = 'american_general'
    elif origin == 'canadian_french':
        surname_pool_key = 'canadian_french'
    elif origin == 'nordic':
        surname_pool_key = 'nordic' if 'nordic' in surnames else 'scandinavian'
    elif origin == 'irish_european':
        surname_pool_key = 'irish'
    else:
        surname_pool_key = origin

    if surname_pool_key not in surnames:
        surname_pool_key = 'american_general'

    last = rng.choice(surnames[surname_pool_key])
    return first, last


def _generate_hometown(region: str, rng: random.Random) -> str:
    home = feeder_hometown(region, rng)
    if home:
        return f"{home['city']}, {home['state']}"
    towns = _HOMETOWN_BY_REGION.get(region, _HOMETOWN_BY_REGION["midwest"])
    return rng.choice(towns)


def _generate_high_school(hometown: str, rng: random.Random) -> str:
    """Pick a real school from hs_league_data based on the recruit's state."""
    try:
        from engine.hs_league_data import STATES
    except ImportError:
        STATES = {}

    # Extract state/country code from hometown like "Boston, MA"
    parts = hometown.split(",")
    state_code = parts[-1].strip() if len(parts) > 1 else ""

    # Look up schools for this state (domestic recruits)
    if state_code in STATES:
        state_data = STATES[state_code]
        all_schools = []
        for conf_schools in state_data["conferences"].values():
            all_schools.extend(conf_schools)
        if all_schools:
            return rng.choice(all_schools)

    # International / unmapped: try city-based lookup
    city = parts[0].strip()
    schools = _REAL_HS_BY_CITY.get(city) or _REAL_HS_BY_CITY.get(hometown.strip())
    if schools:
        return rng.choice(schools)

    # Final fallback
    suffix = rng.choice(["High School", "Academy", "Prep", "Catholic High School",
                          "Christian Academy", "Country Day School"])
    return f"{city} {suffix}"


def generate_single_recruit(
    recruit_id: str,
    position: Optional[str] = None,
    stars: Optional[int] = None,
    region: Optional[str] = None,
    rng: Optional[random.Random] = None,
    hs_year_gap: int = 0,
) -> Recruit:
    """Generate a recruit at college entry strength minus remaining HS growth."""
    if rng is None:
        rng = random.Random()

    if position is None:
        position = _pick_position(rng)
    if region is None:
        region = _pick_region(rng)

    # Level from the league talent ladder (the same ladder the opening
    # rosters use), stats around it.  Stars follow the level, so a 5 star is
    # a top 3% prospect and a 1 star is a project.  Before this every stat
    # was a flat roll inside the star band, so classes had no stars and no
    # projects, and linemen were floored at 55 speed from the old scale.
    from engine.talent import COLLEGE_YEAR_MOD, roll_level, roll_level_for_stars, roll_stats, stars_for_level
    if stars is None:
        level = roll_level(rng)
        stars = stars_for_level(level)
    else:
        level = roll_level_for_stars(stars, rng)

    first, last = _generate_recruit_name(region, rng)
    hometown = _generate_hometown(region, rng)
    hs = (f"{hometown.split(',')[0]} youth football" if region in FEEDER_MARKETS
          else _generate_high_school(hometown, rng))

    _s = roll_stats(level, position, rng, year_mod=COLLEGE_YEAR_MOD["Freshman"] - hs_year_gap)
    speed, stamina, agility = _s["speed"], _s["stamina"], _s["agility"]
    power, awareness, hands = _s["power"], _s["awareness"], _s["hands"]
    kicking, kick_power, kick_accuracy = _s["kicking"], _s["kick_power"], _s["kick_accuracy"]
    lateral_skill, tackling = _s["lateral_skill"], _s["tackling"]
    work_rate = _s["work_rate"]

    # Potential and development
    true_potential = rng.randint(max(1, stars - 1), min(5, stars + 1))
    dev_options, dev_weights = zip(*_DEV_BY_STARS[stars])
    true_dev = rng.choices(dev_options, weights=dev_weights, k=1)[0]

    # Height / weight
    if position in ("Offensive Line", "Defensive Line", XIII.CONCIERGE):
        ht_in = rng.randint(69, 75)
        wt = rng.randint(185, 215)
    elif position == "Viper":
        ht_in = rng.randint(65, 72)
        wt = rng.randint(155, 185)
    else:
        ht_in = rng.randint(66, 73)
        wt = rng.randint(160, 200)
    height = f"{ht_in // 12}-{ht_in % 12}"

    # ── Mental attributes ──────────────────────
    # Field intelligence: loosely correlated with awareness but separate.
    # Bell curve centered around awareness ± noise. Some kids are field-smart
    # but technique-poor (high FIQ, low awareness), others are textbook
    # players who don't read the game (high awareness, low FIQ).
    _fiq_base = awareness + rng.randint(-15, 15)
    field_intelligence = max(25, min(95, int(rng.gauss(_fiq_base, 10))))

    # Coachability: independent of everything — personality trait.
    # High coachability = player responds to coaching, reaches potential faster.
    # Bell curve centered at 60 with wide variance.
    coachability = max(25, min(95, int(rng.gauss(60, 14))))

    # ── Academic profile ──────────────────────
    # GPA: bell curve centered at 3.0, σ=0.45
    # Real data: ~50% between 2.5-3.5, ~15% below 2.5, ~15% above 3.5
    # 10% outliers: high field IQ / low GPA (street smart, bad student)
    # 10% outliers: high GPA / lower test scores (good student, bad tester)
    _gpa_base = rng.gauss(3.0, 0.45)
    # Slight correlation with field_intelligence (~20% influence)
    _gpa_base += (field_intelligence - 60) * 0.005
    gpa = round(max(1.5, min(4.0, _gpa_base)), 2)

    # SAT: bell curve centered at 1050, σ=150
    # Real data: median ~1050, ~5% below 850, ~5% above 1400, ~1% above 1500
    _sat_base = rng.gauss(1050, 150)
    # Moderate correlation with GPA (~40% influence) but with outliers
    _sat_base += (gpa - 3.0) * 80
    # 10% chance of GPA-SAT mismatch (good student/bad tester or vice versa)
    if rng.random() < 0.10:
        _sat_base += rng.choice([-200, -150, 150, 200])
    sat_score = max(600, min(1600, int(_sat_base)))
    # Round to nearest 10 (SATs come in 10-point increments)
    sat_score = (sat_score // 10) * 10

    # Academic risk: "ineligible" recruits can't qualify at top programs and
    # are funneled to low-prestige open-enrollment schools as late signers.
    # This creates a talent pipeline for small programs.  ~8% of recruits.
    if gpa < 2.0 or sat_score < 700:
        academic_risk = "ineligible"
    elif gpa < 2.3 or sat_score < 820:
        academic_risk = "ineligible" if rng.random() < 0.35 else "clear"
    elif rng.random() < 0.005:
        # Random clearinghouse issue (paperwork, transfer credits, etc.)
        academic_risk = "ineligible"
    else:
        academic_risk = "clear"

    # Decision preferences (randomised personality)
    pres = rng.uniform(0.2, 0.6)
    geo = rng.uniform(0.1, 0.4)
    nil_pref = rng.uniform(0.01, 0.08)
    prog_success = rng.uniform(0.15, 0.45)
    fac = rng.uniform(0.05, 0.25)
    # Lower-star recruits care more about playing time opportunity
    pt_base = 0.05 if stars >= 4 else (0.15 if stars >= 3 else 0.25)
    pt = rng.uniform(pt_base * 0.5, pt_base * 1.5)
    # Coachability preference: high-coachability kids value coaching quality more
    coach_pref = rng.uniform(0.05, 0.15) + (coachability - 50) * 0.003

    return Recruit(
        recruit_id=recruit_id,
        first_name=first,
        last_name=last,
        position=position,
        region=region,
        hometown=hometown,
        high_school=hs,
        height=height,
        weight=wt,
        stars=stars,
        true_speed=speed,
        true_stamina=stamina,
        true_agility=agility,
        true_power=power,
        true_awareness=awareness,
        true_hands=hands,
        true_kicking=kicking,
        true_kick_power=kick_power,
        true_kick_accuracy=kick_accuracy,
        true_lateral_skill=lateral_skill,
        true_tackling=tackling,
        true_work_rate=work_rate,
        true_potential=true_potential,
        true_development=true_dev,
        field_intelligence=field_intelligence,
        coachability=coachability,
        gpa=gpa,
        sat_score=sat_score,
        academic_risk=academic_risk,
        prefers_prestige=pres,
        prefers_geography=geo,
        prefers_nil=nil_pref,
        prefers_coaching=coach_pref,
        prefers_facilities=fac,
        prefers_playing_time=pt,
        prefers_program_success=prog_success,
        # Academic preference: small for most, slightly higher for high-GPA kids
        # 3.5+ GPA → up to 0.20, 3.0 GPA → ~0.05, below 3.0 → ~0.0
        # Never a huge factor — just tips the scales occasionally
        prefers_academics=max(0.0, min(0.25, (gpa - 2.8) * 0.15 + rng.uniform(-0.03, 0.05))),
    )


def generate_recruit_class(
    year: int,
    size: int = 1500,
    rng: Optional[random.Random] = None,
) -> List[Recruit]:
    """
    Generate a full national recruiting class.

    Args:
        year: The recruiting year (e.g. 2027).
        size: Number of recruits in the pool.
        rng:  Seeded Random for reproducibility.

    Returns:
        List of Recruit objects sorted by star rating (descending).
    """
    if rng is None:
        rng = random.Random(year)

    pool: List[Recruit] = []
    for i in range(size):
        rid = f"REC-{year}-{i:04d}"
        recruit = generate_single_recruit(recruit_id=rid, rng=rng)
        pool.append(recruit)

    pool.sort(key=lambda r: (-r.stars, -r.true_overall))
    return pool


# ──────────────────────────────────────────────
# SCOUTING
# ──────────────────────────────────────────────

def scout_recruit(
    recruit: Recruit,
    level: str = "basic",
    rng: Optional[random.Random] = None,
    scouting_error: int = 3,
) -> Dict[str, object]:
    """
    Scout a recruit and reveal attributes.

    Args:
        recruit: The Recruit to scout.
        level:   "basic" → top-3 attributes + fuzzy potential.
                 "full"  → all attributes + exact potential + development trait.
        rng:     Random instance for noise on basic scout.

    Returns:
        The visible attributes dict after scouting.
    """
    if rng is None:
        rng = random.Random()

    if level == "full" or recruit.scout_level == "full":
        recruit.scout_level = "full"
        recruit.scouted_attrs = {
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
    elif level == "basic":
        if recruit.scout_level == "none":
            recruit.scout_level = "basic"
        # Reveal top 3 attributes with slight noise (±3)
        all_attrs = {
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
        top3 = sorted(all_attrs.items(), key=lambda x: x[1], reverse=True)[:3]
        for attr_name, true_val in top3:
            noise = rng.randint(-scouting_error, scouting_error)
            recruit.scouted_attrs[attr_name] = max(10, min(99, true_val + noise))

    return recruit.get_visible_attrs()


# ──────────────────────────────────────────────
# RECRUITING BOARD
# ──────────────────────────────────────────────

@dataclass
class RecruitingBoard:
    """
    A team's recruiting board for one offseason.

    Manages scholarship offers, scouting budget, and commitment tracking.
    """
    team_name: str
    scholarships_available: int = 8        # open roster spots
    scouting_points: int = 30              # spend 1 per basic scout, 3 per full scout
    max_offers: int = 15                   # can't offer more than this

    # State
    watchlist: List[str] = field(default_factory=list)     # recruit_ids
    offered: List[str] = field(default_factory=list)       # recruit_ids we offered
    committed: List[str] = field(default_factory=list)     # recruit_ids committed to us
    signed: List[str] = field(default_factory=list)        # recruit_ids who signed

    def can_scout(self, level: str = "basic") -> bool:
        cost = 1 if level == "basic" else 3
        return self.scouting_points >= cost

    def scout(
        self,
        recruit: Recruit,
        level: str = "basic",
        rng: Optional[random.Random] = None,
        scouting_error: int = 3,
    ) -> Optional[Dict[str, object]]:
        """Scout a recruit, spending scouting points."""
        cost = 1 if level == "basic" else 3
        if self.scouting_points < cost:
            return None
        self.scouting_points -= cost
        if recruit.recruit_id not in self.watchlist:
            self.watchlist.append(recruit.recruit_id)
        return scout_recruit(recruit, level=level, rng=rng, scouting_error=scouting_error)

    def offer(self, recruit: Recruit) -> bool:
        """
        Extend a scholarship offer to a recruit.
        Returns True if offer was made, False if at limit.
        """
        if len(self.offered) >= self.max_offers:
            return False
        if recruit.recruit_id in self.offered:
            return False  # already offered
        if recruit.committed_to is not None:
            return False  # already committed elsewhere

        self.offered.append(recruit.recruit_id)
        recruit.offers.append(self.team_name)
        return True

    def withdraw_offer(self, recruit: Recruit) -> bool:
        """Withdraw an offer to a recruit."""
        if recruit.recruit_id not in self.offered:
            return False
        self.offered.remove(recruit.recruit_id)
        if self.team_name in recruit.offers:
            recruit.offers.remove(self.team_name)
        return True

    def get_committed_count(self) -> int:
        return len(self.committed)

    def has_room(self) -> bool:
        return len(self.committed) < self.scholarships_available

    def to_dict(self) -> dict:
        return {
            "team_name": self.team_name,
            "scholarships_available": self.scholarships_available,
            "scouting_points": self.scouting_points,
            "max_offers": self.max_offers,
            "watchlist": list(self.watchlist),
            "offered": list(self.offered),
            "committed": list(self.committed),
            "signed": list(self.signed),
        }


# ──────────────────────────────────────────────
# RECRUIT DECISION SIMULATION
# ──────────────────────────────────────────────

def _compute_team_score(
    recruit: Recruit,
    team_name: str,
    team_prestige: int,
    team_region: str,
    nil_offer: float,
    max_nil_in_class: float,
    rng: random.Random,
    coaching_score: float = 0.0,
    infrastructure: Optional[Dict[str, int]] = None,
    position_depth: int = 0,
    program_success: int = 0,
    world=None,
) -> float:
    """
    Compute how attractive a team is to a recruit.

    With a `world` (engine/motivation.py) the recruit's whole motivation
    profile decides: money, expected playing time on that school's depth
    chart, scheme fit, distance from home and the size of the program.
    Without one the older region and head count scoring below is used.

    Args:
        infrastructure: Dict with keys facilities, campus_life, location,
                        coaching_development, nil_program (each 1-10).
        position_depth: How many players at recruit's position are already
                        committed/rostered.  Higher = less playing time.

    Returns a score 0-100.
    """
    # Prestige component (0-100)
    prestige_score = team_prestige

    # Geography component (0-100)
    if team_region == recruit.region:
        geo_score = 100.0
    elif team_region in _REGIONS and recruit.region in _REGIONS:
        geo_score = 50.0   # same country, different region
    else:
        geo_score = 20.0   # international mismatch

    # NIL component (0-100)
    if max_nil_in_class > 0:
        nil_score = (nil_offer / max_nil_in_class) * 100.0
    else:
        nil_score = 50.0

    # Coaching component (0-100): HC recruiting attribute normalized
    coach_score = coaching_score * 100.0  # coaching_score is 0-1

    # Infrastructure component (0-100): average of facilities, campus_life, location
    infra = infrastructure or {}
    if infra:
        infra_avg = (
            infra.get("facilities", 5)
            + infra.get("campus_life", 5)
            + infra.get("location", 5)
        ) / 3.0
        infra_score = infra_avg * 10.0  # 1-10 → 10-100
    else:
        infra_score = 50.0

    # Playing time component (0-100): fewer players at position = more opportunity
    # position_depth 0-1 = wide open (100), 2-3 = normal (60-80), 4+ = crowded (20-40)
    if position_depth <= 1:
        playing_time_score = 100.0
    elif position_depth == 2:
        playing_time_score = 80.0
    elif position_depth == 3:
        playing_time_score = 60.0
    elif position_depth == 4:
        playing_time_score = 40.0
    else:
        playing_time_score = max(10.0, 100.0 - position_depth * 18.0)

    # Program success component (0-100): recent W/L success, distinct from brand prestige
    wobble = rng.uniform(10, 30)
    program_success_score = min(100, team_prestige * 0.6 + wobble)

    # Random factor (personality noise)
    noise = rng.uniform(-8, 8)

    if world is not None:
        from engine.motivation import recruit_score
        return recruit_score(
            recruit, team_name, world, nil_offer, max_nil_in_class,
            coach_score=coach_score, infra_score=infra_score,
            success_wobble=wobble - 20.0, noise=noise * 0.5,
            prestige_bonus=team_prestige - world.prestige.get(team_name, team_prestige))

    score = (
        recruit.prefers_prestige * prestige_score
        + recruit.prefers_geography * geo_score
        + recruit.prefers_nil * nil_score
        + recruit.prefers_coaching * coach_score
        + recruit.prefers_facilities * infra_score
        + recruit.prefers_playing_time * playing_time_score
        + recruit.prefers_program_success * program_success_score
        + noise
    )
    return max(0.0, min(100.0, score))


def simulate_recruit_decisions(
    pool: List[Recruit],
    team_boards: Dict[str, RecruitingBoard],
    team_prestige: Dict[str, int],
    team_regions: Dict[str, str],
    nil_offers: Dict[str, Dict[str, float]],
    rng: Optional[random.Random] = None,
    team_coaching_scores: Optional[Dict[str, float]] = None,
    coaching_prestige_bonus: Optional[Dict[str, int]] = None,
    team_infrastructure: Optional[Dict[str, Dict[str, int]]] = None,
    team_rosters: Optional[Dict[str, List[Dict]]] = None,
    world=None,
) -> Dict[str, List[Recruit]]:
    """
    Simulate all recruits making their decisions.

    Processes recruits from highest-star to lowest. Each recruit picks
    the offering team with the best score (if any offers exist).

    Roster-aware: recruits consider position depth when deciding. If a
    team already has many players at the recruit's position, the recruit
    sees less playing time opportunity and may choose a program where
    they can start.

    Args:
        pool:                Full recruit pool.
        team_boards:         Dict of team_name -> RecruitingBoard.
        team_prestige:       Dict of team_name -> prestige (0-100).
        team_regions:        Dict of team_name -> region key.
        nil_offers:          Dict of team_name -> { recruit_id: dollar_amount }.
        rng:                 Seeded Random.
        team_infrastructure: Dict of team_name -> {facilities, campus_life, ...}.
        team_rosters:        Dict of team_name -> list of player dicts with 'position' key.

    Returns:
        Dict of team_name -> list of signed Recruit objects.
    """
    if rng is None:
        rng = random.Random()

    # Find max NIL offer across the whole class for normalisation
    max_nil = 1.0
    for team_nil in nil_offers.values():
        for amt in team_nil.values():
            if amt > max_nil:
                max_nil = amt

    signed_by_team: Dict[str, List[Recruit]] = {tn: [] for tn in team_boards}

    # Build position depth counts per team (existing roster + already committed)
    position_counts: Dict[str, Dict[str, int]] = {}
    for tn in team_boards:
        counts: Dict[str, int] = {}
        # Count existing roster players by position
        if team_rosters and tn in team_rosters:
            for p in team_rosters[tn]:
                pos = p.get("position", "")
                counts[pos] = counts.get(pos, 0) + 1
        position_counts[tn] = counts

    infra = team_infrastructure or {}

    # Process by star rating (top recruits commit first)
    sorted_pool = sorted(pool, key=lambda r: (-r.stars, -r.true_overall))

    for recruit in sorted_pool:
        if recruit.committed_to is not None:
            continue
        if not recruit.offers:
            continue

        best_score = -1.0
        best_team = None

        for team_name in recruit.offers:
            board = team_boards.get(team_name)
            if board is None or not board.has_room():
                continue

            nil_amt = nil_offers.get(team_name, {}).get(recruit.recruit_id, 0.0)
            cs = (team_coaching_scores or {}).get(team_name, 0.0)
            p_bonus = (coaching_prestige_bonus or {}).get(team_name, 0)
            pos_depth = position_counts.get(team_name, {}).get(recruit.position, 0)
            score = _compute_team_score(
                recruit=recruit,
                team_name=team_name,
                team_prestige=min(100, team_prestige.get(team_name, 50) + p_bonus),
                team_region=team_regions.get(team_name, "midwest"),
                nil_offer=nil_amt,
                max_nil_in_class=max_nil,
                rng=rng,
                coaching_score=cs,
                infrastructure=infra.get(team_name),
                position_depth=pos_depth,
                world=world,
                program_success=team_prestige.get(team_name, 50),
            )
            if score > best_score:
                best_score = score
                best_team = team_name

        if best_team is not None:
            recruit.committed_to = best_team
            recruit.signed = True
            board = team_boards[best_team]
            board.committed.append(recruit.recruit_id)
            board.signed.append(recruit.recruit_id)
            signed_by_team[best_team].append(recruit)
            # Update position depth so next recruit sees accurate counts
            pos_counts = position_counts.get(best_team, {})
            pos_counts[recruit.position] = pos_counts.get(recruit.position, 0) + 1
            position_counts[best_team] = pos_counts
            if world is not None:
                world.add(best_team, recruit.position, recruit.true_overall)

    return signed_by_team


# ──────────────────────────────────────────────
# SHORTLIST NARROWING & CRYSTAL BALL
# ──────────────────────────────────────────────

# Decision speed distribution by star tier
_DECISION_SPEED_BY_STARS: Dict[int, List[Tuple[str, float]]] = {
    5: [("early_decider", 0.45), ("normal", 0.40), ("late_decider", 0.15)],
    4: [("early_decider", 0.30), ("normal", 0.50), ("late_decider", 0.20)],
    3: [("early_decider", 0.20), ("normal", 0.50), ("late_decider", 0.30)],
    2: [("early_decider", 0.15), ("normal", 0.45), ("late_decider", 0.40)],
    1: [("early_decider", 0.10), ("normal", 0.40), ("late_decider", 0.50)],
}


def build_recruit_shortlists(
    pool: List[Recruit],
    team_prestige: Dict[str, int],
    team_regions: Dict[str, str],
    nil_offers: Dict[str, Dict[str, float]],
    rng: Optional[random.Random] = None,
    team_coaching_scores: Optional[Dict[str, float]] = None,
    coaching_prestige_bonus: Optional[Dict[str, int]] = None,
    team_infrastructure: Optional[Dict[str, Dict[str, int]]] = None,
    team_rosters: Optional[Dict[str, List[Dict]]] = None,
    world=None,
) -> None:
    """
    For each recruit with offers, build their top-5 and top-3 shortlists.

    This models the real recruiting process where players:
    1. Receive offers from many schools
    2. Narrow to a "top 5" based on initial preferences
    3. Take visits and narrow to "top 3" finalists
    4. Eventually commit to their choice

    Also assigns decision_speed (early/normal/late) and generates
    crystal ball predictions (like 247Sports predictions).

    Mutates recruits in-place.
    """
    if rng is None:
        rng = random.Random()

    max_nil = 1.0
    for team_nil in nil_offers.values():
        for amt in team_nil.values():
            if amt > max_nil:
                max_nil = amt

    infra = team_infrastructure or {}

    for recruit in pool:
        if not recruit.offers or recruit.signed:
            continue

        # Assign decision speed — ineligible recruits always sign late
        if recruit.academic_risk == "ineligible":
            recruit.decision_speed = "late_decider"
        else:
            speeds = _DECISION_SPEED_BY_STARS.get(recruit.stars, _DECISION_SPEED_BY_STARS[3])
            labels, weights = zip(*speeds)
            recruit.decision_speed = rng.choices(labels, weights=weights, k=1)[0]

        # Score all offering teams
        team_scores: List[Tuple[str, float]] = []
        for team_name in recruit.offers:
            nil_amt = nil_offers.get(team_name, {}).get(recruit.recruit_id, 0.0)
            cs = (team_coaching_scores or {}).get(team_name, 0.0)
            p_bonus = (coaching_prestige_bonus or {}).get(team_name, 0)
            pos_depth = 0
            if team_rosters and team_name in team_rosters:
                pos_depth = sum(
                    1 for p in team_rosters[team_name]
                    if p.get("position", "") == recruit.position
                )
            score = _compute_team_score(
                recruit=recruit,
                team_name=team_name,
                team_prestige=min(100, team_prestige.get(team_name, 50) + p_bonus),
                team_region=team_regions.get(team_name, "midwest"),
                nil_offer=nil_amt,
                max_nil_in_class=max_nil,
                rng=rng,
                coaching_score=cs,
                infrastructure=infra.get(team_name),
                position_depth=pos_depth,
                world=world,
            )
            team_scores.append((team_name, score))

        # Sort by score descending
        team_scores.sort(key=lambda x: -x[1])

        # Top 5 (or fewer if less offers)
        recruit.top_schools = [t for t, _ in team_scores[:5]]
        recruit.timeline.append({
            "event": f"Released top {len(recruit.top_schools)}",
            "phase": "pre_signing",
            "week": 0,
        })

        # Assign interest tiers (247Sports-style: hot / warm / cool)
        if team_scores:
            top_score = team_scores[0][1] if team_scores[0][1] > 0 else 1
            for team_name, score in team_scores:
                ratio = score / top_score if top_score > 0 else 0
                if ratio >= 0.85:
                    recruit.school_interest[team_name] = "hot"
                elif ratio >= 0.60:
                    recruit.school_interest[team_name] = "warm"
                else:
                    recruit.school_interest[team_name] = "cool"

        # Top 3 finalists
        recruit.finalist_schools = [t for t, _ in team_scores[:3]]
        recruit.timeline.append({
            "event": f"Narrowed to top {len(recruit.finalist_schools)}",
            "phase": "pre_signing",
            "week": 0,
        })

        # Assign decision date based on decision speed
        if recruit.decision_speed == "early_decider":
            recruit.decision_date = "Early Signing Period"
        elif recruit.decision_speed == "late_decider":
            recruit.decision_date = "Post-Bowl Period"
        else:
            recruit.decision_date = "National Signing Day"

        # Crystal ball predictions (StrikePrediction): normalise scores into %
        if team_scores:
            total = sum(max(0, s) for _, s in team_scores[:5])
            if total > 0:
                for team_name, score in team_scores[:5]:
                    pct = round(max(0, score) / total * 100, 1)
                    recruit.crystal_ball[team_name] = pct
            else:
                for team_name, _ in team_scores[:5]:
                    recruit.crystal_ball[team_name] = round(100 / len(team_scores[:5]), 1)


# ──────────────────────────────────────────────
# COMMISSIONER OVERRIDE
# ──────────────────────────────────────────────

def commissioner_force_sign(
    recruit: Recruit,
    team_name: str,
    board: Optional[RecruitingBoard] = None,
) -> bool:
    """
    Commissioner mode: force-sign a recruit to a specific team.

    Bypasses all preference logic. Useful for narrative/storyline purposes.
    If the recruit was committed elsewhere, decommits first.

    Args:
        recruit:   The recruit to force-sign.
        team_name: Destination team.
        board:     Optional RecruitingBoard to update (adds to signed list).

    Returns:
        True if successful.
    """
    # Decommit from previous team if needed
    if recruit.committed_to and recruit.committed_to != team_name:
        recruit.timeline.append({
            "event": f"Decommitted from {recruit.committed_to} (commissioner override)",
            "phase": "override",
            "week": 0,
        })

    recruit.committed_to = team_name
    recruit.signed = True
    recruit.signing_phase = "override"
    recruit.status = "signed"
    recruit.timeline.append({
        "event": f"Signed with {team_name} (commissioner override)",
        "phase": "override",
        "week": 0,
    })

    if board is not None:
        if recruit.recruit_id not in board.signed:
            board.signed.append(recruit.recruit_id)
        if recruit.recruit_id not in board.committed:
            board.committed.append(recruit.recruit_id)

    return True


# ──────────────────────────────────────────────
# PHASED SIGNING SYSTEM
# ──────────────────────────────────────────────

# Phase configuration: (phase_name, fraction_of_pool_eligible, weeks_in_phase)
_SIGNING_PHASES = [
    ("early", 0.35, 4),       # Early signing period: ~35% of recruits sign over 4 weeks
    ("regular", 0.50, 6),     # Regular signing day window: ~50% sign over 6 weeks
    ("post_bowl", 0.15, 3),   # Post-bowl/playoff: last ~15% sign over 3 weeks
]


def simulate_phased_signing(
    pool: List[Recruit],
    team_boards: Dict[str, RecruitingBoard],
    team_prestige: Dict[str, int],
    team_regions: Dict[str, str],
    nil_offers: Dict[str, Dict[str, float]],
    rng: Optional[random.Random] = None,
    team_coaching_scores: Optional[Dict[str, float]] = None,
    coaching_prestige_bonus: Optional[Dict[str, int]] = None,
    team_infrastructure: Optional[Dict[str, Dict[str, int]]] = None,
    team_rosters: Optional[Dict[str, List[Dict]]] = None,
    world=None,
) -> Dict[str, object]:
    """
    Simulate recruits signing across multiple phases and weeks.

    Instead of all recruits signing at once, they sign in waves:
    - Early signing period: ~35% of recruits, spread across 4 weeks
    - Regular signing day: ~50% of recruits, spread across 6 weeks
    - Post-bowl/playoff: ~15% of recruits, spread across 3 weeks

    Within each phase, recruits from ALL star levels sign (not top-down).
    Each week a batch of eligible recruits makes decisions based on their
    preferences with randomised ordering.

    Returns:
        {
            "signed_by_team": { team_name: [Recruit, ...] },
            "signing_log": [
                { "phase": str, "week": int, "recruit": str, "team": str, "stars": int },
                ...
            ],
            "unsigned": [Recruit, ...],   # recruits who got no offers or didn't sign
            "phase_summary": {
                "early": { "count": int, "by_stars": {1: n, 2: n, ...} },
                "regular": { ... },
                "post_bowl": { ... },
            },
        }
    """
    if rng is None:
        rng = random.Random()

    # Step 1: Build shortlists (top-5, top-3, crystal ball) for all recruits
    build_recruit_shortlists(
        pool=pool,
        team_prestige=team_prestige,
        team_regions=team_regions,
        nil_offers=nil_offers,
        rng=rng,
        team_coaching_scores=team_coaching_scores,
        coaching_prestige_bonus=coaching_prestige_bonus,
        team_infrastructure=team_infrastructure,
        team_rosters=team_rosters,
        world=world,
    )

    # Find max NIL offer for normalisation
    max_nil = 1.0
    for team_nil in nil_offers.values():
        for amt in team_nil.values():
            if amt > max_nil:
                max_nil = amt

    signed_by_team: Dict[str, List[Recruit]] = {tn: [] for tn in team_boards}
    signing_log: List[Dict] = []
    phase_summary: Dict[str, Dict] = {}

    # Build position depth counts per team
    position_counts: Dict[str, Dict[str, int]] = {}
    for tn in team_boards:
        counts: Dict[str, int] = {}
        if team_rosters and tn in team_rosters:
            for p in team_rosters[tn]:
                pos = p.get("position", "")
                counts[pos] = counts.get(pos, 0) + 1
        position_counts[tn] = counts

    infra = team_infrastructure or {}

    # Separate recruits with offers from those without
    available = [r for r in pool if r.committed_to is None and not r.signed and r.offers]

    # Shuffle available recruits — signing order is NOT strictly by stars
    rng.shuffle(available)

    # Assign each recruit to a phase based on decision_speed + star tier
    phase_pools: Dict[str, List[Recruit]] = {"early": [], "regular": [], "post_bowl": []}

    for recruit in available:
        # Decision speed drives phase assignment more than stars alone
        if recruit.decision_speed == "early_decider":
            weights = [0.70, 0.25, 0.05]
        elif recruit.decision_speed == "late_decider":
            weights = [0.10, 0.40, 0.50]
        else:  # normal
            if recruit.stars >= 4:
                weights = [0.45, 0.45, 0.10]
            elif recruit.stars == 3:
                weights = [0.30, 0.50, 0.20]
            else:
                weights = [0.20, 0.50, 0.30]

        phase = rng.choices(["early", "regular", "post_bowl"], weights=weights, k=1)[0]
        phase_pools[phase].append(recruit)

    # With motivations on, a program keeps its last places for the higher
    # rated recruits (HOLD_FOR_STARS and up) on its board who still have it
    # among their finalists.
    # Without this a program's class filled in the order recruits happened
    # to decide, and a five star who decided late found every school she
    # wanted full.
    hold_targets: Dict[str, List[Recruit]] = {}
    if world is not None:
        by_id = {r.recruit_id: r for r in pool}
        for tn, board in team_boards.items():
            hold_targets[tn] = [by_id[rid] for rid in board.offered
                                if rid in by_id and tn in by_id[rid].finalist_schools]

    def _held(team_name: str, recruit: Recruit) -> bool:
        board = team_boards[team_name]
        left = board.scholarships_available - board.get_committed_count()
        ahead = sum(1 for r2 in hold_targets.get(team_name, ())
                    if r2.stars >= HOLD_FOR_STARS and r2.stars > recruit.stars
                    and r2.committed_to is None and not r2.signed)
        return ahead >= left

    carried: List[Recruit] = []   # recruits still waiting from an earlier phase

    # Process each phase
    for phase_name, _, weeks_in_phase in _SIGNING_PHASES:
        phase_recruits = phase_pools[phase_name] + carried
        carried = []
        rng.shuffle(phase_recruits)  # randomise within phase

        phase_count = 0
        phase_by_stars: Dict[int, int] = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}

        # Distribute recruits across weeks in this phase
        if not phase_recruits:
            phase_summary[phase_name] = {"count": 0, "by_stars": phase_by_stars}
            continue

        # Split into weekly batches
        batch_size = max(1, len(phase_recruits) // weeks_in_phase)
        weekly_batches: List[List[Recruit]] = []
        for w in range(weeks_in_phase):
            start = w * batch_size
            if w == weeks_in_phase - 1:
                weekly_batches.append(phase_recruits[start:])
            else:
                weekly_batches.append(phase_recruits[start:start + batch_size])

        last_phase = phase_name == _SIGNING_PHASES[-1][0]

        def decide(recruit, week_num, hold):
            """One recruit makes her choice. Returns "signed", "waits" or None."""
            best_score = -1.0
            best_team = None

            # Recruits choose from their finalist schools (top 3),
            # falling back to top 5 if all finalists are full
            candidate_teams = recruit.finalist_schools or recruit.top_schools or recruit.offers
            if not any(team_boards.get(t, None) and team_boards[t].has_room() for t in candidate_teams):
                candidate_teams = recruit.top_schools or recruit.offers
            if not any(team_boards.get(t, None) and team_boards[t].has_room() for t in candidate_teams):
                candidate_teams = recruit.offers

            for team_name in candidate_teams:
                board = team_boards.get(team_name)
                if board is None or not board.has_room():
                    continue

                nil_amt = nil_offers.get(team_name, {}).get(recruit.recruit_id, 0.0)
                cs = (team_coaching_scores or {}).get(team_name, 0.0)
                p_bonus = (coaching_prestige_bonus or {}).get(team_name, 0)
                pos_depth = position_counts.get(team_name, {}).get(recruit.position, 0)
                score = _compute_team_score(
                    recruit=recruit,
                    team_name=team_name,
                    team_prestige=min(100, team_prestige.get(team_name, 50) + p_bonus),
                    team_region=team_regions.get(team_name, "midwest"),
                    nil_offer=nil_amt,
                    max_nil_in_class=max_nil,
                    rng=rng,
                    coaching_score=cs,
                    infrastructure=infra.get(team_name),
                    position_depth=pos_depth,
                    world=world,
                )
                if score > best_score:
                    best_score = score
                    best_team = team_name

            if best_team is None:
                return None
            if hold and _held(best_team, recruit):
                # Her first choice is keeping its last places for higher
                # rated recruits who have not decided. She waits.
                return "waits"

            recruit.committed_to = best_team
            recruit.signed = True
            recruit.signing_phase = phase_name
            recruit.signing_week = week_num
            recruit.status = "signed"
            recruit.timeline.append({
                "event": f"Committed to {best_team}",
                "phase": phase_name,
                "week": week_num,
            })
            board = team_boards[best_team]
            board.committed.append(recruit.recruit_id)
            board.signed.append(recruit.recruit_id)
            signed_by_team[best_team].append(recruit)
            # Update position depth
            pos_counts = position_counts.get(best_team, {})
            pos_counts[recruit.position] = pos_counts.get(recruit.position, 0) + 1
            position_counts[best_team] = pos_counts
            if world is not None:
                world.add(best_team, recruit.position, recruit.true_overall)

            signing_log.append({
                "phase": phase_name,
                "week": week_num,
                "recruit": recruit.full_name,
                "recruit_id": recruit.recruit_id,
                "team": best_team,
                "stars": recruit.stars,
                "position": recruit.position,
            })
            return "signed"

        waiting: List[Recruit] = []
        for week_num, batch in enumerate(weekly_batches, 1):
            final_week = last_phase and week_num == len(weekly_batches)
            for recruit in batch:
                if recruit.committed_to is not None or recruit.signed:
                    continue
                outcome = decide(recruit, week_num, hold=world is not None and not final_week)
                if outcome == "signed":
                    phase_count += 1
                    phase_by_stars[recruit.stars] = phase_by_stars.get(recruit.stars, 0) + 1
                elif outcome == "waits":
                    waiting.append(recruit)

        # Recruits who waited on a program holding places choose again once
        # the phase is over, the highest rated first. In the last phase
        # nobody holds a place any longer.
        waiting.sort(key=lambda r: (-r.stars, -r.true_overall, r.recruit_id))
        for recruit in waiting:
            outcome = decide(recruit, len(weekly_batches), hold=not last_phase)
            if outcome == "signed":
                phase_count += 1
                phase_by_stars[recruit.stars] = phase_by_stars.get(recruit.stars, 0) + 1
            elif outcome == "waits" and not last_phase:
                carried.append(recruit)

        phase_summary[phase_name] = {"count": phase_count, "by_stars": phase_by_stars}

    # Collect unsigned recruits (had offers but all teams full, or no offers)
    unsigned = [r for r in pool if not r.signed]

    return {
        "signed_by_team": signed_by_team,
        "signing_log": signing_log,
        "unsigned": unsigned,
        "phase_summary": phase_summary,
    }


def assign_walkon_players(
    unsigned_pool: List[Recruit],
    team_roster_counts: Dict[str, int],
    team_portal_losses: Dict[str, int],
    team_portal_gains: Dict[str, int],
    roster_target: int = XIII.STANDARD_ROSTER_SIZE,
    max_walkons_per_team: int = 4,
    rng: Optional[random.Random] = None,
) -> Dict[str, List[Recruit]]:
    """
    Assign unsigned HIGH SCHOOL recruits as walk-ons to teams that need them.

    Walk-ons go to programs that:
    1. Lost players to the transfer portal AND
    2. Didn't fully replace them through portal gains or recruiting

    Walk-ons are ONLY high school players (never portal transfers).
    Rosters can exceed the standard roster target to accommodate walk-ons.

    Args:
        unsigned_pool:      Unsigned recruits from the signing phases.
        team_roster_counts: Current roster size per team (after portal/signing).
        team_portal_losses: Number of players each team lost to portal.
        team_portal_gains:  Number of portal players each team gained.
        roster_target:      Base roster target.
        max_walkons_per_team: Cap on walk-ons per team per year.
        rng:                Seeded random.

    Returns:
        Dict of team_name -> list of walk-on Recruit objects.
    """
    if rng is None:
        rng = random.Random()

    walkons_by_team: Dict[str, List[Recruit]] = {}

    # Find teams with unresolved roster gaps from portal losses
    teams_needing_walkons: List[Tuple[str, int]] = []
    for team_name, current_count in team_roster_counts.items():
        losses = team_portal_losses.get(team_name, 0)
        gains = team_portal_gains.get(team_name, 0)
        # Team needs walk-ons if they lost more than they gained AND are under target
        unresolved = max(0, losses - gains)
        roster_gap = max(0, roster_target - current_count)
        need = min(max_walkons_per_team, max(unresolved, roster_gap))
        if need > 0:
            teams_needing_walkons.append((team_name, need))

    if not teams_needing_walkons or not unsigned_pool:
        return walkons_by_team

    # Sort teams by need (most desperate first)
    teams_needing_walkons.sort(key=lambda x: -x[1])

    # Filter to only HS recruits (not portal players — they don't have is_walkon set)
    hs_available = [r for r in unsigned_pool if not r.signed and r.committed_to is None]
    rng.shuffle(hs_available)

    idx = 0
    for team_name, spots_needed in teams_needing_walkons:
        assigned = []
        for _ in range(spots_needed):
            if idx >= len(hs_available):
                break
            recruit = hs_available[idx]
            recruit.committed_to = team_name
            recruit.signed = True
            recruit.signing_phase = "walkon"
            recruit.signing_week = 0
            recruit.is_walkon = True
            assigned.append(recruit)
            idx += 1
        if assigned:
            walkons_by_team[team_name] = assigned

    return walkons_by_team


# ──────────────────────────────────────────────
# AI RECRUITING (for CPU-controlled teams)
# ──────────────────────────────────────────────

#: A program keeps its last places for undecided recruits with this many stars.
HOLD_FOR_STARS = 5

_GROUP_SIZE = {"Viper": 3, "Zeroback": 3, "Halfback": 4, "Wingback": 4, "Slotback": 4,
               "Keeper": 3, "Offensive Line": 8, "Defensive Line": 7, **XIII.DEPTH}

#: With motivations on, how much harder a program leans toward recruits whose
#: skills fit its scheme (the fit itself stays within plus or minus 8%).
BOARD_FIT_PULL = 2.5


def auto_recruit_team(
    team_name: str,
    pool: List[Recruit],
    team_prestige: int,
    team_region: str,
    scholarships: int = 8,
    nil_budget: float = 500_000.0,
    rng: Optional[random.Random] = None,
    current_roster: Optional[List[Dict]] = None,
    coaching_staff: Optional[Dict] = None,
    style_config: Optional[Dict[str, str]] = None,
    position_staff: Optional[Dict] = None,
    world=None,
    recruiting_network=None,
) -> Tuple[RecruitingBoard, Dict[str, float]]:
    """
    Auto-recruit for a CPU team. Returns the board and NIL offers dict.

    Strategy:
    - Prioritise recruits from home region
    - Higher-prestige teams target higher-star recruits
    - Deprioritise positions where the team is already deep
    - Spread NIL budget across top targets
    """
    if rng is None:
        rng = random.Random()

    board = RecruitingBoard(
        team_name=team_name,
        scholarships_available=scholarships,
        scouting_points=100,  # AI gets enough to scout freely
    )

    nil_offers: Dict[str, float] = {}

    # Count existing roster depth by position
    pos_depth: Dict[str, int] = {}
    if current_roster:
        for p in current_roster:
            pos = p.get("position", "")
            pos_depth[pos] = pos_depth.get(pos, 0) + 1

    # Filter available recruits (not yet committed)
    available = [r for r in pool if r.committed_to is None and not r.signed]

    # Resolve the calling staff once, not for every prospect.
    from engine.coach_recruiting_fit import recruiting_preferences, recruiting_fit
    from engine.kicking_specialists import recruit_kicking_fit
    preferences = recruiting_preferences(coaching_staff, style_config)
    from engine.position_staff import recruiting_multiplier
    from engine.program_policy import program_policy, roster_horizon, recruit_preference
    policy = program_policy(coaching_staff)
    horizon = roster_horizon(current_roster)
    stature = world.prestige_score(team_name) / 100.0 if world is not None else 0.0
    local_reach = stature ** 2
    # Score each recruit for this team
    scored: List[Tuple[float, Recruit]] = []
    for recruit in available:
        # Prestige-based targeting: higher prestige teams aim higher
        star_match = 1.0
        if team_prestige >= 80 and recruit.stars >= 4:
            star_match = 1.5
        elif team_prestige >= 60 and recruit.stars >= 3:
            star_match = 1.3
        elif team_prestige < 40 and recruit.stars <= 3:
            star_match = 1.2
        if world is not None:
            # Prestige runs low and close together in a young dynasty, so
            # aim by how big the program is (engine/motivation.py).
            star_match = 1.0
            if stature >= 0.75 and recruit.stars >= 4:
                star_match = 1.5
            elif stature >= 0.50 and recruit.stars >= 3:
                star_match = 1.3
            elif stature < 0.35 and recruit.stars <= 3:
                star_match = 1.2

        # Geography bonus
        geo = 1.4 if recruit.region == team_region else 1.0
        if world is not None:
            # Programs work the ground near them (engine/motivation.py).
            # The biggest programs recruit the whole country.
            d = world.miles(recruit, team_name)
            geo = 1.0 if d is None else (1.5 if d <= 150 else 1.3 if d <= 500 else 1.1 if d <= 900 else 1.0)
            geo = 1.0 + (geo - 1.0) * (1.0 - 0.8 * local_reach)

        # Overseas relationships improve targeting, not ability.
        if recruiting_network and recruit.region not in _REGIONS:
            geo *= 1.0 + .03 * min(5, max(0, recruiting_network.get(recruit.region, 0)))

        # Position need: deprioritise positions we're already stacked at
        depth = pos_depth.get(recruit.position, 0)
        if depth >= 5:
            need_mult = 0.6   # way overstocked — barely interested
        elif depth >= 4:
            need_mult = 0.75  # full — mild interest
        elif depth >= 3:
            need_mult = 0.9   # adequate — slight discount
        else:
            need_mult = 1.1   # real need — bonus interest
        if world is not None:
            # Count need against the size of the position group. The fixed
            # counts above call every line group overstocked, so no big
            # program offered the best linemen.
            short = _GROUP_SIZE.get(recruit.position, 4) - depth
            need_mult = 0.6 if short <= 0 else 0.75 if short == 1 else 0.9 if short == 2 else 1.1

        # Overall desirability
        base = recruit.stars * 20 + recruit.true_overall * 0.3
        fit = recruiting_fit(recruit, preferences)
        if world is not None:
            # Programs recruit players who fit what they run.
            fit *= BOARD_FIT_PULL
        # Kicking where it matters: Keepers, defensive backs, kicking
        # archetypes, the odd lineman (engine/kicking_specialists.py).
        fit += recruit_kicking_fit(recruit)
        score = (base * star_match * geo * need_mult * (1 + fit)
                 * recruiting_multiplier(position_staff, recruit)
                 * recruit_preference(recruit, policy, horizon) + rng.uniform(-5, 5))
        scored.append((score, recruit))

    scored.sort(key=lambda x: x[0], reverse=True)

    # Offer to top N candidates (up to max_offers)
    offer_count = min(board.max_offers, len(scored))
    for i in range(offer_count):
        _, recruit = scored[i]
        board.offer(recruit)

        # Allocate NIL: top target gets ~30%, then decreasing
        if i < scholarships:
            share = nil_budget * (0.30 if i == 0 else 0.15 / max(1, i))
            nil_offers[recruit.recruit_id] = share

    return board, nil_offers


def run_full_recruiting_cycle(
    year: int,
    team_names: List[str],
    human_team: str,
    human_board: Optional[RecruitingBoard],
    human_nil_offers: Optional[Dict[str, float]],
    team_prestige: Dict[str, int],
    team_regions: Dict[str, str],
    scholarships_per_team: Dict[str, int],
    nil_budgets: Dict[str, float],
    pool_size: int = 1500,
    rng: Optional[random.Random] = None,
    team_coaching_scores: Optional[Dict[str, float]] = None,
    coaching_prestige_bonus: Optional[Dict[str, int]] = None,
    team_infrastructure: Optional[Dict[str, Dict[str, int]]] = None,
    team_rosters: Optional[Dict[str, List[Dict]]] = None,
    team_portal_losses: Optional[Dict[str, int]] = None,
    team_portal_gains: Optional[Dict[str, int]] = None,
    hs_pool: Optional[List[Recruit]] = None,
    team_coaching_staffs: Optional[Dict[str, Dict]] = None,
    team_style_configs: Optional[Dict[str, Dict[str, str]]] = None,
    team_position_staffs: Optional[Dict[str, Dict]] = None,
    world=None,
    before_signing=None,
    dynasty=None,
) -> Dict[str, object]:
    """
    Run a complete recruiting cycle with phased signing.

    Recruits sign in waves across early signing, regular signing day,
    and post-bowl periods. Unsigned players become walk-ons at programs
    with unresolved roster gaps from portal losses.

    Args:
        team_infrastructure: Dict of team_name -> {facilities, campus_life, ...}.
        team_rosters:        Dict of team_name -> list of player dicts for depth calc.
        team_portal_losses:  Dict of team_name -> number of players lost to portal.
        team_portal_gains:   Dict of team_name -> number of portal players gained.

    Returns:
        {
            "pool": List[Recruit],
            "signed": { team_name: [Recruit, ...] },
            "boards": { team_name: RecruitingBoard },
            "class_rankings": [(team_name, avg_stars, count), ...],
            "signing_log": [...],
            "phase_summary": { "early": {...}, "regular": {...}, "post_bowl": {...} },
            "walkons": { team_name: [Recruit, ...] },
        }
    """
    if rng is None:
        rng = random.Random(year)

    pool = hs_pool if hs_pool else generate_recruit_class(year=year, size=pool_size, rng=rng)

    boards: Dict[str, RecruitingBoard] = {}
    all_nil: Dict[str, Dict[str, float]] = {}

    for team in team_names:
        if team == human_team and human_board is not None:
            boards[team] = human_board
            all_nil[team] = human_nil_offers or {}
        else:
            roster = (team_rosters or {}).get(team)
            board, nil = auto_recruit_team(
                team_name=team,
                pool=pool,
                team_prestige=team_prestige.get(team, 50),
                team_region=team_regions.get(team, "midwest"),
                scholarships=scholarships_per_team.get(team, 8),
                nil_budget=nil_budgets.get(team, 500_000.0),
                rng=rng,
                current_roster=roster,
                coaching_staff=(team_coaching_staffs or {}).get(team),
                style_config=(team_style_configs or {}).get(team),
                position_staff=(team_position_staffs or {}).get(team),
                world=world,
                recruiting_network=(getattr(dynasty, 'nil_state', {}) or {}).get('recruiting_networks', {}).get(team, {}),
            )
            boards[team] = board
            all_nil[team] = nil

    aid_offers = {}
    if dynasty is not None:
        from engine.commissioner_recruiting import merge_funding, decision_offers
        all_nil, aid_offers = merge_funding(dynasty, year, pool, boards, all_nil, nil_budgets)

    # A last look at the offers before anyone signs: boosters raising one
    # offer for a franchise player (engine/nil_economy.py).
    if before_signing is not None:
        before_signing(boards, all_nil, pool)

    # Use phased signing instead of single-pass
    phased_result = simulate_phased_signing(
        pool=pool,
        team_boards=boards,
        team_prestige=team_prestige,
        team_regions=team_regions,
        nil_offers=decision_offers(all_nil, aid_offers) if dynasty is not None else all_nil,
        rng=rng,
        team_coaching_scores=team_coaching_scores,
        coaching_prestige_bonus=coaching_prestige_bonus,
        team_infrastructure=team_infrastructure,
        team_rosters=team_rosters,
        world=world,
    )

    signed = phased_result["signed_by_team"]

    # Assign walk-ons from unsigned pool
    walkons: Dict[str, List[Recruit]] = {}
    if phased_result["unsigned"] and team_portal_losses:
        # Calculate current roster counts (existing + signed recruits)
        roster_counts: Dict[str, int] = {}
        for tn in team_names:
            existing = len((team_rosters or {}).get(tn, []))
            newly_signed = len(signed.get(tn, []))
            roster_counts[tn] = existing + newly_signed

        walkons = assign_walkon_players(
            unsigned_pool=phased_result["unsigned"],
            team_roster_counts=roster_counts,
            team_portal_losses=team_portal_losses or {},
            team_portal_gains=team_portal_gains or {},
            rng=rng,
        )
        # Merge walk-ons into signed dict for roster building
        for tn, wo_list in walkons.items():
            if tn not in signed:
                signed[tn] = []
            signed[tn].extend(wo_list)

    # Class rankings (exclude walk-ons from star averages)
    rankings: List[Tuple[str, float, int]] = []
    for team, recruits in signed.items():
        scholarship_recruits = [r for r in recruits if not r.is_walkon]
        if scholarship_recruits:
            avg = sum(r.stars for r in scholarship_recruits) / len(scholarship_recruits)
            rankings.append((team, round(avg, 2), len(scholarship_recruits)))
    rankings.sort(key=lambda x: (-x[1], -x[2]))

    return {
        "pool": pool,
        "signed": signed,
        "boards": boards,
        "nil_offers": all_nil,
        "aid_offers": aid_offers,
        "class_rankings": rankings,
        "signing_log": phased_result["signing_log"],
        "phase_summary": phased_result["phase_summary"],
        "walkons": walkons,
    }


# ──────────────────────────────────────────────
# HIGH SCHOOL RECRUITING PIPELINE
# ──────────────────────────────────────────────

_HS_GRADES = ["9th", "10th", "11th", "12th"]

# Star visibility by grade — younger players have less reliable scouting
_SCOUTING_NOISE_BY_GRADE: Dict[str, int] = {
    "9th": 8,   # huge uncertainty
    "10th": 5,
    "11th": 3,
    "12th": 1,  # nearly accurate
}

# What fraction of true attributes are visible per grade
_ATTRS_VISIBLE_BY_GRADE: Dict[str, int] = {
    "9th": 2,    # only top-2 attrs visible
    "10th": 4,   # top-4
    "11th": 7,   # top-7
    "12th": 11,  # all 11
}

# Chance of a star "miss" (underrated or overrated) by grade
_STAR_MISS_CHANCE: Dict[str, float] = {
    "9th": 0.40,   # 40% chance star rating is off by 1-2
    "10th": 0.30,
    "11th": 0.15,
    "12th": 0.05,
}


@dataclass
class HSProspect:
    """A high school prospect tracked across multiple years.

    Unlike a Recruit (which exists for one recruiting cycle), an HSProspect
    persists across 4 HS years. Their scouted_stars and visible attributes
    become more accurate as they age from 9th to 12th grade.
    """
    recruit: Recruit
    grade: str                   # "9th", "10th", "11th", "12th"
    scouted_stars: int           # what evaluators *think* stars are (may differ from true)
    national_rank: int = 0       # rank within national class
    position_rank: int = 0       # rank within position group
    regional_rank: int = 0       # rank within region
    watched_by: List[str] = field(default_factory=list)   # team names tracking this player
    development_notes: List[str] = field(default_factory=list)
    breakout: bool = False       # flagged as potential breakout (sleeper)

    @property
    def is_alpha(self) -> bool:
        """An 'alpha' prospect: scouted as 4-5 star OR true overall 80+."""
        return self.scouted_stars >= 4 or self.recruit.true_overall >= 80

    @property
    def is_sleeper(self) -> bool:
        """Underrated: scouted low but true talent is much higher."""
        return (self.scouted_stars <= 2 and self.recruit.true_overall >= 75) or self.breakout

    def to_dict(self) -> dict:
        d = self.recruit.to_dict()
        d["grade"] = self.grade
        d["scouted_stars"] = self.scouted_stars
        d["national_rank"] = self.national_rank
        d["position_rank"] = self.position_rank
        d["regional_rank"] = self.regional_rank
        d["watched_by"] = list(self.watched_by)
        d["is_alpha"] = self.is_alpha
        d["is_sleeper"] = self.is_sleeper
        d["development_notes"] = list(self.development_notes)
        d["breakout"] = self.breakout
        return d


def _apply_scouting_noise(true_stars: int, grade: str, rng: random.Random) -> int:
    """Determine what evaluators think the star rating is for this grade level."""
    miss_chance = _STAR_MISS_CHANCE.get(grade, 0.05)
    if rng.random() < miss_chance:
        # Misrate: shift by ±1 or ±2
        shift = rng.choice([-2, -1, 1, 2])
        # Overrating is slightly more common for younger players
        if grade in ("9th", "10th") and rng.random() < 0.3:
            shift = abs(shift)  # bias toward overrating
        return max(1, min(5, true_stars + shift))
    return true_stars


def _apply_hs_development(
    prospect: HSProspect,
    rng: random.Random,
) -> List[str]:
    """Simulate one year of HS development — attributes may shift.

    Returns list of development note strings.
    """
    recruit = prospect.recruit
    notes: List[str] = []
    dev_trait = recruit.true_development

    # Base improvement chance by development trait
    improve_chance = {
        "quick": 0.70,
        "normal": 0.50,
        "slow": 0.30,
        "late_bloomer": 0.25 if prospect.grade in ("9th", "10th") else 0.65,
    }.get(dev_trait, 0.50)

    # How much attributes can change (younger = more volatile)
    max_gain = {"9th": 5, "10th": 4, "11th": 3, "12th": 2}.get(prospect.grade, 2)
    max_loss = {"9th": 3, "10th": 2, "11th": 1, "12th": 0}.get(prospect.grade, 1)

    attrs = [
        "true_speed", "true_stamina", "true_agility", "true_power",
        "true_awareness", "true_hands", "true_kicking", "true_kick_power",
        "true_kick_accuracy", "true_lateral_skill", "true_tackling",
    ]

    improved_any = False
    for attr in attrs:
        current = getattr(recruit, attr)
        if rng.random() < improve_chance:
            gain = rng.randint(1, max_gain)
            new_val = min(99, current + gain)
            setattr(recruit, attr, new_val)
            if gain >= 3:
                improved_any = True
        elif rng.random() < 0.10 and max_loss > 0:
            # Small regression chance (injury, laziness, etc.)
            loss = rng.randint(1, max_loss)
            setattr(recruit, attr, max(10, current - loss))

    if improved_any:
        notes.append(f"Notable improvement during {prospect.grade} grade year")

    # Breakout detection: late_bloomer or slow developer suddenly jumps
    if dev_trait in ("late_bloomer", "slow") and prospect.grade in ("11th", "12th"):
        if recruit.true_overall >= 78 and prospect.scouted_stars <= 3:
            prospect.breakout = True
            notes.append("BREAKOUT: True talent emerging — potential hidden gem")

    # Potential can shift slightly for younger players
    if prospect.grade in ("9th", "10th") and rng.random() < 0.15:
        shift = rng.choice([-1, 1])
        recruit.true_potential = max(1, min(5, recruit.true_potential + shift))
        if shift > 0:
            notes.append("Potential ceiling raised")

    return notes


def generate_hs_class(
    grade: str,
    size: int = 1500,
    rng: Optional[random.Random] = None,
    seed: Optional[int] = None,
    graduation_year: Optional[int] = None,
) -> List[HSProspect]:
    """Generate a high school class at a specific grade level.

    Args:
        grade: "9th", "10th", "11th", or "12th".
        size: Number of prospects in the class.
        rng: Seeded Random for reproducibility.
        seed: Alternative to rng — creates Random(seed).
        graduation_year: Stable class identity for a persistent dynasty pipeline.

    Returns:
        List of HSProspect objects sorted by scouted_stars descending.
    """
    if rng is None:
        rng = random.Random(seed if seed is not None else stable_hash(grade))

    prospects: List[HSProspect] = []
    for i in range(size):
        rid = (f"HS-{graduation_year}-{i:04d}" if graduation_year is not None
               else f"HS-{grade}-{i:04d}")
        from engine.talent import HS_YEAR_GAP
        gap = HS_YEAR_GAP[{"9th":"Freshman","10th":"Sophomore","11th":"Junior","12th":"Senior"}[grade]]
        recruit = generate_single_recruit(recruit_id=rid, rng=rng, hs_year_gap=gap)
        scouted = _apply_scouting_noise(recruit.stars, grade, rng)
        prospect = HSProspect(recruit=recruit, grade=grade, scouted_stars=scouted)
        prospects.append(prospect)

    # Rank nationally, by position, and by region
    _rank_hs_class(prospects)

    return prospects


def seed_recruiting_interest(
    prospects: List[HSProspect],
    team_names: List[str],
    team_prestige: Optional[Dict[str, int]] = None,
    rng: Optional[random.Random] = None,
) -> None:
    """Populate interest, offers, timelines, and crystal ball predictions.

    Called after generate_hs_class to make recruit profiles feel alive —
    schools are already interested, some have offered, top recruits have
    full shortlists. Interest and offers are seeded stochastically based
    on star rating, with higher-prestige schools targeting higher-star kids.

    The system is intentionally noisy — a 3-star kid might have a random
    blue blood interested (saw something on film), and a 5-star might not
    have interest from a mid-major (they know they can't win the battle).
    """
    if rng is None:
        rng = random.Random()
    if not team_names:
        return

    # Build prestige tiers if we have prestige data
    if team_prestige is None:
        # Assign synthetic prestige based on position in list
        team_prestige = {}
        for i, t in enumerate(sorted(team_names)):
            # Spread from 20-90 across all teams
            team_prestige[t] = max(15, min(90, int(20 + (i / max(1, len(team_names) - 1)) * 70)))

    team_prestige = {t: team_prestige.get(t, 50) for t in team_names}
    elite_teams = [t for t, p in team_prestige.items() if p >= 75]
    strong_teams = [t for t, p in team_prestige.items() if 55 <= p < 75]
    mid_teams = [t for t, p in team_prestige.items() if 35 <= p < 55]
    low_teams = [t for t, p in team_prestige.items() if p < 35]

    grade = prospects[0].grade if prospects else "12th"

    # Grade-based development: 12th graders have most offers, 9th graders just interest
    grade_offer_mult = {"12th": 1.0, "11th": 0.5, "10th": 0.2, "9th": 0.05}
    offer_mult = grade_offer_mult.get(grade, 0.3)

    for p in prospects:
        r = p.recruit
        stars = p.scouted_stars

        # ── Determine how many schools are interested ──
        # Tiered by star rating — mirrors real recruiting
        if stars >= 5:
            n_interested = rng.randint(min(15, len(team_names)), min(30, len(team_names)))
            n_offers = int(rng.randint(8, 20) * offer_mult)
        elif stars >= 4:
            n_interested = rng.randint(min(10, len(team_names)), min(20, len(team_names)))
            n_offers = int(rng.randint(5, 12) * offer_mult)
        elif stars >= 3:
            n_interested = rng.randint(min(5, len(team_names)), min(12, len(team_names)))
            n_offers = int(rng.randint(2, 7) * offer_mult)
        elif stars >= 2:
            n_interested = rng.randint(min(2, len(team_names)), min(6, len(team_names)))
            n_offers = int(rng.randint(0, 3) * offer_mult)
        else:
            n_interested = rng.randint(0, min(3, len(team_names)))
            n_offers = int(rng.randint(0, 1) * offer_mult)

        # ── Pick which schools are interested ──
        # Higher-star recruits attract higher-prestige schools
        # But there's always noise — a random mid-major might show up
        interested_pool = []
        if stars >= 4 and elite_teams:
            interested_pool.extend(rng.sample(elite_teams, min(len(elite_teams), rng.randint(3, 8))))
        if stars >= 3 and strong_teams:
            interested_pool.extend(rng.sample(strong_teams, min(len(strong_teams), rng.randint(2, 6))))
        if stars >= 2 and mid_teams:
            interested_pool.extend(rng.sample(mid_teams, min(len(mid_teams), rng.randint(1, 4))))
        if low_teams and rng.random() < 0.3:
            interested_pool.extend(rng.sample(low_teams, min(len(low_teams), rng.randint(1, 2))))

        # Add some noise — random schools that don't fit the tier
        all_teams_list = list(team_names)
        noise_count = rng.randint(0, 3)
        for _ in range(noise_count):
            t = rng.choice(all_teams_list)
            if t not in interested_pool:
                interested_pool.append(t)

        # Trim to target count, filtering out schools that can't admit this recruit
        rng.shuffle(interested_pool)
        interested_schools = []
        for school in interested_pool:
            if len(interested_schools) >= n_interested:
                break
            # Elite/high academic schools won't recruit ineligible kids
            tier_name = get_academic_tier(school, team_prestige.get(school, 50))
            if tier_name in ("elite_academic", "high_academic") and r.academic_risk == "ineligible":
                continue  # can't qualify — school won't even look
            interested_schools.append(school)

        # ── Set interest levels (hot / warm / cool) ──
        for school in interested_schools:
            prestige_diff = team_prestige.get(school, 50) - (stars * 15 + 10)
            if prestige_diff > 10:
                # School is much higher prestige than the kid's star tier
                heat = rng.choice(["cool", "cool", "warm"])
            elif prestige_diff > -10:
                heat = rng.choice(["warm", "warm", "hot"])
            else:
                # Kid is a reach for this school — they're pursuing hard
                heat = rng.choice(["hot", "hot", "warm"])

            r.school_interest[school] = heat
            r.interest[school] = {"hot": rng.randint(70, 95), "warm": rng.randint(40, 69),
                                  "cool": rng.randint(10, 39)}[heat]

        # ── Offers: subset of interested schools ──
        # Schools can only offer if the recruit clears their academic floor.
        # Elite academic schools won't offer a kid with a 2.1 GPA.
        offering_schools = []
        for school in interested_schools[:n_offers + 5]:  # check extra in case some are blocked
            if len(offering_schools) >= n_offers:
                break
            school_prestige = team_prestige.get(school, 50)
            if check_academic_eligibility(r.gpa, r.sat_score, school, school_prestige, rng=rng):
                offering_schools.append(school)
            # else: school interested but can't offer due to academics

        # Ineligible recruits can only go to low-prestige open-enrollment
        # programs.  This funnels talent to small schools that could never
        # normally land top recruits — they sign late, whoever will take them.
        if r.academic_risk == "ineligible":
            low_prestige_threshold = 45
            open_enrollment = [
                t for t in team_names
                if team_prestige.get(t, 50) <= low_prestige_threshold
            ]
            if open_enrollment:
                n_low = max(1, min(5, len(open_enrollment)))
                offering_schools = rng.sample(open_enrollment, min(n_low, len(open_enrollment)))
                # Set interest for these schools — they're pursuing hard
                for school in offering_schools:
                    r.school_interest[school] = "hot"
                    r.interest[school] = rng.randint(70, 95)
            else:
                offering_schools = []
            # Force late signing — these kids figure it out at the last minute
            r.decision_speed = "late_decider"
            r.decision_date = "Post-Bowl Period"

        r.offers = offering_schools

        # ── Top schools shortlist (top 3-5 from offers, fallback to interest) ──
        # Use offering schools as the primary source so predictions stay grounded
        shortlist_source = offering_schools if offering_schools else interested_schools
        if len(shortlist_source) >= 3 and grade in ("12th", "11th"):
            # Weight by prestige + interest
            scored = [(s, team_prestige.get(s, 50) + r.interest.get(s, 50) + rng.uniform(-15, 15))
                      for s in shortlist_source]
            scored.sort(key=lambda x: -x[1])
            r.top_schools = [s for s, _ in scored[:min(5, len(scored))]]
            if len(scored) >= 3:
                r.finalist_schools = [s for s, _ in scored[:3]]
        elif offering_schools and grade in ("12th", "11th"):
            # Fewer than 3 offers — still use them
            scored = [(s, team_prestige.get(s, 50) + r.interest.get(s, 50) + rng.uniform(-15, 15))
                      for s in offering_schools]
            scored.sort(key=lambda x: -x[1])
            r.top_schools = [s for s, _ in scored[:min(5, len(scored))]]
            if len(scored) >= 3:
                r.finalist_schools = [s for s, _ in scored[:3]]

        # ── Crystal Ball / StrikePrediction ──
        # Only predict schools that have actually offered — no phantom predictions
        cb_schools = [s for s in r.top_schools if s in r.offers]
        if cb_schools and grade in ("12th", "11th"):
            total_score = 0
            school_scores = {}
            for school in cb_schools:
                score = (team_prestige.get(school, 50) * r.prefers_prestige
                        + r.interest.get(school, 50) * 0.5
                        + rng.uniform(5, 25))
                school_scores[school] = score
                total_score += score

            if total_score > 0:
                for school, score in school_scores.items():
                    pct = (score / total_score) * 100
                    # Add noise so predictions aren't perfect
                    pct = max(1, min(95, pct + rng.uniform(-10, 10)))
                    r.crystal_ball[school] = round(pct, 1)

        # ── Decision traits (ineligible recruits already forced to late_decider) ──
        if r.academic_risk != "ineligible":
            r.decision_speed = rng.choice(["early_decider", "normal", "normal", "normal", "late_decider"])
            if r.decision_speed == "early_decider" and grade == "12th":
                r.decision_date = rng.choice(["Early Signing Day", "Pre-Season Commitment", "Summer Commitment"])
            elif grade == "12th":
                r.decision_date = rng.choice([None, None, "National Signing Day", "Late Signing Day"])

        # ── Recruiting timeline ──
        timeline = []
        if grade in ("12th", "11th"):
            # Seed some past events
            if interested_schools:
                # First contact events
                for school in interested_schools[:min(3, len(interested_schools))]:
                    timeline.append({
                        "event": f"Received interest from {school}",
                        "phase": "early_contact",
                        "week": rng.randint(1, 8),
                    })

            if offering_schools:
                for school in offering_schools[:min(3, len(offering_schools))]:
                    timeline.append({
                        "event": f"Offered by {school}",
                        "phase": "offers",
                        "week": rng.randint(4, 16),
                    })

            if r.top_schools:
                timeline.append({
                    "event": f"Narrowed list to {len(r.top_schools)} schools",
                    "phase": "narrowing",
                    "week": rng.randint(12, 20),
                })

            # Official visits for top schools
            for school in (r.top_schools or [])[:3]:
                if rng.random() < 0.7:
                    timeline.append({
                        "event": f"Official visit to {school}",
                        "phase": "visits",
                        "week": rng.randint(16, 28),
                    })

        elif grade == "10th":
            if offering_schools:
                timeline.append({
                    "event": f"First offer from {offering_schools[0]}",
                    "phase": "early_contact",
                    "week": rng.randint(1, 12),
                })

        # Sort timeline by week
        timeline.sort(key=lambda e: e["week"])
        r.timeline = timeline

        # ── Dreamsheet: aspirational schools the recruit WANTS ──
        # Doesn't have to match offers — a 3-star kid can dream of Alabama.
        # But higher-star kids have more realistic dreams.
        # ~30-50% overlap with actual interested schools, rest are aspirational.
        dreamsheet = []
        n_dream = rng.randint(3, 8)

        # Start with some schools that are actually interested (realistic dreams)
        overlap = rng.sample(interested_schools, min(len(interested_schools), rng.randint(1, 3))) if interested_schools else []
        dreamsheet.extend(overlap)

        # Add aspirational schools (elite programs the kid grows up watching)
        aspirational_pool = (elite_teams or []) + (strong_teams or [])
        rng.shuffle(aspirational_pool)
        for school in aspirational_pool:
            if len(dreamsheet) >= n_dream:
                break
            if school not in dreamsheet:
                dreamsheet.append(school)

        # For low-star kids, some dreams are totally unrequited
        # The 2-star kid from rural Montana who dreams of Ohio State
        if stars <= 3 and elite_teams and rng.random() < 0.6:
            dream_reach = rng.choice(elite_teams)
            if dream_reach not in dreamsheet and len(dreamsheet) < n_dream:
                dreamsheet.append(dream_reach)

        r.dreamsheet = dreamsheet[:n_dream]


def _rank_hs_class(prospects: List[HSProspect]) -> None:
    """Assign national, position, and regional ranks based on scouted_stars.

    Modifies prospects in-place and sorts by national rank.
    """
    # National ranking: scouted_stars desc, then recruit.overall_estimate desc
    prospects.sort(key=lambda p: (-p.scouted_stars, -p.recruit.overall_estimate))
    for i, p in enumerate(prospects):
        p.national_rank = i + 1

    # Position ranking
    by_pos: Dict[str, List[HSProspect]] = {}
    for p in prospects:
        by_pos.setdefault(p.recruit.position, []).append(p)
    for pos_list in by_pos.values():
        pos_list.sort(key=lambda p: (-p.scouted_stars, -p.recruit.overall_estimate))
        for i, p in enumerate(pos_list):
            p.position_rank = i + 1

    # Regional ranking
    by_region: Dict[str, List[HSProspect]] = {}
    for p in prospects:
        by_region.setdefault(p.recruit.region, []).append(p)
    for region_list in by_region.values():
        region_list.sort(key=lambda p: (-p.scouted_stars, -p.recruit.overall_estimate))
        for i, p in enumerate(region_list):
            p.regional_rank = i + 1


@dataclass
class HSRecruitingPipeline:
    """Four-year high school recruiting pipeline.

    Pre-generates classes for 9th through 12th grade so dynasty mode
    can display upcoming talent and track prospects over time.  Each
    offseason, classes advance one grade (9th→10th→...→12th→eligible)
    and a new 9th grade class is generated.
    """
    classes: Dict[str, List[HSProspect]] = field(default_factory=dict)
    next_graduation_year: Optional[int] = None
    source_league_year: Optional[int] = None

    def generate_initial_pipeline(
        self,
        base_seed: int = 0,
        size_per_class: int = 1500,
        team_names: Optional[List[str]] = None,
        team_prestige: Optional[Dict[str, int]] = None,
    ) -> None:
        """Generate all four HS grade classes from scratch."""
        self.next_graduation_year = base_seed + 5
        for i, grade in enumerate(_HS_GRADES):
            rng = random.Random(base_seed + i * 1000)
            self.classes[grade] = generate_hs_class(
                grade=grade, size=size_per_class, rng=rng,
                graduation_year=base_seed + 4 - i,
            )
            # Seed recruiting interest so profiles aren't empty
            if team_names:
                seed_rng = random.Random(base_seed + i * 1000 + 500)
                seed_recruiting_interest(
                    self.classes[grade], team_names,
                    team_prestige=team_prestige, rng=seed_rng,
                )

    def advance_year(
        self,
        new_9th_seed: int = 0,
        size: int = 1500,
        rng: Optional[random.Random] = None,
    ) -> List[HSProspect]:
        """Advance all classes by one year.

        - 12th graders graduate → returned as the eligible recruiting class
        - 11th → 12th, 10th → 11th, 9th → 10th (with development applied)
        - A fresh 9th grade class is generated

        Returns:
            The graduated 12th-grade class (ready for college recruiting).
        """
        if rng is None:
            rng = random.Random(new_9th_seed)

        # Graduate 12th graders
        graduates = self.classes.pop("12th", [])

        # Advance each class
        grade_progression = [("11th", "12th"), ("10th", "11th"), ("9th", "10th")]
        for old_grade, new_grade in grade_progression:
            prospects = self.classes.pop(old_grade, [])
            for p in prospects:
                p.grade = new_grade
                # Apply development and update scouted stars
                notes = _apply_hs_development(p, rng)
                p.development_notes.extend(notes)
                # Re-scout: star accuracy improves with grade
                p.scouted_stars = _apply_scouting_noise(
                    p.recruit.stars, new_grade, rng,
                )
            _rank_hs_class(prospects)
            self.classes[new_grade] = prospects

        # The cohort sequence advances even if a caller repeats an RNG seed.
        graduation_year = self.next_graduation_year
        if graduation_year is None:
            graduation_year = new_9th_seed + 4
        self.next_graduation_year = graduation_year + 1
        self.classes["9th"] = generate_hs_class(
            grade="9th", size=size, rng=random.Random(new_9th_seed),
            graduation_year=graduation_year,
        )

        return graduates

    def get_top_prospects(
        self,
        n: int = 25,
        grade: Optional[str] = None,
        position: Optional[str] = None,
        region: Optional[str] = None,
    ) -> List[HSProspect]:
        """Get top-ranked prospects with optional filters.

        Args:
            n: Number of prospects to return.
            grade: Filter to a specific grade ("9th", "10th", etc.).
            position: Filter to a specific position.
            region: Filter to a specific region.

        Returns:
            Top N prospects matching filters, sorted by scouted stars/rank.
        """
        candidates: List[HSProspect] = []
        grades = [grade] if grade else _HS_GRADES
        for g in grades:
            candidates.extend(self.classes.get(g, []))

        if position:
            candidates = [p for p in candidates if p.recruit.position == position]
        if region:
            candidates = [p for p in candidates if p.recruit.region == region]

        candidates.sort(key=lambda p: (-p.scouted_stars, -p.recruit.overall_estimate))
        return candidates[:n]

    def get_alpha_prospects(self, grade: Optional[str] = None) -> List[HSProspect]:
        """Get all alpha-rated prospects (4-5 star or 80+ true overall)."""
        return [
            p for p in self.get_top_prospects(n=9999, grade=grade)
            if p.is_alpha
        ]

    def get_sleepers(self, grade: Optional[str] = None) -> List[HSProspect]:
        """Get potential sleeper prospects (underrated talent)."""
        candidates: List[HSProspect] = []
        grades = [grade] if grade else _HS_GRADES
        for g in grades:
            candidates.extend(self.classes.get(g, []))
        return [p for p in candidates if p.is_sleeper]

    def get_rankings_board(self, grade: str, top_n: int = 50) -> List[dict]:
        """Get a rankings board for display — like a top-50 list.

        Returns list of dicts with visible scouting information appropriate
        for the grade level (more hidden for younger players).
        """
        prospects = self.get_top_prospects(n=top_n, grade=grade)
        noise = _SCOUTING_NOISE_BY_GRADE.get(grade, 3)
        n_visible = _ATTRS_VISIBLE_BY_GRADE.get(grade, 11)
        board: List[dict] = []

        for p in prospects:
            entry: dict = {
                "recruit_id": p.recruit.recruit_id,
                "rank": p.national_rank,
                "name": p.recruit.full_name,
                "position": p.recruit.position,
                "scouted_stars": p.scouted_stars,
                "grade": p.grade,
                "hometown": p.recruit.hometown,
                "high_school": p.recruit.high_school,
                "region": p.recruit.region,
                "height": p.recruit.height,
                "weight": p.recruit.weight,
                "position_rank": p.position_rank,
                "regional_rank": p.regional_rank,
                "is_alpha": p.is_alpha,
            }
            # Show limited attributes based on grade level
            all_attrs = {
                "speed": p.recruit.true_speed,
                "stamina": p.recruit.true_stamina,
                "agility": p.recruit.true_agility,
                "power": p.recruit.true_power,
                "awareness": p.recruit.true_awareness,
                "hands": p.recruit.true_hands,
                "kicking": p.recruit.true_kicking,
                "kick_power": p.recruit.true_kick_power,
                "kick_accuracy": p.recruit.true_kick_accuracy,
                "lateral_skill": p.recruit.true_lateral_skill,
                "tackling": p.recruit.true_tackling,
            }
            sorted_attrs = sorted(all_attrs.items(), key=lambda x: x[1], reverse=True)
            visible: Dict[str, int] = {}
            for attr_name, true_val in sorted_attrs[:n_visible]:
                # Add grade-appropriate noise
                noisy = true_val + random.randint(-noise, noise)
                visible[attr_name] = max(10, min(99, noisy))
            entry["visible_attributes"] = visible

            # Academic / mental attributes (always visible — these aren't scouted)
            entry["gpa"] = p.recruit.gpa
            entry["sat_score"] = p.recruit.sat_score
            entry["field_intelligence"] = p.recruit.field_intelligence
            entry["coachability"] = p.recruit.coachability
            entry["academic_risk"] = p.recruit.academic_risk

            if p.breakout:
                entry["flag"] = "BREAKOUT"
            board.append(entry)

        return board

    def to_dict(self) -> dict:
        return {
            grade: [p.to_dict() for p in prospects]
            for grade, prospects in self.classes.items()
        }

    def save_state(self) -> dict:
        """Lossless internal save; keep the public flattened to_dict unchanged."""
        from dataclasses import asdict
        return {"version": 1, "next_graduation_year": self.next_graduation_year,
                "source_league_year": self.source_league_year, "classes": {
            grade: [asdict(p) for p in prospects]
            for grade, prospects in self.classes.items()
        }}

    @classmethod
    def from_save_state(cls, data: dict) -> "HSRecruitingPipeline":
        if data.get("version") != 1:
            raise ValueError("Unsupported high school pipeline save version")
        classes = {}
        for grade, prospects in data["classes"].items():
            if grade not in _HS_GRADES:
                raise ValueError(f"Invalid saved high school grade: {grade}")
            classes[grade] = [
                HSProspect(**{**p, "recruit": Recruit(**p["recruit"])})
                for p in prospects
            ]
        return cls(classes=classes, next_graduation_year=data.get("next_graduation_year"),
                   source_league_year=data.get("source_league_year"))

    def pipeline_summary(self) -> dict:
        """Summary stats for each grade in the pipeline."""
        summary: dict = {}
        for grade in _HS_GRADES:
            prospects = self.classes.get(grade, [])
            if not prospects:
                summary[grade] = {"count": 0}
                continue
            avg_stars = sum(p.scouted_stars for p in prospects) / len(prospects)
            five_stars = sum(1 for p in prospects if p.scouted_stars == 5)
            four_stars = sum(1 for p in prospects if p.scouted_stars == 4)
            alphas = sum(1 for p in prospects if p.is_alpha)
            sleepers = sum(1 for p in prospects if p.is_sleeper)
            summary[grade] = {
                "count": len(prospects),
                "avg_scouted_stars": round(avg_stars, 2),
                "five_star": five_stars,
                "four_star": four_stars,
                "alpha_count": alphas,
                "sleeper_count": sleepers,
            }
        return summary


def class_record(pool, signed_by_team=None) -> list:
    """A compact, permanent record of one year's recruits: every recruit in
    the pool with her national rank, stars, position, home, rating and where
    she signed. Stored in the dynasty's recruiting history so past classes
    can be looked up by season. Ranked by stars, then overall."""
    signed_to = {}
    for team, recruits in (signed_by_team or {}).items():
        for r in recruits:
            signed_to[getattr(r, "recruit_id", id(r))] = team
    rows = []
    for r in pool or []:
        rid = getattr(r, "recruit_id", "")
        team = signed_to.get(rid) or (getattr(r, "committed_to", None) if getattr(r, "signed", False) else None)
        rows.append({"id": rid, "name": f"{getattr(r, 'first_name', '')} {getattr(r, 'last_name', '')}".strip(),
                     "pos": getattr(r, "position", ""), "stars": int(getattr(r, "stars", 0) or 0),
                     "ovr": int(getattr(r, "true_overall", 0) or 0),
                     "pot": int(getattr(r, "true_potential", 0) or 0),
                     "home": getattr(r, "hometown", ""), "hs": getattr(r, "high_school", ""),
                     "region": r.region, "country": recruit_country(r.region, r.hometown),
                     "to": team, "walkon": bool(getattr(r, "is_walkon", False))})
    rows.sort(key=lambda x: (-x["stars"], -x["ovr"], x["name"]))
    for i, row in enumerate(rows, 1):
        row["rank"] = i
    return rows
