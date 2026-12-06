"""Persistent four-unit Delta special teams scheme books.

The possessing team's latched Delta bucket decides the assignment. The caller
owns score_diff; field_position always belongs to the offense. Installed
schemes prefer executable packages; the ordinary OC/DC call remains available.
"""
from dataclasses import dataclass
from .stable_hash import stable_hash

PPO, PPD, PKO, PKD = "ppo", "ppd", "pko", "pkd"
FAMILIES = (PPO, PPD, PKO, PKD)
HUNT_MARGIN_GATE = 5
DEFAULTS = {"ppo": "ppo_five_nine", "ppd": "ppd_territorial_lock",
            "pko": "pko_escape", "pkd": "pkd_range_denial"}


@dataclass(frozen=True)
class Scheme:
    sid: str
    label: str
    primary: str
    supporting: tuple
    identity: str

    @property
    def family(self):
        return self.sid.split("_", 1)[0]

    @property
    def packages(self):
        return (self.primary,) + self.supporting


SCHEMES = (
    Scheme("ppo_umbrella", "Umbrella", "pp_umbrella", ("pp_five_nine", "pp_advantage_entry", "pp_second_shot"), "Create clean snap kick looks; trade touchdown volume for fives."),
    Scheme("ppo_overload", "Overload", "pp_overload", ("pp_double_threat", "pp_advantage_entry", "pp_rapid_finish"), "Concentrate skill threats; concede exchange and pressure risk."),
    Scheme("ppo_five_nine", "Five-Nine", "pp_five_nine", ("pp_umbrella", "pp_compression", "pp_advantage_entry"), "Keep five and nine credible until the decision down."),
    Scheme("ppo_compression", "Compression", "pp_compression", ("pp_advantage_entry", "pp_overload", "pp_five_nine"), "Advance inside and finish close; spend downs and clock."),
    Scheme("ppo_crossfire", "Crossfire", "pp_double_threat", ("pp_overload", "pp_five_nine", "pp_second_shot"), "Use two credible live kickers; alternate the kicking threat."),
    Scheme("ppo_second_wave", "Second Wave", "pp_second_shot", ("pp_umbrella", "pp_five_nine", "pp_advantage_entry"), "Reassess after a retained miss; risk exhausting downs."),
    Scheme("ppo_quick_strike", "Quick Strike", "pp_rapid_finish", ("pp_overload", "pp_double_threat", "pp_advantage_entry"), "Front-load explosive advancement; accept variance."),
    Scheme("ppo_squeeze", "Squeeze", "pp_advantage_entry", ("pp_compression", "pp_five_nine"), "Bank series before committing to scoring; slow under clock pressure."),
    Scheme("ppd_safety_hunt", "Safety Hunt", "ppd_collapse_interior", ("ppd_deny_twenty", "ppd_sideline_force"), "Compress the goal line; concede perimeter escape."),
    Scheme("ppd_full_press", "Full Press", "ppd_contest_exits", ("ppd_sideline_force", "ppd_deny_twenty"), "Contest release and early exits; concede deep space."),
    Scheme("ppd_boundary_trap", "Boundary Trap", "ppd_sideline_force", ("ppd_show_and_drop", "ppd_deny_twenty"), "Deny the perimeter; concede the interior."),
    Scheme("ppd_bell_hunt", "Bell Hunt", "ppd_strip_exchange", ("ppd_contest_exits", "ppd_deny_twenty"), "Contest loose-ball exchanges; concede ordinary tackles."),
    Scheme("ppd_territorial_lock", "Territorial Lock", "ppd_deny_twenty", ("ppd_sideline_force", "ppd_show_and_drop", "ppd_concede_and_tackle"), "Deny twenty and force a poor exit; accept small gains."),
    Scheme("ppd_false_pressure", "False Pressure", "ppd_show_and_drop", ("ppd_deny_twenty", "ppd_sideline_force"), "Hold coverage against quick outlets; concede power runs."),
    Scheme("ppd_clock_drain", "Clock Drain", "ppd_concede_and_tackle", ("ppd_deny_twenty", "ppd_sideline_force"), "Limit explosives while the clock runs; concede short gains."),
    Scheme("pko_escape", "Escape", "pko_escape", ("pko_secure_twenty", "pko_territory_exit"), "Clear the immediate goal-line danger before advancing."),
    Scheme("pko_secure_twenty", "Secure Twenty", "pko_secure_twenty", ("pko_escape", "pko_fortress_protect", "pko_territory_exit"), "Prioritize a fresh series; limit explosive attempts."),
    Scheme("pko_territory_exit", "Territory Exit", "pko_territory_exit", ("pko_escape", "pko_secure_twenty", "pko_short_circuit_kicks"), "Preserve territory when advancing stalls; accept a scoreless drive."),
    Scheme("pko_counterpunch", "Counterpunch", "pko_counterpunch", ("pko_reversal_counter", "pko_breakout_edge", "pko_short_circuit_kicks"), "Attack pressure concessions; vulnerable to disciplined coverage."),
    Scheme("pko_short_circuit", "Short Circuit", "pko_short_circuit_kicks", ("pko_escape", "pko_secure_twenty"), "Quick release and short carries; cap explosive ceiling."),
    Scheme("pko_breakout", "Breakout", "pko_breakout_edge", ("pko_escape", "pko_counterpunch", "pko_secure_twenty"), "Escape with speed at the edge; risk losses against contain."),
    Scheme("pko_fortress", "Fortress", "pko_fortress_protect", ("pko_escape", "pko_secure_twenty", "pko_territory_exit"), "Protect the ball with heavy personnel; concede pace."),
    Scheme("pko_reversal", "Reversal", "pko_reversal_counter", ("pko_counterpunch", "pko_short_circuit_kicks", "pko_escape"), "Use counter and Viper motion against pursuit; concede to patient fronts."),
    Scheme("pkd_compact_box", "Compact Box", "pk_compact_box", ("pk_goal_line_wall", "pk_range_denial"), "Deny the interior; concede perimeter."),
    Scheme("pkd_kicker_diamond", "Kicker Diamond", "pk_kicker_diamond", ("pk_late_down_surge", "pk_range_denial"), "Disrupt the release; concede runs."),
    Scheme("pkd_side_lock", "Side Lock", "pk_side_lock", ("pk_rotating_shell", "pk_range_denial"), "Commit against observed perimeter tendency; concede counters."),
    Scheme("pkd_rotating_shell", "Rotating Shell", "pk_rotating_shell", ("pk_side_lock", "pk_range_denial"), "Allocate coverage against kick passes; concede power."),
    Scheme("pkd_range_denial", "Range Denial", "pk_range_denial", ("pk_compact_box", "pk_rotating_shell"), "Deny comfortable snap kick range; concede short outlets."),
    Scheme("pkd_goal_line_wall", "Goal Line Wall", "pk_goal_line_wall", ("pk_compact_box", "pk_range_denial"), "Protect the goal line; concede kicking opportunities."),
    Scheme("pkd_late_surge", "Late Surge", "pk_late_down_surge", ("pk_rotating_shell", "pk_kicker_diamond"), "Hold early then increase pressure on late downs."),
    Scheme("pkd_takeaway_trap", "Takeaway Trap", "pk_takeaway_trap", ("pk_rotating_shell", "pk_side_lock"), "Contest risky exchanges; concede disciplined carries."),
    Scheme("pkd_shadow", "Shadow", "pkd_kicker_shadow", ("pk_kicker_diamond", "pk_rotating_shell", "pk_range_denial"), "Rover-led kick pressure; concede coverage elsewhere."),
    Scheme("pkd_funnel", "Funnel", "pkd_interior_funnel", ("pk_compact_box", "pk_rotating_shell"), "Steer play into the interior contest; concede kicks over it."),
    Scheme("pkd_kick_acceptance", "Kick Acceptance", "pkd_deny_nine", ("pk_goal_line_wall", "pk_range_denial"), "Deny nine late only if conceding five leaves a reachable margin."),
)
REGISTRY = {s.sid: s for s in SCHEMES}

# How much each scheme leans into risk: 1 aggressive, 0 balanced, -1
# cautious. A coach's risk tolerance and aggression tilt her toward one end.
# These are preferences, not extra roster slots or scoring modifiers.
LEAN = {
    "ppo_umbrella": -1, "ppo_overload": 1, "ppo_five_nine": 0, "ppo_compression": 0,
    "ppo_crossfire": 1, "ppo_second_wave": 0, "ppo_quick_strike": 1, "ppo_squeeze": -1,
    "ppd_safety_hunt": 1, "ppd_full_press": 1, "ppd_boundary_trap": 0, "ppd_bell_hunt": 1,
    "ppd_territorial_lock": -1, "ppd_false_pressure": 0, "ppd_clock_drain": -1,
    "pko_escape": -1, "pko_secure_twenty": -1, "pko_territory_exit": -1, "pko_counterpunch": 1,
    "pko_short_circuit": 0, "pko_breakout": 1, "pko_fortress": -1, "pko_reversal": 0,
    "pkd_compact_box": -1, "pkd_kicker_diamond": 1, "pkd_side_lock": 0, "pkd_rotating_shell": 0,
    "pkd_range_denial": -1, "pkd_goal_line_wall": -1, "pkd_late_surge": 0,
    "pkd_takeaway_trap": 1, "pkd_shadow": 1, "pkd_funnel": 0, "pkd_kick_acceptance": -1,
}
# Which Delta rating runs each unit. Power play covers the units with the
# advantage, penalty kill the units at a disadvantage.
RATING = {PPO: "power_play", PPD: "power_play", PKO: "penalty_kill", PKD: "penalty_kill"}
UNIT_LABELS = {PPO: "Power play offense", PPD: "Power play defense",
               PKO: "Penalty kill offense", PKD: "Penalty kill defense"}


def family_for(bucket, defense=False):
    return {"power_play": PKD if defense else PPO,
            "penalty_kill": PPD if defense else PKO}.get(bucket)


def _valid(family, sid):
    return isinstance(sid, str) and sid in REGISTRY and REGISTRY[sid].family == family


def schemes_in(family):
    return [s for s in SCHEMES if s.family == family]


def _id(coach):
    return getattr(coach, "coach_id", None) if coach is not None else None


def _risk(coach):
    sliders = getattr(coach, "personality_sliders", {}) or {}
    vals = [float(sliders.get(k, 50)) / 100 for k in ("risk_tolerance", "aggression")]
    return max(0.0, min(1.0, sum(vals) / len(vals)))


def preferred(coach, family):
    """The scheme a coach wants for one unit. A saved preference on her
    tactical profile wins; otherwise a stable pick over every scheme in the
    unit, tilted by her appetite for risk."""
    if coach is None:
        return DEFAULTS[family]
    try:
        from .coach_tactics import ensure_coach_tactical_profile
        saved = (ensure_coach_tactical_profile(coach).get("special_teams", {})
                 .get("delta_schemes") or {}).get(family)
    except Exception:
        saved = None
    if _valid(family, saved):
        return saved
    tilt = (_risk(coach) - 0.5) * 2
    options = schemes_in(family)
    weights = [max(0.15, 1 + 1.2 * tilt * LEAN[o.sid]) for o in options]
    roll = stable_hash(f"delta-pref-v2:{_id(coach)}:{family}") % 10000 / 10000 * sum(weights)
    for option, weight in zip(options, weights):
        roll -= weight
        if roll < 0:
            return option.sid
    return options[-1].sid


def delegation(head_coach):
    """How much the head coach leaves Delta choices to her coordinator."""
    if head_coach is None:
        return 1.0
    try:
        from .coach_tactics import ensure_coach_tactical_profile
        d = ensure_coach_tactical_profile(head_coach).get("head_coach", {}).get("delegation", .55)
    except Exception:
        d = .55
    return max(0.0, min(1.0, float(d)))


def rating(coach, family):
    if coach is None:
        return 50
    return int(getattr(coach, RATING[family], 0) or 50)


def start_proficiency(stc, family, own):
    """How well a team knows a newly installed scheme: more under a strong
    coordinator, and more again when it is her own scheme."""
    return round(30 + 0.25 * (rating(stc, family) - 25) + (10 if own else 0), 1)


def execution(book, family):
    """The coordinator's hand in running a unit: scales package familiarity,
    which sets both how reliably the package is called and how strongly it
    plays. An average coordinator is near 1.0."""
    r = (book or {}).get("ratings", {}).get(RATING[family], 69)
    return round(0.7 + 0.45 * (max(25, min(95, r)) - 25) / 70, 3)


# How far a coordinator can tilt a scheme's trade in her favor, and where
# she is even. EDGE_EVEN is about the league's average special teams
# coordinator, so an average unit plays its schemes as written; EDGE_SPAN
# is how far above or below that reaches the cap (45 and 95).
MAX_EDGE = 0.5
EDGE_EVEN = 70
EDGE_SPAN = 25


def edge(book, family):
    """The coordinator's net edge in a unit, from -0.5 to 0.5. A scheme
    is a trade: it takes something away and gives something up. A strong
    coordinator gets more of the first and gives up less of the second; a
    weak one the reverse. 70, about the league average, is even."""
    r = (book or {}).get("ratings", {}).get(RATING.get(family, "power_play"), EDGE_EVEN)
    return round(max(-MAX_EDGE, min(MAX_EDGE, MAX_EDGE * (r - EDGE_EVEN) / EDGE_SPAN)), 3)


def tilt(value, e, good_when_negative=True):
    """Lean one trade value by the edge: the side that helps the unit
    grows, the side that costs it shrinks."""
    helps = value < 0 if good_when_negative else value > 0
    return value * (1 + e) if helps else value * (1 - e)


def new_book(coach_id, preferred=None):
    """A book for one coordinator alone, used where there is no staff."""
    preferred = preferred if isinstance(preferred, dict) else {}
    picks = {}
    for f in FAMILIES:
        if _valid(f, preferred.get(f)):
            picks[f] = preferred[f]
        else:
            options = schemes_in(f)
            picks[f] = options[stable_hash(f"delta-pref-v2:{coach_id}:{f}") % len(options)].sid
    return {"version": 2, "coach_id": coach_id, "head_coach_id": None, **picks,
            "chosen_by": {f: "stc" for f in FAMILIES}, "locked": {},
            "proficiency": {f: 50.0 for f in FAMILIES}, "ratings": {}}


def choose_book(staff):
    """The four schemes a staff runs. The head coach picks each unit; the
    more she delegates, the more often her coordinator's recommendation
    wins. Stable for a given pair of coaches."""
    staff = staff or {}
    hc, stc = staff.get("head_coach"), staff.get("stc")
    share = delegation(hc) if hc is not None and hc is not stc else 1.0
    book = {"version": 2, "coach_id": _id(stc), "head_coach_id": _id(hc),
            "chosen_by": {}, "locked": {}, "proficiency": {},
            "ratings": {"power_play": rating(stc, PPO), "penalty_kill": rating(stc, PKO)}}
    for f in FAMILIES:
        stc_pick = preferred(stc, f) if stc is not None else DEFAULTS[f]
        roll = stable_hash(f"delta-blend-v1:{_id(hc)}:{_id(stc)}:{f}") % 1000 / 1000
        if hc is None or hc is stc or roll < share:
            book[f], book["chosen_by"][f] = stc_pick, "stc"
        else:
            book[f], book["chosen_by"][f] = preferred(hc, f), "head_coach"
        book["proficiency"][f] = start_proficiency(stc, f, own=book[f] == stc_pick)
    return book


def set_scheme(book, family, sid):
    """Explicit program choice. It stays until the program changes it."""
    if not _valid(family, sid):
        raise ValueError("invalid Delta scheme for " + str(family))
    book.setdefault("locked", {})[family] = True
    book.setdefault("chosen_by", {})[family] = "program"
    if book.get(family) != sid:
        book[family] = sid
        book.setdefault("proficiency", {})[family] = 35.0


def apply_program_choices(record, config):
    """Install the schemes a program picked on its setup screen. `config`
    is the team's style config; it carries one key per unit, delta_ppo,
    delta_ppd, delta_pko and delta_pkd. Missing or unknown keys change
    nothing."""
    book = (record or {}).get("delta_schemes")
    if not book or not config:
        return
    for f in FAMILIES:
        sid = config.get("delta_" + f)
        if _valid(f, sid) and (book.get(f) != sid or not (book.get("locked") or {}).get(f)):
            set_scheme(book, f, sid)


def sync_book(record, staff):
    """Keep a program's Delta book in step with its head coach and special
    teams coordinator. A new pair of coaches picks again; schemes the
    program chose itself stay, and a scheme that carries over keeps what
    the team already knows."""
    staff = staff or {}
    stc = staff.get("stc")
    if stc is None:
        return
    previous = record.get("delta_schemes")
    key = (_id(staff.get("head_coach")), _id(stc))
    if previous and (previous.get("head_coach_id"), previous.get("coach_id")) == key:
        previous["ratings"] = {"power_play": rating(stc, PPO), "penalty_kill": rating(stc, PKO)}
        return
    book = choose_book(staff)
    if previous:
        for f in FAMILIES:
            if (previous.get("locked") or {}).get(f) and _valid(f, previous.get(f)):
                book[f] = previous[f]
                book["locked"][f] = True
                book["chosen_by"][f] = "program"
            if previous.get(f) == book[f]:
                book["proficiency"][f] = max(book["proficiency"][f], proficiency(previous, f))
    record["delta_schemes"] = book


def proficiency(book, family):
    return max(0.0, min(100.0, float(book.get("proficiency", {}).get(family, 50))))


def learn(record, amount):
    """Units learn their schemes faster under a coordinator rated higher for
    that side of Delta play: from 0.4 to 1.5 times the base amount."""
    book = record.get("delta_schemes")
    if book and book.get("coach_id") in record.get("staff_ids", ()):
        for f in FAMILIES:
            r = book.get("ratings", {}).get(RATING[f], 60)
            pace = 0.4 + 1.1 * (max(25, min(95, r)) - 25) / 70
            book.setdefault("proficiency", {})[f] = min(100.0, proficiency(book, f) + amount * pace)


def scheme_for(book, family):
    if not book or family not in FAMILIES:
        return None
    sid = book.get(family, DEFAULTS[family])
    return REGISTRY[sid] if _valid(family, sid) else REGISTRY[DEFAULTS[family]]


def scheme_active(scheme, c):
    """Primary package prerequisites; supporting packages remain usable."""
    sid = scheme.sid
    fp = c.get("field_position", 20)
    diff = c.get("score_diff", 0)
    if sid == "ppo_crossfire":
        return c.get("delta_live_kickers", 0) >= 2
    if sid in ("ppo_five_nine", "ppo_second_wave"):
        return bool(set(c.get("clinic_archetypes", ())) & {"kicking_zb", "dual_threat_zb"})
    if sid == "ppo_overload":
        return c.get("clinic_skill_count", 0) >= 3
    if sid == "pko_breakout":
        return bool(c.get("delta_perimeter_speed"))
    if sid == "pkd_shadow":
        return bool(c.get("delta_rover"))
    if sid == "ppd_safety_hunt":
        return 0 <= diff <= HUNT_MARGIN_GATE and fp <= 10
    if sid == "ppd_bell_hunt":
        return 0 <= diff <= HUNT_MARGIN_GATE
    if sid == "ppd_clock_drain":
        return diff > 0 and c.get("quarter") == 4 and c.get("time_remaining", 900) <= 300
    if sid == "pkd_kick_acceptance":
        return kick_acceptance(c)
    return True


def kick_acceptance(c):
    diff = c.get("score_diff", 0)
    return (c.get("quarter") == 4 and c.get("time_remaining", 900) <= 180
            and -4 <= diff <= 5 and abs(diff - 5) <= 9)


def package_multiplier(book, family, pid, context):
    scheme = scheme_for(book, family)
    if not scheme:
        return 1.0
    if pid == scheme.primary:
        return 2.0 if scheme_active(scheme, context) else 0.0
    return 1.35 if pid in scheme.supporting else 1.0


def installed_packages(book, family, authority):
    from .playbook_catalog import get_package
    scheme = scheme_for(book, family)
    if not scheme or authority <= 0:
        return []
    familiarity = min(1.0, proficiency(book, family) / 100 * max(0.0, min(1.0, authority))
                      * execution(book, family))
    return [dict(get_package(pid), familiarity=familiarity,
                 delta_scheme_id=scheme.sid, delta_primary=pid == scheme.primary)
            for pid in scheme.packages]


def overlay_packages(existing, book, family, authority):
    """Deduplicate by ID. STC controls her own Delta packages only."""
    added = installed_packages(book, family, authority)
    if not added:
        return list(existing or [])
    ids = {p["package_id"] for p in added}
    return [p for p in existing or [] if p["package_id"] not in ids] + added


def validate():
    from . import delta_playbook as dp
    from .playbook_catalog import get_package
    # Package ID sets per family. Kept under the module name: importing
    # them bare would shadow this module's PPD family constant.
    sets = dict(zip(FAMILIES, (dp.PP, dp.PPD, dp.PKO, dp.PK)))
    counts = {f: 0 for f in FAMILIES}
    for scheme in SCHEMES:
        assert scheme.primary in sets[scheme.family], scheme.sid
        assert len(set(scheme.packages)) == len(scheme.packages), scheme.sid
        assert set(scheme.packages) <= sets[scheme.family], scheme.sid
        for pid in scheme.packages:
            assert get_package(pid)["side"] == ("defense" if scheme.family in (PPD, PKD) else "offense")
        counts[scheme.family] += 1
    assert len(REGISTRY) == len(SCHEMES)
    return counts
