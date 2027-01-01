"""
Viperball Stats Site — Bloomberg-terminal-meets-plaintextsports read-only stats browser.

Mounts as a sub-application on the main FastAPI app under /stats/.
All data comes from the in-memory sessions/pro_sessions/FIV state — no extra HTTP calls.
"""

import re
import json
from datetime import date as _date
import logging
import os
import sqlite3
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from starlette.concurrency import run_in_threadpool
from starlette.templating import Jinja2Templates
from engine.kick_pass_stats import split_kick_pass, with_split
from engine.viperball_metrics import apply_position_yards
from stats_site import player_stats as player_totals

router = APIRouter()
_logger = logging.getLogger(__name__)

# ─── Deprecated: /stats recruiting hub ───────────────────────────
# This recruiting flow was only meant to be an editor but ended up recreating
# a parallel, disconnected recruiting pool (changes here never landed on rosters
# in the running game). Recruiting editing and assignment live on the dynasty
# hub (/stats/dynasty/{sid}/), operating on the live session.
# Registered before the routes below so it shadows the whole /recruiting/* tree.
@router.api_route("/recruiting", methods=["GET", "POST"], include_in_schema=False)
@router.api_route("/recruiting/", methods=["GET", "POST"], include_in_schema=False)
@router.api_route("/recruiting/{rest:path}", methods=["GET", "POST"], include_in_schema=False)
def _recruiting_deprecated(rest: str = ""):
    return RedirectResponse("/stats/dynasty/", status_code=307)


TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "templates")
templates = Jinja2Templates(directory=TEMPLATES_DIR)
from engine.recruiting import POSITIONS as ROSTER_POSITIONS
from engine.thirteen import ARCHETYPES as EXPANSION_ARCHETYPES, DEPTH as EXPANSION_DEPTH

templates.env.globals["roster_positions"] = ROSTER_POSITIONS


def _american(decimal):
    from engine.dq_book import american
    try:
        return american(float(decimal))
    except (TypeError, ValueError, ZeroDivisionError):
        return ""


templates.env.filters["american"] = _american
from engine.custom_programs import STATES as PROGRAM_STATES, prestige_for as _prestige_for
templates.env.globals["program_states"] = PROGRAM_STATES
templates.env.globals["level_prestige"] = _prestige_for


@__import__("functools").lru_cache(maxsize=1)
def _conference_order():
    """Conference names, strongest tier first, then by name. Used by the
    team pickers' conference filter and the realignment screen."""
    from api.main import conference_defaults
    from scripts.generate_rosters import CONFERENCE_TIERS
    names = list(conference_defaults()["conferences"].keys())
    return tuple(sorted(names, key=lambda c: (CONFERENCE_TIERS.get(c, 9), c)))


templates.env.globals["conference_order"] = lambda: list(_conference_order())


def _conference_tiers():
    try:
        from scripts.generate_rosters import CONFERENCE_TIERS
        return dict(CONFERENCE_TIERS)
    except Exception:  # pragma: no cover
        return {}
templates.env.globals["conference_tiers"] = _conference_tiers

# Short names for tabs and other tight spots, the way sports games list
# conferences. Anything not listed falls back to its full name, or its
# initials when that is long (see school_grid.js).
CONFERENCE_SHORT = {
    "Yankee Conference": "Yankee", "Mountain West": "MWC", "American": "AAC",
    "Conference USA": "C-USA", "Heritage League": "Heritage", "Ivy League": "Ivy",
    "America East": "AmEast", "Border Conference": "Border", "Galactic League": "Galactic",
    "Horizon League": "Horizon", "Midwest States": "Midwest", "Moonshine League": "Moonshine",
    "Pacific Rim": "Pac Rim", "Patriot League": "Patriot", "Southern Sun Conference": "SoSun",
    "West Coast Conference": "WCC", "Northern Shield": "Shield",
    "Plains Athletic Conference": "Plains", "Prairie Athletic Union": "Prairie",
}
templates.env.globals["conference_short"] = lambda: dict(CONFERENCE_SHORT)


def _style_scouting():
    from stats_site.style_scouting import scouting
    return scouting()


def _style_football(kind):
    from stats_site.style_scouting import OFFENSE_FOOTBALL, DEFENSE_FOOTBALL, ST_FOOTBALL
    return {"offense": OFFENSE_FOOTBALL, "defense": DEFENSE_FOOTBALL, "st": ST_FOOTBALL}.get(kind, {})
templates.env.globals["style_scouting"] = _style_scouting
templates.env.globals["style_football"] = _style_football


def _playbook_cards():
    from stats_site.style_scouting import playbook_cards
    return playbook_cards()
templates.env.globals["playbook_cards"] = _playbook_cards


def _delta_units():
    from stats_site.style_scouting import delta_units
    return delta_units()
templates.env.globals["delta_units"] = _delta_units


@__import__("functools").lru_cache(maxsize=None)
def _asset_url(name):
    """/stats/static/<name>?v=<content hash>, so a phone that cached an older
    copy of a script picks up the new one after a deploy."""
    import hashlib
    from pathlib import Path
    f = Path(__file__).parent / "static" / name
    try:
        v = hashlib.sha1(f.read_bytes()).hexdigest()[:10]
    except OSError:
        return f"/stats/static/{name}"
    return f"/stats/static/{name}?v={v}"
templates.env.globals["asset"] = _asset_url
templates.env.globals["expansion_archetypes"] = {
    key: details[0] for variants in EXPANSION_ARCHETYPES.values() for key, details in variants.items()
}

# ── Country code → flag emoji ──
# Maps 2- and 3-letter codes used in hometown_state to ISO 3166-1 alpha-2
# so we can build Unicode regional indicator flag emojis.
_CODE_TO_ISO2 = {
    # US states → US
    "USA": "US",
    # Canadian provinces
    "ON": "CA", "BC": "CA", "AB": "CA", "QC": "CA", "MB": "CA",
    "SK": "CA", "NS": "CA", "NB": "CA", "PE": "CA", "NL": "CA",
    # Australian states
    "VIC": "AU", "NSW": "AU", "QLD": "AU", "WA": "AU", "SA": "AU", "TAS": "AU",
    "AUS": "AU",
    # East Asian
    "JPN": "JP", "KOR": "KR", "TWN": "TW", "CHN": "CN",
    # Southeast Asian
    "THA": "TH", "VNM": "VN", "PHL": "PH", "IDN": "ID", "SGP": "SG", "MYS": "MY",
    # African
    "NGA": "NG", "GHA": "GH", "SEN": "SN", "CIV": "CI", "GIN": "GN",
    "MLI": "ML", "TOG": "TG", "KEN": "KE", "UGA": "UG", "TZA": "TZ",
    "ETH": "ET", "RWA": "RW", "ZAF": "ZA", "ZWE": "ZW", "ZMB": "ZM", "BWA": "BW",
    "CMR": "CM", "RSA": "ZA",
    # Caribbean
    "JAM": "JM", "TTO": "TT", "BRB": "BB", "BAH": "BS", "HAI": "HT",
    "DOM": "DO", "PRI": "PR", "GUY": "GY", "SUR": "SR",
    "LCA": "LC", "DMA": "DM", "SKN": "KN", "GRN": "GD", "CUB": "CU",
    # Latin American
    "BRA": "BR", "ARG": "AR", "COL": "CO", "PER": "PE", "CHI": "CL",
    "MEX": "MX", "VEN": "VE", "URU": "UY", "PAR": "PY", "ECU": "EC",
    "CRC": "CR", "GTM": "GT", "GUA": "GT", "PAN": "PA", "HON": "HN",
    # UK / European
    "ENG": "GB", "SCO": "GB", "WAL": "GB", "NIR": "GB", "GBR": "GB",
    "FRA": "FR", "GER": "DE", "ESP": "ES", "NED": "NL", "BEL": "BE",
    "POR": "PT", "ITA": "IT", "IRL": "IE", "POL": "PL", "CZE": "CZ", "UKR": "UA",
    # Nordic
    "SWE": "SE", "NOR": "NO", "DEN": "DK", "FIN": "FI",
    # Pacific
    "FIJ": "FJ", "SAM": "WS", "PNG": "PG", "NZL": "NZ",
    # Middle East / Central Asia
    "EGY": "EG", "MAR": "MA", "KSA": "SA", "IRN": "IR", "ISR": "IL",
    "UAE": "AE", "TUR": "TR",
    # Other
    "RUS": "RU", "IND": "IN", "MGL": "MN", "KAZ": "KZ", "UZB": "UZ",
    "CAN": "CA",
}

# US state abbreviations
_US_STATES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
    "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
    "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
    "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
    "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY", "DC",
}

_COUNTRY_NAME_TO_ISO2 = {
    "United States": "US", "USA": "US", "Canada": "CA", "Australia": "AU",
    "Japan": "JP", "South Korea": "KR", "China": "CN", "Taiwan": "TW",
    "Thailand": "TH", "Vietnam": "VN", "Philippines": "PH", "Indonesia": "ID",
    "Singapore": "SG", "Malaysia": "MY",
    "Nigeria": "NG", "Ghana": "GH", "Senegal": "SN", "Kenya": "KE",
    "South Africa": "ZA", "Tanzania": "TZ", "Cameroon": "CM",
    "Côte d'Ivoire": "CI", "Uganda": "UG", "Ethiopia": "ET",
    "Jamaica": "JM", "Trinidad and Tobago": "TT", "Haiti": "HT",
    "Dominican Republic": "DO", "Cuba": "CU", "Barbados": "BB",
    "Brazil": "BR", "Argentina": "AR", "Colombia": "CO", "Peru": "PE",
    "Chile": "CL", "Mexico": "MX", "Venezuela": "VE", "Uruguay": "UY",
    "Paraguay": "PY", "Ecuador": "EC", "Costa Rica": "CR", "Guatemala": "GT",
    "Panama": "PA", "Honduras": "HN",
    "England": "GB", "Scotland": "GB", "Wales": "GB", "United Kingdom": "GB",
    "Northern Ireland": "GB",
    "France": "FR", "Germany": "DE", "Spain": "ES", "Netherlands": "NL",
    "Belgium": "BE", "Portugal": "PT", "Italy": "IT", "Ireland": "IE",
    "Poland": "PL", "Czech Republic": "CZ", "Ukraine": "UA",
    "Sweden": "SE", "Norway": "NO", "Denmark": "DK", "Finland": "FI",
    "Fiji": "FJ", "Samoa": "WS", "Papua New Guinea": "PG", "New Zealand": "NZ",
    "Egypt": "EG", "Morocco": "MA", "Saudi Arabia": "SA", "Iran": "IR",
    "Israel": "IL", "UAE": "AE", "Turkey": "TR",
    "Russia": "RU", "India": "IN", "Mongolia": "MN",
}

def _flag_emoji(code: str) -> str:
    """Convert a country/state code or country name to a flag emoji, or empty string."""
    if not code:
        return ""
    # Try as country name first
    iso2 = _COUNTRY_NAME_TO_ISO2.get(code, "")
    if not iso2:
        code_upper = code.strip().upper()
        if code_upper in _US_STATES:
            iso2 = "US"
        else:
            iso2 = _CODE_TO_ISO2.get(code_upper, "")
    if not iso2 or len(iso2) != 2:
        return ""
    return "".join(chr(0x1F1E6 + ord(c) - ord("A")) for c in iso2)

templates.env.filters["flag"] = _flag_emoji
from stats_site.pixel_icons import icon as _px_icon
from stats_site import width_report
templates.env.globals["icon"] = _px_icon


def _scheme_label(key) -> str:
    """Offense, defense or special teams key to its display name."""
    from engine.game_engine import OFFENSE_STYLES, DEFENSE_STYLES
    if not key:
        return ""
    for table in (OFFENSE_STYLES, DEFENSE_STYLES):
        if key in table:
            return table[key].get("label", key)
    return str(key).replace("_", " ").title()


templates.env.filters["scheme"] = _scheme_label


def _stat(v, places: int = 3) -> str:
    """A number for a stat table: no decimals when the value is whole, and
    otherwise only the digits it needs, up to `places` (828.5, not 828.500;
    261, not 261.000; .538 stays .538)."""
    if v is None:
        return "—"
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    if f.is_integer():
        return str(int(f))
    return f"{f:.{places}f}".rstrip("0").rstrip(".")


templates.env.filters["stat"] = _stat

# ── Pixel faces, built in code (stats_site/face_gen.py) ──
# A face is drawn from the person's id; the shirt takes the team's colors.
# The URLs below point at the /stats/face route, which draws and caches.
from stats_site import face_gen as _face_gen


def _face_colors(team) -> list:
    """Two hex colors for a team, nation or school ([] when unknown)."""
    return _face_gen.team_hex(team, _COLOR_HEX) if team else []


def _roster_ids(roster) -> list:
    out = []
    for p in roster or []:
        if isinstance(p, str):
            out.append(p)
        elif isinstance(p, dict):
            out.append(p.get("player_id", ""))
        else:
            out.append(getattr(p, "player_id", ""))
    return [i for i in out if i]


def _face_url_for(player_id: str, team: str = "", roster=None) -> str | None:
    """A player's face in her team's colors. Pass the roster (players or
    ids) so teammates never share a look."""
    if not player_id:
        return None
    salt = _face_gen.roster_salts(_roster_ids(roster)).get(str(player_id), 0) if roster else 0
    return _face_gen.player_url(player_id, _face_colors(team), salt)

# ── Pixel-art stadium pool ──
_STADIUMS_DIR = os.path.join(os.path.dirname(__file__), "static", "stadiums")
_stadium_pool_size: int | None = None

def _get_stadium_pool_size() -> int:
    global _stadium_pool_size
    if _stadium_pool_size is None:
        from engine.stadium_generator import get_pool_size
        _stadium_pool_size = get_pool_size(_STADIUMS_DIR)
    return _stadium_pool_size

def _stadium_url_for(team_id: str) -> str | None:
    n = _get_stadium_pool_size()
    if n == 0:
        return None
    from engine.stadium_generator import get_stadium_url
    return get_stadium_url(team_id, pool_size=n, stadiums_dir=_STADIUMS_DIR)

# ── Pixel-art banner pool ──
_BANNERS_DIR = os.path.join(os.path.dirname(__file__), "static", "banners")
_banner_pool_size: int | None = None

def _get_banner_pool_size() -> int:
    global _banner_pool_size
    if _banner_pool_size is None:
        from engine.banner_generator import get_pool_size
        _banner_pool_size = get_pool_size(_BANNERS_DIR)
    return _banner_pool_size

# ── Stadium photos ──
# The page header pictures. Every picture file in static/photos is used, so
# adding one to the folder is all it takes. A team always gets the same one.
_PHOTOS_DIR = os.path.join(os.path.dirname(__file__), "static", "photos")
_photo_names: list[str] | None = None

def _get_photo_names() -> list[str]:
    global _photo_names
    if _photo_names is None:
        try:
            _photo_names = sorted(
                f for f in os.listdir(_PHOTOS_DIR)
                if f.lower().endswith((".webp", ".jpg", ".jpeg", ".png")))
        except OSError:
            _photo_names = []
    return _photo_names

# Every page can list the photos (the main menu and the wait screens pick
# from them), so a new file in the folder shows up everywhere.
templates.env.globals["photo_names"] = lambda: list(_get_photo_names())


def _photo_url_for(team_id: str) -> str | None:
    names = _get_photo_names()
    if not names:
        return None
    import hashlib
    h = int(hashlib.blake2s(str(team_id).encode("utf-8"), digest_size=4).hexdigest(), 16)
    return f"/stats/static/photos/{names[h % len(names)]}"

_banner_names: list[str] | None = None

def _get_banner_names() -> list[str]:
    """The pixel banners that exist, by file name. The numbers have gaps
    (banners with garbled lettering were removed), so the pool is the list
    of files and never a count. Read again whenever the pool size is reset,
    which api/main.py does after it makes new banners."""
    global _banner_names
    if _banner_names is None or _banner_pool_size is None:
        import re as _re
        try:
            _banner_names = sorted(
                f for f in os.listdir(_BANNERS_DIR) if _re.match(r"banner_\d{3}\.png$", f))
        except OSError:
            _banner_names = []
        _get_banner_pool_size()
    return _banner_names

def _banner_url_for(team_id: str) -> str | None:
    # One pool for page headers: the pixel banners and the stadium photos
    # together. A school's own banner still wins when one has been made, and
    # a team always gets the same picture.
    from engine.banner_generator import team_banner_path
    own = team_banner_path(team_id, _BANNERS_DIR)
    if own.is_file():
        return f"/stats/static/banners/{own.name}"
    banners = _get_banner_names()
    photos = _get_photo_names()
    total = len(banners) + len(photos)
    if total == 0:
        return None
    import hashlib
    h = int(hashlib.blake2s(str(team_id).encode("utf-8"), digest_size=4).hexdigest(), 16)
    i = h % total
    if i < len(banners):
        return f"/stats/static/banners/{banners[i]}"
    return f"/stats/static/photos/{photos[i - len(banners)]}"

# Old PixelLab pool folders. Only the /sprites admin page still counts them;
# no page shows these files any more.
_FACES_DIR = os.path.join(os.path.dirname(__file__), "static", "faces")
_COACH_FACES_DIR = os.path.join(os.path.dirname(__file__), "static", "coach_faces")
_REFS_DIR = os.path.join(os.path.dirname(__file__), "static", "referees")


def _coach_face_url_for(coach_id: str, gender: str, team: str = "", age: int = 0) -> str | None:
    """A coach's face in the team's colors; hair grays with age."""
    if not coach_id:
        return None
    return _face_gen.coach_url(coach_id, _face_colors(team), gender, age)


def _ref_face_url_for(referee_id: str, first_name: str = "", years: int = 0) -> str | None:
    """An official's face. The card has no gender, so the first name picks
    it from the name pools; years on the job stand in for age."""
    if not referee_id:
        return None
    return _face_gen.referee_url(referee_id, _face_gen.gender_from_first_name(first_name),
                                 30 + int(years or 0))

# Conference abbreviation mapping — auto-generates from first letters if not listed
CONF_ABBREVS = {
    # ── Real-world conferences (ESPN-style abbreviations) ──
    "SEC": "SEC",
    "ACC": "ACC",
    "Pac-16": "Pac-16",
    "Southeast Conference": "SEC",
    "Big Ten": "B1G",
    "Big 12": "B12",
    "Big XII": "B12",
    "Pacific Conference": "PAC",
    "Pac-12": "P12",
    "Pacific-12": "P12",
    "Atlantic Coast Conference": "ACC",
    "Big East": "BE",
    "Mountain West Conference": "MW",
    "Mountain West": "MW",
    "Mid-American Conference": "MAC",
    "Mid-Atlantic Conference": "MAC",
    "Sun Belt Conference": "SBC",
    "Sun Belt": "SBC",
    "Conference USA": "CUSA",
    "American Athletic Conference": "AAC",
    "Southwest Conference": "SWC",
    "Western Athletic Conference": "WAC",
    "Missouri Valley Conference": "MVC",
    "Ivy League": "IVY",
    "Patriot League": "PAT",
    "Colonial Athletic Association": "CAA",
    "Big South Conference": "BSOU",
    "Northeast Conference": "NEC",
    # ── Viperball fictional conferences (ESPN-style: short, punchy) ──
    "Southern Sun Conference": "SSC",
    "Yankee Conference": "YC",
    "Big Pacific": "BP",
    "Giant 14": "G14",
    "Collegiate Commonwealth": "CC",
    "Interstate Athletic Association": "IAA",
    "Midwest States Interscholastic Association": "MSIA",
    "Moonshine League": "MSL",
    "National Collegiate League": "NCL",
    "Northern Shield": "NS",
    "Outlands Coast Conference": "OCC",
    "Pioneer Athletic Association": "PAA",
    "Potomac Athletic Conference": "POTAC",
    "Prairie Athletic Union": "PAU",
    "Border Conference": "BC",
    "Galactic League": "GL",
    "Plains Athletic Conference": "PLAC",
    "Great Lakes Conference": "GLC",
    "Southern Athletic Conference": "SAC",
    "Capital Conference": "CAP",
    "Heartland Conference": "HLC",
    "Metropolitan Athletic Union": "MAU",
    "Big Trail": "BT",
    "Big East": "BE",
    "American": "AAC",
    "MAC": "MAC",
    "UAA": "UAA",
    "America East": "AE",
    "Horizon League": "HL",
    "SAA": "SAA",
    "NESCAC": "NESCAC",
    "Pacific Rim": "PR",
    "Gateway League": "GWL",
    "Great Lakes Union": "GLU",
    "West Coast Conference": "WCC",
    "Heritage League": "HER",
    "Midwest States": "MSC",
}


def _conf_abbrev(name: str) -> str:
    """Get conference abbreviation, auto-generating from initials if needed."""
    if not name:
        return ""
    if name in CONF_ABBREVS:
        return CONF_ABBREVS[name]
    # Auto-generate from first letters of words
    words = name.replace("-", " ").split()
    return "".join(w[0] for w in words[:4]).upper()


# ── season-aware cache ───────────────────────────────────────────────────
# Keys on (id(season), completed_game_count) so results auto-invalidate
# when new games finish but avoid re-aggregating on every page load.

_season_cache: dict = {}
_CACHE_MAX_ENTRIES = 64  # cap total entries to bound memory


def _season_cache_key(season, label: str):
    """Build a cache key from season identity + completion state."""
    completed = sum(1 for g in season.schedule if g.completed)
    # Also count playoff/bowl completions for postseason accuracy
    playoff_done = sum(1 for g in (season.playoff_bracket or []) if g.completed)
    bowl_done = sum(1 for bg in (season.bowl_games or []) if bg.game.completed)
    return (id(season), completed + playoff_done + bowl_done, label)


def _cache_get(season, label: str):
    """Return cached value or None."""
    key = _season_cache_key(season, label)
    return _season_cache.get(key)


def _cache_set(season, label: str, value):
    """Store value in cache, evicting oldest entries if over limit."""
    if len(_season_cache) >= _CACHE_MAX_ENTRIES:
        # Drop the oldest half
        keys = list(_season_cache.keys())
        for k in keys[: len(keys) // 2]:
            del _season_cache[k]
    key = _season_cache_key(season, label)
    _season_cache[key] = value


# Pro-league cache uses (id(season), current_week)
def _pro_cache_key(season, label: str):
    return (id(season), getattr(season, "current_week", 0), label)


def _pro_cache_get(season, label: str):
    return _season_cache.get(_pro_cache_key(season, label))


def _pro_cache_set(season, label: str, value):
    if len(_season_cache) >= _CACHE_MAX_ENTRIES:
        keys = list(_season_cache.keys())
        for k in keys[: len(keys) // 2]:
            del _season_cache[k]
    _season_cache[_pro_cache_key(season, label)] = value


# ── helpers ──────────────────────────────────────────────────────────────

def _get_api():
    """Lazy import to avoid circular imports at module load."""
    from api.main import (
        sessions, pro_sessions, wvl_sessions,
        _fiv_active_cycle, _fiv_active_cycle_data,
        _get_session, _require_season,
        _serialize_standings, _serialize_game, _serialize_team_record,
        _serialize_player, _serialize_poll,
        _get_league_configs,
    )
    return {
        "sessions": sessions,
        "pro_sessions": pro_sessions,
        "wvl_sessions": wvl_sessions,
        "get_session": _get_session,
        "require_season": _require_season,
        "serialize_standings": _serialize_standings,
        "serialize_game": _serialize_game,
        "serialize_team_record": _serialize_team_record,
        "serialize_player": _serialize_player,
        "serialize_poll": _serialize_poll,
        "league_configs": _get_league_configs(),
    }


def _get_fiv_data():
    """Get FIV cycle data, returns None if unavailable."""
    try:
        from api.main import _get_fiv_cycle_data
        return _get_fiv_cycle_data()
    except Exception:
        return None


def _get_fiv_cycle():
    """Get live FIV cycle object (not dict), returns None if unavailable."""
    try:
        from api.main import _fiv_active_cycle
        return _fiv_active_cycle
    except Exception:
        return None


def _get_archives():
    """Get list of archived seasons from the database."""
    try:
        from engine.db import list_season_archives, load_season_archive
        return list_season_archives, load_season_archive
    except Exception:
        return None, None


def _get_archive_meta():
    """Get lightweight archive metadata loader (avoids loading full 50MB blobs)."""
    try:
        from engine.db import load_season_archive_meta
        return load_season_archive_meta
    except Exception:
        return None


def _get_all_saved_data():
    """Get list of all saved data from the database (leagues, dynasties, etc.)."""
    try:
        from datetime import datetime, timezone
        from engine.db import list_saves
        saves = list_saves()
        skip_types = {"dq_manager", "user_prefs", "box_score", "bridge", "season_archive_meta"}
        result = []
        for s in saves:
            if s["save_type"] in skip_types:
                continue
            # Convert unix timestamp to ISO string for template rendering
            if isinstance(s.get("updated_at"), (int, float)):
                s["updated_at"] = datetime.fromtimestamp(
                    s["updated_at"], tz=timezone.utc
                ).isoformat()
            result.append(s)
        return result
    except Exception:
        return []


def _get_fiv_rankings():
    """Get FIV rankings."""
    try:
        from engine.fiv import load_fiv_rankings
        return load_fiv_rankings()
    except Exception:
        return None


def _normalize_box_score_stats(full_result: dict):
    """Flatten nested stat dicts so templates can use them as scalars.

    The game engine stores some stats (e.g. ``epa``) as nested dicts with
    sub-keys.  The box-score template expects flat numeric values.  This
    function promotes the relevant scalar out of the dict and replaces the
    original key in-place.
    """
    stats_data = full_result.get("stats", {})
    for side in ("home", "away"):
        side_stats = stats_data.get(side)
        if not side_stats:
            continue
        # EPA: dict -> total_epa scalar
        epa_val = side_stats.get("epa")
        if isinstance(epa_val, dict):
            side_stats["epa"] = epa_val.get("total_epa", epa_val.get("total_vpa"))
    # Kick-pass passing and receiving, split the same way for old and new
    # saves (engine/kick_pass_stats.py). Safe to run more than once.
    for side_players in (full_result.get("player_stats") or {}).values():
        for p in side_players or []:
            if isinstance(p, dict):
                p.update(split_kick_pass(p))


def _find_cross_league_links(player_name: str, exclude_college_session: str = None, exclude_nation: str = None):
    """Find appearances of a player across college sessions and international teams.

    Returns a dict with:
      college: list of {"session_id", "team_name", "season_name"}
      international: list of {"nation_code", "nation_name"}
    """
    links = {"college": [], "international": []}

    # Check college sessions
    api = _get_api()
    for sid, sess in api["sessions"].items():
        if sid == exclude_college_session:
            continue
        season = sess.get("season")
        if not season:
            continue
        for team_name, team in season.teams.items():
            for p in team.players:
                if p.name == player_name:
                    links["college"].append({
                        "session_id": sid,
                        "team_name": team_name,
                        "season_name": getattr(season, "name", "Season"),
                    })
                    break

    # Check international/FIV
    fiv_data = _get_fiv_data()
    if fiv_data:
        national_teams = fiv_data.get("national_teams", {})
        for code, team_data in national_teams.items():
            if code == exclude_nation:
                continue
            roster = team_data.get("roster", [])
            for entry in roster:
                p = entry.get("player", entry) if isinstance(entry, dict) else entry
                pname = p.get("name", "") if isinstance(p, dict) else getattr(p, "name", "")
                if pname == player_name:
                    nation_name = team_data.get("name", code)
                    links["international"].append({
                        "nation_code": code,
                        "nation_name": nation_name,
                    })
                    break

    return links


def _find_active_session():
    """Find the first session with an active season."""
    api = _get_api()
    for sid, sess in api["sessions"].items():
        if sess.get("season") is not None:
            return sid, sess
    return None, None


def _find_all_sessions():
    """Return all sessions that have a season."""
    api = _get_api()
    result = []
    for sid, sess in api["sessions"].items():
        if sess.get("season") is not None:
            season = sess["season"]
            dynasty = sess.get("dynasty")
            result.append({
                "session_id": sid,
                "name": getattr(season, "name", "Season"),
                "team_count": len(season.teams),
                "games_played": sum(1 for g in season.schedule if g.completed),
                "total_games": len(season.schedule),
                "champion": season.champion,
                "is_dynasty": dynasty is not None,
                "dynasty_name": dynasty.dynasty_name if dynasty else None,
                "dynasty_year": dynasty.current_year if dynasty else None,
            })
    # Saved seasons that aren't in memory (after a restart, or idle for a
    # while). Opening one reopens it from its save.
    try:
        from engine import live_saves
        live = {r["session_id"] for r in result}
        for meta in sorted(live_saves.list_all(), key=lambda m: m.get("updated_at") or 0):
            # The college list links to season statistics. Setup and offseason
            # dynasties belong in the Dynasty and Saves indexes instead.
            if not meta.get("total_games"):
                continue
            if meta["session_id"] in live:
                continue
            result.append({
                "session_id": meta["session_id"],
                "name": meta.get("name") or "Season",
                "team_count": meta.get("team_count", 0),
                "games_played": meta.get("games_played", 0),
                "total_games": meta.get("total_games", 0),
                "champion": meta.get("champion"),
                "is_dynasty": bool(meta.get("is_dynasty")),
                "dynasty_name": meta.get("dynasty_name"),
                "dynasty_year": meta.get("dynasty_year"),
            })
    except Exception:
        pass
    return result


def _find_all_pro_sessions():
    """Return all active pro league sessions."""
    api = _get_api()
    result = []
    for key, season in api["pro_sessions"].items():
        result.append({
            "key": key,
            "league_id": season.config.league_id,
            "league_name": season.config.league_name,
            "status": season.get_status(),
        })
    return result


def _find_all_wvl_sessions():
    """Return all persisted WVL career leagues (DB-backed)."""
    from engine.wvl_career import list_leagues, load_league
    result = []
    for meta in list_leagues():
        key = meta.get("save_key")
        if not key:
            continue
        try:
            league = load_league(key)
        except Exception:
            continue
        if league is None:
            continue
        result.append({"league_id": key, "status": league.status()})
    return result


def _get_wvl_league(league_id: str):
    """Load a WVL career league by id, or 404."""
    from engine.wvl_career import load_league
    try:
        league = load_league(league_id)
    except Exception:
        league = None
    if league is None:
        raise HTTPException(404, "WVL career league not found")
    return league



def _ctx(request, **kwargs):
    """Build template context with request and extras."""
    kwargs["request"] = request
    kwargs["conf_abbrev"] = _conf_abbrev
    return kwargs


# ── Shared pagination (templates/_pager.html renders it) ──
# Sort the whole list first, then cut one page out of it, so page 2 is
# always the next rows of the full sorted list. Every other query parameter
# (filters, sort, view, year) is kept in the Previous and Next links.

LIST_PAGE = 50


def _qs(request, _extra=None, **changes) -> str:
    """The current query string with some parameters changed. A value of
    None or "" removes that parameter. _extra is a dict of more changes.
    Returns "?a=1&b=2" or "?"."""
    from urllib.parse import urlencode
    if _extra:
        changes = {**_extra, **changes}
    params = [(k, v) for k, v in request.query_params.multi_items() if k not in changes]
    for k, v in changes.items():
        if v is not None and v != "":
            params.append((k, v))
    return "?" + urlencode(params)


templates.env.globals["qs"] = _qs


# ── The game bar ──
# One row under the top bar on every page of a college season or dynasty:
# the game's name (a link to its hub) and that game's own sections, always in
# the same place. It replaced a row of tabs that only some pages drew, so a
# team, player, game or coach page had no way back to Standings or the
# Schedule. base.html draws it from this; nothing else needs to pass it.

# ── The menu bar ──
# One bar on every page, the way Tony La Russa Baseball and the other desktop
# sports games do it: a few named menus that drop down, the game you are in,
# and the button that plays the next step. Ron asked for this on December 31,
# 2026, after two rounds of patching a website-style bar. What each menu
# holds is in docs/information-architecture.md.

_SEASON_MENU = [("", "Overview"), ("schedule", "Schedule"), ("standings", "Standings"),
                ("polls", "Polls"), ("playoffs", "Playoffs"), ("bracketology", "Bracketology"),
                ("awards", "Awards"), ("injuries", "Injuries"), ("newspaper", "Newspaper")]
_STATS_MENU = [("players", "Players"), ("team-stats", "Team stats"), ("ratings", "Ratings"),
               ("kenpom", "KenPom"), ("luck", "Luck"), ("analytics", "Analytics"),
               ("referees", "Referees"), ("compare", "Compare"), ("data", "Export data")]
# A page reached from a list lights up the list it came from.
_GAME_ALIASES = {"scores": "schedule", "week": "schedule", "game": "schedule",
                 "preview": "schedule", "live": "schedule", "referee": "referees",
                 "alumni-profile": "alumni"}
_PLAY_STEPS = {"portal": ("skip_portal", "Start the season"),
               "bowls_pending": ("bowls", "Play bowls"),
               "playoffs_pending": ("playoffs", "Play playoffs")}


def _my_team_sid(request=None):
    """The game My Team works on: the one you were last in, when the page
    knows it, and otherwise the first one loaded. None when there is none."""
    try:
        from api.main import _get_my_team_session, sessions
        last = request.cookies.get("vb_game", "") if request is not None else ""
        if last in sessions and sessions[last].get("season") is not None:
            return last
        return _get_my_team_session()[1]
    except Exception:
        return None


def _current_game(request):
    """The game this page belongs to. Failing that, the game last played in
    this window (the page sets a cookie), and failing that the newest one.
    Returns (session id, session, inside), where inside says the page itself
    is part of the game."""
    parts = [x for x in request.url.path.split("/") if x]
    try:
        sessions = _get_api()["sessions"]
    except Exception:
        return None, None, False

    def ok(sid):
        sess = sessions.get(sid) if sid else None
        if sess and (sess.get("season") is not None or sess.get("dynasty") is not None):
            return sess
        return None

    sid, inside = None, False
    if len(parts) >= 3 and parts[0] == "stats" and parts[1] in ("college", "dynasty", "nil") and ok(parts[2]):
        sid, inside = parts[2], True
    elif len(parts) >= 2 and parts[0] == "stats" and parts[1] == "my-team":
        sid = _my_team_sid(request)
        inside = ok(sid) is not None
    if not ok(sid):
        sid = request.cookies.get("vb_game", "")
    if not ok(sid):
        sid = next((k for k in reversed(list(sessions)) if ok(k)), None)
    return sid, ok(sid), inside


def _menu_bar(request):
    """What the menu bar shows on this page: the menus, the game and the
    button that plays the next step."""
    path = request.url.path
    parts = [x for x in path.split("/") if x]
    mode = parts[1] if len(parts) > 1 else ""
    sid, sess, inside = _current_game(request)
    in_college = inside and mode == "college"
    here = parts[3] if in_college and len(parts) > 3 else ""
    here = _GAME_ALIASES.get(here, here)
    sep = {"sep": True}

    def item(href, label, on=False):
        return {"href": href, "label": label, "on": bool(on)}

    menus = [{"label": "Game", "items": [
        item("/stats/", "Main menu", path.rstrip("/") == "/stats"),
        item("/stats/saves", "Saves", mode == "saves"), sep,
        item("/stats/college/", "College seasons", mode == "college" and not inside),
        item("/stats/dynasty/", "Dynasties", mode == "dynasty" and not inside),
        item("/stats/pro/", "Pro", mode == "pro"),
        item("/stats/wvl/", "WVL", mode == "wvl"),
        item("/stats/high-school/", "High School", mode == "high-school"),
        item("/stats/international/", "International", mode == "international"), sep,
        item("/stats/archives/", "Archives", mode == "archives"),
        item("/stats/credits", "Credits", mode == "credits")]}]
    game = play = None
    if sess:
        season, dynasty = sess.get("season"), sess.get("dynasty")
        base = f"/stats/college/{sid}/"
        if dynasty is not None:
            game = {"name": f"{dynasty.dynasty_name}, year {dynasty.current_year}",
                    "hub": f"/stats/dynasty/{sid}/", "sid": sid, "inside": inside}
        else:
            game = {"name": getattr(season, "name", "Season"), "hub": base, "sid": sid, "inside": inside}

        def rows(pages):
            return [item(base + slug, label, in_college and slug == here) for slug, label in pages]

        if season is not None:
            menus.append({"label": "Season", "items": rows(_SEASON_MENU)})
            menus.append({"label": "Stats", "items": rows(_STATS_MENU)})
        if season is not None:
            sub = parts[2] if mode == "my-team" and len(parts) > 2 else ""
            menus.append({"label": "My team", "items": [
                item("/stats/my-team/", "Team home", mode == "my-team" and sub == ""),
                item("/stats/my-team/retention", "Retention", sub == "retention"),
                item("/stats/my-team/portal", "Transfer portal", sub == "portal"),
                item("/stats/my-team/finalize", "Finalize and play", sub == "finalize")]})
        if dynasty is not None:
            menus.append({"label": "Dynasty", "items": [
                item(game["hub"], "Dynasty home", inside and mode == "dynasty"),
                item(base + "alumni", "Alumni", in_college and here == "alumni"),
                item(f"/stats/nil/{sid}/", "Finances and NIL", inside and mode == "nil")]})
        menus.append({"label": "Biscuit", "items": [
            item("/stats/biscuit", "Biscuit", mode == "biscuit"),
            item(base + "biscuit", "Bets on this season", in_college and here == "biscuit")]})
        try:
            if season is not None:
                from api import sim_jobs
                job = sim_jobs.get(sid)
                phase = sess.get("phase")
                if job is not None and job.running:
                    play = {"running": True, "href": base}
                elif phase == "regular":
                    play = {"what": "week", "label": f"Simulate week {season.get_last_completed_week() + 1}"}
                elif phase in _PLAY_STEPS:
                    play = dict(zip(("what", "label"), _PLAY_STEPS[phase]))
                if play is not None:
                    play["action"] = base + "advance"
        except Exception:
            play = None
    else:
        menus.append({"label": "Biscuit", "items": [item("/stats/biscuit", "Biscuit", mode == "biscuit")]})
    menus.append({"label": "Tools", "items": [
        item("/stats/search", "Search", mode == "search"),
        item("/stats/game-sim", "Quick game", mode == "game-sim"),
        item("/stats/charts", "Charts", mode == "charts"),
        item("/stats/compare", "Compare", mode == "compare"),
        item("/stats/export", "Export", mode == "export"),
        item("/stats/editor/", "Editor", mode == "editor")]})
    for m in menus:
        m["on"] = any(i.get("on") for i in m["items"])
    # A team, player or coach page is reached from many lists. It marks the
    # Season menu, so the bar still says which part of the game you are in.
    if in_college and not any(m["on"] for m in menus):
        for m in menus:
            m["on"] = m["label"] == "Season"
    return {"menus": menus, "game": game, "play": play}


templates.env.globals["menu_bar"] = _menu_bar


def _paginate(rows, request, per_page: int = LIST_PAGE, param: str = "page", anchor: str = ""):
    """Cut one page out of an already sorted list.

    Reads the page number from the query parameter `param` (bad or out of
    range values fall back to the nearest real page). Returns the rows on
    this page and a dict for the pager macro: page, pages, total, first,
    last, offset (add to loop.index for a rank), prev_url and next_url."""
    rows = list(rows)
    total = len(rows)
    pages = max(1, -(-total // per_page))
    try:
        page = int(request.query_params.get(param, "1") or 1)
    except (TypeError, ValueError):
        page = 1
    page = min(max(page, 1), pages)
    start = (page - 1) * per_page
    chunk = rows[start:start + per_page]

    def url(n):
        return _qs(request, **{param: n if n > 1 else None}) + anchor

    return chunk, {
        "page": page, "pages": pages, "total": total, "per_page": per_page,
        "offset": start, "first": start + 1 if chunk else 0, "last": start + len(chunk),
        "prev_url": url(page - 1) if page > 1 else "",
        "next_url": url(page + 1) if page < pages else "",
        "param": param,
    }


def _conf_rows(rows, conference, known, key: str = "conference"):
    """Filter rows to one conference. "Independent" picks rows whose
    conference is blank or not one of the league's conferences. Returns
    (rows, has_independents) so the select only offers independents when
    the league has some."""
    known = set(known or [])

    def conf_of(r):
        return (r.get(key) if isinstance(r, dict) else getattr(r, key, "")) or ""

    has_ind = any(conf_of(r) not in known for r in rows)
    if not conference:
        return list(rows), has_ind
    if conference == "Independent":
        return [r for r in rows if conf_of(r) not in known], has_ind
    return [r for r in rows if conf_of(r) == conference], has_ind


def _sort_rows(rows, key, desc: bool = True):
    """Sort dict rows by key at full precision. Missing or text values sort
    after numbers, so blanks never jump to the top."""
    def k(r):
        v = r.get(key) if isinstance(r, dict) else getattr(r, key, None)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return (0, -v if desc else v, "")
        if v is None or v == "":
            return (2, 0, "")
        return (1, 0, str(v).lower())
    return sorted(rows, key=k)


def _cached_season_awards(session):
    """Read the final honors package, never a midseason prediction."""
    from api.main import _finalized_college_honors
    return _finalized_college_honors(session)


def _compute_benchmarks(teams, keys):
    """Compute league percentile benchmarks (p25/median/p75/p90) for stat keys.

    Returns dict like {"epa": {"p25": -2.1, "med": 1.3, "p75": 5.0, "p90": 8.2}, ...}
    """
    benchmarks = {}
    for key in keys:
        vals = sorted(
            [t[key] for t in teams if isinstance(t.get(key), (int, float))],
        )
        n = len(vals)
        if n < 4:
            benchmarks[key] = None
            continue
        benchmarks[key] = {
            "p25": round(vals[n // 4], 2),
            "med": round(vals[n // 2], 2),
            "p75": round(vals[3 * n // 4], 2),
            "p90": round(vals[int(n * 0.9)], 2),
        }
    return benchmarks


def _game_benchmarks_from_season(season):
    """Collect per-game EPA/rating/VE from all completed games and return benchmarks."""
    cached = _cache_get(season, "benchmarks")
    if cached is not None:
        return cached
    per_game = []
    all_games = list(season.schedule) + list(season.playoff_bracket or []) + [
        bg.game for bg in (season.bowl_games or [])
    ]
    for g in all_games:
        fr = getattr(g, "full_result", None) or getattr(g, "_full_result", None)
        if not fr or not isinstance(fr, dict):
            continue
        stats = fr.get("stats", {})
        for side in ("home", "away"):
            s = stats.get(side)
            if not s:
                continue
            entry = {}
            epa_val = s.get("epa", 0)
            if isinstance(epa_val, dict):
                entry["epa"] = epa_val.get("total_epa", epa_val.get("wpa", 0))
            elif isinstance(epa_val, (int, float)):
                entry["epa"] = epa_val
            vm = s.get("viperball_metrics", {})
            if vm and vm.get("team_rating") is not None:
                entry["team_rating"] = vm["team_rating"]
            if vm and vm.get("ppd") is not None:
                entry["ppd"] = vm["ppd"]
            ve = s.get("viper_efficiency")
            if ve is not None:
                entry["viper_efficiency"] = ve
            ep = vm.get("explosive_plays") if vm else None
            if ep is not None:
                entry["explosive_plays"] = ep
            per_game.append(entry)
    if len(per_game) < 4:
        _cache_set(season, "benchmarks", {})
        return {}
    result = _compute_benchmarks(per_game, [
        "epa", "team_rating", "ppd", "viper_efficiency", "explosive_plays",
    ])
    _cache_set(season, "benchmarks", result)
    return result


# ── HOME ─────────────────────────────────────────────────────────────────

@router.api_route("/export/sessions.json", methods=["GET", "HEAD"])
def export_sessions():
    """Active session ids (college + pro). For the vroomtv hub: gives it
    handles to ask /export/<sid>/standings.json against."""
    api = _get_api()
    return {
        "college": [{"session_id": sid, "name": getattr(s.get("season"), "name", "Season")}
                    for sid, s in api["sessions"].items() if s.get("season") is not None],
        "pro": [{"key": k} for k in api["pro_sessions"]],
    }


@router.api_route("/export/college/{session_id}/standings.json", methods=["GET", "HEAD"])
def export_college_standings(session_id: str):
    """Computed KenPom-style standings — adjusted offensive/defensive
    efficiency, tempo, luck. Pre-rolled the same way kenpom.html renders;
    avoids re-deriving them in the hub."""
    api = _get_api()
    sess = api["get_session"](session_id)
    if not sess:
        from fastapi import HTTPException
        raise HTTPException(status_code=404)
    season = api["require_season"](sess)
    return {"session_id": session_id,
            "season": getattr(season, "name", "Season"),
            "standings": _standings_export_rows(api, season)}


def _standings_export_rows(api, season):
    rows = api["serialize_standings"](season)
    out = []
    for s in rows:
        kp = s.get("kenpom", {})
        out.append({
            "team": s.get("team") or s.get("team_name"),
            "conference": s.get("conference", ""),
            "wins": s.get("wins", 0), "losses": s.get("losses", 0),
            # Team efficiency from TeamRecord.kenpom_metrics (engine/season.py):
            # points per 10 drives for and against, their difference, plays
            # per game, and luck (wins minus Pythagorean wins). The ratings
            # are not opponent adjusted; earlier versions of this export
            # asked for adj_o, adj_d, tempo and em, which that method never
            # produced, so those columns were always empty.
            "raw_o": kp.get("raw_o"), "raw_d": kp.get("raw_d"),
            "net_rating": kp.get("net_rating"), "tempo": kp.get("adj_tempo"),
            "stop_rate": kp.get("stop_rate"), "pythag_wins": kp.get("pythag_wins"),
            "luck": kp.get("luck"), "dtw_xwins": kp.get("dtw_xwins"), "dtw_luck": kp.get("dtw_luck"),
        })
    return out


# Open to any origin so an Observable notebook can fetch these straight from
# the site. They are read only and hold nothing private.
_DATA_HEADERS = {"Access-Control-Allow-Origin": "*", "Cache-Control": "no-store"}


def _analytics_training(season, games):
    """The analytics portal's state value model for this season, cached."""
    from stats_site.analytics_portal import fit_session_model
    training = _cache_get(season, "analytics_portal_training")
    if training is None:
        training = fit_session_model(games)
        # Only retain the latest model for this season, not each weekly snapshot.
        for cache_key in list(_season_cache):
            if cache_key[0] == id(season) and cache_key[-1] == "analytics_portal_training":
                _season_cache.pop(cache_key, None)
        _cache_set(season, "analytics_portal_training", training)
    return training


def _data_base(request, session_id):
    return f"{request.url.scheme}://{request.url.netloc}/stats/data/college/{session_id}"


@router.api_route("/data/college/{session_id}/digest.md", methods=["GET", "HEAD"])
def data_digest(request: Request, session_id: str, week: str = "", team: str = ""):
    """A short readable summary of the season for an AI agent or a person:
    league numbers, standings, analytics, coaching decisions, the new roles,
    outliers and the addresses of every full table."""
    from fastapi.responses import Response
    from stats_site.agent_digest import build_digest
    from stats_site.analytics_portal import games_for
    from stats_site.data_export import TABLES
    api = _get_api()
    sess = api["get_session"](session_id)
    if not sess:
        raise HTTPException(status_code=404)
    season = api["require_season"](sess)
    games = list(games_for(season, session_id))
    text = build_digest(
        season, session_id, week=week or None, team=team or None,
        base_url=_data_base(request, session_id),
        standings_rows=_standings_export_rows(api, season),
        player_agg=[dict(p) for p in _cached_college_player_agg(season)],
        training=_analytics_training(season, games), tables=TABLES)
    name = "viperball-digest" + (f"-week{week}" if week else "") + ".md"
    return Response(text, media_type="text/markdown; charset=utf-8",
                    headers={**_DATA_HEADERS, "Content-Disposition": f'inline; filename="{name}"'})


@router.api_route("/data/college/{session_id}/", methods=["GET", "HEAD"])
def data_index(request: Request, session_id: str):
    """Every data table for a season, with its CSV and JSON address."""
    from stats_site.data_export import TABLES
    from fastapi.responses import JSONResponse
    api = _get_api()
    sess = api["get_session"](session_id)
    if not sess:
        raise HTTPException(status_code=404)
    season = api["require_season"](sess)
    base = _data_base(request, session_id)
    return JSONResponse({
        "session_id": session_id,
        "season": getattr(season, "name", "Season"),
        "digest": f"{base}/digest.md",
        "filters": "Add ?week=N or ?team=Name to any table or the digest.",
        "completed_games": _completed_games(season),
        "note": ("No games have been played yet. Tables built from games (games, team_games, player_games, "
                 "plays, drives and the analytics tables) are empty lists until the first week is simulated; "
                 "players lists the rosters with no totals.") if not _completed_games(season) else "",
        "fantasy": {"week": _fantasy_week_no(sess, season), "rules": f"{base}/fantasy_rules.json",
                    "pool": f"{base}/fantasy_pool.json", "results": f"{base}/fantasy_results.json"},
        "mcp": f"{request.url.scheme}://{request.url.netloc}/mcp",
        "tables": [{"name": k, "about": v, "csv": f"{base}/{k}.csv", "json": f"{base}/{k}.json"}
                   for k, v in TABLES.items()],
    }, headers=_DATA_HEADERS)


def _fantasy_week_no(sess, season):
    try:
        from engine import dq_service
        return dq_service.fantasy_week(sess, season)[0]
    except Exception:
        return None


def _data_rows(api, season, session_id, table, week="", team=""):
    """The rows of one export table. Shared by the data routes and the MCP server."""
    from stats_site import data_export as dx
    week, team = str(week or ""), str(team or "")
    wk = week or None
    if table.startswith("analytics_") and table[len("analytics_"):] in dx.ANALYTICS_TABLES:
        from stats_site.analytics_portal import build_report, games_for
        games = list(games_for(season, session_id))
        view = table[len("analytics_"):]
        filters = {"week": week, "team": team, "scope": "all"}
        return build_report(games, view, filters, getattr(season, "team_conferences", {}) or {},
                            _analytics_training(season, games))["rows"]
    if table == "standings":
        return [r for r in _standings_export_rows(api, season) if not team or r["team"] == team]
    if table in ("rosters", "schedule", "fantasy_pool", "fantasy_results"):
        from stats_site import league_data as ld
        if table == "rosters":
            return list(ld.roster_rows(season, team or None))
        if table == "schedule":
            return list(ld.schedule_rows(season, int(week) if week.isdigit() else None, team or None))
        if table == "fantasy_results":
            return [r for r in ld.fantasy_results_rows(session_id) if not week or str(r["week"]) == week]
        sess = api["get_session"](session_id)
        return [r for r in ld.fantasy_pool_rows(sess, season, session_id) if not team or r["team"] == team]
    if table == "players":
        rows = list(dx.players_rows(_cached_college_player_agg(season), team or None))
        # Before any game is played there are no season totals yet: list the
        # rosters, so the table is never empty for a season with teams.
        return rows or list(dx.roster_rows(season, team or None))
    return list(getattr(dx, table + "_rows")(season, session_id, wk, team or None))


def _completed_games(season) -> int:
    return sum(1 for g in getattr(season, "schedule", []) or [] if g.completed)


@router.api_route("/data/college/{session_id}/{table}.{fmt}", methods=["GET", "HEAD"])
def data_table(session_id: str, table: str, fmt: str, week: str = "", team: str = ""):
    """One flat season table as CSV or JSON. Built for Observable notebooks,
    spreadsheets and scripts: one row per record, one value per column."""
    from stats_site import data_export as dx
    from fastapi.responses import JSONResponse, Response
    if table == "fantasy_rules" and fmt == "json":
        from stats_site.league_data import fantasy_rules
        return JSONResponse(fantasy_rules(), headers=_DATA_HEADERS)
    if table not in dx.TABLES or fmt not in ("csv", "json"):
        raise HTTPException(status_code=404)
    api = _get_api()
    sess = api["get_session"](session_id)
    if not sess:
        raise HTTPException(status_code=404)
    season = api["require_season"](sess)
    rows = _data_rows(api, season, session_id, table, week, team)
    if fmt == "json":
        return JSONResponse(rows, headers=_DATA_HEADERS)
    name = f"viperball-{table}" + (f"-week{week}" if week else "") + ".csv"
    return Response(dx.to_csv(rows), media_type="text/csv",
                    headers={**_DATA_HEADERS, "Content-Disposition": f'inline; filename="{name}"'})


@router.get("/", response_class=HTMLResponse)
def stats_home(request: Request):
    college = _find_all_sessions()
    pro = _find_all_pro_sessions()
    wvl = _find_all_wvl_sessions()
    fiv_data = _get_fiv_data()
    fiv_rankings = _get_fiv_rankings()

    # Load archived seasons
    archives = []
    list_fn, load_fn = _get_archives()
    if list_fn:
        try:
            for meta in list_fn():
                archives.append(meta)
        except Exception:
            pass

    # Load all saved data from DB (may include leagues no longer in memory)
    all_saved = _get_all_saved_data()

    # Compute last_updated from the most recent completed game across sessions
    last_updated = None
    api = _get_api()
    for sid, sess in api["sessions"].items():
        season = sess.get("season")
        if season:
            games_played = sum(1 for g in season.schedule if g.completed)
            if games_played > 0:
                last_week = season.get_last_completed_week()
                last_updated = f"Through Week {last_week} ({games_played} games)"

    return templates.TemplateResponse("home.html", _ctx(
        request,
        section="home",
        college_sessions=college,
        pro_sessions=pro,
        wvl_sessions=wvl,
        fiv_data=fiv_data,
        fiv_rankings=fiv_rankings,
        archives=archives,
        all_saved=all_saved,
        last_updated=last_updated,
    ))


# ── DELETE SAVED DATA ────────────────────────────────────────────────────

@router.delete("/api/saved/{save_type}/{save_key}")
def delete_saved_data(save_type: str, save_key: str):
    """Delete a saved item from the database."""
    from engine.db import delete_blob
    allowed_types = {
        "pro_league", "dynasty", "wvl_season",
        "season_archive", "league_archive", "college",
    }
    if save_type not in allowed_types:
        raise HTTPException(400, f"Cannot delete save type: {save_type}")
    delete_blob(save_type, save_key)
    # Also clean up associated metadata
    if save_type == "pro_league":
        delete_blob("dq_manager", save_key)
    elif save_type == "season_archive":
        delete_blob("season_archive_meta", save_key)
    return {"ok": True}


# ── COLLEGE ──────────────────────────────────────────────────────────────

@router.get("/college/", response_class=HTMLResponse)
def college_index(request: Request):
    sessions = _find_all_sessions()
    return templates.TemplateResponse("college/index.html", _ctx(
        request, section="college", sessions=sessions,
    ))


# ── Generic action route ─────────────────────────────────────────────────
# Every control that used to live in the /app React workbench posts here.
# The form names the API endpoint it wants (_path, optional _method) and the
# page to return to (_back). The body is built from the other fields:
#   name            -> string
#   name:int / :float / :bool / :json  -> typed value; name:csv -> list
#   name[]          -> list (repeat the field)
#   a.b             -> nested object {"a": {"b": ...}}
# Blank typed fields are left out, so the API's own defaults apply.
# _pre names an endpoint to POST first (e.g. "/sessions"); its JSON reply is
# used to fill {placeholders} in _path and _next. The API stays the only place
# any game rule lives; this route only translates a form into a request.

_ACTION_PREFIXES = ("/sessions", "/api/", "/archives/")


def _form_to_body(form):
    import json as _json
    body = {}
    for key, raw in form.multi_items():
        if key.startswith("_"):
            continue
        name, _, typ = key.partition(":")
        is_list = name.endswith("[]")
        if is_list:
            name = name[:-2]
        val = raw
        if typ:
            if raw == "":
                continue
            if typ == "int":
                val = int(raw)
            elif typ == "float":
                val = float(raw)
            elif typ == "bool":
                val = str(raw).lower() in ("1", "true", "on", "yes")
            elif typ == "json":
                val = _json.loads(raw)
            elif typ == "csv":
                val = [x.strip() for x in raw.split(",") if x.strip()]
        parts = name.split(".")
        node = body
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        leaf = parts[-1]
        if is_list:
            if val != "":
                node.setdefault(leaf, []).append(val)
        else:
            node[leaf] = val
    return body


async def _api_call(method, path, body=None):
    import httpx
    from api.main import app as api_app
    # An error inside the API comes back as a 500 response the page can
    # report, not an exception that breaks the page.
    transport = httpx.ASGITransport(app=api_app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://internal", timeout=None) as c:
        kw = {"json": body} if (body is not None and method != "GET") else {}
        r = await c.request(method, path, **kw)
    try:
        data = r.json()
    except Exception:
        data = {}
    return r.status_code, data


@router.post("/do")
async def stats_do(request: Request):
    from starlette.responses import RedirectResponse
    from urllib.parse import quote
    form = await request.form()
    back = form.get("_back") or "/stats/"
    method = (form.get("_method") or "POST").upper()
    # Form values are available to _next as {field_name} (dots and type tags dropped).
    fill = {k.split(':')[0].replace('.', '_'): v for k, v in form.items() if not k.startswith('_') and isinstance(v, str)}
    pre = form.get("_pre")
    if pre:
        code, data = await _api_call("POST", pre, {})
        if code >= 400:
            msg = data.get("detail") if isinstance(data, dict) else None
            return RedirectResponse(f"{back}{'&' if '?' in back else '?'}err={quote(str(msg or code))}", status_code=303)
        if isinstance(data, dict):
            fill.update({k: v for k, v in data.items() if isinstance(v, (str, int, float))})
    path = (form.get("_path") or "").format(**fill)
    if not path.startswith(_ACTION_PREFIXES):
        raise HTTPException(400, "Unknown action")
    body = _form_to_body(form)
    code, data = await _api_call(method, path, body if body or method in ("POST", "PATCH", "PUT") else None)
    if isinstance(data, dict):
        fill.update({k: v for k, v in data.items() if isinstance(v, (str, int, float))})
    if code >= 400:
        msg = data.get("detail") if isinstance(data, dict) else None
        if isinstance(msg, list):
            msg = "; ".join(str(m.get("msg", m)) for m in msg)
        target = back
        return RedirectResponse(f"{target}{'&' if '?' in target else '?'}err={quote(str(msg or f'Error {code}'))}", status_code=303)
    m = re.match(r"/sessions/([0-9a-f-]{36})(/|$)", path)
    saved = True
    if m and method != "DELETE":
        saved = await run_in_threadpool(_save_session, m.group(1))
    nxt = form.get("_next")
    target = nxt.format(**{k: quote(str(v), safe='') for k, v in fill.items()}) if nxt else back
    ok = form.get("_ok")
    if not saved:
        target = f"{target}{'&' if '?' in target else '?'}err={quote(_SAVE_FAILED)}"
    elif ok:
        target = f"{target}{'&' if '?' in target else '?'}ok={quote(ok)}"
    return RedirectResponse(target, status_code=303)


# ── Saves (replaces the workbench's Saves & Experiments page) ──────────────

def _about() -> dict:
    """Credits and version. `about.json` at the repo root is the one place the
    credits live; the desktop build reads the same file for the Mac About panel
    and the Windows file details. A built copy also carries build-info.json.
    A copy run from source has no version to show."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        with open(os.path.join(root, "about.json"), encoding="utf-8") as fp:
            out = json.load(fp)
    except (OSError, ValueError):
        out = {"name": "Viperball", "credits": []}
    try:
        with open(os.path.join(root, "build-info.json"), encoding="utf-8") as fp:
            out["build_info"] = json.load(fp)
    except (OSError, ValueError):
        out["build_info"] = None
    return out


@router.get("/credits", response_class=HTMLResponse)
def credits_page(request: Request):
    # Credits have a page of their own. They are never put on the logo.
    return templates.TemplateResponse("credits.html", _ctx(request, section="credits", about=_about()))


@router.get("/saves", response_class=HTMLResponse)
def saves_page(request: Request):
    from api.saves_api import list_all_saves
    rows = []
    for sv in list_all_saves():
        d = sv.model_dump() if hasattr(sv, "model_dump") else dict(sv)
        sep = d["id"].find("::")
        d["type"], d["key"] = d["id"][:sep], d["id"][sep + 2:]
        rows.append(d)
    # Each row holds its own edit form, so 25 to a page.
    modes = sorted({(r.get("mode") or "") for r in rows} - {""})
    mode = request.query_params.get("mode", "")
    if mode:
        rows = [r for r in rows if r.get("mode") == mode]
    if request.query_params.get("sort") == "size":
        rows.sort(key=lambda r: r.get("sizeMb") or 0, reverse=True)
    storage = None
    try:
        from engine.db import disk_status
        ds = disk_status()
        if ds.get("free_mb") is not None and ds.get("total_mb"):
            used = ds["total_mb"] - ds["free_mb"]
            room = ds["free_mb"] + (ds.get("reusable_mb") or 0)
            storage = {**ds, "used_mb": used, "room_mb": room, "low": room < max(150.0, ds["total_mb"] * 0.1)}
    except Exception:
        storage = None
    page_rows, pager = _paginate(rows, request, per_page=25)
    return templates.TemplateResponse("saves.html", _ctx(
        request, section="saves", saves=page_rows, pager=pager, storage=storage,
        sort=request.query_params.get("sort", ""),
        modes=[(m, m.capitalize()) for m in modes], mode=mode))


# ── College season controls (replace the /app workbench's League hub) ──
# These forms call the same API functions the React workbench called, then
# send the browser back to the page it came from. No second implementation:
# every rule about phases and request shapes stays in api/main.py.

def _playbook_editor(request, book=None, key="", error=None, status=200,
                     import_text="", load_library=True):
    from engine.custom_playbooks import VERSION, list_books, same_look_options
    from engine.playbook_catalog import get_package, get_scheme_family, vocabulary
    from engine.game_engine import DEFENSE_STYLES, OFFENSE_STYLES, ViperballEngine
    from engine.team_installation import MAX_PACKAGES

    schools = {}
    packages = {}
    for side, styles in (("offense", OFFENSE_STYLES), ("defense", DEFENSE_STYLES)):
        schools[side] = [get_scheme_family(side, school) for school in styles]
        for school in schools[side]:
            for pid in school["packages"]:
                if pid in packages:
                    continue
                package = get_package(pid)
                from engine.cross_code import POSTURES as _XC_POSTURES
                from engine.defensive_personnel import POSTURES as _DP_POSTURES
                from engine.twist_hitop import POSTURES as _TW_POSTURES
                posture = {**ViperballEngine._DEFENSIVE_PACKAGE_POSTURES, **_XC_POSTURES,
                           **_DP_POSTURES, **_TW_POSTURES}.get(pid)
                if posture:
                    package["alignment"], _, package["focus"] = posture
                packages[pid] = package
    return templates.TemplateResponse("playbooks.html", _ctx(
        request, section="tools", books=list_books() if load_library else [],
        book=book or {}, book_id=key,
        schools=schools, packages=packages, vocabulary=vocabulary(),
        book_version=VERSION, same_look_options=same_look_options({
            pid: package for pid, package in packages.items() if package["side"] == "offense"
        }),
        max_packages=MAX_PACKAGES, error=error, import_text=import_text,
    ), status_code=status)


@router.get("/playbooks", response_class=HTMLResponse)
def playbook_editor(request: Request, edit: str = ""):
    from engine.custom_playbooks import get_book
    try:
        book = get_book(edit) if edit else None
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _playbook_editor(request, book, edit)


@router.post("/playbooks", response_class=HTMLResponse)
async def playbook_save(request: Request):
    from engine.custom_playbooks import LEGACY_VERSION, VERSION, save_book
    form = await request.form()
    key = str(form.get("book_id") or "")
    use_budget = form.get("practice_budget") == "1" or form.get("version") == str(VERSION)
    book = {"version": VERSION if use_budget else LEGACY_VERSION,
            "name": str(form.get("name") or ""),
            "side": str(form.get("side") or ""), "school": str(form.get("school") or ""),
            "packages": [str(pid) for pid in form.getlist("packages")],
            "preferred": str(form.get("preferred") or "") or None}
    if use_budget:
        book["practice_focus"] = str(form.get("practice_focus") or "") or None
        book["same_look_pairs"] = [
            {"formation": formation, "packages": members}
            for formation, *members in (str(value).split("|") for value in form.getlist("same_look_pairs"))
        ]
    try:
        key = await run_in_threadpool(save_book, book, key or None)
    except ValueError as exc:
        return _playbook_editor(request, book, key, str(exc), 400)
    except sqlite3.Error:
        _logger.exception("Could not save a Cookbook playbook")
        return _playbook_editor(
            request, book, key,
            error="The playbook could not be saved. Your draft is still here. Try saving again.",
            status=503, load_library=False,
        )
    return RedirectResponse(f"/stats/playbooks?edit={key}", status_code=303)


@router.post("/playbooks/import", response_class=HTMLResponse)
async def playbook_import(request: Request):
    from engine.custom_playbooks import validate_book
    form = await request.form()
    raw = str(form.get("playbook_json") or "")
    try:
        if len(raw) > 8192:
            raise ValueError("Playbook imports are limited to 8 KB.")
        try:
            data = json.loads(raw)
        except (ValueError, RecursionError) as exc:
            raise ValueError("Enter a valid playbook JSON document.") from exc
        book = validate_book(data)
    except ValueError as exc:
        return _playbook_editor(request, error=str(exc), status=400, import_text=raw[:8192])
    return _playbook_editor(request, book)


@router.get("/playbooks/{book_id}/export")
def playbook_export(book_id: str):
    from engine.custom_playbooks import get_book
    try:
        book = get_book(book_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return JSONResponse(book, headers={"Content-Disposition": 'attachment; filename="viperball-playbook.json"'})


def _book_choices(form, prefix=""):
    return {side: str(form.get(f"{prefix}{side}_book") or "")
            for side in ("offense", "defense") if form.get(f"{prefix}{side}_book")}


_TEAM_CARDS = None


_MARKET_LABEL = {"mega": "Very large", "large": "Large", "medium": "Medium", "small": "Small"}
_MARKET_ORDER = ["small", "medium", "large", "mega"]
_ACADEMIC_LABEL = {"elite_academic": "Elite", "high_academic": "High", "above_average": "Above average",
                   "standard": "Standard", "flexible": "Flexible"}
_ACADEMIC_ORDER = ["flexible", "standard", "above_average", "high_academic", "elite_academic"]


def _team_cards():
    """Every school as a card for the school grid: identity, colors and the
    institutional facts that hold in every new game (conference and its tier,
    home market, academics, recruiting home region, protected rivals), with
    national and conference comparisons. Ratings come from the team file and
    only describe the team the quick game plays; new seasons and dynasties
    build fresh rosters, so their pages leave ratings out. Built once."""
    global _TEAM_CARDS
    if _TEAM_CARDS is not None:
        return _TEAM_CARDS
    import json as _json
    from api.main import get_available_teams
    from engine.geography import STATE_TO_BASE_REGION
    from engine.nil_system import estimate_market_tier
    from engine.recruiting import get_academic_tier
    try:
        from scripts.generate_rosters import CONFERENCE_TIERS
    except Exception:  # pragma: no cover
        CONFERENCE_TIERS = {}
    try:
        from engine.game_engine import load_team_from_json
        from stats_site.team_ratings import card_ratings
    except Exception:  # pragma: no cover
        load_team_from_json = None
    rivals = {}
    try:
        rpath = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "rivalries.json")
        with open(rpath) as f:
            for r in _json.load(f).get("protected_rivalries", []):
                a, b, nm = r.get("team_a"), r.get("team_b"), r.get("name") or ""
                if a and b:
                    rivals.setdefault(a, []).append({"vs": b, "name": nm})
                    rivals.setdefault(b, []).append({"vs": a, "name": nm})
    except Exception:
        rivals = {}
    cards = []
    for t in sorted(get_available_teams(), key=lambda t: t.get("name", "")):
        name = t.get("name", "")
        raw = {}
        try:
            with open(t["file"]) as f:
                raw = _json.load(f)
        except Exception:
            raw = {}
        ratings = []
        if load_team_from_json and t.get("file"):
            try:
                ratings = card_ratings(load_team_from_json(t["file"]))
            except Exception:
                ratings = []
        state = t.get("state") or ""
        conf = t.get("conference") or ""
        try:
            acad = get_academic_tier(name, team_data=raw)
        except Exception:
            acad = "standard"
        colors = (_team_colors(name) or ["#3a3f48"])[:2]
        if len(colors) < 2:
            colors.append("#16181d")
        cards.append({"key": t.get("key"), "name": name, "abbr": t.get("abbreviation") or "",
                      "mascot": t.get("mascot") or "", "conf": conf,
                      "city": t.get("city") or "", "state": state,
                      "town": ", ".join(x for x in (t.get("city"), state) if x),
                      "colors": colors, "ratings": ratings,
                      "tier": CONFERENCE_TIERS.get(conf, 0),
                      "market": estimate_market_tier(state) if state else "medium",
                      "academics": acad,
                      "region": STATE_TO_BASE_REGION.get(state, ""),
                      "rivals": rivals.get(name, [])})
    # Comparisons: share of programs nationally with a smaller market or
    # lower academic tier, and academic place inside the conference.
    n = len(cards) or 1
    for key, order in (("market", _MARKET_ORDER), ("academics", _ACADEMIC_ORDER)):
        ranks = [order.index(c[key]) if c[key] in order else 0 for c in cards]
        for c, r in zip(cards, ranks):
            c[key + "_pct"] = round(100 * sum(1 for x in ranks if x < r) / n)
    by_conf = {}
    for c in cards:
        by_conf.setdefault(c["conf"], []).append(c)
    for members in by_conf.values():
        def acad_key(c):
            return (_ACADEMIC_ORDER.index(c["academics"]) if c["academics"] in _ACADEMIC_ORDER else 0)
        ordered = sorted(members, key=acad_key, reverse=True)
        for c in members:
            c["academics_conf_rank"] = 1 + sum(1 for o in ordered if acad_key(o) > acad_key(c))
            c["conf_size"] = len(members)
    for c in cards:
        c["market_label"] = _MARKET_LABEL.get(c["market"], c["market"].title())
        c["academics_label"] = _ACADEMIC_LABEL.get(c["academics"], c["academics"].replace("_", " ").title())
    _TEAM_CARDS = cards
    return cards


def _setup_data():
    """Defaults every setup form needs: conference alignment, styles, archetypes."""
    from api.main import conference_defaults, list_styles, program_archetypes
    from engine.custom_playbooks import choice_books
    confs = conference_defaults()["conferences"]
    teams = sorted({t for members in confs.values() for t in members})
    return {
        "conferences": confs,
        "teams": teams,
        "styles": list_styles(),
        "archetypes": program_archetypes()["archetypes"],
        "playbooks": choice_books(),
    }


def _form_mix(form):
    """The nations editor form (templates/_nationality_editor.html) as
    {nation key: percent}. An unchecked nation counts as 0."""
    mix = {}
    for name, value in form.multi_items():
        if not name.startswith("pct__"):
            continue
        key = name[5:]
        try:
            pct = float(value or 0)
        except ValueError:
            pct = 0.0
        mix[key] = pct if form.get("on__" + key) else 0.0
    return mix


def _form_conferences(form):
    """conf__<team> fields -> {conference: [teams]} (None if the form had none)."""
    out = {}
    for key, val in form.multi_items():
        if key.startswith("conf__") and val:
            out.setdefault(val, []).append(key[len("conf__"):])
    return out or None


NEW_PROGRAM_SLOTS = 4


def _form_new_programs(form):
    """np<i>_ fields -> program specs for CreateSeasonRequest. Slots without
    a name are skipped."""
    out = []
    for i in range(NEW_PROGRAM_SLOTS):
        p = f"np{i}_"
        name = (form.get(p + "team_name") or "").strip()
        if not name:
            continue
        out.append({
            "team_name": name,
            "conference": form.get(p + "conference") or "",
            "abbreviation": form.get(p + "abbreviation") or "",
            "mascot": form.get(p + "mascot") or "",
            "city": form.get(p + "city") or "",
            "state": form.get(p + "state") or "",
            "program_archetype": form.get(p + "program_archetype") or None,
            "colors": [form.get(p + "color1") or "", form.get(p + "color2") or ""],
            "coach": form.get(p + "coach") == "1",
        })
    return out


BOWL_GAMES = 16


def _form_bowls(form, default=BOWL_GAMES):
    """The bowls checkbox: on means the full slate of 16, off means none.
    An older form that still posts bowl_count keeps working."""
    if "bowl_count" in form:
        return _form_int(form, "bowl_count", default)
    return BOWL_GAMES if form.get("bowls") == "1" else 0


def _form_int(form, key, default):
    try:
        return int(form.get(key) or default)
    except (TypeError, ValueError):
        return default


@router.get("/college/new", response_class=HTMLResponse)
def college_new_form(request: Request):
    return templates.TemplateResponse("college/new.html", _ctx(
        request, section="college", playoff_sizes=[4, 8, 12, 16, 24, 32], **_setup_data(),
        team_cards=_team_cards(), new_program_slots=NEW_PROGRAM_SLOTS,
    ))


@router.post("/college/new")
async def college_new_submit(request: Request):
    from starlette.responses import RedirectResponse
    from urllib.parse import quote
    from api.main import create_session, create_season_endpoint, CreateSeasonRequest
    form = await request.form()
    human, configs, playbooks = [], {}, {}
    for i in range(4):
        team = form.get(f"human_{i}")
        if team and team not in human:
            human.append(team)
            choices = _book_choices(form, f"h{i}_")
            if choices:
                playbooks[team] = choices
            configs[team] = {
                "offense_style": form.get(f"h{i}_offense_style") or "balanced",
                "defense_style": form.get(f"h{i}_defense_style") or "swarm",
                "st_scheme": form.get(f"h{i}_st_scheme") or "aces",
                **{f"delta_{u}": form.get(f"h{i}_delta_{u}") for u in ("ppo", "ppd", "pko", "pkd")
                   if form.get(f"h{i}_delta_{u}")},
            }
    confs = _form_conferences(form)
    from api.main import conference_size_problem
    problem = confs and conference_size_problem(confs)
    if problem:
        return RedirectResponse(f"/stats/college/new?err={quote(problem)}", status_code=303)
    custom = _form_new_programs(form)
    for spec in custom:
        if spec.pop("coach", False) and spec["team_name"] not in human and len(human) < 4:
            human.append(spec["team_name"])
    req = CreateSeasonRequest(
        name=(form.get("name") or "2026 CVL Season").strip(),
        playoff_size=_form_int(form, "playoff_size", 8),
        bowl_count=_form_bowls(form),
        ai_seed=_form_int(form, "ai_seed", 0),
        history_years=_form_int(form, "history_years", 0),
        human_teams=human,
        human_configs=configs,
        playbooks=playbooks,
        computer_playbooks=form.get("computer_playbooks") == "1",
        keep_play_by_play=form.get("keep_play_by_play") == "1",
        bonus_possessions=form.get("bonus_possessions") == "1",
        seventh_down_flags=form.get("seventh_down_flags") == "1",
        elects=form.get("elects") == "1",
        conferences=confs,
        num_conferences=len(confs) if confs else 10,
        custom_programs=custom or None,
    )
    sid = create_session()["session_id"]
    try:
        create_season_endpoint(sid, req)
    except HTTPException as e:
        return RedirectResponse(f"/stats/college/new?err={quote(str(e.detail))}", status_code=303)
    return RedirectResponse(f"/stats/college/{sid}/", status_code=303)


# ─── One-off game simulator, run comparison, export ──────────────────────────

_ONEOFF_GAMES: dict = {}


@router.get("/game-sim", response_class=HTMLResponse)
def game_sim_page(request: Request):
    from api.main import get_available_teams, WEATHER_CONDITIONS
    teams = sorted(get_available_teams(), key=lambda t: t.get("name", ""))
    weather = [(k, v.get("label", k)) for k, v in WEATHER_CONDITIONS.items()]
    recent = [
        {"id": gid, "home": g["home_team"], "away": g["away_team"],
         "home_score": g["home_score"], "away_score": g["away_score"]}
        for gid, g in reversed(list(_ONEOFF_GAMES.items()))
    ]
    import random as _r
    return templates.TemplateResponse("game_sim.html", _ctx(
        request, section="tools", teams=teams, weather=weather, recent=recent,
        team_cards=_team_cards(), stadium=f"/stats/static/stadiums/stadium_{_r.randrange(250):03d}.png",
        picks=_r.sample([t["key"] for t in teams], 2) if len(teams) > 1 else ["", ""],
    ))


@router.post("/game-sim")
async def game_sim_run(request: Request):
    import uuid
    from urllib.parse import quote
    from starlette.responses import RedirectResponse
    from api.main import simulate, SimulateRequest
    form = await request.form()
    home, away = form.get("home"), form.get("away")
    if not home or not away or home == away:
        return RedirectResponse("/stats/game-sim?err=" + quote("Pick two different teams"), status_code=303)
    seed = _form_int(form, "seed", 0)
    try:
        res = await simulate(SimulateRequest(home=home, away=away, seed=seed or None,
                                             weather=form.get("weather") or "clear"))
    except HTTPException as e:
        return RedirectResponse("/stats/game-sim?err=" + quote(str(e.detail)), status_code=303)
    fs = res.get("final_score", {})
    gid = uuid.uuid4().hex[:8]
    _ONEOFF_GAMES[gid] = {
        "week": 0, "completed": True,
        "home_team": fs.get("home", {}).get("team", home),
        "away_team": fs.get("away", {}).get("team", away),
        "home_score": fs.get("home", {}).get("score"),
        "away_score": fs.get("away", {}).get("score"),
        "has_full_result": True, "full_result": res,
    }
    while len(_ONEOFF_GAMES) > 25:
        _ONEOFF_GAMES.pop(next(iter(_ONEOFF_GAMES)))
    return RedirectResponse(f"/stats/game-sim/{gid}", status_code=303)


@router.get("/game-sim/{game_id}", response_class=HTMLResponse)
def game_sim_result(request: Request, game_id: str):
    game = _ONEOFF_GAMES.get(game_id)
    if not game:
        raise HTTPException(404, "That game is gone. Sim another one.")
    fr = game["full_result"]
    _normalize_box_score_stats(fr)
    analysis_text = None
    try:
        from analyze_game import analyze_game_data
        analysis_text = analyze_game_data(fr)
    except Exception:
        pass
    return templates.TemplateResponse("college/game.html", _ctx(
        request, section="tools", session_id="", oneoff=True, fw=width_report.game_report(fr),
        game=game, week=0, game_idx=0, bowl_name=None, is_playoff=False,
        analysis_text=analysis_text, tactics=_game_tactics(None, fr, game["home_team"], game["away_team"]),
        stadium_url=_stadium_url_for(game["home_team"]),
        benchmarks=None, tape=_game_tape_parts(None, fr, game),
    ))


def _game_tape_parts(season, fr, game_data):
    """Recap, line score and the field tape for college/game.html (stats_site/game_tape.py)."""
    if not fr or not isinstance(game_data, dict):
        return {}
    from stats_site import game_tape
    teams = getattr(season, "teams", None) or {}
    abbr, mascots = {}, {}
    for side in ("home", "away"):
        t = teams.get(game_data.get(f"{side}_team"))
        if t is not None:
            abbr[side] = getattr(t, "abbreviation", "") or ""
            mascots[side] = getattr(t, "mascot", "") or ""
    faces, coaches = {"home": {}, "away": {}}, {}
    if season is not None:
        try:
            fm = _face_map(season)
            staffs = getattr(season, "coaching_staffs", None) or {}
            for side in ("home", "away"):
                tname = game_data.get(f"{side}_team")
                faces[side] = {pname: url for (t, pname), url in fm.items() if t == tname and url}
                card = (staffs.get(tname) or {}).get("head_coach")
                if card is not None:
                    coaches[side] = {"name": f"{card.first_name} {card.last_name}".strip(),
                                     "face": _coach_face_url_for(card.coach_id, getattr(card, "gender", ""),
                                                                 tname, getattr(card, "age", 0))}
        except Exception:
            logging.getLogger(__name__).exception("tape faces failed")
    try:
        return game_tape.build(fr, game_data, abbr=abbr, mascots=mascots, faces=faces, coaches=coaches)
    except Exception:
        logging.getLogger(__name__).exception("game tape failed")
        return {}


@router.get("/compare", response_class=HTMLResponse)
def compare_runs(request: Request):
    api = _get_api()
    sessions = _find_all_sessions()
    picked = [sid for sid in request.query_params.getlist("run") if sid in api["sessions"]]
    runs, rows = [], {}
    for sid in picked:
        season = api["require_season"](api["get_session"](sid))
        runs.append({"sid": sid, "name": getattr(season, "name", sid[:6])})
        for st in api["serialize_standings"](season):
            team = st.get("team_name")
            row = rows.setdefault(team, {"team": team, "conference": st.get("conference", ""), "runs": {}})
            row["runs"][sid] = (st.get("wins", 0), st.get("losses", 0))
    table = []
    for row in rows.values():
        wins = [w for w, _ in row["runs"].values()]
        row["spread"] = (max(wins) - min(wins)) if len(wins) > 1 else 0
        table.append(row)
    table.sort(key=lambda r: (-r["spread"], r["team"]))
    return templates.TemplateResponse("compare.html", _ctx(
        request, section="tools", sessions=sessions, picked=picked, runs=runs, rows=table,
    ))


def _archive_rows():
    list_fn, _ = _get_archives()
    try:
        return [{"key": r["save_key"], "label": r.get("label") or r["save_key"],
                 "size": r.get("data_size")} for r in (list_fn() if list_fn else [])]
    except Exception:
        return []


_CHARTS_CACHE = {}


def _coach_charts():
    """The elect chart and the 6th down chart, from the sums the engine's
    coaches run (engine/decision_chart.py): a tied game, the league's
    typical kicker and punter, calm weather."""
    if not _CHARTS_CACHE:
        from engine import decision_chart as DC, punting as PUNT
        from engine.game_engine import ViperballEngine
        eng = ViperballEngine.__new__(ViperballEngine)
        eng.weather_info = {}
        eng._kick_range_shift = lambda side=None: 0.0  # calm weather
        ref = eng._kick_reference()
        punter = PUNT.PuntProfile(74, 75, 74, "aussie")

        def punt_spot(fp):
            return PUNT.expected_opponent_spot(fp, punter, PUNT.choose_type(fp, punter, 0.0, 1.0))
        _CHARTS_CACHE["sixth"] = DC.sixth_down_chart(
            lambda d: eng._drop_kick_success_base(d, ref),
            lambda d: eng._place_kick_success_base(d, ref), punt_spot)
        _CHARTS_CACHE["elect"] = DC.elect_chart()
        _CHARTS_CACHE["ytg"] = [label for label, _ in DC.SIXTH_YTG]
        _CHARTS_CACHE["clocks"] = [label for label, _ in DC.ELECT_CLOCKS]
    return _CHARTS_CACHE


@router.get("/charts", response_class=HTMLResponse)
def coach_charts(request: Request):
    c = _coach_charts()
    return templates.TemplateResponse("charts.html", _ctx(
        request, section="tools", sixth=c["sixth"], elect=c["elect"],
        ytg=c["ytg"], clocks=c["clocks"]))


@router.get("/export", response_class=HTMLResponse)
def export_page(request: Request):
    return templates.TemplateResponse("export.html", _ctx(
        request, section="tools", sessions=_find_all_sessions(), archives=_archive_rows(),
        data_tables=__import__("stats_site.data_export", fromlist=["TABLES"]).TABLES,
        site_root=f"{request.url.scheme}://{request.url.netloc}",
    ))


def _installation_for(season, team_name):
    try:
        from api.main import _team_installation_summary
        return _team_installation_summary(season, team_name) or None
    except Exception:
        return None


def _season_portal(session_id):
    from api.main import season_portal_get
    try:
        data = season_portal_get(session_id)
    except HTTPException:
        return None
    data["entries"] = sorted(data.get("entries", []), key=lambda e: -(e.get("overall") or 0))
    return data


# ── Dynasty (replaces the workbench's Dynasty pages) ───────────────────────

@router.get("/dynasty/", response_class=HTMLResponse)
async def dynasty_index(request: Request):
    api = _get_api()
    _, saved = await _api_call("GET", "/dynasties")
    active = []
    for sid, sess in api["sessions"].items():
        d = sess.get("dynasty")
        if d is not None:
            active.append({"session_id": sid, "name": d.dynasty_name, "team": d.coach.team_name,
                           "year": d.current_year, "phase": sess.get("phase")})
    return templates.TemplateResponse("dynasty/index.html", _ctx(
        request, section="dynasty", saved=(saved or {}).get("dynasties", []), active=active,
    ))


@router.get("/dynasty/new", response_class=HTMLResponse)
def dynasty_new_form(request: Request):
    from engine import nationality_mix as nm
    mix = nm.load_pregame()
    nations = {"custom": mix is not None,
               "overseas": round(nm.overseas_share(mix or nm.default_mix()) * 100)}
    return templates.TemplateResponse("dynasty/new.html", _ctx(
        request, section="dynasty", playoff_sizes=[4, 8, 12, 16, 24, 32], **_setup_data(),
        team_cards=_team_cards(), nations=nations,
    ))


@router.post("/dynasty/new")
async def dynasty_new_submit(request: Request):
    from starlette.responses import RedirectResponse
    from urllib.parse import quote
    from api.main import create_session
    form = await request.form()
    confs = _form_conferences(form)
    from api.main import conference_size_problem
    problem = confs and conference_size_problem(confs)
    if problem:
        return RedirectResponse(f"/stats/dynasty/new?err={quote(problem)}", status_code=303)
    body = {
        "dynasty_name": (form.get("dynasty_name") or "My Viperball Dynasty").strip(),
        "coach_name": (form.get("coach_name") or "Coach").strip(),
        "coach_team": form.get("coach_team"),
        "playbooks": _book_choices(form),
        "computer_playbooks": form.get("computer_playbooks") == "1",
        "bonus_possessions": form.get("bonus_possessions") == "1",
        "seventh_down_flags": form.get("seventh_down_flags") == "1",
        "elects": form.get("elects") == "1",
        "starting_year": _form_int(form, "starting_year", 2026),
        "program_archetype": form.get("program_archetype") or None,
        "history_years": _form_int(form, "history_years", 0),
        "games_per_team": _form_int(form, "games_per_team", 12),
        "playoff_size": _form_int(form, "playoff_size", 8),
        "bowl_count": _form_bowls(form),
        "num_conferences": len(confs) if confs else 10,
        "conferences": confs,
    }
    sid = create_session()["session_id"]
    code, data = await _api_call("POST", f"/sessions/{sid}/dynasty", body)
    if code >= 400:
        msg = data.get("detail", code) if isinstance(data, dict) else code
        return RedirectResponse(f"/stats/dynasty/new?err={quote(str(msg))}", status_code=303)
    # Do not report a successful creation until its playable checkpoint
    # has been written. Keep the in-memory dynasty accessible on failure.
    saved = await run_in_threadpool(_save_session, sid)
    target = f"/stats/dynasty/{sid}/"
    if not saved:
        target += "?err=" + quote(_SAVE_FAILED)
    return RedirectResponse(target, status_code=303)


@router.post("/dynasty/{session_id}/nationalities")
async def dynasty_nationalities_submit(request: Request, session_id: str):
    """The nations editor in the commissioner editor: where this dynasty's
    future recruiting classes come from."""
    from starlette.responses import RedirectResponse
    from urllib.parse import quote
    form = await request.form()
    back = f"/stats/dynasty/{session_id}/?view=editor"
    code, data = await _api_call("POST", f"/sessions/{session_id}/dynasty/nationality-mix",
                                 {"mix": _form_mix(form)})
    if code >= 400:
        msg = data.get("detail", code) if isinstance(data, dict) else code
        return RedirectResponse(f"{back}&err={quote(str(msg))}", status_code=303)
    saved = await run_in_threadpool(_save_session, session_id)
    if not saved:
        return RedirectResponse(f"{back}&err={quote(_SAVE_FAILED)}", status_code=303)
    return RedirectResponse(f"{back}&ok={quote('Nations saved. They apply to new classes.')}", status_code=303)


@router.get("/editor/", response_class=HTMLResponse)
async def pregame_editor(request: Request):
    """The editor from the main menu: settings the next new dynasty starts with."""
    code, mix_view = await _api_call("GET", "/editor/nationality-mix")
    if code >= 400:
        raise HTTPException(code, "The editor isn't available")
    return templates.TemplateResponse("editor/index.html", _ctx(
        request, section="tools", nation_mix=mix_view))


@router.post("/editor/nationalities")
async def pregame_nationalities_submit(request: Request):
    from starlette.responses import RedirectResponse
    from urllib.parse import quote
    form = await request.form()
    back = "/stats/editor/"
    code, data = await _api_call("POST", "/editor/nationality-mix", {"mix": _form_mix(form)})
    if code >= 400:
        msg = data.get("detail", code) if isinstance(data, dict) else code
        return RedirectResponse(f"{back}?err={quote(str(msg))}", status_code=303)
    return RedirectResponse(f"{back}?ok={quote('Saved. Your next new dynasty will use these nations.')}", status_code=303)


@router.post("/dynasty/{session_id}/conferences")
async def dynasty_realign_submit(request: Request, session_id: str):
    """Conference realignment from the dynasty hub. The new map is saved as
    pending and takes effect when the next season starts."""
    from starlette.responses import RedirectResponse
    from urllib.parse import quote
    form = await request.form()
    back = f"/stats/dynasty/{session_id}/?view=conferences"
    if form.get("reset") == "1":
        dyn = _get_api()["sessions"].get(session_id, {}).get("dynasty")
        if dyn is None:
            raise HTTPException(404, "No dynasty in this session")
        dyn.pending_alignment = None
        saved = await run_in_threadpool(_save_session, session_id)
        msg = "ok=" + quote("Kept the current conferences") if saved else "err=" + quote(_SAVE_FAILED)
        return RedirectResponse(f"{back}&{msg}", status_code=303)
    confs = _form_conferences(form)
    if not confs:
        return RedirectResponse(f"{back}&err={quote('No conferences were sent')}", status_code=303)
    code, data = await _api_call("POST", f"/sessions/{session_id}/dynasty/conferences", {"conferences": confs})
    if code >= 400:
        msg = data.get("detail", code) if isinstance(data, dict) else code
        return RedirectResponse(f"{back}&err={quote(str(msg))}", status_code=303)
    saved = await run_in_threadpool(_save_session, session_id)
    if not saved:
        return RedirectResponse(f"{back}&err={quote(_SAVE_FAILED)}", status_code=303)
    return RedirectResponse(f"{back}&ok={quote('New conferences saved. They start next season.')}", status_code=303)


def _scout_on(request) -> bool:
    """Pages show real ratings. `?ratings=scout` shows your staff's estimates instead."""
    return request.query_params.get("ratings") == "scout"


def _scouted_offseason_rows(sess, ctx):
    """Portal and recruiting board rows as your staff sees them (engine/scouting.py)."""
    try:
        from engine.scouting import apply_estimates
        dyn = sess.get("dynasty")
        off = sess.get("offseason") or {}
        portal = off.get("portal")
        if portal is not None and isinstance(ctx.get("portal"), dict):
            for row in ctx["portal"].get("entries", []):
                gi = row.get("global_index", -1)
                if 0 <= gi < len(portal.entries):
                    e = portal.entries[gi]
                    apply_estimates(row, e.player_card, dynasty=dyn, owner_team=e.committed_to)
            # Order by what you can see, not by the true overall.
            ctx["portal"]["entries"] = sorted(ctx["portal"].get("entries", []),
                                              key=lambda r: -(r.get("overall") or 0))
        pool =off.get("recruit_pool") or []
        if isinstance(ctx.get("recruiting"), dict):
            for row in ctx["recruiting"].get("recruits", []):
                i = row.get("pool_index", -1)
                if 0 <= i < len(pool):
                    r = pool[i]
                    apply_estimates(row, r, dynasty=dyn, scout_level=r.scout_level,
                                    owner_team=r.committed_to if r.signed else None)
    except Exception:
        pass


#: Short reason tags for the portal list. The full sentence is in the profile.
PORTAL_REASON_TAGS = {
    "seeking_playing_time": "Playing time", "scheme_fit": "Scheme", "coaching_change": "Coach left",
    "closer_to_home": "Home", "nil_opportunity": "Money", "fresh_start": "Fresh start",
    "program_direction": "Better program", "graduate_transfer": "Grad transfer",
}
PORTAL_SORTS = {
    "ovr": lambda e: e.get("overall") or 0, "pot": lambda e: e.get("potential") or 0,
    "offers": lambda e: e.get("offers_count") or 0, "ask": lambda e: e.get("asking") or 0,
    "name": lambda e: (e.get("player_name") or "").lower(), "pos": lambda e: e.get("position") or "",
    "round": lambda e: e.get("decide_round") or 0,
    "spd": lambda e: e.get("speed") or 0, "agi": lambda e: e.get("agility") or 0,
    "pwr": lambda e: e.get("power") or 0, "awr": lambda e: e.get("awareness") or 0,
    "hnd": lambda e: e.get("hands") or 0, "tkl": lambda e: e.get("tackling") or 0,
    "kck": lambda e: e.get("kicking") or 0,
}
#: Rating minimums the portal search takes: query key, entry field, label.
PORTAL_MINS = (("ovr", "overall", "OVR"), ("pot", "potential", "POT"), ("spd", "speed", "SPD"),
               ("agi", "agility", "AGI"), ("pwr", "power", "PWR"), ("awr", "awareness", "AWR"),
               ("hnd", "hands", "HND"), ("tkl", "tackling", "TKL"), ("kck", "kicking", "KCK"))


def _portal_screen(request, sess, status, ctx):
    """The transfer portal as a search screen: filter by name, position,
    rating minimums, who fits you and who you can afford (on unless you
    turn it off), sort any column, 25 to a page."""
    q = request.query_params
    portal = ctx["portal"]
    entries = portal.get("entries", [])
    team = ((status or {}).get("coach") or {}).get("team") or ""
    raw = ((sess.get("offseason") or {}).get("portal"))
    rnd = portal.get("round") or 1
    for e in entries:
        e["reason_tag"] = PORTAL_REASON_TAGS.get(e.get("reason"), (e.get("reason") or "").replace("_", " ").capitalize())
        if "starts" not in e:
            e["starts"] = "would start" in (e.get("outlook") or "") and "would not start" not in (e.get("outlook") or "")
        if "offered" not in e:
            gi = e.get("global_index", -1)
            e["offered"] = bool(raw is not None and 0 <= gi < len(raw.entries) and team in raw.entries[gi].offers)
        e.setdefault("in_budget", True)
        dr = e.get("decide_round") or 1
        e["decides_now"] = dr <= rnd
    positions = sorted({e.get("position") for e in entries if e.get("position")})
    pos = q.get("pos") or ""
    show = q.get("show") or ""
    name = (q.get("q") or "").strip().lower()
    budget = q.get("budget") != "all"
    mins = {}
    for key, field, _ in PORTAL_MINS:
        try:
            v = int(q.get("min_" + key) or 0)
        except ValueError:
            v = 0
        if v > 0:
            mins[field] = v
    over = sum(1 for e in entries if not e["in_budget"])
    rows = [e for e in entries
            if (not pos or e.get("position") == pos)
            and (not name or name in (e.get("player_name") or "").lower() or name in (e.get("origin_team") or "").lower())
            and (show != "starts" or e["starts"])
            and (show != "money" or e.get("money_move"))
            and (show != "offered" or e["offered"])
            and (show != "now" or e["decides_now"])
            and (not budget or e["in_budget"] or e["offered"])
            and all((e.get(f) or 0) >= v for f, v in mins.items())]
    sort = q.get("sort") if q.get("sort") in PORTAL_SORTS else "ovr"
    d = q.get("dir") if q.get("dir") in ("asc", "desc") else ("asc" if sort in ("name", "pos", "round") else "desc")
    rows.sort(key=PORTAL_SORTS[sort], reverse=(d == "desc"))
    page, pager = _paginate(rows, request, per_page=25, anchor="#portal")
    portal["entries"] = page
    log = portal.get("log") or []
    ctx.update(pt_pager=pager, pt_positions=positions, pt_pos=pos, pt_show=show, pt_q=q.get("q") or "",
               pt_sort=sort, pt_dir=d, pt_total=len(entries), pt_shown=len(rows),
               pt_offered=sum(1 for e in entries if e["offered"]), pt_budget=budget, pt_over=over,
               pt_mins={k: q.get("min_" + k) or "" for k, _, _ in PORTAL_MINS}, pt_min_fields=PORTAL_MINS,
               pt_mins_on=bool(mins), pt_round=rnd, pt_rounds=portal.get("rounds") or 4,
               pt_now=sum(1 for e in entries if e["decides_now"]), pt_brief=portal.get("brief"),
               pt_last=log[-1] if log else None, pt_last_i=max(len(log) - 1, 0), pt_money=portal.get("money_left"))


_DYNASTY_JOBS = {"advance": "?view=command#offseason", "finalize": "",
                 "portal_round": "portal-results", "portal_rest": "portal-results"}


@router.post("/dynasty/{session_id}/step")
async def dynasty_step(request: Request, session_id: str):
    """Advance to the offseason, or finalize it, as a background job
    (api/sim_jobs.py). On a full league each takes minutes, and a phone
    that held the request open dropped it and retried it as a GET."""
    import api.main as A
    from api import sim_jobs
    form = await request.form()
    what = form.get("what")
    if what not in _DYNASTY_JOBS:
        raise HTTPException(400, "Unknown step")
    sess = await run_in_threadpool(A._get_session, session_id)
    if not sim_jobs.running(session_id):
        off = sess.get("offseason") or {}
        seen = len(off.get("portal_log") or [])
        rnd = int(off.get("portal_round") or 1)
        sim_jobs.clear(session_id)
        job = sim_jobs.start(session_id, what)
        job.landing = f"/stats/dynasty/{session_id}/{_DYNASTY_JOBS[what]}"
        if what.startswith("portal"):
            job.landing += f"?from={seen}"
            if what == "portal_round":
                job.label = f"Playing round {rnd} of the portal"
    return RedirectResponse(f"/stats/dynasty/{session_id}/", status_code=303)


@router.get("/dynasty/{session_id}/portal-results", response_class=HTMLResponse)
def dynasty_portal_results(request: Request, session_id: str):
    """The screen between portal rounds: what just happened, then the next
    round or back to the list."""
    import api.main as A
    from engine.transfer_portal import PORTAL_ROUNDS
    sess = A._get_session(session_id)
    off = sess.get("offseason") or {}
    log = off.get("portal_log") or []
    try:
        start = max(0, min(int(request.query_params.get("from", len(log) - 1)), len(log) - 1))
    except ValueError:
        start = max(0, len(log) - 1)
    reports = log[start:]
    dyn = sess.get("dynasty")
    portal = off.get("portal")
    team = dyn.coach.team_name if dyn else ""
    waiting = []
    if portal is not None and off.get("phase") == "portal":
        rnd = int(off.get("portal_round") or 1)
        waiting = sorted(({"player": e.player_name, "position": A.POSITION_TAGS.get(e.position, e.position[:2].upper()),
                           "overall": e.overall, "round": getattr(e, "decide_round", None), "offers": len(e.offers)}
                          for e in portal.get_available() if team in e.offers),
                         key=lambda w: ((w["round"] or 9), -w["overall"]))
    else:
        rnd = None
    return templates.TemplateResponse("dynasty/portal_results.html", _ctx(
        request, section="dynasty", session_id=session_id, reports=reports, waiting=waiting,
        next_round=rnd, rounds=PORTAL_ROUNDS, closed=off.get("phase") != "portal",
        team=team, spots=(portal.transfers_remaining(team) if portal is not None and team else -1)))


@router.get("/dynasty/{session_id}/step", include_in_schema=False)
def dynasty_step_get(session_id: str):
    # A dropped form post can leave this address in the browser.
    return RedirectResponse(f"/stats/dynasty/{session_id}/", status_code=303)


@router.get("/do", include_in_schema=False)
def stats_do_get(request: Request):
    """A phone that loses a slow form post can retry it as a GET, which
    showed "Method Not Allowed". Send it back where it came from instead."""
    ref = request.headers.get("referer") or ""
    from urllib.parse import urlparse
    u = urlparse(ref)
    target = u.path + (f"?{u.query}" if u.query else "") if u.path.startswith("/stats/") else "/stats/"
    return RedirectResponse(target, status_code=303)


@router.get("/dynasty/{session_id}/", response_class=HTMLResponse)
async def dynasty_hub(request: Request, session_id: str):
    from api import sim_jobs
    job = sim_jobs.get(session_id)
    if job is not None and job.what in _DYNASTY_JOBS:
        if job.running:
            return templates.TemplateResponse("dynasty/working.html", _ctx(
                request, session_id=session_id, job=job.to_dict()))
        err = job.error
        sim_jobs.clear(session_id)
        if err:
            from urllib.parse import quote
            return RedirectResponse(f"/stats/dynasty/{session_id}/?err={quote(err)}", status_code=303)
    code, status = await _api_call("GET", f"/sessions/{session_id}/dynasty/status")
    if code >= 400:
        detail = status.get("detail") if isinstance(status, dict) else None
        raise HTTPException(code, detail or "No dynasty in this session")
    api = _get_api()
    sess = api["sessions"].get(session_id, {})
    ctx = {"session_id": session_id, "status": status, "phase": sess.get("phase"),
           "can_download": sess.get("dynasty") is not None,
           "save_error": sess.get("_save_error")}
    oc, off = await _api_call("GET", f"/sessions/{session_id}/offseason/status")
    ctx["offseason"] = off if oc < 400 else None
    season = sess.get("season")
    if season is not None and not ctx["offseason"]:
        ctx["season"] = {
            "name": season.name,
            "games_played": sum(1 for g in season.schedule if g.completed),
            "total_games": len(season.schedule),
            "champion": season.champion,
        }
    if ctx["offseason"]:
        ph = ctx["offseason"]["phase"]
        if ph == "nil":
            _, ctx["nil"] = await _api_call("GET", f"/sessions/{session_id}/offseason/nil")
        elif ph == "portal":
            _, ctx["portal"] = await _api_call("GET", f"/sessions/{session_id}/offseason/portal")
            if isinstance(ctx["portal"], dict):
                _portal_screen(request, sess, status, ctx)
        elif ph == "recruiting":
            if request.query_params.get("legacy_recruiting") == "1":
                _, ctx["recruiting"] = await _api_call("GET", f"/sessions/{session_id}/offseason/recruiting")
            else:
                ctx["recruiting"] = {"market_only": True}
        if _scout_on(request):
            _scouted_offseason_rows(sess, ctx)
        ctx["scout_on"] = _scout_on(request)
    _, progs = await _api_call("GET", f"/sessions/{session_id}/dynasty/programs")
    _, hist = await _api_call("GET", f"/sessions/{session_id}/dynasty/team-histories")
    _, awards = await _api_call("GET", f"/sessions/{session_id}/dynasty/awards")
    _, records = await _api_call("GET", f"/sessions/{session_id}/dynasty/record-book")
    ctx["programs"] = progs or {}
    ctx["team_cards"] = _team_cards()
    ctx["histories"] = sorted((hist or {}).get("team_histories", {}).values(),
                              key=lambda h: (-h.get("total_championships", 0), -h.get("win_percentage", 0)))
    ctx["awards"] = sorted(((int(y), a) for y, a in (awards or {}).get("awards_history", {}).items()), reverse=True)
    ctx["records"] = (records or {}).get("record_book", {})
    from api.main import list_styles, program_archetypes
    ctx["styles"] = list_styles()
    ctx["archetypes"] = program_archetypes()["archetypes"]
    from engine.custom_playbooks import choice_books
    ctx["books"] = choice_books()
    _dyn = sess.get("dynasty")
    _coach_team = getattr(getattr(_dyn, "coach", None), "team_name", None)
    ctx["current_books"] = (getattr(_dyn, "playbook_assignments", {}) or {}).get(_coach_team, {}) if _dyn else {}
    # The program's Delta book and coordinator, for the special teams units.
    _staff = ((getattr(_dyn, "_coaching_staffs", None) or {}).get(_coach_team) or {}) if _dyn else {}
    ctx["delta_stc"] = _staff.get("stc")
    _book = ((getattr(_dyn, "_team_installations", None) or {}).get(_coach_team) or {}).get("delta_schemes")
    if not _book and _staff.get("stc") is not None:
        from engine.delta_schemes import choose_book
        _book = choose_book(_staff)
    ctx["delta_book"] = _book
    ctx["view"] = request.query_params.get("view", "command")
    if ctx["view"] == "editor":
        code, mix_view = await _api_call("GET", f"/sessions/{session_id}/dynasty/nationality-mix")
        ctx["nation_mix"] = mix_view if code < 400 else None
    if _dyn is not None and _coach_team:
        try:
            ctx["front_gm"], _ = _front_office_ctx(_dyn, _coach_team, _dyn.current_year)
        except Exception:
            ctx["front_gm"] = None
    return templates.TemplateResponse("dynasty/hub.html", _ctx(request, section="dynasty", **ctx))



@router.get("/dynasty/{session_id}/recruiting-market", response_class=HTMLResponse)
async def dynasty_recruiting_market(request: Request, session_id: str):
    from urllib.parse import urlencode
    allowed = {"team", "region", "country", "position", "search", "targets", "page"}
    params = {k: v for k, v in request.query_params.items() if k in allowed and v != ""}
    query = urlencode(params)
    path = f"/sessions/{session_id}/offseason/recruiting/market"
    code, data = await _api_call("GET", path + ("?" + query if query else ""))
    if code >= 400:
        raise HTTPException(code, data.get("detail", "Recruiting market unavailable"))
    params["team"] = data["team"]
    back = f"/stats/dynasty/{session_id}/recruiting-market?" + urlencode(params)
    return templates.TemplateResponse("dynasty/recruiting_market.html", _ctx(
        request, section="dynasty", session_id=session_id, m=data, back=back))


@router.post("/college/{session_id}/advance")
async def college_advance(request: Request, session_id: str):
    """One button, the right action for the phase. Sims run as background
    jobs (api/sim_jobs.py): this starts one and sends the browser straight
    back to the season page, which follows the job until it ends."""
    from starlette.concurrency import run_in_threadpool
    from starlette.responses import RedirectResponse
    from urllib.parse import quote
    import api.main as A
    from api import sim_jobs
    form = await request.form()
    what = form.get("what", "week")
    back = f"/stats/college/{session_id}/"
    # Reopening a saved season reads its box scores, so keep it off the loop.
    await run_in_threadpool(A._get_session, session_id)
    if what == "skip_portal":
        try:
            A.season_portal_skip(session_id)
        except HTTPException as exc:
            return RedirectResponse(f"{back}?err={quote(str(exc.detail))}", status_code=303)
        if not await run_in_threadpool(_save_session, session_id):
            return RedirectResponse(f"{back}?err={quote(_SAVE_FAILED)}", status_code=303)
    elif what in sim_jobs.LABELS:
        sim_jobs.clear(session_id)
        job = sim_jobs.start(session_id, what)
        # Sims started from Biscuit come back to Biscuit's new results.
        if form.get("then") == "biscuit":
            job.landing = f"/stats/college/{session_id}/biscuit?view=bets&tab=settled"
    return RedirectResponse(back, status_code=303)


@router.get("/college/{session_id}/advance", include_in_schema=False)
def college_advance_get(session_id: str):
    # A dropped form post can leave this address in the browser. Opening it
    # goes back to the season instead of an error.
    from starlette.responses import RedirectResponse
    return RedirectResponse(f"/stats/college/{session_id}/", status_code=303)


@router.post("/college/{session_id}/play-by-play")
async def college_play_by_play(request: Request, session_id: str):
    """Turn full play by play for every game on or off. Applies to games
    simulated from now on; games already played keep what they have."""
    from starlette.responses import RedirectResponse
    import api.main as A
    form = await request.form()
    sess = await run_in_threadpool(A._get_session, session_id)
    season = A._require_season(sess)
    season.keep_play_by_play = form.get("keep") == "1"
    from urllib.parse import quote
    saved = await run_in_threadpool(_save_session, session_id)
    target = f"/stats/college/{session_id}/"
    if not saved:
        target += "?err=" + quote(_SAVE_FAILED)
    return RedirectResponse(target, status_code=303)


@router.get("/college/{session_id}/job.json", include_in_schema=False)
def college_job(session_id: str):
    from fastapi.responses import JSONResponse
    from api import sim_jobs
    job = sim_jobs.get(session_id)
    data = job.to_dict() if job else {"running": False}
    if job and not job.running and not job.error:
        data["next"] = _job_landing(session_id, job)
    return JSONResponse(data, headers={"Cache-Control": "no-store"})


def _job_landing(session_id, job):
    """Where to go when a sim finishes: the scores of the last week played,
    like a scores page the morning after, not the season page."""
    if getattr(job, "landing", None):
        return job.landing
    try:
        sess = _get_api()["get_session"](session_id)
        season = sess.get("season")
        played = [g.week for g in _all_college_games(season) if g.completed]
        if not played:
            return None
        last = _page_week(max(played))
        url = f"/stats/college/{session_id}/week/{last}"
        if job.what == "rest" and job.start_week and job.start_week < last:
            url += f"?from={job.start_week}"
        return url
    except Exception:
        return None


def _live_career(card, sess, team_name):
    from api.main import _live_career as live
    return live(card, sess, team_name)


_SAVE_FAILED = ("Your latest progress could not be saved. The last successful save "
                "is unchanged. Download a backup before closing or restarting the game.")


def _save_session(session_id: str) -> bool:
    """Persist mutations off the event loop before acknowledging the action."""
    from api import sim_jobs
    from engine import live_saves
    sess = _get_api()["sessions"].get(session_id)
    if not live_saves.has_game(sess):
        return True
    if sim_jobs.running(session_id):
        return True  # The sim job owns the next checkpoint.
    return live_saves.save(session_id, sess)


@router.post("/college/{session_id}/save")
async def retry_save(request: Request, session_id: str):
    from api import sim_jobs
    from urllib.parse import quote
    sess = await run_in_threadpool(_get_api()["get_session"], session_id)
    target = (f"/stats/dynasty/{session_id}/" if sess.get("dynasty") is not None
              else f"/stats/college/{session_id}/")
    if sim_jobs.running(session_id):
        return RedirectResponse(target + "?err=" + quote("A sim is running. Wait until it finishes to save."), status_code=303)
    saved = await run_in_threadpool(_save_session, session_id)
    msg = "?ok=" + quote("Saved") if saved else "?err=" + quote(_SAVE_FAILED)
    return RedirectResponse(target + msg, status_code=303)


@router.get("/college/{session_id}/", response_class=HTMLResponse)
def college_season(request: Request, session_id: str):
    api = _get_api()
    # A sim started from Biscuit that already finished (a small league can
    # play a week in a second) goes straight back to Biscuit's results.
    from api import sim_jobs
    done = sim_jobs.get(session_id)
    if done is not None and not done.running and not done.error and getattr(done, "landing", None):
        sim_jobs.clear(session_id)
        from starlette.responses import RedirectResponse
        return RedirectResponse(done.landing, status_code=303)
    try:
        sess = api["get_session"](session_id)
    except HTTPException:
        raise
    season = sess.get("season")
    if not season:
        raise HTTPException(404, "No active season")

    standings = api["serialize_standings"](season)
    dynasty = sess.get("dynasty")

    # Get latest poll
    polls = season.weekly_polls
    latest_poll = None
    if polls:
        latest = polls[-1]
        latest_poll = api["serialize_poll"](latest)

    # Season status
    total_games = len(season.schedule)
    games_played = sum(1 for g in season.schedule if g.completed)
    total_weeks = season.get_total_weeks()
    current_week = season.get_last_completed_week()

    # Recent results (last completed week) with box score indices
    recent_games = []
    if current_week:
        week_counters = {}
        for g in season.schedule:
            w = g.week
            idx = week_counters.get(w, 0)
            if g.week == current_week:
                sg = api["serialize_game"](g)
                sg["week_game_idx"] = idx
                recent_games.append(sg)
            week_counters[w] = idx + 1

    last_updated = f"Through Week {current_week} ({games_played} games)" if games_played > 0 else None

    phase = sess.get("phase")
    season_portal = _season_portal(session_id) if phase == "portal" else None
    homes = _season_home_teams(season, standings, latest_poll, season_portal)
    played = [g.week for g in _all_college_games(season) if g.completed]
    latest_report = _week_report(season, _page_week(max(played))) if played else None
    banner_team = homes[0]["team"] if homes else (season.champion or getattr(season, "name", "season"))

    return templates.TemplateResponse("college/season.html", _ctx(
        request,
        section="college",
        session_id=session_id,
        season=season,
        standings=standings,
        latest_poll=latest_poll,
        dynasty=dynasty,
        save_error=sess.get("_save_error"),
        total_games=total_games,
        games_played=games_played,
        total_weeks=total_weeks,
        current_week=current_week,
        champion=season.champion,
        recent_games=recent_games,
        last_updated=last_updated,
        phase=phase,
        season_portal=season_portal,
        job=_job_for_page(session_id),
        homes=homes,
        conference=_season_home_conference(season, homes, standings),
        latest_report=latest_report,
        standfirst=_season_standfirst(season, phase, current_week, season.champion),
        banner_url=_banner_url_for(banner_team),
    ))


def _job_for_page(session_id):
    """The running sim job, or a finished one that ended in an error. A job
    that finished cleanly needs no notice: the page already shows its games."""
    from api import sim_jobs
    job = sim_jobs.get(session_id)
    if job is None:
        return None
    if job.running:
        return job.to_dict()
    if job.error:
        info = job.to_dict()
        sim_jobs.clear(session_id)
        return info
    sim_jobs.clear(session_id)
    return None


# ── Season home and week results helpers ────────────────────────────────────

# School colors are stored as names in data/teams (team_info.colors). These
# are the shades the week page uses for the small two color team chips.
_COLOR_HEX = {
    "white": "#ffffff", "blue": "#1d4fa0", "gold": "#d4a72c", "black": "#1a1a1a",
    "red": "#c8102e", "green": "#1f6b3a", "maroon": "#6d1a2c", "orange": "#e3611c",
    "purple": "#4e2a84", "gray": "#8c9198", "crimson": "#9e1b32", "scarlet": "#bb0000",
    "navy": "#13294b", "cardinal": "#9d1c2b", "silver": "#a9adb3", "old gold": "#b0975d",
    "garnet": "#73000a", "brown": "#5c3a21", "royal blue": "#2350a8", "cream": "#efe6cf",
    "burnt orange": "#bf5700", "columbia blue": "#75b2dd", "yellow": "#f2c230",
    "carnelian": "#b31b1b", "true blue": "#0057b8", "vermillion": "#e34234",
    "dandelion": "#f0c419", "maize": "#ffcb05", "midnight blue": "#191970",
    "cherry": "#b5122e", "olive green": "#556b2f", "sky blue": "#87ceeb",
    "carolina blue": "#7bafd4", "steel blue": "#4682b4", "dartmouth green": "#00693e",
    "yale blue": "#00356b",
    # names used by the pro, WVL and other league team files
    "claret": "#7a263a", "copper": "#b87333", "forest green": "#1f5130",
    "ice blue": "#a5d8ea", "light blue": "#8fc1e3", "sand": "#d8c39a",
    "slate": "#5a6470", "steel gray": "#71797e", "teal": "#00797c",
    "turquoise": "#30b5b0",
}
_team_color_cache: dict = {}


_team_file_cache: dict = {}


def _team_file_index() -> dict:
    """School name to team file, read once. File names don't always follow
    the school name (Florida A&M is florida_am, Saint Mary's is saint_marys)."""
    if not _team_file_cache:
        import json as _json
        teams_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "teams")
        for fname in os.listdir(teams_dir):
            if not fname.endswith(".json"):
                continue
            path = os.path.join(teams_dir, fname)
            try:
                with open(path) as f:
                    info = _json.load(f).get("team_info") or {}
            except Exception:
                continue
            name = info.get("school_name") or info.get("school")
            if name:
                _team_file_cache[name] = path
    return _team_file_cache


def _team_colors(team_name: str) -> list:
    """Up to two hex colors for a school, from its team file. Empty when the
    file or its colors are missing (fill in schools, for example)."""
    if team_name in _team_color_cache:
        return _team_color_cache[team_name]
    out = []
    try:
        import json as _json
        path = _team_file_index().get(team_name) or os.path.join(
            os.path.dirname(os.path.dirname(__file__)), "data", "teams",
            team_name.lower().replace(" ", "_").replace("-", "_") + ".json")
        if os.path.exists(path):
            with open(path) as f:
                names = (_json.load(f).get("team_info") or {}).get("colors") or []
            out = [_COLOR_HEX[n.lower()] for n in names if n and n.lower() in _COLOR_HEX][:2]
    except Exception:
        out = []
    if not out:
        # Programs added in a dynasty or season keep their colors with the save.
        # Not cached, since the program can be added after the first lookup.
        try:
            from engine.custom_programs import colors_for
            return colors_for(team_name, _get_api()["sessions"])
        except Exception:
            return []
    _team_color_cache[team_name] = out
    return out


_ROUND_LABELS = {
    995: "Play in round", 996: "First round", 997: "Octofinals",
    998: "Quarterfinals", 999: "National semifinals", 1000: "National championship",
}


def _week_games(season, week):
    """The games of one week in the order the box score route numbers them,
    with a label for postseason weeks (same lookup as college_game)."""
    games = [g for g in season.schedule if g.week == week]
    label = f"Week {week}"
    names = {}
    if not games:
        playoff = [g for g in (season.playoff_bracket or []) if g.week == week]
        bowls = [bg for bg in (season.bowl_games or []) if bg.game.week == week]
        if playoff:
            games = playoff
            label = _ROUND_LABELS.get(week, "Playoffs")
        elif bowls:
            games = [bg.game for bg in bowls]
            names = {id(bg.game): bg.name for bg in bowls}
            label = "Bowl games"
    return games, label, names


def _ordinal(n: int) -> str:
    if 10 <= n % 100 <= 20:
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th') }"


def _join_names(names: list) -> str:
    names = list(names)
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]


BOWL_WEEK = 1001  # the engine gives each bowl its own week, 1001 and up


def _calendar(sess, season, week):
    """A game's date and slot name from the season calendar
    (engine/season_calendar.py): {"date", "short", "long", "phase"}."""
    from engine.season_calendar import game_date, game_phase, short_date, long_date
    dyn = (sess or {}).get("dynasty") if isinstance(sess, dict) else None
    fallback = getattr(dyn, "current_year", None)
    try:
        d = game_date(season, week, fallback)
        return {"date": d, "short": short_date(d), "long": long_date(d),
                "phase": game_phase(season, week)}
    except Exception:
        return {"date": None, "short": "", "long": "", "phase": None}


def _page_week(week):
    """The scores page a week belongs to: every bowl shares one page."""
    return BOWL_WEEK if week and week >= BOWL_WEEK else week


def _scoreboard_games(season, week):
    """Games for one scores page as (game, its own week, its box score index,
    bowl name or None), plus the page label. All bowls make one page."""
    if _page_week(week) == BOWL_WEEK:
        bowls = sorted((bg for bg in (season.bowl_games or []) if bg.game.week >= BOWL_WEEK),
                       key=lambda bg: bg.game.week)
        out = []
        for bg in bowls:
            own = [b.game for b in (season.bowl_games or []) if b.game.week == bg.game.week]
            out.append((bg.game, bg.game.week, next(i for i, x in enumerate(own) if x is bg.game), bg.name))
        return out, "Bowl games"
    games, label, names = _week_games(season, week)
    return [(g, week, i, names.get(id(g))) for i, g in enumerate(games)], label


def _records_through(season, game, week):
    """Each team's won and lost record after this game, as box scores show
    it (later games do not count). Returns {"home": "6-3", "away": "4-5"}."""
    out = {}
    try:
        page_wk = _page_week(week)
        for side in ("home", "away"):
            team = getattr(game, f"{side}_team")
            w = l = t = 0
            for g in _all_college_games(season):
                if not g.completed or g.home_score is None or g.away_score is None:
                    continue
                if team not in (g.home_team, g.away_team):
                    continue
                if g.week > week and _page_week(g.week) != page_wk:
                    continue
                mine, theirs = ((g.home_score, g.away_score) if g.home_team == team
                                else (g.away_score, g.home_score))
                if mine > theirs:
                    w += 1
                elif mine < theirs:
                    l += 1
                else:
                    t += 1
            out[side] = f"{w}-{l}" + (f"-{t}" if t else "")
    except Exception:
        return {}
    return out


def _week_report(season, week):
    """Everything the week results page says about one week, from the games
    the engine played. Returns None when the week has no games."""
    entries, label = _scoreboard_games(season, week)
    if not entries:
        return None
    week = _page_week(week)
    games = [e[0] for e in entries]
    humans = set(season.human_teams or [])
    rows = []
    for g, wk, idx, bowl_name in entries:
        done = g.completed and g.home_score is not None and g.away_score is not None
        stats = ((g.full_result or {}).get("stats") or {}) if done else {}
        row = {
            "idx": idx, "wk": wk, "away": g.away_team, "home": g.home_team, "completed": done,
            "away_score": g.away_score, "home_score": g.home_score,
            "away_colors": _team_colors(g.away_team), "home_colors": _team_colors(g.home_team),
            "neutral": g.neutral_site_location, "conference": g.is_conference_game,
            "rivalry": getattr(g, "is_rivalry_game", False), "bowl_name": bowl_name,
            "human": g.home_team in humans or g.away_team in humans,
            "trimmed": bool((g.full_result or {}).get("trimmed")),
            "watch": done and _watchable(g.full_result),
            "weather": (g.full_result or {}).get("weather_label") if done else None,
            "away_stats": stats.get("away") or {}, "home_stats": stats.get("home") or {},
            "winner": None, "loser": None, "margin": 0, "note": None,
        }
        if done and g.home_score != g.away_score:
            home_won = g.home_score > g.away_score
            row["winner"] = g.home_team if home_won else g.away_team
            row["loser"] = g.away_team if home_won else g.home_team
            row["margin"] = abs(g.home_score - g.away_score)
            row["road_win"] = not home_won and not g.neutral_site_location
        rows.append(row)

    decided = [r for r in rows if r["winner"]]
    league = [r for r in decided if not r["human"]] or decided
    closest = min(league, key=lambda r: r["margin"]) if league else None
    widest = max(league, key=lambda r: r["margin"]) if len(league) > 1 else None
    if widest is closest:
        widest = None
    for r in decided:
        if r is closest:
            r["note"] = "Closest game of the week"
        elif r is widest:
            r["note"] = "Biggest margin"
        elif r.get("road_win"):
            r["note"] = f"{r['winner']} wins on the road"
        elif r["rivalry"]:
            r["note"] = "Rivalry game"

    # Your games, then one line about the rest of the league.
    sentences, yours = [], []
    for r in rows:
        if not r["human"] or not r["completed"]:
            continue
        me = r["home"] if r["home"] in humans else r["away"]
        opp = r["away"] if me == r["home"] else r["home"]
        where = (f"in {r['neutral']}" if r["neutral"] else
                 "at home" if me == r["home"] else "on the road")
        if r["winner"] == me:
            sentences.append(f"{me} beat {opp} {where}.")
        elif r["winner"]:
            sentences.append(f"{me} lost to {opp} {where}.")
        else:
            sentences.append(f"{me} tied {opp} {where}.")
        side = "home" if me == r["home"] else "away"
        other = "away" if side == "home" else "home"
        ms, os_ = r[f"{side}_stats"], r[f"{other}_stats"]
        recap = []
        if ms.get("touchdowns") is not None and os_.get("touchdowns") is not None:
            recap.append(f"{me} scored {_stat(ms['touchdowns'])} touchdown{'' if ms['touchdowns'] == 1 else 's'} to {_stat(os_['touchdowns'])}")
        if ms.get("total_yards") is not None and os_.get("total_yards") is not None:
            recap.append(f"gained {_stat(ms['total_yards'])} yards to {_stat(os_['total_yards'])}")
        if ms.get("drop_kicks_made"):
            recap.append(f"made {_stat(ms['drop_kicks_made'])} snap kick{'s' if ms['drop_kicks_made'] != 1 else ''}")
        yours.append({**r, "me": me, "opp": opp, "side": side,
                      "recap": (_join_names(recap) + ".") if recap else None})
    for team in sorted(humans):
        if team in season.teams and not any(team in (r["home"], r["away"]) for r in rows):
            sentences.append(f"{team} did not play this week.")
    if closest:
        if closest.get("road_win"):
            sentences.append(f"{closest['winner']} held on at {closest['loser']} by {_stat(closest['margin'])}.")
        else:
            sentences.append(f"{closest['winner']} beat {closest['loser']} by {_stat(closest['margin'])} in the closest game.")
    if widest:
        sentences.append(f"{widest['winner']} beat {widest['loser']} by {_stat(widest['margin'])}, the biggest margin.")

    # Worth a look: notes drawn from the box scores.
    notes = []
    teams_kicks = []
    for r in rows:
        if not r["completed"]:
            continue
        for side in ("away", "home"):
            teams_kicks.append((r[side], r[f"{side}_stats"].get("drop_kicks_made") or 0, r))
    best = max((k for _, k, _ in teams_kicks), default=0)
    leaders = [(t, r) for t, k, r in teams_kicks if k == best]
    if best and len(leaders) <= 3:
        text = f"{_join_names([t for t, _ in leaders])} made {_stat(best)}{' each' if len(leaders) > 1 else ''}."
        losers = [t for t, r in leaders if r["loser"] == t]
        if losers:
            text += f" {_join_names(losers)} still lost."
        notes.append(("Most snap kicks", text))
    for r in decided:
        w = "home" if r["winner"] == r["home"] else "away"
        l = "away" if w == "home" else "home"
        wt, lt = r[f"{w}_stats"].get("touchdowns"), r[f"{l}_stats"].get("touchdowns")
        if wt is not None and lt is not None and wt < lt:
            gap = lt - wt
            notes.append(("Kicked their way in",
                          f"{r['winner']} scored {_stat(gap)} fewer touchdown{'s' if gap != 1 else ''} than {r['loser']} and still won."))
            break
    # Defensive standouts: the week's best disruption games (sacks, tackles
    # for loss, stops, takeaways), from engine/front_ratings.py.
    try:
        from engine.front_ratings import disruption_score, disruption_note
        dis = []
        for g, r in zip(games, rows):
            if not r["completed"]:
                continue
            ps = (g.full_result or {}).get("player_stats") or {}
            for side in ("away", "home"):
                for p in ps.get(side) or ():
                    if isinstance(p, dict) and p.get("name"):
                        sc = disruption_score(p)
                        note = disruption_note(p["name"], p)
                        if sc >= 10 and note:
                            opp = r["home" if side == "away" else "away"]
                            dis.append((sc, f"{note} for {r[side]} against {opp}."))
        dis.sort(key=lambda x: -x[0])
        if dis:
            notes.append(("Defensive standouts", " ".join(t for _, t in dis[:3])))
    except Exception:  # pragma: no cover - a note is never worth breaking the page
        pass
    yards = [(r[s], r[f"{s}_stats"].get("total_yards")) for r in rows if r["completed"] for s in ("away", "home")]
    yards = [(t, y) for t, y in yards if y is not None]
    if yards:
        t, y = max(yards, key=lambda x: x[1])
        notes.append(("Most yards", f"{t} gained {_stat(y)} yards, the most this week."))

    _scoreboard_details(season, week, rows, games)
    return {
        "week": week, "label": label, "rows": rows, "yours": yours,
        "others": [r for r in rows if not r["human"]] if yours else rows,
        "headline": " ".join(sentences), "notes": notes,
        "played": any(r["completed"] for r in rows),
        "conferences": sorted({c for r in rows for c in (r["away_conf"], r["home_conf"]) if c}),
        "postseason": week >= 995,
    }


def _week_strip(season, week, current_idx):
    """The week's scores as a strip across the top of a game page, numbered
    the same way as the box score route so every chip links to its game."""
    try:
        entries, _ = _scoreboard_games(season, week)
    except Exception:
        return []
    out = []
    for n, (g, wk, idx, _name) in enumerate(entries):
        done = g.completed and g.home_score is not None and g.away_score is not None
        winner = (g.home_team if g.home_score > g.away_score else g.away_team
                  if g.away_score > g.home_score else None) if done else None
        out.append({"idx": idx, "wk": wk, "order": n, "current": wk == week and idx == current_idx,
                    "done": done, "winner": winner,
                    "teams": [(g.away_team, g.away_score, _team_colors(g.away_team)),
                              (g.home_team, g.home_score, _team_colors(g.home_team))]})
    # Your games first, then the rest in schedule order.
    humans = set(season.human_teams or [])
    out.sort(key=lambda r: (not any(t in humans for t, _, _ in r["teams"]), r["order"]))
    return out


def _scoreboard_details(season, week, rows, games=None):
    """Conference, poll rank going into the week, record after it and the top
    performers, for each game on the week scoreboard."""
    conf_of = {t: c for c, members in (season.conferences or {}).items() for t in members}
    polls = [p for p in (season.weekly_polls or []) if p.week < week]
    rank_of = {r.team_name: r.rank for r in polls[-1].rankings if r.rank <= 25} if polls else {}
    rec = {}
    for g in _all_college_games(season):
        if not g.completed or (g.week > week and _page_week(g.week) != week) or g.home_score is None or g.away_score is None:
            continue
        for side, mine, theirs in (("home", g.home_score, g.away_score), ("away", g.away_score, g.home_score)):
            t = rec.setdefault(getattr(g, f"{side}_team"), [0, 0, 0])
            t[0 if mine > theirs else 1 if mine < theirs else 2] += 1
    try:
        from stats_site.game_tape import _leaders
    except Exception:  # pragma: no cover
        _leaders = None
    if games is None:
        games = [e[0] for e in _scoreboard_games(season, week)[0]]
    for r, g in zip(rows, games):
        for side in ("away", "home"):
            team = r[side]
            r[f"{side}_conf"] = conf_of.get(team, "")
            r[f"{side}_rank"] = rank_of.get(team)
            w, l, t = rec.get(team, (0, 0, 0))
            r[f"{side}_rec"] = f"{w}-{l}" + (f"-{t}" if t else "")
        r["same_conf"] = bool(r["away_conf"]) and r["away_conf"] == r["home_conf"]
        r["total"] = (r["away_score"] or 0) + (r["home_score"] or 0) if r["completed"] else 0
        ranks = [x for x in (r["away_rank"], r["home_rank"]) if x]
        r["best_rank"] = min(ranks) if ranks else 99
        r["leaders"] = []
        fr = getattr(g, "full_result", None) or {}
        if r["completed"] and _leaders and fr.get("player_stats"):
            try:
                for cat in _leaders(fr, {"home": g.home_team, "away": g.away_team})[:3]:
                    top = cat["rows"][0]
                    r["leaders"].append({"title": cat["title"], "name": top["name"],
                                         "team": top["team"], "line": top["line"]})
            except Exception:
                logging.getLogger(__name__).exception("scoreboard leaders failed")


def _season_standfirst(season, phase, current_week, champion):
    """One plain sentence under the season title."""
    if champion:
        return f"Season complete. {champion} won the title."
    if phase == "portal":
        return "Preseason. The transfer portal is open."
    if phase == "bowls_pending":
        return "The regular season is over. The bowl and playoff fields are set."
    if phase == "playoffs_pending":
        return "The playoff field is set. The playoffs are next."
    if phase == "regular":
        nxt = season.get_next_unplayed_week()
        if not current_week:
            return f"Preseason. Week {nxt or 1} is next."
        if nxt:
            return f"Week {current_week} is done. Week {nxt} is next."
        return f"Week {current_week} is done."
    if current_week:
        return f"Week {current_week} is done."
    return None


def _season_home_teams(season, standings, latest_poll, portal):
    """A card for each team you coach: record, place, last and next game."""
    out = []
    by_team = {s["team_name"]: s for s in standings}
    ranks = {r["team_name"]: r["rank"] for r in (latest_poll or {}).get("rankings", [])}
    games = _all_college_games(season)
    for team in season.human_teams or []:
        if team not in season.teams:
            continue
        rec = by_team.get(team) or {}
        conf = next((c for c, members in season.conferences.items() if team in members), None)
        place = None
        if conf and rec.get("games_played"):
            order = [r.team_name for r in season.get_conference_standings(conf)]
            if team in order:
                place = order.index(team) + 1
        mine = [g for g in games if team in (g.home_team, g.away_team)]
        nxt = min((g for g in mine if not g.completed), key=lambda g: g.week, default=None)
        last = max((g for g in mine if g.completed), key=lambda g: g.week, default=None)

        def game_info(g):
            if g is None:
                return None
            home = g.home_team == team
            opp = g.away_team if home else g.home_team
            info = {"week": g.week, "opp": opp, "home": home, "neutral": g.neutral_site_location,
                    "conference": g.is_conference_game, "rivalry": getattr(g, "is_rivalry_game", False),
                    "label": _week_games(season, g.week)[1]}
            if g.completed and g.home_score is not None:
                mine_s, opp_s = (g.home_score, g.away_score) if home else (g.away_score, g.home_score)
                info.update(score=_stat(mine_s), opp_score=_stat(opp_s),
                            result="beat" if mine_s > opp_s else "lost to" if mine_s < opp_s else "tied")
            idx = next((i for i, x in enumerate(_week_games(season, g.week)[0]) if x is g), None)
            if idx is not None:
                info["idx"] = idx
            return info

        out.append({
            "team": team, "mascot": getattr(season.teams[team], "mascot", "") or "",
            "stadium_url": _stadium_url_for(team), "record": rec, "conference": conf,
            "place": _ordinal(place) if place else None, "rank": ranks.get(team),
            "next": game_info(nxt), "last": game_info(last),
            "portal": portal if portal and portal.get("human_team") == team else None,
        })
    return out


def _season_home_conference(season, homes, standings):
    """The conference block: your conference, or the leader's in an all
    computer season."""
    conf = next((h["conference"] for h in homes if h["conference"]), None)
    if conf is None and standings:
        lead = standings[0]["team_name"]
        conf = next((c for c, members in season.conferences.items() if lead in members), None)
    if conf is None:
        return None
    played = any(r.games_played for r in season.get_conference_standings(conf))
    if played:
        teams = [{"name": r.team_name, "wins": r.wins, "losses": r.losses,
                  "points_for": _stat(round(r.points_for, 1))}
                 for r in season.get_conference_standings(conf)]
    else:
        teams = [{"name": t} for t in sorted(season.conferences.get(conf, []))]
    return {"name": conf, "teams": teams, "played": played}


@router.get("/college/{session_id}/scores")
def college_scores(session_id: str):
    """Scores: the latest week with a final, or the schedule before kickoff."""
    from starlette.responses import RedirectResponse
    api = _get_api()
    try:
        sess = api["get_session"](session_id)
    except HTTPException:
        raise HTTPException(404, "Session not found")
    season = sess.get("season")
    if not season:
        raise HTTPException(404, "No active season")
    played = [g.week for g in _all_college_games(season) if g.completed]
    target = f"week/{max(played)}" if played else "schedule"
    return RedirectResponse(f"/stats/college/{session_id}/{target}", status_code=307)


@router.get("/college/{session_id}/week")
def college_week_pick(session_id: str, week: int = 1):
    """The week menu's no script path: ?week=N opens that week's page."""
    from urllib.parse import quote
    return RedirectResponse(f"/stats/college/{quote(session_id)}/week/{int(week)}", status_code=303)


@router.get("/college/{session_id}/week/{week}", response_class=HTMLResponse)
def college_week(request: Request, session_id: str, week: int):
    api = _get_api()
    try:
        sess = api["get_session"](session_id)
    except HTTPException:
        raise HTTPException(404, "Session not found")
    season = sess.get("season")
    if not season:
        raise HTTPException(404, "No active season")
    report = _week_report(season, week)
    if report is None:
        raise HTTPException(404, "No games that week")
    week = report["week"]
    # Dates from the season calendar: one day for a week, the run of days
    # for the bowls, each bowl's own day on its row.
    for r in report["rows"]:
        r["when"] = _calendar(sess, season, r["wk"])
    if week >= BOWL_WEEK:
        report["rows"].sort(key=lambda r: (r["when"]["date"] or _date.max, r["wk"]))
        days = [r["when"]["date"] for r in report["rows"] if r["when"]["date"]]
        if days:
            first, last = min(days), max(days)
            report["when_text"] = (f"{first:%B} {first.day} to {last:%B} {last.day}, {last.year}"
                                   if first != last else f"{first:%A}, {first:%B} {first.day}, {first.year}")
    else:
        when = _calendar(sess, season, week)
        report["when_text"] = ", ".join(x for x in (when["long"], when["phase"]) if x)
    played_weeks = sorted({_page_week(g.week) for g in _all_college_games(season) if g.completed})
    weeks = [{"week": w, "label": _scoreboard_games(season, w)[1]} for w in played_weeks]
    pos = played_weeks.index(week) if week in played_weeks else None
    phase = sess.get("phase")
    job = _job_for_page(session_id)
    latest = played_weeks[-1] if played_weeks else None
    return templates.TemplateResponse("college/week.html", _ctx(
        request, section="college", session_id=session_id, season=season,
        report=report, weeks=weeks,
        prev_week=played_weeks[pos - 1] if pos else None,
        next_week=played_weeks[pos + 1] if pos is not None and pos + 1 < len(played_weeks) else None,
        is_latest=(week == latest), phase=phase, job=job,
        current_week=season.get_last_completed_week(),
        next_unplayed=season.get_next_unplayed_week(),
    ))


@router.get("/college/{session_id}/standings", response_class=HTMLResponse)
def college_standings(request: Request, session_id: str, view: str = "",
                      conference: str = "", conf: str = ""):
    """One conference at a time, or every team in one table. The page used to
    draw every conference and both league tables at once (about 48,000
    pixels tall with 31 conferences)."""
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)
    standings = api["serialize_standings"](season)
    view = view if view in ("all", "efficiency") else "conference"
    names = sorted(season.conferences)
    pick = conference or conf
    if pick not in season.conferences:
        humans = set(season.human_teams or [])
        pick = next((c for c in names if humans & set(season.conferences[c])), names[0] if names else "")
    conferences = {}
    if view == "conference" and pick:
        conferences[pick] = [api["serialize_team_record"](r) for r in season.get_conference_standings(pick)]

    extra = _standings_extra(season)
    return templates.TemplateResponse("college/standings.html", _ctx(
        request, section="college", session_id=session_id,
        standings=standings, conferences=conferences, extra=extra,
        view=view, conference=pick, conference_names=names,
        human_teams=set(season.human_teams or []),
        season_name=getattr(season, "name", "Season"),
        nil_session=sess.get("dynasty") is not None,
    ))


def _game_ladders(season, game_data):
    """The conference standings for each team in a game, for its Standings tab."""
    api = _get_api()
    teams = [game_data.get("away_team"), game_data.get("home_team")]
    out, seen = [], set()
    for team in teams:
        conf = next((c for c, members in (season.conferences or {}).items() if team in members), None)
        if not conf or conf in seen:
            continue
        seen.add(conf)
        try:
            rows = [api["serialize_team_record"](r) for r in season.get_conference_standings(conf)]
        except Exception:
            continue
        out.append({"conf": conf, "rows": rows})
    return out


def _standings_extra(season):
    """Home and away records, current streak, poll rank and colors per team,
    for the conference standings tables."""
    out = {}
    games = sorted((g for g in _all_college_games(season)
                    if g.completed and g.home_score is not None and g.away_score is not None),
                   key=lambda g: g.week)
    for g in games:
        for side, mine, theirs in (("home", g.home_score, g.away_score), ("away", g.away_score, g.home_score)):
            team = getattr(g, f"{side}_team")
            e = out.setdefault(team, {"home": [0, 0, 0], "away": [0, 0, 0], "last": []})
            res = 0 if mine > theirs else 1 if mine < theirs else 2
            where = "away" if side == "away" and not g.neutral_site_location else "home"
            e[where][res] += 1
            e["last"].append("WLT"[res])
    polls = season.weekly_polls or []
    ranks = {r.team_name: r.rank for r in polls[-1].rankings if r.rank <= 25} if polls else {}
    fmt = lambda r: f"{r[0]}-{r[1]}" + (f"-{r[2]}" if r[2] else "")
    for team in season.teams:
        e = out.setdefault(team, {"home": [0, 0, 0], "away": [0, 0, 0], "last": []})
        streak = ""
        if e["last"]:
            k, n = e["last"][-1], 0
            for x in reversed(e["last"]):
                if x != k:
                    break
                n += 1
            streak = f"{k}{n}"
        e.update(home_rec=fmt(e["home"]), away_rec=fmt(e["away"]), streak=streak,
                 rank=ranks.get(team), colors=_team_colors(team))
    return out


@router.get("/college/{session_id}/kenpom", response_class=HTMLResponse)
def college_kenpom(request: Request, session_id: str, sort: str = "raw_o", conference: str = "",
                   dir: str = "", q: str = ""):
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)
    standings = api["serialize_standings"](season)

    standings, independents = _conf_rows(standings, conference, season.conferences.keys())
    if q.strip():
        standings = [s for s in standings if q.strip().lower() in str(s.get("team_name", "")).lower()]

    # Sort the whole list by a KenPom metric (or name, conference, wins),
    # then cut the page.
    text = sort in ("team_name", "conference")
    if dir not in ("asc", "desc"):
        dir = "asc" if (text or sort in ("raw_d", "to_pct", "opp_ek_pct", "opp_rle", "opp_kp_pct")) else "desc"
    if sort in ("team_name", "conference", "wins"):
        standings = _sort_rows(standings, sort, desc=(dir == "desc"))
    else:
        standings.sort(key=lambda s: s.get("kenpom", {}).get(sort, 0) or 0, reverse=(dir == "desc"))
    page_rows, pager = _paginate(standings, request)

    conferences = sorted(season.conferences.keys())
    return templates.TemplateResponse("college/kenpom.html", _ctx(
        request, section="college", session_id=session_id,
        standings=page_rows, pager=pager, dir=dir, q=q.strip(), independents=independents,
        conferences=conferences, sort=sort, conference=conference,
        season_name=getattr(season, "name", "Season"),
    ))


@router.get("/college/{session_id}/luck", response_class=HTMLResponse)
def college_luck(request: Request, session_id: str, sort: str = "dtw_luck", conference: str = "",
                 dir: str = "", q: str = ""):
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)
    standings = api["serialize_standings"](season)

    standings, independents = _conf_rows(standings, conference, season.conferences.keys())
    all_standings = list(standings)
    if q.strip():
        standings = [s for s in standings if q.strip().lower() in str(s.get("team_name", "")).lower()]

    # Sort mappings — most pull from dtw sub-dict, some from kenpom
    _SORT_MAP = {
        "dtw_luck": lambda s: s.get("dtw", {}).get("luck_differential", 0),
        "dtw_xwins": lambda s: s.get("dtw", {}).get("expected_wins", 0),
        "lucky_wins": lambda s: s.get("dtw", {}).get("lucky_wins", 0),
        "unlucky_losses": lambda s: s.get("dtw", {}).get("unlucky_losses", 0),
        "pk_eff": lambda s: s.get("dtw", {}).get("avg_pk_efficiency", 0),
        "mess_rate": lambda s: s.get("dtw", {}).get("avg_mess_rate", 0),
        "pythag_luck": lambda s: s.get("kenpom", {}).get("luck", 0),
        "xwin_pct": lambda s: s.get("dtw", {}).get("expected_win_pct", 0),
        "pythag_wp": lambda s: s.get("kenpom", {}).get("pythag_wp", 0),
        "wins": lambda s: s.get("wins", 0),
        "team_name": lambda s: str(s.get("team_name", "")).lower(),
        "conference": lambda s: str(s.get("conference", "")).lower(),
    }
    if sort not in _SORT_MAP:
        sort = "dtw_luck"
    sort_fn = _SORT_MAP[sort]
    # Lower is "unluckier" for luck, but higher is better for most — sort descending
    if dir not in ("asc", "desc"):
        dir = "asc" if sort in ("mess_rate", "unlucky_losses", "team_name", "conference") else "desc"
    standings.sort(key=lambda s: sort_fn(s) or 0, reverse=(dir == "desc"))
    page_rows, pager = _paginate(standings, request)

    conferences = sorted(season.conferences.keys())
    return templates.TemplateResponse("college/luck.html", _ctx(
        request, section="college", session_id=session_id,
        standings=page_rows, all_standings=all_standings, pager=pager, dir=dir, q=q.strip(),
        independents=independents,
        conferences=conferences, sort=sort, conference=conference,
        season_name=getattr(season, "name", "Season"),
    ))


@router.get("/college/{session_id}/schedule", response_class=HTMLResponse)
def college_schedule(request: Request, session_id: str, week: int = 0, conference: str = "", q: str = ""):
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)

    games = list(season.schedule)

    # Collect postseason games
    playoff_games = list(season.playoff_bracket or [])
    bowl_game_list = list(season.bowl_games or [])

    # Build a set of bowl game objects for labeling
    bowl_game_map = {}
    for bg in bowl_game_list:
        bowl_game_map[id(bg.game)] = bg.name

    # Combine all games
    all_games = games + playoff_games + [bg.game for bg in bowl_game_list]
    # Every bowl is one stop on the week list, the way the scores page shows
    # them.
    weeks = sorted(set(_page_week(g.week) for g in all_games))

    # Playoff round labels
    round_labels = {
        995: "Play-In Round", 996: "First Round", 997: "Octofinals",
        998: "Quarterfinals", 999: "National Semifinals", 1000: "National Championship",
    }

    if week > 0:
        filtered = [g for g in all_games if _page_week(g.week) == _page_week(week)]
    else:
        filtered = all_games
    # Calendar order: bowls fall in mid December, before the playoff's
    # quarterfinals.
    filtered = sorted(filtered, key=lambda g: (_calendar(sess, season, g.week)["date"] or _date.max, g.week))

    serialized = [api["serialize_game"](g) for g in filtered]

    # Add per-week game index for box score links + postseason labels. The
    # index counts each week's games in the order the season lists them, the
    # same way the game page finds them.
    own_index = {}
    for w in set(g.week for g in all_games):
        same = [g for g in all_games if g.week == w]
        for n, g in enumerate(same):
            own_index[id(g)] = n
    for i, g in enumerate(serialized):
        w = g["week"]
        orig = filtered[i]
        g["week_game_idx"] = own_index.get(id(orig), 0)
        when = _calendar(sess, season, w)
        g["date_label"] = when["short"]
        g["phase"] = when["phase"]
        bowl_name = bowl_game_map.get(id(orig))
        if bowl_name:
            g["bowl_name"] = bowl_name
            g["game_type"] = "bowl"
        elif w >= 995:
            g["game_type"] = "playoff"
            g["round_label"] = round_labels.get(w, f"Playoff Wk {w}")
        else:
            g["game_type"] = "regular"

    # Build week labels for the filter
    week_labels = {}
    for w in weeks:
        when = _calendar(sess, season, w)
        if w >= BOWL_WEEK:
            week_labels[w] = "Bowl games"
        elif w in round_labels:
            week_labels[w] = f"{round_labels[w]}, {when['short']}" if when["short"] else round_labels[w]
        else:
            week_labels[w] = f"Week {w}, {when['short']}" if when["short"] else f"Week {w}"

    # Conference and team filters run after the box score indexes are set,
    # so every link still points at the right game. Then cut the page.
    known = list(season.conferences.keys())
    team_conf = {t: c for c, ts in season.conferences.items() for t in ts}
    independents = any(t not in team_conf for g in serialized for t in (g["home_team"], g["away_team"]))
    if conference:
        def in_conf(t):
            c = team_conf.get(t, "")
            return (c not in known) if conference == "Independent" else c == conference
        serialized = [g for g in serialized if in_conf(g["home_team"]) or in_conf(g["away_team"])]
    if q.strip():
        t = q.strip().lower()
        serialized = [g for g in serialized if t in g["home_team"].lower() or t in g["away_team"].lower()]
    page_rows, pager = _paginate(serialized, request)

    return templates.TemplateResponse("college/schedule.html", _ctx(
        request, section="college", session_id=session_id,
        games=page_rows, pager=pager, weeks=weeks, week_labels=week_labels,
        selected_week=week, conference=conference, q=q.strip(),
        conferences=sorted(known), independents=independents,
        season_name=getattr(season, "name", "Season"),
    ))


@router.get("/college/{session_id}/polls", response_class=HTMLResponse)
def college_polls(request: Request, session_id: str, week: int = 0):
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)

    dynasty = sess.get("dynasty")
    prestige_map = None
    if dynasty and hasattr(dynasty, "team_prestige") and dynasty.team_prestige:
        prestige_map = dynasty.team_prestige

    polls = season.weekly_polls
    if not polls:
        return templates.TemplateResponse("college/polls.html", _ctx(
            request, section="college", session_id=session_id,
            polls=[], selected_week=0, weeks=[],
            season_name=getattr(season, "name", "Season"),
        ))

    weeks = sorted(set(p.week for p in polls))
    if week > 0:
        selected = [p for p in polls if p.week == week]
    else:
        selected = [polls[-1]]
        week = polls[-1].week

    serialized = [api["serialize_poll"](p, prestige_map=prestige_map) for p in selected]

    return templates.TemplateResponse("college/polls.html", _ctx(
        request, section="college", session_id=session_id,
        polls=serialized, selected_week=week, weeks=weeks,
        season_name=getattr(season, "name", "Season"),
    ))


def _all_college_games(season) -> list:
    """Return all completed games: regular season + playoff + bowl."""
    games = list(season.schedule)
    games.extend(season.playoff_bracket or [])
    for bg in (season.bowl_games or []):
        games.append(bg.game)
    return games


@router.get("/college/{session_id}/team/{team_name}", response_class=HTMLResponse)
def college_team(request: Request, session_id: str, team_name: str, sort: str = "yards"):
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)

    if team_name not in season.teams:
        raise HTTPException(404, f"Team '{team_name}' not found")

    team = season.teams[team_name]
    players = [api["serialize_player"](p) for p in team.players]
    record = season.standings.get(team_name)
    team_record = api["serialize_team_record"](record) if record else None

    # Team schedule – compute per-week game index for box score links
    week_counters_all = {}
    game_idx_map = {}  # map (week, home, away) -> week_game_idx
    for g in season.schedule:
        w = g.week
        idx = week_counters_all.get(w, 0)
        game_idx_map[(w, g.home_team, g.away_team)] = idx
        week_counters_all[w] = idx + 1

    # Also index playoff and bowl games for box score links
    for g in (season.playoff_bracket or []):
        w = g.week
        idx = week_counters_all.get(w, 0)
        game_idx_map[(w, g.home_team, g.away_team)] = idx
        week_counters_all[w] = idx + 1
    # Build a bowl name lookup by (week, home, away) for display
    bowl_name_map = {}
    for bg in (season.bowl_games or []):
        g = bg.game
        w = g.week
        idx = week_counters_all.get(w, 0)
        game_idx_map[(w, g.home_team, g.away_team)] = idx
        week_counters_all[w] = idx + 1
        bowl_name_map[(w, g.home_team, g.away_team)] = bg.name

    team_games = []
    for g in season.schedule:
        if g.home_team != team_name and g.away_team != team_name:
            continue
        sg = api["serialize_game"](g)
        sg["week_game_idx"] = game_idx_map.get((g.week, g.home_team, g.away_team), 0)
        team_games.append(sg)

    # Add playoff games
    for g in (season.playoff_bracket or []):
        if g.home_team != team_name and g.away_team != team_name:
            continue
        sg = api["serialize_game"](g)
        sg["week_game_idx"] = game_idx_map.get((g.week, g.home_team, g.away_team), 0)
        sg["is_playoff"] = True
        team_games.append(sg)

    # Add bowl games
    for bg in (season.bowl_games or []):
        g = bg.game
        if g.home_team != team_name and g.away_team != team_name:
            continue
        sg = api["serialize_game"](g)
        sg["week_game_idx"] = game_idx_map.get((g.week, g.home_team, g.away_team), 0)
        sg["is_bowl"] = True
        sg["bowl_name"] = bg.name
        team_games.append(sg)

    dynasty = sess.get("dynasty")
    prestige = None
    if dynasty and hasattr(dynasty, "team_prestige"):
        prestige = dynasty.team_prestige.get(team_name)

    # ── Academic profile (from team JSON) ──
    academics = {"median_gpa": None, "median_vat": None, "academic_tier": None}
    try:
        import os, json as _json
        _teams_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "teams")
        _team_key = team_name.lower().replace(" ", "_").replace("-", "_")
        _team_path = os.path.join(_teams_dir, f"{_team_key}.json")
        if os.path.exists(_team_path):
            with open(_team_path) as _f:
                _td = _json.load(_f)
            _ti = _td.get("team_info", {})
            academics["median_gpa"] = _ti.get("median_gpa")
            academics["median_vat"] = _ti.get("median_vat")
            academics["academic_tier"] = _ti.get("academic_tier", "")
    except Exception:
        pass

    # ── Aggregate team season stats from completed games ──
    team_season_stats = None
    completed_games_with_stats = []
    for game in _all_college_games(season):
        if not game.completed or not getattr(game, "full_result", None):
            continue
        if game.home_team != team_name and game.away_team != team_name:
            continue
        side = "home" if game.home_team == team_name else "away"
        stats = game.full_result.get("stats", {}).get(side)
        if stats:
            completed_games_with_stats.append(stats)

    if completed_games_with_stats:
        n = len(completed_games_with_stats)

        # Sum up totals
        total_yards = sum(s.get("total_yards", 0) for s in completed_games_with_stats)
        rushing_yards = sum(s.get("rushing_yards", 0) for s in completed_games_with_stats)
        rushing_carries = sum(s.get("rushing_carries", 0) for s in completed_games_with_stats)
        rushing_tds = sum(s.get("rushing_touchdowns", 0) for s in completed_games_with_stats)
        kp_yards = sum(s.get("kick_pass_yards", 0) for s in completed_games_with_stats)
        kp_att = sum(s.get("kick_passes_attempted", 0) for s in completed_games_with_stats)
        kp_comp = sum(s.get("kick_passes_completed", 0) for s in completed_games_with_stats)
        kp_tds = sum(s.get("kick_pass_tds", 0) for s in completed_games_with_stats)
        kp_ints = sum(s.get("kick_pass_interceptions", 0) for s in completed_games_with_stats)
        lateral_chains = sum(s.get("lateral_chains", 0) for s in completed_games_with_stats)
        lateral_yards = sum(s.get("lateral_yards", 0) for s in completed_games_with_stats)
        touchdowns = sum(s.get("touchdowns", 0) for s in completed_games_with_stats)
        dk_made = sum(s.get("drop_kicks_made", 0) for s in completed_games_with_stats)
        dk_att = sum(s.get("drop_kicks_attempted", 0) for s in completed_games_with_stats)
        pk_made = sum(s.get("place_kicks_made", 0) for s in completed_games_with_stats)
        pk_att = sum(s.get("place_kicks_attempted", 0) for s in completed_games_with_stats)
        fumbles = sum(s.get("fumbles_lost", 0) for s in completed_games_with_stats)
        tod = sum(s.get("turnovers_on_downs", 0) for s in completed_games_with_stats)
        penalties = sum(s.get("penalties", 0) for s in completed_games_with_stats)
        penalty_yards = sum(s.get("penalty_yards", 0) for s in completed_games_with_stats)
        delta_yards = sum(s.get("delta_yards", 0) for s in completed_games_with_stats)
        adjusted_yards = sum(s.get("adjusted_yards", s.get("total_yards", 0) + s.get("delta_yards", 0)) for s in completed_games_with_stats)
        delta_drives = sum(s.get("delta_drives", 0) for s in completed_games_with_stats)
        delta_scores_total = sum(s.get("delta_scores", 0) for s in completed_games_with_stats)
        bonus_poss = sum(s.get("bonus_possessions", 0) for s in completed_games_with_stats)
        bonus_scores = sum(s.get("bonus_possession_scores", 0) for s in completed_games_with_stats)
        bonus_yards = sum(s.get("bonus_possession_yards", 0) for s in completed_games_with_stats)
        successful_laterals = sum(s.get("successful_laterals", 0) for s in completed_games_with_stats)
        total_plays = sum(s.get("total_plays", 0) for s in completed_games_with_stats)

        # EPA: handle both dict (from calculate_game_epa) and number values
        total_epa = 0
        for s in completed_games_with_stats:
            epa_val = s.get("epa", 0)
            if isinstance(epa_val, dict):
                total_epa += epa_val.get("total_epa", epa_val.get("wpa", 0))
            elif isinstance(epa_val, (int, float)):
                total_epa += epa_val

        # Down conversions (keys are ints 4, 5, 6)
        down_conv = {}
        for d in [4, 5, 6]:
            att_total = 0
            conv_total = 0
            for s in completed_games_with_stats:
                dc = s.get("down_conversions", {})
                dd = dc.get(d, dc.get(str(d), {}))
                att_total += dd.get("attempts", 0)
                conv_total += dd.get("converted", 0)
            down_conv[d] = {
                "att": att_total,
                "conv": conv_total,
                "rate": round(conv_total / max(1, att_total) * 100, 1),
            }

        # Averages from viperball_metrics and viper_efficiency
        viper_eff_vals = [s.get("viper_efficiency", 0) for s in completed_games_with_stats if s.get("viper_efficiency") is not None]
        team_rating_vals = []
        for s in completed_games_with_stats:
            vm = s.get("viperball_metrics", {})
            if vm and vm.get("team_rating") is not None:
                team_rating_vals.append(vm["team_rating"])

        team_season_stats = {
            "games_played": n,
            "total_yards": int(round(total_yards)),
            "total_plays": int(round(total_plays)),
            "avg_yards": round(total_yards / n, 1),
            "yards_per_play": round(total_yards / max(1, total_plays), 1),
            "rushing_yards": int(round(rushing_yards)),
            "avg_rushing": round(rushing_yards / n, 1),
            "rushing_carries": int(round(rushing_carries)),
            "rushing_tds": int(round(rushing_tds)),
            "yards_per_carry": round(rushing_yards / max(1, rushing_carries), 1),
            "kick_pass_yards": int(round(kp_yards)),
            "kp_attempts": kp_att,
            "kp_completions": kp_comp,
            "kp_comp_pct": round(kp_comp / max(1, kp_att) * 100, 1),
            "kp_tds": kp_tds,
            "kp_ints": kp_ints,
            "lateral_chains": lateral_chains,
            "lateral_yards": int(round(lateral_yards)),
            "successful_laterals": successful_laterals,
            "lateral_pct": round(successful_laterals / max(1, lateral_chains) * 100, 1),
            "touchdowns": touchdowns,
            "dk_made": dk_made,
            "dk_att": dk_att,
            "pk_made": pk_made,
            "pk_att": pk_att,
            "fumbles": fumbles,
            "tod": tod,
            "penalties": penalties,
            "penalty_yards": int(round(penalty_yards)),
            "delta_yards": int(round(delta_yards)),
            "adjusted_yards": int(round(adjusted_yards)),
            "delta_drives": delta_drives,
            "delta_scores": delta_scores_total,
            "kill_rate": round(delta_scores_total / max(1, delta_drives) * 100, 1) if delta_drives > 0 else None,
            "bonus_possessions": bonus_poss,
            "bonus_scores": bonus_scores,
            "bonus_yards": bonus_yards,
            "total_epa": round(total_epa, 1),
            "avg_epa": round(total_epa / n, 2),
            "down_conv_4": down_conv[4],
            "down_conv_5": down_conv[5],
            "down_conv_6": down_conv[6],
            "avg_team_rating": round(sum(team_rating_vals) / max(1, len(team_rating_vals)), 1) if team_rating_vals else None,
            "avg_viper_eff": round(sum(viper_eff_vals) / max(1, len(viper_eff_vals)), 3) if viper_eff_vals else None,
        }

    # ── Aggregate per-player season stats ──
    player_season_stats = {}
    for game in _all_college_games(season):
        if not game.completed or not getattr(game, "full_result", None):
            continue
        if game.home_team != team_name and game.away_team != team_name:
            continue
        side = "home" if game.home_team == team_name else "away"
        ps = game.full_result.get("player_stats", {})
        for p in ps.get(side, []):
            key = p["name"]
            if key not in player_season_stats:
                player_season_stats[key] = dict(player_totals.new_totals(), name=key, tag=p.get("tag", ""),
                                                games_played=0)
            agg = player_season_stats[key]
            agg["games_played"] += 1
            player_totals.add_box(agg, player_totals.player_box(p))

    for r in player_season_stats.values():
        player_totals.finish_totals(r, r["games_played"])

    # Build merged roster: player info + season stats, then sort
    sorted_roster = []
    _pids = {p.name: getattr(p, "player_id", "") for p in team.players}
    for p_ser in players:
        ps = player_season_stats.get(p_ser["name"])
        if ps is None:
            ps = dict(player_totals.new_totals(), games_played=0)
            player_totals.finish_totals(ps, 0)
        entry = {**p_ser, **ps}
        _pid = _pids.get(p_ser["name"])
        entry["face_src"] = _face_url_for(_pid, team.name, team.players) if _pid else None
        sorted_roster.append(entry)

    roster_sorts = {
        "series_plays": "series_plays", "disruption": "disruption", "run_stuffs": "run_stuffs",
        "all_purpose_yards": "all_purpose_yards", "rushing_yards": "rushing_yards", "kicking_points": "kicking_points",
        "yards": "yards", "tds": "tds", "touches": "touches",
        "ypc": "yards_per_touch", "rush_carries": "rush_carries",
        "rushing_tds": "rushing_tds", "fumbles": "fumbles",
        "laterals": "laterals_thrown", "lateral_rec": "lateral_receptions",
        "lateral_tds": "lateral_tds",
        "kick_pass_yards": "kick_pass_yards", "kp_tds": "kick_pass_tds",
        "kp_pct": "kp_pct", "kp_ints": "kick_pass_interceptions_thrown",
        "kp_rec": "kick_pass_receptions",
        "rec_yds": "kick_pass_receiving_yards", "rec_tds": "kick_pass_receiving_tds",
        "kick_pct": "kick_pct", "punting": "punting",
        "tackles": "tackles", "tfl": "tfl", "sacks": "sacks",
        "hurries": "hurries", "def_ints": "def_ints",
        "dtd": "discounts", "marks": "marks", "fk": "free_kicks_made",
        "kr_yds": "kick_return_yards", "pr_yds": "punt_return_yards",
        "st_tackles": "st_tackles",
        "bells": "keeper_bells", "deflections": "kick_deflections",
        "blocks": "blocks", "pancakes": "pancakes",
        "conversions": "conversions", "stops": "stops", "wpa": "conversions",
    }
    sort_key = roster_sorts.get(sort, "yards")
    sorted_roster.sort(key=lambda x: x.get(sort_key, 0), reverse=True)

    # ── Collect awards for this team ──
    team_awards = []
    # Weekly awards (player & coach of the week) — show as they happen
    for wa in getattr(season, 'weekly_awards', []):
        if wa.get("team_name") == team_name:
            team_awards.append({
                "award": wa["award"], "player": wa["player_name"],
                "position": wa.get("position", ""), "level": f"Week {wa['week']}",
            })
    if sess.get("phase") == "complete":
        try:
            honors = _cached_season_awards(sess)
            # Individual national awards
            for a in honors.individual_awards:
                if a.team_name == team_name:
                    team_awards.append({"award": a.award_name, "player": a.player_name,
                                        "position": a.position, "level": "National"})
            # All-CVL teams
            for tier_label, tier_obj in [
                ("All-CVL First Team", honors.all_american_first),
                ("All-CVL Second Team", honors.all_american_second),
                ("All-CVL Third Team", honors.all_american_third),
                ("All-CVL Honorable Mention", honors.honorable_mention),
                ("All-Freshman Team", honors.all_freshman),
            ]:
                if tier_obj:
                    for slot in tier_obj.slots:
                        if slot.team_name == team_name:
                            team_awards.append({"award": tier_label, "player": slot.player_name,
                                                "position": slot.position, "level": "National"})
            # Conference awards
            for conf_name, conf_awards_list in honors.conference_awards.items():
                for a in conf_awards_list:
                    if a.team_name == team_name:
                        team_awards.append({"award": a.award_name, "player": a.player_name,
                                            "position": a.position, "level": "Conference"})
            # All-Conference teams
            for conf_name, conf_teams_dict in honors.all_conference_teams.items():
                for tier_key, tier_obj in conf_teams_dict.items():
                    tier_label = f"All-{conf_name} {tier_obj.team_level.replace('_', ' ').title()}"
                    for slot in tier_obj.slots:
                        if slot.team_name == team_name:
                            team_awards.append({"award": tier_label, "player": slot.player_name,
                                                "position": slot.position, "level": "Conference"})
        except Exception:
            pass

    # ── Coaching staff for this team ──
    from engine.coach_career import ensure as coach_career, caller
    coaching_staff = []
    staff_dict = (season.coaching_staffs or {}).get(team_name, {})
    if staff_dict:
        from engine.coaching import CoachCard
        staff_dict = {role: CoachCard.from_dict(c) if isinstance(c,dict) else c for role,c in staff_dict.items() if c}
        callers = {role:caller(staff_dict,role) for role in ("oc","dc","stc")}
        from engine.coach_roles import ALL_ROLES, POSITION_LABELS
        for role in ALL_ROLES:
            card = staff_dict.get(role)
            if not card:
                continue
            if isinstance(card, dict):
                card = CoachCard.from_dict(card)
            role_label = {"head_coach": "HC", "oc": "OC", "dc": "DC", "stc": "STC"}.get(role, POSITION_LABELS.get(role,role))
            coaching_staff.append({
                "role": role, "role_label": role_label,
                "name": card.full_name,
                "overall": round(card.visible_score, 1),
                "classification_label": card.classification_label,
                "composure_label": card.composure_label,
                "reputation": round(coach_career(card)["reputation"]),
                "former_hc": coach_career(card)["ever_head_coach"] and role!="head_coach",
                "calls": [k.upper() for k,c in callers.items() if c and c.coach_id==card.coach_id],
                "career_wins": _live_career(card, sess, team_name)["wins"],
                "career_losses": _live_career(card, sess, team_name)["losses"],
                "win_pct": round(_live_career(card, sess, team_name)["pct"], 3),
                "championships": card.championships,
                "philosophy": card.philosophy,
                "coaching_style": card.coaching_style,
                "salary": card.contract_salary,
                "years_left": card.contract_years_remaining,
                "face_src": _coach_face_url_for(card.coach_id, card.gender, team_name, card.age),
                "power_play": card.power_play, "penalty_kill": card.penalty_kill,
            })

    # ── Postseason history ──
    postseason_entries = []

    # Bowl games
    for bg in getattr(season, 'bowl_games', []):
        g = bg.game
        if team_name in (g.home_team, g.away_team) and g.completed:
            opp = g.away_team if g.home_team == team_name else g.home_team
            hs, aws = (g.home_score or 0), (g.away_score or 0)
            won = (hs > aws and g.home_team == team_name) or (aws > hs and g.away_team == team_name)
            score_str = f"{max(hs, aws):.1f}-{min(hs, aws):.1f}" if won else f"{min(hs, aws):.1f}-{max(hs, aws):.1f}"
            postseason_entries.append({
                "event": bg.name,
                "result": "W" if won else "L",
                "opponent": opp,
                "score": score_str,
                "mvp": getattr(bg, 'mvp_name', None),
            })

    # Playoff bracket
    _ROUND_NAMES = {
        996: "First Round", 997: "Second Round", 998: "Quarterfinals",
        999: "Semifinals", 1000: "National Championship",
    }
    for game in (season.playoff_bracket or []):
        if team_name not in (game.home_team, game.away_team) or not game.completed:
            continue
        opp = game.away_team if game.home_team == team_name else game.home_team
        hs, aws = (game.home_score or 0), (game.away_score or 0)
        won = (hs > aws and game.home_team == team_name) or (aws > hs and game.away_team == team_name)
        score_str = f"{max(hs, aws):.1f}-{min(hs, aws):.1f}" if won else f"{min(hs, aws):.1f}-{max(hs, aws):.1f}"
        round_name = _ROUND_NAMES.get(game.week, f"Round {game.week}")
        postseason_entries.append({
            "event": f"National Playoff — {round_name}",
            "result": "W" if won else "L",
            "opponent": opp,
            "score": score_str,
            "mvp": getattr(game, 'mvp_name', None),
        })

    benchmarks = _game_benchmarks_from_season(season)

    # ── Championship banners ──
    # Current season achievement (from playoff bracket)
    current_season_achievement = None
    if season.champion == team_name:
        current_season_achievement = "champion"
    else:
        # Check playoff bracket for highest round reached
        highest_week = 0
        for game in (season.playoff_bracket or []):
            if team_name in (game.home_team, game.away_team):
                highest_week = max(highest_week, game.week)
        if highest_week == 1000:
            current_season_achievement = "finalist"
        elif highest_week >= 999:
            current_season_achievement = "final_four"
        elif highest_week == 998:
            current_season_achievement = "sweet_16"
        elif highest_week > 0:
            current_season_achievement = "playoff"

    # Check conference champion for current season
    current_conf_champ = False
    try:
        conf_champ_map = season.get_conference_champions()
        current_conf_champ = team_name in set(conf_champ_map.values())
    except Exception:
        pass

    # Check bowl result for current season
    current_bowl_win = False
    current_bowl_appearance = False
    for bg in getattr(season, 'bowl_games', []):
        g = bg.game
        if team_name in (g.home_team, g.away_team):
            current_bowl_appearance = True
            if g.completed and g.home_score is not None and g.away_score is not None:
                if (g.home_score > g.away_score and team_name == g.home_team) or \
                   (g.away_score > g.home_score and team_name == g.away_team):
                    current_bowl_win = True
            break

    # Dynasty history banners (across all seasons)
    banners = []
    team_hist = None
    if dynasty and hasattr(dynasty, 'team_histories'):
        team_hist = dynasty.team_histories.get(team_name)
    if team_hist:
        # Use dataclass attributes directly
        champ_years = getattr(team_hist, 'championship_years', [])
        finalist_years = getattr(team_hist, 'finalist_years', [])
        final_four_years = getattr(team_hist, 'final_four_years', [])
        sweet_16_years = getattr(team_hist, 'sweet_16_years', [])
        conf_title_years = getattr(team_hist, 'conference_title_years', [])

        if champ_years:
            banners.append({"type": "champion", "label": "National Champions", "years": sorted(champ_years), "count": len(champ_years)})
        if finalist_years:
            banners.append({"type": "finalist", "label": "National Finalist", "years": sorted(finalist_years), "count": len(finalist_years)})
        if final_four_years:
            banners.append({"type": "final_four", "label": "Final Four", "years": sorted(final_four_years), "count": len(final_four_years)})
        if sweet_16_years:
            banners.append({"type": "sweet_16", "label": "Sweet 16", "years": sorted(sweet_16_years), "count": len(sweet_16_years)})

        # Playoff appearances (excluding those already covered by higher achievements)
        total_po = getattr(team_hist, 'total_playoff_appearances', 0)
        higher_count = len(champ_years) + len(finalist_years) + len(final_four_years) + len(sweet_16_years)
        remaining_po = total_po - higher_count
        if remaining_po > 0:
            banners.append({"type": "playoff", "label": "Playoff Appearances", "years": [], "count": remaining_po})

        if conf_title_years:
            banners.append({"type": "conference", "label": "Conference Champions", "years": sorted(conf_title_years), "count": len(conf_title_years)})

        # Bowl wins (only if not covered by playoff achievement)
        bowl_wins = getattr(team_hist, 'total_bowl_wins', 0)
        if bowl_wins > 0:
            banners.append({"type": "bowl_win", "label": "Bowl Wins", "years": [], "count": bowl_wins})

    # If no dynasty, show current season achievement
    if not team_hist:
        if current_season_achievement == "champion":
            banners.append({"type": "champion", "label": "National Champions", "years": [], "count": 1})
        elif current_season_achievement == "finalist":
            banners.append({"type": "finalist", "label": "National Finalist", "years": [], "count": 1})
        elif current_season_achievement == "final_four":
            banners.append({"type": "final_four", "label": "Final Four", "years": [], "count": 1})
        elif current_season_achievement == "sweet_16":
            banners.append({"type": "sweet_16", "label": "Sweet 16", "years": [], "count": 1})
        elif current_season_achievement == "playoff":
            banners.append({"type": "playoff", "label": "Playoff Appearance", "years": [], "count": 1})
        if current_conf_champ:
            banners.append({"type": "conference", "label": "Conference Champion", "years": [], "count": 1})
        if current_bowl_win:
            banners.append({"type": "bowl_win", "label": "Bowl Win", "years": [], "count": 1})
        elif current_bowl_appearance and not current_season_achievement:
            banners.append({"type": "bowl_appearance", "label": "Bowl Appearance", "years": [], "count": 1})

    # ── Season-by-season history (dynasty only) ──
    season_history = []
    if team_hist and getattr(team_hist, 'season_records', None):
        for yr in sorted(team_hist.season_records.keys(), reverse=True):
            sr = team_hist.season_records[yr]
            postseason_label = ""
            if sr.get("champion"):
                postseason_label = "National Champion"
            elif sr.get("finalist"):
                postseason_label = "National Finalist"
            elif sr.get("final_four"):
                postseason_label = "Final Four"
            elif sr.get("sweet_16"):
                postseason_label = "Sweet 16"
            elif sr.get("playoff"):
                postseason_label = "Playoff"
            if sr.get("bowl_win"):
                bowl_label = f"{sr.get('bowl_name', 'Bowl')} (W)"
                postseason_label = f"{postseason_label} · {bowl_label}" if postseason_label else bowl_label
            elif sr.get("bowl"):
                bowl_label = f"{sr.get('bowl_name', 'Bowl')} (L)"
                postseason_label = f"{postseason_label} · {bowl_label}" if postseason_label else bowl_label
            if sr.get("conference_champion") and "Champion" not in postseason_label:
                cc = "Conf. Champ"
                postseason_label = f"{postseason_label} · {cc}" if postseason_label else cc
            total_games = max(1, sr.get("wins", 0) + sr.get("losses", 0))
            season_history.append({
                "year": yr,
                "record": f"{sr.get('wins', 0)}-{sr.get('losses', 0)}",
                "postseason": postseason_label,
                "ppg": round(sr.get("points_for", 0) / total_games, 1),
                "opp_ppg": round(sr.get("points_against", 0) / total_games, 1),
            })

    # ── Team Chemistry composition snapshot ──
    # Resolve HC from dynasty staffs if available so archetype mapping shows.
    team_chemistry = None
    try:
        from engine.chemistry import compute_chemistry
        dynasty_obj = sess.get("dynasty") if sess else None
        staffs = sess.get("coaching_staffs") if sess else None
        if not staffs and dynasty_obj and getattr(dynasty_obj, "_coaching_staffs", None):
            staffs = dynasty_obj._coaching_staffs
        hc = (staffs or {}).get(team_name, {}).get("head_coach") if staffs else None
        chem_state = compute_chemistry(team, hc)
        team_chemistry = {
            "tone": round(chem_state.tone, 1),
            "fabric": round(chem_state.fabric, 1),
            "drag": round(chem_state.drag, 1),
            "tilt": round(chem_state.tilt, 1),
            "spine": round(chem_state.spine, 1),
            "pipeline": round(chem_state.pipeline, 1),
            "franchise_count": chem_state.franchise_count,
            "hc_classification": hc.classification if hc else None,
            "hc_archetype": hc.chemistry_archetype if hc else None,
            "hc_message": hc.message if hc else None,
            "hc_standard": hc.standard if hc else None,
            "hc_growth": hc.growth if hc else None,
        }
    except Exception:
        team_chemistry = None

    # The program's four Delta schemes and how well it knows each.
    delta_now = []
    _book = ((getattr(season, "team_installations", None) or {}).get(team_name) or {}).get("delta_schemes")
    if _book:
        from engine import delta_schemes as _ds
        _by = {"stc": "coordinator's pick", "head_coach": "head coach's pick", "program": "program's pick"}
        from stats_site import delta_skill as _dsk
        _pred = _dsk.predicted(_book)
        _row = next((r for r in _cached_college_team_agg(season) if r.get("team") == team_name), {})
        for _f in _ds.FAMILIES:
            _sc = _ds.scheme_for(_book, _f)
            delta_now.append({"unit": _ds.UNIT_LABELS[_f], "scheme": _sc.label,
                              "by": _by.get((_book.get("chosen_by") or {}).get(_f), ""),
                              "known": int(round(_ds.proficiency(_book, _f))),
                              "predicted": _pred.get(_f),
                              "est": _row.get("est_" + _f), "n": _row.get("n_" + _f, 0)})
    return templates.TemplateResponse("college/team.html", _ctx(
        request, section="college", session_id=session_id, delta_now=delta_now,
        team=team, team_name=team_name, players=players,
        record=team_record, games=team_games, prestige=prestige,
        team_stats=team_season_stats,
        sorted_roster=sorted_roster, sort=sort,
        team_awards=team_awards,
        coaching_staff=coaching_staff,
        postseason=postseason_entries,
        stadium_url=_stadium_url_for(team_name),
        banner_url=_banner_url_for(team_name),
        benchmarks=benchmarks,
        banners=banners,
        season_history=season_history,
        academics=academics,
        team_chemistry=team_chemistry,
        nil=_team_pay_section(sess, team_name),
        installation=_installation_for(season, team_name),
        season_tactics=_team_season_tactics(season, team_name),
        field_width=_team_field_width(season, team_name),
        phase=sess.get("phase"),
        front=_team_front(season, team_name),
    ))


def _team_front(season, team_name):
    """Pass rush, run stop and blocking grades for a team's lines, with a
    letter and a league rank, and the player who leads each one."""
    from engine import front_ratings as FR
    import statistics
    grades = _cache_get(season, "front_grades")
    if grades is None:
        grades = {t: FR.front_grades(tm.players) for t, tm in season.teams.items()}
        _cache_set(season, "front_grades", grades)
    mine = grades.get(team_name)
    if not mine:
        return None
    team = season.teams[team_name]
    lead = {
        "pass_rush": ("Defensive Line", FR.pass_rush_composite),
        "run_stop": ("Defensive Line", FR.run_stop_composite),
        "pass_block": ("Offensive Line", FR.pass_block_composite),
        "run_block": ("Offensive Line", FR.run_block_composite),
    }
    labels = {"pass_rush": "Pass rush", "run_stop": "Run stop",
              "pass_block": "Pass block", "run_block": "Run block"}
    rows = []
    for key, label in labels.items():
        vals = [g[key] for g in grades.values() if g.get(key)]
        if not vals or not mine.get(key):
            continue
        mean = statistics.mean(vals)
        sd = statistics.pstdev(vals) or 1.0
        rank = 1 + sum(1 for v in vals if v > mine[key])
        pos, fn = lead[key]
        group = [p for p in team.players if p.position == pos]
        best = max(group, key=fn) if group else None
        rows.append({"key": key, "label": label, "value": mine[key], "grade": FR.letter_grade(mine[key], mean, sd),
                     "rank": rank, "of": len(vals),
                     "pct": max(4, min(100, round(50 + (mine[key] - mean) / sd * 20))),
                     "leader": best.name if best else None})
    return {"rows": rows, "teams": len(grades)} if rows else None


def _style_label(key: str, kind: str) -> str:
    from engine.game_engine import OFFENSE_STYLES, DEFENSE_STYLES
    table = OFFENSE_STYLES if kind == "offense" else DEFENSE_STYLES
    return table.get(key, {}).get("label", key.replace("_", " ").title() if key else "")


@router.get("/college/{session_id}/coach/{team_name}/{coach_role}", response_class=HTMLResponse)
def college_coach(request: Request, session_id: str, team_name: str, coach_role: str):
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)

    if team_name not in season.teams:
        raise HTTPException(404, f"Team '{team_name}' not found")

    staff_dict = (season.coaching_staffs or {}).get(team_name, {})
    card = staff_dict.get(coach_role)
    if not card:
        raise HTTPException(404, f"No coach found for role '{coach_role}' at {team_name}")

    from engine.coaching import CoachCard
    if isinstance(card, dict):
        card = CoachCard.from_dict(card)

    from engine.coach_roles import POSITION_LABELS
    role_label = {"head_coach": "Head Coach", "oc": "Offensive Coordinator",
                  "dc": "Defensive Coordinator", "stc": "Special Teams Coordinator"}.get(coach_role, POSITION_LABELS.get(coach_role,coach_role))

    from engine.coach_career import ensure as coach_career, active_management, caller, seeks_hc, requires_calls
    staff_dict = {role: CoachCard.from_dict(c) if isinstance(c,dict) else c for role,c in staff_dict.items() if c}
    career = coach_career(card)
    callers = {role:caller(staff_dict,role) for role in ("oc","dc","stc")}
    calling_roles = [role.upper() for role,c in callers.items() if c and c.coach_id==card.coach_id]
    # Career history
    career_history = []
    for stop in (card.career_history or []):
        if isinstance(stop, dict):
            career_history.append(stop)
        else:
            career_history.append(stop.to_dict())

    # Coaching tree
    coaching_tree = list(card.coaching_tree or [])

    # Team record this season
    record = season.standings.get(team_name)
    season_record = record.record_str if record else "0-0"

    # Collect awards for this coach
    coach_awards = []
    coach_display = card.full_name
    coach_display_paren = f"{card.full_name} ({team_name})"
    # Weekly awards
    for wa in getattr(season, 'weekly_awards', []):
        if wa.get("position") == "Coach" and wa.get("team_name") == team_name:
            coach_awards.append({
                "award": wa["award"], "detail": f"Week {wa['week']}",
                "stat_line": wa.get("stat_line", ""),
            })
    # End-of-season awards
    if sess.get("phase") == "complete":
        try:
            honors = _cached_season_awards(sess)
            # National Coach of the Year
            if honors.coach_of_year and (team_name in honors.coach_of_year):
                coach_awards.append({"award": "National Coach of the Year", "detail": "Season", "stat_line": season_record})
            # Conference awards
            for conf_name, conf_awards_list in honors.conference_awards.items():
                for a in conf_awards_list:
                    if a.position == "Coach" and a.team_name == team_name:
                        coach_awards.append({"award": a.award_name, "detail": "Season", "stat_line": season_record})
        except Exception:
            pass

    # Personality sliders for display
    sliders = card.personality_sliders or {}

    # COACH-FP-01: what this staff actually did this season
    from engine.fingerprint import team_fingerprint
    fingerprint = team_fingerprint([g for g in season.schedule if g.completed], team_name)
    _cfg = (getattr(season, "style_configs", None) or {}).get(team_name, {})
    offense_school = _style_label(_cfg.get("offense_style", ""), "offense")
    defense_school = _style_label(_cfg.get("defense_style", ""), "defense")

    # Postseason combined stats (playoff + bowl)
    bowl_count = sum(1 for a in (card.career_awards or []) if a.get("level") == "postseason")
    postseason_apps = card.playoff_appearances + bowl_count
    postseason_wins = card.playoff_wins + bowl_count  # bowl award = bowl win

    return templates.TemplateResponse("college/coach.html", _ctx(
        request, section="college", session_id=session_id,
        coach=card, record=_live_career(card, sess, team_name),
        team_name=team_name, role=coach_role, role_label=role_label,
        punt_philosophy=(_punt_label(card) if coach_role == "head_coach" else None),
        career_history=career_history, coaching_tree=coaching_tree,
        career_evidence=list(reversed(career.get("history",[]))),
        career_reputation=round(career["reputation"]), role_years=career.get("role_years",{}),
        sc_career=_sc_career_view(career.get("sc_career")),
        former_hc=career["ever_head_coach"] and coach_role!="head_coach",
        management_profile=active_management(card), calling_roles=calling_roles,
        seeking_hc=seeks_hc(card), requires_calls=requires_calls(card,coach_role),
        season_record=season_record, coach_awards=coach_awards,
        sliders=sliders, fingerprint=fingerprint,
        offense_school=offense_school, defense_school=defense_school,
        postseason_apps=postseason_apps, postseason_wins=postseason_wins,
        face_src=_coach_face_url_for(card.coach_id, card.gender, team_name, card.age),
        money_moves=_coach_money_moves(card),
        money_now=_coach_money_now(card, sess),
        profile=_coach_profile(card, sess, season, team_name, coach_role),
    ))


def _coach_profile(card, sess, season, team_name, coach_role):
    """The career profile: the bio strip's facts, one row per season
    grouped by school, expected against actual wins, and the moves."""
    from engine import coach_ladder as cl
    from engine import coach_money as cmy
    dyn = sess.get("dynasty")
    year = getattr(dyn, "current_year", None) if dyn is not None else None
    rec = (getattr(season, "standings", {}) or {}).get(team_name)
    live = None
    done = any(r.get("year") == (year or 0) - 1 and r.get("team") == team_name
               and r.get("wins") == getattr(rec, "wins", None) and r.get("losses") == getattr(rec, "losses", None)
               for r in cl.seasons_of(card))   # the offseason: that season is already on her card
    if year is not None and rec is not None and not done:
        poll = season.get_latest_poll() if hasattr(season, "get_latest_poll") else None
        rank = next((r.rank for r in (poll.rankings if poll else []) if r.team_name == team_name), None)
        live = {"year": year, "team": team_name, "role": coach_role, "wins": rec.wins,
                "losses": rec.losses, "conf_wins": getattr(rec, "conf_wins", None),
                "conf_losses": getattr(rec, "conf_losses", None), "rank": rank,
                "conference": getattr(rec, "conference", "")}
    coy = {}
    for y, aw in (getattr(dyn, "awards_history", {}) or {}).items() if dyn is not None else []:
        team = (getattr(aw, "honors", None) or {}).get("coach_of_year_team")
        if team:
            coy[int(y)] = team
    prof = cl.career_profile(card, live=live, coy_teams=coy)
    prof["tenure"] = cl.tenure_words(card, team_name, coach_role, year)
    # Head coaching record only. The card's career totals count every
    # season on a staff; they stand for a head coach who never coached
    # under anyone in the seasons recorded here.
    hw, hl = sum(s["wins"] for s in prof["split"]), sum(s["losses"] for s in prof["split"])
    if coach_role == "head_coach" and all(r["hc"] for r in prof["rows"]) and not any(
            e["role"] != "head_coach" for e in prof["earlier"]):
        tot = _live_career(card, sess, team_name)
        hw, hl = max(hw, tot["wins"]), max(hl, tot["losses"])
    prof["hc_wins"], prof["hc_losses"] = hw, hl
    prof["hc_pct"] = hw / (hw + hl) if hw + hl else None
    prof["salary"] = int(getattr(card, "contract_salary", 0) or 0)
    prof["booster"] = cmy.booster_of(card)
    prof["years_left"] = int(getattr(card, "contract_years_remaining", 0) or 0)
    prof["buyout"] = int(getattr(card, "contract_buyout", 0) or 0)
    tree = [t for t in (getattr(card, "coaching_tree", None) or []) if t.get("coach_id") != card.coach_id]
    prof["mentor"] = tree[-1] if tree else None
    prof["tree_size"] = len(tree)
    return prof


_MONEY_KIND = {"extension": "Extension", "promotion": "Promoted from the staff", "hired": "Hired",
               "free_agent": "Hired", "fired": "Hired", "contract_expired": "Hired",
               "seeking_hc": "Hired away", "seeking_coordinator": "Hired away", "pursued": "Hired away",
               "generated_fill": "Hired", "alumni_entry": "Hired", "sc_move": "Hired from S&C",
               "renewed": "New contract", "kept": "Kept against a bigger offer",
               "priced_out": "Priced out", "poached": "Hired away", "coord_hired": "Hired as head coach",
               "lateral": "Stepped down to coordinator"}


def _coach_money_moves(card):
    """Her contract record: new deals, extensions with their reasons,
    promotions from inside the staff, and booster money."""
    from engine import coach_money as cmy
    from engine.coach_roles import POSITION_LABELS
    names = {"head_coach": "head coach", "oc": "offensive coordinator", "dc": "defensive coordinator",
             "stc": "special teams coordinator"}
    rows = []
    for r in cmy.career_moves(card):
        kind = r.get("kind", "")
        role = names.get(r.get("role"), POSITION_LABELS.get(r.get("role"), str(r.get("role") or "")).lower() + " coach")
        if kind == "extension":
            what = (f"{r.get('years', 0)} more {'year' if r.get('years') == 1 else 'years'} for the "
                    + ", ".join(r.get("reasons") or []) + f" in {r.get('season')}")
        elif kind == "promotion":
            frm = r.get("from_role")
            what = f"to {role}, from {names.get(frm, POSITION_LABELS.get(frm, str(frm)).lower() + ' coach')}"
        elif kind == "priced_out":
            what = f"asked {r.get('ask', 0):,} bucks, {r.get('team')} could pay {r.get('cap', 0):,}"
        else:
            what = role
        rows.append({"year": r.get("year"), "label": _MONEY_KIND.get(kind, kind.replace("_", " ").capitalize()),
                     "team": r.get("team"), "what": what, "salary": r.get("salary_after") if kind == "extension" else r.get("salary"),
                     "booster": r.get("booster", 0), "years": r.get("years") if kind != "extension" else None,
                     "kind": kind})
    return rows


def _coach_money_now(card, sess):
    from engine import coach_money as cmy
    dyn = sess.get("dynasty")
    year = getattr(dyn, "current_year", 0) if dyn is not None else 0
    row = cmy.coach_row(card, year)
    row["salary"] = int(getattr(card, "contract_salary", 0) or 0)
    row["years"] = int(getattr(card, "contract_years_remaining", 0) or 0)
    return row


def _defensive_call_log(fr, side):
    """One row per defensive call made by `side`, with the situation it was made in."""
    rows = []
    for p in (fr or {}).get("play_by_play") or []:
        d = p.get("defensive_call")
        if not isinstance(d, dict) or d.get("defending_side") != side:
            continue
        c = d.get("tactical_context") or {}
        ev = p.get("rush_event") or {}
        t = p.get("time_remaining", c.get("time_remaining"))
        off_score = p.get("away_score") if side == "home" else p.get("home_score")
        def_score = p.get("home_score") if side == "home" else p.get("away_score")
        pid = d.get("package_id")
        rows.append({
            "n": p.get("play_number"), "q": p.get("quarter", c.get("quarter")),
            "clock": f"{int(t) // 60}:{int(t) % 60:02d}" if isinstance(t, (int, float)) else "",
            "down": p.get("down", c.get("down")), "togo": p.get("yards_to_go", c.get("yards_to_go")),
            "field": p.get("field_position", c.get("field_position")),
            "score": f"{_fmt_pts(def_score)}-{_fmt_pts(off_score)}" if def_score is not None else "",
            "drive": _label(c.get("drive_start") or p.get("possession_origin")),
            "drive_play": c.get("drive_play_index", p.get("possession_snap_index")),
            "def_energy": c.get("defense_energy", p.get("defense_energy")),
            "off_energy": c.get("offense_energy"),
            "recent": [(lab, c.get(k)) for lab, k in (("Kick", "recent_kick_rate"), ("Deep", "recent_deep_rate"),
                                                       ("Explosive", "recent_explosive_rate"),
                                                       ("Perimeter", "recent_perimeter_rate"),
                                                       ("Lateral", "recent_lateral_rate")) if c.get(k)],
            "alignment": _label(d.get("alignment")), "blitz": bool(d.get("blitz")),
            "called": d.get("intended_rushers"),
            "package": _package_name(pid) if pid else "",
            "package_side": (d.get("package_eligibility") or 0) < 0.99 if pid else False,
            "strength": d.get("package_strength") if pid else None,
            "situations": ", ".join(_label(x) for x in d.get("situations") or []),
            "play": _label(p.get("kick_pass_subfamily") or p.get("play_family") or p.get("play_type")),
            "yards": p.get("yards"),
            "rush": ({"sent": ev.get("rusher_count"), "outcome": ev.get("outcome"),
                      "lead": (ev.get("rusher") or "").partition(" ")[2]} if "outcome" in ev else None),
            "result": p.get("result") or "",
        })
    return rows


def _fmt_pts(v):
    if v is None:
        return ""
    return str(int(v)) if float(v).is_integer() else f"{v:g}"


@router.get("/college/{session_id}/game/{week}/{game_idx}/calls", response_class=HTMLResponse)
def college_game_calls(request: Request, session_id: str, week: int, game_idx: int, side: str = "away"):
    """Separate log of every defensive call in a game and the situation behind it."""
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)
    week_games = [g for g in season.schedule if g.week == week]
    if not week_games:
        week_games = ([g for g in (season.playoff_bracket or []) if g.week == week]
                      or [bg.game for bg in (season.bowl_games or []) if bg.game.week == week])
    if game_idx < 0 or game_idx >= len(week_games):
        raise HTTPException(404, "Game not found")
    game = week_games[game_idx]
    fr = getattr(game, "full_result", None)
    if not fr and game.completed:
        try:
            from engine.db import load_box_score
            fr = load_box_score(session_id, week, game.home_team, game.away_team)
        except Exception:
            fr = None
    side = side if side in ("home", "away") else "away"
    team = game.home_team if side == "home" else game.away_team
    opp = game.away_team if side == "home" else game.home_team
    rows = _defensive_call_log(fr, side)
    has_context = any(r["off_energy"] is not None or r["recent"] for r in rows)
    return templates.TemplateResponse("college/game_calls.html", _ctx(
        request, section="college", session_id=session_id, week=week, game_idx=game_idx,
        game=game, side=side, team=team, opp=opp, rows=rows, has_context=has_context,
    ))


def _drive_plan_report(result):
    labels = {
        "probe": "Tested the defensive front",
        "counter": "Countered the earlier front",
        "held_width": "Kept the usual calls against a front that held its width",
        "package_ineligible": "Paired package did not fit this situation",
        "ordinary_call": "Caller stayed with the base book",
        "action_unavailable": "Paired action was unavailable",
        "clock_priority": "Clock management took priority",
        "down_and_distance": "Down and distance took priority",
        "kick_mode": "Kick mode took priority",
        "game_action": "Game situation took priority",
        "penalty": "Penalty paused the plan",
    }
    report = {}
    for index, play in enumerate((result or {}).get("play_by_play", []), 1):
        call = play.get("offensive_call") or {}
        sequence = call.get("sequence")
        if not sequence:
            continue
        report[index] = {
            "reason": labels.get(sequence["status"], _label(sequence["status"])),
            "formation": _label(sequence["formation"]),
            "target": _package_name(sequence["target"]),
            "front": _label(sequence.get("front")),
            "available": [_package_name(pid) for pid in sequence["eligible"]],
            "pace": sequence.get("pace"),
        }
    return report


def _custom_book_report(result):
    if not result or not result.get("custom_playbooks"):
        return []
    from engine.playbook_catalog import get_package

    report = []
    for side, books in result["custom_playbooks"].items():
        team = result.get("final_score", {}).get(side, {}).get("team", side)
        for unit, book in books.items():
            offense = unit == "offense"
            if offense:
                counts = result.get("coach_tactics", {}).get(side, {}).get("selected", {})
                eligible = counts.get("packages_eligible", {})
                selected = counts.get("packages", {})
            else:
                counts = result.get("defensive_coach_tactics", {}).get(side, {}).get("packages", {})
                eligible = counts.get("eligible", {})
                selected = counts.get("selected", {})
            packages = {}
            for pid in book["packages"]:
                try:
                    name = get_package(pid)["name"]
                except KeyError:
                    name = pid
                packages[pid] = {
                    "name": name, "eligible": eligible.get(pid, 0),
                    "selected": selected.get(pid, 0), "ready": pid in book["ready"],
                    "snaps": [],
                }
            for index, play in enumerate(result.get("play_by_play", []), 1):
                call = play.get("offensive_call" if offense else "defensive_call") or {}
                pid = call.get("package_id")
                if call.get("offense_side" if offense else "defending_side") != side or pid not in packages:
                    continue
                nullified = (play.get("penalty") or {}).get("nullified")
                packages[pid]["snaps"].append({
                    "index": index, "description": play.get("description"),
                    "ran": not nullified and (not offense or (
                        call.get("family_matched") and all(call.get("matches", {}).values()))),
                })
            report.append({"team": team, "unit": unit, "name": book["name"],
                           "packages": list(packages.values())})
    return report


@router.get("/college/{session_id}/game/{week}/{game_idx}", response_class=HTMLResponse)
def college_game(request: Request, session_id: str, week: int, game_idx: int):
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)

    week_games = [g for g in season.schedule if g.week == week]

    # Also search playoff bracket and bowl games for postseason weeks
    bowl_name = None
    is_playoff = False
    if not week_games:
        playoff_games = [g for g in (season.playoff_bracket or []) if g.week == week]
        bowl_game_list = [(bg.game, bg.name) for bg in (season.bowl_games or []) if bg.game.week == week]
        if playoff_games:
            week_games = playoff_games
            is_playoff = True
        elif bowl_game_list:
            week_games = [bg[0] for bg in bowl_game_list]
            if game_idx < len(bowl_game_list):
                bowl_name = bowl_game_list[game_idx][1]

    if game_idx < 0 or game_idx >= len(week_games):
        raise HTTPException(404, "Game not found")

    game = week_games[game_idx]
    game_data = api["serialize_game"](game, include_full_result=True)

    # If the in-memory full_result is gone (e.g. server restart), try the DB.
    if not game_data.get("full_result") and game_data.get("completed"):
        try:
            from engine.db import load_box_score
            db_fr = load_box_score(session_id, week, game.home_team, game.away_team)
            if db_fr:
                game_data["full_result"] = db_fr
                game_data["has_full_result"] = True
        except Exception:
            pass

    fr = game_data.get("full_result")

    # Normalize nested stat dicts so templates can compare them as scalars.
    # The game engine stores EPA as a dict with sub-keys; the template
    # expects a single number.
    if fr:
        _normalize_box_score_stats(fr)
        fm = _face_map(season)
        for side, tname in (("home", game.home_team), ("away", game.away_team)):
            for p in (fr.get("player_stats") or {}).get(side, []) or []:
                if isinstance(p, dict) and "name" in p:
                    p["face_src"] = fm.get((tname, p["name"]))

    # Generate game analysis text if full result is available
    analysis_text = None
    if fr:
        try:
            from analyze_game import analyze_game_data
            analysis_text = analyze_game_data(fr)
        except Exception:
            pass

    benchmarks = _game_benchmarks_from_season(season)
    tactics = _game_tactics(season, fr, game_data.get("home_team"), game_data.get("away_team")) if isinstance(game_data, dict) else None

    return templates.TemplateResponse("college/game.html", _ctx(
        request, section="college", session_id=session_id,
        records=_records_through(season, game, week),
        game=game_data, week=week, game_idx=game_idx,
        bowl_name=bowl_name, is_playoff=is_playoff, when=_calendar(sess, season, week),
        analysis_text=analysis_text, tactics=tactics,
        stadium_url=_stadium_url_for(game_data.get("home_team", "") if isinstance(game_data, dict) else getattr(game_data, "home_team", "")),
        benchmarks=benchmarks, custom_book_report=_custom_book_report(fr),
        drive_plan_report=_drive_plan_report(fr), fw=width_report.game_report(fr),
        tape=_game_tape_parts(season, fr, game_data),
        week_strip=_week_strip(season, week, game_idx),
        team_colors={s_: (_team_colors(game_data.get(s_ + "_team", "")) or [])
                     for s_ in ("home", "away")} if isinstance(game_data, dict) else {},
        ladders=_game_ladders(season, game_data) if isinstance(game_data, dict) else [],
        biscuit_odds=_game_odds_ad(session_id, sess, season, game, week),
    ))


# ── Game day: the preview before the human coach's next game and the live
# replay of a finished one (stats_site/game_day.py builds the parts) ──

def _next_human_game(season):
    """The human coach's next unplayed game, or None.

    Returns {"week", "game_idx", "home", "away", "team"}. The season page
    links it as /stats/college/{session_id}/preview/{week}/{game_idx}."""
    from stats_site import game_day
    return game_day.next_human_game(season)


_GAME_DAY_JOBS = {"regular": "week", "bowls_pending": "bowls", "playoffs_pending": "playoffs"}


def _game_day_target(session_id, week, game_idx, then):
    base = f"/stats/college/{session_id}"
    if then == "live":
        return f"{base}/live/{week}/{game_idx}"
    if then == "half":
        return f"{base}/live/{week}/{game_idx}?start=half"
    return f"{base}/game/{week}/{game_idx}"


def _game_day_result(session_id, week, game):
    """The finished result with its play log, from memory or the box score store."""
    fr = getattr(game, "full_result", None)
    if not fr and game.completed:
        try:
            from engine.db import load_box_score
            fr = load_box_score(session_id, week, game.home_team, game.away_team)
        except Exception:
            fr = None
    return fr


@router.get("/college/{session_id}/preview/{week}/{game_idx}", response_class=HTMLResponse)
def college_game_preview(request: Request, session_id: str, week: int, game_idx: int, then: str = ""):
    from stats_site import game_day
    from engine.weather import venue_for
    api = _get_api()
    try:
        sess = api["get_session"](session_id)
    except HTTPException:
        raise HTTPException(404, "Session not found")
    season = api["require_season"](sess)
    game = game_day.find_game(season, week, game_idx)
    if game is None:
        raise HTTPException(404, "Game not found")
    then = then if then in ("live", "half", "final") else ""
    job = _job_for_page(session_id)
    if then and game.completed and not (job and job.running):
        target = _game_day_target(session_id, week, game_idx, then)
        if then != "final" and not game_day.has_play_by_play(_game_day_result(session_id, week, game)):
            target = _game_day_target(session_id, week, game_idx, "final")
        return RedirectResponse(target, status_code=303)

    home_t, away_t = season.teams.get(game.home_team), season.teams.get(game.away_team)
    tape, standfirst = ([], "")
    if home_t is not None and away_t is not None:
        tape, standfirst = game_day.tale_of_the_tape(home_t, away_t)

    def record(name):
        rec = season.standings.get(name)
        if rec is None or not getattr(rec, "games_played", 0):
            return ""
        w, l, t = rec.wins, rec.losses, getattr(rec, "ties", 0)
        return f"{w}-{l}" + (f"-{t}" if t else "")

    coaches = []
    for side, name in (("home", game.home_team), ("away", game.away_team)):
        card = (season.coaching_staffs.get(name) or {}).get("head_coach")
        if card is None:
            continue
        years = getattr(card, "seasons_coached", 0) or 0
        coaches.append({
            "side": side, "team": name,
            "name": f"{card.first_name} {card.last_name}".strip(),
            "face": _coach_face_url_for(card.coach_id, getattr(card, "gender", ""), name, getattr(card, "age", 0)),
            "philosophy": game_day.plain(getattr(card, "philosophy", "")),
            "background": game_day.plain(getattr(card, "background", "")),
            "years": years,
            "record": f"{getattr(card, 'career_wins', 0)}-{getattr(card, 'career_losses', 0)}",
        })

    fm = _face_map(season)
    watch = []
    for side, name, team in (("home", game.home_team, home_t), ("away", game.away_team, away_t)):
        if team is None:
            continue
        watch.append({"side": side, "team": name, "players": [
            {"name": p.name, "tag": game_day.player_tag(p), "line": game_day.player_line(p),
             "face": fm.get((name, p.name))}
            for p in game_day.players_to_watch(team)]})

    field = None
    if home_t is not None and not (game.neutral_site_location or week >= 900):
        v = venue_for(home_t.name, season.team_states.get(game.home_team) or getattr(home_t, "state", ""),
                      getattr(home_t, "city", ""), "college")
        roof = {"open": "open air", "dome": "under a dome", "retractable": "retractable roof"}.get(v.roof, v.roof)
        field = f"{v.surface.capitalize()}, {roof}"
        if v.altitude_ft and v.altitude_ft >= 3000:
            field += f", {v.altitude_ft:,} feet up"
    phase = sess.get("phase")
    can_sim = (not game.completed) and (
        (phase == "regular" and week < 900)
        or (phase == "bowls_pending" and week >= BOWL_WEEK)
        or (phase == "playoffs_pending" and 900 <= week < BOWL_WEEK)
    )
    next_week = season.get_last_completed_week() + 1 if phase == "regular" else None
    fr = _game_day_result(session_id, week, game) if game.completed else None
    return templates.TemplateResponse("college/preview.html", _ctx(
        request, section="college", session_id=session_id, season=season, game=game,
        week=week, game_idx=game_idx, tape=tape, standfirst=standfirst,
        home_record=record(game.home_team), away_record=record(game.away_team),
        coaches=coaches, watch=watch, field=field, phase=phase, can_sim=can_sim,
        weeks_first=(next_week is not None and next_week < week), next_week=next_week,
        job=job, then=then, has_pbp=game_day.has_play_by_play(fr),
        human=set(getattr(season, "human_teams", None) or ()),
    ))


@router.post("/college/{session_id}/preview/{week}/{game_idx}")
async def college_game_preview_go(request: Request, session_id: str, week: int, game_idx: int):
    """A game day choice: simulate the week through the same sim job the
    season page starts, then land on the live replay or the final."""
    from urllib.parse import quote
    import api.main as A
    from api import sim_jobs
    from stats_site import game_day
    form = await request.form()
    then = form.get("then") if form.get("then") in ("live", "half", "final") else "final"
    back = f"/stats/college/{session_id}/preview/{week}/{game_idx}"
    sess = await run_in_threadpool(A._get_session, session_id)
    season = A._require_season(sess)
    game = game_day.find_game(season, week, game_idx)
    if game is None:
        raise HTTPException(404, "Game not found")
    if game.completed:
        return RedirectResponse(f"{back}?then={then}", status_code=303)
    what = _GAME_DAY_JOBS.get(sess.get("phase"))
    if (what == "week" and week >= 900
            or what == "bowls" and week < BOWL_WEEK
            or what == "playoffs" and not 900 <= week < BOWL_WEEK):
        what = None
    if what is None:
        return RedirectResponse(f"{back}?err={quote('This game cannot be played from here yet. Go back to the season page.')}", status_code=303)
    if not sim_jobs.running(session_id):
        sim_jobs.clear(session_id)
        sim_jobs.start(session_id, what)
    return RedirectResponse(f"{back}?then={then}", status_code=303)


@router.get("/college/{session_id}/live/{week}/{game_idx}", response_class=HTMLResponse)
def college_game_live(request: Request, session_id: str, week: int, game_idx: int, start: str = ""):
    from stats_site import game_day
    api = _get_api()
    try:
        sess = api["get_session"](session_id)
    except HTTPException:
        raise HTTPException(404, "Session not found")
    season = api["require_season"](sess)
    game = game_day.find_game(season, week, game_idx)
    if game is None:
        raise HTTPException(404, "Game not found")
    if not game.completed:
        return RedirectResponse(f"/stats/college/{session_id}/preview/{week}/{game_idx}", status_code=303)
    fr = _game_day_result(session_id, week, game)
    if not game_day.has_play_by_play(fr):
        return RedirectResponse(f"/stats/college/{session_id}/game/{week}/{game_idx}", status_code=303)
    ht, at = season.teams.get(game.home_team), season.teams.get(game.away_team)
    payload = game_day.live_payload(fr, game.home_team, game.away_team,
                                    getattr(ht, "abbreviation", ""), getattr(at, "abbreviation", ""))
    payload["start"] = "half" if start == "half" else ""
    payload["game_url"] = f"/stats/college/{session_id}/game/{week}/{game_idx}"
    return templates.TemplateResponse("college/live.html", _ctx(
        request, section="college", session_id=session_id, season=season, game=game,
        week=week, game_idx=game_idx, payload=payload,
        halftime=game_day.halftime_report(payload),
        final_home=game_day.fmt_score(game.home_score), final_away=game_day.fmt_score(game.away_score),
    ))


_PACKAGE_NAMES = None


def _package_name(pid):
    global _PACKAGE_NAMES
    if _PACKAGE_NAMES is None:
        try:
            with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                   "data", "playbooks", "packages.json")) as f:
                _PACKAGE_NAMES = {p["package_id"]: p.get("name", p["package_id"])
                                  for p in json.load(f).get("packages", [])}
        except Exception:
            _PACKAGE_NAMES = {}
    return _PACKAGE_NAMES.get(pid) or pid.replace("_", " ").title()


def _label(v):
    return (v or "").replace("_", " ").title()


def _mix(counts, top=None):
    """{key: count} -> [(label, count, share)] sorted by count."""
    counts = counts or {}
    total = sum(counts.values()) or 1
    rows = sorted(((_label(k), n, n / total) for k, n in counts.items() if n), key=lambda r: -r[1])
    return rows[:top] if top else rows


def _side_calls(fr, side):
    """(defensive_call, rush_event, yards) for every snap the given side defended."""
    out = []
    for p in (fr or {}).get("play_by_play") or []:
        d = p.get("defensive_call")
        if isinstance(d, dict) and d.get("defending_side") == side:
            out.append((d, p.get("rush_event") or None, p.get("yards") or 0))
    return out


def _call_details(calls):
    """Intended against actual rushers and how each package call went, from per-snap calls."""
    if not calls:
        return None
    intents, rush_rows, pk = {}, {}, {}
    ypp_all = sum(y for _, _, y in calls) / len(calls)
    for d, ev, y in calls:
        n = d.get("intended_rushers")
        if n is not None:
            intents[n] = intents.get(n, 0) + 1
        if ev and "outcome" in ev:
            k = ev.get("intended_rusher_count", n)
            row = rush_rows.setdefault(k, {"attempts": 0, "actual": 0, "short": 0, "pressures": 0, "sacks": 0, "completions": 0})
            row["attempts"] += 1
            row["actual"] += ev.get("rusher_count") or 0
            row["short"] += int((ev.get("rusher_count") or 0) < (k or 0))
            row["pressures"] += int(bool(ev.get("pressure")))
            row["sacks"] += int(ev.get("outcome") == "sack")
            row["completions"] += int(bool(ev.get("completed")))
        pid = d.get("package_id")
        if pid:
            r = pk.setdefault(pid, {"calls": 0, "primary": 0, "strength": 0.0, "familiarity": 0.0,
                                    "yards": 0, "focus": d.get("package_focus") or [], "situations": {}})
            r["calls"] += 1
            r["primary"] += int((d.get("package_eligibility") or 0) >= 0.99)
            r["strength"] += d.get("package_strength") or 0
            r["familiarity"] += d.get("package_familiarity") or 0
            r["yards"] += y
            for sit in d.get("situations") or []:
                r["situations"][sit] = r["situations"].get(sit, 0) + 1
    total = sum(intents.values()) or 1
    packages = []
    for pid, r in sorted(pk.items(), key=lambda x: -x[1]["calls"]):
        c = r["calls"]
        packages.append({
            "name": _package_name(pid), "calls": c, "primary": r["primary"], "secondary": c - r["primary"],
            "strength": r["strength"] / c, "familiarity": r["familiarity"] / c, "ypp": r["yards"] / c,
            "focus": ", ".join(_label(f) for f in r["focus"]),
            "situations": ", ".join(_label(k) for k, _ in sorted(r["situations"].items(), key=lambda x: -x[1])[:3]),
        })
    return {
        "snaps": len(calls), "ypp_all": ypp_all,
        "intent_mix": [(k, v, v / total) for k, v in sorted(intents.items())],
        "intent_rows": [{"intended": k, **v, "avg_actual": v["actual"] / v["attempts"]}
                        for k, v in sorted(rush_rows.items(), key=lambda x: (x[0] is None, x[0] or 0))],
        "packages": packages,
    }


def _game_tactics(season, fr, home, away):
    """Per-team view of the game plans each staff called and how the rush went."""
    if not fr:
        return None
    ot, dt = fr.get("coach_tactics") or {}, fr.get("defensive_coach_tactics") or {}
    reads, rush = fr.get("defensive_reads") or {}, fr.get("defensive_rush") or {}
    if not any((ot.get(s) or dt.get(s) or rush.get(s)) for s in ("home", "away")):
        return None
    staffs = getattr(season, "coaching_staffs", None) or {} if season else {}

    def coach_name(team, cid):
        for card in (staffs.get(team) or {}).values():
            c = card if isinstance(card, dict) else getattr(card, "__dict__", {})
            if c.get("coach_id") == cid:
                return f"{c.get('first_name', '')} {c.get('last_name', '')}".strip() or None
        return None

    out = []
    for side, team in (("away", away), ("home", home)):
        o, d, r = ot.get(side) or {}, dt.get(side) or {}, rush.get(side) or {}
        sel = o.get("selected") or {}
        rushers = []
        for label, st in (r.get("by_player") or {}).items():
            tag, _, name = label.partition(" ")
            rushers.append({"name": name or label, "tag": tag, **st})
        rushers.sort(key=lambda x: (-x["sacks"], -x["lead_hurries"], -x["rush_snaps"]))
        attempts = r.get("attempts") or 0
        out.append({
            "side": side, "team": team, "calls_detail": _call_details(_side_calls(fr, side)),
            "oc": {"name": coach_name(team, o.get("oc_id")), "signature": _label(o.get("signature")),
                   "featured": o.get("featured_position")} if o else None,
            "formations": _mix(sel.get("formation")),
            "families": _mix(sel.get("family"), 6),
            "off_packages": [(_package_name(k), n) for k, n in sorted((sel.get("packages") or {}).items(), key=lambda x: -x[1])],
            "dc": {"name": coach_name(team, d.get("dc_id")), "signature": _label(d.get("signature")),
                   "coverage": _label(d.get("coverage_focus")),
                   "read_focus": ", ".join(_label(x) for x in d.get("read_focus") or [])} if d else None,
            "calls": d.get("calls") or 0, "blitz_calls": d.get("blitz_calls") or 0,
            "alignments": _mix(d.get("alignments")),
            "def_packages": [(_package_name(k), n, (d.get("packages") or {}).get("eligible", {}).get(k, 0))
                             for k, n in sorted(((d.get("packages") or {}).get("selected") or {}).items(), key=lambda x: -x[1])],
            "def_eligible": sum(((d.get("packages") or {}).get("eligible") or {}).values()),
            "reads": [(_label(k), (d.get("read_successes") or {}).get(k, 0), n)
                      for k, n in sorted((d.get("read_attempts") or {}).items(), key=lambda x: -x[1])],
            "read_total": reads.get(side) or {},
            "rush": {"attempts": attempts, "pressures": r.get("pressures", 0), "hurries": r.get("hurries", 0),
                     "sacks": r.get("sacks", 0),
                     "avg_rushers": (r.get("rushers_committed", 0) / attempts) if attempts else 0,
                     "by_count": sorted(((int(k), v) for k, v in (r.get("by_count") or {}).items())),
                     "players": rushers[:8]},
        })
    return out


def _punt_label(card):
    from engine.punting import philosophy_for_coach, philosophy_label
    return philosophy_label(philosophy_for_coach(card))


def _team_field_width(season, team_name):
    """Season field width splits for one team, offense and defense."""
    key = f"team_field_width:{team_name}"
    cached = _cache_get(season, key)
    if cached is not None:
        return cached or None
    games = list(season.schedule) + list(season.playoff_bracket or []) + [
        bg.game for bg in (season.bowl_games or [])]
    report = width_report.team_report(
        ((g.home_team, g.away_team, getattr(g, "full_result", None))
         for g in games if g.completed), team_name)
    _cache_set(season, key, report or {})
    return report


def _team_season_tactics(season, team_name):
    """Season totals of the game plans a team called and its pass rush, from every played game."""
    key = f"team_tactics:{team_name}"
    cached = _cache_get(season, key)
    if cached is not None:
        return cached

    def add(dst, src):
        for k, v in (src or {}).items():
            if isinstance(v, dict):
                add(dst.setdefault(k, {}), v)
            elif isinstance(v, (int, float)) and not isinstance(v, bool):
                dst[k] = dst.get(k, 0) + v

    games, off, dfn, reads, rush = 0, {}, {}, {}, {}
    all_calls = []
    sigs = {"oc": {}, "dc": {}}
    for g in season.schedule:
        fr = getattr(g, "full_result", None)
        if not g.completed or not fr or team_name not in (g.home_team, g.away_team):
            continue
        side = "home" if g.home_team == team_name else "away"
        o = (fr.get("coach_tactics") or {}).get(side) or {}
        d = (fr.get("defensive_coach_tactics") or {}).get(side) or {}
        if not (o or d or (fr.get("defensive_rush") or {}).get(side)):
            continue
        games += 1
        all_calls.extend(_side_calls(fr, side))
        add(off, o.get("selected"))
        add(dfn, {k: d.get(k) for k in ("alignments", "packages", "read_attempts", "read_successes")})
        dfn["calls"] = dfn.get("calls", 0) + (d.get("calls") or 0)
        dfn["blitz_calls"] = dfn.get("blitz_calls", 0) + (d.get("blitz_calls") or 0)
        add(reads, (fr.get("defensive_reads") or {}).get(side))
        add(rush, (fr.get("defensive_rush") or {}).get(side))
        for role, src in (("oc", o), ("dc", d)):
            if src.get("signature"):
                sigs[role][src["signature"]] = sigs[role].get(src["signature"], 0) + 1
    if not games:
        _cache_set(season, key, {})
        return {}
    fake = {"coach_tactics": {"home": {"selected": off,
                                       "signature": max(sigs["oc"], key=sigs["oc"].get) if sigs["oc"] else ""}},
            "defensive_coach_tactics": {"home": {**dfn,
                                                 "signature": max(sigs["dc"], key=sigs["dc"].get) if sigs["dc"] else ""}},
            "defensive_reads": {"home": reads}, "defensive_rush": {"home": rush}}
    view = _game_tactics(None, fake, team_name, "")[1]
    view["games"] = games
    view["calls_detail"] = _call_details(all_calls)
    _cache_set(season, key, view)
    return view


def _aggregate_player_season_totals(season, team_name, player_name):
    """Aggregate season totals for a player from game logs (same logic as college_player)."""
    season_totals = dict(player_totals.new_totals(), games=0)
    for game in _all_college_games(season):
        if not game.completed or not getattr(game, "full_result", None):
            continue
        if game.home_team != team_name and game.away_team != team_name:
            continue
        side = "home" if game.home_team == team_name else "away"
        fr = game.full_result
        ps = fr.get("player_stats", {}).get(side, [])
        for pg in ps:
            if pg.get("name") == player_name:
                pg = player_totals.player_box(pg)
                season_totals["games"] += 1
                player_totals.add_box(season_totals, pg)
                break
    player_totals.finish_totals(season_totals, season_totals["games"])
    return season_totals


@router.get("/college/{session_id}/compare", response_class=HTMLResponse)
def college_compare(request: Request, session_id: str, type: str = "player", a: str = "", b: str = ""):
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)

    all_teams = sorted(season.teams.keys())
    all_players = []
    for tname, team in season.teams.items():
        for p in team.players:
            all_players.append({"name": p.name, "team": tname, "position": getattr(p, "position", ""), "overall": getattr(p, "overall", 0)})

    comparison = None
    if type == "player" and a and b:
        # Find both players across all teams
        def _find_player(name):
            for tname, team in season.teams.items():
                for p in team.players:
                    if p.name == name:
                        return p, tname
            return None, None

        player_a, team_a = _find_player(a)
        player_b, team_b = _find_player(b)
        if player_a and player_b:
            stats_a = _aggregate_player_season_totals(season, team_a, a)
            stats_b = _aggregate_player_season_totals(season, team_b, b)
            comparison = {
                "type": "player",
                "a": {"name": a, "team": team_a, "player": api["serialize_player"](player_a), "stats": stats_a},
                "b": {"name": b, "team": team_b, "player": api["serialize_player"](player_b), "stats": stats_b},
            }

    elif type == "team" and a and b:
        if a in season.teams and b in season.teams:
            rec_a = season.standings.get(a)
            rec_b = season.standings.get(b)
            comparison = {
                "type": "team",
                "a": {"name": a, "record": api["serialize_team_record"](rec_a) if rec_a else None},
                "b": {"name": b, "record": api["serialize_team_record"](rec_b) if rec_b else None},
            }

    season_name = getattr(season, "name", "Season")
    return templates.TemplateResponse("college/compare.html", _ctx(
        request, section="college", session_id=session_id,
        compare_type=type, a=a, b=b,
        all_teams=all_teams, all_players=all_players,
        comparison=comparison,
        season_name=season_name,
    ))


@router.get("/college/{session_id}/head-to-head", response_class=HTMLResponse)
def college_head_to_head(request: Request, session_id: str, team1: str = "", team2: str = ""):
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)

    all_teams = sorted(season.teams.keys())

    games = []
    team1_wins = 0
    team2_wins = 0
    ties = 0

    if team1 and team2 and team1 != team2:
        # Gather all games (regular + playoff + bowl)
        reg_games = list(season.schedule)
        playoff_games = list(season.playoff_bracket or [])
        bowl_game_list = list(season.bowl_games or [])

        bowl_game_map = {}
        for bg in bowl_game_list:
            bowl_game_map[id(bg.game)] = bg.name

        all_games = reg_games + playoff_games + [bg.game for bg in bowl_game_list]

        # Build per-week game index for box score links (over ALL games, not just matched)
        week_counters = {}
        game_idx_map = {}  # id(game) -> week_game_idx
        for g in all_games:
            w = g.week
            idx = week_counters.get(w, 0)
            game_idx_map[id(g)] = idx
            week_counters[w] = idx + 1

        round_labels = {
            995: "Play-In Round", 996: "First Round", 997: "Octofinals",
            998: "Quarterfinals", 999: "National Semifinals", 1000: "National Championship",
        }

        # Filter to matchups between team1 and team2
        pair = {team1, team2}
        for g in all_games:
            if {g.home_team, g.away_team} == pair and g.completed:
                sg = api["serialize_game"](g)
                sg["week_game_idx"] = game_idx_map[id(g)]
                # Postseason metadata
                bowl_name = bowl_game_map.get(id(g))
                if bowl_name:
                    sg["bowl_name"] = bowl_name
                    sg["game_type"] = "bowl"
                elif g.week >= 995:
                    sg["game_type"] = "playoff"
                    sg["round_label"] = round_labels.get(g.week, f"Playoff Wk {g.week}")
                else:
                    sg["game_type"] = "regular"
                games.append(sg)

                # Tally record from team1's perspective
                home = sg.get("home_team", "")
                away = sg.get("away_team", "")
                hs = sg.get("home_score", 0) or 0
                aws = sg.get("away_score", 0) or 0
                if home == team1:
                    if hs > aws:
                        team1_wins += 1
                    elif aws > hs:
                        team2_wins += 1
                    else:
                        ties += 1
                else:
                    if aws > hs:
                        team1_wins += 1
                    elif hs > aws:
                        team2_wins += 1
                    else:
                        ties += 1

    return templates.TemplateResponse("college/head_to_head.html", _ctx(
        request, section="college", session_id=session_id,
        all_teams=all_teams, team1=team1, team2=team2,
        games=games, team1_wins=team1_wins, team2_wins=team2_wins, ties=ties,
        season_name=getattr(season, "name", "Season"),
    ))


@router.get("/college/{session_id}/player/{team_name}/{player_name}", response_class=HTMLResponse)
def college_player(request: Request, session_id: str, team_name: str, player_name: str):
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)

    if team_name not in season.teams:
        raise HTTPException(404, f"Team '{team_name}' not found")

    team = season.teams[team_name]
    player = None
    for p in team.players:
        if p.name == player_name:
            player = p
            break
    if not player:
        raise HTTPException(404, f"Player '{player_name}' not found on {team_name}")

    # Basic serialized info
    player_data = api["serialize_player"](player)

    # Build player card if available
    card = None
    try:
        from engine.player_card import player_to_card
        pc = player_to_card(player, team_name)
        card = pc.to_dict()
    except Exception:
        pass

    # Build game log from completed games this season
    game_log = []
    season_totals = dict(player_totals.new_totals(), games=0)
    for game in _all_college_games(season):
        if not game.completed or not getattr(game, "full_result", None):
            continue
        if game.home_team != team_name and game.away_team != team_name:
            continue
        side = "home" if game.home_team == team_name else "away"
        opponent = game.away_team if side == "home" else game.home_team
        is_home = side == "home"
        fr = game.full_result
        ps = fr.get("player_stats", {}).get(side, [])
        for pg in ps:
            if pg.get("name") == player_name:
                pg = player_totals.player_box(pg)
                entry = {
                    "week": game.week,
                    "opponent": opponent,
                    "is_home": is_home,
                    "won": (game.home_score > game.away_score) == is_home,
                    "team_score": game.home_score if is_home else game.away_score,
                    "opp_score": game.away_score if is_home else game.home_score,
                }
                entry.update(pg)
                game_log.append(entry)
                season_totals["games"] += 1
                player_totals.add_box(season_totals, pg)
                break
    player_totals.finish_totals(season_totals, season_totals["games"])
    # Keeper analytics — KPR (higher=better) and PAC (lower=better)
    if season_totals["coverage_snaps"] >= 10:
        from engine.awards import _compute_kpr, _compute_keeper_pac
        season_totals["kpr"] = _compute_kpr(season_totals)
        season_totals["keeper_pac"] = _compute_keeper_pac(season_totals)
    else:
        season_totals["kpr"] = 0.0
        season_totals["keeper_pac"] = 0.0

    # Team record for context
    record = season.standings.get(team_name)
    team_record = api["serialize_team_record"](record) if record else None

    dynasty = sess.get("dynasty")
    prestige = None
    if dynasty and hasattr(dynasty, "team_prestige"):
        prestige = dynasty.team_prestige.get(team_name)

    # Real ratings by default; `?ratings=scout` shows your staff's estimates
    # for players you do not coach (engine/scouting.py).
    from engine.scouting import site_view
    scout = site_view(player, dynasty=dynasty, season=season, owner_team=team_name)

    cross_links = _find_cross_league_links(player_name, exclude_college_session=session_id)

    # ── Collect awards for this player ──
    player_awards = []

    # Weekly awards
    for wa in getattr(season, 'weekly_awards', []):
        if wa.get("player_name") == player_name and wa.get("team_name") == team_name:
            player_awards.append({
                "award": wa["award"],
                "detail": f"Week {wa['week']}",
                "stat_line": wa.get("stat_line", ""),
                "level": "weekly",
            })

    # Final honors are not available until the postseason is complete.
    if sess.get("phase") == "complete":
        try:
            honors = _cached_season_awards(sess)
            for a in honors.individual_awards:
                if a.player_name == player_name and a.team_name == team_name:
                    player_awards.append({"award": a.award_name, "detail": "Season", "stat_line": "", "level": "national"})
            for tier_label, tier_obj in [
                ("All-CVL First Team", honors.all_american_first),
                ("All-CVL Second Team", honors.all_american_second),
                ("All-CVL Third Team", honors.all_american_third),
                ("All-CVL Honorable Mention", honors.honorable_mention),
                ("All-Freshman Team", honors.all_freshman),
            ]:
                if tier_obj:
                    for slot in tier_obj.slots:
                        if slot.player_name == player_name and slot.team_name == team_name:
                            player_awards.append({"award": tier_label, "detail": "Season", "stat_line": "", "level": "national"})
            for conf_name, conf_awards_list in honors.conference_awards.items():
                for a in conf_awards_list:
                    if a.player_name == player_name and a.team_name == team_name:
                        player_awards.append({"award": a.award_name, "detail": "Season", "stat_line": "", "level": "conference"})
            for conf_name, conf_teams_dict in honors.all_conference_teams.items():
                for tier_key, tier_obj in conf_teams_dict.items():
                    tier_label = f"All-{conf_name} {tier_obj.team_level.replace('_', ' ').title()}"
                    for slot in tier_obj.slots:
                        if slot.player_name == player_name and slot.team_name == team_name:
                            player_awards.append({"award": tier_label, "detail": "Season", "stat_line": "", "level": "conference"})
        except Exception:
            pass

    # Pool-based pixel-art face
    _pid = getattr(player, "player_id", "")
    _face_src = _face_url_for(_pid, team_name, team.players) if _pid else None

    # International career data from career tracker (if available)
    intl_data = None
    if dynasty:
        tracker = getattr(dynasty, "career_tracker", None)
        if tracker:
            key = player_name.strip().lower()
            record = tracker.careers.get(key)
            if record and (record.international_seasons or record.national_team):
                intl_data = {
                    "national_team": record.national_team,
                    "caps": record.international_caps,
                    "seasons": record.international_seasons,
                    "yards": sum(s.get("yards", 0) for s in record.international_seasons),
                    "tds": sum(s.get("tds", 0) for s in record.international_seasons),
                    "world_cup_appearances": record.world_cup_appearances,
                }

    return templates.TemplateResponse("college/player.html", _ctx(
        request, section="college", session_id=session_id,
        player=player_data, card=card, team_name=team_name, scout=scout, scout_on=_scout_on(request),
        cares=_cares_ctx(player, team_name, dynasty, season),
        moves=list(getattr(player, "moves", None) or []),
        nil=_player_nil(player, team_name, dynasty),
        team=team, game_log=game_log, season_totals=season_totals,
        record=team_record, prestige=prestige, cross_links=cross_links,
        player_awards=player_awards, face_src=_face_src,
        stadium_url=_stadium_url_for(team_name),
        intl_data=intl_data,
        player_obj=player, all_teams=sorted(season.teams.keys()),
        game_index=_college_game_index(season),
        tape=_player_tape(season, team_name, player_name, session_id),
    ))


def _college_game_index(season):
    """{(week, home, away): index within its week}, the numbering game page links use."""
    idx, counters = {}, {}
    games = list(season.schedule) + list(season.playoff_bracket or []) + [bg.game for bg in (season.bowl_games or [])]
    for g in games:
        n = counters.get(g.week, 0)
        idx[(g.week, g.home_team, g.away_team)] = n
        counters[g.week] = n + 1
    return idx


_TAPE_SCORES = ("touchdown", "successful_kick", "punt_return_td", "int_return_td", "missed_dk_return_td")


def _watchable(fr):
    """True when a finished game has plays to show on the field: its full
    play by play or the compact tape (engine/play_log.py). Cheap: no decode."""
    from stats_site.play_text import full_log
    return bool(fr and (fr.get("tape") or full_log(fr)))


def _player_tape(season, team_name, player_name, session_id=None, limit=40):
    """Plays that name this player, from every game's play by play or compact
    tape. The words come from stats_site/play_text.py, the same builder the
    game page and the live replay use. Games from older saves that kept
    neither are skipped."""
    from stats_site import play_text
    idx = _college_game_index(season)
    plays = []
    for game in _all_college_games(season):
        if not game.completed or team_name not in (game.home_team, game.away_team):
            continue
        fr = _game_day_result(session_id, game.week, game) if session_id else getattr(game, "full_result", None)
        game_plays = play_text.plays_of(fr)
        if not game_plays:
            continue
        side = "home" if game.home_team == team_name else "away"
        opp = game.away_team if side == "home" else game.home_team
        gi = idx.get((game.week, game.home_team, game.away_team), 0)
        names = {"home": game.home_team, "away": game.away_team}
        for n, p in enumerate(game_plays, 1):
            offense = play_text.side_of(p) == side
            pen = p.get("penalty") if isinstance(p.get("penalty"), dict) else {}
            mine = [play_text.plain(x) for x in (p.get("players") if offense else p.get("defenders")) or ()]
            # The player who marks an interception is named in the mark record.
            im = p.get("interception_mark") if isinstance(p.get("interception_mark"), dict) else {}
            if not offense and im.get("marker"):
                mine.append(play_text.plain(im["marker"]))
            if player_name not in mine and not (pen.get("on_team") == side and pen.get("player_name") == player_name):
                continue
            ptype, result = p.get("play_type") or "", p.get("result") or ""
            if result in _TAPE_SCORES and (offense or result in ("int_return_td", "punt_return_td")):
                kind = "scores"
            elif result == "interception_mark":
                kind = "scores" if im.get("made") else "kicks"
            elif not offense:
                kind = "defense"
            elif ptype in ("run", "trick_play"):
                kind = "carries"
            elif ptype == "kick_pass":
                kind = "kick_passes"
            elif ptype in ("lateral_chain", "lateral"):
                kind = "laterals"
            elif ptype in ("drop_kick", "place_kick", "punt", "fake_punt"):
                kind = "kicks"
            else:
                kind = "other"
            title, text = play_text.one(p, names)
            plays.append({
                "kind": kind, "week": game.week, "opponent": opp, "game_idx": gi, "n": n,
                "quarter": p.get("quarter"), "clock": play_text.clock(p.get("time_remaining")),
                "title": title, "yards": None,  # the headline already says it
                "description": text,
            })
    return plays[-limit:] if len(plays) > limit else plays


def _face_map(season):
    """{(team, player name): pixel face url} for every player in the season. Cached."""
    cached = _cache_get(season, "face_map")
    if cached is not None:
        return cached
    fm = {}
    for tname, team in season.teams.items():
        for pl in team.players:
            pid = getattr(pl, "player_id", "")
            if pid:
                fm[(tname, pl.name)] = _face_url_for(pid, tname, team.players)
    _cache_set(season, "face_map", fm)
    return fm


def _cached_college_player_agg(season):
    """Build position baselines across the league before applying page filters."""
    cached = _cache_get(season, "college_player_agg")
    if cached is not None:
        return cached

    player_agg = {}
    for game in _all_college_games(season):
        if not game.completed or not getattr(game, "full_result", None):
            continue
        boxes = game.full_result.get("player_stats") or {}
        for side, team in (("home", game.home_team), ("away", game.away_team)):
            for p in boxes.get(side) or []:
                key = (team, p.get("player_id") or p["name"])
                if key not in player_agg:
                    player_agg[key] = dict(player_totals.new_totals(), name=p["name"], team=team,
                                           conference=season.team_conferences.get(team, ""), games_played=0)
                agg = player_agg[key]
                agg["games_played"] += 1
                for key_name in ("position", "tag", "archetype"):
                    if not agg.get(key_name) or agg[key_name] == "—":
                        agg[key_name] = p.get(key_name, "")
                player_totals.add_box(agg, player_totals.player_box(p))

    players = list(player_agg.values())
    for r in players:
        player_totals.finish_totals(r, r["games_played"])
    apply_position_yards(players)
    fm = _face_map(season)
    for r in players:
        r["face_src"] = fm.get((r["team"], r["name"]))

    _cache_set(season, "college_player_agg", players)
    return players


# ── Referee Pages ────────────────────────────────────────────

@router.get("/college/{session_id}/referees", response_class=HTMLResponse)
def college_referees(request: Request, session_id: str, sort: str = "rating", dir: str = "", q: str = ""):
    """Listing page for all referees with game activity."""
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)

    pool = getattr(season, "referee_pool", None)
    if pool is None:
        return templates.TemplateResponse("college/referees.html", _ctx(
            request, section="college", session_id=session_id,
            referees=[], sort=sort, dir="desc", q=q, pager=_paginate([], request)[1],
        ))

    refs = []
    ranks = {c.full_name: i + 1 for i, c in enumerate(pool.ranked())}
    for card in pool.get_all_cards():
        if card.career_games == 0:
            continue
        sc = card.scorecard_summary()
        refs.append({
            "rank": ranks.get(card.full_name, 0),
            "rating": card.rating,
            "value": sc["value"],
            "accuracy": sc["accuracy"],
            "above_expected": sc["above_expected"],
            "favor_per_game": sc["favor_per_game"],
            "overturned": sc["overturned"],
            "name": card.full_name,
            "referee_id": card.referee_id,
            "years_experience": card.years_experience,
            "games": card.career_games,
            "penalties_per_game": card.career_penalties_per_game,
            "blown_calls": card.career_blown_calls,
            "blown_calls_per_game": card.career_blown_calls_per_game,
            "playoff_games": card.career_playoff_games,
            "face_src": _ref_face_url_for(card.referee_id, card.first_name, card.years_experience),
        })

    sort_map = {
        "rating": "rating",
        "value": "value",
        "acc": "accuracy",
        "aae": "above_expected",
        "favor": "favor_per_game",
        "overturned": "overturned",
        "games": "games",
        "name": "name",
        "ppg": "penalties_per_game",
        "blown": "blown_calls",
        "playoff": "playoff_games",
        "exp": "years_experience",
        "bcpg": "blown_calls_per_game",
    }
    if sort not in sort_map:
        sort = "rating"
    sort_key = sort_map[sort]
    if dir not in ("asc", "desc"):
        dir = "asc" if sort == "name" else "desc"
    if q.strip():
        refs = [r for r in refs if q.strip().lower() in r["name"].lower()]
    refs = _sort_rows(refs, sort_key, desc=(dir == "desc"))
    page_rows, pager = _paginate(refs, request)

    return templates.TemplateResponse("college/referees.html", _ctx(
        request, section="college", session_id=session_id,
        referees=page_rows, pager=pager, sort=sort, dir=dir, q=q.strip(),
    ))


@router.get("/college/{session_id}/referee/{referee_name:path}", response_class=HTMLResponse)
def college_referee_profile(request: Request, session_id: str, referee_name: str):
    """Individual referee profile with game log and season stats."""
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)

    pool = getattr(season, "referee_pool", None)
    if pool is None:
        raise HTTPException(404, "Referee pool not available")

    card = pool.get_card(referee_name)
    if card is None:
        raise HTTPException(404, f"Referee '{referee_name}' not found")

    ref_data = card.to_dict()
    face_src = _ref_face_url_for(card.referee_id, card.first_name, card.years_experience)
    ranked = pool.ranked()
    ref_data["rank"] = next((i + 1 for i, c in enumerate(ranked) if c.full_name == card.full_name), 0)
    ref_data["rank_of"] = len(ranked)
    # Each game's date from the season calendar, in calendar order (bowls
    # fall before the playoff's later rounds).
    for g in ref_data.get("game_log") or []:
        when = _calendar(sess, season, g.get("week") or 0)
        g["date_label"] = when["short"]
        g["_date"] = when["date"]
    if ref_data.get("game_log"):
        ref_data["game_log"].sort(key=lambda g: (g.get("_date") or _date.max, g.get("week") or 0))

    return templates.TemplateResponse("college/referee.html", _ctx(
        request, section="college", session_id=session_id,
        ref=ref_data,
        face_src=face_src,
    ))


_PLAYER_CATS = {
    "offense": ("all_purpose_yards", ["all_purpose_yards", "rushing_yards", "yards_per_carry", "yards", "tds", "touches", "rush_carries", "rushing_tds", "ypc", "fumbles"]),
    "lateral": ("laterals", ["laterals", "lateral_rec", "lateral_tds"]),
    "kickpass": ("kick_pass_yards", ["kick_pass_yards", "kp_tds", "kp_pct", "kp_ints", "kp_rec", "rec_yds", "rec_tds", "kick_pass_yards_per_attempt", "yards_per_catch"]),
    "kicking": ("kicking_points", ["kicking_points", "kick_pct"]),
    "defense": ("tackles", ["tackles", "tfl", "sacks", "hurries", "def_ints", "disruption", "pressures", "run_stuffs",
                            "yds_saved", "dtd", "marks", "fk"]),
    "special": ("kr_yds", ["kr_yds", "pr_yds", "st_tackles"]),
    "keeper": ("bells", ["bells", "deflections"]),
    "line": ("blk_yds", ["blk_yds", "offensive_snaps", "blocks", "pancakes"]),
    "impact": ("series_plays", ["series_plays", "conversions", "stops", "series_plays_per_game"]),
}


@router.get("/college/{session_id}/players", response_class=HTMLResponse)
def college_players(request: Request, session_id: str, sort: str = "", conference: str = "",
                    cat: str = "", dir: str = "desc", q: str = ""):
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)

    # Use cached aggregation, then filter by conference
    all_players = _cached_college_player_agg(season)
    players, independents = _conf_rows(all_players, conference, season.conferences.keys())

    # Sort
    valid_sorts = {
        # Offense
        "yards": "yards", "tds": "tds", "touches": "touches",
        "ypc": "yards_per_touch", "rush_carries": "rush_carries",
        "rushing_tds": "rushing_tds", "fumbles": "fumbles",
        # Lateral
        "laterals": "laterals_thrown", "lateral_rec": "lateral_receptions",
        "lateral_tds": "lateral_tds",
        # Kick Pass
        "kick_pass_yards": "kick_pass_yards", "kp_tds": "kick_pass_tds",
        "kp_pct": "kp_pct", "kp_ints": "kick_pass_interceptions_thrown",
        "kp_rec": "kick_pass_receptions",
        "rec_yds": "kick_pass_receiving_yards", "rec_tds": "kick_pass_receiving_tds",
        # Kicking
        "kick_pct": "kick_pct",
        # Defense
        "tackles": "tackles", "tfl": "tfl", "sacks": "sacks",
        "hurries": "hurries", "def_ints": "def_ints",
        "dtd": "discounts", "marks": "marks", "fk": "free_kicks_made",
        "disruption": "disruption", "pressures": "pressures", "run_stuffs": "run_stuffs",
        # Special Teams
        "kr_yds": "kick_return_yards", "pr_yds": "punt_return_yards",
        "st_tackles": "st_tackles",
        # Keeper
        "bells": "keeper_bells", "deflections": "kick_deflections",
        # Line play
        "blocks": "blocks", "pancakes": "pancakes",
        "blk_yds": "block_yards_above_avg",
        # Series: conversions (touches that gained the 20 yards or scored)
        # and stops (plays that ended the other team's set and won the ball).
        # Old links that asked for WPA land on conversions.
        "conversions": "conversions", "stops": "stops", "wpa": "conversions",
        "all_purpose_yards": "all_purpose_yards", "series_plays": "series_plays",
        "kicking_points": "kicking_points",
        # Yards saved against an average defender at the position.
        "yds_saved": "def_yards_above_avg",
    }
    # The category picks the table; a sort from another category (or none)
    # falls back to that category's first stat.
    sort_cat = {k: c for c, (_d, ks) in _PLAYER_CATS.items() for k in ks}
    if cat not in _PLAYER_CATS:
        cat = sort_cat.get(sort, "offense")
    if not sort or (sort in sort_cat and sort_cat[sort] != cat):
        sort = _PLAYER_CATS[cat][0]
    # Any column in the table can sort the whole list from its header.
    sample = all_players[0] if all_players else {}
    if sort in valid_sorts:
        sort_key = valid_sorts[sort]
    elif sort in sample and sort not in ("face_src",):
        sort_key = sort
    else:
        sort, sort_key = _PLAYER_CATS[cat][0], valid_sorts[_PLAYER_CATS[cat][0]]
    dir = "asc" if dir == "asc" else "desc"
    if q.strip():
        t = q.strip().lower()
        players = [p for p in players if t in str(p.get("name", "")).lower() or t in str(p.get("team", "")).lower()]
    players = _sort_rows(players, sort_key, desc=(dir == "desc"))
    page_rows, pager = _paginate(players, request)

    conferences = sorted(season.conferences.keys())

    return templates.TemplateResponse("college/players.html", _ctx(
        request, section="college", session_id=session_id,
        players=page_rows, pager=pager, sort=sort, dir=dir, cat=cat, q=q.strip(),
        conference=conference, conferences=conferences, independents=independents,
        season_name=getattr(season, "name", "Season"),
    ))


# ── Alumni / Hall of Fame ──────────────────────────────────────


def _build_alumni_list(dynasty) -> list:
    """Build a list of alumni dicts from the dynasty career tracker."""
    tracker = getattr(dynasty, "career_tracker", None)
    if not tracker or not tracker.careers:
        return []
    alumni = []
    for _key, record in tracker.careers.items():
        alumni.append({
            "name": record.full_name,
            "position": record.position,
            "college_team": record.college_team,
            "conference": record.college_conference,
            "graduation_year": record.pro_entry_year or 0,
            "peak_overall": record.peak_overall,
            "career_games": sum(s.get("games_played", s.get("games", 0)) for s in record.college_seasons),
            "career_yards": sum(s.get("total_yards", s.get("yards", 0)) for s in record.college_seasons),
            "career_tds": sum(s.get("touchdowns", s.get("tds", 0)) for s in record.college_seasons),
            "career_tackles": sum(s.get("tackles", 0) for s in record.college_seasons),
            "college_seasons_count": len(record.college_seasons),
            "awards": record.career_awards,
            "nationality": record.nationality,
            "hometown": record.hometown,
            "national_team": record.national_team,
            "international_caps": record.international_caps,
            "international_seasons": record.international_seasons,
            "pro_seasons": record.pro_seasons,
            "career_status": record.career_status,
        })
    alumni.sort(key=lambda a: (-a["career_yards"], -a["career_tds"], a["name"]))
    return alumni


@router.get("/college/{session_id}/alumni", response_class=HTMLResponse)
def college_alumni(request: Request, session_id: str, sort: str = "yards", conference: str = "",
                   dir: str = "", q: str = ""):
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)
    dynasty = sess.get("dynasty")

    if not dynasty:
        raise HTTPException(404, "Alumni page requires dynasty mode")

    alumni = _build_alumni_list(dynasty)

    # Filter by conference
    if conference:
        alumni = [a for a in alumni if a["conference"] == conference]

    # Sort
    sort_keys = {
        "yards": "career_yards", "tds": "career_tds", "overall": "peak_overall",
        "tackles": "career_tackles", "name": "name", "team": "college_team",
        "year": "graduation_year", "position": "position", "conference": "conference",
        "seasons": "college_seasons_count", "games": "career_games",
    }
    if sort not in sort_keys:
        sort = "yards"
    if dir not in ("asc", "desc"):
        dir = "asc" if sort in ("name", "team", "position", "conference") else "desc"
    if q.strip():
        t = q.strip().lower()
        alumni = [a for a in alumni if t in a["name"].lower() or t in (a["college_team"] or "").lower()]
    alumni = _sort_rows(alumni, sort_keys[sort], desc=(dir == "desc"))
    page_rows, pager = _paginate(alumni, request)

    conferences = sorted(dynasty.conferences.keys()) if dynasty.conferences else []

    return templates.TemplateResponse("college/alumni.html", _ctx(
        request, section="college", session_id=session_id,
        alumni=page_rows, pager=pager, sort=sort, dir=dir, q=q.strip(), conference=conference,
        conferences=conferences,
        season_name=getattr(season, "name", "Season"),
        dynasty=dynasty,
    ))


@router.get("/college/{session_id}/alumni/{player_name}", response_class=HTMLResponse)
def college_alumni_profile(request: Request, session_id: str, player_name: str):
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)
    dynasty = sess.get("dynasty")

    if not dynasty:
        raise HTTPException(404, "Alumni profile requires dynasty mode")

    tracker = getattr(dynasty, "career_tracker", None)
    if not tracker:
        raise HTTPException(404, "No career tracker available")

    # Look up player by name (case-insensitive)
    key = player_name.strip().lower()
    record = tracker.careers.get(key)
    if not record:
        # Try URL-decoded match
        from urllib.parse import unquote
        decoded = unquote(player_name).strip().lower()
        record = tracker.careers.get(decoded)
    if not record:
        raise HTTPException(404, f"Alumni '{player_name}' not found")

    # Build profile data
    profile = record.to_dict()
    profile["career_games"] = sum(s.get("games_played", s.get("games", 0)) for s in record.college_seasons)
    profile["career_yards"] = sum(s.get("total_yards", s.get("yards", 0)) for s in record.college_seasons)
    profile["career_tds"] = sum(s.get("touchdowns", s.get("tds", 0)) for s in record.college_seasons)
    profile["career_tackles"] = sum(s.get("tackles", 0) for s in record.college_seasons)
    profile["career_fumbles"] = sum(s.get("fumbles", 0) for s in record.college_seasons)
    profile["career_kick_made"] = sum(s.get("kick_made", 0) for s in record.college_seasons)
    profile["career_kick_att"] = sum(s.get("kick_att", 0) for s in record.college_seasons)
    profile["career_sacks"] = sum(s.get("sacks", 0) for s in record.college_seasons)
    profile["pro_teams"] = record.pro_teams_summary
    profile["intl_career_yards"] = sum(s.get("yards", 0) for s in record.international_seasons)
    profile["intl_career_tds"] = sum(s.get("tds", 0) for s in record.international_seasons)
    profile["intl_career_games"] = sum(s.get("games", 0) for s in record.international_seasons)

    # Face
    face_src = None
    pid = profile.get("player_id", "")
    if pid:
        face_src = _face_url_for(pid, profile.get("college_team", ""))

    return templates.TemplateResponse("college/alumni_profile.html", _ctx(
        request, section="college", session_id=session_id,
        profile=profile, dynasty=dynasty,
        season_name=getattr(season, "name", "Season"),
        face_src=face_src,
    ))


@router.get("/college/{session_id}/analytics", response_class=HTMLResponse)
def college_analytics(request: Request, session_id: str, view: str = "", sort: str = "",
                      conference: str = "", team: str = "", opponent: str = "",
                      scope: str = "all", week: str = "", match: str = "", down: str = "", quarter: str = "",
                      zone: str = "", action: str = "", result: str = "", margin: str = "",
                      bucket: str = "", position: str = "", q: str = "", min_n: int = 0,
                      order: str = "desc", page: int = 1, compare: str = "",
                      columns: str = "", export: str = "", group: str = "", family: str = "",
                      offense_school: str = "", defense_school: str = "", distance_band: str = "",
                      pressure: str = "", origin: str = ""):
    from stats_site.analytics_portal import (VIEWS, COLS, DEFAULT_SORT, ZONES, games_for,
        build_report, fit_session_model, sorted_rows, comparison, player_compare, PLAY_GROUPS, DRIVE_GROUPS, SPLIT_COLS)
    from urllib.parse import urlencode, quote
    import csv
    import io
    from fastapi.responses import Response
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)
    view = view or ("players" if sort in ("all_purpose_yards", "series_plays", "disruption",
                                            "def_yards_above_avg", "block_yards_above_avg", "conversions",
                                            "stops", "wpa", "wpa_per_play", "yards", "ypc", "tds") else "overview")
    if view not in VIEWS:
        raise HTTPException(400, "Unknown analytics view")
    if scope not in ("all","regular","postseason"):scope="all"
    compare="|".join(t for val in request.query_params.getlist("compare") for t in val.split("|") if t)
    player_ids=request.query_params.getlist("player_id")
    group_options=PLAY_GROUPS if view=="plays" else DRIVE_GROUPS if view=="drives" else {}
    group=group if group in group_options else ("team" if group_options else "raw")
    filters = dict(conference=conference,team=team,opponent=opponent,scope=scope,week=week,match=match,
                   down=down,quarter=quarter,zone=zone,action=action,result=result,margin=margin,bucket=bucket,q=q,
                   family=family,offense_school=offense_school,defense_school=defense_school,distance_band=distance_band,
                   pressure=pressure,origin=origin,group=group)
    team_names=sorted(season.teams)
    games=list(games_for(season,session_id))
    conferences=sorted(season.conferences)
    conf_map=getattr(season,"team_conferences",{}) or {}
    training={"model":None,"cutoff":None,"train_games":0,"reason":None}
    if view in ("expected","decisions","delta","plays","drives","dtw"):
        training=_analytics_training(season,games)
    compare_rows=[];player_options=[]
    report={"rows":[],"coverage":{},"heatmap":[]}
    if view=="players":
        rows=[dict(p) for p in _cached_college_player_agg(season)
              if (not conference or p.get("conference")==conference)
              and (not team or p.get("team")==team)
              and (not position or p.get("position")==position or p.get("tag")==position)
              and (not q or q.casefold() in p.get("name","").casefold())
              and p.get("games_played",0)>=min_n]
        cols = list(player_totals.PLAYER_COLUMNS.items())
        if not columns and not sort and export != "csv":
            columns = "tag,games_played,all_purpose_yards,rushing_yards,kick_pass_receiving_yards,total_return_yards"
        sort = {"ypc": "yards_per_touch", "wpa": "conversions", "wpa_per_play": "conversions"}.get(sort, sort)
        if sort not in player_totals.PLAYER_COLUMNS:
            sort = "all_purpose_yards"
    elif view=="glossary":
        rows=[];cols=[]
    elif view=="player_compare":
        peers=[dict(p) for p in _cached_college_player_agg(season)
               if p.get("games_played",0)>0 and (not conference or p.get("conference")==conference)]
        compare_rows=player_compare(peers,player_ids)
        player_options=[{"id":json.dumps([p["team"],p["name"]],ensure_ascii=False,separators=(",",":")),
                         "label":p["name"]+" · "+p["team"]+" · "+p.get("position","")} for p in peers]
        player_options.sort(key=lambda x:x["label"].casefold())
        rows=[];cols=[]
    elif view=="compare":
        # Compare against the full filtered league, not only selected teams.
        peer_filters={**filters,"team":"","opponent":""}
        report=build_report(games,"teams",peer_filters,conf_map)
        selected=[t for t in dict.fromkeys(compare.split("|")) if t in team_names][:4]
        if not selected and team in team_names:selected=[team]
        compare_rows=comparison(report["rows"],selected)
        rows=[];cols=[]
    else:
        kind="overview" if view=="overview" else view
        report=build_report(games,kind,filters,conf_map,training)
        rows=report["rows"]
        cols=SPLIT_COLS if group_options and group!="raw" else COLS.get("teams" if view=="overview" else view,[])
        sort=sort or ("n" if group_options and group!="raw" else DEFAULT_SORT.get(view,"ppg"))
        if q and view not in ("plays","drives"):rows=[r for r in rows if q.casefold() in " ".join(str(r.get(k,"")) for k in ("team","opponent","description","result")).casefold()]
        if min_n and (view not in ("plays","drives") or group!="raw"):
            rows=[r for r in rows if r.get("games",r.get("n",r.get("drives",r.get("event_n",0))))>=min_n]
    valid={k for k,_ in cols}
    if sort not in valid:sort=next(iter([k for k,_ in cols]),"")
    if sort:rows=sorted_rows(rows,sort,order!="asc")
    all_cols=cols
    if view == "players" and columns:
        # Keep the selected category's stat and workload columns together.
        keys = dict.fromkeys(["name", "team", *columns.split(",")])
        cols = [(k, player_totals.PLAYER_COLUMNS[k]) for k in keys if k in valid]
    elif columns:
        wanted=set(columns.split(","))
        selected=[(k,label) for k,label in cols if k in wanted or k in ("name","team","action","bucket","week","split")]
        if selected:cols=selected
    base=f"/stats/college/{session_id}/analytics"
    params={k:v for k,v in {**filters,"view":view,"sort":sort,"order":order,"position":position,
            "q":q,"min_n":min_n,"compare":compare,"columns":columns}.items() if v not in ("",None,0)}
    def url(**changes):
        return base+"?"+urlencode({k:v for k,v in {**params,**changes}.items() if v not in ("",None,0)})
    if export=="csv" and cols:
        def clean(v):
            # Prevent spreadsheet formula injection from arbitrary team names.
            return "'"+v if isinstance(v,str) and v.startswith(("=","+","-","@","\t","\r")) else v
        data=io.StringIO()
        writer=csv.writer(data)
        writer.writerow([label for _,label in cols])
        writer.writerows([[clean(r.get(k)) for k,_ in cols] for r in rows])
        return Response(data.getvalue(),media_type="text/csv",headers={"Content-Disposition":f'attachment; filename="viperball-{view}.csv"'})
    total=len(rows)
    per_page=100
    last=max(1,(total+per_page-1)//per_page)
    page=max(1,min(page,last))
    visible=rows[(page-1)*per_page:page*per_page]
    leaders=rows[:5] if view=="overview" else []
    positions=sorted({p.get("position") for p in _cached_college_player_agg(season) if p.get("position")}) if view=="players" else []
    # Use all completed results for filter choices, not just the selected rows.
    play_types=set();play_results=set();families=set();offense_schools=set();defense_schools=set();origins=set()
    if view in ("plays","drives","expected","decisions","delta"):
        for g in games:
            fr=g["result"] or {}
            for side in ("home","away"):
                if fr.get(side+"_style"):offense_schools.add(fr[side+"_style"])
                if fr.get(side+"_defense_style"):defense_schools.add(fr[side+"_defense_style"])
            for p in fr.get("drive_summary" if view in ("drives","delta") else "play_by_play",[]):
                if p.get("play_type"):play_types.add(p["play_type"])
                if p.get("result"):play_results.add(p["result"])
                if p.get("play_family"):families.add(p["play_family"])
                if p.get("possession_origin"):origins.add(p["possession_origin"])
        if view in ("decisions","expected"):play_types={"continue","drop_kick","place_kick","punt"}
    return templates.TemplateResponse("college/analytics_portal.html", _ctx(
        request,section="college",session_id=session_id,season_name=getattr(season,"name","Season"),
        player_groups=player_totals.GROUPS,
        views=VIEWS,view=view,rows=visible,cols=cols,all_cols=all_cols,selected_columns=columns.split(",") if columns else [],
        total=total,page=page,last=last,sort=sort,order=order,url=url,filters=filters,team_names=team_names,
        conferences=conferences,positions=positions,position=position,q=q,min_n=min_n,
        weeks=sorted({g["week"] for g in games}),zones=ZONES,play_types=sorted(play_types),play_results=sorted(play_results),
        coverage=report["coverage"],heatmap=report["heatmap"],leaders=leaders,compare_rows=compare_rows,
        compare=compare,player_options=player_options,player_ids=player_ids,
        training={k:v for k,v in training.items() if k not in ("model","dtw_model")},games_count=len(games),
        result_count=sum(bool(g["result"]) for g in games),quote=quote,
        group_options=group_options,group=group,families=sorted(families),offense_schools=sorted(offense_schools),
        defense_schools=sorted(defense_schools),origins=sorted(origins),
    ))


# ── RATINGS (Composite Rankings) ─────────────────────────────────────────

def _cached_composite_rankings(season):
    """Build composite rankings from season data. Cached per season state."""
    cached = _cache_get(season, "composite_rankings")
    if cached is not None:
        return cached

    from engine.ranking_composite import (
        GameResult, TeamSeasonStats, calculate_composite,
        calculate_conference_rankings, METHOD_KEYS,
    )

    # ── Build GameResult list from completed games ──
    game_results = []
    for game in _all_college_games(season):
        if not game.completed or game.home_score is None:
            continue

        # Extract quarter scores from play-by-play if available
        home_q = None
        away_q = None
        fr = getattr(game, "full_result", None)
        if fr and isinstance(fr, dict):
            pbp = fr.get("play_by_play", [])
            if pbp and isinstance(pbp, list) and pbp and "home_score" in pbp[0]:
                h_q = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0}
                a_q = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0}
                prev_h, prev_a = 0.0, 0.0
                for play in pbp:
                    q = play.get("quarter", 0)
                    if q not in h_q:
                        continue
                    cur_h = play.get("home_score", prev_h)
                    cur_a = play.get("away_score", prev_a)
                    h_q[q] += cur_h - prev_h
                    a_q[q] += cur_a - prev_a
                    prev_h, prev_a = cur_h, cur_a
                # Cumulative quarter scores for ranking_composite
                home_q = [h_q[1], h_q[1]+h_q[2], h_q[1]+h_q[2]+h_q[3], h_q[1]+h_q[2]+h_q[3]+h_q[4]]
                away_q = [a_q[1], a_q[1]+a_q[2], a_q[1]+a_q[2]+a_q[3], a_q[1]+a_q[2]+a_q[3]+a_q[4]]

        game_results.append(GameResult(
            home_team=game.home_team,
            away_team=game.away_team,
            home_score=game.home_score,
            away_score=game.away_score,
            neutral_site=False,
            home_q_scores=home_q,
            away_q_scores=away_q,
        ))

    if len(game_results) < 4:
        _cache_set(season, "composite_rankings", [])
        return []

    # ── Build TeamSeasonStats from standings ──
    team_stats = {}
    for t_name, rec in season.standings.items():
        if rec.games_played == 0:
            continue
        dye = rec.dye_season_summary
        pk_eff = dye.get("pk_efficiency")
        pp_eff = dye.get("pp_efficiency")
        mess = dye.get("mess_rate")
        pp_data = dye.get("power_play", {})

        team_stats[t_name] = TeamSeasonStats(
            team=t_name,
            ppd=rec.avg_ppd,
            conversion_pct=rec.avg_conversion_pct,
            explosive_plays=int(rec.total_explosive),
            total_drives=max(1, rec.games_played * 10),  # rough estimate
            opp_ppd=rec.points_against / max(1, rec.games_played) / 10.0,  # rough per-drive
            turnovers_forced=rec.total_turnovers_forced_all,
            kill_pct=dye.get("penalty_kill", {}).get("score_rate", 0),
            stops=rec.total_defensive_stops,
            opp_drives=rec.total_opponent_drives,
            pk_efficiency=pk_eff if pk_eff is not None else 0.0,
            pp_efficiency=pp_eff if pp_eff is not None else 0.0,
            mess_rate=mess if mess is not None else 0.0,
            wins_despite_penalty=rec.dye_wins_despite_penalty,
            epa_per_play=0.0,  # filled below from game aggregation
            game_control_avg=0.0,
            pp_score_rate=pp_data.get("score_rate", 0),
            power_index=season.calculate_power_index(t_name),
        )

    # ── Aggregate EPA from game results ──
    epa_sums = {}
    play_counts = {}
    for game in _all_college_games(season):
        if not game.completed:
            continue
        fr = getattr(game, "full_result", None)
        if not fr or not isinstance(fr, dict):
            continue
        stats = fr.get("stats", {})
        for side, t_name in [("home", game.home_team), ("away", game.away_team)]:
            s = stats.get(side)
            if not s:
                continue
            epa_val = s.get("epa", 0)
            if isinstance(epa_val, dict):
                epa_val = epa_val.get("total_epa", epa_val.get("wpa", 0))
            if isinstance(epa_val, (int, float)):
                epa_sums[t_name] = epa_sums.get(t_name, 0) + epa_val
            plays = s.get("total_plays", 0)
            play_counts[t_name] = play_counts.get(t_name, 0) + plays

    for t_name, ts in team_stats.items():
        total_plays = play_counts.get(t_name, 0)
        if total_plays > 0:
            ts.epa_per_play = epa_sums.get(t_name, 0) / total_plays

    # ── Conference map ──
    conferences = getattr(season, "team_conferences", {})

    # ── Run composite ──
    composites = calculate_composite(
        game_results,
        team_conferences=conferences,
        team_stats=team_stats,
    )

    # ── Serialize to dicts for template ──
    result = []
    for c in composites:
        entry = {
            "composite_rank": c.composite_rank,
            "team": c.team,
            "conference": c.conference,
            "wins": c.wins,
            "losses": c.losses,
            "mean_rank": c.mean_rank,
            "median_rank": c.median_rank,
            "std_dev": c.std_dev,
            "method_ranks": c.method_ranks,
            "method_ratings": c.method_ratings,
            "sos_elo": c.sos,
            "sos_w_elo": c.sos_w,
            "sos_l_elo": c.sos_l,
        }
        result.append(entry)

    # ── Convert SOS Elo values to ordinal ranks (1 = hardest schedule) ──
    result.sort(key=lambda c: c["sos_elo"], reverse=True)
    for i, c in enumerate(result):
        c["sos"] = i + 1
    result.sort(key=lambda c: c["sos_w_elo"], reverse=True)
    for i, c in enumerate(result):
        c["sos_w"] = i + 1
    # SOS(L) — rank by highest avg Elo of teams lost to (0 = undefeated, rank last)
    result.sort(key=lambda c: c["sos_l_elo"] if c["sos_l_elo"] else -1, reverse=True)
    for i, c in enumerate(result):
        c["sos_l"] = i + 1 if c["sos_l_elo"] else 0
    # Re-sort by composite rank
    result.sort(key=lambda c: c["mean_rank"])
    for i, c in enumerate(result):
        c["composite_rank"] = i + 1

    # ── Conference rankings (Massey-style grid) ──
    conf_rankings = calculate_conference_rankings(composites)
    conf_result = []
    for cr in conf_rankings:
        conf_result.append({
            "conference": cr.conference,
            "composite_rank": cr.composite_rank,
            "mean_rank": cr.mean_rank,
            "median_rank": cr.median_rank,
            "std_dev": cr.std_dev,
            "avg_team_rank": cr.avg_team_rank,
            "n_teams": cr.n_teams,
            "method_ranks": cr.method_ranks,
            "method_avg_team_ranks": cr.method_avg_team_ranks,
        })

    _cache_set(season, "composite_rankings", result)
    _cache_set(season, "conference_rankings", conf_result)
    return result


@router.get("/college/{session_id}/ratings", response_class=HTMLResponse)
def college_ratings(request: Request, session_id: str, top: int = 50, sort: str = "composite", dir: str = "",
                   conference: str = ""):
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)

    composites = list(_cached_composite_rankings(season))
    conf_rankings = _cache_get(season, "conference_rankings") or []
    conferences = sorted(season.conferences.keys())
    if conference:
        composites = [c for c in composites if c.get("conference") == conference]

    from engine.ranking_composite import METHOD_KEYS

    # Determine default sort direction per column type
    # "desc" means best-first for most columns; ranks are ascending-best
    if dir not in ("asc", "desc"):
        # Default: ranks sort ascending (lower=better), values sort descending (higher=better)
        if sort in METHOD_KEYS or sort in ("composite", "mean", "median", "sos", "sos_w", "sos_l"):
            dir = "desc"  # default: best first
        else:
            dir = "desc"
    user_reverse = (dir == "desc")

    # Sort by selected column
    if sort == "composite" or sort == "mean":
        composites.sort(key=lambda c: c["mean_rank"], reverse=not user_reverse)
    elif sort == "median":
        composites.sort(key=lambda c: c["median_rank"], reverse=not user_reverse)
    elif sort == "std":
        composites.sort(key=lambda c: c["std_dev"], reverse=user_reverse)
    elif sort == "sos":
        composites.sort(key=lambda c: c["sos"], reverse=not user_reverse)
    elif sort == "sos_w":
        composites.sort(key=lambda c: c["sos_w"], reverse=not user_reverse)
    elif sort == "sos_l":
        composites.sort(key=lambda c: c["sos_l"], reverse=not user_reverse)
    elif sort == "record":
        composites.sort(key=lambda c: (c["wins"] / max(1, c["wins"] + c["losses"]), c["wins"]), reverse=user_reverse)
    elif sort in METHOD_KEYS:
        # Ranks: lower = better; desc means best-first = ascending rank numbers
        composites.sort(key=lambda c: c["method_ranks"].get(sort, 9999), reverse=not user_reverse)
    # else: keep default composite order

    # Clamp top parameter
    top = max(10, min(len(composites), top)) if composites else 0
    shown = composites[:top]
    page_rows, pager = _paginate(shown, request)

    return templates.TemplateResponse("college/ratings.html", _ctx(
        request, section="college", session_id=session_id,
        composites=page_rows, all_composites=shown, pager=pager,
        conferences=conferences, conference=conference,
        total_teams=len(composites),
        top=top,
        sort=sort,
        sort_dir=dir,
        method_keys=METHOD_KEYS,
        conference_rankings=conf_rankings,
        season_name=getattr(season, "name", "Season"),
    ))


@router.get("/college/ratings-glossary", response_class=HTMLResponse)
def college_ratings_glossary(request: Request):
    """Serve the ranking systems glossary as an HTML page."""
    import re
    glossary_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "docs", "RANKING_SYSTEMS.md")
    if os.path.exists(glossary_path):
        with open(glossary_path) as f:
            raw_md = f.read()
    else:
        raw_md = "# Ranking Systems Glossary\n\nGlossary file not found."

    # Simple markdown to HTML (no dependency required)
    html_lines = []
    in_table = False
    in_code = False
    for line in raw_md.split("\n"):
        stripped = line.strip()

        # Code blocks
        if stripped.startswith("```"):
            if in_code:
                html_lines.append("</pre>")
                in_code = False
            else:
                html_lines.append("<pre class='vb-code'>")
                in_code = True
            continue
        if in_code:
            html_lines.append(line.replace("<", "&lt;").replace(">", "&gt;"))
            continue

        # Tables
        if "|" in stripped and not stripped.startswith("#"):
            cells = [c.strip() for c in stripped.split("|")]
            cells = [c for c in cells if c]  # drop empty edges
            if all(set(c) <= set("-: ") for c in cells):
                continue  # skip separator row
            if not in_table:
                html_lines.append("<table>")
                in_table = True
            tag = "th" if not in_table or html_lines[-1].endswith("</table>") else "td"
            # First table row = header
            row_html = "<tr>" + "".join(f"<{tag}>{c}</{tag}>" for c in cells) + "</tr>"
            html_lines.append(row_html)
            continue
        elif in_table:
            html_lines.append("</table>")
            in_table = False

        # Headings
        if stripped.startswith("### "):
            html_lines.append(f"<h3>{stripped[4:]}</h3>")
        elif stripped.startswith("## "):
            html_lines.append(f"<h2>{stripped[3:]}</h2>")
        elif stripped.startswith("# "):
            # The page already has its title; the file's own title is skipped.
            continue
        elif stripped.startswith("---"):
            html_lines.append("<hr>")
        elif stripped == "":
            continue
        else:
            # Inline formatting
            text = line
            text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
            text = re.sub(r'\*(.+?)\*', r'<em>\1</em>', text)
            text = re.sub(r'`(.+?)`', r'<code>\1</code>', text)
            html_lines.append(f"<p>{text}</p>")

    if in_table:
        html_lines.append("</table>")

    glossary_html = "\n".join(html_lines)

    return templates.TemplateResponse("college/ratings_glossary.html", _ctx(
        request, section="college",
        glossary_html=glossary_html,
    ))


_TEAM_INIT_FIELDS = {
    "games": 0, "wins": 0, "losses": 0, "ties": 0,
    # Scoring
    "points_for": 0.0, "points_against": 0.0,
    "q1_pf": 0.0, "q2_pf": 0.0, "q3_pf": 0.0, "q4_pf": 0.0,
    "q1_pa": 0.0, "q2_pa": 0.0, "q3_pa": 0.0, "q4_pa": 0.0,
    # Offense
    "total_yards": 0, "total_plays": 0, "touchdowns": 0,
    "rushing_yards": 0, "rushing_carries": 0, "rushing_tds": 0,
    "kp_yards": 0, "kp_att": 0, "kp_comp": 0, "kp_tds": 0, "kp_ints": 0,
    "lateral_chains": 0, "lateral_yards": 0, "successful_laterals": 0,
    "dk_made": 0, "dk_att": 0, "pk_made": 0, "pk_att": 0,
    # Special teams offense
    "kr_yards": 0, "kr_count": 0, "kr_tds": 0,
    "pr_yards": 0, "pr_count": 0, "pr_tds": 0,
    "muffs": 0,
    # Defense (opponent stats)
    "opp_total_yards": 0, "opp_total_plays": 0, "opp_touchdowns": 0,
    "opp_rushing_yards": 0, "opp_rushing_carries": 0, "opp_rushing_tds": 0,
    "opp_kp_yards": 0, "opp_kp_att": 0, "opp_kp_comp": 0, "opp_kp_tds": 0, "opp_kp_ints": 0,
    "opp_lateral_yards": 0, "opp_lateral_chains": 0,
    # Special teams defense (opponent returns)
    "opp_kr_yards": 0, "opp_kr_count": 0, "opp_kr_tds": 0,
    "opp_pr_yards": 0, "opp_pr_count": 0, "opp_pr_tds": 0,
    # Turnovers
    "fumbles": 0, "tod": 0,
    "opp_fumbles": 0, "opp_tod": 0,
    # Penalties
    "penalties": 0, "penalty_yards": 0,
    "opp_penalties": 0, "opp_penalty_yards": 0,
    # Efficiency / Delta / Bonus
    "delta_yards": 0, "bonus_possessions": 0, "bonus_scores": 0,
    "bonus_yards": 0, "delta_drives": 0, "delta_scores": 0,
    "pp_drives": 0, "pp_scores": 0, "opp_pp_drives": 0, "opp_pp_scores": 0,
    "epa": 0, "viper_eff_sum": 0, "team_rating_sum": 0,
    "viper_eff_n": 0, "team_rating_n": 0,
    "down_4_att": 0, "down_4_conv": 0,
    "down_5_att": 0, "down_5_conv": 0,
    "down_6_att": 0, "down_6_conv": 0,
}


def _cached_college_team_agg(season):
    """Aggregate team stats from all completed games (including postseason). Cached."""
    cached = _cache_get(season, "college_team_agg")
    if cached is not None:
        return cached

    team_agg = {}

    for game in _all_college_games(season):
        if not game.completed or not getattr(game, "full_result", None):
            continue
        fr = game.full_result
        stats = fr.get("stats", {})
        pbp = fr.get("play_by_play", [])

        # Build quarter scoring from play-by-play
        home_q = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0}
        away_q = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0}
        if pbp and isinstance(pbp, list) and pbp and "home_score" in pbp[0]:
            prev_home = 0.0
            prev_away = 0.0
            for play in pbp:
                q = play.get("quarter", 0)
                if q not in home_q:
                    continue
                cur_home = play.get("home_score", prev_home)
                cur_away = play.get("away_score", prev_away)
                home_q[q] += cur_home - prev_home
                away_q[q] += cur_away - prev_away
                prev_home = cur_home
                prev_away = cur_away

        for side, opp_side, t_name in [("home", "away", game.home_team), ("away", "home", game.away_team)]:
            conf = season.team_conferences.get(t_name, "")
            s = stats.get(side)
            opp_s = stats.get(opp_side)
            if not s:
                continue
            if t_name not in team_agg:
                team_agg[t_name] = {"team": t_name, "conference": conf, **{k: v for k, v in _TEAM_INIT_FIELDS.items()}}
            a = team_agg[t_name]
            a["games"] += 1

            # Scoring
            my_score = game.home_score if side == "home" else game.away_score
            opp_score = game.away_score if side == "home" else game.home_score
            # Count results from the same games as GP, including postseason games.
            if my_score is not None and opp_score is not None:
                if my_score > opp_score:
                    a["wins"] += 1
                elif my_score < opp_score:
                    a["losses"] += 1
                else:
                    a["ties"] += 1
            a["points_for"] += my_score if my_score else 0
            a["points_against"] += opp_score if opp_score else 0

            # Quarter scoring
            my_q = home_q if side == "home" else away_q
            opp_q_scores = away_q if side == "home" else home_q
            for q in [1, 2, 3, 4]:
                a[f"q{q}_pf"] += my_q.get(q, 0)
                a[f"q{q}_pa"] += opp_q_scores.get(q, 0)

            # ── Offensive stats ──
            a["total_yards"] += s.get("total_yards", 0)
            a["total_plays"] += s.get("total_plays", 0)
            a["touchdowns"] += s.get("touchdowns", 0)
            a["rushing_yards"] += s.get("rushing_yards", 0)
            a["rushing_carries"] += s.get("rushing_carries", 0)
            a["rushing_tds"] += s.get("rushing_touchdowns", 0)
            a["kp_yards"] += s.get("kick_pass_yards", 0)
            a["kp_att"] += s.get("kick_passes_attempted", 0)
            a["kp_comp"] += s.get("kick_passes_completed", 0)
            a["kp_tds"] += s.get("kick_pass_tds", 0)
            a["kp_ints"] += s.get("kick_pass_interceptions", 0)
            a["lateral_chains"] += s.get("lateral_chains", 0)
            a["lateral_yards"] += s.get("lateral_yards", 0)
            a["successful_laterals"] += s.get("successful_laterals", 0)
            a["dk_made"] += s.get("drop_kicks_made", 0)
            a["dk_att"] += s.get("drop_kicks_attempted", 0)
            a["pk_made"] += s.get("place_kicks_made", 0)
            a["pk_att"] += s.get("place_kicks_attempted", 0)

            # ── Special teams offense ──
            a["kr_yards"] += s.get("kick_return_yards", 0)
            a["kr_count"] += s.get("kick_returns", 0)
            a["kr_tds"] += s.get("kick_return_tds", 0)
            a["pr_yards"] += s.get("punt_return_yards", 0)
            a["pr_count"] += s.get("punt_returns", 0)
            a["pr_tds"] += s.get("punt_return_tds", 0)
            a["muffs"] += s.get("muffs", 0)

            # ── Defensive stats (opponent offensive numbers) ──
            if opp_s:
                a["opp_total_yards"] += opp_s.get("total_yards", 0)
                a["opp_total_plays"] += opp_s.get("total_plays", 0)
                a["opp_touchdowns"] += opp_s.get("touchdowns", 0)
                a["opp_rushing_yards"] += opp_s.get("rushing_yards", 0)
                a["opp_rushing_carries"] += opp_s.get("rushing_carries", 0)
                a["opp_rushing_tds"] += opp_s.get("rushing_touchdowns", 0)
                a["opp_kp_yards"] += opp_s.get("kick_pass_yards", 0)
                a["opp_kp_att"] += opp_s.get("kick_passes_attempted", 0)
                a["opp_kp_comp"] += opp_s.get("kick_passes_completed", 0)
                a["opp_kp_tds"] += opp_s.get("kick_pass_tds", 0)
                a["opp_kp_ints"] += opp_s.get("kick_pass_interceptions", 0)
                a["opp_lateral_yards"] += opp_s.get("lateral_yards", 0)
                a["opp_lateral_chains"] += opp_s.get("lateral_chains", 0)
                a["opp_kr_yards"] += opp_s.get("kick_return_yards", 0)
                a["opp_kr_count"] += opp_s.get("kick_returns", 0)
                a["opp_kr_tds"] += opp_s.get("kick_return_tds", 0)
                a["opp_pr_yards"] += opp_s.get("punt_return_yards", 0)
                a["opp_pr_count"] += opp_s.get("punt_returns", 0)
                a["opp_pr_tds"] += opp_s.get("punt_return_tds", 0)
                a["opp_fumbles"] += opp_s.get("fumbles_lost", 0)
                a["opp_tod"] += opp_s.get("turnovers_on_downs", 0)
                a["opp_penalties"] += opp_s.get("penalties", 0)
                a["opp_penalty_yards"] += opp_s.get("penalty_yards", 0)

            # ── Turnovers / Penalties ──
            a["fumbles"] += s.get("fumbles_lost", 0)
            a["tod"] += s.get("turnovers_on_downs", 0)
            a["penalties"] += s.get("penalties", 0)
            a["penalty_yards"] += s.get("penalty_yards", 0)

            # ── Efficiency / Delta / Bonus ──
            a["delta_yards"] += s.get("delta_yards", 0)
            a["delta_drives"] += s.get("delta_drives", 0)
            a["delta_scores"] += s.get("delta_scores", 0)
            _add_pp_pk(a, s, opp_s)
            a["bonus_possessions"] += s.get("bonus_possessions", 0)
            a["bonus_scores"] += s.get("bonus_possession_scores", 0)
            a["bonus_yards"] += s.get("bonus_possession_yards", 0)
            epa_val = s.get("epa", 0)
            if isinstance(epa_val, dict):
                a["epa"] += epa_val.get("total_epa", epa_val.get("wpa", 0))
            elif isinstance(epa_val, (int, float)):
                a["epa"] += epa_val
            ve = s.get("viper_efficiency")
            if ve is not None:
                a["viper_eff_sum"] += ve
                a["viper_eff_n"] += 1
            vm = s.get("viperball_metrics", {})
            tr = vm.get("team_rating") if vm else None
            if tr is not None:
                a["team_rating_sum"] += tr
                a["team_rating_n"] += 1
            dc = s.get("down_conversions", {})
            for d in [4, 5, 6]:
                dd = dc.get(d, dc.get(str(d), {}))
                a[f"down_{d}_att"] += dd.get("attempts", 0)
                a[f"down_{d}_conv"] += dd.get("converted", 0)

    # ── Compute derived stats ──
    teams = list(team_agg.values())
    for t in teams:
        n = max(1, t["games"])
        # Scoring
        t["ppg"] = round(t["points_for"] / n, 1)
        t["opp_ppg"] = round(t["points_against"] / n, 1)
        t["scoring_margin"] = round((t["points_for"] - t["points_against"]) / n, 1)
        for q in [1, 2, 3, 4]:
            t[f"q{q}_ppg"] = round(t[f"q{q}_pf"] / n, 1)
            t[f"q{q}_opp_ppg"] = round(t[f"q{q}_pa"] / n, 1)
        # Offense
        t["total_yards"] = int(round(t["total_yards"]))
        t["rushing_yards"] = int(round(t["rushing_yards"]))
        t["lateral_yards"] = int(round(t.get("lateral_yards", 0)))
        t["kick_pass_yards"] = int(round(t.get("kick_pass_yards", 0) if "kick_pass_yards" in t else t.get("kp_yards", 0)))
        t["penalty_yards"] = int(round(t.get("penalty_yards", 0)))
        t["delta_yards"] = int(round(t.get("delta_yards", 0)))
        t["bonus_yards"] = int(round(t.get("bonus_yards", 0)))
        t["kr_yards"] = int(round(t.get("kr_yards", 0)))
        t["pr_yards"] = int(round(t.get("pr_yards", 0)))
        t["opp_lateral_yards"] = int(round(t.get("opp_lateral_yards", 0)))
        t["opp_kr_yards"] = int(round(t.get("opp_kr_yards", 0)))
        t["opp_pr_yards"] = int(round(t.get("opp_pr_yards", 0)))
        t["opp_penalty_yards"] = int(round(t.get("opp_penalty_yards", 0)))
        t["avg_yards"] = round(t["total_yards"] / n, 1)
        t["avg_rushing"] = round(t["rushing_yards"] / n, 1)
        t["yards_per_play"] = round(t["total_yards"] / max(1, t["total_plays"]), 1)
        t["yards_per_carry"] = round(t["rushing_yards"] / max(1, t["rushing_carries"]), 1)
        t["kp_comp_pct"] = round(t["kp_comp"] / max(1, t["kp_att"]) * 100, 1)
        t["kp_ypg"] = round(t["kp_yards"] / n, 1)
        t["lateral_pct"] = round(t["successful_laterals"] / max(1, t["lateral_chains"]) * 100, 1)
        # Special teams offense
        t["kr_avg"] = round(t["kr_yards"] / max(1, t["kr_count"]), 1)
        t["pr_avg"] = round(t["pr_yards"] / max(1, t["pr_count"]), 1)
        t["st_return_yards"] = t["kr_yards"] + t["pr_yards"]
        t["st_return_tds"] = t["kr_tds"] + t["pr_tds"]
        # Defense
        t["opp_total_yards"] = int(round(t["opp_total_yards"]))
        t["opp_rushing_yards"] = int(round(t["opp_rushing_yards"]))
        t["opp_kp_yards"] = int(round(t["opp_kp_yards"]))
        t["opp_avg_yards"] = round(t["opp_total_yards"] / n, 1)
        t["opp_yards_per_play"] = round(t["opp_total_yards"] / max(1, t["opp_total_plays"]), 1)
        t["opp_avg_rushing"] = round(t["opp_rushing_yards"] / n, 1)
        t["opp_yards_per_carry"] = round(t["opp_rushing_yards"] / max(1, t["opp_rushing_carries"]), 1)
        t["opp_kp_ypg"] = round(t["opp_kp_yards"] / n, 1)
        t["opp_kp_comp_pct"] = round(t["opp_kp_comp"] / max(1, t["opp_kp_att"]) * 100, 1)
        # Special teams defense
        t["opp_kr_avg"] = round(t["opp_kr_yards"] / max(1, t["opp_kr_count"]), 1)
        t["opp_pr_avg"] = round(t["opp_pr_yards"] / max(1, t["opp_pr_count"]), 1)
        t["opp_st_return_yards"] = t["opp_kr_yards"] + t["opp_pr_yards"]
        t["opp_st_return_tds"] = t["opp_kr_tds"] + t["opp_pr_tds"]
        # Turnovers
        t["turnovers_lost"] = t["fumbles"] + t["tod"] + t["kp_ints"]
        t["takeaways"] = t["opp_fumbles"] + t["opp_tod"] + t["opp_kp_ints"]
        t["turnover_margin"] = t["takeaways"] - t["turnovers_lost"]
        # Efficiency
        t["avg_epa"] = round(t["epa"] / n, 2)
        t["avg_team_rating"] = round(t["team_rating_sum"] / max(1, t["team_rating_n"]), 1) if t["team_rating_n"] else 0
        t["avg_viper_eff"] = round(t["viper_eff_sum"] / max(1, t["viper_eff_n"]), 3) if t["viper_eff_n"] else 0
        for d in [4, 5, 6]:
            att = t[f"down_{d}_att"]
            conv = t[f"down_{d}_conv"]
            t[f"down_{d}_rate"] = round(conv / max(1, att) * 100, 1) if att > 0 else 0.0
        t["kill_rate"] = round(t["delta_scores"] / max(1, t["delta_drives"]) * 100, 1) if t["delta_drives"] > 0 else None
        _pp_pk_rates(t)

    from stats_site import delta_skill
    delta_skill.attach(teams, delta_skill.estimates(
        (g.home_team, g.away_team, g.full_result) for g in _all_college_games(season)
        if g.completed and getattr(g, "full_result", None)))

    _cache_set(season, "college_team_agg", teams)
    return teams


@router.get("/college/{session_id}/team-stats", response_class=HTMLResponse)
def college_team_stats(request: Request, session_id: str, sort: str = "total_yards", conference: str = "",
                       cat: str = "", dir: str = "", q: str = ""):
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)

    # Use cached aggregation, then filter by conference
    all_teams = _cached_college_team_agg(season)
    teams, independents = _conf_rows(all_teams, conference, season.conferences.keys())

    # ── Sorting ──
    # Some defensive categories are "lower is better" — reverse=False for those
    _LOWER_IS_BETTER = {
        "opp_ppg", "opp_total_yards", "opp_avg_yards", "opp_yards_per_play",
        "opp_rushing_yards", "opp_avg_rushing", "opp_yards_per_carry",
        "opp_kp_yards", "opp_kp_ypg", "opp_kp_comp_pct", "opp_touchdowns",
        "opp_rushing_tds", "opp_kp_tds",
        "opp_kr_avg", "opp_pr_avg", "opp_st_return_yards", "opp_st_return_tds",
        "fumbles", "penalties", "penalty_yards", "turnovers_lost", "muffs",
    }
    valid_sorts = {
        # Scoring
        "ppg": "ppg", "opp_ppg": "opp_ppg", "scoring_margin": "scoring_margin",
        "q1_ppg": "q1_ppg", "q2_ppg": "q2_ppg", "q3_ppg": "q3_ppg", "q4_ppg": "q4_ppg",
        "q1_opp_ppg": "q1_opp_ppg", "q2_opp_ppg": "q2_opp_ppg", "q3_opp_ppg": "q3_opp_ppg", "q4_opp_ppg": "q4_opp_ppg",
        # Offense
        "total_yards": "total_yards", "avg_yards": "avg_yards",
        "touchdowns": "touchdowns", "rushing_yards": "rushing_yards",
        "kp_yards": "kp_yards", "lateral_yards": "lateral_yards",
        "yards_per_play": "yards_per_play",
        # Special teams
        "st_return_yards": "st_return_yards", "kr_avg": "kr_avg", "pr_avg": "pr_avg",
        "opp_st_return_yards": "opp_st_return_yards", "opp_kr_avg": "opp_kr_avg",
        # Defense
        "opp_total_yards": "opp_total_yards", "opp_avg_yards": "opp_avg_yards",
        "opp_yards_per_play": "opp_yards_per_play", "opp_touchdowns": "opp_touchdowns",
        "opp_rushing_yards": "opp_rushing_yards", "opp_avg_rushing": "opp_avg_rushing",
        "opp_kp_yards": "opp_kp_yards", "opp_kp_ypg": "opp_kp_ypg",
        "opp_kp_comp_pct": "opp_kp_comp_pct",
        # Turnovers
        "turnover_margin": "turnover_margin", "takeaways": "takeaways",
        "turnovers_lost": "turnovers_lost",
        # Penalties
        "fumbles": "fumbles", "penalties": "penalties", "penalty_yards": "penalty_yards",
        "opp_penalties": "opp_penalties",
        # Efficiency
        "epa": "epa", "avg_epa": "avg_epa",
        "avg_team_rating": "avg_team_rating", "avg_viper_eff": "avg_viper_eff",
        "delta_yards": "delta_yards",
        "est_ppo": "est_ppo", "est_ppd": "est_ppd", "est_pko": "est_pko", "est_pkd": "est_pkd",
        "bonus_possessions": "bonus_possessions",
    }
    # Any column header can sort the whole list; lower is better columns
    # start low to high unless the reader flips them.
    sample = all_teams[0] if all_teams else {}
    if sort in valid_sorts:
        sort_key = valid_sorts[sort]
    elif sort in sample and isinstance(sample.get(sort), (int, float, str)):
        sort_key = sort
    else:
        sort = sort_key = "total_yards"
    if dir not in ("asc", "desc"):
        text_col = isinstance(sample.get(sort_key), str)
        dir = "asc" if (sort_key in _LOWER_IS_BETTER or text_col) else "desc"
    if q.strip():
        teams = [t for t in teams if q.strip().lower() in str(t.get("team", "")).lower()]
    teams = _sort_rows(teams, sort_key, desc=(dir == "desc"))

    conferences = sorted(season.conferences.keys())

    benchmarks = _compute_benchmarks(teams, [
        "epa", "avg_epa", "avg_team_rating", "avg_viper_eff",
        "yards_per_play", "total_yards", "avg_yards",
    ])

    page_rows, pager = _paginate(teams, request)

    return templates.TemplateResponse("college/team_stats.html", _ctx(
        request, section="college", session_id=session_id,
        teams=page_rows, pager=pager, sort=sort, dir=dir, cat=cat, q=q.strip(),
        conference=conference, independents=independents,
        conferences=conferences,
        season_name=getattr(season, "name", "Season"),
        benchmarks=benchmarks,
    ))


@router.get("/college/{session_id}/injuries", response_class=HTMLResponse)
def college_injuries(request: Request, session_id: str, conference: str = "", show: str = "", q: str = ""):
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)

    tracker = sess.get("injury_tracker")
    current_week = season.get_last_completed_week()

    # Build injury data grouped by conference → team
    conferences = {}  # {conf_name: {team_name: [injury_dicts]}}
    summary = {"active": 0, "dtd": 0, "out": 0, "season_ending": 0, "season_total": 0}

    for conf_name in sorted(season.conferences.keys()):
        conferences[conf_name] = {}
        for team_name in sorted(season.conferences[conf_name]):
            team_injuries = []
            if tracker:
                active = tracker.get_active_injuries(team_name, current_week)
                for inj in active:
                    d = inj.to_dict()
                    team_injuries.append(d)
                    summary["active"] += 1
                    if inj.is_season_ending:
                        summary["season_ending"] += 1
                    elif inj.is_day_to_day:
                        summary["dtd"] += 1
                    else:
                        summary["out"] += 1
            conferences[conf_name][team_name] = team_injuries

    if tracker:
        summary["season_total"] = len(tracker.season_log)

    # One row per team, in conference then team order; filter, then page
    # through 25 teams at a time (each team holds its own injury table).
    team_rows = [{"conference": c, "team": t, "injuries": inj}
                 for c, ts in conferences.items() for t, inj in ts.items()]
    if conference:
        team_rows = [r for r in team_rows if r["conference"] == conference]
    if show != "all":
        team_rows = [r for r in team_rows if r["injuries"]]
    if q.strip():
        team_rows = [r for r in team_rows if q.strip().lower() in r["team"].lower()]
    # Eight teams a page. Twenty-five made the report about thirteen screens tall.
    page_rows, pager = _paginate(team_rows, request, per_page=8)

    return templates.TemplateResponse("college/injuries.html", _ctx(
        request, section="college", session_id=session_id,
        conferences=conferences, conference_names=sorted(conferences), conference=conference,
        show=("all" if show == "all" else ""), q=q.strip(), team_rows=page_rows, pager=pager,
        summary=summary,
        current_week=current_week,
        season_name=getattr(season, "name", "Season"),
    ))


# How a bracket shortens a name that will not fit its box, in the order a
# printed tournament bracket does it: "Mississippi State" becomes "Miss. St.",
# "West Virginia" becomes "W. Virginia". One change at a time, stopping as
# soon as the name fits. A name that still does not fit uses the school's
# abbreviation. The full name stays in the tooltip and for screen readers.
_BRACKET_SHORT = [
    ("State", "St."), ("Northwest", "NW"), ("Northeast", "NE"), ("Southwest", "SW"), ("Southeast", "SE"),
    ("Northern", "N."), ("Southern", "S."), ("Western", "W."), ("Eastern", "E."),
    ("North", "N."), ("South", "S."), ("West", "W."), ("East", "E."), ("Coastal", "C."),
    ("Mississippi", "Miss."), ("Tennessee", "Tenn."), ("Oklahoma", "Okla."), ("Michigan", "Mich."),
    ("Washington", "Wash."), ("Wisconsin", "Wis."), ("Louisiana", "La."), ("Kentucky", "Ky."),
    ("Illinois", "Ill."), ("Colorado", "Colo."), ("Florida", "Fla."), ("Virginia", "Va."),
    ("Carolina", "Caro."), ("Central", "Cent."), ("Valley", "Val."), ("International", "Intl."),
    ("University", "U."), ("College", "Coll."),
]


def _bracket_name(name, max_chars, abbr=""):
    name = str(name or "")
    if len(name) <= max_chars:
        return name
    words = name.replace("-", " - ").split()
    for long, short in _BRACKET_SHORT:
        for i, w in enumerate(words):
            # A compass word is only shortened in front of another word:
            # "West Virginia", never a school called "Northwest".
            if w == long and (len(words) > 1) and not (short.endswith(".") and len(short) == 2 and i == len(words) - 1):
                words[i] = short
                out = " ".join(words).replace(" - ", "-")
                if len(out) <= max_chars:
                    return out
    out = " ".join(words).replace(" - ", "-")
    if len(out) <= max_chars:
        return out
    return abbr or out


def _selection_view(season, field):
    """What the Playoffs page shows about how the field is picked: the rules
    in force, and every part of the score for the teams in and just out."""
    from engine.season import SELECTION_PARTS, SELECTION_DEFAULTS
    rules = season.selection_rules()
    in_field = {}
    for i, row in enumerate(field or []):
        name = row.get("team_name") or row.get("team") or row.get("name")
        if name:
            in_field[name] = {"seed": row.get("seed") or i + 1, "bid": row.get("bid_type") or ""}
    size = len(in_field) or int(getattr(season, "_playoff_size", 0) or 0) or 24
    rows = []
    for rank, (name, _pi, _qw) in enumerate(season.get_all_power_rankings()[:size + 10], 1):
        parts = season.power_breakdown(name)
        rec = season.standings.get(name)
        if not parts or not rec:
            continue
        ties = getattr(rec, "ties", 0) or 0
        rows.append({"rank": rank, "team": name,
                     "record": f"{rec.wins}-{rec.losses}" + (f"-{ties}" if ties else ""),
                     "conference": season.team_conferences.get(name, ""),
                     "parts": parts, "placed": in_field.get(name)})
    return {"rules": rules, "parts": SELECTION_PARTS, "defaults": SELECTION_DEFAULTS, "rows": rows,
            "changed": any(rules[k] != SELECTION_DEFAULTS[k] for k in SELECTION_DEFAULTS),
            "final": bool(getattr(season, "_postseason_announced", False)),
            "conferences": len(getattr(season, "conferences", {}) or {}), "size": size,
            "total": sum(rules[k] for k, _, _ in SELECTION_PARTS)}


@router.post("/college/{session_id}/playoffs/selection")
async def college_selection_rules(request: Request, session_id: str):
    """Change how this season ranks teams and fills its playoff. Refused once
    the field has been announced: a field that is set stays set."""
    from starlette.responses import RedirectResponse
    from engine.season import SELECTION_PARTS
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)
    back = f"/stats/college/{session_id}/playoffs?view=picked"
    if getattr(season, "_postseason_announced", False):
        return RedirectResponse(back + "&note=final", status_code=303)
    form = await request.form()
    if form.get("reset"):
        season.selection = {}
    else:
        chosen = {}
        for key, _label, _what in SELECTION_PARTS:
            try:
                chosen[key] = max(0.0, min(100.0, float(form.get(key) or 0)))
            except ValueError:
                return RedirectResponse(back + "&note=number", status_code=303)
        raw = str(form.get("auto_bids") or "").strip()
        try:
            chosen["auto_bids"] = None if raw == "" else max(0, min(64, int(raw)))
        except ValueError:
            return RedirectResponse(back + "&note=number", status_code=303)
        season.selection = chosen
    # A field worked out ahead of time under the old rules is dropped, so
    # the next look picks it under the new ones.
    season._playoff_field = []
    _save_session(session_id)
    return RedirectResponse(back + "&note=saved", status_code=303)


def _playoff_tree(sorted_rounds, seed_map, round_labels, session_id, abbrs=None):
    """The bracket the way a bracket is drawn: early rounds on both edges,
    working in to the two semifinals side by side, with the championship
    above them in the middle. Cards and the lines between them share one
    set of coordinates, worked out here.

    The engine does not pair winners in a fixed order (a bye seed meets the
    lowest winner), so each game's feeders are found by following its two
    teams back a round. That needs the final to be set. Before then this
    returns None and the page lists the rounds in columns."""
    abbrs = abbrs or {}
    rounds = [list(games) for _, games in (sorted_rounds or [])]
    weeks = [wk for wk, _ in (sorted_rounds or [])]
    if len(rounds) < 2 or len(rounds[-1]) != 1:
        return None
    final = rounds[-1][0]
    if not final.get("home_team") or not final.get("away_team"):
        return None
    depth = len(rounds) - 1                      # rounds before the final

    def feeder(team, r):
        if r < 0:
            return None
        return next((g for g in rounds[r] if team in (g.get("home_team"), g.get("away_team"))), None)

    placed, joins = [], []

    def place(game, r, pos, side):
        placed.append((game, r, pos, side))
        for k, team in enumerate((game.get("home_team"), game.get("away_team"))):
            child = feeder(team, r - 1)
            if child is not None:                # none means the team had a bye
                joins.append(((r - 1, pos * 2 + k, side), (r, pos, side)))
                place(child, r - 1, pos * 2 + k, side)

    for side, team in (("L", final["home_team"]), ("R", final["away_team"])):
        semi = feeder(team, depth - 1)
        if semi is None:
            return None
        place(semi, depth - 1, 0, side)

    # The final sits above the two semifinals, not in a column of its own,
    # so a 24 or 32 team bracket is eight columns wide and not nine. That
    # width goes to the names.
    cols, gut, card_h, unit = 2 * depth, 14, 56, 68
    card_w = max(136, min(210, (1296 - (cols - 1) * gut) // cols))
    tight = card_w < 160                         # smaller type in a big bracket
    leaves = 2 ** (depth - 1)
    top = max(44, 196 - leaves * unit // 2)      # room above the semifinals for the final
    mid_y = top + leaves * unit / 2
    final_y = mid_y - 100
    height = max(top + leaves * unit, mid_y + 64)

    def spot(r, pos, side):
        col = r if side == "L" else cols - 1 - r
        return col * (card_w + gut), top + (pos + 0.5) * (2 ** r) * unit

    def num(v):
        return "" if v is None else "%g" % v

    every = [g for g, *_ in placed] + [final]
    score_chars = max([len(num(g.get(k))) for g in every for k in ("home_score", "away_score")] + [2])
    # Measured in a browser: a letter of a long name averages 6.7 px at the
    # small size and 7.8 at the larger, a figure 6.6 and 7.7.
    letter, digit = (6.7, 6.6) if tight else (7.8, 7.7)
    # The box, less its border, the color edge, the seed, the two gaps, the
    # padding and the score.
    name_px = card_w - 2 - 4 - 18 - 12 - 5 - score_chars * digit
    max_chars = max(6, int(name_px / letter))

    def card(game, x, y, label, is_final=False):
        done = bool(game.get("completed"))
        hs, aw = game.get("home_score"), game.get("away_score")
        teams = []
        for name, mine, theirs in ((game.get("home_team"), hs, aw), (game.get("away_team"), aw, hs)):
            try:
                color = (_team_colors(name) or ["#8a8f98"])[0]
            except Exception:
                color = "#8a8f98"
            teams.append({"name": name, "short": _bracket_name(name, max_chars, abbrs.get(name, "")),
                          "seed": seed_map.get(name, ""), "color": color,
                          "score": num(mine) if done else "",
                          "won": done and mine is not None and theirs is not None and mine > theirs})
        said = f"{label}: " + (", ".join(f"{t['name']} {t['score']}" for t in teams) if done
                               else " against ".join(t["name"] for t in teams))
        return {"x": round(x), "y": round(y - card_h / 2), "teams": teams, "done": done, "final": is_final,
                "label": said,
                "href": (f"/stats/college/{session_id}/game/{game.get('week')}/{game.get('week_game_idx', 0)}"
                         if done else "")}

    def short_label(wk):
        return str(round_labels.get(wk, "Round")).replace("National ", "")

    cards = []
    for game, r, pos, side in placed:
        x, y = spot(r, pos, side)
        cards.append(card(game, x, y, round_labels.get(weeks[r], "Round")))
    left_semi_x, right_semi_x = spot(depth - 1, 0, "L")[0], spot(depth - 1, 0, "R")[0]
    fx = (left_semi_x + card_w + right_semi_x) / 2 - card_w / 2
    cards.append(card(final, fx, final_y, round_labels.get(weeks[-1], "Championship"), True))

    paths = []
    for child, parent in joins:
        (x1, y1), (x2, y2) = spot(*child), spot(*parent)
        if child[2] == "L":
            x1 += card_w
        else:
            x2 += card_w
        paths.append(f"M{x1:.0f} {y1:.0f}H{(x1 + x2) / 2:.0f}V{y2:.0f}H{x2:.0f}")
    # Each semifinal rises to the final above it.
    paths.append(f"M{left_semi_x + card_w / 2:.0f} {mid_y - card_h / 2:.0f}V{final_y:.0f}H{fx:.0f}")
    paths.append(f"M{right_semi_x + card_w / 2:.0f} {mid_y - card_h / 2:.0f}V{final_y:.0f}H{fx + card_w:.0f}")

    labels = []
    for r in range(depth - 1):
        text = short_label(weeks[r])
        labels.append({"x": spot(r, 0, "L")[0], "y": 0, "w": card_w, "text": text})
        labels.append({"x": spot(r, 0, "R")[0], "y": 0, "w": card_w, "text": text})
    mid_w = right_semi_x + card_w - left_semi_x
    labels.append({"x": left_semi_x, "y": 0, "w": mid_w, "text": round_labels.get(weeks[-1], "Championship")})
    labels.append({"x": left_semi_x, "y": round(mid_y + card_h / 2 + 10), "w": mid_w,
                   "text": round_labels.get(weeks[depth - 1], "Semifinals")})
    return {"cards": cards, "paths": paths, "labels": labels, "card_w": card_w, "tight": tight,
            "champ": {"x": left_semi_x, "y": round(final_y - card_h / 2 - 30), "w": mid_w},
            "width": cols * card_w + (cols - 1) * gut, "height": round(height)}


@router.get("/college/{session_id}/playoffs", response_class=HTMLResponse)
def college_playoffs(request: Request, session_id: str):
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)

    # Round labels by week number
    round_labels = {
        995: "Play-In Round",
        996: "First Round",
        997: "Octofinals",
        998: "Quarterfinals",
        999: "National Semifinals",
        1000: "National Championship",
    }

    # Build bracket rounds
    bracket = season.playoff_bracket or []
    rounds = {}
    week_counters = {}
    for g in bracket:
        sg = api["serialize_game"](g, include_full_result=False)
        wk = sg.get("week", 0)
        idx = week_counters.get(wk, 0)
        sg["week_game_idx"] = idx
        week_counters[wk] = idx + 1
        rounds.setdefault(wk, []).append(sg)

    # Determine total teams for label resolution
    total_teams = 0
    if bracket:
        first_wk = min(g.week for g in bracket)
        first_round = [g for g in bracket if g.week == first_wk]
        total_teams = len(first_round) * 2
        # Check for byes (teams that appear later but not in first round)
        all_teams = set()
        for g in bracket:
            all_teams.add(g.home_team)
            all_teams.add(g.away_team)
        total_teams = max(total_teams, len(all_teams))

    # Use stored playoff seeds if available, otherwise derive from first-round order
    seed_map = getattr(season, 'playoff_seeds', None) or {}
    if not seed_map and bracket:
        first_wk = min(g.week for g in bracket)
        seed_counter = 1
        for g in sorted(bracket, key=lambda x: x.week):
            if g.week == first_wk:
                if g.home_team not in seed_map:
                    seed_map[g.home_team] = seed_counter
                    seed_counter += 1
                if g.away_team not in seed_map:
                    seed_map[g.away_team] = seed_counter
                    seed_counter += 1
        for g in sorted(bracket, key=lambda x: x.week):
            for t in [g.home_team, g.away_team]:
                if t not in seed_map:
                    seed_map[t] = seed_counter
                    seed_counter += 1

    field = season.postseason_field()
    if field:
        total_teams = len(field)
        # Use the announced seeds to show the entire bracket before it is
        # played. Only known games belong to the engine's game list.
        seeds = [t["team_name"] for t in field]
        for planned in season._build_bracket_matchups(seeds, len(seeds)):
            wk = planned["week"]
            round_labels[wk] = planned["round_label"]
            if wk not in rounds:
                rounds[wk] = [
                    {"week": wk, "home_team": m["home_team"],
                     "away_team": m["away_team"], "completed": False,
                     "home_score": None, "away_score": None,
                     "placeholder": True}
                    for m in planned["matchups"]
                ]
    sorted_rounds = sorted(rounds.items())

    # Bowl games
    bowls = []
    for bg in (season.bowl_games or []):
        sg = api["serialize_game"](bg.game, include_full_result=False)
        bowls.append({
            "name": bg.name,
            "tier": bg.tier,
            "tier_label": {1: "Premier", 2: "Major", 3: "Standard"}.get(bg.tier, ""),
            "game": sg,
        })

    picked = _selection_view(season, field)
    abbrs = {n: (_team_chip(n, season) or {}).get("abbr", "") for n in seed_map}
    tree = _playoff_tree(sorted_rounds, seed_map, round_labels, session_id, abbrs)
    return templates.TemplateResponse("college/playoffs.html", _ctx(
        request, section="college", session_id=session_id,
        rounds=sorted_rounds, round_labels=round_labels,
        seed_map=seed_map, champion=season.champion,
        bowls=bowls, total_teams=total_teams,
        has_playoff=bool(sorted_rounds), tree=tree, picked=picked,
        playoff_field=field,
        field_announced=bool(getattr(season, "_postseason_announced", False)),
        has_bowls=bool(season.bowl_games),
        phase=sess.get("phase", ""),
        season_name=getattr(season, "name", "Season"),
    ))


@router.get("/college/{session_id}/bracketology", response_class=HTMLResponse)
def college_bracketology(request: Request, session_id: str):
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)

    if getattr(season, "_postseason_announced", False):
        return RedirectResponse(f"/stats/college/{session_id}/playoffs", status_code=303)
    playoff_size = sess.get("config", {}).get("playoff_size", 8)
    bracketology = season.get_bracketology(playoff_size)

    return templates.TemplateResponse("college/bracketology.html", _ctx(
        request, section="college", session_id=session_id,
        field=bracketology["field"],
        bracket=bracketology["bracket"],
        bubble_in=bracketology["bubble_in"],
        bubble_out=bracketology["bubble_out"],
        num_teams=bracketology["num_teams"],
        season_name=getattr(season, "name", "Season"),
        phase=sess.get("phase", ""),
    ))


@router.get("/college/{session_id}/awards", response_class=HTMLResponse)
def college_awards(request: Request, session_id: str):
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)

    honors = _cached_season_awards(sess)
    awards = honors.to_dict() if honors is not None else {}

    # Weekly awards (player/coach of the week)
    weekly_awards = getattr(season, 'weekly_awards', []) or []

    return templates.TemplateResponse("college/awards.html", _ctx(
        request, section="college", session_id=session_id,
        awards=awards,
        weekly_awards=weekly_awards,
        season_name=getattr(season, "name", "Season"),
    ))


# ── DRAFTYQUEENZ ─────────────────────────────────────────────────────────

_DQ_SLOTS = [("VP", "Viper"), ("BALL1", "Ball carrier 1"), ("BALL2", "Ball carrier 2"), ("KP", "Keeper"), ("FLEX", "Flex")]


def _dq_board(session_id, sess, season, pos):
    """This week's betting board and fantasy contest for the DQ page."""
    from api.main import dq_get_odds, dq_get_roster, dq_fantasy_pool
    mgr = sess.get("dq_manager")
    open_weeks = sorted({g.week for g in season.schedule if not g.completed})
    week = open_weeks[0] if open_weeks else None
    contest = mgr.weekly_contests.get(week) if (mgr and week) else None
    board = {"week": week, "started": contest is not None, "bankroll": mgr.bankroll.balance if mgr else 0,
             "slots": _DQ_SLOTS, "pos": pos,
             "to_settle": sorted(w for w, c in mgr.weekly_contests.items()
                                 if not c.resolved and (week is None or w < week)) if mgr else []}
    if contest is not None:
        board["odds"] = dq_get_odds(session_id, week)["odds"]
        board["contest"] = contest.to_dict()
        board["resolved"] = contest.resolved
        roster = dq_get_roster(session_id, week)
        board["fantasy"] = roster
        if roster.get("entered"):
            pool = dq_fantasy_pool(session_id, week)
            full = pool.get("pool", [])
            board["positions"] = sorted({(p["position"], p["position_name"]) for p in full})
            board["pool"] = sorted((p for p in full if not pos or p["position"] == pos),
                                   key=lambda p: -(p.get("projected") or 0))[:80]
            board["salary_cap"] = pool.get("salary_cap")
    return board


@router.post("/college/{session_id}/dq/slip")
async def dq_slip(request: Request, session_id: str):
    """Place every bet picked on the board, either as singles or as one parlay."""
    from urllib.parse import quote
    from starlette.responses import RedirectResponse
    from api.main import dq_place_pick, dq_place_parlay, DQPickRequest, DQParlayRequest, DQParlayLeg
    form = await request.form()
    back = f"/stats/college/{session_id}/draftyqueenz/classic"
    week = _form_int(form, "week", 0)
    stake = _form_int(form, "stake", 0)
    picks = []
    for k, v in form.multi_items():
        if k.startswith("bet_") and v:
            typ, idx, sel = v.split("|", 2)
            picks.append((typ, int(idx), sel))
    if not picks:
        return RedirectResponse(back + "?err=" + quote("Pick at least one bet"), status_code=303)
    try:
        if form.get("as") == "parlay":
            dq_place_parlay(session_id, week, DQParlayRequest(
                legs=[DQParlayLeg(pick_type=t, game_idx=i, selection=s) for t, i, s in picks], amount=stake))
            msg = f"{len(picks)} leg parlay placed"
        else:
            for t, i, sel in picks:
                dq_place_pick(session_id, week, DQPickRequest(pick_type=t, game_idx=i, selection=sel, amount=stake))
            msg = f"{len(picks)} bet{'s' if len(picks) != 1 else ''} placed"
    except HTTPException as e:
        return RedirectResponse(back + "?err=" + quote(str(e.detail)), status_code=303)
    return RedirectResponse(back + "?ok=" + quote(msg), status_code=303)


@router.get("/college/{session_id}/draftyqueenz/classic", response_class=HTMLResponse)
def college_draftyqueenz_classic(request: Request, session_id: str):
    api = _get_api()
    sess = api["get_session"](session_id)

    dq_mgr = sess.get("dq_manager")
    if not dq_mgr:
        raise HTTPException(404, "DraftyQueenz not active in this session")

    summary = dq_mgr.season_summary()

    # Build pick history
    all_picks = []
    total_won = 0
    total_lost = 0
    for week_num in sorted(dq_mgr.weekly_contests.keys()):
        contest = dq_mgr.weekly_contests[week_num]
        for pick in contest.picks:
            d = pick.to_dict()
            d["week"] = week_num
            d["resolved"] = contest.resolved
            all_picks.append(d)
            if pick.result == "win":
                total_won += pick.payout
            elif pick.result == "loss":
                total_lost += pick.amount
        for parlay in contest.parlays:
            d = parlay.to_dict()
            d["week"] = week_num
            d["resolved"] = contest.resolved
            d["pick_type"] = "parlay"
            d["matchup"] = f"{len(parlay.legs)}-leg parlay"
            all_picks.append(d)
            if parlay.result == "win":
                total_won += parlay.payout
            elif parlay.result == "loss":
                total_lost += parlay.amount

    season = api["require_season"](sess)
    board = _dq_board(session_id, sess, season, request.query_params.get("pos") or "")

    return templates.TemplateResponse("college/draftyqueenz.html", _ctx(
        request, section="college", session_id=session_id,
        summary=summary,
        picks=all_picks,
        total_won=total_won,
        total_lost=total_lost,
        net=total_won - total_lost,
        has_dq=True,
        season_name=getattr(season, "name", "Season"),
        board=board,
    ))


# ── BISCUIT (the sportsbook, formerly DraftyQueenz) ───────────────────────────────────

#: Biscuit's names for playoff rounds, by schedule week (Title Case, the
#: book's voice); _ROUND_LABELS keeps the stats site's sentence case.
BK_ROUNDS = {995: "Play-In Round", 996: "First Round", 997: "Octofinals",
             998: "Quarterfinals", 999: "National Semifinals", 1000: "National Championship"}


def _bk_post_names(season) -> dict:
    """Each postseason game's name for the book: its bowl's name, or its
    playoff round. Keyed by the book's game key (week|home|away)."""
    from engine.dq_book import game_key
    out = {}
    for bg in (getattr(season, "bowl_games", None) or []):
        try:
            out[game_key(bg.game)] = bg.name
        except Exception:
            continue
    for g in (getattr(season, "playoff_bracket", None) or []):
        if g.week in BK_ROUNDS:
            out[game_key(g)] = BK_ROUNDS[g.week]
    return out


def _bk_week_title(week, games, names) -> str:
    """The board's heading: the round's name when every game shares one,
    Bowl Games when they are all bowls, else Postseason or Week N."""
    if not week or week < 900:
        return f"Week {week}" if week else "Season Complete"
    labels = {names.get(g["key"]) for g in games}
    if len(labels) == 1 and None not in labels:
        lab = labels.pop()
        return lab if lab in BK_ROUNDS.values() else "Bowl Games" if len(games) > 1 else lab
    if labels and None not in labels and not (labels & set(BK_ROUNDS.values())):
        return "Bowl Games"
    return BK_ROUNDS.get(week, "Postseason")


def _book_page(session_id, sess, season):
    """Settle what can be settled, then gather the board and the bets."""
    from engine import dq_account, dq_service
    try:
        dq_service.settle_session(session_id, sess, season)
    except Exception:
        _logger.debug("lazy settle failed", exc_info=True)
    week, board = dq_service.current_board(session_id, sess, season)
    return week, board, dq_account


def _book_markets(request, session_id, sess, season, acct):
    """Data for the Markets mode: the catalog, or one market's page."""
    from engine import dq_market, dq_service
    m = dq_service.markets(session_id, sess, season)
    week = dq_market.current_week(season)
    typ = request.query_params.get("type") or ""
    q = (request.query_params.get("q") or "").strip().lower()
    held = {}
    for pos in acct.positions(session_id, status="open"):
        held.setdefault(pos["contract"], []).append(pos)
    teams = _bk_teams(season)
    grp = request.query_params.get("grp") or ""
    if grp and grp not in dict(_bk_groups(teams)):
        grp = ""
    rows = []
    for cid, c in m["contracts"].items():
        if typ and c["type"] != typ:
            continue
        if grp and not _bk_in_group(teams, [c.get("team"), c.get("rival")], grp):
            continue
        if q and q not in c["question"].lower():
            continue
        p = dq_market.price_yes(c)
        hist = c["history"]
        prev = next((h["p"] for h in reversed(hist[:-1]) if h["by"] in ("Desk (AI)", "Listing")), hist[0]["p"])
        tail = hist[-24:]
        spark = ""
        if len(tail) > 1:
            lo = min(h["p"] for h in tail)
            span = max(0.02, max(h["p"] for h in tail) - lo)
            spark = " ".join(f"{i * 100 / (len(tail) - 1):.1f},{26 - (h['p'] - lo) / span * 22:.1f}"
                             for i, h in enumerate(tail))
        cs = dq_market.card_stats(c, week)
        rows.append({"id": cid, "question": c["question"], "type": c["type"], "team": c["team"],
                     "spark": spark, "volume": cs["volume_bucks"],
                     "yes": round(p * 100), "no": round((1 - p) * 100),
                     "change": round((p - prev) * 100), "model": round(c.get("model", 0) * 100),
                     "week_change": cs["week_change"], "desk_shift": cs["desk_shift"],
                     "edge": cs["edge"], "edge_side": cs["edge_side"], "sub": _bk_market_sub(c),
                     "resolved": c.get("resolved"), "held": held.get(cid, []), "trades": len(hist)})
    sort = request.query_params.get("sort") or "chance"
    if sort == "movers":
        rows.sort(key=lambda r: (r["resolved"] is not None, -abs(r["week_change"]), -r["yes"]))
    elif sort == "volume":
        rows.sort(key=lambda r: (r["resolved"] is not None, -r["volume"], -r["yes"]))
    elif sort == "rank":
        rows.sort(key=lambda r: (r["resolved"] is not None, (teams.get(r["team"]) or {}).get("rank") or 99,
                                 dq_market.TYPE_ORDER.get(r["type"], 9), -r["yes"]))
    else:
        sort = "chance"
        rows.sort(key=lambda r: (r["resolved"] is not None, dq_market.TYPE_ORDER.get(r["type"], 9), -r["yes"]))
    detail = None
    cid = request.query_params.get("market")
    if cid and cid in m["contracts"]:
        c = m["contracts"][cid]
        hist = c["history"]
        pts = ""
        # The chart's range: the whole season, or the last four weeks of trades.
        rng = "4" if request.query_params.get("range") == "4" else "all"
        shown = hist
        if rng == "4" and hist:
            last = hist[-1]["week"]
            shown = [h for h in hist if h["week"] >= last - 3] or hist
        # The chart fits the prices shown, with a little room, as market apps do.
        lo = max(0.0, min(h["p"] for h in shown) - 0.05) if shown else 0.0
        hi = min(1.0, max(h["p"] for h in shown) + 0.05) if shown else 1.0
        if len(shown) > 1:
            n = len(shown) - 1
            pts = " ".join(f"{i * 600 / n:.1f},{150 - (h['p'] - lo) / (hi - lo) * 140:.1f}"
                           for i, h in enumerate(shown))
        mine = []
        for pos in held.get(cid, []):
            pos["value"] = dq_market.sale_value(c, pos["side"], pos["shares"])
            pos["gain"] = pos["value"] - pos["cost"]
            pos["avg"] = pos["cost"] / max(1, pos["shares"])
            mine.append(pos)
        p = dq_market.price_yes(c)
        # What an order of each size pays a share on average, fee included:
        # the market maker's version of an order book.
        ladder = []
        if not c.get("resolved"):
            for size in (1_000, 10_000, 25_000):
                ladder.append({"shares": size,
                               "yes": dq_market.cost_to_buy(c, "yes", size) * (1 + dq_market.FEE) / size,
                               "no": dq_market.cost_to_buy(c, "no", size) * (1 + dq_market.FEE) / size})
        side = "no" if request.query_params.get("side") == "no" else "yes"
        detail = {"c": c, "yes": round(p * 100), "no": round((1 - p) * 100), "points": pts,
                  "range": rng, "ladder": ladder, "side": side, "lo": round(lo * 100), "hi": round(hi * 100),
                  # The dashed line: an even chance when the chart reaches it, else the middle.
                  "ref": 50 if lo < 0.5 < hi else round((lo + hi) * 50),
                  "ref_y": round(150 - (0.5 - lo) / (hi - lo) * 140, 1) if lo < 0.5 < hi else 80,
                  "volume": dq_market.card_stats(c, week)["volume_bucks"], "stats": dq_market.card_stats(c, week),
                  "sub": _bk_market_sub(c),
                  "closes": {"title": "after the national championship game",
                             "playoff": "when the playoff field is announced",
                             "conf": "when the regular season ends",
                             "wins": "when the line is reached or out of reach",
                             "program": "when the regular season ends (Coach of the Year: when the season's honors are announced)",
                             "h2h": "when the regular season ends",
                             "award": "when the season's honors are announced",
                             "special": "when the week's games are final"}[c["type"]],
                  "trades": list(reversed(hist[-40:])), "mine": mine, "model": round(c.get("model", 0) * 100),
                  "rule": _bk_market_rule(c)}
    # Open contracts in each tab, for the tab counts.
    counts = {}
    for c in m["contracts"].values():
        if not c.get("resolved"):
            counts[c["type"]] = counts.get(c["type"], 0) + 1
    pg = _bk_page(request, rows, BK_PAGE["markets"])
    picks = [tuple(x) for x in sess.get("dq_combo") or [] if x[0] in m["contracts"]]
    combo = {"picks": picks, "in": {cid: side for cid, side in picks}, "quote": None, "error": "",
             "limits": dq_market.combo_limits(), "max_legs": dq_market.COMBO_MAX,
             "legs": [{"id": cid, "side": side, "question": m["contracts"][cid]["question"],
                       "type": dq_market.TYPE_LABEL[m["contracts"][cid]["type"]]} for cid, side in picks]}
    if len(picks) >= dq_market.COMBO_MIN:
        try:
            combo["quote"] = dq_market.combo_quote(sess, picks)
        except ValueError as e:
            combo["error"] = str(e)
    for r in rows:
        r["rank"] = (teams.get(r["team"]) or {}).get("rank")
    return {"rows": pg["rows"], "pg": pg, "counts": counts, "combo": combo, "open_total": sum(counts.values()),
            "groups": _bk_groups(teams), "grp": grp,
            "type": typ, "sort": sort, "q": request.query_params.get("q") or "", "detail": detail,
            "types": dq_market.TYPE_LABEL, "fee": dq_market.FEE, "share": dq_market.SHARE,
            "order_limit": dq_market.order_limit(), "depth": dq_market.DEPTH}


#: Rows a page in Biscuit's long lists.
BK_PAGE = {"markets": 24, "pool": 25, "settled": 20}


def _bk_teams(season) -> dict:
    """Each team's poll rank (Top 25 only), conference and regular season
    record, so long lists can be grouped the way betting apps group them."""
    from engine import dq_market
    try:
        ranks = season._get_current_rankings() or {}
    except Exception:
        ranks = {}
    conf_of = dict(getattr(season, "team_conferences", {}) or {})
    for conf, members in (getattr(season, "conferences", {}) or {}).items():
        for t in members or []:
            conf_of.setdefault(t, conf)
    recs = dq_market.regular_records(season)
    out = {}
    for t in set(conf_of) | set(recs) | set(ranks):
        r = recs.get(t) or {"w": 0, "l": 0, "t": 0}
        rank = ranks.get(t)
        out[t] = {"rank": rank if rank and rank <= 25 else None, "conf": conf_of.get(t, ""),
                  "rec": f"{r['w']}-{r['l']}" + (f"-{r['t']}" if r["t"] else "")}
    return out


def _bk_groups(teams: dict) -> list:
    """The group chips: Top 25 when a poll ranks teams, then each conference."""
    out = []
    if any(v["rank"] for v in teams.values()):
        out.append(("top25", "Top 25"))
    out += [(c, c) for c in sorted({v["conf"] for v in teams.values() if v["conf"]})]
    return out


def _bk_in_group(teams: dict, names, grp: str) -> bool:
    if not grp:
        return True
    names = [n for n in names if n]
    if grp == "top25":
        return any((teams.get(n) or {}).get("rank") for n in names)
    return any((teams.get(n) or {}).get("conf") == grp for n in names)


def _bk_page(request, items: list, per: int) -> dict:
    """One page of a long list: the rows, the page number and the count."""
    try:
        page = int(request.query_params.get("page") or 1)
    except ValueError:
        page = 1
    pages = max(1, -(-len(items) // per))
    page = min(max(1, page), pages)
    return {"rows": items[(page - 1) * per: page * per], "page": page, "pages": pages, "total": len(items)}


def _bk_market_sub(c: dict) -> str:
    """The short line under a market's question: its line or its award."""
    from engine import dq_market
    if c["type"] == "wins":
        return f"Over/Under {int(c['id'].split('|')[2]) - 0.5:g} Wins"
    if c["type"] == "program":
        kind = c["id"].split("|")[1]
        return {"top5": "Final Regular Season Poll • Top 5", "top10": "Final Regular Season Poll • Top 10",
                "unbeaten": "Regular Season • No Losses", "coy": f"Coach of the Year • {c['team']}"}[kind]
    if c["type"] == "h2h":
        kind, a, b = c["id"].split("|")[1:4]
        return f"{'Better Record' if kind == 'rec' else 'Higher Final Poll Rank'} • {a} vs {b}"
    if c["type"] == "award":
        aw = c["id"].split("|")[1]
        # "Best Zeroback" says what it is; the named trophies need their meaning.
        return c["team"] if aw.startswith("Best ") else f"{dq_market.AWARDS.get(aw, '')} • {c['team']}"
    return ""


def _bk_market_rule(c: dict) -> str:
    parts = c["id"].split("|")
    return {"title": "Resolves Yes if this team wins the national championship game.",
            "playoff": "Resolves Yes if this team is in the playoff field when the field is announced.",
            "conf": "Resolves Yes if this team finishes first in its conference standings "
                    "(best conference record, then overall) when the regular season ends.",
            "wins": f"Resolves Yes once this team has {parts[2] if len(parts) > 2 else ''} regular season wins, "
                    "and No once it can't get there. Postseason games don't count.",
            "award": "Resolves Yes if this player wins this award when the season's honors are announced. "
                     "Same player, same team.",
            "program": {"top5": "Resolves on the last poll of the regular season: Yes if this team is ranked 1 to 5. "
                                "With no poll, the ranking by record decides.",
                        "top10": "Resolves on the last poll of the regular season: Yes if this team is ranked 1 to 10. "
                                 "With no poll, the ranking by record decides.",
                        "unbeaten": "Resolves No at this team's first regular season loss, and Yes if it finishes the "
                                    "regular season without one. A tie is not a loss. Postseason games don't count.",
                        "coy": "Resolves on the season's honors: Yes if this program's head coach is named Coach of "
                               "the Year."}.get(parts[1] if len(parts) > 1 else "", ""),
            "h2h": ("Better regular season record, settled from the schedule's final scores. Ties break in order: "
                    "win percentage (a tie counts half), then head to head result, then point differential, then "
                    "points scored. Level on all four resolves No. Postseason games don't count.")
                   if len(parts) > 1 and parts[1] == "rec" else
                   ("Higher rank in the last poll of the regular season (unranked is below every ranked team). "
                    "Both unranked: the better record rule decides (win percentage, head to head, point "
                    "differential, points scored; level resolves No)."),
            "special": "Resolves when every game of the week is final. Top 5 means the poll when the market listed. "
                       "Discounts count both teams in every game."}[c["type"]]


#: The short names fantasy apps use for positions and lineup slots.
_BK_POS = {"Zeroback": "ZB", "Viper": "VPR", "Halfback": "HB", "Wingback": "WB", "Slotback": "SB",
           "Upback": "UB", "Split End": "SE", "Wide Monitor": "WM", "Rover": "RV", "Keeper": "K",
           "Defensive Line": "DL"}
_BK_SLOT = {"ZB": "ZB", "VP": "VPR", "FL1": "FL", "FL2": "FL", "END": "UB/SE", "FLEX": "FLEX",
            "D1": "DEF", "D2": "DEF"}


#: Ways to sort the player pool, with their labels.
_BK_POOL_SORTS = {"proj": "Projection", "value": "Value", "fppg": "FPPG",
                  "sal_hi": "Salary, high", "sal_lo": "Salary, low"}


def _bk_gdesc(e, sess=None) -> dict:
    """A title and short detail for a Pick 'em or pool entry. Open pool
    entries read their picks and roster from the season, where they live."""
    from engine import dq_games
    d = dq_games.describe(e)
    if e["status"] == "open" and sess is not None:
        if e["contest"] == "survivor":
            pool = dq_games.survivor_pool(sess) or {}
            picks = (pool.get("you") or {}).get("picks") or {}
            d["items"] = [f"Week {w}: {t}" for w, t in sorted(picks.items(), key=lambda x: int(x[0]))] or ["No pick yet"]
        elif e["contest"] == "bestball":
            lg = dq_games.bestball(sess) or {}
            mine = (lg.get("rosters") or {}).get("You") or []
            d["items"] = ([f"Draft in progress, {len(mine)} of {dq_games.BESTBALL_ROUNDS} drafted"]
                          if len(mine) < dq_games.BESTBALL_ROUNDS else [p["name"] for p in mine])
        elif e["contest"] == "bracket":
            d["items"] = [f"Champion pick: {e['lineup'].get('champion')}"]
    return d


def _bk_fx_mine(st, acct, session_id) -> dict:
    """My Contests: live entries and results, each with the top of its standings."""
    from engine import dq_fantasy
    mine = [e for e in acct.entries(session_id) if e["contest"] not in acct.GAME_NAMES]
    past = [e for e in mine if e["status"] == "settled"]
    pending = [e for e in mine if e["status"] == "open"]
    for e in mine:
        c = st["contests"].get(str(e["week"]), {}).get(e["contest"]) or {}
        stand = c.get("standings") or []
        e["top"] = stand[:5]
        e["you_shown"] = any(r["name"] == "You" for r in stand[:5])
        e["first"] = stand[0]["points"] if stand else None
        pays = dq_fantasy.payouts(e["fee"], c.get("size") or 1, e["contest"]) if c else []
        e["paid_places"] = len(pays)
        e["cash_line"] = (stand[len(pays) - 1]["points"] if len(stand) >= len(pays) and pays else None)
        e["proj"] = round(sum(p.get("proj") or 0 for p in e["lineup"]), 1)
    last_standings = None
    if past:
        wk = st["contests"].get(str(past[0]["week"]), {}).get(past[0]["contest"])
        last_standings = (wk or {}).get("standings")
    return {"past": past, "pending": pending, "last_standings": last_standings,
            "totals": {"entries": len(past), "fees": sum(e["fee"] for e in past),
                       "paid": sum(e["payout"] for e in past),
                       "cashed": sum(1 for e in past if e["payout"] > 0)},
            "contest_names": {k: n for k, n, _, _ in dq_fantasy.CONTESTS}, "pos_ab": _BK_POS, "slot_ab": _BK_SLOT,
            "payouts": {}}


def _book_fantasy(request, session_id, sess, season, acct, week):
    from engine import dq_fantasy, dq_service
    st = dq_fantasy.state(sess)
    dq_fantasy.learn(st, [g for g in dq_service.all_games(season) if g.completed])
    fweek, games = dq_service.fantasy_week(sess, season)
    if fweek is None:
        return dict(_bk_fx_mine(st, acct, session_id), week=None, fview="mine")
    players = dq_fantasy.pool(sess, season, games)
    contests = dq_fantasy.contest_field(sess, fweek, players, zlib_seed(session_id))
    draft = st["draft"].get(str(fweek), {})
    pos = request.query_params.get("pos") or ""
    q = (request.query_params.get("q") or "").strip().lower()
    teams = _bk_teams(season)
    grp = request.query_params.get("grp") or ""
    if grp and grp not in dict(_bk_groups(teams)):
        grp = ""
    open_list = [s_ for s_, _, _ in dq_fantasy.SLOTS if s_ not in draft]
    slot = request.query_params.get("slot") or ""
    if slot not in open_list:
        slot = ""
    # "Fits" keeps only players who fit an open slot with the money left.
    # It starts on once a lineup is part built.
    fit = request.query_params.get("fit")
    fit = (fit == "1") if fit in ("0", "1") else bool(draft) and bool(open_list)
    sort = request.query_params.get("sort") or "proj"
    if sort not in _BK_POOL_SORTS:
        sort = "proj"
    players = [p for p in players if _bk_in_group(teams, [p["team"]], grp)]
    shown = [p for p in players if (not pos or p["pos"] == pos) and (not q or q in p["name"].lower()
                                                                    or q in p["team"].lower())]
    left = max(0, len(open_list) - 1)
    if slot:
        shown = [p for p in shown if dq_fantasy.fits(draft, slot, p, left)]
    elif fit and open_list:
        shown = [p for p in shown if any(dq_fantasy.fits(draft, s_, p, left) for s_ in open_list)]
    in_lineup = {p["pid"] for p in draft.values()}
    shown = [p for p in shown if p["pid"] not in in_lineup] if (slot or fit) else shown
    # How many of the Main slate's AI managers drafted each player.
    field = (contests.get("main") or {}).get("ai") or []
    picked = {}
    for m in field:
        for pid in m["lineup"].values():
            picked[pid] = picked.get(pid, 0) + 1
    for p in shown:
        p["drafted"] = round(100 * picked.get(p["pid"], 0) / max(1, len(field)))
        p["value"] = round(p["proj"] / (p["salary"] / 1000), 2)
        _, home, away = p["game"].split("|", 2)
        p["away_ab"], p["home_ab"] = _bk_mark(away)["mono"], _bk_mark(home)["mono"]
        p["is_home"] = p["team"] == home
        p["pos_ab"] = _BK_POS.get(p["pos"], p["pos"])
    keyf = {"proj": lambda p: -p["proj"], "value": lambda p: -p["value"], "sal_hi": lambda p: -p["salary"],
            "sal_lo": lambda p: p["salary"], "fppg": lambda p: -(p["avg"] or 0)}[sort]
    shown.sort(key=keyf)
    open_slots = len(dq_fantasy.SLOTS) - len(draft)
    entered = {e["contest"] for e in acct.entries(session_id, week=fweek)}
    my = _bk_fx_mine(st, acct, session_id)
    past, pending, last_standings = my["past"], my["pending"], my["last_standings"]
    fview = request.query_params.get("fx") or "lobby"
    if fview not in ("lobby", "mine"):
        fview = "lobby"
    return {"week": fweek, "slots": dq_fantasy.SLOTS, "draft": draft, "cap": dq_fantasy.CAP,
            "spent": dq_fantasy.salary(draft), "open_slots": open_slots, "pool": (pool_pg := _bk_page(request, shown, BK_PAGE["pool"]))["rows"], "pool_pg": pool_pg,
            "pool_total": len(shown),
            "positions": dq_fantasy.SCORING_POSITIONS, "pos": pos, "groups": _bk_groups(teams), "grp": grp, "pos_ab": _BK_POS, "slot_ab": _BK_SLOT, "q": request.query_params.get("q") or "",
            "in_lineup": in_lineup, "contests": list(contests.values()), "entered": entered,
            "payouts": {c["key"]: dq_fantasy.payouts(c["fee"], c["size"], c["key"]) for c in contests.values()},
            "scoring": dq_fantasy.SCORING, "legend": dq_fantasy.LEGEND, "sharp": dq_fantasy.SHARP, "contest_names": {k: n for k, n, _, _ in dq_fantasy.CONTESTS}, "past": past, "last_standings": last_standings,
            "pending": pending, "fview": fview, "slot": slot, "fit": fit, "sort": sort, "sorts": _BK_POOL_SORTS,
            "open_list": open_list, "min_salary": dq_fantasy.MIN_SALARY,
            "max_for_slot": (dq_fantasy.CAP - dq_fantasy.salary(draft) - left * dq_fantasy.MIN_SALARY) if open_list else 0,
            "totals": my["totals"]}


def _bk_sim(session_id, sess, season):
    """The sim button in Biscuit's top bar: the next step for the season's
    phase, so you can play the next week without leaving Biscuit. None when
    there is nothing to play; running when a sim is under way."""
    from api import sim_jobs
    job = sim_jobs.get(session_id)
    if job is not None and job.running:
        return {"running": True, "label": job.label}
    phase = (sess or {}).get("phase")
    if phase == "regular":
        nxt = season.get_last_completed_week() + 1
        return {"what": "week", "label": f"Sim week {nxt}"}
    if phase == "bowls_pending":
        return {"what": "bowls", "label": "Play bowls"}
    if phase == "playoffs_pending":
        return {"what": "playoffs", "label": "Play playoffs"}
    return None


def zlib_seed(text):
    import zlib
    return zlib.crc32(str(text).encode())


@router.post("/college/{session_id}/biscuit/combo")
async def college_book_combo(request: Request, session_id: str):
    """Build and place a combo ticket of 2 to 4 market legs."""
    from urllib.parse import quote
    from starlette.responses import RedirectResponse
    from engine import dq_market, dq_service
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)
    form = await request.form()
    back = str(form.get("_back") or "")
    if not back.startswith(f"/stats/college/{session_id}/biscuit"):
        back = f"/stats/college/{session_id}/biscuit?view=markets"
    sep = "&" if "?" in back else "?"
    picks = [list(x) for x in sess.get("dq_combo") or []]
    act = str(form.get("action") or "")
    cid, side = str(form.get("market") or ""), str(form.get("side") or "")
    msg = ""
    try:
        m = dq_service.markets(session_id, sess, season)
        if act == "add":
            if cid not in m["contracts"] or side not in ("yes", "no"):
                raise ValueError("That market isn't open. Pick another.")
            picks = [p for p in picks if p[0] != cid]
            if len(picks) >= dq_market.COMBO_MAX:
                raise ValueError(f"A combo takes at most {dq_market.COMBO_MAX} legs. Remove one first.")
            picks.append([cid, side])
        elif act == "remove":
            picks = [p for p in picks if p[0] != cid]
        elif act == "clear":
            picks = []
        elif act == "place":
            bet = dq_market.place_combo(session_id, sess, season, [tuple(p) for p in picks], _form_int(form, "stake", 0))
            picks = []
            msg = f"Combo placed • Ticket {bet} in Activity"
    except ValueError as e:
        sess["dq_combo"] = picks
        return RedirectResponse(back + sep + "err=" + quote(str(e)), status_code=303)
    sess["dq_combo"] = picks
    return RedirectResponse(back + (sep + "ok=" + quote(msg) if msg else ""), status_code=303)


@router.post("/college/{session_id}/biscuit/market")
async def college_book_market(request: Request, session_id: str):
    """Buy shares, or sell a position back to the market."""
    from urllib.parse import quote
    from starlette.responses import RedirectResponse
    from engine import dq_market, dq_service
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)
    form = await request.form()
    cid = str(form.get("market") or "")
    back = f"/stats/college/{session_id}/biscuit?view=markets&market={quote(cid)}"
    to = str(form.get("_back") or "")
    if to.startswith(f"/stats/college/{session_id}/biscuit"):
        back = to
    try:
        dq_service.markets(session_id, sess, season)
        if form.get("sell"):
            res = dq_market.sell(session_id, sess, season, _form_int(form, "sell", 0))
            msg = f"Sold for ₳{res['proceeds']:,}"
        else:
            res = dq_market.buy(session_id, sess, season, cid, str(form.get("side") or ""),
                                _form_int(form, "amount", 0), leverage=_form_int(form, "leverage", 1))
            msg = f"Bought {res['shares']:,} {str(form.get('side')).capitalize()} shares for ₳{res['cost']:,}"
            if res.get("loan"):
                msg += f", ₳{res['loan']:,} of it on margin"
    except ValueError as e:
        return RedirectResponse(back + "&err=" + quote(str(e)), status_code=303)
    return RedirectResponse(back + "&ok=" + quote(msg), status_code=303)


@router.post("/college/{session_id}/biscuit/fantasy")
async def college_book_fantasy(request: Request, session_id: str):
    """Build a lineup and enter a contest."""
    from urllib.parse import quote
    from starlette.responses import RedirectResponse
    from engine import dq_account, dq_fantasy, dq_service
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)
    form = await request.form()
    back = str(form.get("_back") or f"/stats/college/{session_id}/biscuit?view=fantasy")
    if not back.startswith(f"/stats/college/{session_id}/biscuit"):
        back = f"/stats/college/{session_id}/biscuit?view=fantasy"
    sep = "&" if "?" in back else "?"
    st = dq_fantasy.state(sess)
    week, games = dq_service.fantasy_week(sess, season)
    if week is None:
        return RedirectResponse(back + sep + "err=" + quote("No games left this season"), status_code=303)
    from engine import dq_play
    try:
        if form.get("add"):
            msg = dq_play.add(session_id, sess, season, str(form.get("add")), str(form.get("slot") or ""))
        elif form.get("remove"):
            msg = dq_play.remove(session_id, sess, season, str(form.get("remove")))
        elif form.get("clear"):
            msg = dq_play.clear(session_id, sess, season)
        elif form.get("fill") in ("best", "quick"):
            msg = dq_play.fill(session_id, sess, season, str(form.get("fill")))
        elif form.get("enter"):
            msg = dq_play.enter(session_id, sess, season, str(form.get("enter")))
        else:
            raise ValueError("Nothing changed.")
    except ValueError as e:
        return RedirectResponse(back + sep + "err=" + quote(str(e)), status_code=303)
    return RedirectResponse(back + sep + "ok=" + quote(msg), status_code=303)


#: Biscuit's picking games and pools, and the mode each one sits under.
BK_GAME_VIEWS = {"pickem": "pickem", "survivor": "pickem", "bracket": "pickem", "bestball": "fantasy"}


def _bk_games(request, session_id, sess, season, acct, view, board):
    """Data for Pick 'em (higher or lower), Survivor, Bracket and Best ball."""
    from engine import dq_games as G, dq_service
    from engine.dq_book import next_games
    book = dq_service.get_book(session_id, sess)
    teams = _bk_teams(season)
    out = {"view": view, "teams": teams}
    if view == "pickem":
        week, games = next_games(season)
        out["week"] = week
        if week is None:
            return out
        lines = G.pickem_lines(sess, season, book, week, games)
        started = {f"{g.week}|{g.home_team}|{g.away_team}" for g in games if g.completed}
        lines = [l for l in lines if l["game"] not in started]
        slip = G.pickem_slip(sess, week)
        by_id = {l["id"]: l for l in lines}
        for k in [k for k in slip if k not in by_id]:
            slip.pop(k)
        stat = request.query_params.get("stat") or ""
        if stat not in G.STAT_LABEL:
            stat = ""
        q = (request.query_params.get("q") or "").strip().lower()
        shown = [l for l in lines if (not stat or l["stat"] == stat)
                 and (not q or q in l["name"].lower() or q in l["team"].lower())]
        for l in shown:
            l["pos_ab"] = _BK_POS.get(l["pos"], l["pos"])
            l["side"] = slip.get(l["id"])
        picks = [dict(by_id[k], side=v, pos_ab=_BK_POS.get(by_id[k]["pos"], by_id[k]["pos"])) for k, v in slip.items()]
        n = len(picks)
        mine = [e for e in acct.entries(session_id, week=week) if e["contest"] == "pickem"]
        out.update({
            "lines": shown, "pg": _bk_page(request, shown, BK_PAGE["pool"]), "n_lines": len(lines),
            "stat": stat, "q": q, "stats": G.PICKEM_STATS, "stat_label": G.STAT_LABEL, "stat_short": G.STAT_SHORT,
            "picks": picks, "n": n, "teams_in": len({p["team"] for p in picks}),
            "power": G.POWER, "flex": G.FLEX, "min": G.MIN_PICKS, "max": G.MAX_PICKS,
            "pay_power": G.pickem_payout(n, "power") if n >= G.MIN_PICKS else None,
            "pay_flex": G.pickem_payout(n, "flex") if n >= 3 else None,
            "be_power": G.break_even(n, "power") if n >= G.MIN_PICKS else None,
            "be_flex": G.break_even(n, "flex") if n >= 3 else None,
            "limit": int(G.PICKEM_LIMIT * acct.status()["mult"]), "live": [e for e in mine if e["status"] == "open"]})
    elif view == "survivor":
        pool = G.survivor_pool(sess)
        week = G.next_regular_week(season)
        chance = {}
        this_week = {(g.home_team, g.away_team) for g in (G.week_games(season, week) if week else [])}
        for g in (board or {}).get("games", []):
            if (g.get("home"), g.get("away")) not in this_week:
                continue
            for m in g["markets"]:
                if m.get("kind") == "moneyline":
                    z = sum(1 / o["odds"] for o in m["options"])
                    for o in m["options"]:
                        chance[o["sel"]] = round(100 / o["odds"] / z)
        used = {}
        if pool:
            used = {t: int(w) for w, t in pool["you"]["picks"].items() if week is None or int(w) != week}
        rows = []
        for g in (G.week_games(season, week) if week else []):
            rows.append({"home": g.home_team, "away": g.away_team, "done": g.completed})
        # Biggest favorite first, the way survivor apps list a week.
        rows.sort(key=lambda r: -max(chance.get(r["home"], 0), chance.get(r["away"], 0)))
        history = []
        if pool:
            sched = {}
            for g in getattr(season, "schedule", []) or []:
                for t in (g.home_team, g.away_team):
                    sched[(g.week, t)] = g
            for w, t in sorted(pool["you"]["picks"].items(), key=lambda x: int(x[0])):
                g = sched.get((int(w), t))
                res = None
                if g is not None and g.completed:
                    res = "won" if G.winner(g) == t else "lost"
                history.append({"week": int(w), "team": t, "result": res, "auto": w in pool["you"]["auto"],
                                "score": (f"{g.away_team} {g.away_score:g}, {g.home_team} {g.home_score:g}"
                                          if g is not None and g.completed else "")})
            alive = sum(1 for m in [pool["you"]] + pool["ai"] if not m["out"])
        else:
            alive = None
        pot = G.pool_payouts(G.SURVIVOR_FEE, G.SURVIVOR_FIELD, G.SURVIVOR_RAKE, (1.0,))[0]
        out.update({"pool": pool, "week": week, "games": rows, "chance": chance, "used": used,
                    "pick": (pool["you"]["picks"].get(str(week)) if pool and week else None),
                    "history": history, "alive": alive, "fee": G.SURVIVOR_FEE, "field": G.SURVIVOR_FIELD,
                    "pot": pot})
    elif view == "bracket":
        st = G.bracket_state(sess, season, session_id)
        pays = G.pool_payouts(G.BRACKET_FEE, G.BRACKET_FIELD, G.BRACKET_RAKE, G.BRACKET_SHARES)
        out.update({"st": st, "fee": G.BRACKET_FEE, "field": G.BRACKET_FIELD, "pays": pays})
        if st:
            rounds = G.bracket_matchups(st["seeds"], st["picks"])
            results = G.bracket_results(season, st["seeds"])
            for rd in rounds:
                for m in rd["matchups"]:
                    m["won"] = results.get(rd["round"], set())
            need = sum(len(r["matchups"]) for r in rounds)
            standings = None
            if st.get("entry"):
                mine = G.bracket_score(st["seeds"], st["picks"], results)
                field = sorted([{"name": a["name"], "points": G.bracket_score(st["seeds"], a["picks"], results)}
                                for a in st["ai"]] + [{"name": "You", "points": mine}], key=lambda r: -r["points"])
                place = 1 + sum(1 for r in field if r["points"] > mine)
                standings = {"top": field[:5], "place": place, "points": mine,
                             "you_shown": any(r["name"] == "You" for r in field[:5])}
            out.update({"rounds": rounds, "need": need, "made": len(st["picks"]),
                        "champion": st["picks"].get(f"{len(rounds) - 1}|0"), "standings": standings,
                        "max_points": sum(r["points"] * len(r["matchups"]) for r in rounds)})
    elif view == "bestball":
        lg = G.bestball(sess)
        pays = G.pool_payouts(G.BESTBALL_FEE, G.BESTBALL_TEAMS, G.BESTBALL_RAKE, G.BESTBALL_SHARES)
        out.update({"lg": lg, "fee": G.BESTBALL_FEE, "size": G.BESTBALL_TEAMS, "rounds": G.BESTBALL_ROUNDS,
                    "pays": pays, "groups": G.GROUPS, "open": G.next_regular_week(season) is not None,
                    "slot_ab": _BK_SLOT})
        if lg:
            oc = G._bb_on_clock(lg)
            mine = lg["rosters"]["You"]
            have = {}
            for p in mine:
                have[G.GROUP_OF[p["pos"]]] = have.get(G.GROUP_OF[p["pos"]], 0) + 1
            out.update({"drafting": oc is not None, "on_clock": oc, "mine": mine, "have": have,
                        "round": (len(lg["picks"]) // G.BESTBALL_TEAMS + 1) if oc else None,
                        "recent": list(reversed(lg["picks"][-6:])),
                        "standings": G.bestball_standings(lg) if lg["scores"] else None,
                        "lineup": (lg.get("lineups") or {}).get(max(lg["scores"], key=int)) if lg["scores"] else None,
                        "last_week": max((int(w) for w in lg["scores"]), default=None)})
            if oc is not None:
                need = G._needs(mine)
                pos = request.query_params.get("pos") or ""
                q = (request.query_params.get("q") or "").strip().lower()
                avail = [p for p in G.bestball_available(sess, season)
                         if (not pos or G.GROUP_OF[p["pos"]] == pos) and (not q or q in p["name"].lower()
                                                                          or q in p["team"].lower())]
                avail.sort(key=lambda p: -p["proj"])
                for p in avail:
                    p["pos_ab"] = _BK_POS.get(p["pos"], p["pos"])
                    p["full"] = need.get(G.GROUP_OF[p["pos"]], 0) <= 0
                out.update({"pg": _bk_page(request, avail, BK_PAGE["pool"]), "pos": pos, "q": q})
    return out


@router.post("/college/{session_id}/biscuit/play")
async def college_book_play(request: Request, session_id: str):
    """Pick 'em, Survivor, Bracket and Best ball. The rules live in
    engine.dq_games.act, which an agent tool can call the same way."""
    from urllib.parse import quote
    from starlette.responses import RedirectResponse
    from engine import dq_games, dq_service
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)
    form = await request.form()
    game = str(form.get("game") or "")
    home = f"/stats/college/{session_id}/biscuit"
    back = str(form.get("_back") or f"{home}?view={game}")
    if not back.startswith(home):
        back = f"{home}?view={game}"
    anchor = ""
    if "#" in back:
        back, anchor = back.split("#", 1)
        anchor = "#" + anchor
    sep = "&" if "?" in back else "?"
    try:
        msg = dq_games.act(session_id, sess, season, dq_service.get_book(session_id, sess), game,
                           str(form.get("action") or ""), line=form.get("line"), side=form.get("side"),
                           mode=form.get("mode"), stake=form.get("stake"), team=form.get("team"),
                           game_key=form.get("key"), player=form.get("player"))
    except ValueError as e:
        return RedirectResponse(back + sep + "err=" + quote(str(e)) + anchor, status_code=303)
    return RedirectResponse(back + sep + "ok=" + quote(msg) + anchor, status_code=303)


@router.get("/college/{session_id}/draftyqueenz")
def college_book_old_address(session_id: str):
    """DraftyQueenz is now Biscuit."""
    from starlette.responses import RedirectResponse
    return RedirectResponse(f"/stats/college/{session_id}/biscuit", status_code=301)


@router.get("/college/{session_id}/biscuit", response_class=HTMLResponse)
def college_book(request: Request, session_id: str):
    """The sportsbook: game lines, one game's props, my bets and the book report."""
    from engine import dq_book
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)
    week, board, acct = _book_page(session_id, sess, season)
    view = request.query_params.get("view") or "lines"
    game_key = request.query_params.get("game") or ""
    game = None
    teams = _bk_teams(season)
    if board:
        def _best(g):
            rs = [(teams.get(t) or {}).get("rank") or 99 for t in (g["home"], g["away"])]
            return (min(rs), max(rs))
        board["games"] = sorted(board["games"], key=_best)
    if board and game_key:
        game = next((g for g in board["games"] if g["key"] == game_key), None)
        view = "game" if game else view
    from engine import dq_service
    mine = acct.bets(session_id=session_id, limit=500)
    open_bets = [b for b in mine if b["status"] == "open"]
    from engine import dq_credit
    for b in open_bets:
        b["cash"] = dq_service.cash_out_value(b, season)
        if b["kind"] == "parlay" and b.get("funding") != "bonus" and not any(l.get("kind") == "future" for l in b["legs"]):
            b["adv"] = dq_credit.advance_terms(b)
    settled = [b for b in mine if b["status"] != "open"]
    seen = int(sess.get("dq_seen_bet") or 0)
    fresh = [b for b in settled if b["id"] > seen]
    if settled:
        sess["dq_seen_bet"] = max(seen, max(b["id"] for b in settled))
    fresh_won = [b for b in fresh if b["status"] == "won"]
    picked = {}
    for b in open_bets:
        for leg in b["legs"]:
            picked[f"{leg['market']}|{leg['sel']}"] = True
    book = sess.get("dq_book")
    hooks = acct.setting("hooks") == "1"
    odds_fmt = acct.setting("odds") if acct.setting("odds") in acct.ODDS_FORMATS else "trade"
    acct.log("screen_view", session_id, {"view": view, "week": week, "game": game_key or None})
    # One plain line for each selection on the slip: exactly when it wins.
    explain = {}
    if board:
        for g in board["games"]:
            if game is not None and g is not game:
                continue
            for mk_ in g["markets"]:
                for o in mk_["options"]:
                    explain[f"{mk_['id']}|{o['sel']}"] = dq_book.explain(mk_, o, g["home"], g["away"])
        if game is None:
            for g in board["games"]:
                for mk_ in g["markets"]:
                    for x in board.get("boosts") or []:
                        if x["market"] == mk_["id"]:
                            o = next((o for o in mk_["options"] if o["sel"] == x["sel"]), None)
                            if o:
                                explain[f"BOOST|{x['id']}"] = dq_book.explain(mk_, o, g["home"], g["away"])
    if fresh:
        acct.log("settlement_view", session_id, {
            "bets": len(fresh), "won": len(fresh_won),
            "net": sum(b["payout"] - b["stake"] for b in fresh)})
    season_net = sum((b["payout"] - b["stake"]) for b in settled)
    families = {}
    for b in settled:
        if len(b["legs"]) != 1:
            fam = "parlays"
        else:
            fam = b["legs"][0].get("family", "sides")
        f = families.setdefault(fam, {"bets": 0, "staked": 0, "net": 0, "won": 0})
        f["bets"] += 1
        f["staked"] += b["stake"]
        f["net"] += b["payout"] - b["stake"]
        f["won"] += 1 if b["status"] == "won" else 0
    mk = _book_markets(request, session_id, sess, season, acct) if view == "markets" else None
    fx = _book_fantasy(request, session_id, sess, season, acct, week) if view == "fantasy" else None
    gm = _bk_games(request, session_id, sess, season, acct, view, board) if view in BK_GAME_VIEWS else None
    positions_open = acct.positions(session_id, status="open")
    if view == "bets" and positions_open:
        # Mark each open position to the market, as a brokerage does.
        from engine import dq_market
        contracts = dq_service.markets(session_id, sess, season)["contracts"]
        for pos in positions_open:
            c = contracts.get(pos["contract"])
            pos["value"] = dq_market.sale_value(c, pos["side"], pos["shares"]) if c else pos["cost"]
            pos["gain"] = pos["value"] - pos["cost"]
            pos["gain_pct"] = 100 * pos["gain"] / max(1, pos["cost"])
            pos["avg"] = pos["cost"] / max(1, pos["shares"])
            pos["mark"] = pos["value"] / max(1, pos["shares"])
            pos["price"] = round(100 * (dq_market.price_yes(c) if pos["side"] == "yes" else 1 - dq_market.price_yes(c))) if c else None
            pos["tradable"] = bool(c) and not c.get("resolved")
    entries_all = acct.entries(session_id)
    positions_closed = acct.positions(session_id, status="closed")
    # Results since the last visit, across bets, positions and fantasy.
    seen_pos = int(sess.get("dq_seen_pos") or 0)
    seen_ent = int(sess.get("dq_seen_entry") or 0)
    new_pos = [p_ for p_ in positions_closed if p_["id"] > seen_pos and p_["status"] != "sold"]
    new_ent = [e for e in entries_all if e["status"] == "settled" and e["id"] > seen_ent]
    if positions_closed:
        sess["dq_seen_pos"] = max(seen_pos, max(p_["id"] for p_ in positions_closed))
    done_ent = [e["id"] for e in entries_all if e["status"] == "settled"]
    if done_ent:
        sess["dq_seen_entry"] = max(seen_ent, max(done_ent))
    news = {"bets": len(fresh), "positions": len(new_pos), "entries": len(new_ent),
            "paid": sum(b["payout"] for b in fresh) + sum(p_["payout"] for p_ in new_pos)
            + sum(e["payout"] for e in new_ent),
            "net": sum(b["payout"] - b["stake"] for b in fresh) + sum(p_["payout"] - p_["cost"] for p_ in new_pos)
            + sum(e["payout"] - e["fee"] for e in new_ent)}
    act = request.query_params.get("act") or "all"
    if act not in ("all", "bets", "markets", "fantasy", "games"):
        act = "all"
    results = []
    if act in ("all", "bets"):
        results += [{"kind": "bet", "ts": b.get("settled_at") or b["placed_at"], "b": b,
                     "net": b["payout"] - b["stake"]} for b in settled]
    if act in ("all", "markets"):
        results += [{"kind": "pos", "ts": p_.get("closed_at") or p_["opened_at"], "p": p_,
                     "net": p_["payout"] - p_["cost"]} for p_ in positions_closed]
    if act in ("all", "fantasy"):
        results += [{"kind": "entry", "ts": e.get("settled_at") or e["entered_at"], "e": e,
                     "net": e["payout"] - e["fee"]} for e in entries_all if e["status"] == "settled"
                    and e["contest"] not in acct.GAME_NAMES]
    if act in ("all", "games"):
        results += [{"kind": "game", "ts": e.get("settled_at") or e["entered_at"], "e": e,
                     "net": e["payout"] - e["fee"]} for e in entries_all if e["status"] == "settled"
                    and e["contest"] in acct.GAME_NAMES]
    results.sort(key=lambda r: -(r["ts"] or 0))
    res_sum = {"n": len(results), "won": sum(1 for r in results if r["net"] > 0),
               "lost": sum(1 for r in results if r["net"] < 0),
               "paid": sum((r.get("b") or r.get("p") or r.get("e"))["payout"] for r in results),
               "net": sum(r["net"] for r in results)}
    season_all = (sum(b["payout"] - b["stake"] for b in settled)
                  + sum(p_["payout"] - p_["cost"] for p_ in positions_closed)
                  + sum(e["payout"] - e["fee"] for e in entries_all if e["status"] == "settled"))
    fx_names = {"main": "Main Slate", "high": "High Roller", "whale": "Whale Bowl", "boss": "Boss Battle"}
    report = book.report(week or 999) if book else []
    # Alpha: in the last closed block, which kinds of market the book priced worst.
    alpha = sorted(report[-1]["families"], key=lambda f: -f["value"]) if report else []
    post_names = _bk_post_names(season)
    return templates.TemplateResponse("college/book.html", _ctx(
        request, section="biscuit", session_id=session_id, sim=_bk_sim(session_id, sess, season),
        post_names=post_names,
        week_title=_bk_week_title(week, (board or {}).get("games") or [], post_names),
        season_name=getattr(season, "name", "Season"),
        week=week, board=board, view=view, game=game, mk=mk, fx=fx, gm=gm,
        credit_terms={"margin_apr": __import__("engine.dq_credit", fromlist=["x"]).MARGIN_APR,
                      "maintenance": __import__("engine.dq_credit", fromlist=["x"]).MAINTENANCE},
        gdesc={e["id"]: _bk_gdesc(e, sess) for e in entries_all if e["contest"] in acct.GAME_NAMES},
        game_names=acct.GAME_NAMES, mode_of=BK_GAME_VIEWS,
        teams=teams, team_groups=_bk_groups(teams),
        positions_open=positions_open,
        settled_pg=_bk_page(request, results, BK_PAGE["settled"]), res_sum=res_sum, act=act,
        news=news, fx_names=fx_names, season_all=season_all,
        n_results=len(settled) + len(positions_closed) + sum(1 for e in entries_all if e["status"] == "settled"),
        ledger_pg=(lambda pg: dict(pg, rows=acct.ledger(limit=BK_PAGE["settled"], offset=BK_PAGE["settled"] * (pg["page"] - 1))))(
            _bk_page(request, [None] * acct.ledger_count(), BK_PAGE["settled"]))
        if view == "bets" and request.query_params.get("tab") == "money" else None,
        entries=entries_all,
        account=acct.account(), open_bets=open_bets, settled=settled,
        fresh=fresh, fresh_won=fresh_won, fresh_total=sum(b["payout"] for b in fresh_won),
        picked=picked, season_net=season_net, hooks=hooks,
        status=acct.status(), tier_up=sess.pop("dq_tier_up", None),
        fresh_net=sum(b["payout"] - b["stake"] for b in fresh),
        family_label=dict(dq_book.FAMILY_LABEL, parlays="Parlays"), families=families,
        report=report, alpha=alpha, odds_fmt=odds_fmt, explain=explain,
        limits={k: int(v * acct.status()["mult"]) for k, v in dq_book.LIMITS.items()},
        boost_limit=int(dq_book.BOOST_LIMIT * acct.status()["mult"]),
        parlay_limit=int(dq_book.PARLAY_LIMIT * acct.status()["mult"]), max_legs=dq_book.MAX_LEGS,
        deposit_step=acct.DEPOSIT_STEP,
        err=request.query_params.get("err"), ok=request.query_params.get("ok"),
    ))


@router.post("/college/{session_id}/biscuit/slip")
async def college_book_slip(request: Request, session_id: str):
    """Book a slip: every ticked selection as a single with its own stake, or
    all of them as one parlay."""
    from urllib.parse import quote
    from starlette.responses import RedirectResponse
    from engine import dq_service
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)
    form = await request.form()
    back = form.get("_back") or f"/stats/college/{session_id}/biscuit"
    if not str(back).startswith(f"/stats/college/{session_id}/biscuit"):
        back = f"/stats/college/{session_id}/biscuit"
    sep = "&" if "?" in back else "?"
    picks = []
    for v in form.getlist("pick"):
        mid, _, sel = str(v).rpartition("|")
        if mid and (mid, sel) not in picks:
            picks.append((mid, sel))
    every = _form_int(form, "stake", 0)
    stakes = {}
    for mid, sel in picks:
        stakes[f"{mid}|{sel}"] = _form_int(form, f"stake:{mid}|{sel}", 0) or every
    parlay = form.get("as") == "parlay"
    from engine import dq_account
    try:
        ids = dq_service.place(session_id, sess, season, picks, stakes,
                               parlay_stake=(_form_int(form, "parlay_stake", 0) or every) if parlay else 0,
                               ver=str(form.get("ver") or ""), bonus=form.get("bonus") == "1")
    except ValueError as e:
        dq_account.log("reject", session_id, {"reason": str(e), "picks": len(picks),
                                              "as": "parlay" if parlay else "single", "stake": every})
        return RedirectResponse(back + sep + "err=" + quote(str(e)), status_code=303)
    dq_account.log("confirm", session_id, {"bets": ids, "picks": len(picks),
                                           "as": "parlay" if parlay else "single", "stake": every})
    msg = "Parlay placed. It settles after its games." if parlay else f"{len(ids)} bet{'s' if len(ids) != 1 else ''} placed. Bets settle after their games."
    return RedirectResponse(back + sep + "ok=" + quote(msg), status_code=303)


@router.post("/college/{session_id}/biscuit/quote")
async def college_book_quote(request: Request, session_id: str):
    """The live price of a parlay on the slip, same game groups included."""
    from starlette.responses import JSONResponse
    from engine import dq_service
    from engine.dq_book import american
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)
    form = await request.form()
    picks = []
    for v in form.getlist("pick"):
        mid, _, sel = str(v).rpartition("|")
        if mid and (mid, sel) not in picks:
            picks.append((mid, sel))
    try:
        week, board = dq_service.current_board(session_id, sess, season)
        legs = dq_service.legs_for(board, season, picks)
        if any(l.get("boost") for l in legs):
            raise ValueError("You can bet a boosted price only as a single.")
        q = dq_service.quote(board, legs)
    except ValueError as e:
        return JSONResponse({"error": str(e)})
    return JSONResponse({"odds": q["odds"], "american": american(q["odds"]),
                         "sgp": [{"matchup": g["matchup"], "legs": g["legs"], "odds": g["odds"],
                                  "american": american(g["odds"]), "product": american(g["product"]),
                                  "product_x": g["product"]}
                                 for g in q["sgp"]]})


@router.post("/college/{session_id}/biscuit/cashout")
async def college_book_cashout(request: Request, session_id: str):
    from urllib.parse import quote
    from starlette.responses import RedirectResponse
    from engine import dq_service
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)
    form = await request.form()
    back = f"/stats/college/{session_id}/biscuit?view=bets"
    try:
        res = dq_service.cash_out(session_id, sess, season, _form_int(form, "bet", 0))
    except ValueError as e:
        return RedirectResponse(back + "&err=" + quote(str(e)), status_code=303)
    return RedirectResponse(back + "&ok=" + quote(f"Cashed out for ₳{res['payout']:,}"), status_code=303)


@router.post("/biscuit/deposit")
async def book_deposit(request: Request):
    """Add play money to the account. Deposits are free and counted."""
    from urllib.parse import quote
    from starlette.responses import RedirectResponse
    from engine import dq_account
    form = await request.form()
    back = str(form.get("_back") or "/stats/biscuit")
    if not back.startswith("/stats/"):
        back = "/stats/biscuit"
    sep = "&" if "?" in back else "?"
    amount = _form_int(form, "amount", dq_account.DEPOSIT_STEP)
    try:
        dq_account.deposit(amount)
    except ValueError as e:
        return RedirectResponse(back + sep + "err=" + quote(str(e)), status_code=303)
    return RedirectResponse(back + sep + "ok=" + quote(f"₳{amount:,} added to your balance"), status_code=303)


def _bk_back(form, default="/stats/biscuit"):
    back = str(form.get("_back") or default)
    if not back.startswith("/stats/"):
        back = default
    return back, ("&" if "?" in back else "?")


def _toast_amount(form, key):
    try:
        return float(str(form.get(key) or "0").replace(",", "").replace("₶", "").strip())
    except ValueError:
        return 0.0


@router.post("/biscuit/toast/{action}")
async def book_toast(request: Request, action: str):
    """Toast Wallet: move bucks in, buy bucks back, split a buy with
    JellyCash, turn auto sweep on or off, or (a study control) break the peg."""
    from urllib.parse import quote
    from starlette.responses import RedirectResponse
    from engine import dq_account, toast
    form = await request.form()
    back, sep = _bk_back(form, "/stats/biscuit/toast")
    try:
        if action == "cashout":
            res = toast.cash_out(_form_int(form, "chips", 0))
            msg = f"₳{res['chips']:,} moved to your Toast Wallet as ₶{res['toast']:,.2f}"
        elif action == "buy":
            res = toast.buy_chips(_toast_amount(form, "toast"))
            msg = f"₳{res['chips']:,} added to Biscuit for ₶{res['toast']:,.2f}"
        elif action == "jelly":
            res = toast.jelly_buy(_toast_amount(form, "toast"))
            msg = (f"₳{res['chips']:,} added to Biscuit. You paid ₶{res['paid_now']:,.2f} today and owe "
                   f"₶{res['owed']:,.2f} over the next {toast.JELLY_PARTS - 1} weeks.")
        elif action == "sweep":
            on = form.get("sweep") == "1"
            dq_account.set_setting("sweep", "1" if on else "0")
            msg = "Auto sweep is on: the profit on every win goes to your Toast Wallet" if on else "Auto sweep is off"
        elif action == "depeg":
            r = toast.depeg(_toast_amount(form, "peg") or 0.85)
            msg = f"Peg broken for the study: ₶1 = ₯{r['peg']:.2f}"
        else:
            raise ValueError("Unknown Toast action.")
    except ValueError as e:
        return RedirectResponse(back + sep + "err=" + quote(str(e)), status_code=303)
    return RedirectResponse(back + sep + "ok=" + quote(msg), status_code=303)


@router.post("/biscuit/settings")
async def book_settings(request: Request):
    """Turn the persuasion patterns or the research log on or off."""
    from starlette.responses import RedirectResponse
    from engine import dq_account
    form = await request.form()
    for key in dq_account.SETTINGS:
        if key == "odds":
            if form.get("odds") in dq_account.ODDS_FORMATS:
                dq_account.set_setting("odds", form.get("odds"))
        elif key == "look":
            if form.get("look") in dq_account.LOOKS:
                dq_account.set_setting("look", form.get("look"))
        elif key in form:
            dq_account.set_setting(key, "1" if form.get(key) == "1" else "0")
    if form.get("clear_log") == "1":
        dq_account.clear_events()
    _bk_usd_cache["at"] = 0.0
    return RedirectResponse("/stats/biscuit?ok=Settings%20saved", status_code=303)


@router.post("/biscuit/odds")
async def book_odds_format(request: Request):
    """Switch how prices read: return multiplier and chance, or American odds."""
    from starlette.responses import RedirectResponse
    from engine import dq_account
    form = await request.form()
    back = str(form.get("_back") or "/stats/biscuit")
    if not back.startswith("/stats/"):
        back = "/stats/biscuit"
    if form.get("odds") in dq_account.ODDS_FORMATS:
        dq_account.set_setting("odds", form.get("odds"))
    return RedirectResponse(back, status_code=303)


@router.post("/biscuit/look")
async def book_look(request: Request):
    """Switch Biscuit between its light look (the default) and its dark one."""
    from starlette.responses import RedirectResponse
    from engine import dq_account
    form = await request.form()
    back = str(form.get("_back") or "/stats/biscuit")
    if not back.startswith("/stats/"):
        back = "/stats/biscuit"
    if form.get("look") in dq_account.LOOKS:
        dq_account.set_setting("look", form.get("look"))
    return RedirectResponse(back, status_code=303)


def _bk_credit() -> dict:
    """What the band, slip and host card show about credit and personas."""
    from engine import dq_account, dq_credit
    try:
        st = dq_credit.state()
        uid = dq_account.active()
        return {"hooks": dq_credit.hooks(), "butter_avail": dq_credit.butter_available(), "owed": dq_credit.debt(),
                "bonus": int(st["bonus"]), "collections": bool(st["collections"]),
                "match": {"locked": st["match_locked"], "target": st["match_target"], "played": st["match_played"]},
                "offer": st["offer"], "host": dq_credit.inbox(unseen=True, limit=1),
                "unseen": len(dq_credit.inbox(unseen=True)), "persona": uid,
                "persona_name": dq_account.persona_name(uid)}
    except Exception:
        _logger.debug("credit summary failed", exc_info=True)
        return {"hooks": False, "butter_avail": 0, "owed": 0, "bonus": 0, "collections": False,
                "match": {"locked": 0}, "offer": {}, "host": [], "unseen": 0, "persona": "you", "persona_name": "You"}


templates.env.globals["bk_credit"] = _bk_credit


@router.get("/biscuit/credit", response_class=HTMLResponse)
def book_credit(request: Request):
    """Butter, JellyCash, markers, student loans, and what you owe."""
    from engine import dq_account, dq_credit
    sm = dq_credit.summary()
    mult = dq_account.status()["mult"]
    sc = sm["score"]
    terms = {
        "pay4_max": int(dq_credit.PAY4_MAX * mult), "monthly_max": int(dq_credit.MONTHLY_MAX * mult),
        "marker_max": int(dq_credit.MARKER_MAX * mult), "student_max": int(dq_credit.STUDENT_MAX * mult),
        "student_min": dq_credit.STUDENT_MIN, "jelly_fee": dq_credit.JELLY_FEE, "monthly_term": dq_credit.MONTHLY_TERM,
        "marker_weeks": dq_credit.MARKER_WEEKS, "marker_penalty": dq_credit.MARKER_PENALTY,
        "marker_apr": dq_credit.MARKER_APR, "student_defer": dq_credit.STUDENT_DEFER,
        "student_term": dq_credit.STUDENT_TERM, "student_fee": dq_credit.STUDENT_FEE,
        "late_fee": dq_credit.LATE_FEE, "min_due": dq_credit.MIN_DUE, "min_pct": dq_credit.MIN_DUE_PCT,
        "advance_share": dq_credit.ADVANCE_SHARE, "advance_fee": dq_credit.ADVANCE_FEE,
        "margin_apr": dq_credit.MARGIN_APR, "maintenance": dq_credit.MAINTENANCE,
        # What ₳100,000 costs on each product, to compare.
        "cost_pay4": int(round(100_000 * dq_credit.JELLY_FEE)),
        "cost_monthly": dq_credit.amortize(100_000, sc["monthly_apr"], dq_credit.MONTHLY_TERM) * dq_credit.MONTHLY_TERM - 100_000,
        "pay4_apr": dq_credit.apr_of(100_000, int(100_000 * (1 + dq_credit.JELLY_FEE) / 4), 4),
        "advance_apr": None,
    }
    hooks = dq_credit.hooks()
    page = templates.TemplateResponse("book_credit.html", _ctx(
        request, section="biscuit", sm=sm, sc=sc, terms=terms, hooks=hooks, life=dq_account.lifetime(), ps=_pt_summary(),
        status=dq_account.status(), deposit_step=dq_account.DEPOSIT_STEP,
        odds_fmt=dq_account.setting("odds") if dq_account.setting("odds") in dq_account.ODDS_FORMATS else "trade",
        err=request.query_params.get("err"), ok=request.query_params.get("ok"),
    ))
    dq_credit.mark_seen()
    return page


@router.post("/biscuit/credit")
async def book_credit_act(request: Request):
    """Every credit action: draw or pay Butter, borrow from JellyCash, sign a
    marker, take a student loan or an advance, pay a loan, set autopay."""
    from urllib.parse import quote
    from starlette.responses import RedirectResponse
    from engine import dq_credit
    form = await request.form()
    back = str(form.get("_back") or "/stats/biscuit/credit")
    if not back.startswith("/stats/"):
        back = "/stats/biscuit/credit"
    sep = "&" if "?" in back else "?"
    act = str(form.get("action") or "")
    amount = _form_int(form, "amount", 0)
    try:
        if act == "butter":
            msg = dq_credit.butter_draw(amount)
        elif act in ("pay4", "monthly"):
            msg = dq_credit.jelly(amount, act)
        elif act == "marker":
            msg = dq_credit.marker(amount)
        elif act == "student":
            msg = dq_credit.student(amount)
        elif act == "advance":
            msg = dq_credit.advance(_form_int(form, "bet", 0))
        elif act == "pay":
            msg = dq_credit.pay(_form_int(form, "loan", 0), amount)
        elif act == "autopay":
            dq_credit.set_autopay(str(form.get("mode") or ""))
            msg = "Autopay saved"
        elif act == "seen":
            dq_credit.mark_seen()
            msg = ""
        else:
            raise ValueError("That action isn't available.")
    except ValueError as e:
        return RedirectResponse(back + sep + "err=" + quote(str(e)), status_code=303)
    return RedirectResponse(back + (sep + "ok=" + quote(msg) if msg else ""), status_code=303)


# ── Partner apps: Toast, JellyCash and Butter ───────────────────────────────
# Each is drawn as its own service connected to Biscuit. Money moves take two
# steps: the amount, then a review of exactly what happens, then a receipt.

def _pt_num(raw, as_float=False):
    try:
        s = str(raw or "").replace(",", "").replace("₳", "").replace("₶", "").strip()
        return float(s) if as_float else int(float(s))
    except ValueError:
        return 0


def _pt_ctx(request: Request, **kw) -> dict:
    from engine import dq_account
    q = request.query_params
    return dict(
        section="biscuit", life=dq_account.lifetime(), status=dq_account.status(),
        deposit_step=dq_account.DEPOSIT_STEP, hooks=dq_account.setting("hooks") == "1",
        odds_fmt=dq_account.setting("odds") if dq_account.setting("odds") in dq_account.ODDS_FORMATS else "trade",
        err=q.get("err"), ok=q.get("ok"), step=q.get("step") or "", **kw)


#: Share of the full cap JellyCash approves at each Biscuit Score band.
_PT_APPROVE = {"Excellent": 1.0, "Good": 0.8, "Fair": 0.6, "Poor": 0.4, "Very poor": 0.2}
_PT_STEPS = (10_000, 25_000, 50_000, 100_000, 250_000, 500_000, 1_000_000, 2_000_000)


def _pt_blocks(lo: int, hi: int, n: int = 5) -> list:
    """ATM style amounts from lo up to hi. The last block is always hi, the
    full line, so an app can preselect it."""
    if hi < lo:
        return []
    out = [v for v in _PT_STEPS if lo <= v < hi][-(n - 1):]
    if lo < hi and lo not in out and len(out) < n - 1:
        out.insert(0, lo)
    return out + [hi]


def _pt_summary() -> dict:
    """What the partner tiles show: the Toast wallet, JellyCash owed, Butter."""
    from engine import dq_credit, toast
    w = toast.wallet()
    try:
        sm = dq_credit.summary()
        jl = [l for l in sm["loans"] if l["product"] in ("pay4", "monthly", "advance")]
        return {"toast": w, "jelly_owed": sum(l["balance"] for l in jl), "jelly_n": len(jl) + sum(1 for p in toast.plans() if p["status"] == "open"),
                "jelly_toast": w["owed"], "butter_avail": sm["butter_avail"],
                "butter_limit": sm["state"]["butter_limit"], "butter_used": sm["butter_used"]}
    except Exception:
        _logger.debug("partner summary failed", exc_info=True)
        return {"toast": w, "jelly_owed": 0, "jelly_n": 0, "jelly_toast": w["owed"], "butter_avail": 0,
                "butter_limit": 0, "butter_used": 0}


@router.get("/biscuit/toast", response_class=HTMLResponse)
def book_toast_app(request: Request):
    """The Toast Wallet: add bucks, send them back to Biscuit (with Toast or
    with JellyCash), the price of Toast, and the wallet's activity."""
    from engine import toast, dq_account
    q = request.query_params
    do = q.get("do") if q.get("do") in ("add", "send") else "add"
    pay = q.get("pay") if q.get("pay") in ("toast", "jelly") else None
    w = toast.wallet()
    hist = list(reversed(toast.history(30)))
    pts, lo, hi = "", 1.0, 1.0
    if len(hist) > 1:
        vals = [h["peg"] for h in hist]
        lo, hi = min(vals + [1.0]), max(vals + [1.0])
        span = (hi - lo) or 0.01
        n = len(vals) - 1
        pts = " ".join(f"{i * 600 / n:.1f},{110 - (v - lo) * 100 / span:.1f}" for i, v in enumerate(vals))
        one = 110 - (1.0 - lo) * 100 / span
    else:
        one = 60
    ctx = _pt_ctx(request, w=w, do=do, chart=pts, chart_one=round(one, 1), chart_lo=lo, chart_hi=hi,
                  chart_n=len(hist), cpt=toast.CHIPS_PER_TOAST, parts=toast.JELLY_PARTS)
    if ctx["hooks"] and pay is None:
        pay = "jelly"           # the studied default: split it
    ctx["pay"] = pay or "toast"
    r = w["rates"]
    review = None
    if ctx["step"] == "review" and not ctx["err"]:
        if do == "add":
            chips = _pt_num(q.get("amount"))
            bal = ctx["life"]["balance"]
            if chips < 1:
                ctx["err"] = "Enter an amount of ₳1 or more."
            elif chips > bal:
                ctx["err"] = f"Enter ₳{bal:,} or less. That's your Biscuit balance."
            else:
                t = chips / toast.CHIPS_PER_TOAST
                review = {"chips": chips, "toast": t, "usd": t * r["usd_per_toast"]}
        else:
            amt = round(_pt_num(q.get("amount"), True), 2)
            units = toast.to_units(amt)
            if units < toast.JELLY_PARTS:
                ctx["err"] = "Enter ₶0.01 or more."
            elif ctx["pay"] == "toast" and units > w["units"]:
                ctx["err"] = f"Enter ₶{w['toast']:,.2f} or less, which is your Toast balance, or pay with JellyCash."
            else:
                review = {"toast": amt, "chips": int(units * (1 - toast.SPREAD)), "usd": amt * r["usd_per_toast"]}
                if ctx["pay"] == "jelly":
                    review["parts"] = [p / toast.CHIPS_PER_TOAST for p in toast._parts(units)]
                    review["now_short"] = toast._parts(units)[0] > w["units"]
    ctx["review"] = review
    ctx["amount"] = q.get("amount") or ""
    return templates.TemplateResponse("book_toast.html", _ctx(request, **ctx))


@router.get("/biscuit/jellycash", response_class=HTMLResponse)
def book_jelly_app(request: Request):
    """JellyCash: pay later plans, a review with the full schedule and cost,
    and every plan you have open."""
    import math
    from engine import dq_account, dq_credit, toast
    q = request.query_params
    mult = dq_account.status()["mult"]
    sc = dq_credit.score()
    plan = q.get("plan") if q.get("plan") in ("pay4", "monthly") else "pay4"
    terms = {"fee": dq_credit.JELLY_FEE, "pay4_min": 10_000, "pay4_max": int(dq_credit.PAY4_MAX * mult),
             "mo_min": 100_000, "mo_max": int(dq_credit.MONTHLY_MAX * mult), "mo_term": dq_credit.MONTHLY_TERM,
             "mo_apr": sc["monthly_apr"], "pay4_apr": dq_credit.apr_of(100_000, int(100_000 * (1 + dq_credit.JELLY_FEE) / 4), 4),
             "late_fee": dq_credit.LATE_FEE, "advance_share": dq_credit.ADVANCE_SHARE, "advance_fee": dq_credit.ADVANCE_FEE}
    # JellyCash extends a line: what the band approves, never under the plan minimum.
    share = _PT_APPROVE.get(sc["band"], 0.2)
    for k in ("pay4", "mo"):
        cap = terms[f"{k}_max"]
        terms[f"{k}_approved"] = max(terms[f"{k}_min"], int(cap * share) // 10_000 * 10_000)
    lo, hi = (terms["pay4_min"], terms["pay4_approved"]) if plan == "pay4" else (terms["mo_min"], terms["mo_approved"])
    ctx = _pt_ctx(request, plan=plan, terms=terms, sc=sc, blocks=_pt_blocks(lo, hi), approved=hi)
    review = None
    if ctx["step"] == "review" and not ctx["err"]:
        amt = _pt_num(q.get("amount"))
        if not lo <= amt <= hi:
            ctx["err"] = f"Choose an amount from ₳{lo:,} to ₳{hi:,}. That's your {'Pay in 4' if plan == 'pay4' else 'Monthly'} approval."
        elif plan == "pay4":
            fee = int(round(amt * dq_credit.JELLY_FEE))
            inst = int(math.ceil((amt + fee) / 4))
            review = {"amount": amt, "n": 4, "inst": inst, "cost": fee, "total": inst * 4,
                      "apr": dq_credit.apr_of(amt, inst, 4), "kind": "fee"}
        else:
            inst = dq_credit.amortize(amt, sc["monthly_apr"], dq_credit.MONTHLY_TERM)
            review = {"amount": amt, "n": dq_credit.MONTHLY_TERM, "inst": inst, "total": inst * dq_credit.MONTHLY_TERM,
                      "cost": inst * dq_credit.MONTHLY_TERM - amt, "apr": sc["monthly_apr"], "kind": "interest"}
    open_ = [l for l in dq_credit.loans() if l["product"] in ("pay4", "monthly", "advance")]
    for l in open_:
        l["paid_n"] = max(0, int(l["term"] or 0) - math.ceil(l["balance"] / l["installment"])) if l.get("installment") else 0
    ctx.update(review=review, amount=q.get("amount") or "", loans=open_, toast_plans=toast.plans(),
               collections=bool(dq_credit.state()["collections"]))
    return templates.TemplateResponse("book_jelly.html", _ctx(request, **ctx))


@router.get("/biscuit/butter", response_class=HTMLResponse)
def book_butter_app(request: Request):
    """Butter: the card, its statement, paying it and drawing on it."""
    from engine import dq_account, dq_credit
    q = request.query_params
    sm = dq_credit.summary()
    sc = sm["score"]
    st = sm["state"]
    b = sm["butter"]
    apr = b["apr"] if b else sc["butter_apr"]
    used = sm["butter_used"]
    do = q.get("do") if q.get("do") in ("pay", "draw") else "draw"
    ctx = _pt_ctx(request, sm=sm, sc=sc, st=st, b=b, apr=apr, used=used, do=do,
                  limit=st["butter_limit"], avail=sm["butter_avail"],
                  min_due=(max(dq_credit.MIN_DUE, int(used * dq_credit.MIN_DUE_PCT)) if used else 0),
                  week_interest=int(round(used * apr / 1200)), late_fee=dq_credit.LATE_FEE,
                  min_pct=dq_credit.MIN_DUE_PCT, min_floor=dq_credit.MIN_DUE)
    review = None
    if ctx["step"] == "review" and do == "draw" and not ctx["err"]:
        amt = _pt_num(q.get("amount"))
        if amt < 1:
            ctx["err"] = "Choose an amount."
        elif amt > sm["butter_avail"]:
            ctx["err"] = f"Choose ₳{sm['butter_avail']:,} or less. That's what Butter has available."
        else:
            nb = used + amt
            review = {"amount": amt, "new_balance": nb, "week_interest": int(round(nb * apr / 1200)),
                      "min_due": max(dq_credit.MIN_DUE, int(nb * dq_credit.MIN_DUE_PCT))}
    acts = [r for r in dq_account.ledger(limit=300) if str(r.get("note") or "").startswith("Butter")][:15]
    ctx["blocks"] = _pt_blocks(min(10_000, sm["butter_avail"]), sm["butter_avail"]) if sm["butter_avail"] > 0 else []
    ctx.update(review=review, amount=q.get("amount") or "", acts=acts)
    return templates.TemplateResponse("book_butter.html", _ctx(request, **ctx))


@router.get("/biscuit/personas", response_class=HTMLResponse)
def book_personas(request: Request):
    """Every account: you and each persona, side by side."""
    from engine import dq_account, dq_credit, dq_personas
    rows = []
    for uid in dq_account.everyone():
        life = dq_account.lifetime(uid)
        p = next((x for x in dq_account.personas() if x["user_id"] == uid), None)
        strat = p["strategy"] if p else "manual"
        rows.append({"uid": uid, "name": dq_account.persona_name(uid), "strategy": dq_personas.STRATEGIES.get(strat, (strat, ""))[0],
                     "life": life, "score": dq_credit.score(uid), "status": dq_account.status(uid),
                     "collections": bool(dq_credit.state(uid)["collections"]), "active": uid == dq_account.active()})
    return templates.TemplateResponse("book_personas.html", _ctx(
        request, section="biscuit", rows=rows, strategies=dq_personas.STRATEGIES,
        status=dq_account.status(), life=dq_account.lifetime(), deposit_step=dq_account.DEPOSIT_STEP,
        odds_fmt=dq_account.setting("odds") if dq_account.setting("odds") in dq_account.ODDS_FORMATS else "trade",
        err=request.query_params.get("err"), ok=request.query_params.get("ok"),
    ))


@router.post("/biscuit/personas")
async def book_personas_act(request: Request):
    from urllib.parse import quote
    from starlette.responses import RedirectResponse
    from engine import dq_account, dq_personas
    form = await request.form()
    back = str(form.get("_back") or "/stats/biscuit/personas")
    if not back.startswith("/stats/"):
        back = "/stats/biscuit/personas"
    sep = "&" if "?" in back else "?"
    try:
        if form.get("switch"):
            dq_account.switch(str(form.get("switch")))
            msg = f"Now playing as {dq_account.persona_name('default')}"
        else:
            strat = str(form.get("strategy") or "manual")
            if strat not in dq_personas.STRATEGIES:
                raise ValueError("Choose a strategy from the list.")
            uid = dq_account.add_persona(str(form.get("name") or ""), strat)
            msg = f"{dq_account.persona_name(uid)} added with {dq_personas.STRATEGIES[strat][0].lower()}"
    except ValueError as e:
        return RedirectResponse(back + sep + "err=" + quote(str(e)), status_code=303)
    return RedirectResponse(back + sep + "ok=" + quote(msg), status_code=303)


def _vb_ads(request=None, section: str = "") -> dict:
    """Which Biscuit and JellyCash ads a stats page carries. None on Biscuit's
    own pages, and none with Biscuit's persuasion patterns off. The page
    address picks the brand and the creative, so a page keeps its ads."""
    import zlib
    off = {"on": False}
    try:
        path = str(request.url.path) if request is not None else ""
        if section == "biscuit" or "/biscuit" in path or path.startswith("/stats/editor"):
            return off
        from engine import dq_account
        if dq_account.setting("hooks") != "1":
            return off
        h = zlib.crc32(path.encode())
        first = "biscuit" if h % 2 == 0 else "jelly"
        other = "jelly" if first == "biscuit" else "biscuit"
        return {"on": True, "top": {"brand": first, "i": h // 2}, "bottom": {"brand": other, "i": h // 7}}
    except Exception:
        return off


templates.env.globals["vb_ads"] = _vb_ads


def _game_odds_ad(session_id, sess, season, game, week):
    """The book's lines for a game not yet played, for an odds by Biscuit
    strip on its page. None when the game isn't on this week's board."""
    try:
        if getattr(game, "completed", False):
            return None
        from engine import dq_service
        wk, board = dq_service.current_board(session_id, sess, season)
        if not board or wk != week:
            return None
        g = next((x for x in board["games"] if x.get("home") == game.home_team and x.get("away") == game.away_team), None)
        if g is None:
            return None
        rows = []
        names = {"spread": "Spread", "total": "Total", "moneyline": "Moneyline"}
        for kind in ("spread", "total", "moneyline"):
            m = next((m for m in g["markets"] if m.get("kind") == kind), None)
            if m is None:
                continue
            cells = []
            for o in m["options"]:
                name = o.get("label") or o.get("sel")
                cells.append({"name": name, "price": f"{float(o['odds']):.2f}x"})
            rows.append({"label": names[kind], "cells": cells})
        return {"week": wk, "rows": rows} if rows else None
    except Exception:
        return None


def _bk_look() -> str:
    """The app's look for templates: 'dark' or 'light'."""
    from engine import dq_account
    v = dq_account.setting("look")
    return v if v in dq_account.LOOKS else "light"


templates.env.globals["bk_look"] = _bk_look


_bk_usd_cache = {"at": 0.0, "on": False, "rate": 0.0}


def _bk_usd_state():
    import time as _t
    if _t.time() - _bk_usd_cache["at"] > 2:
        from engine import dq_account, toast
        on = dq_account.setting("usd") == "1"
        _bk_usd_cache.update(at=_t.time(), on=on,
                             rate=toast.rates()["usd_per_1000_chips"] / 1000 if on else 0.0)
    return _bk_usd_cache


def _bk_usd_on() -> bool:
    """Whether Show Dollars is on."""
    return _bk_usd_state()["on"]


def _bk_usd_rate() -> float:
    """Dollars per buck at today's rates (0 when Show Dollars is off)."""
    return _bk_usd_state()["rate"]


templates.env.globals["bk_usd_on"] = _bk_usd_on
templates.env.globals["bk_usd_rate"] = _bk_usd_rate


@router.post("/biscuit/usd")
async def book_usd(request: Request):
    """Show or hide dollar values beside bucks."""
    from starlette.responses import RedirectResponse
    from engine import dq_account
    form = await request.form()
    back, _ = _bk_back(form)
    dq_account.set_setting("usd", "1" if form.get("usd") == "1" else "0")
    _bk_usd_cache["at"] = 0.0
    return RedirectResponse(back, status_code=303)


@router.get("/biscuit/events.csv")
def book_events_csv():
    """The research log as a spreadsheet."""
    import csv
    import io
    from starlette.responses import Response
    from engine import dq_account
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "time", "event", "session_id", "hooks", "data"])
    for e in dq_account.events():
        w.writerow([e["id"], f"{e['ts']:.3f}", e["event"], e["session_id"], e["hooks"], e["data"]])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=biscuit_events.csv"})


def _bk_contrast(a, b):
    """WCAG contrast ratio of two hex colors."""
    def lum(h):
        h = h.lstrip("#")
        c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return round((hi + 0.05) / (lo + 0.05), 1)


#: Biscuit's color tokens, as set in templates/_book_kit.html.
BISCUIT_COLORS = [
    ("--bk-surface", "#edf1f6", "Page of the app: a cool light gray"),
    ("--bk-surface-container", "#ffffff", "Cards: games, boosts, markets, tickets, the slip"),
    ("--bk-surface-container-high", "#f3f6fa", "Price buttons at rest, table headings, quick amounts"),
    ("--bk-surface-container-highest", "#e4eaf2", "Hover, and bar tracks"),
    ("--bk-outline", "#6b7c91", "Borders of text inputs (3 to 1 or more on a card)"),
    ("--bk-band", "#0b1b2e", "Logo navy: the band, card headings, a picked price"),
    ("--bk-on-surface", "#0b1b2e", "Main text"),
    ("--bk-on-surface-variant", "#33465c", "Second text: matchups, legs, notes"),
    ("--bk-on-surface-muted", "#5a6c82", "Column headings, labels and fine print"),
    ("--bk-gold", "#f5bc1c", "Coin gold: the main button, the balance, boost prices, the current tab. Navy text on it"),
    ("--bk-primary", "#0b7a69", "Teal: Yes, money won, links, the focus ring"),
    ("--bk-error", "#b23c27", "Coral: No, money lost, a price that fell"),
    ("--bk-boost", "#8a5a00", "Gold text on white: boost tags and prize pools"),
]
#: The dark look, chosen on the account page.
BISCUIT_COLORS_DARK = [
    ("--bk-surface", "#08111d", "Page of the app"),
    ("--bk-surface-container", "#0f1b2b", "Cards"),
    ("--bk-surface-container-high", "#172638", "Price buttons at rest, table headings"),
    ("--bk-band", "#050b14", "The band and card headings"),
    ("--bk-selected", "#f5bc1c", "A picked price: gold, with navy text"),
    ("--bk-on-surface", "#f2f5f9", "Main text"),
    ("--bk-on-surface-variant", "#c3cfdd", "Second text"),
    ("--bk-on-surface-muted", "#8c9db2", "Column headings, labels and fine print"),
    ("--bk-primary", "#35d6b8", "Teal: Yes, money won, links"),
    ("--bk-error", "#ff8b74", "Coral: No, money lost"),
    ("--bk-boost", "#f5bc1c", "Gold: boost tags and prize pools"),
]


_bk_abbr_cache: dict = {}


def _bk_mark(team: str) -> dict:
    """A team's small badge in Biscuit: its first color and its abbreviation
    (initials when the school has none on file)."""
    cols = _team_colors(team or "") or []
    bg = cols[0] if cols else "#252d40"
    words = [w for w in re.split(r"[\s\-]+", team or "") if w and w.lower() not in ("of", "the", "at", "and", "&")]
    mono = (words[0][:3] if len(words) == 1 else "".join(w[0] for w in words[:3])).upper() if words else ""
    if team not in _bk_abbr_cache:
        ab = ""
        try:
            path = _team_file_index().get(team)
            if path:
                import json as _json
                with open(path) as f:
                    ab = ((_json.load(f).get("team_info") or {}).get("abbreviation") or "").strip().upper()
        except Exception:
            ab = ""
        _bk_abbr_cache[team] = ab
    mono = _bk_abbr_cache[team] or mono
    slug = _bk_logo_map().get(team or "")
    return {"bg": bg, "fg": "#ffffff" if _bk_contrast(bg, "#ffffff") >= 4.5 else "#0b0e14", "mono": mono,
            "logo": f"/stats/static/logos/{slug}.webp" if slug else ""}


_BK_LOGOS: dict = {}


def _bk_logo_map() -> dict:
    """School name to logo file (data/team_logos.json; art from the tennis sim)."""
    if not _BK_LOGOS:
        import json as _json
        import os as _os
        path = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "data", "team_logos.json")
        try:
            with open(path) as f:
                _BK_LOGOS.update(_json.load(f))
        except (OSError, ValueError):
            _logger.warning("team logo map could not be read: %s", path, exc_info=True)
            _BK_LOGOS["_"] = ""
    return _BK_LOGOS


templates.env.globals["bk_mark"] = _bk_mark


def _bk_px(decimal, fmt="trade") -> str:
    """A price as Biscuit shows it: a return multiplier (1.92x) or American odds."""
    try:
        d = float(decimal)
    except (TypeError, ValueError):
        return ""
    return f"{d:.2f}x" if fmt == "trade" else _american(d)


def _bk_imp(decimal, places=0) -> str:
    """The chance a price implies, as a percent: 1 over the multiplier."""
    try:
        return f"{100 / float(decimal):.{places}f}%"
    except (TypeError, ValueError, ZeroDivisionError):
        return ""


templates.env.globals["bk_px"] = _bk_px
templates.env.globals["bk_imp"] = _bk_imp


@router.get("/biscuit/style", response_class=HTMLResponse)
def book_style(request: Request):
    """Biscuit's style guide, built from the same parts the app uses."""
    colors = [{"token": t, "hex": h, "use": u, "on_bg": _bk_contrast(h, "#edf1f6"),
               "on_panel": _bk_contrast(h, "#ffffff")} for t, h, u in BISCUIT_COLORS]
    colors_dark = [{"token": t, "hex": h, "use": u, "on_bg": _bk_contrast(h, "#08111d"),
                    "on_panel": _bk_contrast(h, "#0f1b2b")} for t, h, u in BISCUIT_COLORS_DARK]
    sample = {"id": 0, "status": "won", "stake": 25_000, "to_win": 31_250, "payout": 56_250,
              "odds": 2.25, "legs": [{"label": "Cornell to win", "odds": 2.25, "result": "won",
                                      "matchup": "Arizona at Cornell", "final": "Arizona 31, Cornell 40.5"}]}
    from engine import dq_account
    return templates.TemplateResponse("book_style.html", _ctx(
        request, section="college", colors=colors, colors_dark=colors_dark, sample=sample,
        status=dq_account.status(won=6_200_000), tiers=dq_account.TIERS, odds_fmt="trade",
    ))


@router.get("/biscuit", response_class=HTMLResponse)
def book_account(request: Request):
    """The lifetime account: every season and dynasty together."""
    from engine import dq_account
    life = dq_account.lifetime()
    curve = life["curve"]
    pts = ""
    if len(curve) > 1:
        vals = [c["balance"] for c in curve]
        lo, hi = min(vals), max(vals)
        span = (hi - lo) or 1
        n = len(vals) - 1
        pts = " ".join(f"{i * 600 / n:.1f},{150 - (v - lo) * 140 / span:.1f}" for i, v in enumerate(vals))
    live = _get_api()["sessions"]
    for s in life["seasons"]:
        s["live"] = s["session_id"] in live
    saves = _find_all_sessions()
    saves.sort(key=lambda r: (r["session_id"] not in live, -(r.get("games_played") or 0)))
    for r in saves:
        r["live"] = r["session_id"] in live
    open_by = {}
    for b in dq_account.open_bets():
        open_by[b["session_id"]] = open_by.get(b["session_id"], 0) + 1
    for p_ in dq_account.positions(status="open"):
        open_by[p_["session_id"]] = open_by.get(p_["session_id"], 0) + 1
    for e in dq_account.entries(status="open"):
        open_by[e["session_id"]] = open_by.get(e["session_id"], 0) + 1
    for r in saves:
        r["open"] = open_by.get(r["session_id"], 0)
    led = dq_account.ledger(limit=12)
    from engine import toast
    return templates.TemplateResponse("book_account.html", _ctx(
        request, section="biscuit",
        toast=toast.wallet(), usd=toast.report(), ps=_pt_summary(), fx_hist=toast.history(8), jelly=toast.plans(),
        usd_days=toast.usd_days(7), usd_mode=toast.FX_MODE, show_usd=dq_account.setting("usd") == "1",
        jelly_parts=toast.JELLY_PARTS, chips_per_toast=toast.CHIPS_PER_TOAST,
        fx_low=min([h["peg"] for h in toast.history(200)] or [1.0]), life=life, curve_points=pts, saves=saves, ledger=led,
        since_text=__import__("datetime").datetime.fromtimestamp(life["since"]).strftime("%B %-d, %Y"),
        recent=dq_account.bets(limit=60), deposit_step=dq_account.DEPOSIT_STEP,
        hooks=dq_account.setting("hooks") == "1", logging_on=dq_account.setting("log") == "1",
        odds_fmt=dq_account.setting("odds") if dq_account.setting("odds") in dq_account.ODDS_FORMATS else "trade",
        event_count=len(dq_account.events()),
        status=dq_account.status(), tiers=dq_account.TIERS,
        err=request.query_params.get("err"), ok=request.query_params.get("ok"),
    ))


# ── DYNASTY DATA ─────────────────────────────────────────────────────────

@router.get("/college/{session_id}/data", response_class=HTMLResponse)
def college_data(request: Request, session_id: str):
    api = _get_api()
    sess = api["get_session"](session_id)
    season = api["require_season"](sess)
    dynasty = sess.get("dynasty")
    from stats_site.data_export import TABLES
    weeks = sorted({g.week for g in season.schedule if g.completed})
    return templates.TemplateResponse("college/data.html", _ctx(
        request, section="college", session_id=session_id,
        season_name=getattr(season, "name", "Season"),
        dynasty_name=dynasty.dynasty_name if dynasty else None,
        year=dynasty.current_year if dynasty else None,
        data_base=_data_base(request, session_id), weeks=weeks,
        teams=sorted(season.teams),
        data_tables={k: v for k, v in TABLES.items() if not k.startswith("analytics_")},
        analytics_tables={k: v for k, v in TABLES.items() if k.startswith("analytics_")},
    ))


@router.get("/college/{session_id}/data/download")
async def college_data_download(request: Request, session_id: str):
    """Download the whole season as a save file that opens on the Saves page."""
    from starlette.background import BackgroundTask
    from starlette.responses import FileResponse
    from api import sim_jobs
    from engine import live_saves
    api = _get_api()
    sess = await run_in_threadpool(api["get_session"], session_id)
    if sim_jobs.running(session_id):
        raise HTTPException(409, "A sim is running for this season. Download it when the games finish.")
    try:
        path, filename = await run_in_threadpool(live_saves.write_file, session_id, sess)
    except live_saves.SaveError as exc:
        raise HTTPException(400, str(exc))
    return FileResponse(path, media_type="application/octet-stream", filename=filename,
                        background=BackgroundTask(os.unlink, path))


@router.post("/saves/open")
async def saves_open_file(request: Request):
    """Open a downloaded save file as a new playable season."""
    import shutil
    import tempfile
    import uuid
    from urllib.parse import quote
    from starlette.responses import RedirectResponse
    from engine import live_saves
    form = await request.form()
    upload = form.get("file")
    if upload is None or not getattr(upload, "filename", ""):
        return RedirectResponse("/stats/saves?err=" + quote("Choose a save file first."), status_code=303)
    fd, path = tempfile.mkstemp(prefix="viperball_open_", suffix=".gz")
    try:
        with os.fdopen(fd, "wb") as out:
            await run_in_threadpool(shutil.copyfileobj, upload.file, out)
        sid = str(uuid.uuid4())
        try:
            session = await run_in_threadpool(live_saves.read_file, path, sid)
        except live_saves.SaveError as exc:
            return RedirectResponse("/stats/saves?err=" + quote(str(exc)), status_code=303)
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
    _get_api()["sessions"][sid] = session
    dest = f"/stats/dynasty/{sid}/" if session.get("dynasty") is not None else f"/stats/college/{sid}/"
    return RedirectResponse(dest + "?ok=" + quote("Save opened"), status_code=303)


# ── PRO LEAGUES ──────────────────────────────────────────────────────────

@router.get("/pro/", response_class=HTMLResponse)
def pro_index(request: Request):
    sessions = _find_all_pro_sessions()
    from engine.pro_league import ALL_LEAGUE_CONFIGS
    leagues = [(k, c.league_name) for k, c in ALL_LEAGUE_CONFIGS.items()]
    return templates.TemplateResponse("pro/index.html", _ctx(
        request, section="pro", sessions=sessions, leagues=leagues,
    ))


@router.get("/pro/{league}/{session_id}/", response_class=HTMLResponse)
def pro_season(request: Request, league: str, session_id: str):
    api = _get_api()
    key = f"{league.lower()}_{session_id}"
    season = api["pro_sessions"].get(key)
    if not season:
        raise HTTPException(404, "Pro league session not found")

    standings = season.get_standings()
    status = season.get_status()

    return templates.TemplateResponse("pro/season.html", _ctx(
        request, section="pro", league=league, session_id=session_id,
        standings=standings, status=status,
        league_name=season.config.league_name,
    ))


@router.get("/pro/{league}/{session_id}/schedule", response_class=HTMLResponse)
def pro_schedule(request: Request, league: str, session_id: str, week: str = ""):
    # week is a number or "all" (every week on one page).
    week = int(week) if week.isdigit() else 0
    api = _get_api()
    key = f"{league.lower()}_{session_id}"
    season = api["pro_sessions"].get(key)
    if not season:
        raise HTTPException(404, "Pro league session not found")

    schedule = season.get_schedule()

    return templates.TemplateResponse("pro/schedule.html", _ctx(
        request, section="pro", league=league, session_id=session_id,
        schedule=schedule, selected_week=week,
        league_name=season.config.league_name,
    ))


@router.get("/pro/{league}/{session_id}/game/{week}/{matchup}", response_class=HTMLResponse)
def pro_game(request: Request, league: str, session_id: str, week: int, matchup: str):
    api = _get_api()
    key = f"{league.lower()}_{session_id}"
    season = api["pro_sessions"].get(key)
    if not season:
        raise HTTPException(404, "Pro league session not found")

    box = season.get_box_score(week, matchup)
    if not box:
        raise HTTPException(404, "Game not found")

    _normalize_box_score_stats(box)

    # Generate game analysis if full result available
    analysis_text = None
    fr = box.get("result") if isinstance(box, dict) else None
    if isinstance(fr, dict) and fr:
        try:
            from analyze_game import analyze_game_data
            analysis_text = analyze_game_data(fr)
        except Exception:
            pass

    # The college benchmark helper reads college schedules; a pro season keeps
    # its schedule as weeks of matchups, so it raised and the page gave a 500.
    try:
        benchmarks = _game_benchmarks_from_season(season)
    except (AttributeError, TypeError):
        benchmarks = {}

    _home_key = box.get("home_key", "") if isinstance(box, dict) else getattr(box, "home_key", "")
    return templates.TemplateResponse("pro/game.html", _ctx(
        request, section="pro", league=league, session_id=session_id,
        box=box, week=week, matchup=matchup, fw=width_report.game_report(fr),
        league_name=season.config.league_name,
        analysis_text=analysis_text,
        stadium_url=_stadium_url_for(_home_key),
        benchmarks=benchmarks,
    ))


@router.get("/pro/{league}/{session_id}/team/{team_key}", response_class=HTMLResponse)
def pro_team(request: Request, league: str, session_id: str, team_key: str):
    api = _get_api()
    key = f"{league.lower()}_{session_id}"
    season = api["pro_sessions"].get(key)
    if not season:
        raise HTTPException(404, "Pro league session not found")

    detail = season.get_team_detail(team_key)
    if not detail:
        raise HTTPException(404, f"Team '{team_key}' not found")

    return templates.TemplateResponse("pro/team.html", _ctx(
        request, section="pro", league=league, session_id=session_id,
        team=detail, team_key=team_key,
        league_name=season.config.league_name,
        stadium_url=_stadium_url_for(team_key),
        banner_url=_banner_url_for(team_key),
    ))


@router.get("/pro/{league}/{session_id}/team-stats", response_class=HTMLResponse)
def pro_team_stats(request: Request, league: str, session_id: str, sort: str = "total_yards", division: str = ""):
    api = _get_api()
    key = f"{league.lower()}_{session_id}"
    season = api["pro_sessions"].get(key)
    if not season:
        raise HTTPException(404, "Pro league session not found")

    # Aggregate team stats from all completed game results
    # Collects both offensive (own) and defensive (opponent) stats
    team_agg = {}
    _INIT_FIELDS = {
        "games": 0,
        # Scoring
        "points_for": 0.0, "points_against": 0.0,
        # Offense
        "total_yards": 0, "total_plays": 0, "touchdowns": 0,
        "rushing_yards": 0, "rushing_carries": 0, "rushing_tds": 0,
        "kp_yards": 0, "kp_att": 0, "kp_comp": 0, "kp_tds": 0, "kp_ints": 0,
        "lateral_chains": 0, "lateral_yards": 0, "successful_laterals": 0,
        "dk_made": 0, "dk_att": 0, "pk_made": 0, "pk_att": 0,
        # Special teams offense
        "kr_yards": 0, "kr_count": 0, "kr_tds": 0,
        "pr_yards": 0, "pr_count": 0, "pr_tds": 0,
        "muffs": 0,
        # Defense (opponent stats)
        "opp_total_yards": 0, "opp_total_plays": 0, "opp_touchdowns": 0,
        "opp_rushing_yards": 0, "opp_rushing_carries": 0, "opp_rushing_tds": 0,
        "opp_kp_yards": 0, "opp_kp_att": 0, "opp_kp_comp": 0, "opp_kp_tds": 0, "opp_kp_ints": 0,
        "opp_lateral_yards": 0, "opp_lateral_chains": 0,
        # Special teams defense
        "opp_kr_yards": 0, "opp_kr_count": 0, "opp_kr_tds": 0,
        "opp_pr_yards": 0, "opp_pr_count": 0, "opp_pr_tds": 0,
        # Turnovers
        "fumbles": 0, "tod": 0,
        "opp_fumbles": 0, "opp_tod": 0,
        # Penalties
        "penalties": 0, "penalty_yards": 0,
        "opp_penalties": 0, "opp_penalty_yards": 0,
        # Efficiency / Delta / Bonus
        "delta_yards": 0, "delta_drives": 0, "delta_scores": 0,
        "pp_drives": 0, "pp_scores": 0, "opp_pp_drives": 0, "opp_pp_scores": 0,
        "bonus_possessions": 0, "bonus_scores": 0, "bonus_yards": 0,
        "epa": 0, "viper_eff_sum": 0, "team_rating_sum": 0,
        "viper_eff_n": 0, "team_rating_n": 0,
        "down_4_att": 0, "down_4_conv": 0,
        "down_5_att": 0, "down_5_conv": 0,
        "down_6_att": 0, "down_6_conv": 0,
    }
    for week_num, week_games in season.results.items():
        for matchup_key, game in week_games.items():
            result = game.get("result", {})
            stats = result.get("stats", {})
            for side, opp_side in [("home", "away"), ("away", "home")]:
                t_key = game.get(f"{side}_key", "")
                t_name = game.get(f"{side}_name", t_key)
                s = stats.get(side)
                opp_s = stats.get(opp_side)
                if not s or not t_key:
                    continue
                div = season._get_division_for_key(t_key)
                if division and div != division:
                    continue
                if t_key not in team_agg:
                    team_agg[t_key] = {"team_key": t_key, "team": t_name, "division": div, **{k: v for k, v in _INIT_FIELDS.items()}}
                a = team_agg[t_key]
                a["games"] += 1

                # Scoring
                my_score = game.get(f"{side}_score", 0) or 0
                opp_score = game.get(f"{opp_side}_score", 0) or 0
                a["points_for"] += my_score
                a["points_against"] += opp_score

                # ── Offensive stats ──
                a["total_yards"] += s.get("total_yards", 0)
                a["total_plays"] += s.get("total_plays", 0)
                a["touchdowns"] += s.get("touchdowns", 0)
                a["rushing_yards"] += s.get("rushing_yards", 0)
                a["rushing_carries"] += s.get("rushing_carries", 0)
                a["rushing_tds"] += s.get("rushing_touchdowns", 0)
                a["kp_yards"] += s.get("kick_pass_yards", 0)
                a["kp_att"] += s.get("kick_passes_attempted", 0)
                a["kp_comp"] += s.get("kick_passes_completed", 0)
                a["kp_tds"] += s.get("kick_pass_tds", 0)
                a["kp_ints"] += s.get("kick_pass_interceptions", 0)
                a["lateral_chains"] += s.get("lateral_chains", 0)
                a["lateral_yards"] += s.get("lateral_yards", 0)
                a["successful_laterals"] += s.get("successful_laterals", 0)
                a["dk_made"] += s.get("drop_kicks_made", 0)
                a["dk_att"] += s.get("drop_kicks_attempted", 0)
                a["pk_made"] += s.get("place_kicks_made", 0)
                a["pk_att"] += s.get("place_kicks_attempted", 0)

                # ── Special teams offense ──
                a["kr_yards"] += s.get("kick_return_yards", 0)
                a["kr_count"] += s.get("kick_returns", 0)
                a["kr_tds"] += s.get("kick_return_tds", 0)
                a["pr_yards"] += s.get("punt_return_yards", 0)
                a["pr_count"] += s.get("punt_returns", 0)
                a["pr_tds"] += s.get("punt_return_tds", 0)
                a["muffs"] += s.get("muffs", 0)

                # ── Defensive stats (opponent offensive numbers) ──
                if opp_s:
                    a["opp_total_yards"] += opp_s.get("total_yards", 0)
                    a["opp_total_plays"] += opp_s.get("total_plays", 0)
                    a["opp_touchdowns"] += opp_s.get("touchdowns", 0)
                    a["opp_rushing_yards"] += opp_s.get("rushing_yards", 0)
                    a["opp_rushing_carries"] += opp_s.get("rushing_carries", 0)
                    a["opp_rushing_tds"] += opp_s.get("rushing_touchdowns", 0)
                    a["opp_kp_yards"] += opp_s.get("kick_pass_yards", 0)
                    a["opp_kp_att"] += opp_s.get("kick_passes_attempted", 0)
                    a["opp_kp_comp"] += opp_s.get("kick_passes_completed", 0)
                    a["opp_kp_tds"] += opp_s.get("kick_pass_tds", 0)
                    a["opp_kp_ints"] += opp_s.get("kick_pass_interceptions", 0)
                    a["opp_lateral_yards"] += opp_s.get("lateral_yards", 0)
                    a["opp_lateral_chains"] += opp_s.get("lateral_chains", 0)
                    a["opp_kr_yards"] += opp_s.get("kick_return_yards", 0)
                    a["opp_kr_count"] += opp_s.get("kick_returns", 0)
                    a["opp_kr_tds"] += opp_s.get("kick_return_tds", 0)
                    a["opp_pr_yards"] += opp_s.get("punt_return_yards", 0)
                    a["opp_pr_count"] += opp_s.get("punt_returns", 0)
                    a["opp_pr_tds"] += opp_s.get("punt_return_tds", 0)
                    a["opp_fumbles"] += opp_s.get("fumbles_lost", 0)
                    a["opp_tod"] += opp_s.get("turnovers_on_downs", 0)
                    a["opp_penalties"] += opp_s.get("penalties", 0)
                    a["opp_penalty_yards"] += opp_s.get("penalty_yards", 0)

                # ── Turnovers / Penalties ──
                a["fumbles"] += s.get("fumbles_lost", 0)
                a["tod"] += s.get("turnovers_on_downs", 0)
                a["penalties"] += s.get("penalties", 0)
                a["penalty_yards"] += s.get("penalty_yards", 0)

                # ── Efficiency / Delta / Bonus ──
                a["delta_yards"] += s.get("delta_yards", 0)
                a["delta_drives"] += s.get("delta_drives", 0)
                a["delta_scores"] += s.get("delta_scores", 0)
                _add_pp_pk(a, s, opp_s)
                a["bonus_possessions"] += s.get("bonus_possessions", 0)
                a["bonus_scores"] += s.get("bonus_possession_scores", 0)
                a["bonus_yards"] += s.get("bonus_possession_yards", 0)
                epa_val = s.get("epa", 0)
                if isinstance(epa_val, dict):
                    a["epa"] += epa_val.get("total_epa", epa_val.get("wpa", 0))
                elif isinstance(epa_val, (int, float)):
                    a["epa"] += epa_val
                ve = s.get("viper_efficiency")
                if ve is not None:
                    a["viper_eff_sum"] += ve
                    a["viper_eff_n"] += 1
                vm = s.get("viperball_metrics", {})
                tr = vm.get("team_rating") if vm else None
                if tr is not None:
                    a["team_rating_sum"] += tr
                    a["team_rating_n"] += 1
                dc = s.get("down_conversions", {})
                for d in [4, 5, 6]:
                    dd = dc.get(d, dc.get(str(d), {}))
                    a[f"down_{d}_att"] += dd.get("attempts", 0)
                    a[f"down_{d}_conv"] += dd.get("converted", 0)

    teams = list(team_agg.values())
    for t in teams:
        n = max(1, t["games"])
        # Scoring
        t["ppg"] = round(t["points_for"] / n, 1)
        t["opp_ppg"] = round(t["points_against"] / n, 1)
        t["scoring_margin"] = round((t["points_for"] - t["points_against"]) / n, 1)
        # Offense
        t["total_yards"] = int(round(t["total_yards"]))
        t["rushing_yards"] = int(round(t.get("rushing_yards", 0)))
        t["lateral_yards"] = int(round(t.get("lateral_yards", 0)))
        t["penalty_yards"] = int(round(t.get("penalty_yards", 0)))
        t["delta_yards"] = int(round(t.get("delta_yards", 0)))
        t["bonus_yards"] = int(round(t.get("bonus_yards", 0)))
        t["kr_yards"] = int(round(t.get("kr_yards", 0)))
        t["pr_yards"] = int(round(t.get("pr_yards", 0)))
        t["opp_lateral_yards"] = int(round(t.get("opp_lateral_yards", 0)))
        t["opp_kr_yards"] = int(round(t.get("opp_kr_yards", 0)))
        t["opp_pr_yards"] = int(round(t.get("opp_pr_yards", 0)))
        t["opp_penalty_yards"] = int(round(t.get("opp_penalty_yards", 0)))
        t["avg_yards"] = round(t["total_yards"] / n, 1)
        t["avg_rushing"] = round(t["rushing_yards"] / n, 1)
        t["yards_per_play"] = round(t["total_yards"] / max(1, t["total_plays"]), 1)
        t["yards_per_carry"] = round(t["rushing_yards"] / max(1, t["rushing_carries"]), 1)
        t["kp_comp_pct"] = round(t["kp_comp"] / max(1, t["kp_att"]) * 100, 1)
        t["kp_ypg"] = round(t["kp_yards"] / n, 1)
        t["lateral_pct"] = round(t["successful_laterals"] / max(1, t["lateral_chains"]) * 100, 1)
        # Special teams offense
        t["kr_avg"] = round(t["kr_yards"] / max(1, t["kr_count"]), 1)
        t["pr_avg"] = round(t["pr_yards"] / max(1, t["pr_count"]), 1)
        t["st_return_yards"] = t["kr_yards"] + t["pr_yards"]
        t["st_return_tds"] = t["kr_tds"] + t["pr_tds"]
        # Defense
        t["opp_total_yards"] = int(round(t["opp_total_yards"]))
        t["opp_rushing_yards"] = int(round(t["opp_rushing_yards"]))
        t["opp_kp_yards"] = int(round(t["opp_kp_yards"]))
        t["opp_avg_yards"] = round(t["opp_total_yards"] / n, 1)
        t["opp_yards_per_play"] = round(t["opp_total_yards"] / max(1, t["opp_total_plays"]), 1)
        t["opp_avg_rushing"] = round(t["opp_rushing_yards"] / n, 1)
        t["opp_yards_per_carry"] = round(t["opp_rushing_yards"] / max(1, t["opp_rushing_carries"]), 1)
        t["opp_kp_ypg"] = round(t["opp_kp_yards"] / n, 1)
        t["opp_kp_comp_pct"] = round(t["opp_kp_comp"] / max(1, t["opp_kp_att"]) * 100, 1)
        # Special teams defense
        t["opp_kr_avg"] = round(t["opp_kr_yards"] / max(1, t["opp_kr_count"]), 1)
        t["opp_pr_avg"] = round(t["opp_pr_yards"] / max(1, t["opp_pr_count"]), 1)
        t["opp_st_return_yards"] = t["opp_kr_yards"] + t["opp_pr_yards"]
        t["opp_st_return_tds"] = t["opp_kr_tds"] + t["opp_pr_tds"]
        # Turnovers
        t["turnovers_lost"] = t["fumbles"] + t["tod"] + t["kp_ints"]
        t["takeaways"] = t["opp_fumbles"] + t["opp_tod"] + t["opp_kp_ints"]
        t["turnover_margin"] = t["takeaways"] - t["turnovers_lost"]
        # Efficiency
        t["avg_epa"] = round(t["epa"] / n, 2)
        t["avg_team_rating"] = round(t["team_rating_sum"] / max(1, t["team_rating_n"]), 1) if t["team_rating_n"] else 0
        t["avg_viper_eff"] = round(t["viper_eff_sum"] / max(1, t["viper_eff_n"]), 3) if t["viper_eff_n"] else 0
        for d in [4, 5, 6]:
            att = t[f"down_{d}_att"]
            conv = t[f"down_{d}_conv"]
            t[f"down_{d}_rate"] = round(conv / max(1, att) * 100, 1) if att > 0 else 0.0
        t["kill_rate"] = round(t["delta_scores"] / max(1, t["delta_drives"]) * 100, 1) if t["delta_drives"] > 0 else None
        _pp_pk_rates(t)
        rec = season.standings.get(t["team_key"])
        if rec:
            t["wins"] = rec.wins
            t["losses"] = rec.losses
        else:
            t["wins"] = 0
            t["losses"] = 0

    from stats_site import delta_skill
    delta_skill.attach(teams, delta_skill.estimates(
        (g.get("home_key", ""), g.get("away_key", ""), g.get("result"))
        for wk in season.results.values() for g in wk.values()), key="team_key")

    # Some defensive categories are "lower is better"
    _LOWER_IS_BETTER = {
        "opp_ppg", "opp_total_yards", "opp_avg_yards", "opp_yards_per_play",
        "opp_rushing_yards", "opp_avg_rushing", "opp_yards_per_carry",
        "opp_kp_yards", "opp_kp_ypg", "opp_kp_comp_pct", "opp_touchdowns",
        "opp_rushing_tds", "opp_kp_tds",
        "opp_st_return_yards", "opp_kr_avg",
        "turnovers_lost",
    }
    valid_sorts = {
        "total_yards": "total_yards", "avg_yards": "avg_yards",
        "touchdowns": "touchdowns", "rushing_yards": "rushing_yards",
        "kp_yards": "kp_yards", "lateral_yards": "lateral_yards",
        "epa": "epa", "avg_epa": "avg_epa",
        "avg_team_rating": "avg_team_rating", "avg_viper_eff": "avg_viper_eff",
        "delta_yards": "delta_yards", "fumbles": "fumbles",
        "est_ppo": "est_ppo", "est_ppd": "est_ppd", "est_pko": "est_pko", "est_pkd": "est_pkd",
        "penalties": "penalties", "yards_per_play": "yards_per_play",
        "bonus_possessions": "bonus_possessions",
        "ppg": "ppg", "scoring_margin": "scoring_margin",
        "opp_ppg": "opp_ppg",
        "opp_total_yards": "opp_total_yards", "opp_avg_yards": "opp_avg_yards",
        "opp_yards_per_play": "opp_yards_per_play", "opp_touchdowns": "opp_touchdowns",
        "opp_rushing_yards": "opp_rushing_yards", "opp_avg_rushing": "opp_avg_rushing",
        "opp_kp_yards": "opp_kp_yards", "opp_kp_ypg": "opp_kp_ypg", "opp_kp_comp_pct": "opp_kp_comp_pct",
        "st_return_yards": "st_return_yards", "kr_avg": "kr_avg", "pr_avg": "pr_avg",
        "opp_st_return_yards": "opp_st_return_yards", "opp_kr_avg": "opp_kr_avg",
        "turnover_margin": "turnover_margin", "takeaways": "takeaways", "turnovers_lost": "turnovers_lost",
        "penalty_yards": "penalty_yards", "opp_penalties": "opp_penalties",
    }
    sort_key = valid_sorts.get(sort, "total_yards")
    reverse = sort_key not in _LOWER_IS_BETTER
    teams.sort(key=lambda x: x.get(sort_key, 0), reverse=reverse)

    divisions = sorted(season.config.divisions.keys()) if season.config.divisions else []

    benchmarks = _compute_benchmarks(teams, [
        "epa", "avg_epa", "avg_team_rating", "avg_viper_eff",
        "yards_per_play",
    ])

    return templates.TemplateResponse("pro/team_stats.html", _ctx(
        request, section="pro", league=league, session_id=session_id,
        teams=teams, sort=sort, division=division,
        divisions=divisions,
        league_name=season.config.league_name,
        benchmarks=benchmarks,
    ))


@router.get("/pro/{league}/{session_id}/playoffs", response_class=HTMLResponse)
def pro_playoffs(request: Request, league: str, session_id: str):
    api = _get_api()
    key = f"{league.lower()}_{session_id}"
    season = api["pro_sessions"].get(key)
    if not season:
        raise HTTPException(404, "Pro league session not found")

    bracket = season.get_playoff_bracket() if season.phase in ("playoffs", "completed") else {}

    return templates.TemplateResponse("pro/playoffs.html", _ctx(
        request, section="pro", league=league, session_id=session_id,
        bracket=bracket,
        champion=season.champion,
        champion_name=season.teams[season.champion].name if season.champion in season.teams else None,
        phase=season.phase,
        league_name=season.config.league_name,
    ))


@router.get("/pro/{league}/{session_id}/stats", response_class=HTMLResponse)
def pro_stats(request: Request, league: str, session_id: str, category: str = "all"):
    api = _get_api()
    key = f"{league.lower()}_{session_id}"
    season = api["pro_sessions"].get(key)
    if not season:
        raise HTTPException(404, "Pro league session not found")

    leaders = season.get_stat_leaders(category)

    return templates.TemplateResponse("pro/stats.html", _ctx(
        request, section="pro", league=league, session_id=session_id,
        leaders=leaders, category=category,
        league_name=season.config.league_name,
    ))


@router.get("/pro/{league}/{session_id}/player/{team_key}/{player_name}", response_class=HTMLResponse)
def pro_player(request: Request, league: str, session_id: str, team_key: str, player_name: str):
    api = _get_api()
    key = f"{league.lower()}_{session_id}"
    season = api["pro_sessions"].get(key)
    if not season:
        raise HTTPException(404, "Pro league session not found")

    # Find the team and player
    team = season.teams.get(team_key)
    if not team:
        raise HTTPException(404, f"Team '{team_key}' not found")

    player = None
    for p in getattr(team, "players", []):
        if p.name == player_name:
            player = p
            break
    if not player:
        raise HTTPException(404, f"Player '{player_name}' not found on {team_key}")

    # Build player card
    card = None
    try:
        from engine.player_card import player_to_card
        pc = player_to_card(player, team_key)
        card = pc.to_dict()
    except Exception:
        pass

    # Build season stats from completed games
    season_totals = {
        "games": 0, "touches": 0, "yards": 0, "rushing_yards": 0,
        "lateral_yards": 0, "tds": 0, "fumbles": 0, "laterals_thrown": 0,
        "kick_att": 0, "kick_made": 0, "pk_att": 0, "pk_made": 0,
        "dk_att": 0, "dk_made": 0, "tackles": 0, "tfl": 0, "sacks": 0,
        "hurries": 0, "kick_pass_yards": 0, "kick_pass_tds": 0,
        "kick_pass_receiving_yards": 0, "kick_pass_receiving_tds": 0,
        "kick_passes_thrown": 0, "kick_passes_completed": 0,
        "kick_return_yards": 0, "punt_return_yards": 0,
        "rush_carries": 0, "rushing_tds": 0,
        "lateral_receptions": 0, "lateral_assists": 0, "lateral_tds": 0,
        "kick_pass_interceptions_thrown": 0, "kick_pass_receptions": 0,
        "kick_pass_ints": 0,
        "kick_returns": 0, "kick_return_tds": 0,
        "punt_returns": 0, "punt_return_tds": 0,
        "muffs": 0, "st_tackles": 0,
        "keeper_tackles": 0, "keeper_bells": 0,
        "kick_deflections": 0, "coverage_snaps": 0,
        "keeper_return_yards": 0,
        "points_allowed_in_coverage": 0.0,
        "completions_allowed_in_coverage": 0,
        "blocks": 0, "pancakes": 0,
        "offensive_snaps": 0, "defensive_snaps": 0,
        "wpa": 0.0, "plays_involved": 0, "conversions": 0, "stops": 0,
        "discounts": 0, "marks": 0, "free_kicks_attempted": 0, "free_kicks_made": 0,
    }
    game_log = []
    _ACCUM_STATS = [
        "touches", "yards", "rushing_yards", "lateral_yards",
        "tds", "fumbles", "laterals_thrown",
        "kick_att", "kick_made", "pk_att", "pk_made",
        "dk_att", "dk_made", "tackles", "tfl", "sacks",
        "hurries", "kick_pass_yards", "kick_pass_tds",
        "kick_pass_receiving_yards", "kick_pass_receiving_tds",
        "kick_passes_thrown", "kick_passes_completed",
        "kick_return_yards", "punt_return_yards",
        "rush_carries", "rushing_tds",
        "lateral_receptions", "lateral_assists", "lateral_tds",
        "kick_pass_interceptions_thrown", "kick_pass_receptions",
        "kick_pass_ints",
        "kick_returns", "kick_return_tds",
        "punt_returns", "punt_return_tds",
        "muffs", "st_tackles",
        "keeper_tackles", "keeper_bells",
        "kick_deflections", "coverage_snaps",
        "keeper_return_yards",
        "points_allowed_in_coverage",
        "completions_allowed_in_coverage",
        "blocks", "pancakes",
        "offensive_snaps", "defensive_snaps",
        "wpa", "plays_involved", "conversions", "stops",
        "discounts", "marks", "free_kicks_attempted", "free_kicks_made",
    ]
    for week_num, week_games in season.results.items():
        for matchup_key, game_data in week_games.items():
            if not game_data:
                continue
            home_key = game_data.get("home_key", "")
            away_key = game_data.get("away_key", "")
            if home_key != team_key and away_key != team_key:
                continue
            side = "home" if home_key == team_key else "away"
            opp_side = "away" if side == "home" else "home"
            opponent_key = game_data.get(f"{opp_side}_key", "")
            opponent_name = game_data.get(f"{opp_side}_name", opponent_key)
            result = game_data.get("result", {})
            ps = result.get("player_stats", {}).get(side, [])
            for pg in ps:
                if pg.get("name") == player_name:
                    pg = with_split(pg)
                    home_score = game_data.get("home_score", 0)
                    away_score = game_data.get("away_score", 0)
                    my_score = home_score if side == "home" else away_score
                    opp_score = away_score if side == "home" else home_score
                    entry = {
                        "week": week_num,
                        "opponent": opponent_name,
                        "opponent_key": opponent_key,
                        "is_home": side == "home",
                        "won": my_score > opp_score,
                        "team_score": my_score,
                        "opp_score": opp_score,
                    }
                    entry.update(pg)
                    game_log.append(entry)
                    season_totals["games"] += 1
                    for stat in _ACCUM_STATS:
                        season_totals[stat] += pg.get(stat, 0)
                    break

    for _yk in ("yards", "rushing_yards", "lateral_yards", "kick_pass_yards", "kick_pass_receiving_yards",
                "kick_return_yards", "punt_return_yards", "keeper_return_yards"):
        season_totals[_yk] = int(round(season_totals.get(_yk, 0)))
    season_totals["ypc"] = round(
        season_totals["rushing_yards"] / max(1, season_totals["touches"]), 1
    )
    season_totals["yards_per_touch"] = season_totals["ypc"]
    season_totals["kp_pct"] = round(
        season_totals["kick_passes_completed"] / max(1, season_totals["kick_passes_thrown"]) * 100, 1
    )
    season_totals["kick_pct"] = round(
        season_totals["kick_made"] / max(1, season_totals["kick_att"]) * 100, 1
    )
    season_totals["total_return_yards"] = (
        season_totals["kick_return_yards"] + season_totals["punt_return_yards"]
    )
    season_totals["kick_return_avg"] = round(
        season_totals["kick_return_yards"] / max(1, season_totals["kick_returns"]), 1
    )
    season_totals["punt_return_avg"] = round(
        season_totals["punt_return_yards"] / max(1, season_totals["punt_returns"]), 1
    )
    # Keeper analytics
    if season_totals.get("coverage_snaps", 0) >= 10:
        from engine.awards import _compute_kpr, _compute_keeper_pac
        season_totals["kpr"] = _compute_kpr(season_totals)
        season_totals["keeper_pac"] = _compute_keeper_pac(season_totals)
    else:
        season_totals["kpr"] = 0.0
        season_totals["keeper_pac"] = 0.0

    team_name = team.name
    division = season._get_division_for_key(team_key)

    _pid = getattr(player, "player_id", "")
    _face_src = _face_url_for(_pid, team_name or team_key, getattr(team, "players", [])) if _pid else None

    return templates.TemplateResponse("pro/player.html", _ctx(
        request, section="pro", league=league, session_id=session_id,
        player=player, card=card,
        team_key=team_key, team_name=team_name,
        division=division,
        league_name=season.config.league_name,
        game_log=sorted(game_log, key=lambda g: g["week"]),
        season_totals=season_totals, face_src=_face_src,
        stadium_url=_stadium_url_for(team_key),
    ))


# ── WVL — Career League (CVL graduates continue their careers) ──────────
# The /stats WVL section reads the DB-backed WVLCareerLeague produced by the
# SPA. Same player cards, careers persist; these pages are read-only display.

@router.get("/wvl/", response_class=HTMLResponse)
def wvl_index(request: Request):
    leagues = _find_all_wvl_sessions()
    return templates.TemplateResponse("wvl/index.html", _ctx(
        request, section="wvl", leagues=leagues,
    ))


@router.get("/wvl/{league_id}/", response_class=HTMLResponse)
def wvl_season(request: Request, league_id: str):
    league = _get_wvl_league(league_id)
    return templates.TemplateResponse("wvl/season.html", _ctx(
        request, section="wvl", league_id=league_id,
        status=league.status(),
        standings=league.standings_table(),
        leaders=league.leaders(limit=10),
    ))


@router.get("/wvl/{league_id}/schedule", response_class=HTMLResponse)
def wvl_schedule(request: Request, league_id: str):
    league = _get_wvl_league(league_id)
    return templates.TemplateResponse("wvl/schedule.html", _ctx(
        request, section="wvl", league_id=league_id,
        status=league.status(),
        weeks=league.schedule_view(),
    ))


@router.get("/wvl/{league_id}/players", response_class=HTMLResponse)
def wvl_players(request: Request, league_id: str, sort: str = "career_yards", dir: str = "",
                q: str = "", club: str = "", status: str = ""):
    league = _get_wvl_league(league_id)
    players = league.players_view(include_retired=True)
    clubs = sorted({p.get("club") for p in players if p.get("club")})
    if club:
        players = [p for p in players if p.get("club") == club]
    if status in ("active", "retired"):
        players = [p for p in players if (p.get("status") == "retired") == (status == "retired")]
    else:
        status = ""
    if q.strip():
        t = q.strip().lower()
        players = [p for p in players if t in str(p.get("name", "")).lower() or t in str(p.get("club", "")).lower()]
    sample = players[0] if players else {}
    if sort not in sample:
        sort = "career_yards"
    if dir not in ("asc", "desc"):
        dir = "asc" if sort in ("name", "position", "club", "status", "age") else "desc"
    players = _sort_rows(players, sort, desc=(dir == "desc"))
    page_rows, pager = _paginate(players, request)
    return templates.TemplateResponse("wvl/players.html", _ctx(
        request, section="wvl", league_id=league_id,
        status=league.status(),
        players=page_rows, pager=pager, sort=sort, dir=dir, q=q.strip(),
        clubs=clubs, club=club, status_pick=status,
    ))


@router.get("/wvl/{league_id}/player/{player_id}", response_class=HTMLResponse)
def wvl_player(request: Request, league_id: str, player_id: str):
    league = _get_wvl_league(league_id)
    detail = league.player_detail(player_id)
    if detail is None:
        raise HTTPException(404, "Player not found in this league")
    return templates.TemplateResponse("wvl/player.html", _ctx(
        request, section="wvl", league_id=league_id,
        status=league.status(), p=detail,
    ))


@router.get("/wvl/{league_id}/team/{club_key}", response_class=HTMLResponse)
def wvl_team(request: Request, league_id: str, club_key: str):
    league = _get_wvl_league(league_id)
    return templates.TemplateResponse("wvl/team.html", _ctx(
        request, section="wvl", league_id=league_id,
        status=league.status(),
        roster=league.roster_view(club_key),
    ))


@router.get("/wvl/{league_id}/history", response_class=HTMLResponse)
def wvl_history(request: Request, league_id: str):
    league = _get_wvl_league(league_id)
    return templates.TemplateResponse("wvl/history.html", _ctx(
        request, section="wvl", league_id=league_id,
        status=league.status(),
        history=list(reversed(league.history)),
    ))


# ── INTERNATIONAL (FIV) ─────────────────────────────────────────────────

@router.get("/international/", response_class=HTMLResponse)
def intl_index(request: Request):
    fiv_data = _get_fiv_data()
    fiv_rankings = _get_fiv_rankings()

    rankings_list = []
    if fiv_rankings:
        rankings_list = fiv_rankings.get_ranked_list()

    try:
        from engine.fiv import _load_all_nations
        nations = sorted(((n.code, n.name) for n in _load_all_nations().values()), key=lambda x: x[1])
    except Exception:
        nations = []
    return templates.TemplateResponse("international/index.html", _ctx(
        request, section="international",
        fiv_data=fiv_data, rankings=rankings_list, nations=nations,
    ))


@router.get("/international/rankings", response_class=HTMLResponse)
def intl_rankings(request: Request, conf: str = "", q: str = ""):
    fiv_rankings = _get_fiv_rankings()
    rankings_list = []
    if fiv_rankings:
        rankings_list = fiv_rankings.get_ranked_list()
    total = len(rankings_list)

    # Confederations play the part of conferences: filter, search, then page.
    nations, confs = {}, []
    try:
        from engine.fiv import _load_all_nations, _load_config
        nations = _load_all_nations()
        confs = [(cid, c.get("full_name", cid.upper())) for cid, c in _load_config()["confederations"].items()]
    except Exception:
        pass
    if conf:
        rankings_list = [r for r in rankings_list if getattr(nations.get(r[1]), "confederation", "") == conf]
    if q.strip():
        t = q.strip().lower()
        rankings_list = [r for r in rankings_list
                         if t in r[1].lower() or t in getattr(nations.get(r[1]), "name", "").lower()]
    page_rows, pager = _paginate(rankings_list, request)

    return templates.TemplateResponse("international/rankings.html", _ctx(
        request, section="international", rankings=page_rows, pager=pager, total_nations=total,
        confederations=confs, conf=conf, q=q.strip(),
        nation_names={code: n.name for code, n in nations.items()},
    ))


@router.get("/international/confederation/{conf}", response_class=HTMLResponse)
def intl_confederation(request: Request, conf: str):
    fiv_data = _get_fiv_data()
    if not fiv_data:
        # No cycle yet: the page says so and offers to start one.
        return templates.TemplateResponse("international/confederation.html", _ctx(
            request, section="international", conf=conf, data={}, no_cycle=True,
        ))

    cc = fiv_data.get("confederations_data", {}).get(conf)
    if not cc:
        raise HTTPException(404, f"Confederation '{conf}' not found")

    return templates.TemplateResponse("international/confederation.html", _ctx(
        request, section="international", conf=conf, data=cc,
    ))


@router.get("/international/worldcup", response_class=HTMLResponse)
def intl_worldcup(request: Request):
    fiv_data = _get_fiv_data()
    if not fiv_data:
        # No cycle yet: render the World Cup page with its empty state.
        return templates.TemplateResponse("international/worldcup.html", _ctx(
            request, section="international", wc=None, fiv_data=None, no_cycle=True,
        ))

    wc = fiv_data.get("world_cup")

    return templates.TemplateResponse("international/worldcup.html", _ctx(
        request, section="international", wc=wc, fiv_data=fiv_data,
    ))


@router.get("/international/game/{match_id}", response_class=HTMLResponse)
def intl_game(request: Request, match_id: str):
    fiv_data = _get_fiv_data()
    if not fiv_data:
        raise HTTPException(404, "No active FIV cycle")

    from engine.fiv import find_match_in_cycle
    match = find_match_in_cycle(fiv_data, match_id)
    if not match:
        raise HTTPException(404, f"Match '{match_id}' not found")

    game_result = match.get("game_result", {})
    home_code = match.get("home_code", match.get("home", "?"))
    away_code = match.get("away_code", match.get("away", "?"))

    teams = fiv_data.get("national_teams", {})
    home_name = home_code
    away_name = away_code
    if isinstance(teams.get(home_code), dict):
        home_name = teams[home_code].get("nation", {}).get("name", home_code)
    if isinstance(teams.get(away_code), dict):
        away_name = teams[away_code].get("nation", {}).get("name", away_code)

    _normalize_box_score_stats(game_result)

    return templates.TemplateResponse("international/game.html", _ctx(
        request, section="international",
        match=match, gr=game_result, fw=width_report.game_report(game_result),
        home_code=home_code, away_code=away_code,
        home_name=home_name, away_name=away_name,
        stadium_url=_stadium_url_for(home_code),
    ))


@router.get("/international/worldcup/stats", response_class=HTMLResponse)
def intl_worldcup_stats(request: Request):
    fiv_data = _get_fiv_data()
    cycle = _get_fiv_cycle()
    if not fiv_data:
        return templates.TemplateResponse("international/worldcup_stats.html", _ctx(
            request, section="international",
            leaders=None, golden_boot=None, mvp=None, no_cycle=True,
        ))

    wc = fiv_data.get("world_cup")
    leaders = None
    golden_boot = wc.get("golden_boot") if wc else None
    mvp = wc.get("mvp") if wc else None

    if cycle and cycle.world_cup and cycle.world_cup.all_results:
        from engine.fiv import compute_tournament_stat_leaders
        leaders = compute_tournament_stat_leaders(cycle.world_cup.all_results)

    return templates.TemplateResponse("international/worldcup_stats.html", _ctx(
        request, section="international",
        leaders=leaders, golden_boot=golden_boot, mvp=mvp,
    ))


@router.get("/international/confederation/{conf}/stats", response_class=HTMLResponse)
def intl_confederation_stats(request: Request, conf: str):
    cycle = _get_fiv_cycle()
    if not cycle:
        return templates.TemplateResponse("international/confederation_stats.html", _ctx(
            request, section="international",
            leaders=None, conf=conf, conf_name=conf.upper(), champion=None, no_cycle=True,
        ))

    cc = cycle.confederations_data.get(conf)
    if not cc:
        raise HTTPException(404, f"Confederation '{conf}' not found")

    from engine.fiv import compute_tournament_stat_leaders
    leaders = compute_tournament_stat_leaders(cc.all_results)

    conf_name = getattr(cc, "conf_full_name", conf)
    champion = getattr(cc, "champion", None)

    return templates.TemplateResponse("international/confederation_stats.html", _ctx(
        request, section="international",
        leaders=leaders, conf=conf, conf_name=conf_name, champion=champion,
    ))


@router.get("/international/team-stats", response_class=HTMLResponse)
def intl_team_stats(request: Request, sort: str = "total_yards", conf: str = ""):
    fiv_data = _get_fiv_data()
    if not fiv_data:
        return templates.TemplateResponse("international/team_stats.html", _ctx(
            request, section="international", teams=[], sort=sort,
            benchmarks={}, no_cycle=True,
        ))

    team_agg = {}
    all_results = []

    for conf_id, cc_data in fiv_data.get("confederations_data", {}).items():
        for group in cc_data.get("groups", []):
            all_results.extend(group.get("results", []))
        for result in cc_data.get("all_results", []):
            if result not in all_results:
                all_results.append(result)

    wc = fiv_data.get("world_cup")
    if wc:
        for group in wc.get("groups", []):
            all_results.extend(group.get("results", []))
        for kr in wc.get("knockout_rounds", []):
            for m in kr.get("matchups", []):
                r = m.get("result")
                if r:
                    all_results.append(r)

    teams_data = fiv_data.get("national_teams", {})

    for match in all_results:
        gr = match.get("game_result", {})
        if not gr:
            continue
        stats = gr.get("stats", {})
        home_code = match.get("home_code", match.get("home", ""))
        away_code = match.get("away_code", match.get("away", ""))

        for side, code in [("home", home_code), ("away", away_code)]:
            s = stats.get(side)
            if not s or not code:
                continue
            if code not in team_agg:
                td = teams_data.get(code, {})
                nation = td.get("nation", {}) if isinstance(td, dict) else {}
                team_agg[code] = {
                    "code": code, "name": nation.get("name", code),
                    "tier": nation.get("tier", ""),
                    "confederation": nation.get("confederation", ""),
                    "games": 0,
                    "total_yards": 0, "total_plays": 0, "touchdowns": 0,
                    "rushing_yards": 0, "kp_yards": 0, "lateral_yards": 0,
                    "fumbles": 0, "epa": 0, "delta_yards": 0,
                    "viper_eff_sum": 0, "team_rating_sum": 0,
                    "viper_eff_n": 0, "team_rating_n": 0,
                }
            a = team_agg[code]
            a["games"] += 1
            a["total_yards"] += s.get("total_yards", 0)
            a["total_plays"] += s.get("total_plays", 0)
            a["touchdowns"] += s.get("touchdowns", 0)
            a["rushing_yards"] += s.get("rushing_yards", 0)
            a["kp_yards"] += s.get("kick_pass_yards", 0)
            a["lateral_yards"] += s.get("lateral_yards", 0)
            a["fumbles"] += s.get("fumbles_lost", 0)
            epa_val = s.get("epa", 0)
            if isinstance(epa_val, dict):
                a["epa"] += epa_val.get("total_epa", epa_val.get("wpa", 0))
            elif isinstance(epa_val, (int, float)):
                a["epa"] += epa_val
            a["delta_yards"] += s.get("delta_yards", 0)
            ve = s.get("viper_efficiency")
            if ve is not None:
                a["viper_eff_sum"] += ve
                a["viper_eff_n"] += 1
            vm = s.get("viperball_metrics", {})
            tr = vm.get("team_rating") if vm else None
            if tr is not None:
                a["team_rating_sum"] += tr
                a["team_rating_n"] += 1

    teams = list(team_agg.values())
    for t in teams:
        n = max(1, t["games"])
        t["total_yards"] = int(round(t["total_yards"]))
        t["rushing_yards"] = int(round(t.get("rushing_yards", 0)))
        t["lateral_yards"] = int(round(t.get("lateral_yards", 0)))
        t["kp_yards"] = int(round(t.get("kp_yards", 0)))
        t["delta_yards"] = int(round(t.get("delta_yards", 0)))
        t["avg_yards"] = round(t["total_yards"] / n, 1)
        t["avg_epa"] = round(t["epa"] / n, 2)
        t["avg_team_rating"] = round(t["team_rating_sum"] / max(1, t["team_rating_n"]), 1) if t["team_rating_n"] else 0
        t["avg_viper_eff"] = round(t["viper_eff_sum"] / max(1, t["viper_eff_n"]), 3) if t["viper_eff_n"] else 0

    valid_sorts = {
        "total_yards": "total_yards", "avg_yards": "avg_yards",
        "touchdowns": "touchdowns", "rushing_yards": "rushing_yards",
        "kp_yards": "kp_yards", "lateral_yards": "lateral_yards",
        "epa": "epa", "avg_epa": "avg_epa",
        "avg_team_rating": "avg_team_rating", "avg_viper_eff": "avg_viper_eff",
        "delta_yards": "delta_yards", "fumbles": "fumbles",
    }
    sort_key = valid_sorts.get(sort, "total_yards")
    teams.sort(key=lambda x: x.get(sort_key, 0), reverse=True)
    confederations = sorted({t.get("confederation", "") for t in teams} - {""})
    if conf:
        teams = [t for t in teams if t.get("confederation") == conf]

    benchmarks = _compute_benchmarks(teams, [
        "epa", "avg_epa", "avg_team_rating", "avg_viper_eff",
    ])

    return templates.TemplateResponse("international/team_stats.html", _ctx(
        request, section="international", sort=sort, conf=conf,
        confederations=[(c, c.upper()) for c in confederations],
        **dict(zip(("teams", "pager"), _paginate(teams, request))),
        benchmarks=benchmarks,
    ))


@router.get("/international/team/{nation_code}/player/{player_name}", response_class=HTMLResponse)
def intl_player(request: Request, nation_code: str, player_name: str):
    fiv_data = _get_fiv_data()
    if not fiv_data:
        raise HTTPException(404, "No active FIV cycle")

    teams = fiv_data.get("national_teams", {})
    team_data = teams.get(nation_code)
    if not team_data:
        raise HTTPException(404, f"Nation '{nation_code}' not found")

    # Find the player in the roster
    roster = team_data.get("roster", []) if isinstance(team_data, dict) else []
    player = None
    for p in roster:
        if isinstance(p, dict):
            pl = p.get("player", p)
            if pl.get("name") == player_name:
                player = p
                break

    if not player:
        raise HTTPException(404, f"Player '{player_name}' not found on {nation_code}")

    nation = team_data.get("nation", {}) if isinstance(team_data, dict) else {}

    cross_links = _find_cross_league_links(player_name, exclude_nation=nation_code)

    # Pool-based pixel-art face
    _pl = player.get("player", player) if isinstance(player, dict) else player
    _pid = _pl.get("player_id", "") if isinstance(_pl, dict) else getattr(_pl, "player_id", "")
    _face_src = _face_url_for(_pid, nation_code, [(r.get("player", r) if isinstance(r, dict) else r) for r in roster]) if _pid else None

    # Aggregate per-game stats for this player from all match results
    game_log = []
    all_results = []
    for conf_id, cc_data in fiv_data.get("confederations_data", {}).items():
        all_results.extend(cc_data.get("all_results", []))
    wc = fiv_data.get("world_cup")
    if wc:
        all_results.extend(wc.get("all_results", []))

    for match in all_results:
        hc = match.get("home_code", match.get("home", ""))
        ac = match.get("away_code", match.get("away", ""))
        if hc != nation_code and ac != nation_code:
            continue
        gr = match.get("game_result", {})
        if not gr:
            continue
        ps = gr.get("player_stats", {})
        side = "home" if hc == nation_code else "away"
        opp_code = ac if side == "home" else hc
        for pstat in ps.get(side, []):
            if isinstance(pstat, dict) and pstat.get("name") == player_name:
                game_log.append({
                    "opponent": opp_code,
                    "match_id": match.get("match_id"),
                    "competition": match.get("stage", match.get("competition", "")),
                    "result": "W" if match.get("winner") == nation_code else ("L" if match.get("winner") != "draw" else "D"),
                    "yards": pstat.get("yards", 0),
                    "tds": pstat.get("tds", 0),
                    "rushing_yards": pstat.get("rushing_yards", 0),
                    "rushing_tds": pstat.get("rushing_tds", 0),
                    "rush_carries": pstat.get("rush_carries", 0),
                    **split_kick_pass(pstat),
                    "lateral_yards": pstat.get("lateral_yards", 0),
                    "tackles": pstat.get("tackles", 0),
                    "sacks": pstat.get("sacks", 0),
                    "wpa": pstat.get("wpa", 0), "conversions": pstat.get("conversions", 0), "stops": pstat.get("stops", 0),
                })
                break

    return templates.TemplateResponse("international/player.html", _ctx(
        request, section="international", player=player, nation_code=nation_code,
        nation=nation, team_data=team_data, cross_links=cross_links,
        face_src=_face_src,
        stadium_url=_stadium_url_for(nation_code),
        game_log=game_log,
    ))


# ── FACE POOL ────────────────────────────────────────────────────────────

def _faces_showcase():
    """Six teams of twelve players, twelve head coaches and six officials,
    from the first running season, or from the team files when none runs."""
    season = None
    try:
        for sess in _get_api()["sessions"].values():
            if sess.get("season") is not None:
                season = sess["season"]
                break
    except Exception:
        season = None

    def distinct(names, colors_of):
        picked, mains = [], []
        for n in names:
            cols = colors_of(n)
            if not cols:
                continue
            main = _face_gen._team_pair(cols)[0]
            if all(_face_gen._dist(main, m) > 90 for m in mains):
                picked.append(n)
                mains.append(main)
            if len(picked) == 6:
                break
        return picked

    teams, coaches, refs, source = [], [], [], "files"
    if season is not None and getattr(season, "teams", None):
        source = "season"
        for tname in distinct(sorted(season.teams, key=_face_gen.stable_hash), _face_colors):
            team = season.teams[tname]
            teams.append({"name": tname, "faces": [
                {"name": p.name, "url": _face_url_for(p.player_id, tname, team.players)}
                for p in team.players[:12] if getattr(p, "player_id", "")]})
        staffs = getattr(season, "coaching_staffs", None) or {}
        for tname in sorted(staffs):
            card = (staffs.get(tname) or {}).get("head_coach")
            if card is not None and not isinstance(card, dict):
                coaches.append({"name": card.full_name, "team": tname,
                                "url": _coach_face_url_for(card.coach_id, card.gender, tname, card.age)})
        pool = getattr(season, "referee_pool", None)
        for card in list(getattr(pool, "cards", {}).values())[:6]:
            refs.append({"name": card.full_name,
                         "url": _ref_face_url_for(card.referee_id, card.first_name, card.years_experience)})
    else:
        import glob as _glob
        files = {}
        for path in sorted(_glob.glob(os.path.join(os.path.dirname(os.path.dirname(__file__)),
                                                   "data", "teams", "*.json"))):
            try:
                with open(path) as f:
                    files[os.path.basename(path)[:-5]] = json.load(f)
            except Exception:
                continue
        names = {k: (d.get("team_info") or {}).get("school_name", k) for k, d in files.items()}
        for key in distinct(sorted(files, key=_face_gen.stable_hash), lambda k: _face_colors(names[k])):
            players = ((files[key].get("roster") or {}).get("players") or [])[:12]
            ids = [f"{key}-{p.get('number', i)}" for i, p in enumerate(players)]
            teams.append({"name": names[key], "faces": [
                {"name": p.get("name", ""), "url": _face_url_for(pid, names[key], ids)}
                for p, pid in zip(players, ids)]})
        for key in sorted(files, key=lambda k: names[k]):
            hc = (files[key].get("coaching_staff") or {}).get("head_coach") or {}
            if hc.get("coach_id"):
                coaches.append({"name": f"{hc.get('first_name', '')} {hc.get('last_name', '')}".strip(),
                                "team": names[key],
                                "url": _coach_face_url_for(hc["coach_id"], hc.get("gender", ""),
                                                           names[key], hc.get("age", 0))})
    # Twelve coaches spread across the league, not just the first schools.
    if len(coaches) > 12:
        step = len(coaches) / 12
        coaches = [coaches[int(i * step)] for i in range(12)]
    if not refs:
        refs = _sample_refs()
    return teams, coaches, refs, source


_sample_ref_cache: list = []


def _sample_refs():
    """Six officials for the faces page when no season runs, made once."""
    if not _sample_ref_cache:
        try:
            from engine.referee_card import RefereePool
            pool = RefereePool(seed=7)
            pool.generate(count=6)
            _sample_ref_cache.extend(
                {"name": c.full_name,
                 "url": _ref_face_url_for(c.referee_id, c.first_name, c.years_experience)}
                for c in list(pool.cards.values())[:6])
        except Exception:
            _sample_ref_cache.extend({"name": f"Official {i + 1}", "url": _ref_face_url_for(f"ref-sample-{i}")}
                                     for i in range(6))
    return list(_sample_ref_cache)


@router.get("/face/{kind}/{fid}.png")
def face_png(kind: str, fid: str, k: str = "", s: int = 0, g: str = "", a: int = 0, v: str = ""):
    """One generated face as a PNG. The URL holds everything the picture
    depends on (id, team colors, version), so browsers may keep it for good."""
    from fastapi.responses import Response
    if kind not in ("p", "c", "r") or not fid or len(fid) > 160:
        raise HTTPException(404, "No such face")
    png = _face_gen.face_png(kind, fid, k[:13], max(0, min(int(s), 15)), (g or "")[:1],
                             max(0, min(int(a), 99)))
    return Response(png, media_type="image/png",
                    headers={"Cache-Control": "public, max-age=31536000, immutable"})


@router.get("/faces", response_class=HTMLResponse)
def face_pool_page(request: Request):
    teams, coaches, refs, source = _faces_showcase()
    counts = _face_gen.combination_counts()
    return templates.TemplateResponse("faces.html", _ctx(
        request, section="faces", face_teams=teams, face_coaches=coaches,
        face_refs=refs, face_source=source, face_counts=counts,
        face_parts=_face_gen.part_counts(),
    ))


@router.get("/sprites", response_class=HTMLResponse)
def sprite_pools_page(request: Request):
    """Overview page for all sprite pools: faces, stadiums, banners, coach faces, referees."""
    from engine.face_generator import get_pool_size as face_count
    from engine.stadium_generator import get_pool_size as stadium_count
    from engine.banner_generator import get_pool_size as banner_count
    from engine.coach_face_generator import get_pool_size as coach_face_count
    from engine.referee_generator import get_pool_size as ref_count
    has_key = bool(os.environ.get("PIXELLAB_API_KEY", ""))
    coach_sizes = coach_face_count(_COACH_FACES_DIR)
    return templates.TemplateResponse("sprites.html", _ctx(
        request, section="sprites", has_key=has_key,
        face_pool=face_count(_FACES_DIR),
        stadium_pool=stadium_count(_STADIUMS_DIR),
        banner_pool=banner_count(_BANNERS_DIR),
        banner_samples=_get_banner_names()[:4],
        school_banners=sorted(p.name for p in __import__("pathlib").Path(_BANNERS_DIR).glob("team_*.png")),
        banner_prompt_sample=__import__("engine.banner_generator", fromlist=["x"]).build_banner_prompt(7),
        coach_face_pool_m=coach_sizes.get("m", 0),
        coach_face_pool_f=coach_sizes.get("f", 0),
        ref_pool=ref_count(_REFS_DIR),
    ))


# ── SEARCH ───────────────────────────────────────────────────────────────


def _levenshtein(s1, s2):
    """Simple Levenshtein distance for short strings."""
    if len(s1) < len(s2):
        return _levenshtein(s2, s1)
    if len(s2) == 0:
        return len(s1)
    prev_row = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1):
        curr_row = [i + 1]
        for j, c2 in enumerate(s2):
            ins = prev_row[j + 1] + 1
            dele = curr_row[j] + 1
            sub = prev_row[j] + (0 if c1 == c2 else 1)
            curr_row.append(min(ins, dele, sub))
        prev_row = curr_row
    return prev_row[-1]


def _fuzzy_match(query, text):
    """Return True if query fuzzy-matches text.

    Matches if:
    - query is a substring of text (existing behavior)
    - All space-separated words in query match the start of words in text
    - For single-word queries of 4+ chars, allow edit distance <= 1
    """
    text_lower = text.lower()
    query_lower = query.lower().strip()

    # Substring match
    if query_lower in text_lower:
        return True

    # Word-start match: "jo sm" matches "John Smith"
    query_words = query_lower.split()
    if len(query_words) >= 2:
        text_words = text_lower.split()
        matched = 0
        for qw in query_words:
            for tw in text_words:
                if tw.startswith(qw):
                    matched += 1
                    break
        if matched == len(query_words):
            return True

    # Edit distance for single-word queries of 4+ chars
    if len(query_words) == 1 and len(query_lower) >= 4:
        text_words = text_lower.split()
        for tw in text_words:
            if len(tw) >= 3 and _levenshtein(query_lower, tw) <= 1:
                return True

    return False


@router.get("/search", response_class=HTMLResponse)
def search(request: Request, q: str = ""):
    results = {"college_teams": [], "college_players": [], "pro_teams": [], "nations": [], "wvl_teams": [], "wvl_players": []}

    if not q or len(q) < 2:
        return templates.TemplateResponse("search.html", _ctx(
            request, section="search", query=q, results=results, searched=False,
        ))

    query = q.lower().strip()
    api = _get_api()

    # Search college teams + players
    for sid, sess in api["sessions"].items():
        season = sess.get("season")
        if not season:
            continue
        dynasty = sess.get("dynasty")
        label = dynasty.dynasty_name if dynasty else getattr(season, "name", "Season")

        for team_name, team in season.teams.items():
            if _fuzzy_match(query, team_name) or _fuzzy_match(query, getattr(team, "mascot", "")) or _fuzzy_match(query, getattr(team, "abbreviation", "")):
                record = season.standings.get(team_name)
                results["college_teams"].append({
                    "session_id": sid, "session_label": label,
                    "team_name": team_name,
                    "mascot": getattr(team, "mascot", ""),
                    "abbreviation": getattr(team, "abbreviation", ""),
                    "conference": season.team_conferences.get(team_name, ""),
                    "record": f"{record.wins}-{record.losses}" if record else "",
                })

            # Search players on this team
            for p in team.players:
                if _fuzzy_match(query, p.name):
                    results["college_players"].append({
                        "session_id": sid, "session_label": label,
                        "name": p.name,
                        "team_name": team_name,
                        "position": getattr(p, "position", ""),
                        "overall": getattr(p, "overall", 0),
                        "year": getattr(p, "year", ""),
                        "number": getattr(p, "number", ""),
                    })

    # Search pro teams
    for key, season in api["pro_sessions"].items():
        parts = key.split("_")
        league_id = parts[0]
        sess_id = parts[1] if len(parts) > 1 else ""
        league_name = season.config.league_name

        # Pro teams are stored differently per league — get standings to find team names
        try:
            standings = season.get_standings()
            all_teams = []
            if isinstance(standings, dict):
                for div_teams in standings.get("divisions", {}).values():
                    if isinstance(div_teams, list):
                        all_teams.extend(div_teams)
                if standings.get("standings"):
                    all_teams.extend(standings["standings"])
            for t in all_teams:
                tname = t.get("team_name", t.get("name", ""))
                tkey = t.get("team_key", tname)
                if _fuzzy_match(query, tname) or _fuzzy_match(query, tkey):
                    results["pro_teams"].append({
                        "league_id": league_id, "session_id": sess_id,
                        "league_name": league_name,
                        "team_name": tname, "team_key": tkey,
                        "record": f"{t.get('wins', 0)}-{t.get('losses', 0)}",
                        "division": t.get("division", ""),
                    })
        except Exception:
            pass

    # Search FIV nations
    fiv_data = _get_fiv_data()
    if fiv_data:
        nations = fiv_data.get("national_teams", {})
        for code, team in nations.items():
            nation = team.get("nation", {}) if isinstance(team, dict) else {}
            name = nation.get("name", "") if isinstance(nation, dict) else ""
            if _fuzzy_match(query, code) or _fuzzy_match(query, name):
                results["nations"].append({
                    "code": code,
                    "name": name,
                    "confederation": nation.get("confederation", "") if isinstance(nation, dict) else "",
                    "tier": nation.get("tier", "") if isinstance(nation, dict) else "",
                })

    # Search WVL teams + players
    for sid, data in api["wvl_sessions"].items():
        season = data.get("season")
        if not season:
            continue
        label = data.get("dynasty_name", "WVL") + f" (Year {data.get('year', '?')})"

        for tier_num in sorted(season.tier_seasons.keys()):
            tier_season = season.tier_seasons[tier_num]
            for team_key, team in tier_season.teams.items():
                team_name = getattr(team, "name", team_key)
                if _fuzzy_match(query, team_name) or _fuzzy_match(query, team_key):
                    record = tier_season.standings.get(team_key)
                    results["wvl_teams"].append({
                        "session_id": sid, "session_label": label,
                        "team_key": team_key,
                        "team_name": team_name,
                        "tier": tier_num,
                        "record": f"{record.wins}-{record.losses}" if record else "",
                    })

                # Search players on this WVL team
                for p in team.players:
                    if _fuzzy_match(query, p.name):
                        results["wvl_players"].append({
                            "session_id": sid, "session_label": label,
                            "team_key": team_key,
                            "team_name": team_name,
                            "name": p.name,
                            "position": getattr(p, "position", ""),
                            "overall": getattr(p, "overall", 0),
                            "tier": tier_num,
                        })

    # Long result groups page on their own, 50 at a time, best first.
    pagers = {}
    for key, param, anchor in (("college_teams", "tpage", "#sr-ct"), ("college_players", "cpage", "#sr-cp"),
                               ("wvl_players", "wpage", "#sr-wp")):
        rows = results[key]
        if key.endswith("players"):
            rows = sorted(rows, key=lambda r: -(r.get("overall") or 0))
        results[key], pagers[key] = _paginate(rows, request, param=param, anchor=anchor)

    return templates.TemplateResponse("search.html", _ctx(
        request, section="search", query=q, results=results, searched=True, pagers=pagers,
    ))


@router.get("/international/team/{nation_code}", response_class=HTMLResponse)
def intl_team(request: Request, nation_code: str):
    fiv_data = _get_fiv_data()
    if not fiv_data:
        raise HTTPException(404, "No active FIV cycle")

    teams = fiv_data.get("national_teams", {})
    team = teams.get(nation_code)
    if not team:
        raise HTTPException(404, f"Nation '{nation_code}' not found")

    # Collect all match results for this team across all competitions
    team_matches = []

    # Continental matches
    for conf_id, cc_data in fiv_data.get("confederations_data", {}).items():
        for group in cc_data.get("groups", []):
            for r in group.get("results", []):
                if r.get("home_code") == nation_code or r.get("away_code") == nation_code:
                    team_matches.append(r)
        # Knockout results stored in all_results but not in groups
        for r in cc_data.get("all_results", []):
            rid = r.get("match_id")
            if rid and rid not in {m.get("match_id") for m in team_matches}:
                if r.get("home_code") == nation_code or r.get("away_code") == nation_code:
                    team_matches.append(r)

    # Playoff matches
    playoff = fiv_data.get("playoff")
    if playoff:
        for kr in playoff.get("bracket", []):
            for m in kr.get("matchups", []):
                r = m.get("result") or m
                if r.get("home_code", r.get("home")) == nation_code or r.get("away_code", r.get("away")) == nation_code:
                    if r.get("match_id") and r["match_id"] not in {tm.get("match_id") for tm in team_matches}:
                        team_matches.append(r)

    # World Cup matches
    wc = fiv_data.get("world_cup")
    if wc:
        for r in wc.get("all_results", []):
            rid = r.get("match_id")
            if rid and rid not in {m.get("match_id") for m in team_matches}:
                if r.get("home_code") == nation_code or r.get("away_code") == nation_code:
                    team_matches.append(r)

    # Compute record summary
    wins = draws = losses = pf = pa = 0
    for m in team_matches:
        hc = m.get("home_code", m.get("home", ""))
        hs = m.get("home_score", 0)
        as_ = m.get("away_score", 0)
        if hc == nation_code:
            pf += int(hs); pa += int(as_)
        else:
            pf += int(as_); pa += int(hs)
        w = m.get("winner", "")
        if w == nation_code:
            wins += 1
        elif w == "draw":
            draws += 1
        else:
            losses += 1

    record = {"wins": wins, "draws": draws, "losses": losses,
              "games": len(team_matches), "pf": pf, "pa": pa}

    return templates.TemplateResponse("international/team.html", _ctx(
        request, section="international", team=team, nation_code=nation_code,
        stadium_url=_stadium_url_for(nation_code),
        banner_url=_banner_url_for(nation_code),
        team_matches=team_matches, record=record,
    ))


# ── ARCHIVES ────────────────────────────────────────────────────────────

@router.get("/archives/", response_class=HTMLResponse)
def archives_index(request: Request):
    """List all archived seasons."""
    archives = []
    list_fn, _ = _get_archives()
    meta_fn = _get_archive_meta()
    # Cut the page from the saved list first, so only 50 summaries load.
    try:
        save_rows = list(list_fn()) if list_fn else []
    except Exception:
        save_rows = []
    save_rows, pager = _paginate(save_rows, request)
    if list_fn:
        try:
            for save_row in save_rows:
                key = save_row["save_key"]
                label = save_row.get("label", key)
                # Use lightweight meta blob instead of loading full 50MB archive
                summary = meta_fn(key) if meta_fn else None
                if summary:
                    archives.append({
                        "key": key,
                        "label": label,
                        "type": summary.get("type", "college"),
                        "champion": summary.get("champion"),
                        "team_count": summary.get("team_count", 0),
                        "games_played": summary.get("games_played", 0),
                        "total_games": summary.get("total_games", 0),
                        "created_at": save_row.get("created_at", 0),
                    })
                else:
                    # Fallback for archives saved before meta was added
                    archives.append({
                        "key": key,
                        "label": label,
                        "type": "college",
                        "champion": None,
                        "team_count": 0,
                        "games_played": 0,
                        "total_games": 0,
                        "created_at": save_row.get("created_at", 0),
                    })
        except Exception:
            pass

    return templates.TemplateResponse("archives/index.html", _ctx(
        request, section="archives", archives=archives, pager=pager,
    ))


@router.get("/archives/{archive_key}/", response_class=HTMLResponse)
def archive_detail(request: Request, archive_key: str):
    """View an archived season."""
    _, load_fn = _get_archives()
    if not load_fn:
        raise HTTPException(404, "Archive system unavailable")

    data = load_fn(archive_key)
    if data is None:
        raise HTTPException(404, "Archive not found")

    archive_type = data.get("type", "college")

    if archive_type == "fiv":
        return templates.TemplateResponse("archives/fiv.html", _ctx(
            request, section="archives", archive=data, archive_key=archive_key,
        ))

    # College archive
    return templates.TemplateResponse("archives/college_season.html", _ctx(
        request, section="archives", archive=data, archive_key=archive_key,
    ))


@router.get("/archives/{archive_key}/standings", response_class=HTMLResponse)
def archive_standings(request: Request, archive_key: str):
    _, load_fn = _get_archives()
    if not load_fn:
        raise HTTPException(404, "Archive system unavailable")
    data = load_fn(archive_key)
    if data is None:
        raise HTTPException(404, "Archive not found")

    standings = data.get("standings", [])
    conferences = data.get("conferences", {})

    # Build per-conference standings
    conf_standings = {}
    if conferences:
        team_conf = data.get("team_conferences", {})
        for conf_name in conferences:
            conf_standings[conf_name] = [
                s for s in standings if team_conf.get(s["team_name"]) == conf_name
            ]
            conf_standings[conf_name].sort(
                key=lambda s: (s.get("conf_wins", 0), s.get("wins", 0), s.get("points_for", 0)),
                reverse=True,
            )

    return templates.TemplateResponse("archives/standings.html", _ctx(
        request, section="archives", archive=data, archive_key=archive_key,
        standings=standings, conferences=conferences, conf_standings=conf_standings,
    ))


@router.get("/archives/{archive_key}/schedule", response_class=HTMLResponse)
def archive_schedule(request: Request, archive_key: str, week: int = 0):
    _, load_fn = _get_archives()
    if not load_fn:
        raise HTTPException(404, "Archive system unavailable")
    data = load_fn(archive_key)
    if data is None:
        raise HTTPException(404, "Archive not found")

    schedule = data.get("schedule", [])
    weeks = sorted(set(g["week"] for g in schedule))

    if week > 0:
        week_games = [g for g in schedule if g["week"] == week]
    elif weeks:
        week = weeks[-1]
        week_games = [g for g in schedule if g["week"] == week]
    else:
        week_games = []

    return templates.TemplateResponse("archives/schedule.html", _ctx(
        request, section="archives", archive=data, archive_key=archive_key,
        games=week_games, weeks=weeks, selected_week=week,
    ))


@router.get("/archives/{archive_key}/polls", response_class=HTMLResponse)
def archive_polls(request: Request, archive_key: str, week: int = 0):
    _, load_fn = _get_archives()
    if not load_fn:
        raise HTTPException(404, "Archive system unavailable")
    data = load_fn(archive_key)
    if data is None:
        raise HTTPException(404, "Archive not found")

    polls = data.get("polls", [])
    weeks = sorted(set(p["week"] for p in polls))

    if week > 0:
        selected = [p for p in polls if p["week"] == week]
    elif polls:
        selected = [polls[-1]]
        week = polls[-1]["week"]
    else:
        selected = []

    return templates.TemplateResponse("archives/polls.html", _ctx(
        request, section="archives", archive=data, archive_key=archive_key,
        polls=selected, weeks=weeks, selected_week=week,
    ))


@router.get("/archives/{archive_key}/team/{team_name}", response_class=HTMLResponse)
def archive_team(request: Request, archive_key: str, team_name: str):
    _, load_fn = _get_archives()
    if not load_fn:
        raise HTTPException(404, "Archive system unavailable")
    data = load_fn(archive_key)
    if data is None:
        raise HTTPException(404, "Archive not found")

    # Find team record
    team_record = None
    for s in data.get("standings", []):
        if s["team_name"] == team_name:
            team_record = s
            break
    if not team_record:
        raise HTTPException(404, f"Team '{team_name}' not found in archive")

    # Team schedule
    team_games = [g for g in data.get("schedule", [])
                  if g["home_team"] == team_name or g["away_team"] == team_name]

    # Team roster
    roster_data = data.get("team_rosters", {}).get(team_name, {})
    players = roster_data.get("players", [])

    # Aggregate team stats from full_result data in schedule
    team_season_stats = _aggregate_archive_team_stats(data.get("schedule", []), team_name)

    return templates.TemplateResponse("archives/team.html", _ctx(
        request, section="archives", archive=data, archive_key=archive_key,
        team_name=team_name, record=team_record, games=team_games,
        players=players, team_stats=team_season_stats,
    ))


@router.get("/archives/{archive_key}/team/{team_name}/player/{player_name}", response_class=HTMLResponse)
def archive_player(request: Request, archive_key: str, team_name: str, player_name: str):
    """A player's page inside an archived season: profile from the archived
    roster, game log from the saved box scores of that season."""
    _, load_fn = _get_archives()
    if not load_fn:
        raise HTTPException(404, "Archive system unavailable")
    data = load_fn(archive_key)
    if data is None:
        raise HTTPException(404, "Archive not found")
    roster = (data.get("team_rosters", {}).get(team_name) or {}).get("players", [])
    player = next((p for p in roster if p.get("name") == player_name), None)
    if not player:
        raise HTTPException(404, f"{player_name} not found on {team_name} in this archive")

    games, totals = [], {}
    sum_keys = ("touches", "rush_carries", "rushing_yards", "yards", "tds", "fumbles", "kick_passes_thrown",
                "kick_passes_completed", "kick_pass_yards", "kick_pass_receptions", "laterals_thrown",
                "kick_pass_receiving_yards", "kick_pass_receiving_tds", "kick_pass_tds",
                "lateral_receptions", "tackles", "tfl", "sacks", "hurries", "kick_pass_ints",
                "kick_made", "kick_att", "keeper_tackles", "kick_returns", "kick_return_yards",
                "punt_returns", "punt_return_yards", "all_purpose_yards", "offensive_snaps", "defensive_snaps")
    sid = data.get("session_id")
    if sid:
        from engine.db import load_box_score
        for g in data.get("schedule", []):
            if not g.get("completed") or team_name not in (g.get("home_team"), g.get("away_team")):
                continue
            side = "home" if g["home_team"] == team_name else "away"
            try:
                fr = load_box_score(sid, g["week"], g["home_team"], g["away_team"])
            except Exception:
                fr = None
            stats = next((x for x in ((fr or {}).get("player_stats") or {}).get(side, []) or []
                          if isinstance(x, dict) and x.get("name") == player_name), None)
            if not stats:
                continue
            stats = with_split(stats)
            _normalize_box_score_stats({"player_stats": {side: [stats]}})
            us = g["home_score"] if side == "home" else g["away_score"]
            them = g["away_score"] if side == "home" else g["home_score"]
            games.append({"week": g["week"], "home": side == "home",
                          "opponent": g["away_team"] if side == "home" else g["home_team"],
                          "won": us > them, "score": f"{_fmt_pts(us)}-{_fmt_pts(them)}", "s": stats})
            for k in sum_keys:
                v = stats.get(k)
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    totals[k] = totals.get(k, 0) + v

    awards = []
    aw = data.get("awards") or {}
    for a in aw.get("individual_awards") or []:
        if isinstance(a, dict) and a.get("player_name") == player_name and a.get("team_name", team_name) == team_name:
            awards.append(a.get("award_name") or a.get("award") or "")
    return templates.TemplateResponse("archives/player.html", _ctx(
        request, section="archives", archive=data, archive_key=archive_key, team_name=team_name,
        player=player, games=games, totals=totals, awards=[a for a in awards if a],
        stadium_url=_stadium_url_for(team_name),
    ))


@router.get("/archives/{archive_key}/playoffs", response_class=HTMLResponse)
def archive_playoffs(request: Request, archive_key: str):
    _, load_fn = _get_archives()
    if not load_fn:
        raise HTTPException(404, "Archive system unavailable")
    data = load_fn(archive_key)
    if data is None:
        raise HTTPException(404, "Archive not found")

    return templates.TemplateResponse("archives/playoffs.html", _ctx(
        request, section="archives", archive=data, archive_key=archive_key,
        playoff_bracket=data.get("playoff_bracket", []),
        bowl_games=data.get("bowl_games", []),
        champion=data.get("champion"),
    ))


@router.get("/archives/{archive_key}/awards", response_class=HTMLResponse)
def archive_awards(request: Request, archive_key: str):
    _, load_fn = _get_archives()
    if not load_fn:
        raise HTTPException(404, "Archive system unavailable")
    data = load_fn(archive_key)
    if data is None:
        raise HTTPException(404, "Archive not found")

    return templates.TemplateResponse("archives/awards.html", _ctx(
        request, section="archives", archive=data, archive_key=archive_key,
        awards=data.get("awards"),
    ))


def _add_pp_pk(a, s, opp_s):
    """Power play and penalty kill counts, the hockey way: a team's own
    power play drives and scores, and the opponent's power play drives it
    faced and the scores it allowed on them."""
    pp = ((s or {}).get("dye") or {}).get("power_play") or {}
    opp_pp = ((opp_s or {}).get("dye") or {}).get("power_play") or {}
    a["pp_drives"] = a.get("pp_drives", 0) + pp.get("count", 0)
    a["pp_scores"] = a.get("pp_scores", 0) + pp.get("scores", 0)
    a["opp_pp_drives"] = a.get("opp_pp_drives", 0) + opp_pp.get("count", 0)
    a["opp_pp_scores"] = a.get("opp_pp_scores", 0) + opp_pp.get("scores", 0)


def _pp_pk_rates(t):
    """PP% is the share of a team's power play drives that score. PK% is
    the share of opponent power play drives it held scoreless."""
    t["pp_pct"] = round(t["pp_scores"] / t["pp_drives"] * 100, 1) if t.get("pp_drives") else None
    t["pk_pct"] = (round((1 - t["opp_pp_scores"] / t["opp_pp_drives"]) * 100, 1)
                   if t.get("opp_pp_drives") else None)


def _aggregate_archive_team_stats(schedule: list, team_name: str) -> dict | None:
    """Aggregate team season stats from archived schedule data."""
    completed_stats = []
    for game in schedule:
        if not game.get("completed"):
            continue
        if game["home_team"] != team_name and game["away_team"] != team_name:
            continue
        side = "home" if game["home_team"] == team_name else "away"
        fr = game.get("full_result")
        if not fr:
            continue
        stats = fr.get("stats", {}).get(side)
        if stats:
            completed_stats.append(stats)

    if not completed_stats:
        return None

    n = len(completed_stats)
    total_yards = sum(s.get("total_yards", 0) for s in completed_stats)
    rushing_yards = sum(s.get("rushing_yards", 0) for s in completed_stats)
    rushing_carries = sum(s.get("rushing_carries", 0) for s in completed_stats)
    rushing_tds = sum(s.get("rushing_touchdowns", 0) for s in completed_stats)
    kp_yards = sum(s.get("kick_pass_yards", 0) for s in completed_stats)
    kp_att = sum(s.get("kick_passes_attempted", 0) for s in completed_stats)
    kp_comp = sum(s.get("kick_passes_completed", 0) for s in completed_stats)
    kp_tds = sum(s.get("kick_pass_tds", 0) for s in completed_stats)
    kp_ints = sum(s.get("kick_pass_interceptions", 0) for s in completed_stats)
    touchdowns = sum(s.get("touchdowns", 0) for s in completed_stats)
    fumbles = sum(s.get("fumbles_lost", 0) for s in completed_stats)
    penalties = sum(s.get("penalties", 0) for s in completed_stats)
    penalty_yards = sum(s.get("penalty_yards", 0) for s in completed_stats)
    total_plays = sum(s.get("total_plays", 0) for s in completed_stats)

    return {
        "games_played": n,
        "total_yards": int(round(total_yards)),
        "total_plays": int(round(total_plays)),
        "avg_yards": round(total_yards / n, 1),
        "yards_per_play": round(total_yards / max(1, total_plays), 1),
        "rushing_yards": int(round(rushing_yards)),
        "avg_rushing": round(rushing_yards / n, 1),
        "rushing_carries": int(round(rushing_carries)),
        "rushing_tds": int(round(rushing_tds)),
        "yards_per_carry": round(rushing_yards / max(1, rushing_carries), 1),
        "kick_pass_yards": int(round(kp_yards)),
        "kp_attempts": kp_att,
        "kp_completions": kp_comp,
        "kp_comp_pct": round(kp_comp / max(1, kp_att) * 100, 1),
        "kp_tds": kp_tds,
        "kp_ints": kp_ints,
        "touchdowns": touchdowns,
        "fumbles": fumbles,
        "penalties": penalties,
        "penalty_yards": penalty_yards,
    }


# ── RECRUITING ──────────────────────────────────────────────────────────

def _get_or_create_pipeline(sess, sid):
    """Lazily create an HS pipeline on a session if one doesn't exist.

    Works for both dynasty and season-only sessions so that the Recruiting
    Hub is always populated.
    """
    try:
        import random as _rnd
        from engine.recruiting import HSRecruitingPipeline

        dynasty = sess.get("dynasty")
        if dynasty:
            from engine.college_feeder import ensure_college_feeder
            return ensure_college_feeder(dynasty)

        # Check for a session-level pipeline (season-only mode)
        pipeline = sess.get("_hs_pipeline")
        if pipeline:
            # If pipeline exists but recruits have no interest data, re-seed
            _needs_seed = False
            for _g, _prList in pipeline.classes.items():
                if _prList and not _prList[0].recruit.offers and not _prList[0].recruit.top_schools:
                    _needs_seed = True
                break
            if _needs_seed:
                from engine.recruiting import seed_recruiting_interest
                season = sess.get("season")
                _tnames = list(season.teams.keys()) if season and hasattr(season, "teams") else []
                if _tnames:
                    import random as _seed_rng
                    for _g, _prList in pipeline.classes.items():
                        seed_recruiting_interest(_prList, _tnames, rng=_seed_rng.Random(hash(sid) + hash(_g)))
            return pipeline

        # Generate a fresh pipeline and attach it to whatever we have
        # Scale class size to league: ~8 recruits per team
        season = sess.get("season")
        num_teams = len(season.teams) if season and hasattr(season, "teams") else 200
        class_size = max(300, num_teams * 8)
        seed = hash(sid) % 999999
        t_names = list(season.teams.keys()) if season and hasattr(season, "teams") else []
        t_prestige = None
        dynasty = sess.get("dynasty")
        if dynasty and hasattr(dynasty, "team_prestige"):
            t_prestige = dynasty.team_prestige
        pipeline = HSRecruitingPipeline()
        pipeline.generate_initial_pipeline(
            base_seed=seed, size_per_class=class_size,
            team_names=t_names, team_prestige=t_prestige,
        )
        if dynasty:
            dynasty._hs_pipeline = pipeline
        else:
            sess["_hs_pipeline"] = pipeline
        return pipeline
    except Exception as exc:
        import traceback
        traceback.print_exc()
        return None


def _get_recruiting_pipeline():
    """Get the active HS recruiting pipeline from any session.

    Creates one lazily if a session exists but has no pipeline yet,
    so that season-only mode also has recruiting data.
    """
    try:
        from api.main import sessions
        # Prefer dynasty sessions
        for sid, sess in sessions.items():
            dynasty = sess.get("dynasty")
            if dynasty and hasattr(dynasty, "_hs_pipeline") and dynasty._hs_pipeline:
                return dynasty._hs_pipeline, dynasty, sid
        # Fall back to any session (season-only mode) — create pipeline lazily
        for sid, sess in sessions.items():
            pipeline = _get_or_create_pipeline(sess, sid)
            if pipeline:
                return pipeline, sess.get("dynasty"), sid
        return None, None, None
    except Exception as exc:
        import traceback
        traceback.print_exc()
        return None, None, None


def _get_dynasty_for_classes():
    """Find a dynasty session with teams for class export viewing."""
    try:
        from api.main import sessions
        for sid, sess in sessions.items():
            dynasty = sess.get("dynasty")
            season = sess.get("season")
            if dynasty and season and hasattr(season, "teams") and season.teams:
                return dynasty, season, sid
        return None, None, None
    except Exception:
        return None, None, None


@router.get("/recruiting/", response_class=HTMLResponse)
def recruiting_index(request: Request):
    pipeline, dynasty, sid = _get_recruiting_pipeline()

    pipeline_summary = None
    top_prospects = []
    if pipeline:
        pipeline_summary = pipeline.pipeline_summary()
        raw_top = pipeline.get_top_prospects(n=25, grade="12th")
        for p in raw_top:
            r = p.recruit
            status = r.status if r.status != "uncommitted" else ""
            committed = r.committed_to or ""
            top_schools_str = ", ".join(r.top_schools[:3]) if r.top_schools else ""
            status_display = committed if committed else top_schools_str
            top_prospects.append({
                "recruit_id": r.recruit_id,
                "name": r.full_name,
                "position": r.position,
                "scouted_stars": p.scouted_stars,
                "grade": p.grade,
                "hometown": r.hometown,
                "high_school": r.high_school,
                "position_rank": p.position_rank,
                "regional_rank": p.regional_rank,
                "is_alpha": p.is_alpha,
                "status": r.status,
                "committed_to": r.committed_to or "",
                "top_schools": list(r.top_schools[:3]),
                "num_offers": len(r.offers),
                "gpa": r.gpa,
                "sat_score": r.sat_score,
                "field_intelligence": r.field_intelligence,
                "coachability": r.coachability,
                "academic_risk": r.academic_risk,
            })

    # Find sessions with dynasty data for draft classes
    draft_sessions = []
    try:
        from api.main import sessions
        for s_id, sess in sessions.items():
            d = sess.get("dynasty")
            s = sess.get("season")
            if d and s and hasattr(s, "teams"):
                draft_sessions.append({
                    "session_id": s_id,
                    "dynasty_name": d.dynasty_name,
                    "team_count": len(s.teams),
                })
    except Exception:
        pass

    return templates.TemplateResponse("recruiting/index.html", _ctx(
        request,
        section="recruiting",
        pipeline_summary=pipeline_summary,
        top_prospects=top_prospects,
        draft_sessions=draft_sessions,
    ))


@router.get("/recruiting/hs-rankings", response_class=HTMLResponse)
def recruiting_hs_rankings(request: Request):
    from engine.recruiting import POSITIONS, _REGIONS, _INTL_REGIONS

    grade = request.query_params.get("grade", "12th")
    position = request.query_params.get("position", "")
    stars_filter = request.query_params.get("stars", "")
    state_filter = request.query_params.get("state", "")
    search_q = request.query_params.get("q", "").strip()

    try:
        pipeline, dynasty, sid = _get_recruiting_pipeline()
    except Exception:
        import traceback
        traceback.print_exc()
        pipeline, dynasty, sid = None, None, None

    board = []
    visible_attrs = []
    all_states: list[str] = []

    # Display-friendly region labels (group all intl as "International")
    _region_display = {
        "northeast": "Northeast", "mid_atlantic": "Mid-Atlantic",
        "south": "South", "midwest": "Midwest",
        "west_coast": "West Coast", "texas_southwest": "Texas / Southwest",
    }
    for ir in _INTL_REGIONS:
        _region_display[ir] = "International"

    if pipeline:
        raw_board = pipeline.get_rankings_board(grade=grade, top_n=9999)

        # Add display state + recruit status fields to each entry
        for p in raw_board:
            p["state"] = _region_display.get(p.get("region", ""), p.get("region", ""))
            # Look up recruit object for top_schools / status
            _r = None
            for g_prospects in pipeline.classes.values():
                for hp in g_prospects:
                    if hp.recruit.recruit_id == p["recruit_id"]:
                        _r = hp.recruit
                        break
                if _r:
                    break
            if _r:
                p["status"] = _r.status
                p["committed_to"] = _r.committed_to or ""
                p["top_schools"] = list(_r.top_schools[:3])
                p["num_offers"] = len(_r.offers)
            else:
                p["status"] = ""
                p["committed_to"] = ""
                p["top_schools"] = []
                p["num_offers"] = 0

        # Build state list from data
        all_states = sorted({p["state"] for p in raw_board})

        # Apply filters
        if position:
            raw_board = [p for p in raw_board if p["position"] == position]
        if stars_filter:
            try:
                sv = int(stars_filter)
                raw_board = [p for p in raw_board if p["scouted_stars"] == sv]
            except ValueError:
                pass
        if state_filter:
            raw_board = [p for p in raw_board if p["state"] == state_filter]
        if search_q:
            q_lower = search_q.lower()
            raw_board = [p for p in raw_board if q_lower in p["name"].lower()
                         or q_lower in p.get("high_school", "").lower()
                         or q_lower in p.get("hometown", "").lower()]

        # Re-number ranks after filtering
        for i, p in enumerate(raw_board):
            p["display_rank"] = i + 1

        board = raw_board
        if board:
            visible_attrs = sorted(board[0].get("visible_attributes", {}).keys())

    return templates.TemplateResponse("recruiting/hs_rankings.html", _ctx(
        request,
        section="recruiting",
        grade=grade,
        position=position,
        positions=POSITIONS,
        stars_filter=stars_filter,
        state_filter=state_filter,
        search_q=search_q,
        all_states=all_states,
        board=board,
        visible_attrs=visible_attrs,
    ))


@router.get("/recruiting/draft-classes", response_class=HTMLResponse)
def recruiting_draft_classes(request: Request):
    from engine.player_card import player_to_card

    active_class = request.query_params.get("class_year", "Senior")
    session_id = request.query_params.get("session", "")
    class_years = ["Freshman", "Sophomore", "Junior", "Senior"]

    dynasty, season, sid = _get_dynasty_for_classes()
    if session_id:
        # Try to load specific session
        try:
            from api.main import sessions
            sess = sessions.get(session_id, {})
            dynasty = sess.get("dynasty", dynasty)
            season = sess.get("season", season)
            sid = session_id
        except Exception:
            pass

    players = []
    class_counts = {}
    if dynasty and season and hasattr(season, "teams"):
        for class_year in class_years:
            count = 0
            for team_name, team in season.teams.items():
                conf = dynasty.get_team_conference(team_name) if dynasty else ""
                prestige = dynasty.team_prestige.get(team_name, 50) if dynasty else 50
                for player in team.players:
                    py = getattr(player, "year", "")
                    if py == class_year or (class_year == "Senior" and py == "Graduate"):
                        count += 1
                        if class_year == active_class:
                            card = player_to_card(player, team_name)
                            players.append({
                                "full_name": card.full_name,
                                "player": card.full_name,
                                "position": card.position,
                                "overall": card.overall,
                                "potential": card.potential,
                                "development": card.development,
                                "team": team_name,
                                "conference": conf,
                                "prestige": prestige,
                                "speed": card.speed,
                                "stamina": card.stamina,
                                "agility": card.agility,
                                "power": card.power,
                                "awareness": card.awareness,
                                "hands": card.hands,
                                "kicking": card.kicking,
                                "tackling": card.tackling,
                                "hometown": f"{card.hometown_city}, {card.hometown_state}",
                            })
            class_counts[class_year] = count

        # Sort by overall descending
        players.sort(key=lambda p: -p["overall"])

    return templates.TemplateResponse("recruiting/draft_classes.html", _ctx(
        request,
        section="recruiting",
        active_class=active_class,
        class_years=class_years,
        players=players,
        class_counts=class_counts,
        session_id=sid or "",
    ))


@router.get("/recruiting/pro-pipeline", response_class=HTMLResponse)
def recruiting_pro_pipeline(request: Request):
    pipeline, dynasty, sid = _get_recruiting_pipeline()

    # Build intake preview from pipeline's upcoming 12th graders
    intake_classes = {}
    graduates = []

    if pipeline:
        # Each grade represents a future intake year
        for grade in ["12th", "11th", "10th", "9th"]:
            prospects = pipeline.classes.get(grade, [])
            intake_label = {
                "12th": "intake_1",
                "11th": "intake_2",
                "10th": "intake_3",
                "9th": "intake_4",
            }[grade]
            intake_classes[intake_label] = [
                {
                    "first_name": p.recruit.first_name,
                    "last_name": p.recruit.last_name,
                    "position": p.recruit.position,
                    "stars": p.scouted_stars,
                    "true_overall": p.recruit.true_overall,
                    "true_potential": p.recruit.true_potential,
                    "true_development": p.recruit.true_development,
                    "hometown": p.recruit.hometown,
                    "high_school": p.recruit.high_school,
                    "region": p.recruit.region,
                }
                for p in prospects
            ]

    # Get graduates from dynasty if available
    dynasty_d, season, s_sid = _get_dynasty_for_classes()
    if dynasty_d and season and hasattr(season, "teams"):
        from engine.player_card import player_to_card
        for team_name, team in season.teams.items():
            conf = dynasty_d.get_team_conference(team_name)
            for player in team.players:
                py = getattr(player, "year", "")
                if py in ("Senior", "Graduate"):
                    card = player_to_card(player, team_name)
                    graduates.append({
                        "full_name": card.full_name,
                        "position": card.position,
                        "overall": card.overall,
                        "potential": card.potential,
                        "college_team": team_name,
                        "conference": conf,
                        "speed": card.speed,
                        "power": card.power,
                        "awareness": card.awareness,
                    })
        graduates.sort(key=lambda p: -p["overall"])

    return templates.TemplateResponse("recruiting/pro_pipeline.html", _ctx(
        request,
        section="recruiting",
        intake_classes=intake_classes,
        graduates=graduates,
    ))


# ── SIGNING TRACKER / RECRUIT PROFILES / COMMISSIONER ──────────────────


def _get_dynasty_recruiting_data():
    """Get signing log, phase summary, and recruit pool from active dynasty."""
    try:
        from api.main import sessions
        for sid, sess in sessions.items():
            dynasty = sess.get("dynasty")
            if dynasty and hasattr(dynasty, "recruiting_history") and dynasty.recruiting_history:
                latest_year = max(dynasty.recruiting_history.keys())
                data = dynasty.recruiting_history[latest_year]
                return data, dynasty, sid
        return None, None, None
    except Exception:
        return None, None, None


def _get_recruit_pool():
    """Get the last recruit pool from any active session.

    Falls back to HS pipeline 12th graders if no signing pool exists yet.
    Also works for season-only mode via lazily created pipelines.
    """
    try:
        from api.main import sessions
        for sid, sess in sessions.items():
            dynasty = sess.get("dynasty")
            # Prefer the actual signing pool (set during run_offseason)
            if dynasty and hasattr(dynasty, "_last_recruit_pool") and dynasty._last_recruit_pool:
                return dynasty._last_recruit_pool, dynasty, sid

        # Fall back to pipeline seniors (dynasty or session-level)
        for sid, sess in sessions.items():
            pipeline = _get_or_create_pipeline(sess, sid)
            if pipeline and hasattr(pipeline, "classes") and "12th" in pipeline.classes:
                seniors = [p.recruit for p in pipeline.classes["12th"]]
                if seniors:
                    return seniors, sess.get("dynasty"), sid

        # Fall back to HS league graduating class
        for sid, sess in sessions.items():
            dynasty = sess.get("dynasty")
            if dynasty and hasattr(dynasty, "_hs_league") and dynasty._hs_league:
                try:
                    from engine.hs_league import graduating_class_to_recruits
                    recruits = graduating_class_to_recruits(dynasty._hs_league)
                    if recruits:
                        return recruits, dynasty, sid
                except Exception:
                    pass
        return None, None, None
    except Exception:
        return None, None, None


@router.get("/recruiting/signing-tracker", response_class=HTMLResponse)
def recruiting_signing_tracker(request: Request):
    """Signing Day Tracker: phased signing log, class rankings, walk-ons."""
    data, dynasty, sid = _get_dynasty_recruiting_data()

    phase_summary = {}
    signing_log = []
    class_rankings = []
    walkons = {}
    active_phase = request.query_params.get("phase", "all")

    if data:
        phase_summary = data.get("phase_summary", {})
        signing_log = data.get("signing_log", [])
        class_rankings = data.get("class_rankings", [])
        walkons = data.get("walkons", {})

        # Filter signing log by phase if needed
        if active_phase and active_phase != "all":
            signing_log = [e for e in signing_log if e.get("phase") == active_phase]

    return templates.TemplateResponse("recruiting/signing_tracker.html", _ctx(
        request,
        section="recruiting",
        phase_summary=phase_summary,
        signing_log=signing_log,
        class_rankings=class_rankings,
        walkons=walkons,
        active_phase=active_phase,
    ))


@router.get("/recruiting/recruit/{recruit_id}", response_class=HTMLResponse)
def recruiting_recruit_profile(request: Request, recruit_id: str):
    """Individual recruit profile with shortlists, crystal ball, timeline."""
    pool, dynasty, sid = _get_recruit_pool()

    recruit_data = None
    recruit_obj = None
    grade_pool = None  # the pool (grade class) where recruit was found

    # First try the signing pool (12th graders / active pool)
    if pool:
        for r in pool:
            if r.recruit_id == recruit_id:
                recruit_data = r.to_dict()
                recruit_data["full_name"] = r.full_name
                recruit_data["true_overall"] = r.true_overall
                recruit_obj = r
                grade_pool = pool
                break

    # If not found in signing pool, search all HS pipeline grades
    # (dynasty pipelines AND session-level pipelines for season-only mode)
    if not recruit_obj:
        try:
            from api.main import sessions
            for _sid, sess in sessions.items():
                if recruit_obj:
                    break
                pipeline = _get_or_create_pipeline(sess, _sid)
                if not pipeline or not hasattr(pipeline, "classes"):
                    continue
                for grade, prospects in pipeline.classes.items():
                    if recruit_obj:
                        break
                    for p in prospects:
                        if p.recruit.recruit_id == recruit_id:
                            recruit_obj = p.recruit
                            recruit_data = recruit_obj.to_dict()
                            recruit_data["full_name"] = recruit_obj.full_name
                            recruit_data["true_overall"] = recruit_obj.true_overall
                            dynasty = sess.get("dynasty")
                            sid = _sid
                            # Build grade-level pool for rankings
                            grade_pool = [pp.recruit for pp in prospects]
                            recruit_data["grade"] = grade
                            break
        except Exception:
            pass

    # Compute rankings from pool (national, position, regional)
    if grade_pool and recruit_obj:
        sorted_pool = sorted(grade_pool, key=lambda r: (-r.stars, -r.overall_estimate))
        for i, r in enumerate(sorted_pool):
            if r.recruit_id == recruit_id:
                recruit_data["national_rank"] = i + 1
                break
        recruit_data["national_total"] = len(sorted_pool)

        pos_peers = [r for r in sorted_pool if r.position == recruit_obj.position]
        for i, r in enumerate(pos_peers):
            if r.recruit_id == recruit_id:
                recruit_data["position_rank"] = i + 1
                break
        recruit_data["position_total"] = len(pos_peers)

        region_peers = [r for r in sorted_pool if r.region == recruit_obj.region]
        for i, r in enumerate(region_peers):
            if r.recruit_id == recruit_id:
                recruit_data["regional_rank"] = i + 1
                break
        recruit_data["regional_total"] = len(region_peers)

        recruit_data["overall_estimate"] = recruit_obj.overall_estimate
        recruit_data["num_offers"] = len(recruit_obj.offers)

    if not recruit_data:
        # Try from signing log in recruiting history
        data, dynasty, sid = _get_dynasty_recruiting_data()
        if data:
            # Build a minimal recruit card from signing log entry
            for entry in data.get("signing_log", []):
                if entry.get("recruit_id") == recruit_id:
                    recruit_data = {
                        "recruit_id": recruit_id,
                        "full_name": entry.get("recruit", "Unknown"),
                        "first_name": entry.get("recruit", "Unknown").split()[0],
                        "last_name": " ".join(entry.get("recruit", "Unknown").split()[1:]),
                        "position": entry.get("position", ""),
                        "stars": entry.get("stars", 0),
                        "status": "signed",
                        "committed_to": entry.get("team", ""),
                        "signing_phase": entry.get("phase", ""),
                        "signing_week": entry.get("week", 0),
                        "top_schools": [],
                        "finalist_schools": [],
                        "school_interest": {},
                        "crystal_ball": {},
                        "timeline": [{"event": f"Signed with {entry.get('team', '')}", "phase": entry.get("phase", ""), "week": entry.get("week", 0)}],
                        "decision_speed": "normal",
                        "decision_date": None,
                        "offers": [entry.get("team", "")],
                        "scout_level": "none",
                        "hometown": "",
                        "high_school": "",
                        "height": "",
                        "weight": 0,
                        "region": "",
                    }
                    break

    if not recruit_data:
        recruit_data = {"full_name": "Recruit Not Found", "status": "unknown", "stars": 0,
                        "position": "", "top_schools": [], "finalist_schools": [],
                        "school_interest": {}, "crystal_ball": {}, "timeline": [],
                        "offers": [], "scout_level": "none", "committed_to": None,
                        "decision_speed": "", "decision_date": None,
                        "signing_phase": None, "signing_week": 0,
                        "hometown": "", "high_school": "", "height": "", "weight": 0, "region": ""}

    # Generate face photo from recruit_id (same ID becomes player_id on signing)
    _rid = recruit_data.get("recruit_id", "")
    face_src = _face_url_for(_rid, recruit_data.get("committed_to") or recruit_data.get("high_school") or "") if _rid else None

    # Real ratings by default; `?ratings=scout` shows your staff's estimates.
    scout = None
    if recruit_obj is not None:
        from engine.scouting import site_view
        scout = site_view(recruit_obj, dynasty=dynasty,
                          owner_team=recruit_obj.committed_to if recruit_obj.signed else None,
                          scout_level=recruit_obj.scout_level)

    return templates.TemplateResponse("recruiting/recruit_profile.html", _ctx(
        request,
        section="recruiting",
        recruit=recruit_data,
        face_src=face_src,
        scout=scout,
        scout_on=_scout_on(request),
        cares=_cares_ctx(recruit_obj) if recruit_obj is not None else None,
        your=_recruit_for_you(recruit_obj, dynasty),
    ))


def _recruit_for_you(recruit, dyn):
    """How a recruit sees the user's program: how far it is from her home
    and whether her skills fit its scheme. Both can be seen before signing."""
    try:
        if recruit is None or dyn is None:
            return None
        from engine import motivation as mo
        team = dyn.coach.team_name
        season = dyn.seasons.get(dyn.current_year - 1) or dyn.seasons.get(dyn.current_year)
        world = mo.World.build(dyn, {team: []}, dyn.current_year, season)
        d = world.miles(recruit, team)
        s = world.scheme(recruit, team)
        return {"team": team, "miles": int(round(d, -1)) if d is not None else None,
                "fit": "a good fit" if s >= 62 else ("a poor fit" if s < 40 else "an ordinary fit")}
    except Exception:
        return None


@router.get("/recruiting/commissioner", response_class=HTMLResponse)
def recruiting_commissioner(request: Request):
    """Commissioner mode: view all recruits and force-sign them."""
    pool, dynasty, sid = _get_recruit_pool()
    data, dynasty2, _ = _get_dynasty_recruiting_data()

    recruits = []
    teams = []

    if pool:
        for r in pool:
            recruits.append({
                "recruit_id": r.recruit_id,
                "full_name": r.full_name,
                "first_name": r.first_name,
                "last_name": r.last_name,
                "position": r.position,
                "stars": r.stars,
                "status": r.status,
                "committed_to": r.committed_to or "",
                "signed": r.signed,
                "hometown": r.hometown,
            })

    dynasty_obj = dynasty or dynasty2
    if dynasty_obj and hasattr(dynasty_obj, "team_histories"):
        teams = sorted(dynasty_obj.team_histories.keys())

    message = request.query_params.get("msg")

    return templates.TemplateResponse("recruiting/commissioner.html", _ctx(
        request,
        section="recruiting",
        recruits=recruits,
        teams=teams,
        message=message,
    ))


@router.post("/recruiting/commissioner/force-sign")
async def recruiting_commissioner_force_sign(request: Request):
    """Force-sign a recruit to a team (commissioner override)."""
    from starlette.responses import RedirectResponse
    from engine.recruiting import commissioner_force_sign

    form = await request.form()
    recruit_id = form.get("recruit_id", "")
    team_name = form.get("team_name", "")

    if not recruit_id or not team_name:
        return RedirectResponse(
            url="/stats/recruiting/commissioner?msg=Missing+recruit+or+team",
            status_code=303,
        )

    pool, dynasty, sid = _get_recruit_pool()
    if not pool:
        return RedirectResponse(
            url="/stats/recruiting/commissioner?msg=No+active+recruit+pool",
            status_code=303,
        )

    target = None
    for r in pool:
        if r.recruit_id == recruit_id:
            target = r
            break

    if not target:
        return RedirectResponse(
            url="/stats/recruiting/commissioner?msg=Recruit+not+found",
            status_code=303,
        )

    commissioner_force_sign(target, team_name)
    msg = f"Force-signed+{target.full_name}+to+{team_name}"
    return RedirectResponse(
        url=f"/stats/recruiting/commissioner?msg={msg}",
        status_code=303,
    )


# ═══════════════════════════════════════════════════════════════════════
# MY TEAM — ROSTER BUILDER PAGES
# ═══════════════════════════════════════════════════════════════════════

def _get_my_team_api():
    """Call the My Team API endpoints and return data."""
    try:
        from api.main import sessions, _get_my_team_session, _ensure_roster_builder
        return sessions, _get_my_team_session, _ensure_roster_builder
    except Exception:
        return None, None, None


def _my_team_context(request):
    """Build context for My Team pages — finds active session and team."""
    try:
        from api.main import (
            sessions, _get_my_team_session, _ensure_roster_builder,
            _serialize_portal_entry, POSITION_TAGS,
        )
        # The game you were last in, not the first one loaded.
        sess, sid, team_name, season = _get_my_team_session(_my_team_sid(request) or "")
        builder = _ensure_roster_builder(sess, sid, team_name, season)
        return sess, sid, team_name, season, builder
    except Exception:
        return None, None, None, None, None


@router.get("/my-team/", response_class=HTMLResponse)
def my_team_dashboard(request: Request):
    """My Team dashboard — roster overview, NIL budget, position gaps."""
    sess, sid, team_name, season, builder = _my_team_context(request)

    roster_data = []
    pos_counts = {}
    avg_overall = 0
    nil_data = {}

    if builder and season:
        from engine.player_card import player_to_card
        team = season.teams[team_name]

        # Build lookup of career data from roster_cards (seeded with backstory)
        career_lookup = {}
        for rc in builder.get("roster_cards", []):
            career_lookup[rc.player_id] = rc

        for p in team.players:
            card = player_to_card(p, team_name)
            pos_counts[card.position] = pos_counts.get(card.position, 0) + 1

            # Pull career history from seeded roster card
            rc = career_lookup.get(card.player_id)
            career_games = 0
            career_yards = 0
            career_tds = 0
            career_tackles = 0
            prev_team = ""
            awards = []
            if rc:
                career_games = sum(s.games_played for s in rc.career_seasons)
                career_yards = sum(s.total_yards for s in rc.career_seasons)
                career_tds = sum(s.touchdowns for s in rc.career_seasons)
                career_tackles = sum(s.tackles for s in rc.career_seasons)
                awards = rc.career_awards
                # Find if player was at a different school
                for s in rc.career_seasons:
                    if s.team and s.team != team_name:
                        prev_team = s.team
                        break

            roster_data.append({
                "player_id": card.player_id,
                "name": card.full_name,
                "position": card.position,
                "overall": card.overall,
                "potential": card.potential,
                "year": card.year,
                "speed": card.speed,
                "stamina": card.stamina,
                "agility": card.agility,
                "power": card.power,
                "awareness": card.awareness,
                "hands": card.hands,
                "gpa": getattr(card, "gpa", rc.gpa if rc else 3.0),
                "sat_score": getattr(card, "sat_score", rc.sat_score if rc else 1050),
                "field_intelligence": getattr(card, "field_intelligence", rc.field_intelligence if rc else 50),
                "coachability": getattr(card, "coachability", rc.coachability if rc else 50),
                "career_games": career_games,
                "career_yards": career_yards,
                "career_tds": career_tds,
                "career_tackles": career_tackles,
                "prev_team": prev_team,
                "awards": awards,
            })
        roster_data.sort(key=lambda x: -x["overall"])
        if roster_data:
            avg_overall = sum(r["overall"] for r in roster_data) // len(roster_data)

        nil = builder["nil_program"]
        nil_data = {
            "annual_budget": nil.annual_budget,
            "recruiting_pool": nil.recruiting_pool,
            "portal_pool": nil.portal_pool,
            "retention_pool": nil.retention_pool,
            "recruiting_remaining": nil.recruiting_remaining,
            "portal_remaining": nil.portal_remaining,
            "retention_remaining": nil.retention_remaining,
        }

    ideal = {"Viper": 3, "Zeroback": 3, "Halfback": 4, "Wingback": 4,
             "Slotback": 4, "Keeper": 3, "Offensive Line": 8, "Defensive Line": 7, **EXPANSION_DEPTH}
    gaps = {}
    for pos, need in ideal.items():
        have = pos_counts.get(pos, 0)
        if have < need:
            gaps[pos] = need - have

    return templates.TemplateResponse("my_team/dashboard.html", _ctx(
        request,
        section="my-team",
        team_name=team_name or "No Team",
        prestige=builder["prestige"] if builder else 0,
        phase=builder["phase"] if builder else "none",
        roster=roster_data,
        roster_size=len(roster_data),
        avg_overall=avg_overall,
        pos_counts=pos_counts,
        position_gaps=gaps,
        nil=nil_data,
        retention_count=len(builder["retention_risks"]) if builder else 0,
        portal_round=builder["portal_round"] if builder else 0,
        portal_max_rounds=builder["portal_max_rounds"] if builder else 5,
        transfer_cap=builder["portal"].transfer_cap if builder else 0,
        session_id=sid or "",
        has_session=builder is not None,
    ))


@router.get("/my-team/retention", response_class=HTMLResponse)
def my_team_retention(request: Request):
    """Retention page — lock down at-risk players with NIL."""
    sess, sid, team_name, season, builder = _my_team_context(request)

    risks = []
    nil_data = {}
    if builder:
        for r in builder["retention_risks"]:
            retained = r.player_id in builder["retained_players"]
            risks.append({**r.to_dict(), "retained": retained})

        nil = builder["nil_program"]
        nil_data = {
            "retention_pool": nil.retention_pool,
            "retention_remaining": nil.retention_remaining,
            "retention_spent": nil.retention_spent,
        }

    return templates.TemplateResponse("my_team/retention.html", _ctx(
        request,
        section="my-team",
        team_name=team_name or "No Team",
        risks=risks,
        nil=nil_data,
        retained_count=len(builder["retained_players"]) if builder else 0,
        session_id=sid or "",
    ))


@router.get("/my-team/portal", response_class=HTMLResponse)
def my_team_portal(request: Request):
    """Transfer Portal — timed rounds, bidding, CPU competition."""
    sess, sid, team_name, season, builder = _my_team_context(request)

    available = []
    committed = []
    portal_results = []
    nil_data = {}

    if builder:
        from api.main import _serialize_portal_entry
        portal = builder["portal"]
        for i, e in enumerate(portal.entries):
            if e.committed_to or e.withdrawn:
                if e.committed_to == team_name:
                    d = _serialize_portal_entry(e)
                    committed.append(d)
                continue
            d = _serialize_portal_entry(e)
            # Real ratings by default; `?ratings=scout` shows your staff's estimates.
            if _scout_on(request):
                from engine.scouting import apply_estimates
                apply_estimates(d, e.player_card, dynasty=(sess or {}).get("dynasty"), season=season)
            d["global_index"] = i
            bid = builder["portal_bids"].get(i)
            d["my_bid"] = bid["amount"] if bid else None
            available.append(d)

        nil = builder["nil_program"]
        nil_data = {
            "portal_pool": nil.portal_pool,
            "portal_remaining": nil.portal_remaining,
            "portal_spent": nil.portal_spent,
        }
        portal_results = builder["portal_results"]

    return templates.TemplateResponse("my_team/portal.html", _ctx(
        request,
        section="my-team",
        team_name=team_name or "No Team",
        available=available,
        committed=committed,
        scout_on=_scout_on(request),
        portal_round=builder["portal_round"] if builder else 0,
        portal_max_rounds=builder["portal_max_rounds"] if builder else 5,
        transfer_cap=builder["portal"].transfer_cap if builder else 0,
        transfers_remaining=builder["portal"].transfers_remaining(team_name) if builder else 0,
        nil=nil_data,
        portal_results=portal_results,
        session_id=sid or "",
    ))


# ── Form POST handlers (redirect back to pages after action) ──

@router.post("/my-team/retention/lock", response_class=HTMLResponse)
async def my_team_retention_lock_post(request: Request):
    """Handle retention lock form submission."""
    form = await request.form()
    sess, sid, team_name, season, builder = _my_team_context(request)
    if not builder:
        return RedirectResponse(url="/stats/my-team/retention", status_code=303)

    player_id = form.get("player_id", "")
    amount = float(form.get("amount", 0))
    nil = builder["nil_program"]

    if player_id and player_id not in builder["retained_players"]:
        deal = nil.make_deal("retention", player_id, player_id, amount)
        if deal:
            builder["retained_players"].append(player_id)

    return RedirectResponse(url="/stats/my-team/retention", status_code=303)


@router.post("/my-team/portal/bid", response_class=HTMLResponse)
async def my_team_portal_bid_post(request: Request):
    """Handle portal bid form submission."""
    form = await request.form()
    sess, sid, team_name, season, builder = _my_team_context(request)
    if not builder:
        return RedirectResponse(url="/stats/my-team/portal", status_code=303)

    entry_index = int(form.get("entry_index", -1))
    nil_amount = float(form.get("nil_amount", 0))
    portal = builder["portal"]

    if 0 <= entry_index < len(portal.entries):
        entry = portal.entries[entry_index]
        if not entry.committed_to and not entry.withdrawn:
            nil = builder["nil_program"]
            if nil_amount <= nil.portal_remaining:
                builder["portal_bids"][entry_index] = {
                    "amount": nil_amount,
                    "team": team_name,
                }

    return RedirectResponse(url="/stats/my-team/portal", status_code=303)


@router.post("/my-team/portal/advance", response_class=HTMLResponse)
async def my_team_portal_advance_post(request: Request):
    """Advance the portal to the next round — resolve bids and CPU offers."""
    import random as _rnd
    sess, sid, team_name, season, builder = _my_team_context(request)
    if not builder:
        return RedirectResponse(url="/stats/my-team/portal", status_code=303)

    portal = builder["portal"]
    nil = builder["nil_program"]

    if builder["portal_round"] >= builder["portal_max_rounds"]:
        return RedirectResponse(url="/stats/my-team/portal", status_code=303)

    rng = _rnd.Random(hash(sid) + builder["portal_round"])
    builder["portal_round"] += 1
    round_num = builder["portal_round"]
    round_results = []

    # CPU teams and their prestige (sample for speed)
    from engine.transfer_portal import estimate_prestige_from_roster
    cpu_teams = [t for t in season.teams if t != team_name]
    prestige_map = {}
    for t in cpu_teams[:50]:
        prestige_map[t] = estimate_prestige_from_roster(season.teams[t].players)

    available_entries = [(i, e) for i, e in enumerate(portal.entries)
                         if not e.committed_to and not e.withdrawn]

    # Aggression ramps up each round — later rounds mean more urgency
    aggression = 0.6 + (round_num / builder["portal_max_rounds"]) * 0.4

    for idx, entry in available_entries:
        card = entry.player_card
        # Nearly all players attract interest each round
        interest_chance = min(0.98, 0.7 + (card.overall / 100.0) * 0.3)
        if rng.random() > interest_chance:
            continue

        # Tiered interest: elite players draw huge crowds, low-tier draw few
        ovr = card.overall
        if ovr >= 75:
            n_interested = rng.randint(7, min(10, len(prestige_map)))
        elif ovr >= 65:
            n_interested = rng.randint(5, min(7, len(prestige_map)))
        elif ovr >= 55:
            n_interested = rng.randint(4, min(6, len(prestige_map)))
        elif ovr >= 45:
            n_interested = rng.randint(3, min(5, len(prestige_map)))
        else:
            n_interested = rng.randint(1, min(3, len(prestige_map)))

        if n_interested == 0:
            continue
        interested = rng.sample(list(prestige_map.keys()), n_interested)
        # Get coaching quality for each team (if available)
        def _team_coaching_score(t):
            try:
                staffs = sess.get("coaching_staffs") or (season.coaching_staffs if hasattr(season, "coaching_staffs") else {})
                staff = staffs.get(t, {})
                hc = staff.get("head_coach")
                if hc and hasattr(hc, "development"):
                    return (hc.development + hc.recruiting) / 2.0
                elif isinstance(hc, dict):
                    return (hc.get("development", 50) + hc.get("recruiting", 50)) / 2.0
            except Exception:
                pass
            return 50.0

        best_cpu = None
        best_score = -1
        for t in interested:
            p = prestige_map.get(t, 50)
            coaching = _team_coaching_score(t)
            # Decision: prestige (35%) + coaching quality (25%) + NIL/culture (20%) + geography (20%)
            score = (p * 0.35
                    + coaching * 0.25
                    + rng.uniform(8, 30)    # NIL / culture / scheme fit
                    + rng.uniform(8, 25))   # geography / personal preference
            if score > best_score:
                best_score = score
                best_cpu = t

        # Human bid
        human_bid = builder["portal_bids"].get(idx)
        human_score = 0
        if human_bid:
            p = builder["prestige"]
            coaching = _team_coaching_score(team_name)
            nil_factor = min(25, (human_bid["amount"] / max(1, nil.portal_pool)) * 35)
            # Same formula: prestige + coaching + NIL + geography
            human_score = (p * 0.35
                          + coaching * 0.25
                          + nil_factor
                          + rng.uniform(8, 25)
                          + rng.uniform(-3, 8))

        cpu_score = best_score if best_cpu else 0

        # Low threshold = lots of signings per round (target 20-30)
        # Round 1: threshold 15, Round 5: threshold 0 (everyone decides)
        commit_threshold = max(0, 18 - round_num * 4)

        winner = None
        if human_score > cpu_score and human_score > commit_threshold and human_bid:
            winner = team_name
        elif cpu_score > commit_threshold and (not human_bid or cpu_score > human_score):
            winner = best_cpu
        elif round_num >= builder["portal_max_rounds"]:
            # Last round: everyone decides
            if human_score > cpu_score and human_bid:
                winner = team_name
            elif best_cpu:
                winner = best_cpu

        if winner:
            entry.committed_to = winner
            result = {
                "player_name": card.full_name,
                "position": card.position,
                "overall": card.overall,
                "destination": winner,
                "round": round_num,
                "is_human": winner == team_name,
            }

            if winner == team_name and human_bid:
                nil.make_deal("portal", card.player_id, card.full_name, human_bid["amount"])
                from engine.game_engine import Player, assign_archetype
                from engine.front_ratings import front_kwargs as _front_kwargs
                new_player = Player(
                    number=max((p.number for p in season.teams[team_name].players), default=0) + 1,
                    name=card.full_name, position=card.position,
                    speed=card.speed, stamina=card.stamina, kicking=card.kicking,
                    lateral_skill=card.lateral_skill, tackling=card.tackling,
                    agility=card.agility, power=card.power, awareness=card.awareness,
                    hands=card.hands, kick_power=card.kick_power, kick_accuracy=card.kick_accuracy,
                    player_id=card.player_id, year=card.year,
                    potential=card.potential, development=card.development,
                    **_front_kwargs(card),
                )
                new_player.archetype = assign_archetype(new_player)
                season.teams[team_name].players.append(new_player)
                result["nil_spent"] = human_bid["amount"]

            round_results.append(result)

    builder["portal_bids"] = {}
    builder["portal_results"].append({"round": round_num, "signings": round_results})

    return RedirectResponse(url="/stats/my-team/portal", status_code=303)


@router.post("/my-team/sim", response_class=HTMLResponse)
async def my_team_simulate_post(request: Request):
    """Simulate the next week (or finish remaining weeks if 'all' param)."""
    form = await request.form()
    sim_all = form.get("sim_all", "") == "1"

    sess, sid, team_name, season, builder = _my_team_context(request)
    if not builder or not season:
        return RedirectResponse(url="/stats/my-team/finalize", status_code=303)

    # Set phase to regular so simulation can proceed
    if sess["phase"] in ("setup", "portal"):
        sess["phase"] = "regular"
    if builder:
        builder["phase"] = "ready"

    try:
        if sim_all:
            # Simulate remaining weeks one at a time (safer than simulate_season)
            for _ in range(50):  # safety cap
                if season.is_regular_season_complete():
                    break
                season.simulate_week()
        else:
            # Simulate one week
            if not season.is_regular_season_complete():
                season.simulate_week()
    except Exception:
        pass

    if season.is_regular_season_complete():
        # Try bowls and playoffs
        try:
            bowl_count = sess["config"].get("bowl_count", 4)
            playoff_size = sess["config"].get("playoff_size", 8)
            if bowl_count > 0 and hasattr(season, "simulate_bowls"):
                season.simulate_bowls(bowl_count=bowl_count, playoff_size=playoff_size)
            if playoff_size > 0 and hasattr(season, "simulate_playoff"):
                season.simulate_playoff(num_teams=playoff_size)
        except Exception:
            pass
        sess["phase"] = "complete"

    return RedirectResponse(url="/stats/my-team/finalize", status_code=303)


@router.post("/my-team/run-it-back", response_class=HTMLResponse)
async def my_team_run_it_back_post(request: Request):
    """Advance to next season: age roster, graduate seniors, update prestige."""
    sess, sid, team_name, season, builder = _my_team_context(request)
    if not sess or not season:
        return RedirectResponse(url="/stats/my-team/", status_code=303)

    try:
        from api.main import my_team_run_it_back
        result = my_team_run_it_back(sid)
    except Exception:
        pass

    return RedirectResponse(url="/stats/my-team/", status_code=303)


@router.get("/my-team/finalize", response_class=HTMLResponse)
def my_team_finalize(request: Request):
    """Finalize roster and simulate season."""
    sess, sid, team_name, season, builder = _my_team_context(request)

    roster_data = []
    record = {"wins": 0, "losses": 0}
    current_week = 0
    total_weeks = 0
    is_season_started = False
    recent_games = []

    if builder and season:
        from engine.player_card import player_to_card
        team = season.teams[team_name]
        for p in team.players:
            card = player_to_card(p, team_name)
            roster_data.append({
                "name": card.full_name,
                "position": card.position,
                "overall": card.overall,
                "potential": card.potential,
                "year": card.year,
                "speed": card.speed,
                "power": card.power,
                "agility": card.agility,
                "awareness": card.awareness,
                "hands": card.hands,
                "kicking": card.kicking,
                "lateral_skill": card.lateral_skill,
                "tackling": card.tackling,
            })
        roster_data.sort(key=lambda x: -x["overall"])

        if hasattr(season, "standings") and team_name in season.standings:
            rec = season.standings[team_name]
            record = {"wins": getattr(rec, "wins", 0), "losses": getattr(rec, "losses", 0)}

        # Figure out current week progress
        if hasattr(season, "schedule"):
            completed = [g for g in season.schedule if g.completed]
            total_weeks = max((g.week for g in season.schedule), default=0) if season.schedule else 0
            current_week = max((g.week for g in completed), default=0) if completed else 0
            is_season_started = len(completed) > 0

            # Get recent games for human team
            for g in completed:
                is_home = g.home_team == team_name
                is_away = g.away_team == team_name
                if is_home or is_away:
                    opp = g.away_team if is_home else g.home_team
                    my_score = g.home_score if is_home else g.away_score
                    opp_score = g.away_score if is_home else g.home_score
                    won = my_score > opp_score
                    recent_games.append({
                        "week": g.week,
                        "opponent": opp,
                        "my_score": my_score,
                        "opp_score": opp_score,
                        "won": won,
                        "home": is_home,
                    })
            recent_games.sort(key=lambda x: x["week"], reverse=True)

    phase = builder["phase"] if builder else "none"
    season_phase = sess["phase"] if sess else "setup"
    is_complete = season_phase == "complete" or (season and season.is_regular_season_complete())
    is_champion = (hasattr(season, "champion") and season.champion == team_name) if season else False
    prestige = builder["prestige"] if builder else 0

    return templates.TemplateResponse("my_team/finalize.html", _ctx(
        request,
        section="my-team",
        team_name=team_name or "No Team",
        roster=roster_data,
        roster_size=len(roster_data),
        phase=phase,
        season_phase=season_phase,
        record=record,
        is_champion=is_champion,
        is_complete=is_complete,
        is_season_started=is_season_started,
        prestige=prestige,
        current_week=current_week,
        total_weeks=total_weeks,
        recent_games=recent_games[:10],
        session_id=sid or "",
    ))


# ═══════════════════════════════════════════════════════════════
# HIGH SCHOOL LEAGUE
# ═══════════════════════════════════════════════════════════════
# The HS league feeds every dynasty's recruiting classes.  These pages show
# its season: champions, state and conference standings, teams and their
# players.  Regular season games use a quick model fitted to the engine;
# state finals, regionals and national games are full engine games.

def _get_hs_league():
    """Read the same saved competition used by college recruiting."""
    from api.main import sessions
    from engine.college_feeder import ensure_college_feeder
    for sid, sess in sessions.items():
        dynasty = sess.get("dynasty")
        if dynasty:
            ensure_college_feeder(dynasty)
            return dynasty._hs_league, dynasty, sid
    return None, None, None


def _hs_player_row(p):
    from engine.talent import stars_for_level
    stars = stars_for_level(p.level) if getattr(p, "level", 0) else p.potential
    return {
        "name": p.name, "player_id": p.player_id, "number": p.number, "position": p.position, "year": p.year,
        "overall": p.overall, "stars": stars, "development": p.development,
        "yards": p.season_yards, "tds": p.season_tds, "tackles": p.season_tackles,
        "kicks": p.season_kicks_made, "games": p.season_games,
    }


def _hs_team_row(t):
    return {
        "key": f"{t.school_name}_{t.state}", "name": t.name, "mascot": t.mascot, "state": t.state, "conference": t.conference,
        "wins": t.wins, "losses": t.losses,
        "pf": round(t.points_for, 1), "pa": round(t.points_against, 1),
        "conf_champ": t.conf_champ, "state_champ": t.state_champ,
        "region_champ": t.region_champ, "national_champ": t.national_champ,
        "seniors": len(t.seniors),
    }


def _hs_team_keys(league, prefer_state=""):
    """School name to team key; a name used in two states resolves to the
    given state's school."""
    keys = {}
    for key, t in league.teams.items():
        if t.name not in keys or t.state == prefer_state:
            keys[t.name] = key
    return keys


_HS_ROUND_LABELS = {
    "conf_final": "Conference final", "state_semi": "State semifinal",
    "state_final": "State final", "regional": "Regional",
    "national_round": "National round", "national_semi": "National semifinal",
    "national_final": "National final",
}


@router.get("/high-school/", response_class=HTMLResponse)
def high_school_index(request: Request):
    from engine.hs_league_data import STATES, REGIONS
    league, dynasty, sid = _get_hs_league()
    if league is None:
        return templates.TemplateResponse("high_school/index.html", _ctx(request, section="high-school", league=None, hs_sid=sid))
    teams = list(league.teams.values())
    ranked = sorted(teams, key=lambda t: (-t.wins, t.losses, -(t.points_for - t.points_against)))
    nat_games = [g for g in league.schedule
                 if g.playoff_round in ("national_round", "national_semi", "national_final")]
    states = []
    for code, data in sorted(STATES.items(), key=lambda kv: kv[1]["name"]):
        st_teams = [t for t in teams if t.state == code]
        if not st_teams:
            continue
        states.append({"code": code, "name": data["name"], "teams": len(st_teams),
                       "champion": league.state_champions.get(code, ""),
                       "champion_key": league.state_champion_keys.get(code, "")})
    tracked = {p.recruit.recruit_id for rows in dynasty._hs_pipeline.classes.values() for p in rows}
    # Team rankings and seniors page through everyone, 25 at a time, and
    # can narrow to one state.
    state_pick = request.query_params.get("state", "").upper()
    if state_pick not in STATES:
        state_pick = ""
    pick_teams = [t for t in ranked if not state_pick or t.state == state_pick]
    team_page, team_pager = _paginate(pick_teams, request, per_page=25, param="tpage", anchor="#t25-h")
    seniors = sorted((p for t in teams for p in t.seniors if not state_pick or p.state == state_pick),
                     key=lambda p: -p.overall)
    seniors, senior_pager = _paginate(seniors, request, per_page=25, param="spage", anchor="#sr-h")
    senior_rows = []
    for p in seniors:
        row = _hs_player_row(p)
        row["tracked"] = p.player_id in tracked
        row["school"] = p.high_school
        row["state"] = p.state
        senior_rows.append(row)
    return templates.TemplateResponse("high_school/index.html", _ctx(
        request, section="high-school", league=league, hs_sid=sid,
        national_champion=league.national_champion,
        national_champion_key=league.national_champion_key,
        team_keys=_hs_team_keys(league),
        national_games=[{"round": _HS_ROUND_LABELS.get(g.playoff_round, g.playoff_round),
                         "home": g.home, "away": g.away, "home_score": g.home_score,
                         "away_score": g.away_score, "winner": g.winner,
                         "home_key": g.home_key, "away_key": g.away_key, "winner_key": g.winner_key} for g in nat_games],
        regions=[{"name": r, "champion": league.region_champions.get(r, ""),
                  "champion_key": league.region_champion_keys.get(r, ""),
                  "states": REGIONS.get(r, [])} for r in REGIONS],
        states=states, top_teams=[_hs_team_row(t) for t in team_page], team_pager=team_pager,
        top_seniors=senior_rows, senior_pager=senior_pager, team_count=len(teams),
        state_pick=state_pick, state_choices=[(st["code"], st["name"]) for st in states],
        player_count=sum(len(t.players) for t in teams),
        game_count=len(league.schedule),
    ))


@router.get("/high-school/state/{code}", response_class=HTMLResponse)
def high_school_state(request: Request, code: str):
    from engine.hs_league_data import STATES
    league, dynasty, sid = _get_hs_league()
    code = code.upper()
    if league is None or code not in STATES:
        raise HTTPException(404, "State not found")
    teams = [t for t in league.teams.values() if t.state == code]
    conferences = {}
    for t in teams:
        conferences.setdefault(t.conference, []).append(t)
    conf_rows = []
    for conf, members in sorted(conferences.items()):
        members.sort(key=lambda t: (-t.wins, t.losses, -(t.points_for - t.points_against)))
        conf_rows.append({"name": conf, "teams": [_hs_team_row(t) for t in members]})
    keys = {t.key for t in teams}
    playoff = [g for g in league.schedule if g.playoff_round in ("conf_final", "state_semi", "state_final")
               and (g.home_key in keys or g.away_key in keys)]
    return templates.TemplateResponse("high_school/state.html", _ctx(
        request, section="high-school", league=league, hs_sid=sid, code=code, state_name=STATES[code]["name"],
        champion=league.state_champions.get(code, ""), champion_key=league.state_champion_keys.get(code, ""), conferences=conf_rows,
        team_keys=_hs_team_keys(league, prefer_state=code),
        playoff_games=[{"round": _HS_ROUND_LABELS.get(g.playoff_round, g.playoff_round),
                        "home": g.home, "away": g.away, "home_score": g.home_score,
                        "away_score": g.away_score, "winner": g.winner,
                         "home_key": g.home_key, "away_key": g.away_key, "winner_key": g.winner_key} for g in playoff],
    ))


@router.get("/high-school/team/{key}", response_class=HTMLResponse)
def high_school_team(request: Request, key: str):
    from engine.hs_league_data import STATES
    league, dynasty, sid = _get_hs_league()
    team = league.teams.get(key) if league else None
    if team is None:
        raise HTTPException(404, "Team not found")
    year_order = {"Senior": 0, "Junior": 1, "Sophomore": 2, "Freshman": 3}
    players = sorted(team.players, key=lambda p: (year_order.get(p.year, 9), -p.overall))
    tracked = {p.recruit.recruit_id for rows in dynasty._hs_pipeline.classes.values() for p in rows}
    games = [g for g in league.schedule if key in (g.home_key, g.away_key)]
    game_rows = []
    for g in games:
        home = g.home_key == key
        us, them = (g.home_score, g.away_score) if home else (g.away_score, g.home_score)
        game_rows.append({"opponent": g.away if home else g.home,
                          "opponent_key": g.away_key if home else g.home_key, "home": home,
                          "us": us, "them": them, "won": g.winner_key == key,
                          "round": _HS_ROUND_LABELS.get(g.playoff_round, "")})
    return templates.TemplateResponse("high_school/team.html", _ctx(
        request, section="high-school", league=league, hs_sid=sid, team=_hs_team_row(team),
        state_name=STATES.get(team.state, {}).get("name", team.state),
        players=[{**_hs_player_row(p), "tracked": p.player_id in tracked} for p in players], games=game_rows,
        team_keys=_hs_team_keys(league, prefer_state=team.state),
    ))


@router.get("/college/{session_id}/newspaper", response_class=HTMLResponse)
def college_newspaper(request: Request, session_id: str, week: int = 0, region: str = "National"):
    from engine.regional_polls import REGIONS, STATE_REGION
    api = _get_api()
    season = api["require_season"](api["get_session"](session_id))
    weeks = sorted({g.week for g in season.schedule if g.completed})
    if week not in weeks:
        week = weeks[-1] if weeks else 0
    if region not in REGIONS:
        region = "National"
    membership = {name: STATE_REGION.get(str(state).strip().upper())
                  for name, state in season.team_states.items()}
    poll = next((p for p in season.weekly_polls if p.week == week), None)
    serialized = api["serialize_poll"](poll) if poll else {}
    rankings = (serialized.get("rankings", []) if region == "National"
                else serialized.get("regional_rankings", {}).get(region, []))
    games = []
    for g in season.schedule:
        if not g.completed or g.week != week or g.home_score is None or g.away_score is None:
            continue
        if region != "National" and region not in (membership.get(g.home_team), membership.get(g.away_team)):
            continue
        games.append(g)
    games.sort(key=lambda g: abs(g.home_score - g.away_score))
    return templates.TemplateResponse("college/newspaper.html", _ctx(
        request, section="college", session_id=session_id, season_name=season.name,
        weeks=weeks, selected_week=week, regions=["National", *REGIONS],
        region=region, rankings=rankings, games=games,
    ))


# ──────────────────────────────────────────────────────────────────────
# NIL AND THE FRONT OFFICE (engine/nil_economy.py, engine/front_office.py)
# Money is in bucks (₳). The general manager runs it; the user's only say
# is firing the GM.
# ──────────────────────────────────────────────────────────────────────

def _bucks(amount, short=False):
    """₳1,234,567 or ₳1.2M; a negative amount gets a minus sign in front
    of the sign, as in −₳45,000."""
    from engine.nil_economy import fmt
    try:
        neg = float(amount or 0) < 0
    except (TypeError, ValueError):
        neg = False
    return ("\u2212" + fmt(-float(amount), short=short)) if neg else fmt(amount, short=short)


templates.env.filters["bucks"] = _bucks


def _player_nil(obj, team, dyn):
    """Her NIL deal on the newest pay sheet: amount, booster top up, kind."""
    try:
        from engine import nil_economy as ne
        if dyn is None:
            return None
        y = ne.latest_year(dyn)
        row = ((ne.book(dyn, y).get(team) or {}).get("pay") or {}).get(ne.pkey(obj)) if y else None
        if not row:
            return None
        kind = {"base": "Set by the GM", "kept": "Raise to stay", "transfer": "Transfer deal",
                "draft": "Portal draft slot", "recruit": "Recruit deal"}.get(row.get("kind"), "")
        amt = int(row.get("amount", 0))
        b = ne.book(dyn, y)
        higher = sum(1 for bk in b.values() for r in (bk.get("pay") or {}).values() if r.get("amount", 0) > amt)
        players = sum(len(bk.get("pay") or {}) for bk in b.values())
        spent = float((b.get(team) or {}).get("spent", 0) or 0)
        return {"amount": amt, "booster": int(row.get("booster", 0) or 0),
                "kind": kind, "year": y, "rank": higher + 1, "of": players,
                "share": (amt / spent) if spent > 0 else None}
    except Exception:
        return None


def _cares_ctx(obj, team=None, dyn=None, season=None):
    """What a player cares about, in plain words (engine/motivation.py)."""
    try:
        from engine import motivation as mo, nil_economy as ne
        from engine.home_miles import miles
        prof = mo.profile_of(obj)
        out = {"text": mo.describe(prof), "bars": mo.bars(prof), "miles": None, "franchise": False,
               "wants": ", ".join(mo.SHORT.get(k, k) for k in mo.top_drivers(prof))}
        if team and dyn is not None:
            d = miles(mo.home_state_of(obj), ne.home_state(team, dyn, season))
            out["miles"] = int(round(d, -1)) if d is not None and d > 60 else (0 if d is not None else None)
            deals = ne.state(dyn)["franchise_deals"].get(team) or {}
            out["franchise"] = ne.pkey(obj) in deals
        return out
    except Exception:
        return None


def _portal_why(sess, st):
    """Why each portal player left: this offseason's open portal, or the
    last one on record. Returns (year, counts by reason, rows)."""
    from engine import motivation as mo
    portal = (sess.get("offseason") or {}).get("portal")
    if portal is not None and not getattr(portal, "resolved", False):
        year = portal.year
        rows = [{"player": e.player_name, "pos": e.position, "ovr": e.overall, "from": e.origin_team,
                 "to": None, "reason": e.reason, "why": e.reason_text, "open": True}
                for e in portal.entries]
        rows.sort(key=lambda r: -r["ovr"])
    else:
        log = st.get("portal_log") or {}
        if not log:
            return None, [], []
        year = max(int(k) for k in log)
        rows = log[str(year)]
    counts = {}
    for r in rows:
        c = counts.setdefault(r["reason"], {"why": mo.REASON_TEXT.get(r["reason"], r["why"]), "n": 0,
                                           "moved": 0, "starts": 0})
        c["n"] += 1
        c["moved"] += bool(r.get("to"))
        c["starts"] += bool(r.get("to") and r.get("starts"))
    return year, sorted(counts.values(), key=lambda c: -c["n"]), rows


def _at_risk(sess, dyn, team_name):
    """Players on a roster who may leave for a reason other than money."""
    try:
        from engine import motivation as mo, nil_economy as ne
        season = sess.get("season")
        if season is None or team_name not in season.teams:
            return []
        rosters = ne.rosters_from_season(season)
        year = dyn.current_year
        world = mo.World.build(dyn, {team_name: rosters[team_name]}, year, season)
        rec = season.standings.get(team_name)
        w, l = (getattr(rec, "wins", 0), getattr(rec, "losses", 0)) if rec else (0, 0)
        return mo.at_risk(rosters[team_name], team_name, world, quality=ne.quality_map(rosters),
                          loss_rate=(l / (w + l)) if (w + l) else 0.5)[:12]
    except Exception:
        return []


def _nil_dynasty(session_id: str):
    """The session and dynasty for a NIL page. An old save gets its front
    office and pay sheets here, drawn the same way every time."""
    from engine import nil_economy as ne
    api = _get_api()
    sess = api["get_session"](session_id)
    dyn = sess.get("dynasty")
    if dyn is None:
        raise HTTPException(404, "NIL runs in dynasty mode. This session has no dynasty.")
    season = sess.get("season")
    if season is not None and str(dyn.current_year) not in ne.state(dyn)["books"]:
        ne.ensure(dyn, ne.rosters_from_season(season), dyn.current_year, season)
    elif not ne.years(dyn):
        cards = (sess.get("offseason") or {}).get("player_cards") or {}
        if cards:
            ne.ensure(dyn, cards, dyn.current_year - 1)
    return sess, dyn


def _live_money_moves(sess):
    """Players in this offseason's open portal who left for money, or None
    when no portal is open."""
    portal = (sess.get("offseason") or {}).get("portal")
    if portal is None or getattr(portal, "resolved", False):
        return None
    out = [{"player": e.player_name, "pos": e.position, "ovr": e.overall, "from": e.origin_team,
            "was": e.previous_pay, "asking": e.asking,
            "to": e.committed_to if e.committed_to != e.origin_team else None,
            "signed_for": (e.nil_offers or {}).get(e.committed_to, 0.0) if e.committed_to else 0.0,
            "offers": len(e.offers or [])}
           for e in portal.entries if getattr(e, "money_move", False)]
    out.sort(key=lambda m: -m["asking"])
    return out


def _nil_year(dyn, year):
    from engine import nil_economy as ne
    ys = ne.years(dyn)
    if not ys:
        return None, ys
    try:
        y = int(year) if year else ys[0]
    except (TypeError, ValueError):
        y = ys[0]
    return (y if y in ys else ys[0]), ys


def _sc_career_view(rec):
    """A coach's earlier career as a strength and conditioning coach, for
    the coach page. None for a coach who never was one."""
    if not rec:
        return None
    from engine import front_office as fo
    lines = [{"year": r.get("year"), "team": r.get("team"), "sentence": fo.sc_line_sentence(r),
              "injuries": r.get("injuries"), "league_injuries": r.get("league_injuries")}
             for r in reversed(rec.get("lines") or [])]
    return {"seasons": rec.get("seasons", 0), "reputation": round(rec.get("reputation", 0)),
            "programs": list(reversed(rec.get("programs") or [])),
            "line_points": rec.get("line_points", 0.0), "lines": lines,
            "ratings": [{"label": fo.SC_RATING_LABEL[k], "value": v}
                        for k, v in (rec.get("ratings") or {}).items() if k in fo.SC_RATING_LABEL]}


def _staff_window(sess):
    """True from the end of the season until the next one starts: when the
    head coach may fire and hire her S&C coach (api/main.py, _between_seasons)."""
    return sess.get("phase") in ("setup", "finalize", "complete", "offseason")


def _sc_seat_ctx(sess, dyn, team):
    """The S&C seat controls for the human's pages."""
    from engine import nil_economy as ne
    st = ne.state(dyn)
    return {"open": ne.sc_for(dyn, team) is None,
            "fired_this_year": st["user_fired_sc"].get(str(dyn.current_year)) == team,
            "window": _staff_window(sess),
            "payroll": ne.staff_payroll(dyn, team)}


def _front_office_ctx(dyn, team, year):
    """GM and S&C coach for a team, as the pages show them."""
    from engine import nil_economy as ne, front_office as fo
    gm = fo.gm_view(ne.gm_for(dyn, team), year)
    # Pay for an S&C coach from before pay existed is priced on first use.
    fo.ensure_sc_pay(ne.sc_for(dyn, team), team, (dyn.team_prestige or {}).get(team, 50), year)
    sc = fo.sc_view(ne.sc_for(dyn, team), year)
    for card in (gm, sc):
        if card:
            try:
                card["face_src"] = _coach_face_url_for(card["id"], card.get("gender") or "neutral",
                                                       team, card.get("age") or 45)
            except Exception:
                card["face_src"] = None
    return gm, sc


# ── Finances & NIL: shared numbers for every view ──────────────────────
# Everything here is derived from the pay sheets (nil_economy books), the
# GM cards and the season records. Program NIL (what the GM pays from the
# budget), booster money (outside the budget) and coach salaries (the
# coaching pool, engine/coach_money.py) are kept apart in every total.
# Ranks and statuses use the unrounded numbers; only the page rounds.

FIN_TABS = (("programs", "Programs", ""), ("conferences", "Conferences", "conferences"),
            ("players", "Player Earnings", "players"), ("gms", "General Managers", "gms"),
            ("history", "History", "history"))
FIN_INDEPENDENT = "Independents"
templates.env.globals["fin_tabs"] = FIN_TABS


def _fin_median(vals):
    v = sorted(vals)
    n = len(v)
    if not n:
        return None
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def _fin_quartiles(vals):
    v = sorted(vals)
    if not v:
        return None
    def q(p):
        k = (len(v) - 1) * p
        lo = int(k)
        hi = min(lo + 1, len(v) - 1)
        return v[lo] + (v[hi] - v[lo]) * (k - lo)
    return {"min": v[0], "q1": q(0.25), "med": q(0.5), "q3": q(0.75), "max": v[-1]}


def _fin_rank(rows, key, reverse=True, getter=None):
    """Competition ranks (1, 2, 2, 4) by `key`, highest first. Rows with no
    value get no rank."""
    get = getter or (lambda r: r.get(key))
    vals = [(get(r), i) for i, r in enumerate(rows) if get(r) is not None]
    vals.sort(key=lambda t: t[0], reverse=reverse)
    out = {}
    prev, rank = object(), 0
    for n, (v, i) in enumerate(vals, 1):
        if v != prev:
            rank, prev = n, v
        out[i] = rank
    return out


def _fin_confs(dyn, season=None):
    """Team to conference. Conferences are fixed in a dynasty (there is no
    realignment), so today's membership is every season's membership."""
    confs = {}
    try:
        src = dyn.get_conferences_dict() if getattr(dyn, "conferences", None) else {}
    except Exception:
        src = {}
    if not src and season is not None:
        src = getattr(season, "conferences", {}) or {}
    for c, teams in src.items():
        for t in teams or []:
            confs[t] = c
    return confs


def _fin_results(sess, dyn, year):
    """Wins and losses by team for a season: the season records once a
    season is booked, the live standings for the season being played."""
    out = {}
    for t, h in (getattr(dyn, "team_histories", {}) or {}).items():
        recs = getattr(h, "season_records", {}) or {}
        rec = recs.get(year) or recs.get(str(year))
        if rec and (rec.get("wins", 0) + rec.get("losses", 0) + rec.get("ties", 0)):
            out[t] = (int(rec.get("wins", 0)), int(rec.get("losses", 0)), int(rec.get("ties", 0)))
    season = sess.get("season") if sess else None
    if not out and season is not None and year == getattr(dyn, "current_year", None):
        for t, rec in (getattr(season, "standings", {}) or {}).items():
            w, l = int(getattr(rec, "wins", 0) or 0), int(getattr(rec, "losses", 0) or 0)
            ties = int(getattr(rec, "ties", 0) or 0)
            if w + l + ties:
                out[t] = (w, l, ties)
    return out


def _fin_gm_index(st):
    """Every general manager the game remembers, by id: those in a seat and
    those on the market."""
    idx = {}
    for g in st.get("gm_pool") or []:
        if isinstance(g, dict) and g.get("id"):
            idx[g["id"]] = g
    for g in (st.get("gms") or {}).values():
        if isinstance(g, dict) and g.get("id"):
            idx[g["id"]] = g
    return idx


def _fin_pay_list(b):
    """A program's pay rows for a season, or None when the full sheet was
    pruned (seasons older than four keep only the three biggest deals)."""
    pay = b.get("pay")
    if pay is None:
        return None
    return [dict(r, key=k) for k, r in pay.items()]


def _fin_rows(sess, dyn, y):
    """One row per program for season `y`, with national and conference
    ranks. Every number is unrounded."""
    from engine import nil_economy as ne, front_office as fo
    if not y:
        return []
    st = ne.state(dyn)
    confs = _fin_confs(dyn, sess.get("season") if sess else None)
    res = _fin_results(sess, dyn, y)
    gms = _fin_gm_index(st)
    rows = []
    for team, b in ne.book(dyn, y).items():
        budget = float(b.get("budget", 0) or 0)
        spent = float(b.get("spent", 0) or 0)
        pay = _fin_pay_list(b)
        if pay is not None:
            amounts = sorted((float(r.get("amount", 0) or 0) for r in pay), reverse=True)
            paid = [a for a in amounts if a > 0]
            top = max(pay, key=lambda r: r.get("amount", 0)) if pay else None
            booster = float(sum(float(r.get("booster", 0) or 0) for r in pay))
        else:
            amounts, paid = None, None
            top = (b.get("top") or [None])[0]
            booster = float(b.get("booster", 0) or 0)
        gm = gms.get(b.get("gm"))
        w, l, t = res.get(team, (None, None, 0))
        row = {
            "team": team, "conf": confs.get(team, ""),
            "market": ne.MARKET_LABEL.get(b.get("market"), b.get("market", "") or ""),
            "budget": budget, "spent": spent, "balance": budget - spent,
            "used": (spent / budget) if budget > 0 else None,
            "over": spent > budget,
            "paid": len(paid) if paid is not None else None,
            "avg": (sum(paid) / len(paid)) if paid else None,
            "med": _fin_median(paid) if paid else None,
            "top": top, "top_amount": float(top.get("amount", 0)) if top else None,
            "top_share": (float(top.get("amount", 0)) / spent) if top and spent > 0 else None,
            "top5": (sum(paid[:5]) / spent) if paid and spent > 0 else None,
            "booster": booster,
            "gm_id": b.get("gm"), "gm_name": b.get("gm_name") or fo.gm_name(gm),
            "gm_ovr": fo.gm_overall(gm) if gm else None,
            "w": w, "l": l, "t": t,
            "pct": ((w + 0.5 * t) / (w + l + t)) if w is not None and (w + l + t) else None,
            "per_win": (spent / w) if w else None,
            "prestige": b.get("prestige"),
        }
        rows.append(row)
    rows.sort(key=lambda r: -r["budget"])
    for key in ("budget", "spent", "balance", "used", "paid", "avg", "top_amount", "gm_ovr",
                "top5", "top_share", "per_win", "booster"):
        rk = _fin_rank(rows, key)
        for i, r in enumerate(rows):
            r.setdefault("rk", {})[key] = rk.get(i)
    perf = _fin_rank(rows, "pct", getter=lambda r: (r["pct"], r["w"]) if r["pct"] is not None else None)
    for i, r in enumerate(rows):
        r["rk"]["perf"] = perf.get(i)
        r["rk_gap"] = (r["rk"]["perf"] - r["rk"]["budget"]) if r["rk"]["perf"] else None
    by_conf = {}
    for i, r in enumerate(rows):
        by_conf.setdefault(r["conf"], []).append(r)
    for members in by_conf.values():
        for key in ("budget", "spent"):
            rk = _fin_rank(members, key)
            for i, r in enumerate(members):
                r.setdefault("crk", {})[key] = rk.get(i)
        r_n = len(members)
        for r in members:
            r["conf_n"] = r_n
    return rows


def _fin_national(rows):
    """The national strip. Net balance is budgets minus spending across the
    nation; money left at one program cannot cover another's deficit, so
    the unspent money and the deficits are also given apart."""
    if not rows:
        return None
    budget = sum(r["budget"] for r in rows)
    spent = sum(r["spent"] for r in rows)
    left = [r["balance"] for r in rows if r["balance"] > 0]
    short = [r["balance"] for r in rows if r["balance"] < 0]
    return {"programs": len(rows), "budget": budget, "spent": spent, "net": budget - spent,
            "median": _fin_median([r["budget"] for r in rows]),
            "used": (spent / budget) if budget > 0 else None,
            "over": sum(1 for r in rows if r["over"]),
            "unspent": sum(left), "unspent_n": len(left),
            "deficit": sum(short), "deficit_n": len(short),
            "booster": sum(r["booster"] for r in rows)}


def _fin_conf_rows(rows):
    """Conference totals. Utilization is total spending over total budget,
    never an average of the programs' percentages. Independents are kept
    apart and not ranked."""
    nat = sum(r["budget"] for r in rows) or 0
    groups = {}
    for r in rows:
        groups.setdefault(r["conf"] or FIN_INDEPENDENT, []).append(r)
    out = []
    for conf, members in groups.items():
        budgets = [m["budget"] for m in members]
        budget = sum(budgets)
        spent = sum(m["spent"] for m in members)
        hi = max(members, key=lambda m: m["budget"])
        lo = min(members, key=lambda m: m["budget"])
        pcts = [m for m in members if m["pct"] is not None]
        w = sum(m["w"] for m in pcts)
        l = sum(m["l"] for m in pcts)
        t = sum(m.get("t", 0) for m in pcts)
        out.append({
            "conf": conf, "independent": conf == FIN_INDEPENDENT, "members": len(members),
            "budget": budget, "share": (budget / nat) if nat > 0 else None,
            "avg": budget / len(members), "med": _fin_median(budgets), "spent": spent,
            "balance": budget - spent, "used": (spent / budget) if budget > 0 else None,
            "hi": hi, "lo": lo,
            "disparity": (hi["budget"] / lo["budget"]) if lo["budget"] > 0 else None,
            "over": sum(1 for m in members if m["over"]), "box": _fin_quartiles(budgets),
            "w": w, "l": l, "t": t, "pct": ((w + 0.5 * t) / (w + l + t)) if (w + l + t) else None,
            "booster": sum(m["booster"] for m in members),
        })
    ranked = [c for c in out if not c["independent"]]
    for key in ("budget", "share", "avg", "med", "spent", "balance", "used", "disparity", "over", "members"):
        rk = _fin_rank(ranked, key)
        for i, c in enumerate(ranked):
            c.setdefault("rk", {})[key] = rk.get(i)
    perf = _fin_rank(ranked, "pct")
    for i, c in enumerate(ranked):
        c["rk"]["perf"] = perf.get(i)
    ranked.sort(key=lambda c: -c["budget"])
    return ranked + [c for c in out if c["independent"]]


def _fin_players(sess, dyn, y, rows=None):
    """Every paid player in the nation for season `y`, with the program's
    payroll share and how her pay compares with players of her position
    and overall (within two points)."""
    from engine import nil_economy as ne
    if not y:
        return []
    confs = _fin_confs(dyn, sess.get("season") if sess else None)
    out = []
    for team, b in ne.book(dyn, y).items():
        pay = _fin_pay_list(b)
        if pay is None:
            pay = [dict(r, key="", partial=True) for r in (b.get("top") or [])]
        spent = float(b.get("spent", 0) or 0)
        for r in pay:
            amt = float(r.get("amount", 0) or 0)
            boo = float(r.get("booster", 0) or 0)
            out.append({"name": r.get("name", ""), "team": team, "conf": confs.get(team, ""),
                        "pos": r.get("pos", ""), "cls": _YR.get(r.get("year"), r.get("year", "") or ""),
                        "year_full": r.get("year", ""), "ovr": int(r.get("ovr", 0) or 0),
                        "amount": amt, "booster": boo, "total": amt + boo,
                        "share": (amt / spent) if spent > 0 else None,
                        "deal": _KIND.get(r.get("kind"), r.get("kind", "") or ""),
                        "franchise": bool(r.get("franchise"))})
    # Peer pay: the median for her position within two overall points.
    buckets = {}
    for p in out:
        buckets.setdefault(p["pos"], {}).setdefault(p["ovr"], []).append(p["amount"])
    for p in out:
        pool = []
        for o in range(p["ovr"] - 2, p["ovr"] + 3):
            pool.extend(buckets.get(p["pos"], {}).get(o, []))
        med = _fin_median(pool) if len(pool) >= 3 else None
        p["peer"] = med
        p["vs_peer"] = (p["amount"] / med) if med else None
    wpa = _fin_wpa(sess, dyn, y)
    for p in out:
        v = wpa.get((p["team"], p["name"])) if wpa else None
        p["wpa"] = v
        p["per_wpa"] = (p["amount"] / v) if v and v > 0.05 else None
    out.sort(key=lambda p: (-p["total"], -p["amount"]))
    for key in ("total", "amount", "booster", "share", "ovr", "vs_peer", "wpa"):
        rk = _fin_rank(out, key)
        for i, p in enumerate(out):
            p.setdefault("rk", {})[key] = rk.get(i)
    return out


def _fin_wpa(sess, dyn, y):
    """Series plays by player for the season being played: conversions
    (touches that gained the 20 yards or scored) plus stops (plays that
    ended the other team's set and won the ball). Empty for earlier seasons,
    whose game logs are not kept. The name stays for the callers; it no
    longer reads WPA."""
    season = sess.get("season") if sess else None
    if season is None or y != getattr(dyn, "current_year", None):
        return {}
    cached = _cache_get(season, "fin-series")
    if cached is not None:
        return cached
    out = {}
    for g in _all_college_games(season):
        if not g.completed or not getattr(g, "full_result", None):
            continue
        for side, team in (("home", g.home_team), ("away", g.away_team)):
            for pg in (g.full_result.get("player_stats", {}) or {}).get(side, []) or []:
                k = (team, pg.get("name"))
                out[k] = out.get(k, 0.0) + float((pg.get("conversions", 0) or 0) + (pg.get("stops", 0) or 0))
    _cache_set(season, "fin-series", out)
    return out


FIN_PAGE = 50


def _fin_sort(items, key, direction, allowed, default):
    """Sort the full list on the server before it is cut into pages.
    Missing values go last either way. Returns (items, key, direction)."""
    key = key if key in allowed else default
    direction = "asc" if direction == "asc" else "desc"
    have = [i for i in items if i.get(key) is not None]
    none = [i for i in items if i.get(key) is None]
    have.sort(key=lambda i: i[key], reverse=(direction == "desc"))
    return have + none, key, direction


def _fin_paginate(items, page, per=FIN_PAGE):
    """One page of a list, and what the pager shows."""
    total = len(items)
    pages = max(1, -(-total // per))
    try:
        page = int(page or 1)
    except (TypeError, ValueError):
        page = 1
    page = max(1, min(pages, page))
    lo = (page - 1) * per
    chunk = items[lo:lo + per]
    return chunk, {"page": page, "pages": pages, "total": total,
                   "first": lo + 1 if chunk else 0, "last": lo + len(chunk)}


def _fin_query(**kw):
    """Query string of the values set, for pager and sort links."""
    from urllib.parse import urlencode
    return urlencode({k: v for k, v in kw.items() if v not in (None, "")})



def _fin_ctx(request, sess, dyn, session_id, y, ys, tab, rows=None, **kw):
    """What every Finances & NIL page shares: the dynasty, the season
    picker, the national strip and the tabs."""
    if rows is None:
        rows = _fin_rows(sess, dyn, y)
    return _ctx(request, section="nil", session_id=session_id, dynasty_name=dyn.dynasty_name,
                my_team=dyn.coach.team_name, year=y, years=ys, tab=tab, fin_tabs=FIN_TABS,
                rows=rows, nat=_fin_national(rows), has_season=sess.get("season") is not None,
                live_year=(y == dyn.current_year and sess.get("season") is not None), **kw)


def _fin_pct(v, digits=1):
    return "" if v is None else f"{100 * v:.{digits}f}%"


templates.env.filters["pct"] = _fin_pct


def _fin_pctchg(v, digits=1):
    """A change in percent with a plus or a minus sign: +4.2%, \u22121.1%."""
    if v is None:
        return ""
    x = 100 * v
    return ("+" if x >= 0 else "\u2212") + f"{abs(x):.{digits}f}%"


def _fin_signed(v):
    try:
        v = int(v)
    except (TypeError, ValueError):
        return ""
    return ("+" if v > 0 else "\u2212" if v < 0 else "") + str(abs(v))


templates.env.filters["pctchg"] = _fin_pctchg
templates.env.filters["signed"] = _fin_signed


def _fin_standings_anchor(season, conf):
    """The id of a conference's table on the standings page."""
    try:
        names = sorted((getattr(season, "conferences", {}) or {}).keys())
        return f"#st-{names.index(conf) + 1}"
    except (ValueError, AttributeError):
        return ""


# ── Charts (inline SVG, theme colors through CSS) ──────────────────────

def _svg_esc(s):
    from markupsafe import escape
    return str(escape(str(s)))


def _svg_hbars(items, label, fmt=lambda v: f"{v:.1f}%", width=520, row=18):
    """Horizontal bars: items are (name, value, title)."""
    from markupsafe import Markup
    if not items:
        return ""
    top = max(v for _, v, _ in items) or 1
    lw, vw = 170, 56
    pw = width - lw - vw
    h = row * len(items) + 4
    parts = [f'<svg class="fin-svg" viewBox="0 0 {width} {h}" width="100%" role="img" aria-label="{_svg_esc(label)}" preserveAspectRatio="xMinYMin meet">']
    for i, (name, v, title) in enumerate(items):
        y = 2 + i * row
        w = max(1.0, pw * v / top)
        parts.append(f'<g><title>{_svg_esc(title)}</title>'
                     f'<text x="{lw - 6}" y="{y + row * 0.68:.1f}" text-anchor="end" class="lbl">{_svg_esc(name)}</text>'
                     f'<rect x="{lw}" y="{y + 3}" width="{w:.1f}" height="{row - 7}" rx="2" class="bar"/>'
                     f'<text x="{lw + w + 4:.1f}" y="{y + row * 0.68:.1f}" class="val">{_svg_esc(fmt(v))}</text></g>')
    parts.append("</svg>")
    return Markup("".join(parts))


def _svg_boxes(items, label, width=520, row=20):
    """Horizontal box plots on a log scale: items are (name, quartiles, title)."""
    import math
    from markupsafe import Markup
    from engine.nil_economy import fmt
    items = [it for it in items if it[1]]
    if not items:
        return ""
    lo = min(it[1]["min"] for it in items)
    hi = max(it[1]["max"] for it in items)
    lo, hi = max(1.0, lo * 0.9), max(hi * 1.1, lo * 2)
    lw = 170
    pw = width - lw - 12
    def x(v):
        return lw + pw * (math.log10(max(v, 1.0)) - math.log10(lo)) / (math.log10(hi) - math.log10(lo))
    h = row * len(items) + 22
    parts = [f'<svg class="fin-svg" viewBox="0 0 {width} {h}" width="100%" role="img" aria-label="{_svg_esc(label)}" preserveAspectRatio="xMinYMin meet">']
    tick = 10 ** math.floor(math.log10(lo))
    while tick <= hi:
        for m in (1, 3):
            t = tick * m
            if lo <= t <= hi:
                parts.append(f'<line x1="{x(t):.1f}" x2="{x(t):.1f}" y1="0" y2="{h - 16}" class="grid"/>'
                             f'<text x="{x(t):.1f}" y="{h - 4}" text-anchor="middle" class="tick">{_svg_esc(fmt(t, short=True))}</text>')
        tick *= 10
    for i, (name, q, title) in enumerate(items):
        y = 2 + i * row
        mid = y + row / 2 - 1
        parts.append(f'<g><title>{_svg_esc(title)}</title>'
                     f'<text x="{lw - 6}" y="{y + row * 0.66:.1f}" text-anchor="end" class="lbl">{_svg_esc(name)}</text>'
                     f'<line x1="{x(q["min"]):.1f}" x2="{x(q["max"]):.1f}" y1="{mid:.1f}" y2="{mid:.1f}" class="whisk"/>'
                     f'<rect x="{x(q["q1"]):.1f}" y="{y + 4}" width="{max(1.5, x(q["q3"]) - x(q["q1"])):.1f}" height="{row - 9}" rx="2" class="box"/>'
                     f'<line x1="{x(q["med"]):.1f}" x2="{x(q["med"]):.1f}" y1="{y + 3}" y2="{y + row - 4}" class="med"/></g>')
    parts.append("</svg>")
    return Markup("".join(parts))


def _svg_lines(years, series, label, width=640, height=200, fmt=None):
    """A line chart over seasons. `series` is a list of (name, values, css
    class); values may hold None. Nothing is drawn for fewer than two seasons."""
    from markupsafe import Markup
    from engine.nil_economy import fmt as bfmt
    fmt = fmt or (lambda v: bfmt(v, short=True))
    if len(years) < 2:
        return ""
    vals = [v for _, vs, _ in series for v in vs if v is not None]
    if not vals:
        return ""
    lo = min(0.0, min(vals))
    hi = max(vals) * 1.08 or 1
    l, r, t, b = 62, 90, 8, 22
    pw, ph = width - l - r, height - t - b
    def X(i):
        return l + (pw * i / (len(years) - 1))
    def Y(v):
        return t + ph * (1 - (v - lo) / (hi - lo))
    parts = [f'<svg class="fin-svg" viewBox="0 0 {width} {height}" width="100%" role="img" aria-label="{_svg_esc(label)}" preserveAspectRatio="xMinYMin meet">']
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        parts.append(f'<line x1="{l}" x2="{l + pw}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="grid"/>'
                     f'<text x="{l - 6}" y="{Y(v) + 4:.1f}" text-anchor="end" class="tick">{_svg_esc(fmt(v))}</text>')
    step = max(1, len(years) // 8)
    for i, yv in enumerate(years):
        if i % step == 0 or i == len(years) - 1:
            parts.append(f'<text x="{X(i):.1f}" y="{height - 6}" text-anchor="middle" class="tick">{yv}</text>')
    for name, vs, cls in series:
        pts = [(X(i), Y(v), v, years[i]) for i, v in enumerate(vs) if v is not None]
        if not pts:
            continue
        d = " ".join(f"{'M' if j == 0 else 'L'}{px:.1f},{py:.1f}" for j, (px, py, _, _) in enumerate(pts))
        parts.append(f'<path d="{d}" class="ln {cls}"/>')
        for px, py, v, yr in pts:
            parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4" class="pt {cls}"><title>{_svg_esc(name)}, {yr}: {_svg_esc(fmt(v))}</title></circle>')
        px, py, v, _ = pts[-1]
        parts.append(f'<text x="{px + 8:.1f}" y="{py + 4:.1f}" class="lbl">{_svg_esc(name)}</text>')
    parts.append("</svg>")
    return Markup("".join(parts))


@router.get("/nil/", response_class=HTMLResponse)
def nil_index(request: Request):
    from starlette.responses import RedirectResponse
    api = _get_api()
    active = [{"session_id": sid, "name": s["dynasty"].dynasty_name,
               "team": s["dynasty"].coach.team_name, "year": s["dynasty"].current_year}
              for sid, s in api["sessions"].items() if s.get("dynasty") is not None]
    if len(active) == 1:
        return RedirectResponse(f"/stats/nil/{active[0]['session_id']}/", status_code=303)
    return templates.TemplateResponse("nil/index.html", _ctx(request, section="nil", active=active))


@router.get("/nil/{session_id}/", response_class=HTMLResponse)
def nil_league(request: Request, session_id: str, year: str = "", q: str = "", conf: str = "",
               market: str = "", status: str = "", sort: str = "", dir: str = "", page: int = 1):
    """Programs: the national table of program finances, the section's
    default view."""
    sess, dyn = _nil_dynasty(session_id)
    y, ys = _nil_year(dyn, year)
    rows = _fin_rows(sess, dyn, y)
    confs = sorted({r["conf"] for r in rows if r["conf"]})
    markets = [m for m in ("Major", "Large", "Medium", "Small") if any(r["market"] == m for r in rows)]
    shown = rows
    if q.strip():
        ql = q.strip().lower()
        shown = [r for r in shown if ql in r["team"].lower()]
    if conf:
        shown = [r for r in shown if (r["conf"] or FIN_INDEPENDENT) == conf]
    if market:
        shown = [r for r in shown if r["market"] == market]
    if status == "over":
        shown = [r for r in shown if r["over"]]
    elif status == "under":
        shown = [r for r in shown if not r["over"]]
    shown, sort, dir = _fin_sort(shown, sort, dir, ("budget", "spent", "balance", "used", "paid", "avg",
                                                    "top_amount", "gm_ovr", "team", "conf", "market", "gm_name"), "budget")
    total_shown = len(shown)
    shown, pg = _fin_paginate(shown, page)
    f = {"q": q, "conf": conf, "market": market, "status": status, "sort": sort, "dir": dir}
    return templates.TemplateResponse("nil/league.html", _fin_ctx(
        request, sess, dyn, session_id, y, ys, "programs", rows=rows,
        rows_shown=shown, total_shown=total_shown, confs=confs, markets=markets,
        has_indep=any(not r["conf"] for r in rows), f=f, pg=pg, sort_key=sort, sort_dir=dir,
        base_q=_fin_query(year=y, **f), sort_q=_fin_query(year=y, q=q, conf=conf, market=market, status=status),
        season=sess.get("season")))


@router.get("/nil/{session_id}/leaders", response_class=HTMLResponse)
def nil_leaders(request: Request, session_id: str, year: str = ""):
    """Programs that stand out: deficits, unspent money, concentrated
    payrolls, spending per win, budget against results, and the biggest
    changes from the season before."""
    from engine import nil_economy as ne
    sess, dyn = _nil_dynasty(session_id)
    y, ys = _nil_year(dyn, year)
    rows = _fin_rows(sess, dyn, y)
    prev = {r["team"]: r for r in _fin_rows(sess, dyn, y - 1)} if y and (y - 1) in ys else {}
    changes = []
    for r in rows:
        p = prev.get(r["team"])
        if p:
            d = r["budget"] - p["budget"]
            changes.append(dict(r, prev_budget=p["budget"], d=d,
                                dp=(d / p["budget"]) if p["budget"] > 0 else None))
    def top(key, rev=True, src=None, n=10, keep=None):
        src = rows if src is None else src
        vals = [r for r in src if r.get(key) is not None and (keep is None or keep(r))]
        return sorted(vals, key=lambda r: r[key], reverse=rev)[:n]
    boards = {
        "deficit": top("balance", rev=False, keep=lambda r: r["balance"] < 0),
        "left": top("balance", keep=lambda r: r["balance"] > 0),
        "top5": top("top5"),
        "top_share": top("top_share"),
        "per_win_hi": top("per_win"),
        "per_win_lo": top("per_win", rev=False),
        "over_perf": top("rk_gap", rev=False, keep=lambda r: r["rk_gap"] is not None and r["rk_gap"] < 0),
        "under_perf": top("rk_gap", keep=lambda r: r["rk_gap"] is not None and r["rk_gap"] > 0),
        "gain": top("d", src=changes, keep=lambda r: r["d"] > 0),
        "loss": top("d", rev=False, src=changes, keep=lambda r: r["d"] < 0),
    }
    return templates.TemplateResponse("nil/leaders.html", _fin_ctx(
        request, sess, dyn, session_id, y, ys, "programs", rows=rows, boards=boards,
        has_results=any(r["pct"] is not None for r in rows), has_prev=bool(prev)))


@router.get("/nil/{session_id}/conferences", response_class=HTMLResponse)
def nil_conferences(request: Request, session_id: str, year: str = ""):
    """Conference financial rankings with the share and spread charts."""
    sess, dyn = _nil_dynasty(session_id)
    y, ys = _nil_year(dyn, year)
    rows = _fin_rows(sess, dyn, y)
    crows = _fin_conf_rows(rows)
    ranked = [c for c in crows if not c["independent"]]
    share_svg = _svg_hbars([(c["conf"], 100 * (c["share"] or 0),
                             f'{c["conf"]}: {100 * (c["share"] or 0):.1f}% of the national NIL budget')
                            for c in crows],
                           f"Share of the national NIL budget by conference, {y}")
    box_svg = _svg_boxes(sorted([(c["conf"], c["box"],
                                  f'{c["conf"]}: smallest {_bucks(c["box"]["min"], True)}, middle {_bucks(c["box"]["med"], True)}, largest {_bucks(c["box"]["max"], True)}')
                                 for c in crows], key=lambda t: -t[1]["med"]),
                         f"Program budgets within each conference, {y}, log scale")
    return templates.TemplateResponse("nil/conferences.html", _fin_ctx(
        request, sess, dyn, session_id, y, ys, "conferences", rows=rows, crows=crows,
        share_svg=share_svg, box_svg=box_svg, n_ranked=len(ranked)))


@router.get("/nil/{session_id}/players", response_class=HTMLResponse)
def nil_players(request: Request, session_id: str, year: str = "", conf: str = "", team: str = "",
                pos: str = "", cls: str = "", n: int = 100, view: str = "list",
                sort: str = "", dir: str = "", page: int = 1):
    """Player earnings: the national pay leaderboard, the breakdowns by
    position and class, and pay against ability and production."""
    sess, dyn = _nil_dynasty(session_id)
    y, ys = _nil_year(dyn, year)
    rows = _fin_rows(sess, dyn, y)
    allp = _fin_players(sess, dyn, y)
    teams = sorted({p["team"] for p in allp})
    confs = sorted({p["conf"] for p in allp if p["conf"]})
    poss = sorted({p["pos"] for p in allp if p["pos"]})
    clss = [c for c in ("Fr.", "So.", "Jr.", "Sr.", "Gr.") if any(p["cls"] == c for p in allp)]
    ps = allp
    if conf:
        ps = [p for p in ps if (p["conf"] or FIN_INDEPENDENT) == conf]
    if team:
        ps = [p for p in ps if p["team"] == team]
    if pos:
        ps = [p for p in ps if p["pos"] == pos]
    if cls:
        ps = [p for p in ps if p["cls"] == cls]
    view = view if view in ("list", "breakdown", "value") else "list"
    def group(key, order=None):
        g = {}
        for p in ps:
            if p["amount"] > 0:
                g.setdefault(p[key] or "Unknown", []).append(p["amount"])
        total = sum(sum(v) for v in g.values()) or 0
        out = [{"name": k, "n": len(v), "total": sum(v), "avg": sum(v) / len(v),
                "med": _fin_median(v), "max": max(v), "share": (sum(v) / total) if total else None}
               for k, v in g.items()]
        if order:
            out.sort(key=lambda r: order.index(r["name"]) if r["name"] in order else 99)
        else:
            out.sort(key=lambda r: -r["total"])
        return out
    by_pos = group("pos") if view == "breakdown" else []
    by_cls = group("cls", ["Fr.", "So.", "Jr.", "Sr.", "Gr."]) if view == "breakdown" else []
    value = {}
    if view == "value":
        rated = [p for p in ps if p["vs_peer"] is not None and p["amount"] >= 1000]
        value["over"] = sorted(rated, key=lambda p: -p["vs_peer"])[:25]
        value["under"] = sorted((p for p in rated if p["ovr"] >= 70), key=lambda p: p["vs_peer"])[:25]
        prod = [p for p in ps if p["per_wpa"] is not None]
        value["per_wpa_hi"] = sorted(prod, key=lambda p: -p["per_wpa"])[:25]
        value["per_wpa_lo"] = sorted(prod, key=lambda p: p["per_wpa"])[:25]
    ps_sorted, sort, dir = _fin_sort(ps, sort, dir, ("total", "amount", "booster", "share", "ovr",
                                                     "vs_peer", "wpa", "name", "team", "conf", "pos", "cls"), "total")
    chunk, pg = _fin_paginate(ps_sorted, page)
    f = {"conf": conf, "team": team, "pos": pos, "cls": cls, "view": view if view != "list" else "",
         "sort": sort if view == "list" else "", "dir": dir if view == "list" else ""}
    return templates.TemplateResponse("nil/players.html", _fin_ctx(
        request, sess, dyn, session_id, y, ys, "players", rows=rows,
        players=chunk, total_players=len(ps), view=view, by_pos=by_pos, by_cls=by_cls,
        value=value, has_wpa=any(p["wpa"] is not None for p in allp),
        teams=teams, confs=confs, poss=poss, clss=clss, pg=pg, sort_key=sort, sort_dir=dir,
        base_q=_fin_query(year=y, **f), sort_q=_fin_query(year=y, conf=conf, team=team, pos=pos, cls=cls),
        f=f,
        can_link=(y == dyn.current_year and sess.get("season") is not None)))


@router.get("/nil/{session_id}/top-paid")
def nil_top_paid(request: Request, session_id: str, year: str = "", n: int = 25):
    """The old highest paid page lives on as the player earnings board."""
    return RedirectResponse(f"/stats/nil/{session_id}/players" + (f"?year={year}" if year else ""),
                            status_code=301)


@router.get("/nil/{session_id}/help", response_class=HTMLResponse)
def nil_help(request: Request, session_id: str, year: str = ""):
    """How NIL works: the mechanics, kept off the main pages."""
    from engine import nil_economy as ne
    sess, dyn = _nil_dynasty(session_id)
    y, ys = _nil_year(dyn, year)
    return templates.TemplateResponse("nil/help.html", _fin_ctx(
        request, sess, dyn, session_id, y, ys, "", franchise_cut=round(100 * ne.FRANCHISE_CUTOFF),
        budget_min=ne.BUDGET_MIN, budget_max=ne.BUDGET_MAX, player_cap=round(100 * ne.PLAYER_CAP)))


@router.get("/nil/{session_id}/moves", response_class=HTMLResponse)
def nil_moves(request: Request, session_id: str, year: str = ""):
    """The offseason: franchise players, why players left, who left for
    money, who was kept with a raise, the coaching carousel and front
    office moves. This was the bottom half of the old NIL page."""
    from engine import nil_economy as ne
    sess, dyn = _nil_dynasty(session_id)
    y, ys = _nil_year(dyn, year)
    st = ne.state(dyn)
    move_year = max((int(k) for k in st["money_moves"]), default=None)
    off_year = max((int(k) for k in st["open"] if st["open"][k].get("plans")), default=None)
    live_moves = _live_money_moves(sess)
    why_year, why_counts, why_rows = _portal_why(sess, st)
    from engine import coach_money as _cmy
    _coach_news = _cmy.news(dyn)
    if live_moves is not None and off_year and (move_year is None or move_year < off_year):
        st_moves, move_year = live_moves, off_year
    else:
        st_moves = st["money_moves"].get(str(move_year), []) if move_year else []
    return templates.TemplateResponse("nil/moves.html", _fin_ctx(
        request, sess, dyn, session_id, y, ys, "",
        moves=st_moves, move_year=move_year, portal_open=live_moves is not None,
        kept=st["kept"].get(str(off_year), []) if off_year else [], off_year=off_year,
        off=st["open"].get(str(off_year), {}) if off_year else {},
        events=sorted(((int(k), e) for k, evs in st["events"].items() for e in evs
                       if e.get("kind") != "sc_renewed"),
                      key=lambda t: -t[0])[:40],
        why_year=why_year, why_counts=why_counts, why_rows=why_rows[:120], why_total=len(why_rows),
        franchise_new=ne.franchise_rows(dyn, off_year) if off_year else [],
        franchise_all=ne.franchise_rows(dyn), franchise_cut=round(100 * ne.FRANCHISE_CUTOFF),
        franchise_ok=len((st["open"].get(str(off_year), {}) if off_year else {}).get("franchise_ok") or []),
        coach_news_year=_coach_news[0], coach_news=_coach_news[1][:80],
        coach_news_counts=_news_counts(_coach_news[1]),
        gm_ids=_fin_gm_names(st),
    ))


def _fin_gm_names(st):
    """GM name to id, for linking names in the event log."""
    from engine import front_office as fo
    return {fo.gm_name(g): gid for gid, g in _fin_gm_index(st).items()}


def _news_counts(rows):
    out = {}
    for r in rows:
        out[r["kind"]] = out.get(r["kind"], 0) + 1
    return out


def _fin_team_or_404(dyn, team_name):
    from engine import nil_economy as ne
    if ne.gm_for(dyn, team_name) is None and not any(team_name in b for b in ne.state(dyn)["books"].values()):
        raise HTTPException(404, f"No front office for '{team_name}'")


def _fin_team_history(sess, dyn, team, ys):
    """A program's season by season money, with national ranks and the
    change from the season before. Oldest first."""
    out = []
    for y in sorted(ys):
        rows = _fin_rows(sess, dyn, y)
        r = next((x for x in rows if x["team"] == team), None)
        if r:
            out.append(dict(r, year=y, n=len(rows)))
    for i, r in enumerate(out):
        p = out[i - 1] if i and out[i - 1]["year"] == r["year"] - 1 else None
        r["d_budget"] = (r["budget"] - p["budget"]) if p else None
        r["dp_budget"] = ((r["budget"] - p["budget"]) / p["budget"]) if p and p["budget"] > 0 else None
        r["d_spent"] = (r["spent"] - p["spent"]) if p else None
        r["dp_spent"] = ((r["spent"] - p["spent"]) / p["spent"]) if p and p["spent"] > 0 else None
    return out


@router.get("/nil/{session_id}/team/{team_name}", response_class=HTMLResponse)
def nil_team(request: Request, session_id: str, team_name: str, year: str = ""):
    """A program's finances: budget and spending with national and
    conference ranks, payroll spread, and money against results."""
    from engine import nil_economy as ne, coach_money as cmy
    sess, dyn = _nil_dynasty(session_id)
    _fin_team_or_404(dyn, team_name)
    y, ys = _nil_year(dyn, year)
    rows = _fin_rows(sess, dyn, y)
    me = next((r for r in rows if r["team"] == team_name), None)
    pay = ne.team_pay_rows(dyn, team_name, y) if y else []
    groups = {}
    for p in pay:
        g = groups.setdefault(p.get("pos", ""), {"pos": p.get("pos", ""), "n": 0, "pay": 0.0})
        g["n"] += 1
        g["pay"] += float(p.get("amount", 0) or 0)
    spent = me["spent"] if me else 0
    groups = sorted(groups.values(), key=lambda g: -g["pay"])
    for g in groups:
        g["share"] = (g["pay"] / spent) if spent > 0 else None
        g["avg"] = g["pay"] / g["n"] if g["n"] else 0
    wpa = _fin_wpa(sess, dyn, y)
    prod = []
    for p in pay[:15]:
        v = wpa.get((team_name, p.get("name"))) if wpa else None
        prod.append(dict(p, cls=_YR.get(p.get("year"), p.get("year", "")), wpa=v,
                         per_wpa=(p["amount"] / v) if v and v > 0.05 else None))
    staff = ne.staff_payroll(dyn, team_name)
    plan = None
    st = ne.state(dyn)
    for k in sorted(st["open"], key=int, reverse=True):
        if team_name in (st["open"][k].get("plans") or {}):
            plan = dict(st["open"][k]["plans"][team_name], year=int(k))
            break
    hist = _fin_team_history(sess, dyn, team_name, ys)
    return templates.TemplateResponse("nil/team.html", _fin_ctx(
        request, sess, dyn, session_id, y, ys, "programs", rows=rows,
        team_name=team_name, is_mine=(team_name == dyn.coach.team_name), sub="finances",
        me=me, groups=groups, prod=prod if wpa else [], staff=staff, plan=plan,
        hist=hist[-6:], season=sess.get("season"),
        standings_anchor=_fin_standings_anchor(sess.get("season"), me["conf"]) if me and me["conf"] else ""))


@router.get("/nil/{session_id}/team/{team_name}/front-office", response_class=HTMLResponse)
def nil_team_office(request: Request, session_id: str, team_name: str, year: str = ""):
    """A program's front office: the GM and S&C coach, and the player
    moves the money touched."""
    from engine import nil_economy as ne
    sess, dyn = _nil_dynasty(session_id)
    if ne.gm_for(dyn, team_name) is None:
        raise HTTPException(404, f"No front office for '{team_name}'")
    y, ys = _nil_year(dyn, year)
    gm, sc = _front_office_ctx(dyn, team_name, dyn.current_year)
    st = ne.state(dyn)
    moves = [dict(m, year=int(k)) for k, ms in st["money_moves"].items() for m in ms
             if m["from"] == team_name or m.get("to") == team_name]
    moves.sort(key=lambda m: (-m["year"], -m["asking"]))
    kept = [dict(m, year=int(k)) for k, ms in st["kept"].items() for m in ms if m["team"] == team_name]
    rows = _fin_rows(sess, dyn, y)
    return templates.TemplateResponse("nil/front_office.html", _fin_ctx(
        request, sess, dyn, session_id, y, ys, "programs", rows=rows,
        me=next((r for r in rows if r["team"] == team_name), None),
        team_name=team_name, is_mine=(team_name == dyn.coach.team_name), sub="office",
        gm=gm, sc=sc, moves=moves, kept=kept,
        fired_this_year=st["user_fired"].get(str(dyn.current_year)) == team_name,
        at_risk=_at_risk(sess, dyn, team_name),
        portal_rows=sorted((dict(r, year=int(k)) for k, rs in (st.get("portal_log") or {}).items()
                            for r in rs if r["from"] == team_name or r.get("to") == team_name),
                           key=lambda r: (-r["year"], -r["ovr"]))[:60],
        franchise=[r for r in ne.franchise_rows(dyn) if r["team"] == team_name],
        seat=_sc_seat_ctx(sess, dyn, team_name),
    ))


@router.get("/nil/{session_id}/team/{team_name}/history", response_class=HTMLResponse)
def nil_team_history(request: Request, session_id: str, team_name: str, year: str = "", page: int = 1):
    """A program's money across the dynasty."""
    sess, dyn = _nil_dynasty(session_id)
    _fin_team_or_404(dyn, team_name)
    y, ys = _nil_year(dyn, year)
    hist = _fin_team_history(sess, dyn, team_name, ys)
    me = next((h for h in hist if h["year"] == y), None)
    yrs = [h["year"] for h in hist]
    chart = _svg_lines(yrs, [("Budget", [h["budget"] for h in hist], "s1"),
                             ("Spending", [h["spent"] for h in hist], "s2")],
                       f"{team_name} NIL budget and spending by season")
    rank_chart = _svg_lines(yrs, [("Budget rank", [h["rk"]["budget"] for h in hist], "s1")],
                            f"{team_name} national budget rank by season", height=150,
                            fmt=lambda v: f"{v:.0f}")
    return templates.TemplateResponse("nil/team_history.html", _fin_ctx(
        request, sess, dyn, session_id, y, ys, "programs",
        team_name=team_name, is_mine=(team_name == dyn.coach.team_name), sub="history", me=me,
        hist=_fin_paginate(list(reversed(hist)), page)[0], pg=_fin_paginate(list(reversed(hist)), page)[1],
        base_q=_fin_query(year=y), chart=chart, rank_chart=rank_chart))


def _fin_gm_row(gm, year, books_year, confs):
    from engine import front_office as fo
    team = gm.get("team")
    b = books_year.get(team) if team else None
    budget = float(b.get("budget", 0) or 0) if b else None
    spent = float(b.get("spent", 0) or 0) if b else None
    ja, jp = gm.get("judging_ability", 50), gm.get("judging_potential", 50)
    return {"id": gm["id"], "name": fo.gm_name(gm), "team": team, "conf": confs.get(team, "") if team else "",
            "ovr": fo.gm_overall(gm), "negotiation": gm.get("negotiation", 50),
            "talent": (ja + jp) / 2, "ja": ja, "jp": jp, "youngsters": gm.get("youngsters", 50),
            "budgeting": gm.get("budgeting", 50), "boosters": gm.get("boosters", 50),
            "reputation": float(gm.get("reputation", 50) or 0), "budget": budget, "spent": spent,
            "used": (spent / budget) if budget else None,
            "tenure": (max(0, year - int(gm.get("since", year))) + 1) if team else None,
            "seasons": int(gm.get("seasons", 0) or 0), "wins": int(gm.get("wins", 0) or 0),
            "losses": int(gm.get("losses", 0) or 0), "fired": int(gm.get("fired", 0) or 0),
            "age": gm.get("age"), "persona": fo.gm_persona(gm)["label"],
            "stints": len(gm.get("history") or [])}


@router.get("/nil/{session_id}/gms", response_class=HTMLResponse)
def nil_gms(request: Request, session_id: str, year: str = "", who: str = "working", conf: str = "",
            sort: str = "", dir: str = "", page: int = 1):
    """The national directory of general managers."""
    from engine import nil_economy as ne
    sess, dyn = _nil_dynasty(session_id)
    y, ys = _nil_year(dyn, year)
    st = ne.state(dyn)
    confs = _fin_confs(dyn, sess.get("season"))
    cur = ne.book(dyn, dyn.current_year) or ne.book(dyn, y)
    allg = [_fin_gm_row(g, dyn.current_year, cur, confs) for g in _fin_gm_index(st).values()]
    who = who if who in ("working", "free", "all") else "working"
    gl = [g for g in allg if (who == "all") or (who == "working" and g["team"]) or (who == "free" and not g["team"])]
    if conf:
        gl = [g for g in gl if (g["conf"] or FIN_INDEPENDENT) == conf]
    gl.sort(key=lambda g: (-g["ovr"], g["name"]))
    for key in ("ovr", "negotiation", "talent", "budgeting", "boosters", "reputation", "budget", "spent", "used", "tenure"):
        rk = _fin_rank(gl, key)
        for i, g in enumerate(gl):
            g.setdefault("rk", {})[key] = rk.get(i)
    gl, sort, dir = _fin_sort(gl, sort, dir, ("ovr", "negotiation", "talent", "budgeting", "boosters",
                                              "reputation", "budget", "spent", "used", "tenure", "wins",
                                              "name", "team", "conf"), "ovr")
    total_gms = len(gl)
    gl, pg = _fin_paginate(gl, page)
    return templates.TemplateResponse("nil/gms.html", _fin_ctx(
        request, sess, dyn, session_id, y, ys, "gms", gms=gl, who=who, conf=conf, pg=pg,
        sort_key=sort, sort_dir=dir, total_gms=total_gms,
        base_q=_fin_query(year=y, who=who if who != "working" else "", conf=conf, sort=sort, dir=dir),
        sort_q=_fin_query(year=y, who=who if who != "working" else "", conf=conf),
        confs=sorted({c for c in confs.values() if c}),
        counts={"working": sum(1 for g in allg if g["team"]), "free": sum(1 for g in allg if not g["team"])},
        cur_year=dyn.current_year))


@router.get("/nil/{session_id}/gm/{gm_id}", response_class=HTMLResponse)
def nil_gm(request: Request, session_id: str, gm_id: str, year: str = ""):
    """A general manager's career: her appointments, and the money and
    results of every program season she ran."""
    from engine import nil_economy as ne, front_office as fo
    sess, dyn = _nil_dynasty(session_id)
    y, ys = _nil_year(dyn, year)
    st = ne.state(dyn)
    gm = _fin_gm_index(st).get(gm_id)
    if gm is None:
        raise HTTPException(404, "That general manager is no longer in the game.")
    view = fo.gm_view(gm, dyn.current_year)
    try:
        view["face_src"] = _coach_face_url_for(gm["id"], gm.get("gender") or "neutral",
                                               gm.get("team") or "", gm.get("age") or 45)
    except Exception:
        view["face_src"] = None
    seasons = []
    by_year = {yy: _fin_rows(sess, dyn, yy) for yy in ys}
    for yy in sorted(ys):
        rows = by_year[yy]
        for r in rows:
            if r["gm_id"] == gm_id:
                seasons.append(dict(r, year=yy, n=len(rows)))
    for i, s in enumerate(seasons):
        prev = next((p for p in by_year.get(s["year"] - 1, []) if p["team"] == s["team"]), None)
        s["prev_budget"] = prev["budget"] if prev else None
        s["d_budget"] = (s["budget"] - prev["budget"]) if prev else None
        s["dp_budget"] = ((s["budget"] - prev["budget"]) / prev["budget"]) if prev and prev["budget"] > 0 else None
    # Change over each stint with books: first season to last season.
    stints = []
    for h in reversed(gm.get("history") or []):
        ss = [s for s in seasons if s["team"] == h.get("team") and s["year"] >= int(h.get("from", 0))
              and (h.get("to") is None or s["year"] <= int(h["to"]))]
        first, last = (ss[0], ss[-1]) if ss else (None, None)
        stints.append(dict(h, books=len(ss), first=first, last=last,
                           d_budget=(last["budget"] - (first["prev_budget"] if first["prev_budget"] is not None else first["budget"])) if ss else None,
                           base=(first["prev_budget"] if ss and first["prev_budget"] is not None else (first["budget"] if ss else None)),
                           conf=_fin_confs(dyn).get(h.get("team"), "")))
    return templates.TemplateResponse("nil/gm.html", _fin_ctx(
        request, sess, dyn, session_id, y, ys, "gms", gm=view, gm_id=gm_id, seasons=list(reversed(seasons)),
        stints=stints, row=_fin_gm_row(gm, dyn.current_year, ne.book(dyn, dyn.current_year), _fin_confs(dyn)),
        events=[(int(k), e) for k, evs in sorted(st["events"].items(), key=lambda kv: -int(kv[0])) for e in evs
                if e.get("gm") == view["name"]]))


@router.get("/nil/{session_id}/history", response_class=HTMLResponse)
def nil_history(request: Request, session_id: str, year: str = "", team: str = "", conf: str = "",
                page: int = 1):
    """Money across the dynasty: national totals by season with the change
    from the season before, conference and program rankings by season,
    all time records and each program's or conference's path."""
    from engine import nil_economy as ne
    sess, dyn = _nil_dynasty(session_id)
    y, ys = _nil_year(dyn, year)
    seasons = sorted(ys)
    by_year = {yy: _fin_rows(sess, dyn, yy) for yy in seasons}
    nat = []
    for yy in seasons:
        n = _fin_national(by_year[yy])
        if n:
            nat.append(dict(n, year=yy))
    for i, n in enumerate(nat):
        p = nat[i - 1] if i and nat[i - 1]["year"] == n["year"] - 1 else None
        for k in ("budget", "spent", "median"):
            n["d_" + k] = (n[k] - p[k]) if p else None
            n["dp_" + k] = ((n[k] - p[k]) / p[k]) if p and p[k] else None
    nat_chart = _svg_lines([n["year"] for n in nat], [("Budget", [n["budget"] for n in nat], "s1"),
                                                      ("Spending", [n["spent"] for n in nat], "s2")],
                           "National NIL budget and spending by season")
    conf_by_year = {yy: [c for c in _fin_conf_rows(by_year[yy]) if not c["independent"]] for yy in seasons}
    conf_names = sorted({c["conf"] for cs in conf_by_year.values() for c in cs},
                        key=lambda c: -next((x["budget"] for x in conf_by_year[seasons[-1]] if x["conf"] == c), 0)) if seasons else []
    conf_matrix = [{"conf": c, "cells": [next((x for x in conf_by_year[yy] if x["conf"] == c), None) for yy in reversed(seasons)]}
                   for c in conf_names]
    leaders = [{"year": yy, "top": by_year[yy][:3]} for yy in reversed(seasons) if by_year[yy]]
    # All time records. Older seasons keep only their three biggest deals,
    # which is enough for the top of every deal board.
    deals = []
    for yy in seasons:
        for t, b in ne.book(dyn, yy).items():
            src = list((b.get("pay") or {}).values()) if b.get("pay") is not None else list(b.get("top") or [])
            for r in src:
                deals.append({"year": yy, "team": t, "name": r.get("name", ""), "pos": r.get("pos", ""),
                              "ovr": r.get("ovr", 0), "amount": float(r.get("amount", 0) or 0),
                              "share": (float(r.get("amount", 0) or 0) / b["spent"]) if b.get("spent") else None})
    deals.sort(key=lambda d: -d["amount"])
    top_by_season = []
    for yy in reversed(seasons):
        ds = [d for d in deals if d["year"] == yy][:3]
        if ds:
            top_by_season.append({"year": yy, "deals": ds})
    budgets = sorted((dict(r, year=yy) for yy in seasons for r in by_year[yy]), key=lambda r: -r["budget"])
    changes = []
    for yy in seasons:
        prev = {r["team"]: r for r in by_year.get(yy - 1, [])}
        for r in by_year[yy]:
            p = prev.get(r["team"])
            if p:
                d = r["budget"] - p["budget"]
                changes.append({"year": yy, "team": r["team"], "prev": p["budget"], "budget": r["budget"], "d": d,
                                "dp": (d / p["budget"]) if p["budget"] > 0 else None, "gm_id": r["gm_id"],
                                "gm_name": r["gm_name"]})
    unequal = sorted((dict(c, year=yy) for yy in seasons for c in conf_by_year[yy] if c["disparity"]),
                     key=lambda c: -c["disparity"])[:15]
    st = ne.state(dyn)
    gms = []
    for g in _fin_gm_index(st).values():
        row = _fin_gm_row(g, dyn.current_year, ne.book(dyn, dyn.current_year), _fin_confs(dyn))
        ran = [r for yy in seasons for r in by_year[yy] if r["gm_id"] == g["id"]]
        row["book_seasons"] = len(ran)
        row["overs"] = sum(1 for r in ran if r["over"])
        row["avg_used"] = (sum(r["spent"] for r in ran) / sum(r["budget"] for r in ran)) if ran and sum(r["budget"] for r in ran) else None
        row["pct"] = (row["wins"] / (row["wins"] + row["losses"])) if (row["wins"] + row["losses"]) else None
        gms.append(row)
    gms.sort(key=lambda g: (-g["seasons"], -(g["pct"] or 0), -g["reputation"]))
    # A chosen program or conference: its path across the dynasty.
    path, path_chart, path_name = [], "", ""
    if team:
        path_name = team
        path = [dict(r, year=yy) for yy in seasons for r in by_year[yy] if r["team"] == team]
    elif conf:
        path_name = conf
        path = [dict(c, year=yy) for yy in seasons for c in conf_by_year[yy] if c["conf"] == conf]
    for i, r in enumerate(path):
        p = path[i - 1] if i and path[i - 1]["year"] == r["year"] - 1 else None
        r["d_budget"] = (r["budget"] - p["budget"]) if p else None
        r["dp_budget"] = ((r["budget"] - p["budget"]) / p["budget"]) if p and p["budget"] > 0 else None
    if path:
        path_chart = _svg_lines([r["year"] for r in path], [("Budget", [r["budget"] for r in path], "s1"),
                                                            ("Spending", [r["spent"] for r in path], "s2")],
                                f"{path_name} NIL budget and spending by season")
    top_bars = _svg_hbars([(f'{r["team"]} {r["year"]}', r["budget"], f'{r["team"]}, {r["year"]}: {_bucks(r["budget"])}')
                           for r in budgets[:10]], "Largest program budgets in dynasty history",
                          fmt=lambda v: _bucks(v, True))
    return templates.TemplateResponse("nil/history.html", _fin_ctx(
        request, sess, dyn, session_id, y, ys, "history", rows=by_year.get(y, []),
        seasons=list(reversed(seasons)), nat_hist=_fin_paginate(list(reversed(nat)), page)[0],
        pg=_fin_paginate(list(reversed(nat)), page)[1], base_q=_fin_query(year=y, team=team, conf=conf),
        nat_chart=nat_chart,
        conf_matrix=conf_matrix, leaders=leaders, deals=deals[:25], top_by_season=top_by_season,
        budgets=budgets[:25], top_bars=top_bars,
        gains=sorted((c for c in changes if c["d"] > 0), key=lambda c: -c["d"])[:15],
        losses=sorted((c for c in changes if c["d"] < 0), key=lambda c: c["d"])[:15],
        gains_pct=sorted((c for c in changes if c["dp"] is not None and c["dp"] > 0), key=lambda c: -c["dp"])[:15],
        losses_pct=sorted((c for c in changes if c["dp"] is not None and c["dp"] < 0), key=lambda c: c["dp"])[:15],
        unequal=unequal, gms=gms[:30], path=list(reversed(path)), path_chart=path_chart, path_name=path_name,
        team=team, conf=conf, teams=sorted({r["team"] for yy in seasons for r in by_year[yy]}),
        confs=[c for c in conf_names]))


@router.get("/nil/{session_id}/conference/{conf}", response_class=HTMLResponse)
def nil_conference(request: Request, session_id: str, conf: str, year: str = ""):
    """A conference's money: its members by budget and by spending, its
    best paid players, pay by position, its GMs, the gap between its
    richest and poorest, its history, and money against results."""
    from engine import nil_economy as ne
    sess, dyn = _nil_dynasty(session_id)
    y, ys = _nil_year(dyn, year)
    rows = _fin_rows(sess, dyn, y)
    members = [r for r in rows if (r["conf"] or FIN_INDEPENDENT) == conf]
    if not members and conf not in _fin_confs(dyn).values():
        raise HTTPException(404, f"No conference named '{conf}'")
    crows = _fin_conf_rows(rows)
    crow = next((c for c in crows if c["conf"] == conf), None)
    by_spent = sorted(members, key=lambda r: -r["spent"])
    players = [p for p in _fin_players(sess, dyn, y) if (p["conf"] or FIN_INDEPENDENT) == conf]
    pos = {}
    for p in players:
        if p["amount"] > 0:
            pos.setdefault(p["pos"], []).append(p["amount"])
    ptotal = sum(sum(v) for v in pos.values())
    by_pos = sorted(({"name": k, "n": len(v), "total": sum(v), "avg": sum(v) / len(v), "med": _fin_median(v),
                      "max": max(v), "share": sum(v) / ptotal if ptotal else None} for k, v in pos.items()),
                    key=lambda g: -g["total"])
    gms = sorted((r for r in members if r["gm_id"]), key=lambda r: -(r["gm_ovr"] or 0))
    st = ne.state(dyn)
    gidx = _fin_gm_index(st)
    gm_rows = []
    for r in gms:
        g = gidx.get(r["gm_id"])
        if g:
            gm_rows.append(dict(_fin_gm_row(g, dyn.current_year, ne.book(dyn, y), _fin_confs(dyn)), team=r["team"],
                                budget=r["budget"], spent=r["spent"], used=r["used"]))
    hist = []
    for yy in sorted(ys):
        c = next((c for c in _fin_conf_rows(_fin_rows(sess, dyn, yy)) if c["conf"] == conf), None)
        if c:
            hist.append(dict(c, year=yy))
    for i, h in enumerate(hist):
        p = hist[i - 1] if i and hist[i - 1]["year"] == h["year"] - 1 else None
        h["d_budget"] = (h["budget"] - p["budget"]) if p else None
        h["dp_budget"] = ((h["budget"] - p["budget"]) / p["budget"]) if p and p["budget"] > 0 else None
    chart = _svg_lines([h["year"] for h in hist], [("Budget", [h["budget"] for h in hist], "s1"),
                                                     ("Spending", [h["spent"] for h in hist], "s2")],
                       f"{conf} total NIL budget and spending by season")
    budget_bars = _svg_hbars([(r["team"], r["budget"], f'{r["team"]}: {_bucks(r["budget"])}') for r in members],
                             f"{conf} program budgets, {y}", fmt=lambda v: _bucks(v, True))
    perf = sorted((r for r in members if r["pct"] is not None), key=lambda r: (-r["pct"], -(r["w"] or 0)))
    for i, r in enumerate(perf):
        r["crk_perf"] = i + 1
    return templates.TemplateResponse("nil/conference.html", _fin_ctx(
        request, sess, dyn, session_id, y, ys, "conferences", rows=rows, conf=conf, crow=crow,
        n_ranked=sum(1 for c in crows if not c["independent"]),
        members=members, by_spent=by_spent, players=players[:25], by_pos=by_pos, gm_rows=gm_rows,
        hist=list(reversed(hist)), chart=chart, budget_bars=budget_bars, perf=perf,
        standings_anchor=_fin_standings_anchor(sess.get("season"), conf),
        can_link=(y == dyn.current_year and sess.get("season") is not None)))


_KIND = {"base": "Set by the GM", "kept": "Raise to stay", "transfer": "Transfer deal",
         "draft": "Portal draft slot", "recruit": "Recruit deal"}
_YR = {"Freshman": "Fr.", "Sophomore": "So.", "Junior": "Jr.", "Senior": "Sr.", "Graduate": "Gr."}


def _staff_pay(dyn, team, year):
    """Coach salaries for a program: head coach, coordinators, position coaches
    and the S&C coach, with booster money on a head coach's deal and the
    extension her last season earned. The general manager has no salary in
    the game."""
    from engine import nil_economy as ne, front_office as fo, coach_money as cmy
    rows = []
    staff = (getattr(dyn, "_coaching_staffs", {}) or {}).get(team) or {}
    names = {"head_coach": "Head coach", "oc": "Offensive coordinator",
             "dc": "Defensive coordinator", "stc": "Special teams coordinator"}
    try:
        from engine.coach_roles import POSITION_LABELS as _PL
    except Exception:
        _PL = {}
    for role, card in staff.items():
        money = cmy.coach_row(card, year)
        salary = int(getattr(card, "contract_salary", 0) or 0)
        rows.append({"name": card.full_name, "role": names.get(role, _PL.get(role, role.replace("_", " ").capitalize())),
                     "role_key": role, "salary": salary, "total": salary + money["booster"],
                     "years": int(getattr(card, "contract_years_remaining", 0) or 0), **money})
    sc = ne.sc_for(dyn, team)
    if sc:
        fo.ensure_sc_pay(sc, team, (dyn.team_prestige or {}).get(team, 50), year)
        sal = int(sc.get("salary", 0) or 0)
        rows.append({"name": fo.sc_view(sc, year).get("name", ""), "role": "Strength and conditioning",
                     "role_key": None, "salary": sal, "total": sal, "booster": 0, "ext_years": 0,
                     "ext_why": "", "years": int(sc.get("contract", 0) or 0)})
    rows.sort(key=lambda r: -r["total"])
    return rows


@router.get("/nil/{session_id}/payroll/{team_name}", response_class=HTMLResponse)
def nil_payroll(request: Request, session_id: str, team_name: str, year: str = "", staff: str = ""):
    """A program's full payroll. Coach salaries show only on request and
    are totalled apart from NIL."""
    from engine import nil_economy as ne
    sess, dyn = _nil_dynasty(session_id)
    _fin_team_or_404(dyn, team_name)
    y, ys = _nil_year(dyn, year)
    b = ne.book(dyn, y).get(team_name, {}) if y else {}
    rows = []
    for r in (ne.team_pay_rows(dyn, team_name, y) if y else []):
        rows.append(dict(r, cls=_YR.get(r.get("year"), r.get("year", "")),
                         deal=_KIND.get(r.get("kind"), r.get("kind", "")),
                         total=int(r.get("amount", 0)) + int(r.get("booster", 0) or 0)))
    budget, spent = int(b.get("budget", 0)), int(b.get("spent", 0))
    groups = {}
    for r in rows:
        g = groups.setdefault(r["pos"], {"pos": r["pos"], "n": 0, "pay": 0})
        g["n"] += 1
        g["pay"] += r["amount"]
    groups = sorted(groups.values(), key=lambda g: -g["pay"])
    for g in groups:
        g["share"] = (g["pay"] / spent) if spent else None
        g["avg"] = (g["pay"] / g["n"]) if g["n"] else 0
    for r in rows:
        r["pct"] = (r["amount"] / budget) if budget else None
        r["share"] = (r["amount"] / spent) if spent else None
    fin_rows = _fin_rows(sess, dyn, y)
    me = next((r for r in fin_rows if r["team"] == team_name), None)
    show_staff = staff == "1"
    coaches = _staff_pay(dyn, team_name, dyn.current_year) if show_staff else []
    from engine import coach_money as cmy
    pool = cmy.pool_view(dyn, team_name, dyn.current_year)
    return templates.TemplateResponse("nil/payroll.html", _fin_ctx(
        request, sess, dyn, session_id, y, ys, "programs", rows=fin_rows, sub="payroll",
        team_name=team_name, is_mine=(team_name == dyn.coach.team_name), me=me,
        pay_rows=rows, groups=groups,
        budget=budget, spent=spent, room=budget - spent,
        booster=sum(r.get("booster", 0) or 0 for r in rows),
        gm_name=b.get("gm_name", ""), gm_id=b.get("gm"), market=ne.MARKET_LABEL.get(b.get("market"), ""),
        show_staff=show_staff, coaches=coaches, staff_total=sum(c["salary"] for c in coaches),
        staff_booster=sum(c["booster"] for c in coaches), pool=pool, pool_year=dyn.current_year,
    ))


def _team_chip(team, season=None):
    if not team:
        return None
    t = (season.teams.get(team) if season is not None and hasattr(season, "teams") else None)
    abbr = (getattr(t, "abbreviation", "") or "") if t is not None else ""
    if not abbr:
        abbr = "".join(w[0] for w in team.split() if w[:1].isalpha())[:4].upper() or team[:3].upper()
    cols = _team_colors(team) or ["#3a3f48"]
    c1, c2 = cols[0], cols[1] if len(cols) > 1 else "#e9ebef"
    # The letters keep the second color when it reads at 4.5 to 1 on the
    # first; otherwise they turn white or near black, whichever reads better.
    ink = c2 if _contrast(c1, c2) >= 4.5 else max(("#ffffff", "#16181d"), key=lambda c: _contrast(c1, c))
    return {"name": team, "abbr": abbr, "c1": c1, "c2": c2, "ink": ink}


def _luminance(hex_color):
    h = str(hex_color or "").lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    try:
        rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    except ValueError:
        return 0.0
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(a, b):
    la, lb = _luminance(a), _luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _portal_stars(rows):
    """Transfer stars from where she ranks in this portal by overall, the way
    recruiting sites rate transfers: five stars for the top 2 percent, four
    for the next 10, three for the next 40, two for the rest."""
    order = sorted(range(len(rows)), key=lambda i: -rows[i]["ovr"])
    n = max(1, len(rows))
    for rank, i in enumerate(order):
        share = rank / n
        rows[i]["stars"] = 5 if share < 0.02 else 4 if share < 0.12 else 3 if share < 0.52 else 2


PORTAL_PAGE = 50


def _group_sizes(flat):
    out = []
    for label, r in flat:
        if not out or out[-1][0] != label:
            out.append((label, []))
        out[-1][1].append(r)
    return out


@router.get("/nil/{session_id}/portal", response_class=HTMLResponse)
def nil_portal(request: Request, session_id: str, year: str = "", view: str = "latest",
               school: str = "", status: str = "", position: str = "", page: int = 1):
    """The transfer portal tracker: every player who entered, where from and
    where to, with filters and Latest, Top and Position views."""
    from engine import nil_economy as ne
    sess, dyn = _nil_dynasty(session_id)
    season = sess.get("season")
    st = ne.state(dyn)
    log = st.get("portal_log") or {}
    years = sorted((int(k) for k in log), reverse=True)
    portal = (sess.get("offseason") or {}).get("portal")
    open_rows = []
    if portal is not None and not getattr(portal, "resolved", False):
        open_rows = [{"player": e.player_name, "pid": getattr(e.player_card, "player_id", ""),
                      "pos": e.position, "ovr": e.overall, "year": getattr(e.player_card, "year", ""),
                      "from": e.origin_team, "to": None, "why": e.reason_text, "open": True}
                     for e in portal.entries]
        if portal.year not in years:
            years.insert(0, portal.year)
    try:
        y = int(year) if year else (years[0] if years else None)
    except ValueError:
        y = years[0] if years else None
    if years and y not in years:
        y = years[0]
    if open_rows and portal is not None and y == portal.year:
        rows = [dict(r) for r in open_rows]
    else:
        rows = [dict(r) for r in (log.get(str(y)) or [])] if y else []
    _portal_stars(rows)
    for r in rows:
        r["cls"] = _YR.get(r.get("year"), r.get("year", ""))
        r["status"] = ("In portal" if r.get("open") else "Drafted" if r.get("draft")
                       else "Committed" if r.get("to") else "Returned")
        r["src"] = r["from"]
        r["dst"] = r.get("to")
        r["from_chip"] = _team_chip(r["from"], season)
        r["to_chip"] = _team_chip(r.get("to"), season)
        try:
            r["face"] = _face_url_for(r.get("pid"), r.get("to") or r["from"]) if r.get("pid") else None
        except Exception:
            r["face"] = None
    schools = sorted({r["from"] for r in rows} | {r["to"] for r in rows if r.get("to")})
    positions = sorted({r["pos"] for r in rows})
    if school:
        rows = [r for r in rows if r["from"] == school or r.get("to") == school]
    if status:
        rows = [r for r in rows if r["status"] == status]
    if position:
        rows = [r for r in rows if r["pos"] == position]
    view = view if view in ("latest", "top", "position") else "latest"
    groups = []
    if view == "top":
        groups = [{"label": "Top transfers", "rows": sorted(rows, key=lambda r: -r["ovr"])[:100]}]
    elif view == "position":
        for pos in sorted({r["pos"] for r in rows}):
            groups.append({"label": pos, "rows": sorted((r for r in rows if r["pos"] == pos), key=lambda r: -r["ovr"])})
    else:
        # Latest: grouped by how the move happened, in the order the
        # offseason runs (offers first, then the portal draft, then returns).
        for label, test in (("Still in the portal", lambda r: r["status"] == "In portal"),
                            ("Committed", lambda r: r["status"] == "Committed"),
                            ("Portal draft", lambda r: r["status"] == "Drafted"),
                            ("Returned to their school", lambda r: r["status"] == "Returned")):
            g = [r for r in rows if test(r)]
            if g:
                if label == "Portal draft":
                    g.sort(key=lambda r: r.get("draft") or 0)
                else:
                    g.sort(key=lambda r: -r["ovr"])
                groups.append({"label": label, "rows": g})
    # Pages of PORTAL_PAGE players, cut across the groups in order.
    flat = [(g["label"], r) for g in groups for r in g["rows"]]
    pages = max(1, -(-len(flat) // PORTAL_PAGE))
    page = max(1, min(pages, int(page or 1)))
    chunk = flat[(page - 1) * PORTAL_PAGE: page * PORTAL_PAGE]
    groups = []
    for label, r in chunk:
        if not groups or groups[-1]["label"] != label:
            full = next((len(rs) for lb, rs in _group_sizes(flat) if lb == label), 0)
            groups.append({"label": label, "rows": [], "full": full})
        groups[-1]["rows"].append(r)
    counts = {k: 0 for k in ("In portal", "Committed", "Drafted", "Returned")}
    for r in rows:
        counts[r["status"]] += 1
    return templates.TemplateResponse("nil/portal.html", _ctx(
        request, section="nil", session_id=session_id, dynasty_name=dyn.dynasty_name,
        year=y, years=years, view=view, groups=groups, total=len(rows), counts=counts,
        page=page, pages=pages, first=(page - 1) * PORTAL_PAGE + 1 if chunk else 0,
        last=(page - 1) * PORTAL_PAGE + len(chunk),
        schools=schools, positions=positions, school=school, status=status, position=position))


@router.get("/nil/{session_id}/recruits", response_class=HTMLResponse)
def nil_recruits(request: Request, session_id: str, year: str = "", view: str = "top",
                 school: str = "", position: str = "", stars: str = "", status: str = "", page: int = 1):
    """Recruiting classes by year: every recruit in a year's pool, where she
    signed, and the team class rankings, with past years in a dropdown."""
    sess, dyn = _nil_dynasty(session_id)
    season = sess.get("season")
    hist = getattr(dyn, "recruiting_history", {}) or {}
    years = sorted((int(y) for y in hist), reverse=True)
    try:
        y = int(year) if year else (years[0] if years else None)
    except ValueError:
        y = years[0] if years else None
    if years and y not in years:
        y = years[0]
    rec = hist.get(y) or hist.get(str(y)) or {} if y is not None else {}
    rows = [dict(r) for r in (rec.get("recruits") or [])]
    recorded = bool(rec.get("recruits"))
    for r in rows:
        r["status"] = "Signed" if r.get("to") else "Unsigned"
        r["to_chip"] = _team_chip(r.get("to"), season)
    schools = sorted({r["to"] for r in rows if r.get("to")})
    positions = sorted({r["pos"] for r in rows if r.get("pos")})
    if school:
        rows = [r for r in rows if r.get("to") == school]
    if position:
        rows = [r for r in rows if r["pos"] == position]
    if stars:
        rows = [r for r in rows if str(r["stars"]) == stars]
    if status:
        rows = [r for r in rows if r["status"] == status]
    view = view if view in ("top", "teams", "position") else "top"
    team_rows = []
    if view == "teams":
        by = {}
        for r in rows:
            if r.get("to") and not r.get("walkon"):
                by.setdefault(r["to"], []).append(r)
        for team, rs in by.items():
            rs.sort(key=lambda x: x["rank"])
            team_rows.append({"team": team, "chip": _team_chip(team, season), "n": len(rs),
                              "avg": round(sum(x["stars"] for x in rs) / len(rs), 2),
                              "five": sum(1 for x in rs if x["stars"] == 5),
                              "four": sum(1 for x in rs if x["stars"] == 4),
                              "best": rs[0]})
        team_rows.sort(key=lambda t: (-t["avg"], -t["n"], t["team"]))
        flat_n = len(team_rows)
    groups = []
    if view == "top":
        groups = [{"label": "National rankings", "rows": rows}]
    elif view == "position":
        for pos in sorted({r["pos"] for r in rows}):
            groups.append({"label": pos, "rows": [r for r in rows if r["pos"] == pos]})
    flat = [(g["label"], r) for g in groups for r in g["rows"]] if view != "teams" else []
    total = len(flat) if view != "teams" else flat_n
    pages = max(1, -(-total // PORTAL_PAGE))
    page = max(1, min(pages, int(page or 1)))
    lo, hi = (page - 1) * PORTAL_PAGE, page * PORTAL_PAGE
    if view == "teams":
        team_rows = team_rows[lo:hi]
        groups = []
    else:
        chunk = flat[lo:hi]
        groups = []
        for label, r in chunk:
            if not groups or groups[-1]["label"] != label:
                full = next((len(rs) for lb, rs in _group_sizes(flat) if lb == label), 0)
                groups.append({"label": label, "rows": [], "full": full})
            groups[-1]["rows"].append(r)
    return templates.TemplateResponse("nil/recruits.html", _ctx(
        request, section="nil", session_id=session_id, dynasty_name=dyn.dynasty_name,
        year=y, years=years, view=view, groups=groups, team_rows=team_rows, total=total,
        recorded=recorded, rankings=rec.get("class_rankings") or [],
        schools=schools, positions=positions, school=school, position=position, stars=stars,
        status=status, page=page, pages=pages, first=lo + 1 if total else 0, last=min(hi, total)))


@router.get("/nil/{session_id}/team/{team_name}/sc-hire", response_class=HTMLResponse)
def nil_sc_hire(request: Request, session_id: str, team_name: str):
    """The head coach's hire page for her strength and conditioning coach."""
    from engine import nil_economy as ne, front_office as fo
    sess, dyn = _nil_dynasty(session_id)
    if team_name != dyn.coach.team_name:
        raise HTTPException(404, "You can only hire for your own program.")
    year = dyn.current_year
    rows = []
    for r in ne.sc_candidates(dyn, team_name, year):
        view = fo.sc_view(r["card"], year)
        rows.append(dict({k: v for k, v in r.items() if k != "card"}, sc=view))
    _, current = _front_office_ctx(dyn, team_name, year)
    return templates.TemplateResponse("nil/sc_hire.html", _ctx(
        request, section="nil", session_id=session_id, dynasty_name=dyn.dynasty_name,
        team_name=team_name, year=year, rows=rows, current=current,
        seat=_sc_seat_ctx(sess, dyn, team_name),
        prestige=(dyn.team_prestige or {}).get(team_name, 50),
    ))


def _team_pay_section(sess, team_name):
    """The pay section and front office cards on the college team page.
    None outside dynasty mode."""
    try:
        from engine import nil_economy as ne
        dyn = sess.get("dynasty")
        season = sess.get("season")
        if dyn is None or season is None:
            return None
        year = dyn.current_year
        if str(year) not in ne.state(dyn)["books"]:
            ne.ensure(dyn, ne.rosters_from_season(season), year, season)
        b = ne.book(dyn, year).get(team_name)
        if not b:
            return None
        gm, sc = _front_office_ctx(dyn, team_name, year)
        ranks = None
        try:
            frows = _fin_rows(sess, dyn, year)
            me = next((r for r in frows if r["team"] == team_name), None)
            if me:
                ranks = {"budget": me["rk"]["budget"], "spent": me["rk"]["spent"], "n": len(frows),
                         "conf": me["conf"], "conf_budget": me["crk"]["budget"], "conf_n": me["conf_n"]}
        except Exception:
            ranks = None
        return {"year": year, "budget": b["budget"], "spent": b["spent"], "ranks": ranks,
                "rows": ne.team_pay_rows(dyn, team_name, year), "gm": gm, "sc": sc,
                "is_mine": team_name == dyn.coach.team_name,
                "seat": _sc_seat_ctx(sess, dyn, team_name),
                "fired_this_year": ne.state(dyn)["user_fired"].get(str(year)) == team_name}
    except Exception:
        return None
