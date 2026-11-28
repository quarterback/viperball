"""Defensive personnel and four new defensive schemes.

Every Viperball defense used to field the same eleven: five linemen, four
defensive backs from the midfield line and two Keepers. The schools and the
alignments changed where those players stood, never who they were. This
module adds personnel: at a dead ball the defensive coordinator can change
how many of each group are on the field, the way football's nickel and dime
do. Substitution is unlimited at any time (rules section 13), so a change at
a dead ball is legal; it does give the officials a change to watch, and a
team still changing on the fly after a live turnover plays its base group.

Personnel (linemen / backs / Keepers):

    base         5 / 4 / 2   today's front
    nickel       4 / 5 / 2   the whole midfield line defends; one lineman sits
    dime         3 / 6 / 2   the whole line plus a sixth back (a Seagull if
                             one is listed, otherwise the best fit)
    goal_line    6 / 3 / 2   three midfielders; also a kick rush front
    three_four   3 / 6 / 2   dime numbers, but two backs stand on the edges
                             and rush or drop at the snap
    single_high  5 / 5 / 1   one Keeper; the other spot goes to a fifth back
    prevent      4 / 4 / 3   three Keepers for a late lead

What the numbers change is already in the engine: the box size comes from
the number of linemen (field_width), rushers and coverage are drawn from
the players on the field, Keepers field the deep ball. Two small effects are
new: an inside run gains a little more against a box lighter than the base
front's and less against a heavier one, and a kick pass is a little harder
to complete against more cover players and easier against fewer, with the
Keepers deciding the deep ball.

Schemes (catalog packages, called per snap like any defensive package):

    ds_pack_line      Pack Line, from Tony Bennett's Virginia basketball
                      teams: pack inside a depth line and give up the long
                      snap kick. Gains that cross into the pack are cut
                      short and nobody rushes the kicker.
    ds_monster        Monster, the old college rover: one defender, a
                      Seagull if listed, plays the wide side every snap.
    ds_triangle_two   Triangle and two, from basketball: mark the Viper and
                      the Zeroback, zone everywhere else. A jersey report
                      forces a new match at the dead ball, and a slow
                      coordinator gets caught.
    ds_blanket        Blanket, from the Tyrone and Donegal Gaelic football
                      teams, built with a heavy box: six or more in the box,
                      depth from the Keepers, and a counterattack off
                      turnovers.
"""

from __future__ import annotations

from typing import Dict, Optional, Tuple

BASE = "base"
PERSONNEL: Dict[str, Dict] = {
    "base": {"line": 5, "backs": 4, "keepers": 2, "label": "Base"},
    "nickel": {"line": 4, "backs": 5, "keepers": 2, "label": "Nickel"},
    "dime": {"line": 3, "backs": 6, "keepers": 2, "label": "Dime"},
    "goal_line": {"line": 6, "backs": 3, "keepers": 2, "label": "Goal line"},
    "three_four": {"line": 3, "backs": 6, "keepers": 2, "label": "3 4", "edge_backs": 2},
    "single_high": {"line": 5, "backs": 5, "keepers": 1, "label": "Single high"},
    "prevent": {"line": 4, "backs": 4, "keepers": 3, "label": "Prevent"},
}
BASE_LINE = 5
BASE_COVER = 6          # backs plus Keepers in the base group
COVER_EFFECT = 0.035    # kick pass completion per cover player above or below base
DEEP_EFFECT = 0.06      # deep kick completion per Keeper above or below two
BOX_EFFECT = 0.10       # inside run yards per box defender above or below base

# Offenses that live on laterals and kick passes, and those that kick deep.
LATERAL_KICK_STYLES = {"lateral_spread", "chain_gang", "east_coast", "mismatch", "ghost",
                       "slick_n_slide", "boot_raid", "six_shooter"}
DIME_STYLES = {"lateral_spread", "chain_gang"}
DEEP_STYLES = {"boot_raid", "six_shooter"}


def counts(name: Optional[str]) -> Tuple[int, int, int]:
    p = PERSONNEL.get(name or BASE, PERSONNEL[BASE])
    return p["line"], p["backs"], p["keepers"]


def situation(ctx: Dict) -> Tuple[str, str]:
    """The personnel group this situation calls for and why.

    ctx: down, ytg, fp (the offense's field position), quarter,
    time_remaining, lead (the defense's lead), offense_style, recent rates
    (recent_lateral_rate, recent_kick_rate, recent_deep_rate,
    recent_inside_rate), kick_distance (the snap kick a 5th down would be),
    pressure (the coordinator's pressure lean, 0 to 1)."""
    down, ytg, fp = ctx.get("down", 1), ctx.get("ytg", 20), ctx.get("fp", 25)
    q, t, lead = ctx.get("quarter", 1), ctx.get("time_remaining", 900), ctx.get("lead", 0)
    style = ctx.get("offense_style", "")
    pressure = ctx.get("pressure", 0.5)
    if q == 4 and 0 < lead <= 18 and (t <= 300 or (style in DEEP_STYLES and t <= 480)):
        return "prevent", "late_lead"
    if down >= 5 and ytg <= 3:
        return "goal_line", "short_late_down"
    if fp >= 92 and ytg <= 8:
        return "goal_line", "own_goal_line"
    if down == 5 and ctx.get("kick_distance", 99) <= 40 and pressure >= 0.6:
        return "goal_line", "kick_rush"
    if down >= 5 and ytg >= 12:
        return ("three_four", "long_late_down_pressure") if pressure >= 0.6 else ("dime", "long_late_down")
    if style in DIME_STYLES and down <= 4:
        return ("three_four", "lateral_offense_pressure") if pressure >= 0.65 else ("dime", "lateral_offense")
    early_spread = ctx.get("recent_lateral_rate", 0.0) + ctx.get("recent_kick_rate", 0.0)
    if down <= 2 and (style in LATERAL_KICK_STYLES or early_spread >= 0.45):
        return "nickel", "early_down_spread"
    if ctx.get("recent_deep_rate", 0.0) < 0.06 and ctx.get("recent_inside_rate", 0.0) >= 0.45:
        return "single_high", "no_deep_threat"
    return BASE, "base"


def use_chance(tactics: Dict) -> float:
    """How often this coordinator actually changes personnel when the
    situation calls for it. Adaptable coordinators substitute; stubborn
    ones keep their base group on the field."""
    adapt = float(tactics.get("adaptability", 0.5))
    stub = float(tactics.get("stubbornness", 0.5))
    auth = float(tactics.get("authority", 1.0))
    return max(0.15, min(0.95, (0.35 + 0.50 * adapt - 0.25 * stub) * (0.6 + 0.4 * auth)))


def offense_response(name: Optional[str]) -> Dict[str, float]:
    """What a play caller leans toward when he sees this personnel. The
    3 4 shows the dime's numbers, so the offense answers it like the dime."""
    if name in ("dime", "nickel", "three_four"):
        light = 1.0 if name != "nickel" else 0.5
        return {"dive_option": .08 * light, "power": .08 * light, "draw": .06 * light}
    if name == "goal_line":
        return {"kick_pass": .08, "lateral_spread": .05, "sweep_option": .05, "power": -.06}
    if name == "prevent":
        return {"dive_option": .06, "power": .06, "lateral_spread": .04}
    if name == "single_high":
        return {"kick_pass": .06}
    return {}


def coverage_factor(name: Optional[str], subfamily: str, edge_rush: bool = False) -> float:
    """Kick pass completion multiplier from the cover players on the field."""
    line, backs, keepers = counts(name)
    cover = backs + keepers
    if name == "three_four" and edge_rush:
        cover -= PERSONNEL["three_four"]["edge_backs"]
    f = 1.0 - COVER_EFFECT * (cover - BASE_COVER)
    if subfamily in ("bomb", "territory"):
        f *= 1.0 - DEEP_EFFECT * (keepers - 2)
    return max(0.75, min(1.15, f))


def snap_kick_pressure(name: Optional[str]) -> float:
    """Extra snap kick pressure from linemen above or below the base five."""
    line, _b, _k = counts(name)
    return 0.015 * (line - BASE_LINE)


# ── Schemes ──
PACK_LINE = "ds_pack_line"
MONSTER = "ds_monster"
TRIANGLE_TWO = "ds_triangle_two"
BLANKET = "ds_blanket"
SCHEMES = {PACK_LINE, MONSTER, TRIANGLE_TWO, BLANKET}

PACK_LINE_FP = 70        # the offense's field position of the depth line: the defense's 30
PACK_LINE_CUT = 0.40     # share of a gain past the line taken away at full practice
BLANKET_BOX = 6
BLANKET_RETURN = 0.25    # longer returns on the Blanket team's own takeaways

POSTURES = {
    PACK_LINE: ("balanced", -0.08, ["dive_option", "power", "lateral_spread"]),
    MONSTER: ("balanced", 0.0, ["sweep_option", "speed_option", "viper_jet"]),
    TRIANGLE_TWO: ("balanced", 0.0, ["kick_pass", "viper_jet"]),
    BLANKET: ("stacked", -0.10, ["dive_option", "power", "draw"]),
}
RUN = {
    # The pack takes the middle and the short lateral away.
    PACK_LINE: {"dive_option": -.12, "power": -.10, "lateral_spread": -.10, "sweep_option": .06},
    # The field side is covered; the backside is a man shorter.
    MONSTER: {"counter": .10},
    # Two defenders marking leave the zone a man short inside.
    TRIANGLE_TWO: {"dive_option": .08, "power": .08},
    # The heavy box is in field_width's numbers; short laterals beat the drop.
    BLANKET: {"lateral_spread": .08},
}
KICK = {
    PACK_LINE: {"quick_kick": -.08, "kick_lateral": -.06},
    MONSTER: {"territory": -.04},
    TRIANGLE_TWO: {"quick_kick": .03},
    BLANKET: {"bomb": -.15, "territory": -.12, "quick_kick": .08},
}


def scheme_eligibility(package_id: str, tags, context: Dict) -> Optional[float]:
    """Trigger for each scheme: 1.0 primary, .45 secondary, 0 none.
    None when the package is not one of these."""
    if package_id not in SCHEMES:
        return None
    fp = context.get("field_position", 25)
    if package_id == PACK_LINE:
        if 52 <= fp <= PACK_LINE_FP - 2:
            return 1.0
        return .45 if 45 <= fp <= PACK_LINE_FP + 4 else 0.0
    if package_id == MONSTER:
        if context.get("at_hash") and "early_down" in set(tags):
            return 1.0
        return .45 if context.get("at_hash") else 0.0
    if package_id == TRIANGLE_TWO:
        star = context.get("recent_star_rate", 0.0)
        return 1.0 if star >= .45 else (.45 if star >= .30 else 0.0)
    if package_id == BLANKET:
        lead = context.get("score_diff", 0)
        if context.get("quarter", 1) >= 3 and lead >= 1:
            return 1.0
        return .45 if context.get("recent_deep_rate", 0.0) >= .15 else 0.0
    return 0.0


def pack_line_cut(fp_start: int, yards: int, strength: float) -> int:
    """Pack Line: a gain that runs into the pack loses part of what it
    gains past the line."""
    if yards <= 0 or strength <= 0:
        return yards
    end = fp_start + yards
    if end <= PACK_LINE_FP or fp_start >= PACK_LINE_FP:
        return yards
    past = end - PACK_LINE_FP
    return yards - int(round(past * PACK_LINE_CUT * strength))


def slow_to_rematch(instincts: float, rng) -> bool:
    """Triangle and two: after a jersey report the coordinator has to make
    the new match at the dead ball. A slow one gets caught."""
    return rng.random() < max(0.05, min(0.65, 0.55 - 0.45 * instincts))
