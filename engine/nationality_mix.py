"""Where each recruiting class comes from, nation by nation.

A mix gives every nation a percent of the whole class. The United States row
is the domestic share: the players the high school league produces. Every
other row is an overseas country, and its percent decides how many of that
class's overseas prospects come from there.

Domestic players are always the high school league's own players, so the
mix sets how many overseas players are added beside them, not how many
domestic players there are. A dynasty keeps its own mix
(`Dynasty.nationality_mix`). The editor reached from the main menu saves a
mix that the next new dynasty starts with.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from scripts.feeder_markets import COUNTRY_WEIGHTS, FEEDER_MARKETS

DOMESTIC = "domestic"
# Domestic players may not fall below a quarter of each class.
MIN_DOMESTIC = 25.0
DEFAULT_OVERSEAS = 40.0

# Flag file names in stats_site/static/flags (OpenMoji, see LICENSE.md there).
FLAGS = {
    "USA": "us", "IRL": "ie", "ENG": "gb-eng", "SCO": "gb-sct", "WAL": "gb-wls",
    "NIR": "gb-nir", "AUS": "au", "NZL": "nz", "CAN": "ca", "FIJ": "fj",
    "SAM": "ws", "TGA": "to", "RSA": "za", "JAM": "jm", "TTO": "tt", "BRB": "bb",
    "BAH": "bs", "GUY": "gy", "LCA": "lc", "GRN": "gd", "DMA": "dm", "SKN": "kn",
    "HAI": "ht", "DOM": "do", "PRI": "pr", "PNG": "pg", "SOL": "sb", "VAN": "vu",
    "COK": "ck", "NIU": "nu", "KEN": "ke", "UGA": "ug", "GHA": "gh", "NGA": "ng",
    "MLT": "mt", "HKG": "hk",
}

# Continent groups, in the order the editor lists them.
GROUPS = (
    ("Home nation", (DOMESTIC,)),
    ("Caribbean", ("caribbean",)),
    ("Europe", ("irish_european", "uk_european", "maltese")),
    ("Oceania", ("australian", "new_zealand", "melanesian", "fijian", "samoan", "tongan",
                 "cook_islands_niue")),
    ("North America", ("canadian_english", "canadian_french")),
    ("Africa", ("south_african", "kenyan", "ugandan", "ghanaian", "nigerian")),
    ("Asia", ("hong_kong",)),
)


def key_for(region: str, code: str) -> str:
    return f"{region}:{code}"


def nations() -> List[dict]:
    """Every row the editor shows, grouped by continent."""
    rows = [{"key": DOMESTIC, "name": "United States", "code": "USA", "region": None,
             "flag": FLAGS["USA"], "group": "Home nation"}]
    for group, regions in GROUPS[1:]:
        for region in regions:
            for code, country, _, _ in FEEDER_MARKETS[region]:
                quebec = region == "canadian_french"
                rows.append({"key": key_for(region, code), "name": "Quebec" if quebec else country,
                             "code": code, "region": region,
                             "flag": "ca-qc" if quebec else FLAGS.get(code, ""), "group": group})
    return rows


def default_mix() -> Dict[str, float]:
    """Domestic 60, overseas 40, split by the country weights in
    scripts/feeder_markets.py."""
    mix = {DOMESTIC: 100.0 - DEFAULT_OVERSEAS}
    total = sum(COUNTRY_WEIGHTS.values())
    for (region, code), weight in COUNTRY_WEIGHTS.items():
        mix[key_for(region, code)] = round(DEFAULT_OVERSEAS * weight / total, 2)
    return mix


def clean(mix: Optional[dict]) -> Dict[str, float]:
    """A mix with known keys and plain numbers, scaled to add up to 100.
    Raises ValueError with a sentence a player can read."""
    known = {n["key"] for n in nations()}
    out = {}
    for k, v in (mix or {}).items():
        if k not in known:
            raise ValueError(f"Unknown nation: {k}")
        try:
            v = float(v)
        except (TypeError, ValueError):
            raise ValueError("Every percent must be a number")
        if v != v or v < 0:
            raise ValueError("Percents can't be negative")
        if v > 0:
            out[k] = v
    total = sum(out.values())
    if total <= 0:
        raise ValueError("Give at least one nation a percent")
    scaled = {k: v * 100.0 / total for k, v in out.items()}
    if scaled.get(DOMESTIC, 0.0) < MIN_DOMESTIC - 1e-9:
        raise ValueError(f"The United States must keep at least {MIN_DOMESTIC:.0f} percent of each class")
    return {k: round(v, 4) for k, v in scaled.items()}


def mix_of(holder) -> Dict[str, float]:
    """The mix a dynasty uses: its own, or the default."""
    mix = getattr(holder, "nationality_mix", None)
    return dict(mix) if mix else default_mix()


def overseas_share(mix: Dict[str, float]) -> float:
    """The overseas part of each class, from 0 to under 1."""
    total = sum(mix.values())
    return 0.0 if total <= 0 else 1.0 - mix.get(DOMESTIC, 0.0) / total


def country_weights(mix: Dict[str, float]) -> Dict[tuple, float]:
    """(region, country code) -> weight, for overseas nations with a percent."""
    out = {}
    for k, v in mix.items():
        if k == DOMESTIC or v <= 0:
            continue
        region, code = k.split(":", 1)
        out[(region, code)] = v
    return out


def with_share(mix: Dict[str, float], share: float) -> Dict[str, float]:
    """The same overseas split with the overseas part set to `share`."""
    weights = {k: v for k, v in mix.items() if k != DOMESTIC and v > 0}
    total = sum(weights.values())
    out = {DOMESTIC: 100.0 * (1 - share)}
    for k, v in weights.items():
        out[k] = 100.0 * share * v / total if total else 0.0
    return out


def is_default(mix: Optional[dict]) -> bool:
    if not mix:
        return True
    d = clean(default_mix())
    m = clean(mix)
    return set(d) == set(m) and all(abs(d[k] - m[k]) < 0.01 for k in d)


def per_class(mix: Dict[str, float], domestic_count: int) -> Dict[str, int]:
    """Players per class for each nation, the way overseas_rows counts them."""
    share = overseas_share(mix)
    overseas = round(domestic_count * share / (1 - share)) if share < 1 else 0
    weights = country_weights(mix)
    counts = allot(overseas, weights)
    out = {DOMESTIC: int(domestic_count)}
    for (region, code), n in counts.items():
        out[key_for(region, code)] = n
    return out


def allot(count: int, weights: Dict[tuple, float]) -> Dict[tuple, int]:
    """Split `count` players by weight with largest remainders, so small
    nations keep a steady share instead of a different number each draw."""
    keys = list(weights)
    total = sum(weights.values())
    if count <= 0 or total <= 0:
        return {k: 0 for k in keys}
    quotas = [count * weights[k] / total for k in keys]
    amounts = [int(q) for q in quotas]
    order = sorted(range(len(keys)), key=lambda i: (-(quotas[i] - amounts[i]), i))
    for i in order[:count - sum(amounts)]:
        amounts[i] += 1
    return dict(zip(keys, amounts))


# --- the editor reached from the main menu, before a dynasty exists --------

_PREGAME = ("editor", "nationality_mix")


def load_pregame() -> Optional[Dict[str, float]]:
    """The mix saved for the next new dynasty, or None for the default."""
    from engine.db import load_blob
    data = load_blob(*_PREGAME) or {}
    mix = data.get("mix")
    try:
        return clean(mix) if mix else None
    except ValueError:
        return None


def save_pregame(mix: Optional[Dict[str, float]]) -> None:
    from engine.db import save_blob
    save_blob(*_PREGAME, {"mix": clean(mix) if mix else None}, label="Nationality mix")
