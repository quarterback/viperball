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

# These are preferences, not extra roster slots or scoring modifiers.
PHILOSOPHIES = (
    ("ppo_squeeze", "ppd_territorial_lock", "pko_territory_exit", "pkd_range_denial"),
    ("ppo_quick_strike", "ppd_full_press", "pko_counterpunch", "pkd_takeaway_trap"),
    ("ppo_crossfire", "ppd_false_pressure", "pko_short_circuit", "pkd_kicker_diamond"),
    ("ppo_compression", "ppd_safety_hunt", "pko_fortress", "pkd_compact_box"),
    ("ppo_second_wave", "ppd_clock_drain", "pko_secure_twenty", "pkd_rotating_shell"),
    ("ppo_overload", "ppd_boundary_trap", "pko_reversal", "pkd_shadow"),
    ("ppo_umbrella", "ppd_bell_hunt", "pko_breakout", "pkd_late_surge"),
    ("ppo_five_nine", "ppd_territorial_lock", "pko_escape", "pkd_goal_line_wall"),
)


def family_for(bucket, defense=False):
    return {"power_play": PKD if defense else PPO,
            "penalty_kill": PPD if defense else PKO}.get(bucket)


def _valid(family, sid):
    return isinstance(sid, str) and sid in REGISTRY and REGISTRY[sid].family == family


def new_book(coach_id, preferred=None):
    choices = PHILOSOPHIES[stable_hash("delta-stc-v1:" + str(coach_id)) % len(PHILOSOPHIES)]
    preferred = preferred if isinstance(preferred, dict) else {}
    return {"version": 1, "coach_id": coach_id,
            **{f: preferred[f] if _valid(f, preferred.get(f)) else s
               for f, s in zip(FAMILIES, choices)},
            "proficiency": {f: 50.0 for f in FAMILIES}}


def set_scheme(book, family, sid):
    """Explicit program choice, retained until a different STC installs."""
    if not _valid(family, sid):
        raise ValueError("invalid Delta scheme for " + str(family))
    if book.get(family) != sid:
        book[family] = sid
        book.setdefault("proficiency", {})[family] = 35.0


def sync_book(record, staff):
    from .coach_tactics import ensure_coach_tactical_profile
    coach = (staff or {}).get("stc")
    if coach is None:
        return
    previous = record.get("delta_schemes")
    if previous and previous.get("coach_id") == coach.coach_id:
        return
    preferred = ensure_coach_tactical_profile(coach).get("special_teams", {}).get("delta_schemes")
    record["delta_schemes"] = new_book(coach.coach_id, preferred)
    if previous:
        for f in FAMILIES:
            if previous.get(f) == record["delta_schemes"][f]:
                record["delta_schemes"]["proficiency"][f] = max(50.0, proficiency(previous, f))


def proficiency(book, family):
    return max(0.0, min(100.0, float(book.get("proficiency", {}).get(family, 50))))


def learn(record, amount):
    book = record.get("delta_schemes")
    if book and book.get("coach_id") in record.get("staff_ids", ()):
        for f in FAMILIES:
            book.setdefault("proficiency", {})[f] = min(100.0, proficiency(book, f) + amount)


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
    familiarity = proficiency(book, family) / 100 * max(0.0, min(1.0, authority))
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
    from .delta_playbook import PP, PPD, PKO as PKO_IDS, PK
    from .playbook_catalog import get_package
    sets = dict(zip(FAMILIES, (PP, PPD, PKO_IDS, PK)))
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
