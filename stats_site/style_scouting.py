"""What each team style is in football terms, for the style menus.

The Viperball names stay as they are. Each style also gets the football
scheme, formation or unit it plays like, and a scouting card built from the
numbers the engine actually uses: an offense's play mix, its most used
formations and its tempo; a defense's base alignment, pressure, takeaways,
big play prevention and kick pass coverage; a special teams unit's coverage,
returns, blocks and fakes. Nothing here changes how a style plays.
"""

from functools import lru_cache

OFFENSE_FOOTBALL = {
    "ground_control": "Pro Style Power",
    "lateral_spread": "Spread Option",
    "boot_raid": "Air Raid",
    "ball_control": "Clock Control",
    "ghost": "Jet Motion",
    "stampede": "Speed Option",
    "chain_gang": "Hook and Lateral",
    "slick_n_slide": "Zone Read",
    "balanced": "Multiple",
    "east_coast": "West Coast",
    "shock_and_awe": "Four Verticals",
    "six_shooter": "Play Action Pro",
    "quick_strike": "Hurry Up",
    "mousetrap": "Wing T Misdirection",
    "mismatch": "Matchup Spread",
    "ironclad": "Power I",
}

DEFENSE_FOOTBALL = {
    "swarm": "Tampa 2 Zone",
    "blitz_pack": "Zero Blitz",
    "shadow": "Spy",
    "fortress": "46 Bear",
    "predator": "Ball Hawk",
    "drift": "Bend Don't Break",
    "chaos": "Stunt Front",
    "lockdown": "Press Man",
    "keeper_hunt": "Max Kick Rush",
    "rotation": "Platoon",
}

ST_FOOTBALL = {
    "aces": "Standard Units",
    "iron_curtain": "Coverage Team",
    "lightning_returns": "Return Team",
    "block_party": "Block Team",
    "chaos_unit": "Fake Team",
}

FORMATION_LABEL = {"heavy": "Heavy", "tight": "Tight", "split": "Split", "spread": "Spread"}
ALIGNMENT_LABEL = {
    "stacked": "Stacks the box",
    "aggressive": "Second level walked up",
    "spread": "Deep shell",
    "balanced": "Base shell",
}
RUN_FAMILIES = ("counter", "dive_option", "draw", "power", "speed_option", "sweep_option", "viper_jet")


def football_name(kind, key):
    return {"offense": OFFENSE_FOOTBALL, "defense": DEFENSE_FOOTBALL, "st": ST_FOOTBALL}[kind].get(key, "")


def _scale(values):
    """Spread each style's value across 10 to 100 against the other styles."""
    lo, hi = min(values.values()), max(values.values())
    span = (hi - lo) or 1.0
    return {k: round(10 + 90 * (v - lo) / span) for k, v in values.items()}


@lru_cache(maxsize=1)
def scouting():
    from engine.game_engine import DEFENSE_ALIGNMENT_MAP, DEFENSE_STYLES, OFFENSE_STYLES, ST_SCHEMES

    offense = {}
    for key, s in OFFENSE_STYLES.items():
        w = s.get("weights", {})
        total = sum(w.values()) or 1.0
        forms = sorted((s.get("formation_weights") or {}).items(), key=lambda x: -x[1])
        offense[key] = {
            "name": s.get("label", key), "football": OFFENSE_FOOTBALL.get(key, ""),
            "formations": [f for f, _ in forms[:2]],
            "bars": [["Run", round(100 * sum(w.get(f, 0) for f in RUN_FAMILIES) / total)],
                     ["Kick pass", round(100 * w.get("kick_pass", 0) / total)],
                     ["Laterals", round(100 * w.get("lateral_spread", 0) / total)],
                     ["Snap kick", round(100 * (w.get("snap_kick", 0) + w.get("field_goal", 0)) / total)],
                     ["Tempo", round(100 * s.get("tempo", 0.5))]],
        }

    pressure = _scale({k: s.get("pressure_factor", 0.5) for k, s in DEFENSE_STYLES.items()})
    takeaways = _scale({k: s.get("turnover_bonus", 0.1) for k, s in DEFENSE_STYLES.items()})
    big = _scale({k: -s.get("explosive_suppression", 1.0) for k, s in DEFENSE_STYLES.items()})
    cover = _scale({k: s.get("kick_pass_coverage", 0.05) for k, s in DEFENSE_STYLES.items()})
    defense = {}
    for key, s in DEFENSE_STYLES.items():
        align = DEFENSE_ALIGNMENT_MAP.get(s.get("label", ""), "balanced")
        defense[key] = {
            "name": s.get("label", key), "football": DEFENSE_FOOTBALL.get(key, ""),
            "alignment": align, "look": ALIGNMENT_LABEL.get(align, ""),
            "bars": [["Pressure", pressure[key]], ["Takeaways", takeaways[key]],
                     ["Stops big plays", big[key]], ["Kick pass cover", cover[key]]],
        }

    cov = _scale({k: s.get("coverage_modifier", 1.0) for k, s in ST_SCHEMES.items()})
    ret = _scale({k: s.get("return_yards_modifier", 1.0) for k, s in ST_SCHEMES.items()})
    blk = _scale({k: s.get("block_rush_modifier", 1.0) for k, s in ST_SCHEMES.items()})
    fake = _scale({k: s.get("fake_play_rate", 0.0) for k, s in ST_SCHEMES.items()})
    st = {}
    for key, s in ST_SCHEMES.items():
        st[key] = {
            "name": s.get("label", key), "football": ST_FOOTBALL.get(key, ""),
            "bars": [["Coverage", cov[key]], ["Returns", ret[key]], ["Kick blocks", blk[key]], ["Fakes", fake[key]]],
        }
    return {"offense": offense, "defense": defense, "st": st}


SITUATION_SHORT = {
    "short_yardage": "Short yardage", "goal_line": "Goal line", "long_yardage": "Long yardage",
    "backed_up": "Backed up", "first_play_of_drive": "First play of a drive",
    "two_minute": "Two minute", "protect_lead": "Protecting a lead", "trailing": "Trailing",
}


@lru_cache(maxsize=1)
def _house_cards():
    from engine.custom_playbooks import house_books
    books = {}
    for b in house_books():
        books[b["id"]] = _book_entry(b)
    return books


def _book_entry(b):
    return {"name": b.get("name", ""), "side": b.get("side", ""), "school": b.get("school", ""),
            "lead": b.get("preferred"), "packages": list(b.get("packages") or []),
            "group": b.get("group_label", "")}


@lru_cache(maxsize=1)
def _package_cards():
    from engine.custom_playbooks import house_books
    from engine.playbook_catalog import get_package, vocabulary
    vocab = vocabulary()
    pers_plain = {k: v.get("plain", k) for k, v in (vocab.get("personnel") or {}).items()}
    ids = {p for b in house_books() for p in (b.get("packages") or [])}
    return {pid: _package_entry(pid, get_package, pers_plain) for pid in ids}


def _package_entry(pid, get_package, pers_plain):
    try:
        p = get_package(pid)
    except Exception:
        return None
    return {
        "name": p.get("name", pid), "summary": p.get("summary", ""),
        "formations": list(p.get("formation_tags") or []),
        "plays": [t.replace("_", " ") for t in (p.get("play_family_tags") or [])],
        "when": [SITUATION_SHORT.get(t, t.replace("_", " ").capitalize()) for t in (p.get("situation_tags") or [])],
        "needs": [{"tag": t.replace("_", " ").capitalize(), "plain": pers_plain.get(t, "")}
                  for t in (p.get("personnel_tags") or [])],
    }


def playbook_cards():
    """What each playbook holds, for the card under a playbook menu: its base
    school, its lead package and each package's formation, play types,
    situations and the roster it needs. Ready made books are cached; saved
    books are read fresh."""
    from engine.custom_playbooks import list_books
    from engine.playbook_catalog import get_package, vocabulary
    books = dict(_house_cards())
    packages = dict(_package_cards())
    vocab = vocabulary()
    pers_plain = {k: v.get("plain", k) for k, v in (vocab.get("personnel") or {}).items()}
    try:
        saved = list_books()
    except Exception:
        saved = []
    for b in saved:
        books[b["id"]] = _book_entry(b)
        for pid in b.get("packages") or []:
            if pid not in packages:
                packages[pid] = _package_entry(pid, get_package, pers_plain)
    return {"books": books, "packages": {k: v for k, v in packages.items() if v}}


def _plain(identity):
    """'Deny the interior; concede perimeter.' -> two short sentences."""
    parts = [p.strip().rstrip(".") for p in identity.split(";") if p.strip()]
    out = []
    for p in parts:
        if p.lower().startswith("concede "):
            p = "Gives up " + p[8:]
        out.append(p[:1].upper() + p[1:] + ".")
    return " ".join(out)


def delta_units():
    """The four Delta units and every scheme in each, for the setup screens
    and the Playbooks page (engine/delta_schemes.py)."""
    from engine import delta_schemes as ds
    from engine.playbook_catalog import get_package
    units = []
    for f in ds.FAMILIES:
        schemes = []
        for s in ds.schemes_in(f):
            lead = get_package(s.primary)
            schemes.append({
                "sid": s.sid, "label": s.label, "text": _plain(s.identity),
                "lead": lead.get("name", s.primary), "lead_text": lead.get("summary", ""),
                "also": [get_package(p).get("name", p) for p in s.supporting],
            })
        units.append({"key": f, "label": ds.UNIT_LABELS[f],
                      "rating": "Power play" if ds.RATING[f] == "power_play" else "Penalty kill",
                      "schemes": schemes})
    return units
