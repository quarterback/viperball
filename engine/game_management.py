"""Game day management: the head coach's situational decisions.

The head coach sets a live objective for her team, hears recommendations
from her staff and makes the consequential calls: victory formation,
timeouts, challenges, late downs, and the personnel for a decisive
possession. Coordinators keep their own play calling. This module only
decides; every play still resolves through the existing engine, so no
yardage or scoring chance changes because of who the coach is.

Who says what:

* Head coach: the objective, the clock and timeouts, challenges, victory
  formation, 6th down, and settling disagreements between assistants.
* Offensive coordinator: play calling stays hers. She recommends whether to
  go for it and leans her calls away from what the defense is winning with.
* Defensive coordinator: play calling stays hers. She adjusts to plays that
  keep working, puts an extra defender on a receiver who is taking over the game
  (the coordinator monitor in the engine), and backs off
  a pressure call that is not getting home.
* Special teams coordinator: recommends the kick, with an estimate whose
  error shrinks with her experience.
* Strength and conditioning coach (the line coach): runs routine line and
  two way rotations on delegated authority, asks for recovery timeouts, sets
  how hard the Seagulls work on the line, and recommends riding the best
  players on a decisive late possession, which the head coach approves.

Everything reads the existing coach cards: game management, clock
management, instincts, composure, personality sliders, delegation, career
experience and the S&C card's ratings. There is no second rating system.
Every decision carries noise sized by the deciding coach's judgment, so
coaches have tendencies without being predictable or perfect.

Tuning lives in GM_CONFIG.
"""
from __future__ import annotations

import math
import random
from typing import Dict, List, Optional, Tuple

GM_CONFIG = {
    # Seconds a possession lasts before the game has shown its own pace.
    "default_possession_seconds": 100.0,
    "min_possession_seconds": 60.0,
    "max_possession_seconds": 200.0,
    "quarter_seconds": 600,
    "overtime_seconds": 480,
    # What keeping a timeout for the 4th quarter is worth before it starts.
    "finish_reserve": 0.30,
    # Objective switching: base chance a head coach acts on a changed
    # situation at one look, plus instincts, plus the critical window.
    "switch_base": 0.45,
    "switch_instincts": 0.45,
    "switch_critical": 0.35,
    # How strongly an objective tilts existing choices (relative weights).
    "objective_strength": 0.75,
    # Possessions left in the game at which win chances start to count on
    # 6th down, and what a whole win is worth in points.
    "late_possessions": 6.0,
    "win_points": 24.0,
    # One score: the most a single possession can produce.
    "one_score": 9,
    # Victory formation waits until the game clock is under the play clock
    # or under this many seconds, whichever is lower. Before that the clock
    # management and goal line choices run the end of the game.
    "kneel_max_seconds": 25,
    # Victory formation seconds (clock stopped, clock running).
    "kneel_stopped_seconds": (2, 4),
    "kneel_running_seconds": (35, 40),
    # Timeout decisions.
    "timeout_call_scale": 1.6,
    "timeout_call_cap": 0.92,
    "timeout_noise": 0.06,
    # Scheme reset: plays the adjustment lasts and how far it moves calls.
    "reset_plays": 3,
    "reset_avoid_mult": 0.55,
    # Line rotation and decisive possessions.
    "decisive_seconds": 300,
    "decisive_margin": 9,
    "close_game_ride": 10.0,
    "diagnostic_entries": 80,
    # Box the defense shows at full recognition of a clock burning offense
    # (same scale as the coordinator's run adjustment).
    "burn_front": 0.22,
    # How much more a team protecting the ball avoids kick passes, laterals
    # and trick plays when interceptions earn bonus possessions.
    "bonus_turnover_weight": 1.35,
}

OBJECTIVES = (
    "normal", "sustain_possession", "protect_ball", "extend_lead",
    "consume_clock", "hurry_up", "pursue_score", "multi_score_comeback",
    "territorial_control", "force_possession_change", "contain_explosive",
    "close_out", "damage_limitation",
)

# What an offense-only objective means while the team is defending.
_DEFENDING = {
    "sustain_possession": "contain_explosive",
    "protect_ball": "contain_explosive",
    "consume_clock": "contain_explosive",
    "extend_lead": "normal",
    "hurry_up": "force_possession_change",
    "pursue_score": "force_possession_change",
    "multi_score_comeback": "force_possession_change",
}

# Relative choice preferences per objective. Keys are the existing play
# family names (offense), alignment names (defense) and special teams
# preferences (st). They tilt choices only; they never add yards.
OBJECTIVE_BIAS = {
    "sustain_possession": {
        "offense": {"power": .15, "dive_option": .12, "draw": .06,
                    "lateral_spread": -.12, "trick_play": -.20, "kick_pass": -.06}},
    "protect_ball": {
        "offense": {"power": .12, "dive_option": .15, "lateral_spread": -.25,
                    "trick_play": -.30, "kick_pass": -.10},
        "st": {"return_aggression": -.10}},
    "extend_lead": {
        "offense": {"kick_pass": .10, "speed_option": .08, "viper_jet": .06},
        "defense": {"aggressive": .05}},
    "consume_clock": {
        "offense": {"power": .18, "dive_option": .15, "draw": .05, "kick_pass": -.15,
                    "lateral_spread": -.18, "trick_play": -.25}},
    "hurry_up": {
        "offense": {"kick_pass": .15, "speed_option": .08, "sweep_option": .05,
                    "power": -.12, "dive_option": -.10}},
    "pursue_score": {
        "offense": {"kick_pass": .12, "speed_option": .08, "viper_jet": .06, "power": -.06}},
    "multi_score_comeback": {
        "offense": {"kick_pass": .20, "lateral_spread": .12, "trick_play": .10,
                    "power": -.15, "dive_option": -.12},
        "defense": {"aggressive": .12},
        "st": {"return_aggression": .12}},
    "territorial_control": {
        "offense": {"power": .06, "trick_play": -.08},
        "st": {"field_position_bias": .12, "return_aggression": -.05}},
    "force_possession_change": {
        "defense": {"aggressive": .18, "stacked": .05, "spread": -.10},
        "st": {"return_aggression": .10}},
    "contain_explosive": {
        "defense": {"spread": .18, "aggressive": -.12}},
    "close_out": {
        "offense": {"power": .18, "dive_option": .16, "kick_pass": -.15,
                    "lateral_spread": -.25, "trick_play": -.30},
        "defense": {"spread": .12, "aggressive": -.08},
        "st": {"field_position_bias": .10, "return_aggression": -.10}},
    "damage_limitation": {
        "offense": {"power": .08, "dive_option": .06, "trick_play": -.20},
        "defense": {"spread": .10}},
}

# Seconds per snap the offense aims for, as a share of its normal pace.
OBJECTIVE_PACE = {
    "hurry_up": 0.45, "multi_score_comeback": 0.62, "pursue_score": 0.80,
    "extend_lead": 0.97, "sustain_possession": 1.08, "protect_ball": 1.05,
    "damage_limitation": 1.10, "territorial_control": 1.0,
}

LINE_GROUPS = ("Offensive Line", "Defensive Line", "Concierge", "two_way")

# Objectives in which an offense is running out the clock.
CLOCK_BURN = ("consume_clock", "close_out", "sustain_possession")

# Possession scoring shape: share of a drive's expected points that comes
# from each score, before scaling to the drive value at the start spot.
_SCORE_SHAPE = ((9, .19), (5, .12), (3, .10))


def _front_threshold() -> float:
    """When a box counts as loaded: the coordinator monitor's own setting."""
    try:
        from .game_engine import V2_ENGINE_CONFIG
        return float(V2_ENGINE_CONFIG.get("dc_front_threshold", 0.08))
    except Exception:
        return 0.08


def _label(player) -> str:
    try:
        from .game_engine import player_label
        return player_label(player)
    except Exception:
        return getattr(player, "name", "")


def clip(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def _norm(v, default=50) -> float:
    try:
        return clip((float(v) - 25.0) / 70.0)
    except (TypeError, ValueError):
        return clip((default - 25.0) / 70.0)


def _slider(card, key) -> float:
    sliders = getattr(card, "personality_sliders", None) or {}
    return clip(float(sliders.get(key, 50)) / 100.0)


# ──────────────────────────────────────────────
# Reading the staff
# ──────────────────────────────────────────────

def advisor_quality(card, role: str) -> float:
    """How good a coordinator's recommendations are, 0 to 1.

    Instincts read the situation; years calling this unit and readiness
    for the role make the estimate trustworthy.
    """
    if card is None:
        return 0.5
    years = 0.0
    readiness = 1.0
    try:
        from .coach_career import ensure
        from .coach_roles import experience, role_readiness
        state = ensure(card)
        years = float(experience(card, role, state))
        readiness = float(role_readiness(card, role, state))
    except Exception:
        years = float(getattr(card, "years_experience", 0) or 0)
    seasoning = clip(years / 8.0)
    return clip((0.55 * _norm(getattr(card, "instincts", 50))
                 + 0.15 * _norm(getattr(card, "composure", 50))
                 + 0.30 * seasoning) * (0.75 + 0.25 * readiness))


def read_staff(staff: Optional[Dict], mods: Optional[Dict], sc: Optional[dict] = None) -> Dict:
    """One plain profile of the people deciding for this team today."""
    staff = staff or {}
    mods = mods or {}
    hc = staff.get("head_coach")
    m = {}
    if hc is not None:
        try:
            from .coach_career import active_management
            m = active_management(hc) or {}
        except Exception:
            m = {}
    instincts = mods.get("instincts_factor", _norm(getattr(hc, "instincts", 50)))
    clock = mods.get("clock_management", 0.5)
    if hc is not None:
        game_mgmt = m.get("game_management",
                          clip((getattr(hc, "composure", 50) + getattr(hc, "instincts", 50) - 50) / 140))
    else:
        game_mgmt = 0.5
    traits = mods.get("hidden_trait_effects", {}) or {}
    profile = {
        "has_staff": hc is not None,
        "game_management": clip(game_mgmt),
        "clock": clip(clock),
        "instincts": clip(instincts),
        "composure": _norm(getattr(hc, "composure", 50)) if hc else 0.5,
        "leadership": _norm(getattr(hc, "leadership", 50)) if hc else 0.5,
        "delegation": clip(m.get("delegation", 0.6)),
        "adaptability": _slider(hc, "adaptability") if hc else 0.5,
        "stubbornness": _slider(hc, "stubbornness") if hc else 0.5,
        "risk": (0.6 * _slider(hc, "risk_tolerance") + 0.4 * _slider(hc, "aggression")) if hc else 0.5,
        "late_down_aggression": _slider(hc, "late_down_aggression") if hc else 0.5,
        "hoarder": "timeout_hoarder" in traits,
        "sprinter": "timeout_sprinter" in traits,
        "oc_quality": advisor_quality(staff.get("oc"), "oc"),
        "dc_quality": advisor_quality(staff.get("dc"), "dc"),
        "stc_quality": advisor_quality(staff.get("stc"), "stc"),
    }
    dc = staff.get("dc")
    profile["dc_adaptability"] = _slider(dc, "adaptability") if dc else profile["adaptability"]
    profile["dc_stubbornness"] = _slider(dc, "stubbornness") if dc else profile["stubbornness"]
    # The S&C coach. Without a card (exhibitions, older saves) the staff's
    # own feel for rotations stands in at about league average.
    if sc:
        try:
            from .front_office import sc_line_play
            line = _norm(sc_line_play(sc))
        except Exception:
            line = _norm(sc.get("line_play", 50))
        try:
            from .front_office import sc_replay
            replay = _norm(sc_replay(sc))
        except Exception:
            replay = _norm(sc.get("replay", 50))
        profile.update(has_sc=True, sc_line=line, sc_fitness=_norm(sc.get("fitness", 50)),
                       sc_physio=_norm(sc.get("physio", 50)), sc_replay=replay)
    else:
        cards = [c for c in staff.values() if hasattr(c, "rotations")]
        rot = sum(_norm(c.rotations) for c in cards) / len(cards) if cards else 0.5
        profile.update(has_sc=False, sc_line=0.5, sc_fitness=rot, sc_physio=0.5, sc_replay=0.5)
    profile["sc_judgment"] = clip(0.45 * profile["sc_fitness"] + 0.35 * profile["sc_line"]
                                  + 0.20 * profile["sc_physio"])
    return profile


# ──────────────────────────────────────────────
# Possessions and scoring chances
# ──────────────────────────────────────────────

def possession_points(start_fp: float) -> List[Tuple[int, float]]:
    """Point outcomes of one possession from a start spot (own yard line)."""
    from .punting import drive_value
    target = drive_value(start_fp)
    shape_ev = sum(p * q for p, q in _SCORE_SHAPE)
    scale = target / shape_ev
    probs = [(pts, q * scale) for pts, q in _SCORE_SHAPE]
    total = sum(q for _, q in probs)
    if total > 0.92:
        probs = [(pts, q * 0.92 / total) for pts, q in probs]
        total = 0.92
    return probs + [(0, 1.0 - total)]


def _convolve(dist: Dict[int, float], outcomes, sign: int) -> Dict[int, float]:
    out: Dict[int, float] = {}
    for margin, p in dist.items():
        for pts, q in outcomes:
            k = margin + sign * pts
            out[k] = out.get(k, 0.0) + p * q
    return out


def win_chance(lead: float, own_starts: List[float], opp_starts: List[float]) -> float:
    """Chance to win from a lead, given the start spots of the possessions
    each team still has. A tie counts half."""
    dist = {int(round(lead)): 1.0}
    for fp in own_starts:
        dist = _convolve(dist, possession_points(fp), +1)
    for fp in opp_starts:
        dist = _convolve(dist, possession_points(fp), -1)
    win = sum(p for m, p in dist.items() if m > 0)
    tie = sum(p for m, p in dist.items() if m == 0)
    return win + 0.5 * tie


def catch_up_chance(deficit: float, possessions: int, start_fp: float = 25.0) -> float:
    """Chance a team scores at least `deficit` in its remaining possessions."""
    if deficit <= 0:
        return 1.0
    dist = {0: 1.0}
    for _ in range(max(0, possessions)):
        dist = _convolve(dist, possession_points(start_fp), +1)
    return sum(p for m, p in dist.items() if m >= deficit)


# ──────────────────────────────────────────────
# The manager
# ──────────────────────────────────────────────

class GameManager:
    """Situational coaching for both teams in one game."""

    def __init__(self, engine, seed=None, home_sc=None, away_sc=None):
        self.engine = engine
        self.cfg = dict(GM_CONFIG)
        self.rng = {side: (random.Random(f"game-management:{seed}:{side}") if seed is not None
                           else random.Random())
                    for side in ("home", "away")}
        self.staff = {
            "home": read_staff(getattr(engine, "_home_coaching_staff", None),
                               getattr(engine, "home_coaching_mods", None), home_sc),
            "away": read_staff(getattr(engine, "_away_coaching_staff", None),
                               getattr(engine, "away_coaching_mods", None), away_sc),
        }
        self.objective = {"home": "normal", "away": "normal"}
        self._evaluated = {"home": None, "away": None}
        self.objective_counts = {"home": {}, "away": {}}
        self.objective_changes = {"home": [], "away": []}
        self.resets = {"home": None, "away": None}
        self.receivers = {"home": {}, "away": {}}   # keyed by defending side
        self.counts = {"home": {}, "away": {}}
        self.log: List[dict] = []

    # ── small readers ──
    @property
    def state(self):
        return self.engine.state

    @staticmethod
    def other(side: str) -> str:
        return "away" if side == "home" else "home"

    def lead(self, side: str) -> float:
        diff = self.state.home_score - self.state.away_score
        return diff if side == "home" else -diff

    def timeouts(self, side: str) -> int:
        return self.state.home_timeouts if side == "home" else self.state.away_timeouts

    def _count(self, side, key):
        c = self.counts[side]
        c[key] = c.get(key, 0) + 1

    def note(self, kind: str, side: str, **detail):
        """Keep a short internal record of a decision for debugging."""
        entry = {"kind": kind, "side": side, "q": self.state.quarter,
                 "t": self.state.time_remaining, "play": self.state.play_number}
        entry.update(detail)
        self.log.append(entry)
        del self.log[:-self.cfg["diagnostic_entries"]]

    def overtime(self) -> bool:
        return self.state.quarter > 4

    def game_seconds_left(self) -> float:
        q = self.state.quarter
        if q >= 4:
            return float(self.state.time_remaining)
        return float(self.state.time_remaining + (4 - q) * self.cfg["quarter_seconds"])

    def half_seconds_left(self) -> float:
        q = self.state.quarter
        if q in (1, 3):
            return float(self.state.time_remaining + self.cfg["quarter_seconds"])
        return float(self.state.time_remaining)

    def possession_seconds(self) -> float:
        """Average possession length so far, settled toward the default."""
        cfg = self.cfg
        drives = len(getattr(self.engine, "drive_log", []) or [])
        if drives == 0:
            return cfg["default_possession_seconds"]
        q = min(self.state.quarter, 4)
        elapsed = (q - 1) * cfg["quarter_seconds"] + (cfg["quarter_seconds"] - self.state.time_remaining)
        prior = 6.0
        est = (elapsed + prior * cfg["default_possession_seconds"]) / (drives + prior)
        return clip(est, cfg["min_possession_seconds"], cfg["max_possession_seconds"])

    def possessions_left(self, side: str, half: bool = False, noisy: bool = False) -> float:
        """Possessions left for both teams together, as the coach reads it."""
        secs = self.half_seconds_left() if half else self.game_seconds_left()
        pace = self.possession_seconds()
        if noisy:
            judgment = self.staff[side]["game_management"]
            pace *= max(0.6, 1.0 + self.rng[side].gauss(0.0, 0.22 * (1.0 - judgment)))
        return max(0.0, secs / pace)

    def bonus_rule(self) -> bool:
        """Whether interceptions earn a bonus possession in this game. The
        rule is optional; an engine without the setting always had it on."""
        return bool(getattr(self.engine, "bonus_possessions_enabled", True))

    def bonus_pending(self, side: str) -> bool:
        eng = self.engine
        if (getattr(eng, "_bonus_recipient", "") == side
                and getattr(eng, "_bonus_drives_remaining", -1) >= 0):
            return True
        return getattr(self.state, "bonus_possession_team", "") == side

    def split_possessions(self, total: float, has_ball: bool,
                          side: Optional[str] = None) -> Tuple[int, int]:
        """(own, opponent) possessions after the current one ends. A pending
        bonus possession is one more drive for the team that holds it."""
        n = int(math.floor(total + 0.35))
        if has_ball:
            own, opp = n // 2, (n + 1) // 2
        else:
            own, opp = (n + 1) // 2, n // 2
        if side is not None and n > 0:
            if self.bonus_pending(side):
                own += 1
            elif self.bonus_pending(self.other(side)):
                opp += 1
        return own, opp

    # ── objectives ──
    def current_objective(self, side: str) -> str:
        key = (self.state.play_number, self.state.possession, self.state.quarter)
        if self._evaluated[side] != key:
            self._evaluated[side] = key
            self._evaluate(side)
        return self.objective[side]

    def _evaluate(self, side: str):
        prof = self.staff[side]
        rng = self.rng[side]
        candidate, critical = self._candidate(side)
        current = self.objective[side]
        if candidate != current:
            p = self.cfg["switch_base"] + self.cfg["switch_instincts"] * prof["instincts"]
            if critical:
                p += self.cfg["switch_critical"]
            if current == "normal":
                # Leaving the game plan: adaptable coaches go sooner,
                # stubborn ones hold to it longer.
                p *= 0.75 + 0.35 * prof["adaptability"] - 0.25 * prof["stubbornness"] + 0.15
            if rng.random() < clip(p, 0.15, 1.0):
                self.objective[side] = candidate
                changes = self.objective_changes[side]
                changes.append((self.state.quarter, self.state.time_remaining, candidate))
                del changes[:-20]
        obj = self.objective[side]
        counts = self.objective_counts[side]
        counts[obj] = counts.get(obj, 0) + 1

    def _candidate(self, side: str) -> Tuple[str, bool]:
        """The objective this situation calls for, and whether it is urgent."""
        st = self.state
        prof = self.staff[side]
        rng = self.rng[side]
        has_ball = st.possession == side
        lead = self.lead(side)
        q = st.quarter
        one = self.cfg["one_score"]
        total = self.possessions_left(side, noisy=True)
        own, opp = self.split_possessions(total, has_ball, side)
        risk = prof["risk"]
        late = q >= 4 and total <= self.cfg["late_possessions"]
        critical = (q >= 4 and st.time_remaining <= 180) or (q == 2 and st.time_remaining <= 120)

        def phase(obj):
            return obj if has_ball else _DEFENDING.get(obj, obj)

        # The game is out of reach one way or the other.
        if q >= 3 or (q == 2 and st.time_remaining <= 300):
            if lead > 0 and lead > one * (opp + (0 if has_ball else 1)) and q >= 3:
                return "close_out", True
            reach = own + (1 if has_ball else 0)
            if lead < 0 and q >= 3 and -lead > one * reach * (0.75 + 0.25 * risk) + 2:
                return "damage_limitation", False

        # Late in the game.
        if late or (q >= 4 and st.time_remaining <= 300):
            if lead > 0:
                if has_ball:
                    if lead <= one or total <= 2.5:
                        return "consume_clock", critical
                    return "protect_ball", critical
                return ("contain_explosive" if lead <= one else "close_out"), critical
            if lead < 0:
                deficit = -lead
                if deficit > one:
                    return phase("multi_score_comeback"), True
                if has_ball:
                    drive_secs = self.possession_seconds()
                    if st.time_remaining <= drive_secs * (1.1 + 0.2 * (1 - prof["clock"])):
                        return "hurry_up", True
                    return "pursue_score", critical
                return ("force_possession_change" if total <= 3 else "contain_explosive"), critical
            # Tied late: go win it with the ball, keep it in front without.
            return ("pursue_score" if has_ball else "contain_explosive"), critical

        # End of the first half.
        if q == 2 and st.time_remaining <= 150:
            if has_ball:
                fp = st.field_position
                tos = self.timeouts(side)
                if fp >= 40 or (fp >= 25 and tos >= 2) or (fp >= 30 and tos >= 1):
                    return "hurry_up", True
                if fp < 25 and st.time_remaining <= 70:
                    return "consume_clock", True
                return "normal", False
            return "contain_explosive", False

        # The middle of the game.
        if q >= 3 and lead >= 15:
            primary = self._lead_primary(side)
            if primary in ("avalanche", "counterpunch") or risk > 0.65:
                return phase("extend_lead"), False
            if primary == "slow_drip":
                return phase("territorial_control"), False
            return phase("sustain_possession"), False
        if q >= 3 and lead <= -15:
            need = -lead / max(1, own + (1 if has_ball else 0))
            if need > 4.0 - 1.5 * risk:
                return phase("multi_score_comeback"), False
        if q >= 3 and lead < 0 and not has_ball and total <= 8:
            return "force_possession_change", False
        if self._pregame_territory(side) or self._weather_territory(side, rng):
            return "territorial_control", False
        return "normal", False

    def _lead_primary(self, side):
        profile = getattr(self.engine, f"{side}_lead_mgmt", None) or {}
        return profile.get("primary", "thermostat")

    def _pregame_territory(self, side):
        plan = (getattr(self.engine, "_program_objectives", {}) or {}).get(side) or {}
        return plan.get("objective") == "territory_control"

    def _weather_territory(self, side, rng):
        info = getattr(self.engine, "weather_info", {}) or {}
        rough = (info.get("bad_weather_frac", 0.0) >= 0.5
                 or (info.get("wind_mph", 0) or 0) >= 18)
        return bool(rough) and self.staff[side]["risk"] < 0.5

    def unit_bias(self, side: str, unit: str) -> Dict[str, float]:
        """Relative choice preferences from the live objective."""
        obj = self.current_objective(side)
        table = OBJECTIVE_BIAS.get(obj, {}).get(unit, {})
        prof = self.staff[side]
        # The staff carries out the objective as well as the head coach
        # coordinates it.
        strength = self.cfg["objective_strength"] * (0.75 + 0.25 * prof["leadership"])
        reset = self.resets.get(side)
        out = {k: v * strength for k, v in table.items()}
        if unit == "offense" and reset and reset.get("plays", 0) > 0:
            avoid = reset.get("avoid")
            if avoid:
                out[avoid] = out.get(avoid, 0.0) + (self.cfg["reset_avoid_mult"] - 1.0)
            if reset.get("after_sack"):
                out["kick_pass"] = out.get("kick_pass", 0.0) - 0.20
                out["power"] = out.get("power", 0.0) + 0.08
        if unit == "offense":
            for k, v in self.offense_counter_bias(side).items():
                out[k] = out.get(k, 0.0) + v
            if obj in CLOCK_BURN or obj == "protect_ball":
                # With bonus possessions on, a turnover hands over two drives,
                # so a team protecting the ball is warier of the air and of
                # lateral chains.
                risk_mult = self.cfg["bonus_turnover_weight"] if self.bonus_rule() else 1.0
                for k in ("kick_pass", "lateral_spread", "trick_play"):
                    if out.get(k, 0.0) < 0:
                        out[k] *= risk_mult
        if unit == "defense":
            read = self.clock_burn_read(side)
            if read:
                # Goal line countermeasures against clock burning: load the
                # box and attack the interior gaps.
                out["stacked"] = out.get("stacked", 0.0) + 0.30 * read
                out["aggressive"] = out.get("aggressive", 0.0) + 0.12 * read
                out["spread"] = out.get("spread", 0.0) - 0.25 * read
            if obj == "force_possession_change" and self.bonus_rule():
                # An interception is worth an extra drive: hunt for it.
                out["aggressive"] = out.get("aggressive", 0.0) + 0.06
        return {k: clip(v, -0.6, 0.6) for k, v in out.items() if v}

    def offense_counter_bias(self, side: str) -> Dict[str, float]:
        """The OC leans away from what the defense is winning with.

        She sees the box filling up and the rush getting home, as the
        defense's own adjustments record them, and her experience decides
        how far she moves.
        """
        eng = self.engine
        prof = self.staff[side]
        d = self.other(side)
        front = self.effective_front(d)
        passing = (getattr(eng, "_pass_adjust", {}) or {}).get(d, 0.0)
        log = (getattr(eng, "_opp_kick_log", {}) or {}).get(d, [])[-8:]
        sacks = sum(1 for e in log if e[2])
        reach = 0.4 + 0.6 * prof["oc_quality"]
        out: Dict[str, float] = {}
        protecting = self.objective.get(side) in CLOCK_BURN
        loaded = _front_threshold()
        if front >= loaded and protecting:
            # A stacked box against a team running out the clock: stay on
            # the ground but go around and behind it with counters, draws
            # and edge runs, not more straight ahead carries. Nothing that
            # puts the ball in the air or behind the line.
            k = min(1.0, front / 0.25) * reach
            out.update(counter=0.30 * k, draw=0.20 * k, sweep_option=0.18 * k,
                       speed_option=0.12 * k, power=-0.22 * k, dive_option=-0.25 * k)
        elif front >= loaded:
            # A loaded box: take it outside and over the top.
            out.update(kick_pass=0.25 * front * reach, sweep_option=0.20 * front * reach,
                       lateral_spread=0.15 * front * reach, power=-0.25 * front * reach,
                       dive_option=-0.20 * front * reach)
        if passing >= 0.08 or sacks >= 2:
            # The rush is getting home: quicker, on the ground, to the edge.
            heat = max(passing, 0.06 * sacks)
            out["kick_pass"] = out.get("kick_pass", 0.0) - 0.30 * heat * reach
            out["draw"] = out.get("draw", 0.0) + 0.30 * heat * reach
            out["speed_option"] = out.get("speed_option", 0.0) + 0.20 * heat * reach
        elif passing <= -0.08:
            # Coverage shell: run at it.
            out["power"] = out.get("power", 0.0) + 0.20 * abs(passing) * reach
            out["dive_option"] = out.get("dive_option", 0.0) + 0.15 * abs(passing) * reach
        return {k: clip(v, -0.25, 0.25) for k, v in out.items()}

    def clock_burn_read(self, def_side: str) -> float:
        """How clearly the defense sees the other team running out the clock,
        0 to 1. Its coordinator's experience and the head coach's instincts
        decide how soon it recognizes the tactic."""
        st = self.state
        off = self.other(def_side)
        if st.possession != off or self.lead(def_side) >= 0:
            return 0.0
        if self.current_objective(off) not in CLOCK_BURN:
            return 0.0
        prof = self.staff[def_side]
        return clip(0.35 + 0.40 * prof["dc_quality"] + 0.25 * prof["instincts"])

    def effective_front(self, def_side: str) -> float:
        """The box the defense shows: its run adjustment, or more when it is
        loading up against a clock burning offense."""
        front = (getattr(self.engine, "_front_adjust", {}) or {}).get(def_side, 0.0)
        read = self.clock_burn_read(def_side)
        if read:
            front = max(front, self.cfg["burn_front"] * read)
        return front

    def tick_reset(self, side: str):
        reset = self.resets.get(side)
        if reset and reset.get("plays", 0) > 0:
            reset["plays"] -= 1

    # ── tempo ──
    def pace_seconds(self, side: str, base_time: int, clock_burn: float, play_clock: int) -> int:
        """Seconds the offense takes to snap, from its live objective."""
        obj = self.current_objective(side)
        prof = self.staff[side]
        if obj in ("consume_clock", "close_out"):
            # Bleed it close to the play clock. A sharp clock manager
            # snaps with a second or two to spare; a loose one leaves
            # seconds on the table or drifts past the limit.
            margin = 1.5 + 5.0 * (1.0 - prof["clock"])
            target = play_clock - margin + self.rng[side].gauss(0, 1.5 * (1.0 - prof["clock"]))
            target = max(base_time, target * min(1.15, max(0.9, clock_burn)))
            return int(round(min(play_clock + 4, target)))
        factor = OBJECTIVE_PACE.get(obj)
        if factor is None:
            return base_time
        if obj == "pursue_score" and self.state.time_remaining > 180:
            factor = 0.92
        floor = 10 if obj == "hurry_up" else 12
        return max(floor, int(round(base_time * factor)))

    # ── victory formation ──
    def should_kneel(self) -> bool:
        st = self.state
        side = st.possession
        if st.quarter not in (2, 4) and st.quarter <= 4:
            return False
        lead = self.lead(side)
        if st.quarter == 2:
            # End of the half: take a knee deep in your own end rather than
            # hand the other team a short field.
            if st.field_position >= 40 or self.current_objective(side) != "consume_clock":
                return False
        elif lead <= 0:
            return False
        if st.time_remaining > self.kneel_window():
            return False
        burn = self.kneel_burn()
        prof = self.staff[side]
        # The coach needs to see the clock run out. A loose clock manager
        # sometimes kneels a snap early, more often a snap late.
        error = self.rng[side].gauss(0.04, 0.14 * (1.0 - prof["game_management"]))
        go = burn >= st.time_remaining * (1.0 + error)
        if go:
            self.note("kneel", side, burn=round(burn), lead=lead)
        return go

    @staticmethod
    def play_clock() -> int:
        try:
            from .game_engine import V2_ENGINE_CONFIG
            return V2_ENGINE_CONFIG.get("play_clock_limit", 40)
        except Exception:
            return 40

    def kneel_window(self) -> float:
        """Victory formation starts once the game clock is under the play
        clock or under kneel_max_seconds, whichever is lower."""
        return float(min(self.play_clock(), self.cfg["kneel_max_seconds"]))

    def kneel_burn(self, down: Optional[int] = None, clock_running: Optional[bool] = None) -> float:
        """Seconds the offense can run off by kneeling out its downs."""
        st = self.state
        side = st.possession
        kneels = max(1, 6 - (st.down if down is None else down) + 1)
        opp_to = self.timeouts(self.other(side))
        lo, hi = self.cfg["kneel_stopped_seconds"]
        stopped = (lo + hi) / 2.0
        lo, hi = self.cfg["kneel_running_seconds"]
        running = (lo + hi) / 2.0
        play_clock = 40
        try:
            from .game_engine import V2_ENGINE_CONFIG
            play_clock = V2_ENGINE_CONFIG.get("play_clock_limit", 40)
        except Exception:
            pass
        if clock_running is None:
            clock_running = not getattr(self.engine, "_game_clock_stopped", False)
        burn = running if clock_running else stopped
        if (st.quarter in (2, 4) and not st.three_min_warning_triggered
                and st.time_remaining > 180):
            # The 3-minute warning will stop the clock once on the way.
            burn -= running - stopped
        for _ in range(kneels - 1):
            if opp_to > 0:
                opp_to -= 1
                burn += stopped
            else:
                burn += running
        if opp_to <= 0:
            # With nothing left to stop it, the play clock finishes the game.
            burn += play_clock
        return burn

    # ── goal line ──
    def go_down_short(self, side: str, first_down: bool) -> bool:
        """A leading ball carrier about to score goes down at the 1 when the
        next snap is victory formation and it finishes the game. The score
        would only hand the other team the ball back."""
        st = self.state
        if st.quarter < 4 or self.lead(side) <= 0:
            return False
        down = 1 if first_down else st.down + 1
        if down > 6:
            return False
        # Only when victory formation is the next snap: the clock will be
        # inside the kneel window and the kneels will finish it.
        after = st.time_remaining - 6
        if after > self.kneel_window():
            return False
        if self.kneel_burn(down=down, clock_running=True) < after:
            return False
        prof = self.staff[side]
        if self.rng[side].random() >= 0.55 + 0.45 * prof["clock"]:
            return False
        self._count(side, "goal_line:down_short")
        self.note("goal_line", side, choice="down_short", lead=self.lead(side))
        return True

    def kneel_seconds(self) -> int:
        lo, hi = (self.cfg["kneel_stopped_seconds"]
                  if getattr(self.engine, "_game_clock_stopped", False)
                  else self.cfg["kneel_running_seconds"])
        return self.rng[self.state.possession].randint(lo, hi)

    # ── timeouts ──
    def reserve_value(self, side: str) -> float:
        """What keeping one more timeout is worth to this coach right now.

        A team has six timeouts for the whole game, so one spent before the
        half is one fewer for the finish. The value falls to nothing as the
        game runs out (in overtime, as the period runs out, since overtime
        timeouts do not carry over). Scarce timeouts are worth more. Each
        team reads it with its own clock management.
        """
        tos = self.timeouts(side)
        if tos <= 0:
            return 9.0
        prof = self.staff[side]
        if self.overtime():
            left = float(self.state.time_remaining)
            span = self.cfg["overtime_seconds"]
            per_half = float(tos)
            horizon = clip(left / span)
        else:
            left = self.game_seconds_left()
            half = self.cfg["quarter_seconds"] * 2.0
            # What she has left, spread over the halves still to play.
            per_half = tos / max(0.5, left / half)
            # Only in the last quarter does the value run out with the clock.
            horizon = clip(left / self.cfg["quarter_seconds"]) if self.state.quarter >= 4 else 1.0
        late_need = 1.0
        if self.state.quarter >= 4 or self.overtime():
            # Keep timeouts for the finish, until it arrives.
            late_need = 1.0 + 0.6 * clip((left - 120.0) / 480.0)
        value = (0.03 + 0.12 / max(0.5, per_half)) * horizon * late_need
        if not self.overtime() and self.state.quarter < 4:
            # Six timeouts last the whole game: one spent before the 4th
            # quarter is one fewer for the finish, when a clock stop can
            # decide it.  The fewer left, the more the last ones are worth.
            value += self.cfg["finish_reserve"] / tos
        value *= 0.55 + 0.9 * prof["clock"]
        if prof["hoarder"]:
            value *= 1.7
        if prof["sprinter"]:
            value *= 0.6
        if left <= 30 and (self.state.quarter >= 4 or self.overtime()):
            value *= 0.2
        return value

    def clock_value(self, side: str, has_ball: bool) -> float:
        """How much stopping a running clock is worth to this side."""
        st = self.state
        if getattr(self.engine, "_game_clock_stopped", False):
            return 0.0
        lead = self.lead(side)
        q = st.quarter
        t = st.time_remaining
        if q >= 4 and lead <= 0:
            deficit = -lead
            scores = max(1, math.ceil(deficit / self.cfg["one_score"]))
            window = 240.0 + 150.0 * (scores - 1)
            if deficit == 0:
                window = 150.0
            if t > window:
                return 0.0
            urgency = clip((window - t) / window + 0.25)
            if not has_ball:
                # Defense stops the clock only if it can still get the ball back.
                total = self.possessions_left(side)
                if deficit > 0 and total < 0.5:
                    urgency *= 0.4
            return 0.95 * urgency
        if q == 2 and has_ball and t <= 120 and self.current_objective(side) == "hurry_up":
            return 0.55 * clip((120 - t) / 120 + 0.2)
        if q == 2 and not has_ball and t <= 90 and lead <= 3:
            # Save time for one more shot before the half.
            return 0.25 * clip((90 - t) / 90 + 0.2)
        return 0.0

    def timeout_requests(self) -> List[dict]:
        """Every timeout the two staffs would like right now, with what each
        would gain. Coordinators and the S&C coach ask; the head coach
        weighs each against keeping the timeout."""
        eng = self.engine
        st = self.state
        off = st.possession
        de = self.other(off)
        q, t = st.quarter, st.time_remaining
        reqs: List[dict] = []
        late_crunch = q >= 4 and t < 180

        # Defensive coordinator: momentum stop after scores in a row.
        streak = (getattr(eng, "_consecutive_opponent_scores", {}) or {}).get(de, 0)
        if streak >= 2:
            gain = 0.09 + 0.05 * min(3, streak - 1)
            if late_crunch:
                gain *= 0.25
            reqs.append({"side": de, "category": "momentum_stop", "gain": gain})

        # Offensive coordinator: scheme reset after a sack or a run of bad
        # plays; personnel regrouping when the drive stalls.
        last_yards = getattr(eng, "_last_play_yards", 0) or 0
        bad = getattr(eng, "_drive_consecutive_negative", 0) or 0
        gain = 0.0
        if last_yards <= -5:
            gain = 0.13
        elif bad >= 2:
            gain = 0.07 + 0.04 * min(3, bad - 1)
        if gain:
            if late_crunch and self.lead(off) > 0:
                gain *= 0.2
            reqs.append({"side": off, "category": "scheme_reset", "gain": gain})
        if eng.drive_play_count >= 4 and (getattr(eng, "_drive_yards", 0) or 0) <= 3:
            reqs.append({"side": off, "category": "personnel_regrouping",
                         "gain": 0.06 * (0.3 if late_crunch else 1.0)})

        # Head coach: clock.
        for side, cat, has_ball in ((de, "strategic_clock_stop", False),
                                    (off, "offensive_clock_stop", True)):
            gain = self.clock_value(side, has_ball)
            if gain > 0:
                reqs.append({"side": side, "category": cat, "gain": gain})

        # Special teams: ice the kicker in a close game.
        if st.down >= 5 and st.kick_mode:
            gain = 0.07 * (1.6 if abs(self.lead(off)) <= 5 else 1.0)
            if q >= 4 and t <= 180:
                gain *= 1.5
            reqs.append({"side": de, "category": "icing_the_kicker", "gain": gain})

        # S&C coach: recovery when starters are gassed (not in the crunch).
        if q <= 3 or (q == 4 and t > 300):
            heat = (getattr(eng, "weather_info", {}) or {}).get("heat_factor", 0.0)
            for side in (off, de):
                team = eng.home_team if side == "home" else eng.away_team
                gassed = sum(1 for p in self._on_field(team, side == off) if p.game_energy < 40)
                if gassed >= 3:
                    prof = self.staff[side]
                    gain = (0.04 + 0.015 * (gassed - 3)) * (0.7 + 0.6 * prof["sc_judgment"])
                    if heat >= 0.5:
                        gain *= 1.5
                    reqs.append({"side": side, "category": "fresh_legs", "gain": gain})
        return reqs

    def _on_field(self, team, offense: bool):
        """The players this team has on the field (13 a side), or its first
        players when the engine cannot say."""
        eng = self.engine
        try:
            unavailable = eng._unavailable_in_game(team)
            lineup = eng._lineup(team, unavailable, "offense" if offense else "defense")
            players = [p for p, _role in lineup]
            if players:
                return players
        except Exception:
            pass
        try:
            from .thirteen import PLAYERS_PER_SIDE
        except Exception:
            PLAYERS_PER_SIDE = 13
        return list(team.players[:PLAYERS_PER_SIDE])

    def choose_timeout(self) -> Optional[dict]:
        """The head coaches weigh the requests; at most one timeout."""
        best = None
        for req in self.timeout_requests():
            side = req["side"]
            if self.timeouts(side) <= 0:
                continue
            prof = self.staff[side]
            noise = self.rng[side].gauss(0.0, self.cfg["timeout_noise"] * (1.3 - prof["clock"]))
            net = req["gain"] - self.reserve_value(side) + noise
            if net <= 0:
                continue
            req = dict(req, net=net)
            if best is None or net > best["net"]:
                best = req
        if best is None:
            return None
        p = min(self.cfg["timeout_call_cap"], self.cfg["timeout_call_scale"] * best["net"])
        if self.rng[best["side"]].random() >= p:
            return None
        self._count(best["side"], "timeout:" + best["category"])
        self.note("timeout", best["side"], category=best["category"], net=round(best["net"], 3))
        return best

    def after_timeout(self, side: str, category: str):
        """A timeout buys an adjustment, not just a rest."""
        eng = self.engine
        if category in ("scheme_reset", "personnel_regrouping"):
            recent = [p for p in eng.play_log[-6:]
                      if getattr(p, "possession", None) == side
                      and p.play_type not in ("penalty", "kneel", "punt")]
            worst = {}
            for p in recent:
                worst[p.play_family] = worst.get(p.play_family, 0) + (p.yards_gained or 0)
            avoid = min(worst, key=worst.get) if worst else None
            if avoid is not None and worst[avoid] > 2:
                avoid = None
            sack = bool(recent) and (recent[-1].yards_gained or 0) <= -5 and recent[-1].play_type == "kick_pass"
            self.resets[side] = {"avoid": avoid, "after_sack": sack, "plays": self.cfg["reset_plays"]}
            eng._drive_consecutive_negative = 0
            self.note("adjustment", side, category=category, avoid=avoid, after_sack=sack)
        elif category == "momentum_stop":
            # The DC uses the stoppage to catch up to what has been beating her.
            eng._catch_up_adjustment(side)
            self.note("adjustment", side, category=category)

    # ── kicking and late downs ──
    def kick_futile(self, side: str, points: float) -> bool:
        """A kick that cannot tie or win when no possession is left after it."""
        st = self.state
        if st.quarter < 4:
            return False
        deficit = -self.lead(side)
        if deficit <= points:
            return False
        total = self.possessions_left(side, noisy=True)
        own, _ = self.split_possessions(total, True, side)
        return own == 0

    def clock_forces_kick(self, side: str) -> bool:
        """On 4th or 5th down late in a half: will the clock run out before
        6th down comes? Then the kick has to go now."""
        st = self.state
        if st.quarter not in (2, 4) and st.quarter <= 4:
            return False
        downs_left = 6 - st.down
        tos = self.timeouts(side)
        per_snap = 7.0 if getattr(self.engine, "_game_clock_stopped", False) else 20.0
        need = per_snap * downs_left - 12.0 * min(tos, downs_left)
        prof = self.staff[side]
        need *= 1.0 + self.rng[side].gauss(0.0, 0.2 * (1.0 - prof["clock"]))
        return st.time_remaining <= max(6.0, need)

    def late_weight(self, side: str) -> float:
        if self.state.quarter < 4:
            return 0.0
        total = self.possessions_left(side)
        return clip((self.cfg["late_possessions"] - total) / self.cfg["late_possessions"])

    def sixth_down(self, values: Dict, ctx: Dict):
        """The head coach's 6th down call.

        `values` holds the engine's points value for each option (None for
        going for it). Late in a game she also weighs what each option does
        to the chance to win: points to tie or win, possessions left, the
        clock, and the other team's Delta restart after a score. The OC and
        STC estimates carry errors sized by their experience; the head
        coach's judgment and composure size her own.
        """
        side = self.state.possession
        prof = self.staff[side]
        rng = self.rng[side]
        fp, ytg = ctx["fp"], ctx["ytg"]
        lead = self.lead(side)
        # Recommendations.
        p_go = clip(ctx["p_go"] + rng.gauss(0, 0.07 * (1.0 - prof["oc_quality"])), 0.02, 0.97)
        kicks = {}
        for kick, p in ctx.get("kicks", {}).items():
            kicks[kick] = clip(p + rng.gauss(0, 0.07 * (1.0 - prof["stc_quality"])), 0.0, 0.99)
        w = self.late_weight(side)
        scored = dict(values)
        detail = {}
        if w > 0:
            total = max(0.0, self.possessions_left(side) - 0.5)
            own, opp = self.split_possessions(total, True, side)
            base = ctx.get("baseline", 20)
            later_own = [base] * own
            later_opp = [base] * max(0, opp - 1)

            def wc(new_lead, opp_start, keep_ball_at=None):
                own_starts = ([keep_ball_at] if keep_ball_at is not None else []) + later_own
                return win_chance(new_lead, own_starts, [opp_start] + later_opp)

            go_wc = (p_go * wc(lead, base, keep_ball_at=min(95, fp + ytg + 3))
                     + (1 - p_go) * wc(lead, max(1, 100 - fp)))
            win = {None: go_wc}
            for kick, p in kicks.items():
                pts = 5 if kick.value == "drop_kick" else 3
                from .game_engine import ViperballEngine
                restart = ViperballEngine._delta_spot(-(lead + pts))
                win[kick] = p * wc(lead + pts, restart) + (1 - p) * wc(lead, 20)
            if "punt_spot" in ctx and ctx.get("punt_spot") is not None and None in values:
                for k in values:
                    if k is not None and k not in win:
                        win[k] = wc(lead, ctx["punt_spot"])
            for k in scored:
                if k in win:
                    scored[k] = (1 - w) * scored[k] + w * self.cfg["win_points"] * win[k]
            detail["win"] = {("go" if k is None else k.value): round(v, 3) for k, v in win.items()}
        # Her own leanings: risk tolerance and a taste for late downs.
        if None in scored:
            scored[None] += 0.5 * (prof["risk"] - 0.5) + 0.5 * (prof["late_down_aggression"] - 0.5)
        pressure = w if w > 0 else (0.5 if self.state.quarter == 4 else 0.0)
        sd = 0.20 + 0.35 * (1.0 - prof["game_management"]) + 0.35 * pressure * (1.0 - prof["composure"])
        noisy = {k: v + rng.gauss(0, sd) for k, v in scored.items()}
        choice = max(noisy, key=noisy.get)
        oc_rec = None if (p_go >= 0.40 or not kicks) else "kick"
        stc_rec = max(kicks, key=kicks.get).value if kicks else None
        self._count(side, "sixth:" + ("go" if choice is None else choice.value))
        self.note("sixth_down", side, choice=("go" if choice is None else choice.value),
                  oc=("go" if oc_rec is None else oc_rec), stc=stc_rec, late_weight=round(w, 2),
                  **detail)
        return choice

    # ── challenges ──
    def challenge_leverage(self, side: str) -> float:
        """How much this ruling matters, against keeping the challenge."""
        st = self.state
        left = st.home_challenges if side == "home" else st.away_challenges
        close = abs(self.lead(side)) <= self.cfg["one_score"]
        late = st.quarter >= 4 or (st.quarter == 2 and st.time_remaining <= 120)
        lev = 1.0 + (0.5 if close else 0.0) + (0.4 if late and close else 0.0)
        if left == 1 and st.quarter <= 2:
            lev *= 0.6 + 0.3 * (1.0 - self.staff[side]["game_management"])
        return lev

    # ── tactical adaptation ──
    def adaptation_scale(self, def_side: str) -> float:
        prof = self.staff[def_side]
        hc_lean = prof["adaptability"] - prof["stubbornness"]
        return clip((0.8 + 0.45 * prof["dc_quality"]) * (1.0 + 0.25 * hc_lean), 0.6, 1.5)

    def pressure_correction(self, def_side: str, log) -> float:
        """Back off a pressure call that is not getting home."""
        eng = self.engine
        lean = (getattr(eng, "_pass_adjust", {}) or {}).get(def_side, 0.0)
        recent = log[-8:]
        if lean < 0.05 or len(recent) < 4:
            return 0.0
        sacks = sum(1 for e in recent if e[2])
        comps = sum(1 for e in recent if e[0])
        if sacks == 0 and comps / len(recent) >= 0.55:
            sees = 0.4 + 0.6 * self.staff[def_side]["dc_quality"]
            self._count(def_side, "pressure_backoff")
            return -0.35 * sees
        return 0.0

    def note_catch(self, def_side: str, receiver: str, yards: float):
        row = self.receivers[def_side].setdefault(receiver, [0, 0.0])
        row[0] += 1
        row[1] += yards

    def coverage_focus(self, def_side: str) -> Optional[str]:
        """The receiver the defense has an extra defender on, from the
        coordinator's own monitor (engine/game_engine.py, _cover_focus). That
        monitor is the one coverage system; this only reads it."""
        name, strength = (getattr(self.engine, "_cover_focus", {}) or {}).get(def_side, (None, 0.0))
        return name if name and strength >= 0.05 else None

    def receiver_lean(self, off_side: str, receivers, weights):
        """The OC feeds the receiver who keeps winning, unless the defense
        has an extra defender on her."""
        rows = self.receivers[self.other(off_side)]
        covered = self.coverage_focus(self.other(off_side))
        if not rows and not covered:
            return weights
        reach = 0.3 + 0.7 * self.staff[off_side]["oc_quality"]
        out = []
        for r, w in zip(receivers, weights):
            catches, yards = rows.get(r.name, (0, 0.0))
            lean = 1.0
            if catches >= 2 and yards / max(1, catches) >= 9:
                lean += 0.25 * reach
            if covered is not None and covered in (r.name, _label(r)):
                # The defense has an extra defender on her: look elsewhere.
                lean -= 0.25 * reach
            out.append(max(0.05, w * lean))
        return out

    # ── S&C and personnel ──
    def decisive(self, side: str) -> bool:
        st = self.state
        if st.quarter < 4:
            return False
        if abs(self.lead(side)) > self.cfg["decisive_margin"]:
            return False
        return st.quarter > 4 or st.time_remaining <= self.cfg["decisive_seconds"]

    def ride(self, side: str, base_ride: float) -> float:
        """How far past normal fatigue the best players stay on.

        Late in a close fourth quarter the old rule rode everyone. Now the
        S&C coach recommends riding on a decisive possession and the head
        coach approves; a good S&C coach knows how far that can go.
        """
        st = self.state
        if st.quarter < 4 or abs(self.lead(side)) > self.cfg["decisive_margin"]:
            return 0.0
        prof = self.staff[side]
        if self.decisive(side):
            approve = 0.8 + 0.4 * prof["risk"]
            return base_ride * (0.7 + 0.6 * prof["sc_judgment"]) * approve
        return base_ride * 0.5

    def line_preference(self, side: str, group: str, staff_pref: float) -> float:
        """Routine line and two way rotations belong to the S&C coach.

        A preference above zero rests players sooner. A sharp S&C coach
        rests linemen before they fade; the head coach's and coordinator's
        own taste still counts a little.
        """
        if group not in LINE_GROUPS:
            return staff_pref
        prof = self.staff[side]
        sc = clip(2.2 * (prof["sc_judgment"] - 0.45), -1.0, 1.0)
        return clip(0.3 * staff_pref + 0.7 * sc, -1.0, 1.0)

    def seagull_line_scale(self, side: str, line_scale: float) -> float:
        """The S&C coach's view of how hard the Seagulls can work on the line."""
        prof = self.staff[side]
        return round(line_scale * (0.92 + 0.16 * prof["sc_line"]), 3)

    # ── report ──
    def diagnostics(self) -> Dict:
        return {
            "objective_counts": {s: dict(c) for s, c in self.objective_counts.items()},
            "objective_changes": {s: list(c) for s, c in self.objective_changes.items()},
            "decisions": {s: dict(c) for s, c in self.counts.items()},
            "coverage_focus": {s: self.coverage_focus(s) for s in ("home", "away")},
            "log": list(self.log),
        }
