"""
Viperball Transfer Portal

Handles player transfers between teams.  Players enter the portal after a
season when certain conditions are met (graduating seniors leave, unhappy
players transfer, etc.).  Other teams can browse the portal and make offers.

Works in both modes:
- **Dynasty mode**: Full cycle — portal opens after the season, teams make
  offers, players decide.  Integrates with the NIL system and recruiting.
- **One-off season mode**: Simplified — user picks from a pre-populated
  portal to bolster their roster before a single season starts.

Usage (dynasty):
    from engine.transfer_portal import (
        TransferPortal, populate_portal, PortalEntry,
    )

    portal = TransferPortal(year=2027)
    populate_portal(portal, all_rosters, standings, rng=rng)
    portal.make_offer("Gonzaga", portal.entries[0])
    results = portal.resolve_all(team_prestige, nil_offers, rng)

Usage (one-off season):
    portal = generate_quick_portal(team_names, size=40, rng=rng)
    picked = portal.entries[:5]  # user picks 5 players
"""

from __future__ import annotations

import random
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from engine.player_card import PlayerCard


# ──────────────────────────────────────────────
# TRANSFER REASONS
# ──────────────────────────────────────────────

TRANSFER_REASONS = [
    "seeking_playing_time",
    "scheme_fit",
    "coaching_change",
    "closer_to_home",
    "nil_opportunity",
    "fresh_start",
    "program_direction",
    "graduate_transfer",
]


# ──────────────────────────────────────────────
# PORTAL ENTRY
# ──────────────────────────────────────────────

@dataclass
class PortalEntry:
    """A single player in the transfer portal."""

    player_card: PlayerCard
    origin_team: str
    reason: str
    year_entered: int

    # Portal state
    offers: List[str] = field(default_factory=list)        # team names
    nil_offers: Dict[str, float] = field(default_factory=dict)  # team -> amount
    committed_to: Optional[str] = None
    withdrawn: bool = False

    # Preferences (affect decision)
    prefers_prestige: float = 0.4
    prefers_nil: float = 0.35
    prefers_geography: float = 0.25

    # Money (engine/nil_economy.py). A player who went into the portal for
    # money carries what he asked for and what his old program paid him.
    money_move: bool = False
    asking: float = 0.0
    previous_pay: float = 0.0

    # Motivations (engine/motivation.py). `reason` is the main reason she
    # left; `also` lists the other reasons that weighed on her.
    also: List[str] = field(default_factory=list)
    after_coaching_change: bool = False
    # Booster offers for a franchise player (engine/nil_economy.py):
    # team -> {"price", "gm", "booster"}.
    franchise_bids: Dict[str, dict] = field(default_factory=dict)

    @property
    def reason_text(self) -> str:
        from engine.motivation import REASON_TEXT
        text = REASON_TEXT.get(self.reason, self.reason.replace("_", " ").capitalize())
        if getattr(self, "after_coaching_change", False) and self.reason == "scheme_fit":
            text = "The new coaches' scheme did not fit her"
        return text

    @property
    def cares(self) -> str:
        from engine.motivation import describe, profile_of
        return describe(profile_of(self.player_card))

    @property
    def player_name(self) -> str:
        return self.player_card.full_name

    @property
    def position(self) -> str:
        return self.player_card.position

    @property
    def overall(self) -> int:
        return self.player_card.overall

    @property
    def stars(self) -> int:
        return self.player_card.potential

    def get_summary(self) -> dict:
        """Public-facing summary for the portal browser."""
        c = self.player_card
        d = {
            "name": self.player_name,
            "player_name": self.player_name,
            "player_id": c.player_id,
            "position": self.position,
            "overall": self.overall,
            "year": c.year,
            "origin_team": self.origin_team,
            "reason": self.reason,
            "potential": c.potential,
            "development": c.development,
            "offers_count": len(self.offers),
            "committed_to": self.committed_to,
            "money_move": self.money_move,
            "asking": self.asking,
            "previous_pay": self.previous_pay,
            "reason_text": self.reason_text,
            "also": list(getattr(self, "also", []) or []),
            "cares": self.cares,
            "hometown": ", ".join(x for x in (c.hometown_city, c.hometown_state) if x),
            # Full attributes for scouting
            "speed": c.speed,
            "stamina": c.stamina,
            "agility": c.agility,
            "power": c.power,
            "awareness": c.awareness,
            "hands": c.hands,
            "kicking": c.kicking,
            "kick_power": c.kick_power,
            "kick_accuracy": c.kick_accuracy,
            "lateral_skill": c.lateral_skill,
            "tackling": c.tackling,
        }
        # Academic/mental fields if available on the card
        d["gpa"] = getattr(c, "gpa", None)
        d["sat_score"] = getattr(c, "sat_score", None)
        d["field_intelligence"] = getattr(c, "field_intelligence", None)
        d["coachability"] = getattr(c, "coachability", None)
        d["academic_risk"] = getattr(c, "academic_risk", "clear")
        return d

    def to_dict(self) -> dict:
        return {
            "player": self.player_card.to_dict(),
            "origin_team": self.origin_team,
            "reason": self.reason,
            "year_entered": self.year_entered,
            "offers": list(self.offers),
            "committed_to": self.committed_to,
            "withdrawn": self.withdrawn,
            "money_move": self.money_move,
            "asking": self.asking,
            "previous_pay": self.previous_pay,
            "also": list(getattr(self, "also", []) or []),
            "after_coaching_change": bool(getattr(self, "after_coaching_change", False)),
        }


# ──────────────────────────────────────────────
# TRANSFER PORTAL
# ──────────────────────────────────────────────

# ── Prestige → transfer cap mapping ──
# Higher prestige programs can land more portal players.
# This is used in one-off season mode where there's no multi-team
# competition — the cap IS the balancing mechanism.
_PORTAL_CAP_TABLE: List[Tuple[int, int]] = [
    # (min_prestige, max_transfers)
    (90, 7),   # blue-blood: up to 7
    (75, 6),   # strong program
    (60, 5),   # solid program
    (45, 4),   # average
    (30, 3),   # below average
    (0,  2),   # bottom tier: still get 2
]


def portal_cap_for_prestige(prestige: int) -> int:
    """Return the max portal transfers a team can make given its prestige."""
    for min_pres, cap in _PORTAL_CAP_TABLE:
        if prestige >= min_pres:
            return cap
    return 2


@dataclass
class TransferPortal:
    """
    The transfer portal for a single offseason or one-off season.

    Contains all portal entries and manages offers / resolutions.

    In one-off season mode, ``transfer_cap`` limits how many players a team
    can grab via ``instant_commit()``.  Set to 0 for unlimited (dynasty mode
    handles limits through scholarship counts instead).
    """
    year: int
    entries: List[PortalEntry] = field(default_factory=list)
    resolved: bool = False

    # Per-team transfer cap (one-off season mode).  0 = unlimited.
    transfer_cap: int = 0

    # Tracking
    transfers_completed: List[dict] = field(default_factory=list)
    _team_commit_counts: Dict[str, int] = field(default_factory=dict)

    def add_entry(self, entry: PortalEntry) -> None:
        self.entries.append(entry)

    def get_available(self) -> List[PortalEntry]:
        """Get entries that haven't committed or been withdrawn."""
        return [e for e in self.entries if e.committed_to is None and not e.withdrawn]

    def get_by_position(self, position_keyword: str) -> List[PortalEntry]:
        """Filter portal by position keyword (e.g. 'Viper', 'Lineman')."""
        return [
            e for e in self.get_available()
            if position_keyword.lower() in e.position.lower()
        ]

    def get_by_overall(self, min_ovr: int = 0) -> List[PortalEntry]:
        """Filter portal by minimum overall rating."""
        return [e for e in self.get_available() if e.overall >= min_ovr]

    def make_offer(self, team_name: str, entry: PortalEntry, nil_amount: float = 0.0) -> bool:
        """
        Make an offer to a portal player.

        Returns True if offer was made.
        """
        if entry.committed_to is not None or entry.withdrawn:
            return False
        if team_name == entry.origin_team:
            return False  # can't re-recruit from same school via portal
        if team_name in entry.offers:
            return False  # already offered

        entry.offers.append(team_name)
        if nil_amount > 0:
            entry.nil_offers[team_name] = nil_amount
        return True

    def withdraw_offer(self, team_name: str, entry: PortalEntry) -> bool:
        if team_name not in entry.offers:
            return False
        entry.offers.remove(team_name)
        entry.nil_offers.pop(team_name, None)
        return True

    def transfers_remaining(self, team_name: str) -> int:
        """How many more portal transfers this team can make.  -1 = unlimited."""
        if self.transfer_cap <= 0:
            return -1
        used = self._team_commit_counts.get(team_name, 0)
        return max(0, self.transfer_cap - used)

    def instant_commit(self, team_name: str, entry: PortalEntry) -> bool:
        """
        For one-off season mode: immediately commit a player (no decision sim).

        Respects ``transfer_cap`` — returns False if the team has hit its limit.
        """
        if entry.committed_to is not None or entry.withdrawn:
            return False

        # Enforce cap (0 = unlimited)
        if self.transfer_cap > 0:
            used = self._team_commit_counts.get(team_name, 0)
            if used >= self.transfer_cap:
                return False

        entry.committed_to = team_name
        entry.offers = [team_name]
        self._team_commit_counts[team_name] = self._team_commit_counts.get(team_name, 0) + 1
        self.transfers_completed.append({
            "player": entry.player_name,
            "from": entry.origin_team,
            "to": team_name,
            "overall": entry.overall,
            "position": entry.position,
        })
        return True

    def resolve_all(
        self,
        team_prestige: Dict[str, int],
        team_regions: Dict[str, str],
        rng: Optional[random.Random] = None,
        world=None,
        ready=None,
    ) -> Dict[str, List[PortalEntry]]:
        """
        Resolve all portal entries (dynasty mode). With `ready`, only the
        players ready(entry) says are deciding now choose; the rest wait.

        Each player with offers picks the best team based on prestige,
        NIL, and geography. With a `world` (engine/motivation.py) she uses
        her whole motivation profile: the money, whether she would start
        there, scheme fit, distance from home and the size of the program.

        A player with no offer stays available, so this can be called again
        after another round of offers.

        Returns dict of team_name -> list of PortalEntry that committed.
        """
        if rng is None:
            rng = random.Random()

        result: Dict[str, List[PortalEntry]] = {}

        # Sort by overall (best players decide first)
        sorted_entries = sorted(self.get_available(), key=lambda e: -e.overall)
        if ready is not None:
            sorted_entries = [e for e in sorted_entries if ready(e)]

        for entry in sorted_entries:
            if not entry.offers:
                continue

            best_score = -1.0
            best_team = None

            # Find max NIL for normalisation
            max_nil = max(entry.nil_offers.values()) if entry.nil_offers else 1.0

            for team_name in entry.offers:
                prestige = team_prestige.get(team_name, 50)
                prestige_score = prestige

                # Geography
                team_region = team_regions.get(team_name, "midwest")
                # Use player's hometown state/country for geo matching
                pc = entry.player_card
                if pc.hometown_state and team_region in _REGION_FROM_STATE.get(pc.hometown_state, []):
                    geo_score = 90.0
                else:
                    geo_score = 40.0

                # NIL
                nil_amt = entry.nil_offers.get(team_name, 0.0)
                nil_score = (nil_amt / max(1.0, max_nil)) * 100.0
                if entry.asking > 0:
                    # A player who left for money measures offers against
                    # what he asked for, not against each other.
                    nil_score = min(100.0, 100.0 * nil_amt / entry.asking)

                noise = rng.uniform(-6, 6)
                score = (
                    entry.prefers_prestige * prestige_score
                    + entry.prefers_geography * geo_score
                    + entry.prefers_nil * nil_score
                    + noise
                )
                if world is not None:
                    from engine.motivation import portal_score
                    score = max(0.0, portal_score(entry, team_name, world, nil_amt,
                                                  max_nil, noise=noise))
                if score > best_score:
                    best_score = score
                    best_team = team_name

            if best_team:
                entry.committed_to = best_team
                if world is not None:
                    # The depth charts move with her.
                    world.remove(entry.origin_team, entry.position, entry.overall)
                    world.add(best_team, entry.position, entry.overall,
                              young=entry.player_card.year in ("Freshman", "Sophomore"))
                result.setdefault(best_team, []).append(entry)
                self.transfers_completed.append({
                    "player": entry.player_name,
                    "from": entry.origin_team,
                    "to": best_team,
                    "overall": entry.overall,
                    "position": entry.position,
                })

        self.resolved = True
        return result

    def get_class_summary(self) -> List[dict]:
        """Summary of all transfers that happened."""
        return list(self.transfers_completed)

    def to_dict(self) -> dict:
        return {
            "year": self.year,
            "entries": [e.to_dict() for e in self.entries],
            "transfers_completed": self.transfers_completed,
            "resolved": self.resolved,
        }


# State -> region mapping (simplified)
_REGION_FROM_STATE: Dict[str, List[str]] = {
    "MA": ["northeast"], "CT": ["northeast"], "ME": ["northeast"],
    "VT": ["northeast"], "NH": ["northeast"], "RI": ["northeast"],
    "NY": ["northeast", "mid_atlantic"], "NJ": ["mid_atlantic"],
    "PA": ["mid_atlantic"], "MD": ["mid_atlantic"], "DE": ["mid_atlantic"],
    "VA": ["mid_atlantic", "south"], "DC": ["mid_atlantic"],
    "NC": ["south"], "SC": ["south"], "GA": ["south"], "FL": ["south"],
    "TN": ["south"], "AL": ["south"], "MS": ["south"], "LA": ["south"],
    "AR": ["south"],
    "OH": ["midwest"], "MI": ["midwest"], "IN": ["midwest"],
    "IL": ["midwest"], "WI": ["midwest"], "MN": ["midwest"],
    "IA": ["midwest"], "MO": ["midwest"], "KS": ["midwest"],
    "NE": ["midwest"], "ND": ["midwest"], "SD": ["midwest"],
    "CA": ["west_coast"], "WA": ["west_coast"], "OR": ["west_coast"],
    "NV": ["west_coast"], "HI": ["west_coast"], "AK": ["west_coast"],
    "TX": ["texas_southwest"], "AZ": ["texas_southwest"],
    "NM": ["texas_southwest"], "OK": ["texas_southwest"],
    "CO": ["west_coast", "midwest"],
    "UT": ["west_coast"], "ID": ["west_coast"], "MT": ["midwest"],
    "WY": ["midwest"],
}


# ──────────────────────────────────────────────
# PORTAL POPULATION (DYNASTY MODE)
# ──────────────────────────────────────────────

def _should_enter_portal(
    card: PlayerCard,
    team_record_wins: int,
    team_record_losses: int,
    rng: random.Random,
    retention_bonus: float = 0.0,
    is_non_starter: bool = False,
    team_prestige: int = 50,
    tag: Optional[list] = None,
) -> Optional[str]:
    """
    Determine if a player enters the transfer portal.

    `tag`, when given, receives "standard" if the reason came from the
    ordinary yearly roll at the end (the part engine/motivation.py replaces
    in a dynasty) rather than from one of the special cases above it.

    Hidden gem / bust transfer logic:
    - Hidden gems (low original_stars, high current overall) at low-prestige
      programs get a massive portal entry boost (~80% chance). They transfer
      UP to bigger programs. Low loyalty score makes this near-certain.
    - Busts (high original_stars, declining/stagnant overall) at high-prestige
      programs also get boosted portal entry. They transfer DOWN — pushed out
      or seeking a fresh start where they can actually contribute.
    - Players can only transfer ONCE (transfer_count >= 1 → blocked).

    Returns the reason string, or None if they stay.
    """
    # ── Hard block: no player transfers more than once ──
    if getattr(card, 'transfer_count', 0) >= 1:
        return None

    # Graduates always leave
    if card.year == "Graduate":
        if rng.random() < 0.60:
            return "graduate_transfer"
        return None

    # Seniors: small chance to enter as graduate_transfer
    if card.year == "Senior":
        if is_non_starter and rng.random() < 0.12:
            return "graduate_transfer"
        if rng.random() < 0.05:
            return "fresh_start"
        return None

    # ── Hidden gem detection: low-star recruit who developed well ──
    original_stars = getattr(card, 'original_stars', 0) or card.potential
    loyalty = getattr(card, 'loyalty', 0.5)
    is_hidden_gem = (original_stars <= 2 and card.overall >= 72) or \
                    (original_stars <= 3 and card.overall >= 78)

    # Hidden gems at low-prestige programs almost always transfer up.
    # ~80% of hidden gems at bad programs leave (8 out of 10).
    if is_hidden_gem and team_prestige < 55:
        gem_chance = 0.80 * (1.0 - loyalty)  # low loyalty → near certain
        if rng.random() < gem_chance:
            return "seeking_playing_time" if is_non_starter else "program_direction"

    # ── Bust detection: high-star recruit who isn't developing ──
    is_bust = (original_stars >= 4 and card.overall < 65) or \
              (original_stars >= 5 and card.overall < 70)
    # Also check development trait directly
    if getattr(card, 'development', '') == 'bust':
        is_bust = True

    # Busts at high-prestige programs get pushed out or leave voluntarily.
    # They know they're not cutting it and seek a fresh start at a smaller school.
    if is_bust and team_prestige >= 60:
        bust_chance = 0.65 * (1.0 - loyalty)
        if rng.random() < bust_chance:
            return "fresh_start" if rng.random() < 0.6 else "program_direction"

    # ── Standard portal logic ──
    loss_rate = team_record_losses / max(1, team_record_wins + team_record_losses)

    base_chance = 0.08
    if loss_rate > 0.6:
        base_chance += 0.10
    elif loss_rate > 0.4:
        base_chance += 0.04

    if is_non_starter and card.year in ("Sophomore", "Junior"):
        base_chance += 0.12

    if card.potential <= 2:
        base_chance *= 0.5

    if card.potential >= 4 and card.overall < 70:
        base_chance += 0.06

    # Loyalty reduces transfer chance
    base_chance *= max(0.2, 1.0 - loyalty * 0.5)

    if retention_bonus > 0:
        base_chance *= max(0.3, 1.0 - retention_bonus)

    if rng.random() < base_chance:
        if is_non_starter and card.year in ("Sophomore", "Junior"):
            reasons = [
                ("seeking_playing_time", 0.50),
                ("program_direction", 0.20),
                ("fresh_start", 0.10),
                ("closer_to_home", 0.10),
                ("program_direction", 0.10),
            ]
        else:
            reasons = [
                ("seeking_playing_time", 0.30),
                ("program_direction", 0.25),
                ("fresh_start", 0.20),
                ("closer_to_home", 0.15),
                ("coaching_change", 0.10),
            ]
        r_names, r_weights = zip(*reasons)
        if tag is not None:
            tag.append("standard")
        return rng.choices(r_names, weights=r_weights, k=1)[0]

    return None


def populate_portal(
    portal: TransferPortal,
    team_rosters: Dict[str, List[PlayerCard]],
    team_records: Dict[str, Tuple[int, int]],
    rng: Optional[random.Random] = None,
    coaching_retention: Optional[Dict[str, float]] = None,
    team_prestige: Optional[Dict[str, int]] = None,
    money_seekers: Optional[Dict[int, dict]] = None,
    player_retention: Optional[Dict[int, float]] = None,
    decisions: Optional[Dict[int, dict]] = None,
) -> List[PortalEntry]:
    """
    Populate the transfer portal from existing team rosters.

    Hidden gems at low-prestige programs and busts at high-prestige programs
    are much more likely to enter the portal.  Players can only transfer once.

    Args:
        portal:            TransferPortal to populate.
        team_rosters:      team_name -> list of PlayerCard.
        team_records:      team_name -> (wins, losses).
        rng:               Seeded Random.
        coaching_retention: team_name -> coaching retention bonus (0-1).
        team_prestige:     team_name -> prestige rating (0-100).
        money_seekers:     id(card) -> {"asking", "pay"}: players the NIL
                           whisperer sends into the portal for money because
                           their GM did not meet their demand.
        player_retention:  id(card) -> extra retention bonus (0-1) for a
                           player whose GM met his demand.
        decisions:         id(card) -> {"reason", "also"} from
                           engine.motivation.leave_decisions. When given,
                           the ordinary yearly roll no longer sends anyone
                           to the portal: a player leaves for money, for one
                           of the special cases (graduate transfer, a hidden
                           gem moving up, a bust starting over) or for the
                           reason her motivations give. The roll's draws are
                           still taken so the rng moves as it did.

    Returns:
        List of new PortalEntry objects added to the portal.
    """
    if rng is None:
        rng = random.Random()

    new_entries: List[PortalEntry] = []

    if coaching_retention is None:
        coaching_retention = {}
    if team_prestige is None:
        team_prestige = {}
    money_seekers = money_seekers or {}
    player_retention = player_retention or {}

    for team_name, roster in team_rosters.items():
        wins, losses = team_records.get(team_name, (5, 5))
        ret_bonus = coaching_retention.get(team_name, 0.0)
        prestige = team_prestige.get(team_name, 50)

        # Compute average overall at each position to identify non-starters
        pos_overalls: Dict[str, List[int]] = {}
        for c in roster:
            pos_overalls.setdefault(c.position, []).append(c.overall)
        pos_avg: Dict[str, float] = {
            pos: sum(ovrs) / len(ovrs) for pos, ovrs in pos_overalls.items()
        }

        for card in roster:
            is_non_starter = card.overall < pos_avg.get(card.position, 0)
            tag: list = []
            reason = _should_enter_portal(
                card, wins, losses, rng,
                retention_bonus=min(0.95, ret_bonus + player_retention.get(id(card), 0.0)),
                is_non_starter=is_non_starter,
                team_prestige=prestige,
                tag=tag,
            )
            decided = None
            standard_draws = False
            if decisions is not None:
                decided = decisions.get(id(card))
                if reason is not None and tag:
                    # The ordinary roll no longer decides; drop its answer.
                    standard_draws = True
                    reason = None
            money = money_seekers.get(id(card))
            if money is not None and getattr(card, 'transfer_count', 0) < 1:
                # Gone for money. Preferences come from a stream of the
                # player's own so the main rng moves only as it would have.
                if reason is not None or standard_draws:
                    rng.uniform(0, 1), rng.uniform(0, 1), rng.uniform(0, 1)
                    standard_draws = False
                if decided is not None:
                    also = [decided["reason"]] + list(decided.get("also") or [])
                else:
                    also = []
                mr = random.Random(f"nil-portal:{portal.year}:{team_name}:{card.player_id}:{card.full_name}")
                pres = mr.uniform(0.15, 0.30)
                geo = mr.uniform(0.05, 0.15)
                entry = PortalEntry(
                    player_card=card, origin_team=team_name, reason="nil_opportunity",
                    year_entered=portal.year, prefers_prestige=pres,
                    prefers_nil=max(0.55, 1.0 - pres - geo), prefers_geography=geo,
                    money_move=True, asking=float(money.get("asking", 0.0)),
                    previous_pay=float(money.get("pay", 0.0)),
                    also=also,
                )
                card.transfer_count = getattr(card, 'transfer_count', 0) + 1
                portal.add_entry(entry)
                new_entries.append(entry)
                continue
            if reason is not None:
                # Transfer preferences: hidden gems want prestige (transfer up),
                # busts want playing time (transfer down)
                original_stars = getattr(card, 'original_stars', 0) or card.potential
                is_hidden_gem = (original_stars <= 2 and card.overall >= 72) or \
                                (original_stars <= 3 and card.overall >= 78)
                is_bust = getattr(card, 'development', '') == 'bust' or \
                          (original_stars >= 4 and card.overall < 65)

                if is_hidden_gem:
                    # Hidden gems strongly prefer prestige — they want to move UP
                    pres = rng.uniform(0.55, 0.80)
                    geo = rng.uniform(0.05, 0.15)
                elif is_bust:
                    # Busts want playing time at a smaller school
                    pres = rng.uniform(0.10, 0.25)
                    geo = rng.uniform(0.20, 0.40)
                else:
                    pres = rng.uniform(0.30, 0.55)
                    geo = rng.uniform(0.15, 0.30)

                nil_pref = max(0.0, 1.0 - pres - geo) * rng.uniform(0.1, 0.3)

                entry = PortalEntry(
                    player_card=card,
                    origin_team=team_name,
                    reason=reason,
                    year_entered=portal.year,
                    prefers_prestige=pres,
                    prefers_nil=nil_pref,
                    prefers_geography=geo,
                )
                # Mark the card as having transferred
                card.transfer_count = getattr(card, 'transfer_count', 0) + 1
                portal.add_entry(entry)
                new_entries.append(entry)
            elif decided is not None and getattr(card, 'transfer_count', 0) < 1:
                # She leaves for a reason of her own (engine/motivation.py).
                mr = random.Random(f"why-portal:{portal.year}:{team_name}:{card.player_id}:{card.full_name}")
                pres = mr.uniform(0.25, 0.45)
                geo = mr.uniform(0.15, 0.35)
                entry = PortalEntry(
                    player_card=card, origin_team=team_name, reason=decided["reason"],
                    year_entered=portal.year, prefers_prestige=pres,
                    prefers_nil=max(0.0, 1.0 - pres - geo) * mr.uniform(0.1, 0.3),
                    prefers_geography=geo, also=list(decided.get("also") or []),
                    after_coaching_change=bool(decided.get("new_coach")),
                )
                card.transfer_count = getattr(card, 'transfer_count', 0) + 1
                portal.add_entry(entry)
                new_entries.append(entry)
            if standard_draws:
                # Take the three preference draws the ordinary roll's entry
                # would have taken, so the rng moves as it did.
                rng.uniform(0, 1), rng.uniform(0, 1), rng.uniform(0, 1)

    return new_entries


# ──────────────────────────────────────────────
# QUICK PORTAL (ONE-OFF SEASON MODE)
# ──────────────────────────────────────────────

def estimate_prestige_from_roster(roster: list) -> int:
    """
    Estimate a team's prestige from its current roster.

    Works without dynasty history — useful for one-off season mode.
    Uses average overall + average potential across the roster to produce
    a 0-100 prestige score.

    Args:
        roster: List of objects with `overall` (int) and `potential` (int)
                attributes — PlayerCard, Player dicts, etc.  Also accepts
                dicts with "stats" and "potential" keys (raw team JSON format).

    Returns:
        Prestige rating 0-100.
    """
    if not roster:
        return 50

    overalls = []
    potentials = []
    for p in roster:
        if isinstance(p, dict):
            # Raw team JSON player dict
            stats = p.get("stats", {})
            avg_stat = sum(stats.values()) / max(1, len(stats)) if stats else 35
            overalls.append(avg_stat)
            potentials.append(p.get("potential", 3))
        else:
            # PlayerCard or Player object
            overalls.append(getattr(p, "overall", 35))
            potentials.append(getattr(p, "potential", 3))

    avg_ovr = sum(overalls) / len(overalls)
    avg_pot = sum(potentials) / len(potentials)

    # Same map as engine.game_engine._derive_prestige_from_roster on the
    # current rating scale: team average overall runs about 18 (weakest),
    # 35 (median) and 59 (strongest), so 35 -> 50 and each point is 1.9.
    # The old map (0.9 x overall) predates the November 2026 rescale and
    # put every program between 22 and 47.
    # Potential gives a small bonus (3.0 avg → 0, 5.0 avg → +10)
    ovr_score = 50 + (avg_ovr - 35) * 1.9
    pot_bonus = max(0, (avg_pot - 3.0)) * 5.0

    return max(10, min(99, int(ovr_score + pot_bonus)))


# ── Portal origin data (schools NOT in the game, with regional hometowns) ──

# These are all real schools that are NOT in the 102-team CVL.
# Spread across D1 football programs, FCS, D2, NAIA, and international clubs.
_DOMESTIC_ORIGINS = [
    {
        "schools": [
            "Ohio State", "Alabama", "Michigan", "LSU", "Georgia",
            "Oklahoma", "USC", "Texas", "Oregon", "Florida State",
            "Notre Dame", "Penn State", "Clemson", "Auburn", "Wisconsin",
        ],
        "hometowns": [
            {"city": "Columbus", "state": "OH", "country": "USA"},
            {"city": "Tuscaloosa", "state": "AL", "country": "USA"},
            {"city": "Ann Arbor", "state": "MI", "country": "USA"},
            {"city": "Baton Rouge", "state": "LA", "country": "USA"},
            {"city": "Athens", "state": "GA", "country": "USA"},
            {"city": "Norman", "state": "OK", "country": "USA"},
            {"city": "Eugene", "state": "OR", "country": "USA"},
        ],
        "first_names": [
            "Aaliyah", "Avery", "Bailey", "Blake", "Brianna", "Callie",
            "Cameron", "Casey", "Chelsea", "Cora", "Dakota", "Delaney",
            "Destiny", "Drew", "Elena", "Ella", "Emily", "Emma", "Eva",
            "Faith", "Grace", "Hailey", "Hannah", "Harper", "Hayden",
            "Isabella", "Jade", "Jamie", "Jasmine", "Jordan", "Julia",
            "Kayla", "Kendall", "Kennedy", "Leah", "Lily", "Logan",
            "Mackenzie", "Madison", "Mia", "Morgan", "Natalie", "Olivia",
            "Paige", "Peyton", "Quinn", "Reagan", "Reese", "Riley",
            "Sage", "Samantha", "Savannah", "Sierra", "Skylar", "Sloane",
            "Sydney", "Tatum", "Taylor", "Tessa", "Trinity", "Victoria",
        ],
        "last_names": [
            "Adams", "Allen", "Anderson", "Baker", "Barnes", "Bell",
            "Bennett", "Brooks", "Brown", "Bryant", "Butler", "Campbell",
            "Carter", "Clark", "Cole", "Collins", "Cook", "Cooper",
            "Cruz", "Davis", "Dixon", "Edwards", "Evans", "Fisher",
            "Flores", "Ford", "Foster", "Garcia", "Gibson", "Gonzalez",
            "Green", "Griffin", "Hall", "Hamilton", "Harris", "Hayes",
            "Henderson", "Hernandez", "Hill", "Howard", "Hughes",
            "Jackson", "James", "Jenkins", "Johnson", "Jones", "Jordan",
            "Kelly", "Kennedy", "King", "Lee", "Lewis", "Long", "Lopez",
            "Martin", "Martinez", "Miller", "Mitchell", "Moore", "Morgan",
            "Murphy", "Nelson", "Nguyen", "Owens", "Parker", "Patterson",
            "Perez", "Perry", "Phillips", "Powell", "Price", "Reed",
            "Richardson", "Rivera", "Roberts", "Robinson", "Rodriguez",
            "Rogers", "Russell", "Sanders", "Scott", "Smith", "Spencer",
            "Stewart", "Sullivan", "Taylor", "Thomas", "Thompson",
            "Torres", "Turner", "Walker", "Wallace", "Washington",
            "Watson", "White", "Williams", "Wilson", "Wright", "Young",
        ],
        "nationality": "American",
    },
    {
        # Smaller programs / FCS / D2 schools
        "schools": [
            "Montana", "North Dakota State", "James Madison", "Sam Houston State",
            "Villanova (FCS)", "Delaware", "Maine", "New Hampshire",
            "Towson", "William & Mary", "Richmond", "Youngstown State",
            "Central Michigan", "Eastern Michigan", "Bowling Green",
            "Akron", "Ball State", "Kent State", "Toledo",
            "Texas State", "Louisiana-Monroe", "Arkansas State",
            "Appalachian State", "Coastal Carolina", "Marshall",
        ],
        "hometowns": [
            {"city": "Missoula", "state": "MT", "country": "USA"},
            {"city": "Fargo", "state": "ND", "country": "USA"},
            {"city": "Harrisonburg", "state": "VA", "country": "USA"},
            {"city": "Huntsville", "state": "TX", "country": "USA"},
            {"city": "Newark", "state": "DE", "country": "USA"},
            {"city": "Orono", "state": "ME", "country": "USA"},
            {"city": "Morgantown", "state": "WV", "country": "USA"},
            {"city": "San Marcos", "state": "TX", "country": "USA"},
            {"city": "Boone", "state": "NC", "country": "USA"},
            {"city": "Conway", "state": "SC", "country": "USA"},
            {"city": "Bowling Green", "state": "OH", "country": "USA"},
            {"city": "Ypsilanti", "state": "MI", "country": "USA"},
        ],
        "first_names": [
            "Abby", "Alex", "Angel", "Aria", "Ariana", "Autumn",
            "Bella", "Brielle", "Brooklyn", "Carmen", "Charlie",
            "Claire", "Dani", "Diana", "Eliana", "Emery", "Evelyn",
            "Finley", "Gabriella", "Gianna", "Haven", "Ivy", "Jenna",
            "Kaia", "Kira", "Layla", "Lila", "Luna", "Maeve", "Malia",
            "Maya", "Nadia", "Nicole", "Nora", "Piper", "Raven",
            "Remi", "Rowan", "Sara", "Sienna", "Sofia", "Valentina",
            "Vivian", "Willow", "Zara", "Zoe",
        ],
        "last_names": [
            "Abbott", "Barker", "Blair", "Booth", "Burns", "Carpenter",
            "Carroll", "Chambers", "Chapman", "Curtis", "Dawson",
            "Drake", "Dunn", "Elliott", "Farmer", "Fields", "Garrett",
            "Gibbs", "Graves", "Harmon", "Hicks", "Holland", "Horton",
            "Hubbard", "Ingram", "Jennings", "Kemp", "Knox", "Lambert",
            "Lawson", "Mack", "Maloney", "Marsh", "Maxwell", "Meadows",
            "Mercer", "Miles", "Monroe", "Nash", "Norris", "Pace",
            "Pratt", "Ramsey", "Reeves", "Rowe", "Shepherd", "Snow",
            "Sparks", "Stokes", "Sutton", "Tate", "Valentine", "Vance",
            "Vaughn", "Wade", "Walters", "Warner", "Watts", "Whitaker",
        ],
        "nationality": "American",
    },
]

_INTL_ORIGINS = [
    {
        # Australian
        "schools": [
            "Sydney Uni Viperball Club", "Melbourne Chargers",
            "Brisbane Thunderbolts", "Perth Razorbacks",
            "Adelaide Vipers", "Canberra Capitals",
        ],
        "hometowns": [
            {"city": "Sydney", "state": "NSW", "country": "Australia"},
            {"city": "Melbourne", "state": "VIC", "country": "Australia"},
            {"city": "Brisbane", "state": "QLD", "country": "Australia"},
            {"city": "Perth", "state": "WA", "country": "Australia"},
            {"city": "Adelaide", "state": "SA", "country": "Australia"},
            {"city": "Gold Coast", "state": "QLD", "country": "Australia"},
        ],
        "first_names": [
            "Amelia", "Charlotte", "Chloe", "Grace", "Harper", "Isla",
            "Ivy", "Lily", "Mia", "Olivia", "Ruby", "Sophie", "Willow",
            "Billie", "Frankie", "Georgie", "Hayley", "Talia", "Zara",
        ],
        "last_names": [
            "Anderson", "Brown", "Campbell", "Clarke", "Collins",
            "Davidson", "Evans", "Ferguson", "Gibson", "Harris",
            "Henderson", "Hughes", "Johnston", "Kelly", "Kennedy",
            "McDonald", "Mitchell", "Morrison", "Murray", "O'Brien",
            "O'Connor", "Reid", "Robinson", "Stewart", "Taylor",
            "Thompson", "Turner", "Wallace", "Watson", "Wilson",
        ],
        "nationality": "Australian",
    },
    {
        # UK / European
        "schools": [
            "London Blitz", "Manchester Titans", "Edinburgh Wolves",
            "Birmingham Bulls", "Dublin Rebels", "Paris Vipers FC",
            "Berlin Adler", "Amsterdam Crusaders",
        ],
        "hometowns": [
            {"city": "London", "state": "", "country": "England"},
            {"city": "Manchester", "state": "", "country": "England"},
            {"city": "Birmingham", "state": "", "country": "England"},
            {"city": "Edinburgh", "state": "", "country": "Scotland"},
            {"city": "Dublin", "state": "", "country": "Ireland"},
            {"city": "Paris", "state": "", "country": "France"},
            {"city": "Berlin", "state": "", "country": "Germany"},
            {"city": "Amsterdam", "state": "", "country": "Netherlands"},
        ],
        "first_names": [
            "Amelia", "Charlotte", "Eleanor", "Freya", "Georgia",
            "Holly", "Imogen", "Jessica", "Katie", "Lucy", "Maisie",
            "Poppy", "Rosie", "Saoirse", "Niamh", "Ciara", "Aoife",
            "Eloise", "Léa", "Lena", "Maja", "Nele",
        ],
        "last_names": [
            "Armstrong", "Bailey", "Barrett", "Brennan", "Byrne",
            "Connolly", "Davies", "Doyle", "Fitzgerald", "Fletcher",
            "Gallagher", "Graham", "Hall", "Hart", "Hayes", "Kelly",
            "Lynch", "Murphy", "Nolan", "O'Brien", "O'Neill", "Quinn",
            "Ryan", "Shaw", "Sullivan", "Walsh", "Weber", "Müller",
            "Dubois", "Van der Berg",
        ],
        "nationality": "British",
    },
    {
        # Canadian
        "schools": [
            "Toronto Varsity Blues", "UBC Thunderbirds",
            "Laval Rouge et Or", "McGill Redbirds",
            "Calgary Dinos", "Western Mustangs",
            "Queen's Gaels", "McMaster Marauders",
        ],
        "hometowns": [
            {"city": "Toronto", "state": "ON", "country": "Canada"},
            {"city": "Vancouver", "state": "BC", "country": "Canada"},
            {"city": "Montreal", "state": "QC", "country": "Canada"},
            {"city": "Calgary", "state": "AB", "country": "Canada"},
            {"city": "Ottawa", "state": "ON", "country": "Canada"},
            {"city": "Edmonton", "state": "AB", "country": "Canada"},
            {"city": "Winnipeg", "state": "MB", "country": "Canada"},
        ],
        "first_names": [
            "Avery", "Brooklyn", "Charlotte", "Emma", "Harper", "Isla",
            "Jade", "Mackenzie", "Maeve", "Olivia", "Paige", "Quinn",
            "Riley", "Sofia", "Taylor", "Victoria", "Zoé", "Camille",
            "Émilie", "Laurence",
        ],
        "last_names": [
            "Anderson", "Blackwell", "Campbell", "Caron", "Chen",
            "Gagnon", "Gill", "Kim", "Lam", "Martin", "McDonald",
            "Nguyen", "Patel", "Roy", "Singh", "Smith", "Thompson",
            "Tremblay", "Wilson", "Wong",
        ],
        "nationality": "Canadian",
    },
    {
        # New Zealand / Pacific Islands
        "schools": [
            "Auckland Uni Viperball", "Canterbury Lancers",
            "Wellington Hurricanes VB", "Otago Highlanders VB",
            "Fiji Viperball Academy", "Samoa Manu VB",
        ],
        "hometowns": [
            {"city": "Auckland", "state": "", "country": "New Zealand"},
            {"city": "Wellington", "state": "", "country": "New Zealand"},
            {"city": "Christchurch", "state": "", "country": "New Zealand"},
            {"city": "Suva", "state": "", "country": "Fiji"},
            {"city": "Apia", "state": "", "country": "Samoa"},
        ],
        "first_names": [
            "Aroha", "Atawhai", "Grace", "Jade", "Manaia", "Mia",
            "Ngaire", "Olivia", "Ruby", "Tia", "Waimarie",
            "Leilani", "Moana", "Sina", "Teuila",
        ],
        "last_names": [
            "Barrett", "Brown", "Clarke", "Edwards", "Harris",
            "Jackson", "King", "Mitchell", "Morgan", "Nikora",
            "Perenara", "Savea", "Smith", "Tui", "Williams",
            "Tuilagi", "Matavesi", "Tuipulotu",
        ],
        "nationality": "New Zealander",
    },
    {
        # Latin American / Caribbean
        "schools": [
            "UNAM Pumas VB", "Tec de Monterrey", "São Paulo Vipers",
            "Buenos Aires Jaguars", "Jamaica Viperball Academy",
            "Trinidad & Tobago National VB",
        ],
        "hometowns": [
            {"city": "Mexico City", "state": "", "country": "Mexico"},
            {"city": "Guadalajara", "state": "", "country": "Mexico"},
            {"city": "Monterrey", "state": "", "country": "Mexico"},
            {"city": "São Paulo", "state": "", "country": "Brazil"},
            {"city": "Buenos Aires", "state": "", "country": "Argentina"},
            {"city": "Kingston", "state": "", "country": "Jamaica"},
            {"city": "Port of Spain", "state": "", "country": "Trinidad"},
        ],
        "first_names": [
            "Ana", "Camila", "Carolina", "Daniela", "Elena", "Gabriela",
            "Isabella", "Lucía", "María", "Sofía", "Valentina",
            "Yamileth", "Bianca", "Fernanda",
        ],
        "last_names": [
            "Alvarez", "Castillo", "Cruz", "Diaz", "Fernandez", "García",
            "Gonzalez", "Hernandez", "Lopez", "Martinez", "Morales",
            "Pérez", "Ramirez", "Rivera", "Rodriguez", "Santos",
            "Silva", "Torres", "Vargas", "Williams",
        ],
        "nationality": "Mexican",
    },
    {
        # African
        "schools": [
            "Lagos Viperball Academy", "Nairobi Cheetahs VB",
            "Accra Thunderbolts", "Cape Town Stormers VB",
            "Johannesburg Lions VB", "Dakar Athletics VB",
        ],
        "hometowns": [
            {"city": "Lagos", "state": "", "country": "Nigeria"},
            {"city": "Nairobi", "state": "", "country": "Kenya"},
            {"city": "Accra", "state": "", "country": "Ghana"},
            {"city": "Cape Town", "state": "", "country": "South Africa"},
            {"city": "Johannesburg", "state": "", "country": "South Africa"},
            {"city": "Dakar", "state": "", "country": "Senegal"},
        ],
        "first_names": [
            "Adaeze", "Amara", "Chidinma", "Ebele", "Fatima", "Ife",
            "Kemi", "Nia", "Nkechi", "Oluchi", "Wanjiru", "Amina",
            "Thandiwe", "Naledi", "Aisha",
        ],
        "last_names": [
            "Abara", "Adeyemi", "Afolabi", "Boateng", "Diallo",
            "Ibrahim", "Kamara", "Mensah", "Ndlovu", "Okafor",
            "Okonkwo", "Owusu", "Sow", "Traore", "Wanjiku",
        ],
        "nationality": "Nigerian",
    },
]


def _pick_portal_origin(is_international: bool, rng: random.Random) -> dict:
    """Pick a pool of origin data for a portal player."""
    if is_international:
        return rng.choice(_INTL_ORIGINS)
    return rng.choice(_DOMESTIC_ORIGINS)


def generate_quick_portal(
    team_names: List[str],
    year: int = 2027,
    size: int = 40,
    prestige: int = 0,
    rng: Optional[random.Random] = None,
) -> TransferPortal:
    """
    Generate a pre-populated transfer portal for one-off season mode.

    Creates synthetic portal players (not drawn from actual rosters)
    so users can pick up reinforcements before a standalone season.

    The portal enforces a prestige-based transfer cap — higher prestige
    programs can pick more players.  If prestige is 0 (unknown), defaults
    to a cap of 4.

    Args:
        team_names: Available team names (used as origin teams).
        year:       Portal year.
        size:       Number of portal entries.
        prestige:   Team prestige 0-100 (determines transfer cap).
        rng:        Seeded Random.

    Returns:
        A TransferPortal with entries ready for instant_commit().
    """
    if rng is None:
        rng = random.Random(year + 99)

    cap = portal_cap_for_prestige(prestige) if prestige > 0 else 4
    portal = TransferPortal(year=year, transfer_cap=cap)

    # Position pool mirroring recruit generation
    from .thirteen import POSITIONS as _XIII_POSITIONS
    positions_pool = [
        "Zeroback", "Halfback", "Wingback", "Slotback",
        "Viper", "Keeper", "Offensive Line", "Defensive Line",
        *_XIII_POSITIONS,
    ]

    for i in range(size):
        pos = rng.choice(positions_pool)

        # ~25% international, ~75% domestic
        is_intl = rng.random() < 0.25
        origin_data = _pick_portal_origin(is_intl, rng)

        first = rng.choice(origin_data["first_names"])
        last = rng.choice(origin_data["last_names"])

        # Portal players are Sophomores to Graduates (not Freshmen)
        year_class = rng.choices(
            ["Sophomore", "Junior", "Senior", "Graduate"],
            weights=[0.30, 0.35, 0.25, 0.10],
            k=1,
        )[0]

        # Level from the league talent ladder, stats around it for her class.
        # The old flat 28 to 52 roll gave every portal player the same middling
        # rating and floored linemen at 55 speed.
        from engine.talent import COLLEGE_YEAR_MOD, roll_level, roll_stats
        _s = roll_stats(roll_level(rng), pos, rng, year_mod=COLLEGE_YEAR_MOD.get(year_class, 0))
        speed, stamina, agility = _s["speed"], _s["stamina"], _s["agility"]
        power, awareness, hands = _s["power"], _s["awareness"], _s["hands"]
        kicking, kick_power, kick_accuracy = _s["kicking"], _s["kick_power"], _s["kick_accuracy"]
        lateral_skill, tackling = _s["lateral_skill"], _s["tackling"]

        # Height / weight
        if pos in ("Offensive Line", "Defensive Line"):
            ht_in = rng.randint(69, 75)
            wt = rng.randint(185, 215)
        else:
            ht_in = rng.randint(66, 73)
            wt = rng.randint(155, 195)
        height = f"{ht_in // 12}-{ht_in % 12}"

        potential = rng.choices([2, 3, 4, 5, 1], weights=[30, 38, 18, 6, 8], k=1)[0]
        dev = rng.choices(
            ["normal", "quick", "slow", "late_bloomer"],
            weights=[55, 20, 15, 10], k=1,
        )[0]

        hometown = rng.choice(origin_data["hometowns"])
        ht_city = hometown["city"]
        ht_state = hometown.get("state", "")
        ht_country = hometown.get("country", "USA")

        card = PlayerCard(
            player_id=f"PORTAL-{year}-{i:04d}",
            first_name=first,
            last_name=last,
            number=0,
            position=pos,
            archetype="none",
            nationality=origin_data["nationality"],
            hometown_city=ht_city,
            hometown_state=ht_state,
            hometown_country=ht_country,
            high_school="",
            height=height,
            weight=wt,
            year=year_class,
            speed=speed,
            stamina=stamina,
            agility=agility,
            power=power,
            awareness=awareness,
            hands=hands,
            kicking=kicking,
            kick_power=kick_power,
            kick_accuracy=kick_accuracy,
            lateral_skill=lateral_skill,
            tackling=tackling,
            work_rate=_s["work_rate"],
            potential=potential,
            development=dev,
            current_team="",
            # Academic/mental attributes for portal players
            field_intelligence=max(25, min(95, int(rng.gauss(awareness + rng.randint(-10, 10), 10)))),
            coachability=max(25, min(95, int(rng.gauss(60, 14)))),
            gpa=round(max(1.5, min(4.0, rng.gauss(3.0, 0.45))), 2),
            sat_score=(max(600, min(1600, int(rng.gauss(1050, 150)))) // 10) * 10,
            academic_risk="clear",
        )

        # Origin school: always a school NOT in the game
        origin_school = rng.choice(origin_data["schools"])
        reason = rng.choice(TRANSFER_REASONS)

        entry = PortalEntry(
            player_card=card,
            origin_team=origin_school,
            reason=reason,
            year_entered=year,
        )
        portal.add_entry(entry)

    # Sort by overall descending
    portal.entries.sort(key=lambda e: -e.overall)
    return portal


# ──────────────────────────────────────────────
# AI PORTAL RECRUITING (CPU teams in dynasty)
# ──────────────────────────────────────────────

#: Rounds of offers in a dynasty portal. After each round the players with
#: offers choose, and programs that missed look again.
PORTAL_ROUNDS = 4
#: Most transfers a CPU program goes after once the first round is done.
PORTAL_INTAKE = 2
#: After the first round a program does not offer a player who already
#: holds this many offers in the round.
PORTAL_CROWD = 3
PORTAL_START_BONUS = 20.0
from .thirteen import DEPTH as _XIII_DEPTH
_PORTAL_DEPTH = {"Viper": 3, "Zeroback": 3, "Halfback": 4, "Wingback": 4,
                 "Slotback": 4, "Keeper": 3, "Offensive Line": 8, "Defensive Line": 7,
                 **_XIII_DEPTH}


def later_round_offers(portal, teams, world, team_prestige, year, round_no, pricer=None,
                       staffs=None, styles=None, budgets=None, intake: int = PORTAL_INTAKE):
    """One later round of offers: programs still short offer to players
    still looking. Returns the round's random stream, for its decisions."""
    rng = random.Random(f"portal-round:{year}:{round_no}")
    landed: Dict[str, int] = {}
    for e in portal.entries:
        if e.committed_to and e.committed_to != e.origin_team:
            landed[e.committed_to] = landed.get(e.committed_to, 0) + 1
    order = sorted(teams)
    rng.shuffle(order)
    for team in order:
        room = intake - landed.get(team, 0)
        if room <= 0:
            continue
        auto_portal_offers(
            portal=portal, team_name=team, team_prestige=team_prestige.get(team, 50),
            needs=[], nil_budget=(budgets or {}).get(team, 0.0), max_targets=room,
            rng=rng, coaching_staff=(staffs or {}).get(team),
            style_config=(styles or {}).get(team), pricer=pricer, world=world,
            crowd=PORTAL_CROWD)
    return rng


def later_portal_rounds(portal, teams, world, team_prestige, team_regions, year,
                        pricer=None, staffs=None, styles=None, budgets=None,
                        rounds: int = PORTAL_ROUNDS - 1, intake: int = PORTAL_INTAKE) -> int:
    """After the first round of offers has been resolved: programs that are
    still short offer again to the players still in the portal, and those
    players choose. Draws from streams of its own. Returns transfers made."""
    made = 0
    for r in range(rounds):
        if not any(not e.offers for e in portal.get_available()):
            break
        rng = later_round_offers(portal, teams, world, team_prestige, year, r + 2, pricer=pricer,
                                 staffs=staffs, styles=styles, budgets=budgets, intake=intake)
        before = len(portal.transfers_completed)
        portal.resolve_all(team_prestige=team_prestige, team_regions=team_regions,
                           rng=rng, world=world)
        made += len(portal.transfers_completed) - before
    return made


def assign_decide_rounds(portal, year: int, rounds: int = PORTAL_ROUNDS) -> None:
    """Each player picks the round she will decide in, the way free agents
    pick a signing day: the best go early, the rest later. Offers made
    before her round don't end her wait; she weighs every offer she holds
    when her round comes. A player still unsigned after her round decides
    in the first round she holds an offer. Set once; a draw of its own."""
    todo = [e for e in portal.entries if getattr(e, "decide_round", None) is None]
    if not todo:
        return
    ranked = sorted(portal.entries, key=lambda e: (-e.overall, e.player_name))
    n = max(1, len(ranked))
    for i, e in enumerate(ranked):
        if getattr(e, "decide_round", None) is not None:
            continue
        rng = random.Random(f"portal-decide:{year}:{e.player_name}:{e.origin_team}")
        base = 1 + int(rounds * i / n)
        e.decide_round = max(1, min(rounds, base + rng.choice((-1, 0, 0, 1))))


#: Rounds in the draft of portal players nobody offered.
DRAFT_ROUNDS = 2


def portal_draft(portal, teams, world, team_prestige, skip=(), rounds: int = DRAFT_ROUNDS) -> List[dict]:
    """The draft of portal players nobody offered, run after the last round
    of offers. Programs pick in order of prestige, the lowest first, and the
    same order again each round. On its turn a program takes the best player
    left who would start for it, leaning a little toward players who fit its
    scheme; a program with no such player passes. Each pick has a number,
    and the money for that slot is set from it (engine/nil_economy.py), so
    there is nothing to negotiate. A player nobody drafts goes back to her
    school. Draws nothing random. Returns the picks in order.
    """
    order = sorted((t for t in teams if t not in skip),
                   key=lambda t: (team_prestige.get(t, 50), t))
    picks: List[dict] = []
    n = 0
    for rnd in range(1, rounds + 1):
        for team in order:
            pool = [e for e in portal.get_available()
                    if e.origin_team != team and world.starts(e.overall, e.position, team)]
            if not pool:
                continue
            entry = max(pool, key=lambda e: (e.overall + 0.08 * (world.scheme(e.player_card, team) - 50.0),
                                             e.player_name))
            n += 1
            entry.committed_to = team
            entry.offers = [team]
            entry.draft_pick = n
            entry.draft_round = rnd
            world.remove(entry.origin_team, entry.position, entry.overall)
            world.add(team, entry.position, entry.overall,
                      young=entry.player_card.year in ("Freshman", "Sophomore"))
            portal.transfers_completed.append({
                "player": entry.player_name, "from": entry.origin_team, "to": team,
                "overall": entry.overall, "position": entry.position})
            picks.append({"pick": n, "round": rnd, "team": team, "player": entry.player_name,
                          "pos": entry.position, "ovr": entry.overall, "from": entry.origin_team})
    return picks


def auto_portal_offers(
    portal: TransferPortal,
    team_name: str,
    team_prestige: int,
    needs: List[str],
    nil_budget: float = 200_000.0,
    max_targets: int = 5,
    rng: Optional[random.Random] = None,
    coaching_staff=None,
    style_config=None,
    current_roster=None,
    pricer=None,
    world=None,
    crowd: int = 0,
) -> Dict[str, float]:
    """
    Auto-make portal offers for a CPU team.

    With a `world` (engine/motivation.py) a program only offers a player it
    has a use for: one who would start, or one at a position where it is
    short. It leans toward players who fit its scheme and live nearby.
    `crowd`, when set, is the most offers a player may already hold: a
    program does not join a line that long.

    The coach's wants pick the targets. With a `pricer` (the GM, from
    engine/nil_economy.py) the GM sets each offer's money:
    pricer(team, entry, rank, base_amount) -> amount.

    Args:
        portal:        The transfer portal.
        team_name:     Team making offers.
        team_prestige: 0-100 prestige rating.
        needs:         List of position keywords (e.g. ["Viper", "Offensive Line"]).
        nil_budget:    NIL dollars available for portal players.
        max_targets:   Maximum number of offers.
        rng:           Seeded Random.

    Returns:
        Dict of player_name -> NIL offer amount.
    """
    if rng is None:
        rng = random.Random()

    available = portal.get_available()
    nil_offers: Dict[str, float] = {}

    from engine.program_policy import program_policy, roster_horizon, portal_preference
    from engine.coach_recruiting_fit import recruiting_preferences
    policy = program_policy(coaching_staff)
    horizon = roster_horizon(current_roster)
    preferences = recruiting_preferences(coaching_staff, style_config) if policy else {}
    # Score players by fit
    scored: List[Tuple[float, PortalEntry]] = []
    for entry in available:
        if entry.origin_team == team_name:
            continue
        if crowd and len(entry.offers) >= crowd:
            continue

        # Need match bonus
        need_bonus = 0.0
        for need in needs:
            if need.lower() in entry.position.lower():
                need_bonus = 20.0
                break

        # Prestige-appropriate targeting
        ovr_match = 0.0
        if team_prestige >= 70 and entry.overall >= 80:
            ovr_match = 15.0
        elif team_prestige >= 50 and entry.overall >= 70:
            ovr_match = 10.0
        elif team_prestige < 50 and entry.overall < 80:
            ovr_match = 8.0

        score = entry.overall + need_bonus + ovr_match + rng.uniform(-5, 5)
        score += portal_preference(entry, policy, horizon, preferences)
        if world is not None:
            starts = world.starts(entry.overall, entry.position, team_name)
            short = (len(world.depth.get(team_name, {}).get(entry.position, []))
                     < _PORTAL_DEPTH.get(entry.position, 4))
            if not starts and not short:
                continue
            score += (PORTAL_START_BONUS if starts else 0.0) - need_bonus
            score += (world.scheme(entry.player_card, team_name) - 50.0) * 0.15
            d = world.miles(entry.player_card, team_name)
            if d is not None and d <= 400:
                score += 5.0
        scored.append((score, entry))

    scored.sort(key=lambda x: x[0], reverse=True)

    for i, (score, entry) in enumerate(scored[:max_targets]):
        share = nil_budget * (0.35 if i == 0 else 0.15 / max(1, i))
        if pricer is not None:
            share = pricer(team_name, entry, i, share)
        portal.make_offer(team_name, entry, nil_amount=share)
        nil_offers[entry.player_name] = share

    return nil_offers
