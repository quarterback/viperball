"""The Twist (offense) and the Hi-Top Fade (defense).

The Twist keeps the core of the play planted and twists the point of
attack. The Zeroback shows the play to one side of the field, and the call
goes back the other way when the defense moves with the show. Four calls:

TW01 Twist Dive    a planted inside run; a defender who bites on the show
                   gets the counter cut back the other way
TW02 Twist Kick    the show turns the coverage; the kick pass goes into the
                   open grass on the far side
TW03 Twist Shot    in snap kick range, the show freezes the kick rushers
TW04 Twist Offload one lateral at most, to a support runner, when the
                   tackler commits to the Zeroback

The Hi-Top Fade has two layers. The hi-top layer stands up off the line
and contests the high ball: kick passes, long balls and snap kick lanes.
The fade layer holds its gaps and edges instead of chasing the show, which
also saves its legs. Two calls:

HT01 Hi-Top Fade   the base call on early downs against a kicking offense
HT02 Hi-Top Lid    the kick range call, a higher lid on the kick lanes

The cost is the same for both: a defense standing up off the line gives
patient downhill runs more room, most of all on short yardage.

Nothing here grants yards. A branch decides who has the ball, where it
goes and which defender is out of position; the normal contests decide the
result (engine/cross_code.py works the same way, and the engine runs these
calls through the same read).
"""

from __future__ import annotations

import random
from typing import Dict, Optional

from .cross_code import _clamp, _rating, other

# ── Offense ──
TW_DIVE_CUT = "tw_dive_cut"
TW_KICK_PASS = "tw_kick_pass"
TW_SNAP_KICK = "tw_snap_kick"
TW_OFFLOAD = "tw_offload"
OFFENSE = {TW_DIVE_CUT, TW_KICK_PASS, TW_SNAP_KICK, TW_OFFLOAD}
# Every Twist call remembers the side it showed, so the next one can show
# the other side.
REMEMBERS = set(OFFENSE)

# ── Defense ──
HT_FADE = "ht_hitop_fade"
HT_LID = "ht_hitop_lid"
DEFENSE = {HT_FADE, HT_LID}

BOOK = {**{pid: "twist" for pid in OFFENSE}, **{pid: "hitop_fade" for pid in DEFENSE}}

# Defensive postures: (alignment, blitz shift, focus families). Both calls
# stand up off the line and send fewer rushers.
POSTURES = {
    HT_FADE: ("spread", -0.05, ["kick_pass", "sweep_option", "speed_option", "lateral_spread"]),
    HT_LID: ("spread", -0.07, ["kick_pass"]),
}
# Yards each call takes away (negative) or concedes (positive) by run
# family, blended with package strength like every other package.
RUN = {
    # The fade layer holds the edges and the cutback; the box stands off
    # the line, so straight downhill runs gain more.
    HT_FADE: {"dive_option": .24, "power": .26, "draw": .14,
              "counter": -.18, "sweep_option": -.20, "speed_option": -.18,
              "lateral_spread": -.16, "viper_jet": -.12},
    # The lid stands higher still: more for the run, less for the edges.
    HT_LID: {"dive_option": .30, "power": .32, "draw": .20,
             "counter": -.10, "sweep_option": -.10, "speed_option": -.10,
             "lateral_spread": -.12, "viper_jet": -.08},
}
KICK = {
    # The hi-top layer takes the long balls; the short one underneath is open.
    HT_FADE: {"territory": -.14, "bomb": -.18, "kick_lateral": -.06, "quick_kick": .05},
    HT_LID: {"territory": -.18, "bomb": -.22, "kick_lateral": -.08, "quick_kick": .02},
}
# More interceptions of the high ball, times package strength.
INTERCEPT = {
    HT_FADE: {"bomb": .30, "territory": .25},
    HT_LID: {"bomb": .40, "territory": .30, "kick_lateral": .10},
}
# Fewer breakaways with a deep layer standing up.
EXPLOSIVE = {HT_FADE: -.20, HT_LID: -.25}
# Extra yards conceded to inside runs on short yardage (4 or fewer to go),
# where standing off the line costs the most.
SHORT_YARDAGE = {"dive_option": .12, "power": .14}
# Share of a defender's tackling drain the fade layer saves at full strength.
FADE_SAVE = 0.25
# Snap kick pressure the hi-top layer adds by containing the kick lane,
# times its standing strength. A blitz adds 0.03 for comparison.
LID_CONTAIN = {HT_FADE: 0.04, HT_LID: 0.06}
# How much the fade layer's discipline cuts the chance of biting on a show.
DISCIPLINE = 0.30

INSIDE = ("dive_option", "power", "draw")
ZB_ARCHETYPES = ("running_zb", "kicking_zb", "dual_threat_zb", "distributor_zb")


# ── Contests between actual players ──

def feint_bites(alignment: str, defender, twister, discipline: float = 0.0, rng=random) -> bool:
    """Does the defender on the show side move with the twist?

    A pressing front bites most and a front standing off the line least.
    The Zeroback's agility sells the show; the defender's awareness sees
    through it; a Hi-Top Fade call's discipline holds him in his gap.
    """
    base = {"aggressive": 0.60, "stacked": 0.50, "balanced": 0.42, "spread": 0.34}.get(alignment, 0.42)
    if twister is not None:
        base += (_rating(twister, "agility") - 70) / 150.0
    if defender is not None:
        base -= (_rating(defender, "awareness") - 70) / 200.0
    base -= DISCIPLINE * discipline
    return rng.random() < _clamp(base, 0.08, 0.85)


def freeze_rushers(twister, rushers, discipline: float = 0.0, rng=random) -> Dict:
    """Twist Shot: the Zeroback shows a carry before the kick. Do the kick
    rushers stop to play the run? Frozen rushers arrive late."""
    if not rushers:
        return {"frozen": False, "p": None}
    aw = sum(_rating(r, "awareness") for r in rushers) / len(rushers)
    p = 0.45 - (aw - 70) / 180.0 - 0.35 * discipline
    if twister is not None:
        p += (_rating(twister, "agility") - 70) / 150.0
    p = _clamp(p, 0.10, 0.80)
    return {"frozen": rng.random() < p, "p": round(p, 3)}


def frozen_pressure(pressure: float, familiarity: float) -> float:
    """Kick pressure left after a freeze, scaled by practice at the call."""
    return pressure * (1.0 - 0.55 * _clamp(familiarity, 0.0, 1.0))


# ── Offensive designs ──

def show_side(look: Dict) -> str:
    """The side the twist shows: the wide side, or the other side when the
    last Twist call already showed the wide side (twist both ways)."""
    wide = look.get("wide") or "right"
    memory = look.get("memory") or []
    if memory and memory[-1].get("lane") == wide:
        return other(wide)
    return wide


def _over(look: Dict, show: str) -> bool:
    """The defense moved with the show: the read defender bit, the show
    side is loaded, or the front is pressing."""
    return bool(look.get("bite") or (look.get("pressed") or {}).get(show, False)
                or look.get("alignment") == "aggressive")


def _dive_cut(look):
    show = look.get("show") or show_side(look)
    back = other(show)
    if _over(look, show):
        return {"branch": "counter_cut", "family": "counter", "lane": back,
                "carrier": "Halfback", "show": show}
    counts = look.get("counts") or {}
    if look.get("alignment") == "stacked" or counts.get("box", 0) >= 5:
        if look.get("ytg", 20) <= 4:
            return {"branch": "downhill", "family": "power", "show": show}
        return {"branch": "bounce", "family": "sweep_option", "lane": look.get("weak") or back,
                "show": show}
    return {"branch": "twist_dive", "family": "dive_option", "show": show}


def _kick_pass(look):
    show = look.get("show") or show_side(look)
    across = other(show)
    if _over(look, show):
        if look.get("ytg", 20) >= 12 and look.get("fp", 50) <= 60:
            return {"branch": "open_grass", "family": "kick_pass", "kick_pass": "territory",
                    "lane": across, "target": ["Slotback", "Wingback", "Viper"], "show": show}
        return {"branch": "corridor", "family": "kick_pass", "kick_pass": "quick_kick",
                "lane": across, "target": ["Slotback", "Wingback", "Viper"], "show": show}
    if look.get("blitz_seen"):
        return {"branch": "pressure_outlet", "family": "kick_pass", "kick_pass": "quick_kick",
                "target": ["Halfback", "Slotback"], "show": show}
    # The coverage did not turn: stay on the ground.
    return {"branch": "held_dive", "family": "dive_option", "show": show}


def _snap_kick(look):
    show = look.get("show") or show_side(look)
    if look.get("fp", 0) < 55:
        return {"branch": "out_of_range"}
    if look.get("blitz_seen"):
        # The rush is coming: one lateral away from it, then run.
        return {"branch": "offload_away", "family": "lateral_spread", "lane": other(show),
                "chain": ["Zeroback", "Halfback"], "show": show}
    if _over(look, show):
        return {"branch": "freeze_cut", "family": "counter", "lane": other(show), "show": show}
    # Keep the ball between the hashes and the down safe for the kick.
    return {"branch": "set_the_angle", "family": "dive_option", "carrier": "Zeroback", "show": show}


def _offload(look):
    show = look.get("show") or show_side(look)
    energy = look.get("offense_energy")
    if energy is not None and energy < 65:
        # Tired hands drop pitches; the Zeroback keeps it.
        return {"branch": "tired_keep", "family": "dive_option", "carrier": "Zeroback", "show": show}
    if look.get("commit"):
        support = look.get("support") or "Halfback"
        return {"branch": "offload", "family": "lateral_spread",
                "lane": look.get("lateral_lane") or other(show),
                "chain": ["Zeroback", support], "show": show}
    return {"branch": "keep", "family": "dive_option", "carrier": "Zeroback", "show": show}


_DESIGNS = {
    TW_DIVE_CUT: _dive_cut,
    TW_KICK_PASS: _kick_pass,
    TW_SNAP_KICK: _snap_kick,
    TW_OFFLOAD: _offload,
}


def design(pid: str, look: Dict) -> Dict:
    """The call for this snap from the look. A design with no family hands
    the snap back to the normal selector."""
    fn = _DESIGNS.get(pid)
    if fn is None:
        return {"branch": "unknown"}
    out = fn(look)
    out.setdefault("book", BOOK.get(pid))
    return out


# ── Coordinator weighting ──

_ARCHETYPE_FIT = {
    "running_zb": {TW_DIVE_CUT: 1.30, TW_OFFLOAD: 1.20, TW_KICK_PASS: 0.85, TW_SNAP_KICK: 0.80},
    "kicking_zb": {TW_SNAP_KICK: 1.40, TW_KICK_PASS: 1.20, TW_DIVE_CUT: 0.85, TW_OFFLOAD: 0.80},
    "dual_threat_zb": {TW_DIVE_CUT: 1.15, TW_KICK_PASS: 1.15, TW_SNAP_KICK: 1.15, TW_OFFLOAD: 1.05},
    "distributor_zb": {TW_KICK_PASS: 1.25, TW_OFFLOAD: 1.20, TW_DIVE_CUT: 0.90, TW_SNAP_KICK: 0.90},
    "power_viper": {TW_DIVE_CUT: 1.15},
    "receiving_viper": {TW_KICK_PASS: 1.15},
    "hybrid_viper": {TW_OFFLOAD: 1.15, TW_KICK_PASS: 1.05},
    "decoy_viper": {TW_KICK_PASS: 1.10, TW_SNAP_KICK: 1.10},
}


def zone(fp: int) -> str:
    return ("own_deep" if fp <= 10 else "red_zone" if fp >= 85
            else "kick_range" if fp >= 55 else "midfield")


def weight(pid: str, context: Dict) -> float:
    """How much the play caller likes a Twist call right now, from the
    Zeroback and Viper on the field, down and distance to the 20, field
    zone, score and both teams' legs. 1.0 for anything else."""
    if pid not in OFFENSE:
        return 1.0
    down = context.get("down", 1)
    ytg = context.get("yards_to_go", 20)
    fp = context.get("field_position", 25)
    diff = context.get("score_diff", 0)
    late = context.get("quarter", 1) >= 4
    where = zone(fp)
    # Yards a down still needed to make the 20.
    pace = ytg / max(1, 7 - down)
    w = 1.0
    if pid == TW_DIVE_CUT:
        w *= 1.25 if pace <= 4 else 0.70 if pace >= 6 else 1.0
        w *= {"own_deep": 1.20, "red_zone": 1.30}.get(where, 1.0)
    elif pid == TW_KICK_PASS:
        w *= 1.30 if pace >= 5 else 0.60 if pace <= 2.5 else 1.0
        w *= {"own_deep": 0.90, "red_zone": 0.70}.get(where, 1.0)
    elif pid == TW_SNAP_KICK:
        if where not in ("kick_range", "red_zone"):
            return 0.0
        w *= 1.30 if down in (4, 5) else 0.80
    elif pid == TW_OFFLOAD:
        w *= 1.10 if 3 <= pace <= 6 else 1.0
        w *= {"own_deep": 0.50, "red_zone": 0.90}.get(where, 1.0)
        if down == 6:
            w *= 0.70
    # Score: a team chasing late kicks to cover ground; a team ahead late
    # keeps the ball on the ground and in its hands.
    if late and diff <= -9:
        w *= {TW_KICK_PASS: 1.20, TW_DIVE_CUT: 0.80}.get(pid, 1.0)
    if late and diff >= 9:
        w *= {TW_DIVE_CUT: 1.30, TW_OFFLOAD: 0.60}.get(pid, 1.0)
    # Legs: a tired offense stops pitching; a tired defense is cut back on
    # and pitched around.
    own = context.get("offense_energy")
    opp = context.get("defense_energy")
    if own is not None and own < 70:
        w *= {TW_OFFLOAD: 0.55, TW_KICK_PASS: 0.90}.get(pid, 1.0)
    if opp is not None and opp < 75:
        w *= {TW_DIVE_CUT: 1.20, TW_OFFLOAD: 1.15}.get(pid, 1.0)
    for arche in context.get("clinic_archetypes", ()) or ():
        w *= _ARCHETYPE_FIT.get(arche, {}).get(pid, 1.0)
    # A defense that stands up off the line and holds its gaps does not
    # chase the show as often.
    if str(context.get("clinic_defense_school", "")).lower() in ("drift", "lockdown"):
        w *= 0.85
    return min(2.5, max(0.0, w))


def snap_kick_shift(tactics: Dict, context: Dict, kicker_archetype: Optional[str]) -> float:
    """Yards of stalled distance a practiced Twist Shot takes off the 4th
    and 5th down snap kick gate, for a kicker who can make it. Never
    changes kick success or legal range."""
    if kicker_archetype not in ("kicking_zb", "dual_threat_zb"):
        return 0.0
    if context.get("down") not in (4, 5) or zone(context.get("field_position", 0)) not in ("kick_range", "red_zone"):
        return 0.0
    for p in tactics.get("packages", ()):
        if p.get("package_id") == TW_SNAP_KICK:
            fam = _clamp(float(p.get("familiarity", 0.0)), 0.0, 1.0)
            authority = _clamp(float(tactics.get("authority", 1.0)), 0.0, 1.0)
            return min(2.0, 1.5 * fam * authority)
    return 0.0


def install_bonus(pid: str, family: str) -> float:
    """Extra installation preference for the Twist Shot. Its normal snaps
    are planted runs, so its play family tags alone rank it below the Twist
    Dive for every coach; what it is for is the snap kick. A school that
    goes to kick mode readily (Six Shooter, Boot Raid) wants it most, a
    touchdown first school (Ground Control) least."""
    if pid != TW_SNAP_KICK:
        return 0.0
    from .game_engine import OFFENSE_STYLES
    return round(0.30 * float(OFFENSE_STYLES.get(family, {}).get("kick_mode_aggression", 0.5)), 3)


# ── Defensive triggers and tables ──

def eligibility(package_id: str, tags, context: Dict) -> Optional[float]:
    """1.0 primary, .45 secondary, 0 not now, None when not a Hi-Top call."""
    if package_id not in DEFENSE:
        return None
    down = context.get("down", 1)
    fp = context.get("field_position", 25)
    kick = context.get("recent_kick_rate", 0.0)
    deep = context.get("recent_deep_rate", 0.0)
    energy = context.get("defense_energy")
    tired = energy is not None and energy < 70
    if package_id == HT_FADE:
        if down <= 3 and (kick >= .30 or deep >= .20 or tired):
            return 1.0
        return .45 if kick >= .20 or (energy is not None and energy < 78) else 0.0
    # The lid: snap kick range on the later downs, where the high ball and
    # the kick lane are the threat.
    if fp >= 55 and down >= 3:
        return 1.0
    return .45 if fp >= 45 and (down >= 3 or kick >= .30) else 0.0


def hitop_deltas(package_id: str, context: Dict):
    """This snap's run and kick tables. On short yardage a defense standing
    off the line gives up more to a patient downhill run."""
    run = dict(RUN.get(package_id, {}))
    kick = dict(KICK.get(package_id, {}))
    if context.get("yards_to_go", 20) <= 4:
        for fam, extra in SHORT_YARDAGE.items():
            run[fam] = round(run.get(fam, 0.0) + extra, 3)
    return run, kick


def fade_drain(drain: float, strength: float) -> float:
    """A tackler's energy drain when the fade layer does not chase."""
    return drain * (1.0 - FADE_SAVE * _clamp(strength, 0.0, 1.0))


def intercept_factor(package_id: str, subfamily: str, strength: float) -> float:
    return 1.0 + INTERCEPT.get(package_id, {}).get(subfamily, 0.0) * _clamp(strength, 0.0, 1.0)
