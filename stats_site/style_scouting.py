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
